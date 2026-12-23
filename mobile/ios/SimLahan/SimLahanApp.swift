import SwiftUI

@main @MainActor struct SimLahanApp: App {
    @StateObject private var model = AppModel()
    var body: some Scene {
        WindowGroup {
            RootView().environmentObject(model).tint(SlColor.primary)
                .task { await model.restore() }
                #if DEBUG
                .preferredColorScheme(SlFixture.dark ? .dark : nil)
                #endif
        }
    }
}

/// Akar aplikasi: TabView sistem (Beranda, Data, Lapangan, Akun) setelah masuk; NavigationStack masuk sebelum itu.
struct RootView: View {
    @EnvironmentObject private var model: AppModel
    @AppStorage(unofficialAckKey) private var acknowledged = false
    var body: some View {
        Group {
            if model.authenticated {
                TabView(selection: $model.tab) {
                    ForEach(SlTab.allCases) { tab in
                        NavigationStack { TabRoot(tab: tab) }
                            .tabItem { Label(tab.label, systemImage: tab.icon.symbol) }
                            .tag(tab)
                            .accessibilityIdentifier("tab." + tab.rawValue)
                    }
                }
            } else {
                NavigationStack { LoginView() }
            }
        }
        .onAppear { if !acknowledged { model.showUnofficial = true } }
        .sheet(isPresented: $model.showUnofficial) {
            UnofficialSourcesSheet(
                acknowledge: { acknowledged = true; model.showUnofficial = false },
                allSources: { acknowledged = true; model.showUnofficial = false; model.showSourcesPage = true })
                .interactiveDismissDisabled(!acknowledged)
        }
        .fullScreenCover(isPresented: $model.showSourcesPage) { OfficialSourcesPage { model.showSourcesPage = false } }
    }
}

private struct TabRoot: View {
    let tab: SlTab
    var body: some View {
        switch tab {
        case .home, .modules, .field: ModuleList(tab: tab)
        case .account: AccountView().slChrome(SlTab.account.title, large: true)
        }
    }
}

/// Halaman masuk: ikon aplikasi, isian dalam daftar bergrup, tombol utama besar.
struct LoginView: View {
    @EnvironmentObject private var model: AppModel
    @State private var username = ""
    @State private var password = ""
    @State private var code = ""
    @State private var reveal = false
    private var canSubmit: Bool { !model.busy && (model.otpToken.isEmpty ? !username.isEmpty && !password.isEmpty : !code.isEmpty) }
    private var serverHost: String { URL(string: model.server)?.host ?? model.server }
    private func submit() {
        guard canSubmit else { return }
        Task { await model.login(username: username, password: password, code: code); if model.authenticated || !model.otpToken.isEmpty { password = "" } }
    }
    var body: some View {
        List {
            Section {
                VStack(spacing: 10) {
                    SlLogo(size: 76).shadow(color: .black.opacity(0.15), radius: 8, y: 4).padding(.bottom, 6)
                    Text("Masuk ke SimLahan").font(.title.weight(.bold)).multilineTextAlignment(.center)
                    Text("Kelola lahan dan pekerjaan sesuai peran Anda.").font(.subheadline).foregroundStyle(SlColor.textMuted).multilineTextAlignment(.center)
                    Label(serverHost, systemImage: "server.rack").font(.footnote).foregroundStyle(SlColor.textMuted).padding(.top, 2)
                }
                .frame(maxWidth: .infinity).padding(.vertical, 8)
            }
            .listRowBackground(Color.clear)
            Section {
                if model.otpToken.isEmpty {
                    TextField("Nama pengguna atau surel", text: $username)
                        .textContentType(.username).keyboardType(.emailAddress).textInputAutocapitalization(.never).autocorrectionDisabled()
                        .submitLabel(.next).accessibilityLabel("Nama pengguna / surel").accessibilityIdentifier("login.username")
                    HStack {
                        Group {
                            if reveal { TextField("Kata sandi", text: $password) } else { SecureField("Kata sandi", text: $password) }
                        }
                        .textContentType(.password).textInputAutocapitalization(.never).autocorrectionDisabled()
                        .submitLabel(.go).onSubmit(submit).accessibilityLabel("Kata sandi").accessibilityIdentifier("login.password")
                        Button { reveal.toggle() } label: { Image(systemName: reveal ? "eye.slash" : "eye").foregroundStyle(SlColor.textMuted) }
                            .buttonStyle(.borderless).accessibilityLabel(reveal ? "Sembunyikan kata sandi" : "Lihat kata sandi")
                    }
                } else {
                    TextField("Kode OTP dari surel", text: $code)
                        .keyboardType(.numberPad).textContentType(.oneTimeCode)
                        .accessibilityLabel("Kode OTP dari surel").accessibilityIdentifier("login.code")
                }
            } footer: {
                if !model.otpToken.isEmpty { Text("Kode kedaluwarsa atau ingin memakai akun lain? Ulangi login untuk meminta kode baru.") }
            }
            Section {
                Button(action: submit) {
                    ZStack {
                        Text(model.otpToken.isEmpty ? "Masuk" : "Verifikasi & masuk").opacity(model.busy ? 0 : 1)
                        if model.busy { ProgressView().tint(.white) }
                    }
                    .font(.headline).frame(maxWidth: .infinity)
                }
                .buttonStyle(.borderedProminent).controlSize(.large).tint(SlColor.primary)
                .disabled(!canSubmit).accessibilityIdentifier("login.submit")
                if !model.otpToken.isEmpty {
                    Button("Ulangi login") { model.otpToken = ""; code = ""; password = ""; model.error = ""; model.notice = "" }
                        .buttonStyle(.borderless).frame(maxWidth: .infinity).padding(.top, 6)
                }
            }
            .listRowBackground(Color.clear).listRowInsets(EdgeInsets())
            Section {
                NavigationLink { WorkflowView(path: kawasanPath) } label: { SlRowLabel(title: "Buka peta kawasan", subtitle: "Lihat lot yang tersedia dan ajukan LoI", icon: .map) }
                    .accessibilityIdentifier("login.kawasan")
                NavigationLink { WorkflowView(path: "/portal/") } label: { SlRowLabel(title: "Lihat lahan & layanan publik", icon: .globe) }
                NavigationLink { AccountView().slChrome("Koneksi") } label: { SlRowLabel(title: "Pengaturan koneksi", icon: .server) }
                    .accessibilityIdentifier("login.connection")
            }
            Section("Akun portal") {
                ForEach([("Daftar akun pemohon", "/portal/daftar/", "person.badge.plus"), ("Daftar akun investor", "/portal/investasi/daftar/", "briefcase"),
                         ("Lupa kata sandi portal", "/portal/lupa-sandi/", "key"), ("Kebijakan privasi", "/portal/privasi/", "hand.raised")], id: \.1) { item in
                    NavigationLink { WorkflowView(path: item.1) } label: { Label(item.0, systemImage: item.2) }
                }
            }
            .textCase(nil)
            UnofficialNoticeSection()
        }
        .listStyle(.insetGrouped)
        .scrollDismissesKeyboard(.interactively)
        .slChrome("Masuk")
        .toolbar(.hidden, for: .navigationBar)
        .navigationDestination(isPresented: $model.showConnection) { AccountView().slChrome("Koneksi") }
    }
}

/// Akar tab Beranda/Data/Lapangan: daftar bergrup sistem dengan pencarian di bilah navigasi.
struct ModuleList: View {
    @EnvironmentObject private var model: AppModel
    let tab: SlTab
    @State private var query = ""
    private var fieldOnly: Bool { tab == .field }
    private var visible: [Resource] {
        model.resources.filter { (!fieldOnly || ["Pusat komando", "Aset lahan"].contains($0.module)) && (query.isEmpty || ($0.label + " " + $0.module).localizedCaseInsensitiveContains(query)) }
    }
    private var modules: [String] {
        var seen = Set<String>()
        return visible.map(\.module).filter { seen.insert($0).inserted }
    }
    private var name: String { model.catalog["user"]["name"].text.isEmpty ? "Pengguna" : model.catalog["user"]["name"].text }
    var body: some View {
        List {
            if query.isEmpty {
                Section {
                    if tab == .home { ProfileHeader(greeting: "Halo, " + name) }
                    else {
                        Text(fieldOnly ? "Catat temuan, kegiatan, dan kondisi lahan." : "Semua data yang dapat Anda buka sesuai peran.")
                            .font(.subheadline).foregroundStyle(SlColor.textMuted)
                    }
                }
                .listRowBackground(tab == .home ? SlColor.surface : Color.clear)
                .listRowInsets(tab == .home ? nil : EdgeInsets(top: 0, leading: 4, bottom: 0, trailing: 4))
            }
            if model.catalog["has_command"].flag {
                Section {
                    NavigationLink { NativeCommandView() } label: {
                        SlRowLabel(title: "Pusat komando lapangan", subtitle: "Laporan, koordinasi, dan peta wilayah", icon: .command)
                    }
                    .accessibilityIdentifier("modules.command")
                }
            }
            if !fieldOnly && query.isEmpty && !model.catalog["workspaces"].items.isEmpty {
                Section("Layanan & panduan") {
                    ForEach(Array(model.catalog["workspaces"].items.enumerated()), id: \.offset) { _, workspace in
                        NavigationLink { WorkflowView(path: workspace["path"].text) } label: { SlRowLabel(title: workspace["label"].text, icon: workspace["path"].text.hasSuffix("/kawasan/peta/") ? .map : .layers) }
                    }
                }
            }
            ForEach(modules, id: \.self) { module in
                Section(module) {
                    ForEach(visible.filter { $0.module == module }) { resource in
                        NavigationLink(value: resource) { SlRowLabel(title: resource.label, icon: module == "Pusat komando" ? .command : .folder) }
                    }
                }
            }
        }
        .listStyle(.insetGrouped)
        .textCase(nil)
        .overlay {
            if visible.isEmpty && !model.busy {
                if query.isEmpty {
                    ContentUnavailableView {
                        Label("Belum ada menu", systemImage: "square.grid.2x2")
                    } description: {
                        Text("Hubungi administrator untuk memeriksa hak akses akun ini.")
                    } actions: {
                        Button("Muat ulang menu") { Task { await model.perform { try await model.loadCatalog() } } }.buttonStyle(.bordered)
                    }
                } else { ContentUnavailableView.search(text: query) }
            }
        }
        .searchable(text: $query, prompt: "Cari menu atau modul")
        .refreshable { await model.performWhenIdle { try await model.loadCatalog() } }
        .slChrome(tab.title, large: true)
        .navigationDestination(for: Resource.self) { ResourceList(resource: $0) }
        .navigationDestination(for: RecordRoute.self) { NativeFormView(route: $0) }
    }
}

/// Kartu profil di Beranda: inisial dalam lingkaran, sapaan, dan peran.
private struct ProfileHeader: View {
    @EnvironmentObject private var model: AppModel
    let greeting: String
    var body: some View {
        HStack(spacing: 14) {
            Text(model.initials).font(.title3.weight(.semibold)).foregroundStyle(.white)
                .frame(width: 56, height: 56).background(SlColor.primary.gradient, in: Circle())
            VStack(alignment: .leading, spacing: 6) {
                Text(greeting).font(.title3.weight(.semibold)).foregroundStyle(SlColor.text)
                let roles = model.catalog["user"]["roles"].items.map(\.text).filter { !$0.isEmpty }
                if !roles.isEmpty { SlFlow(spacing: 6) { ForEach(roles, id: \.self) { SlPill(text: $0, background: SlColor.primarySoft, foreground: SlColor.brand800) } } }
            }
        }
        .padding(.vertical, 6)
        .accessibilityElement(children: .combine)
    }
}

/// Daftar data satu sumber: pencarian, tarik untuk memuat ulang, gulir tanpa batas, tombol + di bilah navigasi.
struct ResourceList: View {
    @EnvironmentObject private var model: AppModel
    let resource: Resource
    @State private var rows: [JSONValue] = []
    @State private var count = 0
    @State private var hasNext = false
    @State private var page = 1
    @State private var query = ""
    @State private var loaded = false
    @State private var loadingMore = false
    private func route(_ page: Int) -> String {
        var c = URLComponents(); c.queryItems = [URLQueryItem(name: "q", value: query), URLQueryItem(name: "page", value: String(page))]
        return "resources/\(resource.key)/?" + (c.percentEncodedQuery ?? "")
    }
    private func load() async {
        await model.performWhenIdle {
            let result = try await model.api.call(route(1))
            rows = result["results"].items; count = result["count"].integer; hasNext = result["has_next"].flag; page = 1; loaded = true
        }
    }
    private func loadMore() async {
        guard hasNext, !loadingMore else { return }
        loadingMore = true
        defer { loadingMore = false }
        do {
            let result = try await model.api.call(route(page + 1))
            rows += result["results"].items; count = result["count"].integer; hasNext = result["has_next"].flag; page += 1
        } catch { model.error = model.describe(error) }
    }
    private func summary(_ record: JSONValue) -> String {
        record["values"].items.map { NativeGeo.isGeometry($0) ? "Lokasi/batas bidang" : $0.text }.filter { !$0.isEmpty }.joined(separator: " · ")
    }
    var body: some View {
        List {
            if !rows.isEmpty {
                Section {
                    ForEach(Array(rows.enumerated()), id: \.offset) { _, record in
                        NavigationLink(value: RecordRoute(resource: resource, id: record["id"].text)) {
                            VStack(alignment: .leading, spacing: 3) {
                                Text(record["title"].text).font(.body.weight(.medium)).foregroundStyle(SlColor.text)
                                let detail = summary(record)
                                if !detail.isEmpty { Text(detail).font(.footnote).foregroundStyle(SlColor.textMuted).lineLimit(2) }
                            }
                            .padding(.vertical, 2)
                        }
                    }
                } header: {
                    Text("\(count) data")
                } footer: {
                    if hasNext {
                        HStack { Spacer(); ProgressView(); Spacer() }.padding(.vertical, 8)
                            .task(id: rows.count) { await loadMore() }
                    }
                }
            }
        }
        .listStyle(.insetGrouped)
        .textCase(nil)
        .overlay {
            if rows.isEmpty && loaded && !model.busy {
                if query.isEmpty {
                    ContentUnavailableView("Belum ada data", systemImage: "tray",
                                           description: Text(resource.canAdd ? "Ketuk + untuk menambahkan data pertama." : "Data akan tampil di sini setelah tersedia."))
                } else { ContentUnavailableView.search(text: query) }
            } else if rows.isEmpty && !loaded {
                ProgressView()
            }
        }
        .searchable(text: $query, prompt: "Cari data")
        .toolbar {
            if resource.canAdd {
                ToolbarItem(placement: .primaryAction) {
                    NavigationLink(value: RecordRoute(resource: resource, id: nil)) { Image(systemName: "plus") }
                        .accessibilityLabel("Tambah data").accessibilityIdentifier("records.add")
                }
            }
        }
        .slChrome(resource.label, large: true)
        .task(id: query) {
            if loaded { try? await Task.sleep(for: .milliseconds(350)) }
            if !Task.isCancelled { await load() }
        }
        .onAppear { if loaded { Task { await load() } } } // data terbaru setelah kembali dari formulir
        .refreshable { await load() }
    }
}

/// Akun & koneksi: formulir sistem bergrup, konfirmasi memakai peringatan sistem.
struct AccountView: View {
    @EnvironmentObject private var model: AppModel
    @State private var confirmLogout = false
    @State private var confirmDelete = false
    @State private var deletePassword = ""
    @State private var deleteReason = ""
    @State private var server = ""
    @State private var old = ""
    @State private var new = ""
    @State private var confirmation = ""
    private var version: String {
        let short = (Bundle.main.object(forInfoDictionaryKey: "CFBundleShortVersionString") as? String) ?? ""
        let build = (Bundle.main.object(forInfoDictionaryKey: "CFBundleVersion") as? String) ?? ""
        return build.isEmpty ? short : "\(short) (\(build))"
    }
    var body: some View {
        Form {
            if model.authenticated {
                Section {
                    HStack(spacing: 14) {
                        Text(model.initials).font(.title2.weight(.semibold)).foregroundStyle(.white)
                            .frame(width: 60, height: 60).background(SlColor.primary.gradient, in: Circle())
                        VStack(alignment: .leading, spacing: 3) {
                            Text(model.catalog["user"]["name"].text).font(.title3.weight(.semibold))
                            if !model.catalog["user"]["email"].text.isEmpty { Text(model.catalog["user"]["email"].text).font(.subheadline).foregroundStyle(SlColor.textMuted) }
                            let roles = model.catalog["user"]["roles"].items.map(\.text).filter { !$0.isEmpty }
                            if !roles.isEmpty { SlFlow { ForEach(roles, id: \.self) { SlPill(text: $0) } }.padding(.top, 4) }
                        }
                    }
                    .padding(.vertical, 4)
                }
            }
            UnofficialNoticeSection()
            Section {
                TextField("https://alamat-server", text: $server)
                    .keyboardType(.URL).textContentType(.URL).textInputAutocapitalization(.never).autocorrectionDisabled()
                    .accessibilityLabel("Alamat HTTPS server").accessibilityIdentifier("connection.server")
                Button { Task { await model.changeServer(server) } } label: { Label("Simpan alamat", systemImage: "checkmark.circle") }
                    .disabled(model.busy || server.isEmpty).accessibilityIdentifier("connection.save")
            } header: {
                Text("Koneksi sistem")
            } footer: {
                Text("Gunakan alamat HTTPS dari administrator sistem. Mengganti server akan mengeluarkan akun dari perangkat ini.")
            }
            if model.authenticated {
                Section {
                    SecureField("Kata sandi lama", text: $old).textContentType(.password)
                    SecureField("Kata sandi baru", text: $new).textContentType(.newPassword)
                    SecureField("Ulangi kata sandi baru", text: $confirmation).textContentType(.newPassword)
                    Button {
                        Task { await model.perform {
                            let result = try await model.api.call("auth/password/", method: "POST", body: .object(["old_password": .string(old), "new_password": .string(new)]))
                            try await model.api.remember(result); old = ""; new = ""; confirmation = ""; model.notice = "Kata sandi diperbarui. Sesi lama telah dicabut."
                        } }
                    } label: { Label("Perbarui kata sandi", systemImage: "lock.rotation") }
                        .disabled(model.busy || old.isEmpty || new.isEmpty || new != confirmation)
                } header: {
                    Text("Ubah kata sandi")
                } footer: {
                    if !confirmation.isEmpty && new != confirmation { Text("Kata sandi baru belum sama.").foregroundStyle(SlColor.danger600) }
                }
                Section {
                    Button(role: .destructive) { confirmLogout = true } label: { Label("Keluar & hapus sesi perangkat", systemImage: "rectangle.portrait.and.arrow.right") }
                        .disabled(model.busy)
                }
                Section {
                    Button(role: .destructive) { deletePassword = ""; deleteReason = ""; confirmDelete = true } label: { Label("Hapus akun", systemImage: "person.crop.circle.badge.xmark") }
                        .disabled(model.busy).accessibilityIdentifier("account.delete")
                } footer: {
                    Text("Akun langsung dikunci, lalu petugas menghapus akun beserta data pribadinya.")
                }
            }
            Section {
                NavigationLink { WorkflowView(path: "/portal/privasi/") } label: { Label("Kebijakan privasi", systemImage: "hand.raised") }
                    .accessibilityIdentifier("account.privacy")
                LabeledContent("Versi aplikasi", value: version)
            }
        }
        .textCase(nil)
        .task { server = model.server }
        .alert("Keluar dari perangkat ini?", isPresented: $confirmLogout) {
            Button("Batal", role: .cancel) {}
            Button("Keluar & hapus data lokal", role: .destructive) { Task { await model.logout() } }
        } message: {
            Text("Sesi, draf, serta \(model.outboxCount) laporan belum terkirim pada akun ini akan dihapus dari perangkat.")
        }
        .alert("Hapus akun?", isPresented: $confirmDelete) {
            SecureField("Kata sandi", text: $deletePassword)
            TextField("Alasan (opsional)", text: $deleteReason)
            Button("Batal", role: .cancel) { deletePassword = "" }
            Button("Kunci & hapus akun", role: .destructive) {
                let password = deletePassword, reason = deleteReason
                deletePassword = ""
                Task { await model.deleteAccount(password: password, reason: reason) }
            }
        } message: {
            Text("Akun langsung dikunci dan tidak bisa dipakai masuk lagi. Petugas lalu menghapus akun beserta data pribadinya; arsip yang wajib disimpan menurut peraturan tetap disimpan. Data lokal di perangkat ini ikut dihapus.")
        }
    }
}

// MARK: - Penyangkalan (wajib toko aplikasi)

/// Wajib toko aplikasi: SimLahan bukan aplikasi pemerintah (Google Play "Klaim Menyesatkan", App Store 5.1.1).
let unofficialNotice = "SimLahan dikelola oleh pihak swasta dan bukan aplikasi resmi pemerintah. SimLahan tidak mewakili, tidak berafiliasi dengan, dan tidak disahkan oleh instansi pemerintah mana pun. Informasi peraturan dan tata ruang di aplikasi ini hanya rujukan; periksa sumber resminya."
let officialSourcesPath = "/portal/sumber-informasi/"
/// Sumber asli informasi pemerintah, tampil langsung tanpa bergantung server.
struct OfficialLink: Identifiable {
    let label: String
    let url: URL
    var id: String { url.absoluteString }
}

let officialLinks: [OfficialLink] = [
    OfficialLink(label: "Peraturan perundang-undangan (JDIH BPK RI)", url: URL(string: "https://peraturan.bpk.go.id/")!),
    OfficialLink(label: "Pertanahan (Kementerian ATR/BPN)", url: URL(string: "https://www.atrbpn.go.id/")!),
    OfficialLink(label: "Tata ruang (GISTARU, Kementerian ATR/BPN)", url: URL(string: "https://gistaru.atrbpn.go.id/")!),
    OfficialLink(label: "Perizinan berusaha dan NIB (OSS)", url: URL(string: "https://oss.go.id/")!),
]

let unofficialBarText = "Bukan aplikasi resmi pemerintah · Sumber resmi ↗"
let unofficialAckKey = "unofficial_ack_v1"

/// Strip di bawah setiap layar (di atas bilah tab), dengan lembar sumber resmi saat diketuk.
struct SlDisclaimer: ViewModifier {
    @AppStorage(unofficialAckKey) private var acknowledged = false
    @State private var sources = false
    @State private var sourcesPage = false
    func body(content: Content) -> some View {
        content
            .safeAreaInset(edge: .bottom, spacing: 0) { UnofficialBar { sources = true } }
            .sheet(isPresented: $sources) {
                UnofficialSourcesSheet(acknowledge: { acknowledged = true; sources = false },
                                       allSources: { acknowledged = true; sources = false; sourcesPage = true })
            }
            .fullScreenCover(isPresented: $sourcesPage) { OfficialSourcesPage { sourcesPage = false } }
    }
}

/// Strip tetap pada setiap layar, sebelum maupun sesudah masuk.
struct UnofficialBar: View {
    let open: () -> Void
    var body: some View {
        let split = unofficialBarText.firstIndex(of: "·")!
        let lead = String(unofficialBarText[..<split])
        Button(action: open) {
            HStack(spacing: 6) {
                Image(systemName: "info.circle").font(.footnote).foregroundStyle(SlColor.textMuted)
                (Text(lead).foregroundColor(SlColor.textMuted) + Text("· ").foregroundColor(SlColor.textMuted) + Text("Sumber resmi ↗").foregroundColor(SlColor.link).fontWeight(.semibold))
                    .font(.footnote).lineLimit(2).multilineTextAlignment(.leading)
                Spacer(minLength: 0)
            }
            .padding(.horizontal, 16).padding(.vertical, 8)
            .frame(maxWidth: .infinity, minHeight: 44)
            .background(.bar)
            // Divider di sini ikut arah HStack dan tergambar tegak menembus teks.
            .overlay(alignment: .top) { Color(.separator).frame(height: 0.5) }
            .contentShape(Rectangle())
        }
        .buttonStyle(.plain)
        .accessibilityLabel(unofficialBarText)
        .accessibilityIdentifier("unofficial.bar").accessibilityHint("Membuka penyangkalan dan tautan sumber resmi")
    }
}

/// Baris tautan sumber resmi (label + alamat).
private struct OfficialLinkRow: View {
    let item: OfficialLink
    var body: some View {
        Link(destination: item.url) {
            HStack(spacing: 12) {
                VStack(alignment: .leading, spacing: 2) {
                    Text(item.label).font(.body).foregroundStyle(SlColor.link)
                    Text(item.url.absoluteString).font(.footnote).foregroundStyle(SlColor.textMuted)
                }
                .multilineTextAlignment(.leading)
                Spacer(minLength: 0)
                Image(systemName: "arrow.up.right").font(.footnote.weight(.semibold)).foregroundStyle(SlColor.textMuted)
            }
            .contentShape(Rectangle())
        }
        .accessibilityIdentifier("unofficial.link")
    }
}

/// Lembar penyangkalan: tampil otomatis saat aplikasi pertama dibuka dan setiap kali strip diketuk.
struct UnofficialSourcesSheet: View {
    let acknowledge: () -> Void
    let allSources: () -> Void
    var body: some View {
        NavigationStack {
            List {
                Section {
                    VStack(spacing: 12) {
                        Image(systemName: "info.circle.fill").font(.system(size: 44)).foregroundStyle(SlColor.primary)
                        Text("Bukan aplikasi pemerintah").font(.title2.weight(.bold)).multilineTextAlignment(.center).accessibilityAddTraits(.isHeader)
                        Text(unofficialNotice).font(.body).foregroundStyle(SlColor.textMuted).multilineTextAlignment(.center)
                            .accessibilityIdentifier("unofficial.sheet.notice")
                    }
                    .frame(maxWidth: .infinity).padding(.vertical, 8)
                }
                .listRowBackground(Color.clear)
                Section("Sumber resmi") { ForEach(officialLinks) { OfficialLinkRow(item: $0) } }
            }
            .listStyle(.insetGrouped)
            .textCase(nil)
            .safeAreaInset(edge: .bottom, spacing: 0) {
                VStack(spacing: 4) {
                    Button(action: acknowledge) { Text("Saya mengerti").font(.headline).frame(maxWidth: .infinity) }
                        .buttonStyle(.borderedProminent).controlSize(.large).tint(SlColor.primary).accessibilityIdentifier("unofficial.ack")
                    Button("Semua sumber informasi", action: allSources).buttonStyle(.borderless).frame(minHeight: 40)
                }
                .padding(.horizontal, 20).padding(.top, 12).padding(.bottom, 8)
                .background(.bar)
            }
            .navigationBarTitleDisplayMode(.inline)
        }
        .accessibilityIdentifier("unofficial.dialog")
        .presentationDragIndicator(.visible)
    }
}

/// Halaman sumber informasi resmi dari server, dibuka layar penuh dengan tombol Tutup.
struct OfficialSourcesPage: View {
    let close: () -> Void
    var body: some View {
        NavigationStack {
            WorkflowView(path: officialSourcesPath)
                .toolbar { ToolbarItem(placement: .cancellationAction) { Button("Tutup", action: close) } }
        }
    }
}

/// Bagian penyangkalan di halaman masuk dan Akun.
struct UnofficialNoticeSection: View {
    var body: some View {
        Section {
            Text(unofficialNotice).font(.subheadline).foregroundStyle(SlColor.textMuted).padding(.vertical, 2)
                .accessibilityIdentifier("unofficial.notice")
            ForEach(officialLinks) { OfficialLinkRow(item: $0) }
            NavigationLink { WorkflowView(path: officialSourcesPath) } label: { Label("Sumber informasi resmi", systemImage: "books.vertical") }
                .accessibilityIdentifier("unofficial.sources")
        } header: {
            Label("Bukan aplikasi pemerintah", systemImage: "info.circle")
        }
        .textCase(nil)
    }
}
