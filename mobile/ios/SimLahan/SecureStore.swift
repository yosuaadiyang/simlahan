import Foundation
import Security
import CryptoKit

final class SecureStore: NativeTokenStore, @unchecked Sendable {
    private let service = "id.web.ptijs.simlahan.session"
    #if DEBUG
    /// Mode contoh (uji UI): simulator tanpa penandatanganan tidak punya Keychain, jadi simpan di memori.
    private static let lock = NSLock()
    private static var memory: [String: String] = [:]
    private var inMemory: Bool { SlFixture.enabled }
    #else
    private var inMemory: Bool { false }
    #endif
    private func rawGet(_ name: String) -> String? {
        #if DEBUG
        if inMemory { Self.lock.lock(); defer { Self.lock.unlock() }; return Self.memory[name] }
        #endif
        let query: [String: Any] = [kSecClass as String: kSecClassGenericPassword,
            kSecAttrService as String: service, kSecAttrAccount as String: name,
            kSecReturnData as String: true, kSecMatchLimit as String: kSecMatchLimitOne]
        var item: CFTypeRef?
        guard SecItemCopyMatching(query as CFDictionary, &item) == errSecSuccess,
              let data = item as? Data else { return nil }
        return String(data: data, encoding: .utf8)
    }
    private func rawPut(_ name: String, _ value: String) throws {
        #if DEBUG
        if inMemory { Self.lock.lock(); Self.memory[name] = value; Self.lock.unlock(); return }
        #endif
        let query: [String: Any] = [kSecClass as String: kSecClassGenericPassword,
            kSecAttrService as String: service, kSecAttrAccount as String: name]
        let data = Data(value.utf8)
        let status = SecItemUpdate(query as CFDictionary, [kSecValueData as String: data] as CFDictionary)
        if status == errSecItemNotFound {
            var create = query
            create[kSecValueData as String] = data
            create[kSecAttrAccessible as String] = kSecAttrAccessibleWhenUnlockedThisDeviceOnly
            let result = SecItemAdd(create as CFDictionary, nil)
            guard result == errSecSuccess else { throw NSError(domain: NSOSStatusErrorDomain, code: Int(result)) }
        } else if status != errSecSuccess { throw NSError(domain: NSOSStatusErrorDomain, code: Int(status)) }
    }
    private func rawRemove(_ name: String) {
        #if DEBUG
        if inMemory { Self.lock.lock(); Self.memory[name] = nil; Self.lock.unlock(); return }
        #endif
        SecItemDelete([kSecClass as String: kSecClassGenericPassword, kSecAttrService as String: service, kSecAttrAccount as String: name] as CFDictionary)
    }
    private func digest(_ value: String) -> String { SHA256.hash(data: Data(value.utf8)).map { String(format: "%02x", $0) }.joined() }
    private var connection: JSONValue { JSONValue.parse(rawGet("connection") ?? "{}") }
    var owner: String { connection["owner"].text }
    private var namespace: String { "scope:" + digest(connection["owner"].text.isEmpty ? "anonymous" : connection["owner"].text) + ":" }
    func get(_ name: String) -> String? {
        if ["access", "refresh"].contains(name) { let value = connection[name].text; return value.isEmpty ? nil : value }
        return rawGet(namespace + digest(name))
    }
    func put(_ name: String, _ value: String) throws { try rawPut(namespace + digest(name), value) }
    func remove(_ name: String) { rawRemove(namespace + digest(name)) }
    func setSession(access: String, refresh: String, owner: String) throws {
        try rawPut("connection", JSONValue.object(["access": .string(access), "refresh": .string(refresh), "owner": .string(owner)]).text)
    }
    func clearCredentials() { try? rawPut("connection", JSONValue.object(["owner": connection["owner"]]).text) }
    func clear() {
        let prefix = namespace
        #if DEBUG
        if inMemory { Self.lock.lock(); Self.memory = Self.memory.filter { !$0.key.hasPrefix(prefix) && $0.key != "connection" }; Self.lock.unlock(); return }
        #endif
        let query: [String: Any] = [kSecClass as String: kSecClassGenericPassword, kSecAttrService as String: service, kSecReturnAttributes as String: true, kSecMatchLimit as String: kSecMatchLimitAll]
        var result: CFTypeRef?
        if SecItemCopyMatching(query as CFDictionary, &result) == errSecSuccess, let entries = result as? [[String: Any]] {
            for entry in entries { if let name = entry[kSecAttrAccount as String] as? String, name.hasPrefix(prefix) { rawRemove(name) } }
        }
        rawRemove("connection")
    }
}
