import Foundation
#if canImport(FoundationNetworking)
import FoundationNetworking
#endif

private final class RedirectPolicy: NSObject, URLSessionTaskDelegate, @unchecked Sendable {
    func urlSession(_ session: URLSession, task: URLSessionTask, willPerformHTTPRedirection response: HTTPURLResponse,
                    newRequest request: URLRequest, completionHandler: @escaping (URLRequest?) -> Void) {
        completionHandler(nil) // A token is never forwarded to a redirect target.
    }
}

protocol NativeTokenStore: Sendable {
    var owner: String { get }
    func get(_ name: String) -> String?
    func put(_ name: String, _ value: String) throws
    func setSession(access: String, refresh: String, owner: String) throws
    func clearCredentials()
    func clear()
}

actor NativeAPI {
    let store: any NativeTokenStore
    private var server: String
    private var session: URLSession
    private let configuration: URLSessionConfiguration
    private var refreshContext = ""
    private var refreshTask: Task<JSONValue, Error>?
    init(store: any NativeTokenStore, server: String, configuration: URLSessionConfiguration = .ephemeral) {
        self.store = store; self.server = server
        let config = configuration.copy() as! URLSessionConfiguration
        config.timeoutIntervalForRequest = 20; config.timeoutIntervalForResource = 90
        self.configuration = config
        session = Self.makeSession(config)
    }
    private static func makeSession(_ configuration: URLSessionConfiguration) -> URLSession {
        let config = configuration.copy() as! URLSessionConfiguration
        config.httpCookieStorage = URLSessionConfiguration.ephemeral.httpCookieStorage
        return URLSession(configuration: config, delegate: RedirectPolicy(), delegateQueue: nil)
    }
    private func resetSession() {
        session.invalidateAndCancel()
        session = Self.makeSession(configuration)
    }
    func setServer(_ value: String) throws {
        let normalized = try ServerAddress.normalize(value)
        if normalized != server { refreshTask?.cancel(); store.clearCredentials(); resetSession() }
        server = normalized; UserDefaults.standard.set(server, forKey: "server")
    }
    func remember(_ json: JSONValue, expectedServer: String? = nil, expectedRefresh: String? = nil) throws {
        guard expectedServer == nil || expectedServer == server,
              expectedRefresh == nil || expectedRefresh == store.get("refresh") else { throw contextError() }
        guard !json["access"].text.isEmpty, !json["refresh"].text.isEmpty, !json["user"]["id"].text.isEmpty else { throw APIError(status: 502, payload: .object(["detail": .string("Respons autentikasi tidak sesuai. Periksa API mobile pada server.")])) }
        let owner = server + "|" + json["user"]["id"].text
        if store.owner != owner { resetSession() }
        try store.setSession(access: json["access"].text, refresh: json["refresh"].text, owner: owner)
        if json["user"] != .null { try store.put("user", json["user"].text) }
    }
    func call(_ path: String, method: String = "GET", body: JSONValue? = nil,
              files: [String: URL] = [:], authenticated: Bool = true) async throws -> JSONValue {
        let origin = server, owner = store.owner
        let token = authenticated ? store.get("access") : nil
        do {
            let result = try await execute(path, method: method, body: body, files: files, token: token, origin: origin)
            try checkContext(origin: origin, owner: owner, authenticated: authenticated)
            return result
        } catch let error as APIError where error.status == 401 && authenticated {
            try checkContext(origin: origin, owner: owner, authenticated: authenticated)
            if store.get("access") == token {
                guard let refresh = store.get("refresh") else { throw error }
                let context = origin + "|" + refresh
                if refreshTask == nil || refreshContext != context {
                    refreshContext = context
                    refreshTask = Task { [self] in
                        let json = try await execute("auth/refresh/", method: "POST", body: .object(["refresh": .string(refresh)]), files: [:], token: nil, origin: origin)
                        try Task.checkCancellation()
                        try remember(json, expectedServer: origin, expectedRefresh: refresh)
                        return json
                    }
                }
                let current = refreshTask!
                do {
                    _ = try await current.value
                    if refreshContext == context { refreshTask = nil; refreshContext = "" }
                } catch {
                    if refreshContext == context { refreshTask = nil; refreshContext = "" }
                    if let failure = error as? APIError, failure.status == 401,
                       server == origin && store.get("refresh") == refresh { store.clearCredentials() }
                    try checkContext(origin: origin, owner: owner, authenticated: authenticated)
                    throw error
                }
            }
            try checkContext(origin: origin, owner: owner, authenticated: authenticated)
            let retryBody = path == "auth/logout/" ? JSONValue.object(["refresh": .string(store.get("refresh") ?? "")]) : body
            let result = try await execute(path, method: method, body: retryBody, files: files, token: store.get("access"), origin: origin)
            try checkContext(origin: origin, owner: owner, authenticated: authenticated)
            return result
        } catch {
            try checkContext(origin: origin, owner: owner, authenticated: authenticated)
            throw error
        }
    }
    private func contextError() -> APIError { APIError(status: 409, payload: .object(["detail": .string("Akun atau server berubah. Buka ulang layar.")])) }
    private func checkContext(origin: String, owner: String, authenticated: Bool = true) throws {
        guard server == origin && (!authenticated || store.owner == owner) else { throw contextError() }
    }
    private func execute(_ path: String, method: String, body: JSONValue?, files: [String: URL], token: String?, origin: String) async throws -> JSONValue {
        guard !path.hasPrefix("/"), !path.contains("://"), !path.contains(".."), let url = URL(string: origin + "/v1/mobile/" + path) else { throw URLError(.badURL) }
        #if DEBUG && canImport(SwiftUI)
        if SlFixture.enabled { return SlFixture.body(for: url, method: method) } // mode contoh: tanpa jaringan sama sekali
        #endif
        var request = URLRequest(url: url); request.httpMethod = method
        request.setValue("application/json", forHTTPHeaderField: "Accept")
        request.setValue("id", forHTTPHeaderField: "Accept-Language")
        if let token { request.setValue("Bearer " + token, forHTTPHeaderField: "Authorization") }
        let transport=session, requestOwner=store.owner
        var multipart: URL?
        defer { if let multipart { try? FileManager.default.removeItem(at:multipart) } }
        if files.isEmpty {
            if let body { request.httpBody = try JSONEncoder().encode(body); request.setValue("application/json", forHTTPHeaderField: "Content-Type") }
        } else {
            let boundary = "SimLahan-" + UUID().uuidString
            multipart=try await NativeMultipart.prepare(body:body,files:files,boundary:boundary)
            try Task.checkCancellation()
            guard session === transport else { throw contextError() }
            try checkContext(origin:origin,owner:requestOwner)
            request.setValue("multipart/form-data; boundary=" + boundary, forHTTPHeaderField: "Content-Type")
        }
        let data: Data, response: URLResponse
        if let multipart { (data,response)=try await transport.upload(for:request,fromFile:multipart) }
        else { (data,response)=try await transport.data(for:request) }
        guard let response = response as? HTTPURLResponse else { throw URLError(.badServerResponse) }
        let decoded: JSONValue?
        if data.isEmpty { decoded = .object([:]) } else { decoded = try? JSONDecoder().decode(JSONValue.self, from: data) }
        if (200..<300).contains(response.statusCode) && decoded == nil { throw APIError(status: 502, payload: .object(["detail": .string("Respons server bukan JSON API. Periksa alamat dan versi backend.")])) }
        let json = decoded ?? .object([:])
        guard (200..<300).contains(response.statusCode) else { throw APIError(status: response.statusCode, payload: json) }
        return json
    }
    /// Forget local credentials after the server already ended the account.
    func forgetSession() {
        store.clear()
        resetSession()
    }
    func logout() async {
        let origin = server, owner = store.owner
        _ = try? await call("auth/logout/", method: "POST", body: .object(["refresh": .string(store.get("refresh") ?? "")]))
        if server == origin && store.owner == owner {
            store.clear()
            resetSession()
        }
    }
    func download(_ path: String) async throws -> URL {
        let origin = server, owner = store.owner
        guard path.hasPrefix("downloads/"), !path.contains(".."), let url = URL(string: origin + "/v1/mobile/" + path) else { throw URLError(.badURL) }
        var request = URLRequest(url: url)
        if let token = store.get("access") { request.setValue("Bearer " + token, forHTTPHeaderField: "Authorization") }
        let (temporary, response) = try await session.download(for: request)
        try checkContext(origin: origin, owner: owner)
        guard let http = response as? HTTPURLResponse, (200..<300).contains(http.statusCode) else { throw URLError(.badServerResponse) }
        let name = URL(fileURLWithPath: response.suggestedFilename ?? "dokumen.bin").lastPathComponent
        let folder = FileManager.default.temporaryDirectory.appendingPathComponent(UUID().uuidString)
        try FileManager.default.createDirectory(at: folder, withIntermediateDirectories: true)
        let target = folder.appendingPathComponent(name)
        try FileManager.default.moveItem(at: temporary, to: target)
        return target
    }
}
