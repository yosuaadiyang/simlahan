import Combine
import CoreLocation
import Foundation
import LocalAuthentication
import Network
import SwiftUI

let guidePath = "/akun/panduan/"
private let loiPath = "/portal/investasi/ajukan/"
let extraAttachedNotice = "Berkas dibuat dan dilampirkan ke isian."
private let incomplete = "Lengkapi isian yang ditandai."

/// Keadaan aplikasi: sesi, tumpukan layar per tab, dan semua permintaan ke server. Padanan Android: AppModel.kt.
@MainActor final class AppModel: ObservableObject {
    let store: SecureStore
    let api: NativeAPI
    @Published private(set) var server: String
    @Published private(set) var authenticated: Bool
    @Published private(set) var catalog: JSONValue = .null
    @Published private(set) var resources: [Resource] = []
    /// Kiriman sedang berjalan (simpan, kirim, hapus); pemuatan layar memakai Route.loading.
    @Published var busy = false
    @Published var error = ""
    @Published var notice = ""
    @Published var otpToken = ""
    /// Berkas unduhan yang sedang ditampilkan (pratinjau sistem), dan foto 360°.
    @Published var document: URL?
    @Published var panorama: Panorama?
    @Published var showUnofficial = false
    @Published var showSourcesPage = false
    struct Panorama: Identifiable { let id = UUID(); let file: URL; let title: String }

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
        let session = fixture || storage.get("refresh") != nil
        authenticated = session
        let lock = !fixture && UserDefaults.standard.bool(forKey: "lock")
        lockEnabled = lock; locked = lock && session
        roots = Self.freshRoots()
        if session {
            if let cached = storage.get("catalog") { apply(.parse(cached)) }
            recents = JSONValue.parse(storage.get("recents") ?? "[]").items
            outboxCount = outboxItems().count
        }
        sharingUpdates = location.$position.sink { [weak self] point in MainActor.assumeIsolated { self?.share(point) } }
        // Laporan yang tertahan terkirim sendiri begitu jaringan kembali.
        monitor.pathUpdateHandler = { [weak self] path in
            guard path.status == .satisfied else { return }
            Task { @MainActor in self?.sendWaitingReports() }
        }
        if !fixture { monitor.start(queue: DispatchQueue(label: "simlahan.jaringan")) }
    }

    // MARK: - Navigasi
    @Published private(set) var tab: SlTab = .home
    @Published private var paths: [SlTab: [StackItem]] = [:]
    private var roots: [SlTab: Route]
    let guest = LoginRoute()
    @Published var guestPath: [StackItem] = []
    /// Formulir yang terbuka di atas layar sekarang.
    @Published private(set) var form: FormRoute?

    private static func freshRoots() -> [SlTab: Route] {
        Dictionary(uniqueKeysWithValues: SlTab.allCases.map { tab -> (SlTab, Route) in
            switch tab {
            case .home: return (tab, HomeRoute())
            case .data, .services: return (tab, DataRoute())
            case .command: return (tab, CommandRoute())
            case .map: return (tab, PageRoute(kawasanPath, label: "Peta kawasan"))
            case .account: return (tab, AccountRoute())
            }
        })
    }
    var accountType: String { catalog["user"]["account_type"].text }
    var isOfficer: Bool { !["applicant", "investor"].contains(accountType) }
    var hasCommand: Bool { catalog["has_command"].flag }
    /// Tab menurut pekerjaan pengguna: petugas lapangan mendapat pusat komando, lainnya peta; pemohon mendapat layanan.
    var tabs: [SlTab] {
        SlTab.allCases.filter { tab in
            switch tab {
            case .data: return isOfficer
            case .services: return !isOfficer
            case .command: return isOfficer && hasCommand
            case .map: return !isOfficer || !hasCommand
            default: return true
            }
        }
    }
    func root(_ tab: SlTab) -> Route { roots[tab]! }
    func path(_ tab: SlTab) -> Binding<[StackItem]> {
        Binding(get: { self.paths[tab] ?? [] }, set: { new in
            for item in self.paths[tab] ?? [] where !new.contains(item) { item.route.job?.cancel() }
            self.paths[tab] = new
        })
    }
    private var stack: [Route] {
        get { authenticated ? [root(tab)] + (paths[tab] ?? []).map(\.route) : [guest] + guestPath.map(\.route) }
        set {
            let items = newValue.dropFirst().map(StackItem.init)
            if authenticated { paths[tab] = items } else { guestPath = items }
        }
    }
    var current: Route { stack.last! }
    private var allRoutes: [Route] { Array(roots.values) + paths.values.flatMap { $0.map(\.route) } + [guest] + guestPath.map(\.route) }

    func push(_ route: Route) { stack.append(route) }
    private func remove(_ route: Route) {
        route.job?.cancel()
        for tab in paths.keys { paths[tab]?.removeAll { $0.route === route } }
        guestPath.removeAll { $0.route === route }
    }
    /// Alamat yang ternyata bukan layar (berkas, formulir, pindah tempat): tarik layarnya setelah animasi masuknya selesai.
    private func retire(_ route: Route) async {
        let left = 0.6 - Date().timeIntervalSince(route.opened)
        if left > 0 { try? await Task.sleep(for: .seconds(left)) }
        remove(route)
    }
    private func pop(to route: Route) { if let index = stack.firstIndex(where: { $0 === route }) { stack = Array(stack[...index]) } }
    /// Ketuk tab: pindah; ketuk tab yang aktif: kembali ke akar, lalu ke atas daftar.
    func select(_ tab: SlTab) {
        if tab != self.tab { self.tab = tab } else if !(paths[tab] ?? []).isEmpty { paths[tab] = [] } else { slScrollToTop() }
    }
    private func markStale() { for route in allRoutes { route.stale = true } }

    /// Ikuti tautan dari server: layar native, berkas, atau halaman.
    func follow(_ link: JSONValue, label: String? = nil) {
        let label = label ?? (link["label"].text.isEmpty ? link["title"].text : link["label"].text)
        if link["open"] != .null, openNative(link["open"], label: label) { return }
        guard !link["path"].text.isEmpty else { return }
        if link["download"].flag { openFile(link["path"].text) } else { openPage(link["path"].text, label: label) }
    }
    @discardableResult private func openNative(_ target: JSONValue, label: String = "") -> Bool {
        let key = target["key"].text
        let resource = resources.first { $0.key == key } ?? (key.isEmpty ? nil : Resource(target))
        func texts(_ value: JSONValue) -> [String: String] { value.dictionary.mapValues(\.text) }
        switch target["screen"].text {
        case "login": if authenticated { return false } else { guestPath = [] }
        case "command": if tabs.contains(.command) { tab = .command } else { return false }
        case "data": tab = isOfficer ? .data : .services
        case "module": push(ModuleRoute(target["module"].text))
        case "records":
            guard let resource else { return false }
            push(RecordsRoute(resource, label: label, filters: texts(target["filters"]), query: target["query"].text))
        case "record":
            guard let resource else { return false }
            push(RecordRoute(resource, id: target["id"].text, label: label))
        case "new":
            guard let resource else { return false }
            newRecord(resource, initial: texts(target["initial"]))
        default: return false
        }
        return true
    }
    func openPage(_ path: String, label: String = "") {
        guard slBasePath(path) == loiPath else { push(PageRoute(path, label: label)); return }
        // Surat minat: formulirnya langsung naik sebagai lembar di atas layar sekarang.
        Task {
            var arrival: Arrival?
            await perform { arrival = try await page(path) }
            guard let arrival else { return }
            if let form = guided(arrival.payload) { show(arrival.messages); present(form, origin: nil) } else { push(PageRoute(path, label: label)) }
        }
    }
    /// Pintasan ikon aplikasi: peta, data, atau lapangan.
    func openShortcut(_ name: String) {
        guard let wanted = SlTab(rawValue: name) else { return }
        if authenticated && tabs.contains(wanted) { tab = wanted }
        else if wanted == .map { if authenticated { tab = .home }; openPage(kawasanPath, label: "Peta kawasan") }
    }

    // MARK: - Memuat layar
    /// Pesan galat yang dipahami pengguna.
    func describe(_ failure: Error) -> String {
        if let e = failure as? APIError { return e.localizedDescription }
        if let e = failure as? URLError { return e.code == .secureConnectionFailed ? "Server harus memakai HTTPS yang valid." : "Koneksi terputus. Periksa jaringan lalu coba kembali." }
        return failure.localizedDescription
    }
    private func expired(_ failure: Error) -> Bool { (failure as? APIError)?.status == 401 && authenticated && store.get("refresh") == nil }
    /// Kiriman yang mengunci tombol sampai selesai.
    func perform(_ action: () async throws -> Void) async {
        guard !busy else { return }
        busy = true; error = ""; notice = ""
        defer { busy = false }
        do { try await action() } catch is CancellationError {} catch { self.error = describe(error); if expired(error) { signedOut() } }
    }
    func task(_ action: @escaping () async throws -> Void) { Task { await perform(action) } }
    @discardableResult private func load(_ route: Route, _ action: @escaping () async throws -> Void) -> Task<Void, Never> {
        route.job?.cancel()
        route.loading = true; route.failure = ""; route.turn += 1
        let turn = route.turn
        let job = Task {
            do { try await action(); if route.turn == turn { route.stale = false } }
            catch {
                if route.turn == turn && !Task.isCancelled && !(error is CancellationError) {
                    if expired(error) { signedOut() }
                    else if route.hasContent { route.stale = false; self.error = describe(error) } else { route.failure = describe(error) }
                }
            }
            if route.turn == turn { route.loading = false }
        }
        route.job = job
        return job
    }
    /// Layar tampil: ambil isinya bila belum ada atau sudah usang.
    func appear(_ route: Route) {
        let empty = !route.hasContent || (route is CommandRoute && command == .null)
        if !route.loading && route.failure.isEmpty && (route.stale || empty) { refresh(route) }
    }
    @discardableResult func refresh(_ route: Route) -> Task<Void, Never>? {
        switch route {
        case let route as HomeRoute:
            return load(route) { [self] in
                if route.content == .null, let cached = store.get("home") { route.content = .parse(cached) }
                try await loadCatalog()
                route.content = try await api.call("home/")
                try? store.put("home", route.content.text)
            }
        case is DataRoute, is ModuleRoute, is AccountRoute:
            if authenticated { return load(route) { [self] in try await loadCatalog() } }
        case is CommandRoute: return load(route) { [self] in try await loadCommand() }
        case let route as ResultRoute where !route.kept:
            return load(route) { [self] in
                let path = route.path
                let result = try await api.call(commandAddress(path))
                if !result["download"].text.isEmpty { let file = try await api.download(result["download"].text); await retire(route); document = file }
                else if route.path == path { route.data = result }
            }
        case let route as PageRoute where !route.kept:
            return load(route) { [self] in try await arrive(route, try await page(route.address)) }
        case let route as RecordsRoute:
            return load(route) { [self] in
                let query = route.query
                let data = try await api.call(route.address(1))
                if route.query == query { route.data = data; route.page = 1 }
            }
        case let route as RecordRoute:
            return load(route) { [self] in
                route.data = try await api.call(route.path)
                route.process?.stale = true
                remember(route.title, kind: route.resource.label, link: ["open": .object(["screen": .string("record"), "key": .string(route.resource.key), "label": .string(route.resource.label),
                                                                                        "module": .string(route.resource.module), "id": .string(route.recordId)])])
            }
        case let route as FormRoute where route.kind == .record && !route.hasContent:
            return load(route) { [self] in fill(route, try await api.call(route.recordPath)) }
        default: break
        }
        route.stale = false
        return nil
    }
    /// Ganti isi di tempat (tab, saringan, nomor halaman) tanpa menambah tumpukan.
    func turn(_ route: PageRoute, to path: String) { route.target = path; refresh(route) }
    func turn(_ route: ResultRoute, to path: String) { route.path = path; refresh(route) }
    /// Halaman berikutnya ditambahkan ke daftar (gulir tanpa batas).
    func loadMore(_ route: RecordsRoute) {
        guard !route.loading, !route.loadingMore, route.data["has_next"].flag else { return }
        let before = route.data, next = route.page + 1
        route.loadingMore = true
        Task {
            defer { route.loadingMore = false }
            do {
                let result = try await api.call(route.address(next))
                guard route.data == before else { return }
                route.data = .object(result.dictionary.merging(["results": .array(before["results"].items + result["results"].items)]) { _, new in new })
                route.page = next
            } catch { self.error = describe(error) }
        }
    }
    func openProcess(_ route: RecordRoute) {
        if route.process == nil, !route.data["process"].text.isEmpty { route.process = PageRoute(route.data["process"].text, label: route.title) }
        if let process = route.process { appear(process) }
    }

    // MARK: - Halaman layanan
    /// Halaman, berkas, atau layar native di ujung sebuah alamat; pengalihan diikuti.
    private struct Arrival { let target: String, payload: JSONValue, messages: [JSONValue] }
    private func request(_ path: String, method: String = "GET", data: JSONValue? = nil, files: [String: URL] = [:]) async throws -> JSONValue {
        // `hasil=1`: pesan hasil kiriman ikut di jawabannya, tidak menunggu halaman berikutnya.
        try await api.call("workflow/?" + slQuery((method == "GET" ? [] : [("hasil", "1")]) + [("path", path)]), method: method, body: data, files: files, authenticated: authenticated)
    }
    private func page(_ target: String) async throws -> Arrival {
        var current = target, result = try await request(target)
        var messages = result["messages"].items, remaining = 6
        while !result["redirect"].text.isEmpty, result["open"] == .null, remaining > 0 {
            remaining -= 1; current = result["redirect"].text
            result = try await request(current)
            messages += result["messages"].items
        }
        return Arrival(target: current, payload: result, messages: messages)
    }
    private func guided(_ page: JSONValue) -> JSONValue? {
        let forms = page["forms"].items.filter { !$0["steps"].items.isEmpty }
        return forms.count == 1 ? forms[0] : nil
    }
    private func arrive(_ route: PageRoute, _ arrival: Arrival) async throws {
        let result = arrival.payload
        show(arrival.messages)
        if !result["download"].text.isEmpty { let file = try await api.download(result["download"].text); await retire(route); document = file; return }
        if result["open"] != .null { await retire(route); openNative(result["open"]); return }
        if result["screen"]["name"].text == "kawasan-map", let content = try await kawasan(result["screen"]["data"].text) {
            route.target = arrival.target
            route.view.open(content, focus: result["screen"]["focus"].text, page: slBasePath(arrival.target))
            route.kawasan = content
            return
        }
        // Formulir bertahap satu-satunya di halaman (LoI): langsung dibuka tanpa halaman pengantar.
        if let form = guided(result) { await retire(route); present(form, origin: nil); return }
        route.target = arrival.target; route.page = result
        if authenticated, stack.contains(where: { $0 === route }) { remember(route.title, kind: "Layanan", link: ["path": .string(arrival.target)]) }
    }
    /// Isi layar peta; tanpa lot (atau server lama) halaman ringkasnya yang tampil.
    private func kawasan(_ path: String) async throws -> KawasanData? {
        do { let data = KawasanData(try await pageData(path)); return data.lots.isEmpty ? nil : data } catch is APIError { return nil }
    }
    /// Isi JSON sebuah alamat layanan (data peta, lapisan GeoJSON).
    func pageData(_ path: String) async throws -> JSONValue { try await request(path)["data"] }
    /// Lapisan peta lapangan.
    func commandLayer(_ path: String) async throws -> JSONValue { try await api.call("rpc/?" + slQuery([("path", path)])) }
    private func file(_ path: String) async throws -> URL {
        let result = try await request(path)
        guard !result["download"].text.isEmpty else { throw notReady("Berkas belum tersedia. Muat ulang halamannya lalu coba kembali.") }
        return try await api.download(result["download"].text)
    }
    private func notReady(_ text: String) -> APIError { APIError(status: 400, payload: .object(["detail": .string(text)])) }
    func openFile(_ path: String) { task { [self] in document = try await file(path) } }
    func openPanorama(_ path: String, title: String) {
        task { [self] in panorama = Panorama(file: try await file(path), title: title.isEmpty ? "Foto 360°" : title) }
    }
    /// Unduhan pada rincian data: foto 360°, ekspor komando, atau lampiran.
    func openDownload(_ entry: JSONValue, title: String) {
        let path = entry["path"].text
        if path.contains("/foto-360/") { openPanorama(path, title: title) }
        else if entry["transport"].text == "rpc" { task { [self] in document = try await api.download(try await commandLayer(path)["download"].text) } }
        else { openFile(path) }
    }
    /// Gambar di dalam halaman; berkasnya disimpan sementara selama aplikasi terbuka.
    private var images: [String: URL] = [:]
    func image(_ path: String) async -> URL? {
        if let ready = images[path], FileManager.default.fileExists(atPath: ready.path) { return ready }
        guard let loaded = try? await file(path) else { return nil }
        images[path] = loaded
        return loaded
    }
    private func show(_ messages: [JSONValue]) {
        func joined(_ problem: Bool) -> String { messages.filter { ["danger", "warning"].contains($0["tone"].text) == problem }.map { $0["text"].text }.joined(separator: "\n") }
        if !joined(true).isEmpty { error = joined(true) } else if !joined(false).isEmpty { notice = joined(false) }
    }

    // MARK: - Terakhir dibuka
    @Published private(set) var recents: [JSONValue] = []
    private func remember(_ title: String, kind: String, link: [String: JSONValue]) {
        guard !title.isEmpty else { return }
        let entry = JSONValue.object(link.merging(["title": .string(title), "kind": .string(kind)]) { old, _ in old })
        let others = recents.filter { $0["path"] != entry["path"] || $0["open"]["key"] != entry["open"]["key"] || $0["open"]["id"] != entry["open"]["id"] }
        recents = Array(([entry] + others).prefix(8))
        try? store.put("recents", JSONValue.array(recents).text)
    }

    // MARK: - Sesi
    private func apply(_ value: JSONValue) {
        catalog = value; resources = value["resources"].items.map(Resource.init)
        if !tabs.contains(tab) { tab = .home }
    }
    private func loadCatalog() async throws {
        apply(try await api.call("catalog/"))
        try? store.put("catalog", catalog.text)
    }
    private func signedOut() {
        if sharing { location.stopTracking(); sharing = false }
        sharingNote = ""; command = .null; commandFiles = [:]
        for route in allRoutes { route.job?.cancel() }
        paths = [:]; roots = Self.freshRoots(); guestPath = []; tab = .home; form = nil
        catalog = .null; resources = []; recents = []; document = nil; panorama = nil; images = [:]; outboxCount = 0; locked = false
        authenticated = false
    }
    func login(username: String, password: String, code: String) async {
        await perform {
            let json = otpToken.isEmpty ? try await api.call("auth/login/", method: "POST", body: .object(["username": .string(username), "password": .string(password)]), authenticated: false)
                : try await api.call("auth/otp/", method: "POST", body: .object(["otp_token": .string(otpToken), "code": .string(code)]), authenticated: false)
            if json["otp_required"].flag { otpToken = json["otp_token"].text; notice = "Kode dikirim ke " + json["email"].text; return }
            try await api.remember(json); otpToken = ""
            try await loadCatalog()
            recents = JSONValue.parse(store.get("recents") ?? "[]").items; outboxCount = outboxItems().count
            paths = [:]; roots = Self.freshRoots(); tab = .home; guestPath = []; authenticated = true
        }
    }
    func changeServer(_ input: String) async {
        await perform {
            let normalized = try ServerAddress.normalize(input)
            if normalized != server { try await api.setServer(normalized); server = normalized; otpToken = ""; signedOut() }
            notice = "Alamat server disimpan."
        }
    }
    func changePassword(old: String, new: String) async {
        await perform {
            try await api.remember(try await api.call("auth/password/", method: "POST", body: .object(["old_password": .string(old), "new_password": .string(new)])))
            notice = "Kata sandi diperbarui. Sesi lama telah dicabut."
        }
    }
    func deleteAccount(password: String, reason: String) async {
        await perform {
            _ = try await api.call("auth/hapus-akun/", method: "POST", body: .object(["password": .string(password), "reason": .string(reason)]))
            discardOutboxFiles(); await api.forgetSession(); otpToken = ""; signedOut()
            notice = "Permintaan hapus akun diterima. Akun sudah dikunci dan akan dihapus petugas."
        }
    }
    func logout() async { await perform { discardOutboxFiles(); await api.logout(); signedOut() } }

    // MARK: - Kunci layar
    /// Buka aplikasi dengan Face ID, Touch ID, atau kode sandi iPhone.
    @Published private(set) var lockEnabled: Bool
    @Published private(set) var locked: Bool
    private var leftAt: Date?
    /// Perangkat punya kode sandi, jadi kunci aplikasi bisa dipakai.
    var canLock: Bool { LAContext().canEvaluatePolicy(.deviceOwnerAuthentication, error: nil) }
    func confirmOwner() async -> Bool {
        let context = LAContext()
        // Tanpa kode sandi perangkat langsung dianggap lolos supaya pengguna tidak terkunci di luar.
        guard context.canEvaluatePolicy(.deviceOwnerAuthentication, error: nil) else { return true }
        return (try? await context.evaluatePolicy(.deviceOwnerAuthentication, localizedReason: "Buka data SimLahan di perangkat ini.")) ?? false
    }
    func setLock(_ on: Bool) async { if await confirmOwner() { lockEnabled = on; UserDefaults.standard.set(on, forKey: "lock") } }
    func unlock() async { if await confirmOwner() { locked = false } }
    func enterBackground() {
        leftAt = Date()
        if sharing { stopSharing("Berhenti karena aplikasi ditinggalkan. Nyalakan lagi bila perlu.") }
        if let form, form.form.isEdited { saveDraft(form) }
    }
    func enterForeground() {
        if let leftAt, lockEnabled, authenticated, Date().timeIntervalSince(leftAt) > 60 { locked = true }
        leftAt = nil
    }

    // MARK: - Data
    private var pendingInitial: [String: String] = [:]
    func newRecord(_ resource: Resource, initial: [String: String] = [:]) {
        pendingInitial = initial
        open(FormRoute(.record, resource: resource))
    }
    func editRecord(_ route: RecordRoute) {
        let form = FormRoute(.record, resource: route.resource, recordId: route.recordId)
        if !route.data["fields"].items.isEmpty && !route.stale { fill(form, route.data) }
        open(form)
    }
    private func open(_ route: FormRoute) { error = ""; form = route; appear(route) }
    private func fill(_ route: FormRoute, _ schema: JSONValue) {
        route.form = NativeForm(schema)
        if route.recordId == nil {
            for (name, value) in pendingInitial where route.form.values[name] != nil { route.form.values[name] = .string(value) }
            pendingInitial = [:]
        }
        if route.actionName == nil { loadDraft(route) }
    }
    func openAction(_ route: RecordRoute, name: String) {
        task { [self] in
            let form = FormRoute(.record, resource: route.resource, recordId: route.recordId, action: name)
            form.form = NativeForm(try await api.call(form.recordPath))
            if form.form.visibleFields.isEmpty && form.form.raw["readonly"].items.isEmpty { try await save(form) } else { self.form = form }
        }
    }
    private func save(_ route: FormRoute) async throws {
        let result: JSONValue
        do { result = try await api.call(route.recordPath, method: "POST", body: route.form.payload(button: .null), files: route.form.attachments) }
        catch let e as APIError where e.status == 400 && !e.payload["fields"].items.isEmpty { error = route.form.reject(e.payload); return }
        if result["requires_input"].flag { route.form = NativeForm(result); form = route; return }
        let file = result["download"].text.isEmpty ? nil : try await api.download(result["download"].text)
        store.remove(route.draftKey); markStale(); form = nil
        if route.recordId == nil, let resource = route.resource, !result["id"].text.isEmpty { push(RecordRoute(resource, id: result["id"].text)) }
        notice = result["detail"].text.isEmpty ? "Data berhasil disimpan." : result["detail"].text
        if let file { deliver(file) }
    }
    func delete(_ route: RecordRoute) {
        task { [self] in
            _ = try await api.call(route.path, method: "DELETE")
            store.remove("draft:" + route.path)
            recents.removeAll { $0["open"]["key"].text == route.resource.key && $0["open"]["id"].text == route.recordId }
            try? store.put("recents", JSONValue.array(recents).text)
            markStale(); remove(route); notice = "Data berhasil dihapus."
        }
    }
    /// Berkas ditampilkan setelah lembar formulir selesai turun; iOS menolak dua lembar sekaligus.
    private func deliver(_ file: URL) { Task { try? await Task.sleep(for: .milliseconds(700)); document = file } }

    // MARK: - Draf
    func saveDraft(_ route: FormRoute) { if route.hasContent && route.kind != .command { try? store.put(route.draftKey, route.form.draft.text) } }
    private func loadDraft(_ route: FormRoute) {
        guard route.kind != .command, let draft = store.get(route.draftKey) else { return }
        route.form.restore(JSONValue.parse(draft)); notice = "Draf sebelumnya dimuat."
    }
    /// Tutup formulir; `keep` menyimpan isiannya sebagai draf.
    func closeForm(keep: Bool) {
        guard let route = form, !busy else { return }
        if keep { saveDraft(route) } else { store.remove(route.draftKey) }
        route.job?.cancel(); form = nil; error = ""
        if keep { notice = "Draf tersimpan di perangkat ini." }
    }
    /// Lembar ditutup dengan usapan (hanya mungkin bila belum ada isian yang berubah).
    func formDismissed() { form?.job?.cancel(); form = nil }

    // MARK: - Mengirim formulir
    /// Tombol formulir di halaman: langsung dikirim bila tidak ada isian, selain itu tampil sebagai lembar.
    func present(_ form: JSONValue, origin: PageRoute?) {
        guard !busy else { return }
        let route = FormRoute(.page, origin: origin)
        route.form = NativeForm(form)
        if route.form.visibleFields.isEmpty { submit(route); return }
        loadDraft(route); error = ""; self.form = route
    }
    func submit(_ route: FormRoute) {
        guard !busy else { return }
        guard route.form.readyToSubmit() else { error = incomplete; return }
        if !route.form.steps.isEmpty { saveDraft(route) }
        task { [self] in
            switch route.kind {
            case .record: try await save(route)
            case .page: try await submitPage(route)
            case .command: try await submitCommand(route)
            }
        }
    }
    /// Isian LoI bisa tertunda berhari-hari menunggu tanda tangan, jadi draf disimpan tiap pindah langkah.
    func nextStep(_ route: FormRoute) { saveDraft(route); error = route.form.next() ? "" : incomplete }
    func openStep(_ route: FormRoute, _ index: Int) { saveDraft(route); error = ""; route.form.open(index) }
    /// Tindakan samping formulir (unduh surat, buat peta area): formulir tetap terbuka.
    func runExtra(_ extra: JSONValue, _ route: FormRoute) {
        if !route.form.steps.isEmpty { saveDraft(route) }
        task { [self] in
            let method = extra["method"].text.isEmpty ? "POST" : extra["method"].text
            let result = try await request(extra["path"].text, method: method, data: route.form.payload(button: extra["submit"]))
            guard !result["download"].text.isEmpty else { throw notReady("Berkas belum dapat dibuat. Lengkapi isian lalu coba kembali.") }
            let file = try await api.download(result["download"].text)
            if extra["attach"].text.isEmpty { document = file } else { route.form.attachments[extra["attach"].text] = file; notice = extraAttachedNotice }
        }
    }
    private func submitPage(_ route: FormRoute) async throws {
        let schema = route.form.raw, path = schema["path"].text
        let from = route.origin.flatMap { origin in stack.contains { $0 === origin } ? origin : nil } ?? stack.last { $0 is PageRoute } as? PageRoute
        if schema["method"].text == "GET" {
            let target = slSearchAddress(schema, values: route.form.values)
            form = nil
            if let from, from.same(target) { turn(from, to: target) } else { openPage(target, label: route.form.title) }
            return
        }
        let first: JSONValue
        do { first = try await request(path, method: "POST", data: route.form.payload(button: schema["submit"]), files: route.form.attachments) }
        // Halaman yang menolak (batas percobaan, LoI keliru) tetap berupa halaman lengkap.
        catch let e as APIError where !e.payload["forms"].items.isEmpty || !e.payload["paragraphs"].items.isEmpty { first = e.payload }
        if !first["download"].text.isEmpty { let file = try await api.download(first["download"].text); form = nil; deliver(file); return }
        guard !first["redirect"].text.isEmpty else {
            let again = first["forms"].items.first { slBasePath($0["path"].text) == slBasePath(path) && $0["title"].text == route.form.title && $0["has_errors"].flag }
            if let again { error = route.form.reject(again); return }
            store.remove(route.draftKey); markStale(); form = nil
            if !first["detail"].text.isEmpty && first["blocks"].items.isEmpty { notice = first["detail"].text } else { push(PageRoute(path, label: route.form.title, page: first, kept: true)) }
            return
        }
        store.remove(route.draftKey); markStale(); form = nil
        show(first["messages"].items)
        let target = first["redirect"].text, native = first["open"]
        if native != .null {
            let same = stack.last { ($0 as? RecordRoute).map { $0.recordId == native["id"].text && $0.resource.key == native["key"].text } ?? false }
            if let same { pop(to: same) }
            else if native["screen"].text != "records" || !stack.contains(where: { ($0 as? RecordsRoute)?.resource.key == native["key"].text }) { openNative(native) }
            return
        }
        // Beranda pemohon adalah isi halaman akun portal; tidak dibuka dua kali.
        if authenticated && !isOfficer && slBasePath(target) == "/portal/akun/" { stack = Array(stack.prefix(1)); tab = .home; stack = Array(stack.prefix(1)); refresh(current); return }
        if let existing = stack.last(where: { ($0 as? PageRoute)?.same(target) ?? false }) as? PageRoute { pop(to: existing); turn(existing, to: target) }
        else if let record = current as? RecordRoute, let process = record.process, process.same(target) { turn(process, to: target); refresh(record) }
        else { openPage(target) }
    }

    // MARK: - Pusat komando
    @Published private(set) var command: JSONValue = .null
    private var commandFiles: [String: URL] = [:]
    private func loadCommand() async throws {
        if command == .null, let cached = store.get("command").map(JSONValue.parse), cached["menu"] != .null { command = cached }
        do { command = try await api.call("command/"); try? store.put("command", command.text) }
        catch let e as URLError where e.code != .cancelled {
            if command == .null { throw e }
            notice = "Mode luring. Laporan disimpan di perangkat dan dikirim saat jaringan kembali."
        }
        outboxCount = outboxItems().count
    }
    /// `blok=1` meminta jawaban sebagai blok native; tanpa itu server memberi data mentah untuk aplikasi lama.
    private func commandAddress(_ path: String) -> String {
        let parts = URLComponents(string: path)
        return "rpc/?" + slQuery([("blok", "1"), ("path", parts?.path ?? path)] + (parts?.queryItems ?? []).map { ($0.name, $0.value ?? "") })
    }
    private func commandForm(_ title: String) -> JSONValue? { command["forms"].items.first { $0["title"].text == title } }
    private func commandRead(_ key: String) -> JSONValue? { command["reads"].items.first { $0["key"].text == key } }
    func openCommandForm(_ title: String) { if let form = commandForm(title) { presentCommand(form) } }
    /// Satu pilihan di layar Lapangan: bacaan beserta formulir tambah dan ekspornya, atau formulir.
    func openMenu(_ item: JSONValue) {
        if !item["form"].text.isEmpty { openCommandForm(item["form"].text); return }
        guard let entry = commandRead(item["read"].text) else { return }
        let form = entry["form"]
        let values = Dictionary(form["fields"].items.map { ($0["name"].text, $0["value"]) }, uniquingKeysWith: { first, _ in first })
        push(ResultRoute(item["label"].text, path: form == .null ? entry["path"].text : slSearchAddress(form, values: values), form: form, add: item["add"].items.compactMap { commandForm($0.text) },
                         addLabel: item["add_label"].text.isEmpty ? "Tambah" : item["add_label"].text,
                         more: item["more"].items.compactMap { other in commandRead(other["read"].text).map { .object($0.dictionary.merging(["label": other["label"]]) { _, new in new }) } }))
    }
    func openRead(_ path: String, title: String) { push(ResultRoute(title, path: path)) }
    func openCommandRead(_ entry: JSONValue) { if entry["form"] != .null { presentCommand(entry["form"]) } else { openRead(entry["path"].text, title: entry["label"].text) } }
    func presentCommand(_ form: JSONValue) {
        guard !busy else { return }
        let route = FormRoute(.command)
        let fields = form["fields"].items.map { field -> JSONValue in
            switch field["name"].text {
            case "client_id": .object(field.dictionary.merging(["value": .string(UUID().uuidString)]) { _, new in new })
            case "waktu": .object(field.dictionary.merging(["value": .string(ISO8601DateFormatter().string(from: Date()))]) { _, new in new })
            default: field
            }
        }
        route.form = NativeForm(.object(form.dictionary.merging(["fields": .array(fields)]) { _, new in new }))
        if form["reuse_files"].flag { route.form.attachments = commandFiles }
        if route.form.visibleFields.isEmpty && !route.form.emergency { submit(route) } else { error = ""; self.form = route }
    }
    private func submitCommand(_ route: FormRoute) async throws {
        let schema = route.form.raw, title = route.form.title, post = schema["method"].text != "GET"
        let data = route.form.payload(button: schema["submit"]), files = route.form.sentFiles
        let target = post ? schema["path"].text : slSearchAddress(schema, values: route.form.values)
        do {
            commandFiles = files
            let result = try await api.call(commandAddress(target), method: post ? "POST" : "GET", body: post ? data : nil, files: post ? files : [:])
            let file = result["download"].text.isEmpty ? nil : try await api.download(result["download"].text)
            form = nil
            if let file { deliver(file); return }
            if post { markStale() }
            // Jawaban singkat cukup sebagai pesan; hasil yang bisa dibaca mendapat layar sendiri.
            if result["blocks"] != .null { push(ResultRoute(title, path: target, data: result, kept: post)) }
            else { notice = result["detail"].text.isEmpty ? title + ": terkirim." : result["detail"].text }
        } catch let e as URLError {
            guard schema["offline_safe"].flag, [.notConnectedToInternet, .timedOut, .networkConnectionLost, .cannotConnectToHost, .cannotFindHost, .dataNotAllowed].contains(e.code) else { throw e }
            try queueReport(path: target, title: title, data: data, files: files)
            form = nil
            if route.form.emergency { error = "SOS BELUM terkirim. Periksa jaringan atau hubungi koordinator langsung. SOS dikirim otomatis saat jaringan kembali." }
            else { notice = "Belum ada jaringan. Laporan disimpan dan dikirim otomatis saat jaringan kembali." }
        }
    }

    // MARK: - Antrean laporan
    @Published private(set) var outboxCount = 0
    private let monitor = NWPathMonitor()
    func outboxItems() -> [JSONValue] { JSONValue.parse(store.get("outbox") ?? "[]").items }
    private func saveOutbox(_ queue: [JSONValue]) throws { try store.put("outbox", JSONValue.array(queue).text); outboxCount = queue.count }
    private func discardFiles(_ item: JSONValue) { for file in item["files"].dictionary.values { try? FileManager.default.removeItem(atPath: file.text) } }
    private func discardOutboxFiles() { outboxItems().forEach(discardFiles) }
    private func queueReport(path: String, title: String, data: JSONValue, files: [String: URL]) throws {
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
        try saveOutbox(outboxItems().filter { $0["id"].text != id } + [.object(["id": .string(id), "title": .string(title), "path": .string(path), "data": data, "files": .object(saved)])])
    }
    func discardReport(_ id: String) {
        task { [self] in
            let queue = outboxItems()
            queue.filter { $0["id"].text == id }.forEach(discardFiles)
            try saveOutbox(queue.filter { $0["id"].text != id })
            notice = "Laporan dihapus dari antrean perangkat."
        }
    }
    private func sendWaitingReports() { if authenticated && outboxCount > 0 && !busy { sendReports() } }
    func sendReports(_ id: String? = nil) {
        task { [self] in
            var queue = outboxItems()
            while let index = queue.firstIndex(where: { id == nil || $0["id"].text == id }) {
                let item = queue[index]
                let files = item["files"].dictionary.mapValues { URL(fileURLWithPath: $0.text) }
                guard files.values.allSatisfy({ FileManager.default.fileExists(atPath: $0.path) }) else {
                    throw notReady("Lampiran antrean tidak tersedia. Hapus laporan yang rusak lalu isi ulang.")
                }
                _ = try await commandPost(item["path"].text, item["data"], files: files)
                queue.remove(at: index); try saveOutbox(queue); discardFiles(item)
                if id != nil { break }
            }
            notice = outboxCount == 0 ? "Semua laporan tertunda sudah terkirim." : "Laporan terkirim. \(outboxCount) laporan masih menunggu."
        }
    }
    private func commandPost(_ path: String, _ data: JSONValue, files: [String: URL] = [:]) async throws -> JSONValue {
        try await api.call("rpc/?" + slQuery([("path", path)]), method: "POST", body: data, files: files)
    }

    // MARK: - Chat
    func chat(_ channel: String) async throws -> [JSONValue] {
        try await api.call("rpc/?" + slQuery([("path", command["urls"]["chat"].text), ("kanal", channel)]))["results"].items
    }
    func sendChat(_ text: String, channel: String) async throws {
        _ = try await commandPost(command["urls"]["chat"].text, .object(["pesan": .string(text), "kanal": .string(channel)]))
    }

    // MARK: - Berbagi posisi
    /// Posisi dibagikan ke koordinator: tetap berjalan saat berpindah layar, berhenti saat aplikasi ditinggalkan.
    @Published private(set) var sharing = false
    @Published private(set) var sharingNote = ""
    private let location = NativeLocation()
    private var sharingUpdates: AnyCancellable?
    private var lastShared = Date.distantPast
    private var pendingPosition: Task<Void, Never>?
    func startSharing() {
        lastShared = .distantPast
        location.startTracking()
        sharing = !location.message.hasPrefix("Izin")
        sharingNote = sharing ? "Menunggu lokasi perangkat…" : location.message
    }
    /// Server juga menghapus posisi yang tidak aktif.
    func stopSharing(_ note: String = "Berbagi posisi dihentikan.") {
        sharingNote = note
        guard sharing else { return }
        location.stopTracking(); sharing = false
        sendPosition(.object(["stop": .string("1")]))
    }
    private func share(_ point: CLLocationCoordinate2D?) {
        guard sharing, let point, Date().timeIntervalSince(lastShared) >= 15 else { return }
        lastShared = Date(); sharingNote = "Posisi sedang dibagikan."
        sendPosition(.object(["lat": .number(point.latitude), "lng": .number(point.longitude), "accuracy": .number(location.accuracy)]))
    }
    private func sendPosition(_ data: JSONValue) {
        let owner = store.owner, path = command["urls"]["position"].text, previous = pendingPosition
        guard !path.isEmpty else { return }
        pendingPosition = Task {
            await previous?.value
            guard store.owner == owner, authenticated else { return }
            do { _ = try await commandPost(path, data) } catch { if sharing { sharingNote = "Posisi belum terkirim. Periksa jaringan." } }
        }
    }
}

extension PageRoute {
    /// Alamat halaman; di peta termasuk lot yang dipilih supaya kembali ke lot yang sama.
    var address: String {
        guard kawasan != nil, let lot = view.selected else { return target }
        return slBasePath(target) + "?" + slQuery([("lot", lot)])
    }
}
