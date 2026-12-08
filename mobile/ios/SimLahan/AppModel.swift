import Foundation
import SwiftUI

@MainActor final class AppModel: ObservableObject {
    let store: SecureStore
    let api: NativeAPI
    @Published var server: String
    @Published var authenticated: Bool
    @Published var catalog: JSONValue = .null
    @Published var resources: [Resource] = []
    @Published var busy = false
    @Published var error = ""
    @Published var notice = ""
    @Published var otpToken = ""
    @Published var outboxCount = 0
    /// Tab aktif, dialog penyangkalan, bilah tab disembunyikan saat formulir, layar koneksi saat belum masuk.
    @Published var tab: SlTab = .home
    @Published var showUnofficial = false
    @Published var hideTabs = false
    @Published var showConnection = false
    @Published var showSourcesPage = false
    func openAccount() { if authenticated { tab = .account } else { showConnection = true } }
    init() {
        let storage = SecureStore()
        store = storage
        let server = UserDefaults.standard.string(forKey: "server") ?? "https://rempang.ptijs.web.id"
        self.server = server; api = NativeAPI(store: storage, server: server)
        authenticated = storage.get("refresh") != nil
        if let cached = storage.get("catalog") { catalog = .parse(cached); resources = catalog["resources"].items.map(Resource.init) }
    }
    func perform(_ action: () async throws -> Void) async {
        guard !busy else { return }
        busy = true; error = ""; notice = ""
        defer { busy = false }
        do { try await action() }
        catch let e as APIError { error = e.localizedDescription; if e.status == 401 && store.get("refresh") == nil { authenticated = false; resources = []; catalog = .null } }
        catch let e as URLError { error = e.code == .secureConnectionFailed ? "Server harus memakai HTTPS yang valid." : "Koneksi terputus. Periksa jaringan dan coba kembali. Isian tidak dikirim ulang otomatis." }
        catch { self.error = error.localizedDescription }
    }
    func loadCatalog() async throws {
        catalog = try await api.call("catalog/")
        resources = catalog["resources"].items.map(Resource.init)
        try store.put("catalog", catalog.text)
        outboxCount = JSONValue.parse(store.get("outbox") ?? "[]").items.count
    }
    func restore() async { if authenticated { await perform { try await loadCatalog() } } }
    func login(username: String, password: String, code: String) async {
        await perform {
            let json = otpToken.isEmpty ? try await api.call("auth/login/", method: "POST", body: .object(["username": .string(username), "password": .string(password)]), authenticated: false)
                : try await api.call("auth/otp/", method: "POST", body: .object(["otp_token": .string(otpToken), "code": .string(code)]), authenticated: false)
            if json["otp_required"].flag { otpToken = json["otp_token"].text; notice = "Kode dikirim ke " + json["email"].text }
            else { try await api.remember(json); catalog = .null; resources = []; tab = .home; showConnection = false; authenticated = true; otpToken = ""; try await loadCatalog() }
        }
    }
    func changeServer(_ input: String) async {
        await perform {
            let normalized = try ServerAddress.normalize(input)
            if normalized != server { try await api.setServer(normalized); authenticated = false; resources = []; catalog = .null; server = normalized; otpToken = "" }
            notice = "Alamat server disimpan."
        }
    }
    func deleteAccount(password: String, reason: String) async {
        await perform {
            _ = try await api.call("auth/hapus-akun/", method: "POST", body: .object(["password": .string(password), "reason": .string(reason)]))
            for item in outboxItems() { for file in item["files"].dictionary.values { try? FileManager.default.removeItem(atPath: file.text) } }
            await api.forgetSession(); authenticated = false; catalog = .null; resources = []; otpToken = ""
            notice = "Permintaan hapus akun diterima. Akun sudah dikunci dan akan dihapus petugas."
        }
    }
    func logout() async {
        await perform {
            for item in outboxItems() { for file in item["files"].dictionary.values { try? FileManager.default.removeItem(atPath: file.text) } }
            await api.logout(); authenticated = false; catalog = .null; resources = [] }
    }

    func queueCommand(path: String, title: String, data: JSONValue, files: [String: URL]) throws {
        let id = data["client_id"].text.isEmpty ? UUID().uuidString : data["client_id"].text
        let base = try FileManager.default.url(for: .applicationSupportDirectory, in: .userDomainMask, appropriateFor: nil, create: true)
        var folder = base.appendingPathComponent("outbox").appendingPathComponent(id)
        try FileManager.default.createDirectory(at: folder, withIntermediateDirectories: true, attributes: [.protectionKey: FileProtectionType.complete])
        var resource = URLResourceValues(); resource.isExcludedFromBackup = true; try folder.setResourceValues(resource)
        var saved: [String: JSONValue] = [:]
        for (name, source) in files {
            let target = folder.appendingPathComponent(source.lastPathComponent)
            if !FileManager.default.fileExists(atPath: target.path) { try FileManager.default.copyItem(at: source, to: target) }
            try FileManager.default.setAttributes([.protectionKey: FileProtectionType.complete], ofItemAtPath: target.path)
            saved[name] = .string(target.path)
        }
        var queue = JSONValue.parse(store.get("outbox") ?? "[]").items
        queue.removeAll { $0["id"].text == id }
        queue.append(.object(["id": .string(id), "title": .string(title), "path": .string(path), "data": data, "files": .object(saved)]))
        try store.put("outbox", JSONValue.array(queue).text); outboxCount = queue.count
    }
    func outboxItems() -> [JSONValue] { JSONValue.parse(store.get("outbox") ?? "[]").items }
    func discardOutbox(id: String) async {
        await perform {
            let queue = outboxItems()
            for item in queue where item["id"].text == id { for file in item["files"].dictionary.values { try? FileManager.default.removeItem(atPath: file.text) } }
            let remaining = queue.filter { $0["id"].text != id }
            try store.put("outbox", JSONValue.array(remaining).text); outboxCount = remaining.count
            notice = "Laporan dihapus dari antrean perangkat."
        }
    }
    func sendOutbox(id: String? = nil) async {
        await perform {
            var queue = JSONValue.parse(store.get("outbox") ?? "[]").items
            while let index = queue.firstIndex(where: { id == nil || $0["id"].text == id }) {
                let item = queue[index]
                var files: [String: URL] = [:]
                for (name, value) in item["files"].dictionary {
                    let file = URL(fileURLWithPath: value.text)
                    guard FileManager.default.fileExists(atPath: file.path) else { throw CocoaError(.fileReadNoSuchFile) }
                    files[name] = file
                }
                var c = URLComponents(); c.queryItems = [URLQueryItem(name: "path", value: item["path"].text)]
                _ = try await api.call("rpc/?" + (c.percentEncodedQuery ?? ""), method: "POST", body: item["data"], files: files)
                queue.remove(at: index); try store.put("outbox", JSONValue.array(queue).text); outboxCount = queue.count
                for file in files.values { try? FileManager.default.removeItem(at: file) }
                if id != nil { break }
            }
            notice = outboxCount == 0 ? "Seluruh antrean berhasil diterima server." : "Laporan diterima server. Antrean lain belum terkirim."
        }
    }
}
