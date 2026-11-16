import XCTest
import Foundation
#if canImport(FoundationNetworking)
import FoundationNetworking
#endif
@testable import SimLahan

private final class MemoryTokenStore: NativeTokenStore, @unchecked Sendable {
    private let lock = NSLock()
    private var values: [String: String] = [:]
    var owner: String { lock.withLock { values["owner"] ?? "" } }
    func get(_ name: String) -> String? { lock.withLock { values[name] } }
    func put(_ name: String, _ value: String) throws { lock.withLock { values[name] = value } }
    func setSession(access: String, refresh: String, owner: String) throws {
        lock.withLock { values["access"] = access; values["refresh"] = refresh; values["owner"] = owner }
    }
    func clearCredentials() { lock.withLock { values.removeValue(forKey: "access"); values.removeValue(forKey: "refresh") } }
    func clear() { lock.withLock { values.removeAll() } }
}

private final class PendingResponse: @unchecked Sendable {
    private let lock = NSLock()
    private var response: (() -> Void)?
    func hold(_ response: @escaping () -> Void) { lock.withLock { self.response = response } }
    func release() { let action = lock.withLock { let action = response; response = nil; return action }; action?() }
}

private final class NetworkTrace: @unchecked Sendable {
    private let lock = NSLock()
    private var values: [URLRequest] = []
    func add(_ request: URLRequest) { lock.withLock { values.append(request) } }
    var requests: [URLRequest] { lock.withLock { values } }
}

private final class NativeMockProtocol: URLProtocol, @unchecked Sendable {
    private static let registryLock = NSLock()
    private static var handlers: [String: (URLRequest, NativeMockProtocol) -> Void] = [:]
    private let stateLock = NSLock()
    private var stopped = false
    private var cancelled: (() -> Void)?
    static func route(_ host: String, handler: @escaping (URLRequest, NativeMockProtocol) -> Void) { registryLock.withLock { handlers[host] = handler } }
    static func remove(_ host: String) { registryLock.withLock { _ = handlers.removeValue(forKey: host) } }
    override class func canInit(with request: URLRequest) -> Bool { registryLock.withLock { handlers[request.url?.host ?? ""] != nil } }
    override class func canonicalRequest(for request: URLRequest) -> URLRequest { request }
    override func startLoading() { let handler = Self.registryLock.withLock { Self.handlers[request.url?.host ?? ""] }; handler?(request, self) }
    func onCancellation(_ action: @escaping () -> Void) { stateLock.withLock { cancelled = action } }
    override func stopLoading() {
        let action = stateLock.withLock { stopped = true; let action = cancelled; cancelled = nil; return action }
        action?()
    }
    func reply(_ status: Int, _ body: String) {
        guard !stateLock.withLock({ stopped }) else { return }
        let response = HTTPURLResponse(url: request.url!, statusCode: status, httpVersion: "HTTP/1.1", headerFields: ["Content-Type": "application/json"])!
        client?.urlProtocol(self, didReceive: response, cacheStoragePolicy: .notAllowed)
        client?.urlProtocol(self, didLoad: Data(body.utf8))
        client?.urlProtocolDidFinishLoading(self)
    }
}

final class NativeNetworkTests: XCTestCase {
    private var previousServer: String?
    override func setUp() {
        super.setUp()
        previousServer = UserDefaults.standard.string(forKey: "server")
    }
    override func tearDown() {
        if let previousServer { UserDefaults.standard.set(previousServer, forKey: "server") }
        else { UserDefaults.standard.removeObject(forKey: "server") }
        super.tearDown()
    }
    private func configuration() -> URLSessionConfiguration {
        let config = URLSessionConfiguration.ephemeral
        config.protocolClasses = [NativeMockProtocol.self]
        return config
    }
    private func tokens(_ access: String, _ refresh: String) -> JSONValue {
        .object(["access": .string(access), "refresh": .string(refresh), "user": .object(["id": .whole(1)])])
    }

    func testMultipartUsesTheAuthenticatedTransport() async throws {
        let host=UUID().uuidString.lowercased()+".example.test"
        let api=NativeAPI(store:MemoryTokenStore(),server:"https://"+host,configuration:configuration())
        try await api.remember(tokens("upload-access","upload-refresh"))
        let file=FileManager.default.temporaryDirectory.appendingPathComponent(UUID().uuidString+".txt")
        try Data("attachment".utf8).write(to:file)
        defer { NativeMockProtocol.remove(host); try? FileManager.default.removeItem(at:file) }
        let observed=expectation(description:"Multipart reached the authorized server")
        NativeMockProtocol.route(host) { request,transport in
            XCTAssertEqual(request.url?.absoluteString,"https://"+host+"/v1/mobile/workflow/")
            XCTAssertEqual(request.value(forHTTPHeaderField:"Authorization"),"Bearer upload-access")
            XCTAssertTrue(request.value(forHTTPHeaderField:"Content-Type")?.hasPrefix("multipart/form-data; boundary=SimLahan-") == true)
            observed.fulfill(); transport.reply(200,"{\"saved\":true}")
        }
        let response=try await api.call("workflow/",method:"POST",body:.object(["title":.string("Laporan")]),files:["photo":file])
        await fulfillment(of:[observed],timeout:5)
        XCTAssertTrue(response["saved"].flag)
    }

    func testHTMLResponseCannotBeReportedAsSuccessfulAPIWrite() async throws {
        let host = UUID().uuidString.lowercased() + ".example.test"
        let api = NativeAPI(store: MemoryTokenStore(), server: "https://" + host, configuration: configuration())
        NativeMockProtocol.route(host) { _, transport in transport.reply(200, "<html>Wrong backend</html>") }
        defer { NativeMockProtocol.remove(host) }
        do { _ = try await api.call("workflow/", method: "POST", body: .object([:]), authenticated: false); XCTFail("Malformed API response was accepted") }
        catch let error as APIError { XCTAssertEqual(error.status, 502) }
    }

    func testLateLogoutCannotEraseAnotherAccount() async throws {
        let host = UUID().uuidString.lowercased() + ".example.test"
        let store = MemoryTokenStore()
        let api = NativeAPI(store: store, server: "https://" + host, configuration: configuration())
        try await api.remember(tokens("old-access", "old-refresh"))
        let started = expectation(description: "Logout started")
        let cancelled = expectation(description: "Old logout transport cancelled")
        let pending = PendingResponse()
        NativeMockProtocol.route(host) { _, transport in transport.onCancellation { cancelled.fulfill() }; pending.hold { transport.reply(204, "") }; started.fulfill() }
        defer { NativeMockProtocol.remove(host) }
        let logout = Task { await api.logout() }
        await fulfillment(of: [started], timeout: 5)
        var next = tokens("new-access", "new-refresh")
        next = .object(["access": next["access"], "refresh": next["refresh"], "user": .object(["id": .whole(2)])])
        try await api.remember(next)
        await fulfillment(of: [cancelled], timeout: 5)
        pending.release()
        await logout.value
        XCTAssertEqual(store.get("access"), "new-access")
        XCTAssertEqual(store.get("refresh"), "new-refresh")
        XCTAssertTrue(store.owner.hasSuffix("|2"))
    }

    func testLateResponseCannotEnterAnotherServerContext() async throws {
        let host = UUID().uuidString.lowercased() + ".example.test"
        let nextHost = UUID().uuidString.lowercased() + ".example.test"
        let origin = "https://" + host
        let store = MemoryTokenStore()
        let api = NativeAPI(store: store, server: origin, configuration: configuration())
        try await api.remember(tokens("old-access", "old-refresh"))
        let started = expectation(description: "Old request started")
        let cancelled = expectation(description: "Old request transport cancelled")
        let pending = PendingResponse(), trace = NetworkTrace()
        NativeMockProtocol.route(host) { request, transport in trace.add(request); transport.onCancellation { cancelled.fulfill() }; pending.hold { transport.reply(200, "{\"private\":\"old-account\"}") }; started.fulfill() }
        NativeMockProtocol.route(nextHost) { request, transport in trace.add(request); transport.reply(200, "{}") }
        defer { NativeMockProtocol.remove(host); NativeMockProtocol.remove(nextHost) }
        let request = Task { try await api.call("catalog/") }
        await fulfillment(of: [started], timeout: 5)
        try await api.setServer("https://" + nextHost)
        await fulfillment(of: [cancelled], timeout: 5)
        pending.release()
        do { _ = try await request.value; XCTFail("Stale private response was accepted") }
        catch let error as APIError { XCTAssertEqual(error.status, 409) }
        XCTAssertNil(store.get("access"))
        XCTAssertTrue(trace.requests.allSatisfy { $0.url?.host == host })
    }

    func testOldRefreshFailureCannotEraseNewSession() async throws {
        let host = UUID().uuidString.lowercased() + ".example.test"
        let store = MemoryTokenStore()
        let api = NativeAPI(store: store, server: "https://" + host, configuration: configuration())
        try await api.remember(tokens("old-access", "old-refresh"))
        let refreshing = expectation(description: "Old refresh started")
        let pending = PendingResponse()
        NativeMockProtocol.route(host) { request, transport in
            if request.url!.path.contains("auth/refresh") { pending.hold { transport.reply(401, "{}") }; refreshing.fulfill() }
            else { transport.reply(401, "{}") }
        }
        defer { NativeMockProtocol.remove(host) }
        let request = Task { try await api.call("catalog/") }
        await fulfillment(of: [refreshing], timeout: 5)
        try await api.remember(tokens("new-access", "new-refresh"))
        pending.release()
        do { _ = try await request.value; XCTFail("Failed old refresh unexpectedly succeeded") }
        catch let error as APIError { XCTAssertEqual(error.status, 401) }
        XCTAssertEqual(store.get("access"), "new-access")
        XCTAssertEqual(store.get("refresh"), "new-refresh")
    }

    func testRefreshCannotSendOldTokenToNewServer() async throws {
        let host = UUID().uuidString.lowercased() + ".example.test"
        let nextHost = UUID().uuidString.lowercased() + ".example.test"
        let store = MemoryTokenStore()
        let api = NativeAPI(store: store, server: "https://" + host, configuration: configuration())
        try await api.remember(tokens("old-access", "old-refresh"))
        let refreshing = expectation(description: "Refresh is in flight")
        let cancelled = expectation(description: "Old refresh transport cancelled")
        let pending = PendingResponse(), trace = NetworkTrace()
        NativeMockProtocol.route(host) { request, transport in
            trace.add(request)
            if request.url!.path.contains("auth/refresh") { transport.onCancellation { cancelled.fulfill() }; pending.hold { transport.reply(200, "{\"access\":\"stale-access\",\"refresh\":\"stale-refresh\",\"user\":{\"id\":1}}") }; refreshing.fulfill() }
            else { transport.reply(401, "{}") }
        }
        NativeMockProtocol.route(nextHost) { request, transport in trace.add(request); transport.reply(200, "{}") }
        defer { NativeMockProtocol.remove(host); NativeMockProtocol.remove(nextHost) }
        let request = Task { try await api.call("catalog/") }
        await fulfillment(of: [refreshing], timeout: 5)
        try await api.setServer("https://" + nextHost)
        await fulfillment(of: [cancelled], timeout: 5)
        pending.release()
        do { _ = try await request.value; XCTFail("Stale refresh was accepted") } catch { }
        XCTAssertNil(store.get("access"))
        XCTAssertNil(store.get("refresh"))
        XCTAssertTrue(trace.requests.allSatisfy { $0.url?.host == host })
    }
}
