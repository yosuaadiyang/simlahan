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
    /// Tab aktif, lembar penyangkalan, layar koneksi saat belum masuk.
    @Published var tab: SlTab = .home
    @Published var showUnofficial = false
    @Published var showConnection = false
    @Published var showSourcesPage = false
    func openAccount() { if authenticated { tab = .account } else { showConnection = true } }
    init() {
        let storage = SecureStore()
        store = storage
        var server = UserDefaults.standard.string(forKey: "server") ?? "https://rempang.ptijs.web.id"
        var configuration = URLSessionConfiguration.ephemeral
        var fixture = false
        #if DEBUG
        // Mode contoh untuk uji UI (gambar layar CI): data fiktif lokal, tanpa jaringan.
        if SlFixture.enabled { fixture = true; server = SlFixture.server; configuration = SlFixture.configuration(); UserDefaults.standard.set(true, forKey: unofficialAckKey) }
        #endif
        self.server = server; api = NativeAPI(store: storage, server: server, configuration: configuration)
        authenticated = fixture || storage.get("refresh") != nil
        if !fixture, let cached = storage.get("catalog") { catalog = .parse(cached); resources = catalog["resources"].items.map(Resource.init) }
    }
    /// Inisial nama pengguna untuk avatar (maksimal dua huruf).
    var initials: String {
        let words = catalog["user"]["name"].text.split(separator: " ").prefix(2)
        let letters = words.compactMap(\.first).map(String.init).joined()
        return letters.isEmpty ? "?" : letters.uppercased()
    }
    /// Pesan galat yang dipahami pengguna.
    func describe(_ failure: Error) -> String {
        if let e = failure as? APIError { return e.localizedDescription }
        if let e = failure as? URLError { return e.code == .secureConnectionFailed ? "Server harus memakai HTTPS yang valid." : "Koneksi terputus. Periksa jaringan dan coba kembali. Isian tidak dikirim ulang otomatis." }
        return failure.localizedDescription
    }
    func perform(keepNotice: Bool = false, _ action: () async throws -> Void) async {
        guard !busy else { return }
        busy = true; error = ""
        if !keepNotice { notice = "" }
        defer { busy = false }
        do { try await action() }
        catch let e as APIError { error = describe(e); if e.status == 401 && store.get("refresh") == nil { authenticated = false; resources = []; catalog = .null } }
        catch { self.error = describe(error) }
    }
    /// Untuk pemuatan layar: tunggu proses lain selesai dulu agar layar baru tidak kosong.
    func performWhenIdle(_ action: () async throws -> Void) async {
        while busy && !Task.isCancelled { try? await Task.sleep(for: .milliseconds(120)) }
        guard !Task.isCancelled else { return }
        // Info "berhasil disimpan" dari layar sebelumnya tetap tampil saat layar ini memuat.
        await perform(keepNotice: true, action)
    }

    // MARK: Halaman layanan
    enum Page { case content(JSONValue, path: String), file(URL) }
    private func workflowRoute(_ path: String) -> String {
        var c = URLComponents(); c.queryItems = [URLQueryItem(name: "path", value: path)]
        return "workflow/?" + (c.percentEncodedQuery ?? "")
    }
    /// Buka satu halaman layanan; pengalihan diikuti dan berkas langsung diunduh.
    func openPage(_ path: String) async throws -> Page {
        var target = path
        for _ in 0..<6 {
            let result = try await api.call(workflowRoute(target), authenticated: authenticated)
            if !result["redirect"].text.isEmpty { target = result["redirect"].text; continue }
            if !result["download"].text.isEmpty { return .file(try await api.download(result["download"].text)) }
            return .content(result, path: target)
        }
        throw URLError(.httpTooManyRedirects)
    }
    /// Kirim formulir layanan. Halaman hasil kiriman tidak punya alamat (`path` kosong) karena tidak bisa dibuka ulang.
    func send(_ path: String, data: [String: JSONValue], files: [String: URL]) async throws -> Page {
        let result: JSONValue
        do { result = try await api.call(workflowRoute(path), method: "POST", body: .object(data), files: files, authenticated: authenticated) }
        catch let e as APIError where e.payload.guidedForm != nil { result = e.payload }
        if !result["redirect"].text.isEmpty { return try await openPage(result["redirect"].text) }
        if !result["download"].text.isEmpty { return .file(try await api.download(result["download"].text)) }
        return .content(result, path: "")
    }
    /// Jalankan tindakan samping formulir dengan isian saat ini; hasilnya selalu berkas.
    func runExtra(_ extra: JSONValue, fields: [JSONValue], values: [String: JSONValue]) async throws -> URL {
        var data = NativePayload.build(fields: fields, values: values).dictionary
        if !extra["submit"]["name"].text.isEmpty { data[extra["submit"]["name"].text] = extra["submit"]["value"] }
        guard case .file(let url) = try await send(extra["path"].text, data: data, files: [:]) else {
            throw APIError(status: 400, payload: .object(["detail": .string("Berkas belum dapat dibuat. Lengkapi isian lalu coba kembali.")]))
        }
        return url
    }
    /// Isi JSON sebuah alamat layanan (data peta, lapisan GeoJSON).
    func pageData(_ path: String) async throws -> JSONValue { try await api.call(workflowRoute(path), authenticated: authenticated)["data"] }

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
