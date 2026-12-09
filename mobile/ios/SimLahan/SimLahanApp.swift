import SwiftUI

@main @MainActor struct SimLahanApp: App {
    @StateObject private var model = AppModel()
    var body: some Scene {
        WindowGroup { RootView().environmentObject(model).tint(SlColor.primary).task { await model.restore() } }
    }
}

/// Bilah atas navy, strip penyangkalan, indikator proses, dan pesan; sama urutannya dengan Android NativeApp.
struct SlChrome: ViewModifier {
    @EnvironmentObject private var model: AppModel
    @Environment(\.dismiss) private var dismiss
    @AppStorage(unofficialAckKey) private var acknowledged = false
    @State private var sources = false
    @State private var sourcesPage = false
    let subtitle: String
    var back: (() -> Void)?
    var useDismiss: Bool
    private var backAction: (() -> Void)? {
        if let back { return back }
        if useDismiss { return { dismiss() } }
        return nil
    }
    func body(content: Content) -> some View {
        content
            .frame(maxWidth: .infinity, maxHeight: .infinity, alignment: .top)
            .background(SlColor.bg.ignoresSafeArea())
            .safeAreaInset(edge: .top, spacing: 0) {
                VStack(spacing: 0) {
                    SlTopBar(title: "SimLahan", subtitle: subtitle, back: backAction) {
                        SlChromeButton(icon: .user, description: "Akun dan pengaturan server") { model.openAccount() }
                            .disabled(model.busy).accessibilityIdentifier("chrome.account")
                    }
                    UnofficialBar { sources = true }
                    if model.busy { SlProgress() }
                    if !model.error.isEmpty { SlMessage(text: model.error, failure: true) { model.error = "" }.padding(.horizontal, 16).padding(.top, 10) }
                    if !model.notice.isEmpty { SlMessage(text: model.notice, failure: false) { model.notice = "" }.padding(.horizontal, 16).padding(.top, 10) }
                }
                .background(SlColor.bg)
            }
            .toolbar(.hidden, for: .navigationBar)
            .overlay {
                // Dialog tampil di layar yang sedang terbuka, termasuk di atas lembar peta atau formulir.
                if sources {
                    UnofficialSourcesDialog(acknowledge: { acknowledged = true; sources = false }, dismiss: { sources = false },
                                            allSources: { acknowledged = true; sources = false; sourcesPage = true })
                }
            }
            .fullScreenCover(isPresented: $sourcesPage) { NavigationStack { WorkflowView(path: officialSourcesPath) } }
    }
}

extension View {
    /// Layar dengan bingkai SimLahan. Tanpa `back`, tombol kembali menutup layar ini bila didorong.
    func slChrome(_ subtitle: String, back: (() -> Void)? = nil, pushed: Bool = true) -> some View {
        modifier(SlChrome(subtitle: subtitle, back: back, useDismiss: pushed))
    }
}

struct RootView: View {
    @EnvironmentObject private var model: AppModel
    @AppStorage(unofficialAckKey) private var acknowledged = false
    var body: some View {
        ZStack {
            VStack(spacing: 0) {
                if model.authenticated {
                    ZStack {
                        ForEach(SlTab.allCases) { tab in
                            NavigationStack { TabRoot(tab: tab) }
                                .opacity(model.tab == tab ? 1 : 0)
                                .allowsHitTesting(model.tab == tab)
                                .accessibilityHidden(model.tab != tab)
                        }
                    }
                    if !model.hideTabs { SlTabBar(selected: $model.tab) }
                } else {
                    NavigationStack { LoginView() }
                }
            }
            .disabled(model.busy)
            if model.showUnofficial {
                UnofficialSourcesDialog(
                    acknowledge: { acknowledged = true; model.showUnofficial = false },
                    dismiss: { if acknowledged { model.showUnofficial = false } },
                    allSources: { acknowledged = true; model.showUnofficial = false; model.showSourcesPage = true })
            }
        }
        .background(SlColor.bg.ignoresSafeArea())
        .font(SlType.body)
        .foregroundStyle(SlColor.text)
        .onAppear { if !acknowledged { model.showUnofficial = true } }
        .fullScreenCover(isPresented: $model.showSourcesPage) { NavigationStack { WorkflowView(path: officialSourcesPath) } }
    }
}

private struct TabRoot: View {
    @EnvironmentObject private var model: AppModel
    let tab: SlTab
    var body: some View {
        switch tab {
        case .home: ModuleList(tab: .home)
        case .modules: ModuleList(tab: .modules)
        case .field: ModuleList(tab: .field)
        case .account: AccountView().slChrome(SlTab.account.subtitle, back: { model.tab = .home }, pushed: false)
        }
    }
}

/// Halaman masuk seperti /komando/masuk/: latar navy bergambar persil, kartu putih bergaris tepi peta.
struct LoginView: View {
    @EnvironmentObject private var model: AppModel
    @State private var username = ""
    @State private var password = ""
    @State private var code = ""
    private var canSubmit: Bool { !model.busy && (model.otpToken.isEmpty ? !username.isEmpty && !password.isEmpty : !code.isEmpty) }
    var body: some View {
        ScrollView {
            VStack(spacing: 16) {
                VStack(alignment: .leading, spacing: 0) {
                    SlNeatline(colors: slNeatlineOnLightColors, height: 4)
                    VStack(alignment: .leading, spacing: 0) {
                        HStack(spacing: 14) {
                            SlLogo(size: 56)
                            VStack(alignment: .leading, spacing: 0) {
                                Text("SimLahan").font(.sl(13, 700)).foregroundStyle(SlColor.primaryStrong)
                                Text("Selamat datang").font(.sl(22, 750)).tracking(-0.44).foregroundStyle(SlColor.gray950)
                                Text("Masuk untuk mengelola lahan dan pekerjaan sesuai peran Anda.").font(.sl(13)).foregroundStyle(SlColor.textMuted).padding(.top, 2)
                            }
                        }
                        HStack(spacing: 6) {
                            SlIcon(.server, size: 16)
                            Text(model.server).font(SlType.labelSmall)
                        }.foregroundStyle(SlColor.textMuted).padding(.top, 16).padding(.bottom, 8)
                        if model.otpToken.isEmpty {
                            SlTextField(label: "Nama pengguna / surel", text: $username, identifier: "login.username", content: .username, autocapitalize: false).padding(.top, 6)
                            SlTextField(label: "Kata sandi", text: $password, secure: true, identifier: "login.password", content: .password, autocapitalize: false).padding(.top, 14)
                        } else {
                            SlTextField(label: "Kode OTP dari surel", text: $code, identifier: "login.code", keyboard: .numberPad, content: .oneTimeCode, autocapitalize: false).padding(.top, 6)
                        }
                        Button {
                            Task { await model.login(username: username, password: password, code: code); if model.authenticated || !model.otpToken.isEmpty { password = "" } }
                        } label: { Text(model.otpToken.isEmpty ? "Masuk" : "Verifikasi & masuk") }
                            .buttonStyle(SlButtonStyle(kind: .primary, fullWidth: true, minHeight: 46, fontSize: 16))
                            .disabled(!canSubmit).accessibilityIdentifier("login.submit").padding(.top, 20)
                        if !model.otpToken.isEmpty {
                            Text("Kode kedaluwarsa atau ingin memakai akun lain? Ulangi login untuk meminta kode baru.").font(SlType.bodySmall).foregroundStyle(SlColor.textMuted).padding(.top, 14)
                            Button("Ulangi login") { model.otpToken = ""; code = ""; password = ""; model.error = ""; model.notice = "" }.buttonStyle(SlLinkStyle())
                        }
                    }
                    .padding(.horizontal, 24).padding(.top, 28).padding(.bottom, 28)
                }
                .background(RoundedRectangle(cornerRadius: SlSize.radiusLg).fill(SlColor.surface))
                .clipShape(RoundedRectangle(cornerRadius: SlSize.radiusLg))
                .overlay(RoundedRectangle(cornerRadius: SlSize.radiusLg).stroke(SlColor.border, lineWidth: 1))
                UnofficialNotice()
                NavigationLink { AccountView().slChrome(SlTab.account.subtitle) } label: { SlButtonLabel("Pengaturan koneksi", icon: .server) }
                    .buttonStyle(SlButtonStyle(kind: .onDark, fullWidth: true)).accessibilityIdentifier("login.connection")
                NavigationLink { WorkflowView(path: "/portal/") } label: { SlButtonLabel("Lihat lahan & layanan publik", icon: .globe) }
                    .buttonStyle(SlButtonStyle(kind: .accent, fullWidth: true))
                SlFlow(spacing: 0, alignment: .center) {
                    ForEach([("Daftar akun pemohon", "/portal/daftar/"), ("Daftar akun investor", "/portal/investasi/daftar/"), ("Lupa kata sandi portal", "/portal/lupa-sandi/"), ("Kebijakan privasi", "/portal/privasi/")], id: \.1) { item in
                        NavigationLink(item.0) { WorkflowView(path: item.1) }.buttonStyle(SlLinkStyle(color: .white))
                    }
                }
            }
            .padding(.horizontal, 16).padding(.vertical, 20)
            .frame(maxWidth: 560).frame(maxWidth: .infinity)
        }
        .scrollDismissesKeyboard(.interactively)
        .background { ZStack { SlColor.chrome; SlParcelsLogin() }.ignoresSafeArea() }
        .slChrome("Lahan terkelola, kerja terarah", pushed: false)
        .navigationDestination(isPresented: $model.showConnection) { AccountView().slChrome(SlTab.account.subtitle) }
    }
}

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
    var body: some View {
        SlScroll {
            SlHero(title: fieldOnly ? "Kerja lapangan" : "Halo, " + (model.catalog["user"]["name"].text.isEmpty ? "Pengguna" : model.catalog["user"]["name"].text),
                   subtitle: fieldOnly ? "Catat temuan, kegiatan, dan kondisi lahan." : "Pilih ruang kerja untuk mulai.",
                   chips: model.catalog["user"]["roles"].items.map(\.text).filter { !$0.isEmpty })
            SlTextField(label: nil, text: $query, placeholder: "Cari menu atau modul", icon: .search, identifier: "modules.search").padding(.top, 4)
            if model.catalog["has_command"].flag {
                NavigationLink { NativeCommandView() } label: { SlButtonLabel("Pusat komando lapangan", icon: .command) }
                    .buttonStyle(SlButtonStyle(kind: .primary, fullWidth: true))
            }
            if !fieldOnly && !model.catalog["workspaces"].items.isEmpty {
                SlSectionLabel("Layanan & panduan")
                ForEach(Array(model.catalog["workspaces"].items.enumerated()), id: \.offset) { _, workspace in
                    NavigationLink { WorkflowView(path: workspace["path"].text) } label: { SlListRow(title: workspace["label"].text, icon: .layers) }.buttonStyle(.plain)
                }
            }
            if visible.isEmpty && !model.busy {
                VStack(alignment: .leading, spacing: 6) {
                    Text("Belum ada menu yang tersedia untuk akun ini. Hubungi administrator untuk memeriksa hak akses.").font(SlType.body).foregroundStyle(SlColor.textMuted)
                    Button { Task { await model.perform { try await model.loadCatalog() } } } label: { SlButtonLabel("Muat ulang menu", icon: .refresh) }.buttonStyle(SlLinkStyle())
                }.slCard()
            }
            ForEach(modules, id: \.self) { module in
                SlSectionLabel(module)
                ForEach(visible.filter { $0.module == module }) { resource in
                    NavigationLink(value: resource) { SlListRow(title: resource.label, subtitle: module, icon: module == "Pusat komando" ? .command : .folder) }.buttonStyle(.plain)
                }
            }
        }
        .refreshable { await model.perform { try await model.loadCatalog() } }
        .slChrome(tab.subtitle, back: tab == .home ? nil : { model.tab = .home }, pushed: false)
        .navigationDestination(for: Resource.self) { ResourceList(resource: $0) }
        .navigationDestination(for: RecordRoute.self) { NativeFormView(route: $0) }
    }
}

struct ResourceList: View {
    @EnvironmentObject private var model: AppModel
    let resource: Resource
    @State private var result: JSONValue = .null
    @State private var query = ""
    @State private var page = 1
    private func load() async {
        await model.perform {
            var c = URLComponents(); c.queryItems = [URLQueryItem(name: "q", value: query), URLQueryItem(name: "page", value: String(page))]
            result = try await model.api.call("resources/\(resource.key)/?" + (c.percentEncodedQuery ?? ""))
        }
    }
    var body: some View {
        SlScroll {
            SlScreenTitle(title: resource.label, subtitle: resource.module)
            SlTextField(label: nil, text: $query, placeholder: "Cari data", icon: .search, identifier: "records.search").padding(.top, 4)
            HStack {
                Text("\(result["count"].integer) data").font(SlType.labelMedium).foregroundStyle(SlColor.textMuted)
                Spacer()
                Button { Task { await load() } } label: { SlButtonLabel("Segarkan", icon: .refresh) }.buttonStyle(SlLinkStyle())
            }
            ForEach(Array(result["results"].items.enumerated()), id: \.offset) { _, record in
                NavigationLink(value: RecordRoute(resource: resource, id: record["id"].text)) {
                    SlListRow(title: record["title"].text, subtitle: record["values"].items.map { NativeGeo.isGeometry($0) ? "Lokasi/batas bidang" : $0.text }.filter { !$0.isEmpty }.joined(separator: " · "))
                }.buttonStyle(.plain)
            }
            if result["results"].items.isEmpty && !model.busy {
                Text("Data belum tersedia. Gunakan pencarian lain atau tambahkan data jika Anda memiliki izin.").font(SlType.body).foregroundStyle(SlColor.textMuted).slCard()
            }
            HStack {
                Button("Sebelumnya") { page -= 1; Task { await load() } }.buttonStyle(SlButtonStyle(kind: .outline)).disabled(page <= 1 || model.busy)
                Spacer(); Text("Hal. \(page)").font(SlType.labelMedium).foregroundStyle(SlColor.textMuted); Spacer()
                Button("Berikutnya") { page += 1; Task { await load() } }.buttonStyle(SlButtonStyle(kind: .outline)).disabled(!result["has_next"].flag || model.busy)
            }
            // Ruang kanan untuk tombol + (56 + tepi 16) agar "Berikutnya" tidak tertutup; sama dengan Android.
            .padding(.trailing, resource.canAdd ? 72 : 0)
            Spacer().frame(height: 56)
        }
        .overlay(alignment: .bottomTrailing) {
            if resource.canAdd {
                NavigationLink(value: RecordRoute(resource: resource, id: nil)) {
                    SlIcon(.plus, size: 24, stroke: 2.1).foregroundStyle(SlColor.primaryFg).frame(width: 56, height: 56)
                        .background(RoundedRectangle(cornerRadius: SlSize.radiusLg).fill(SlColor.primaryFill).shadow(color: SlColor.chrome.opacity(0.2), radius: 3, y: 2))
                }
                .buttonStyle(.plain).accessibilityLabel("Tambah data").padding(16)
            }
        }
        .slChrome(resource.label)
        .task(id: query) { try? await Task.sleep(for: .milliseconds(400)); if !Task.isCancelled { page = 1; await load() } }
        .refreshable { await load() }
    }
}

struct AccountView: View {
    @State private var confirmLogout = false
    @State private var confirmDelete = false
    @State private var deletePassword = ""
    @State private var deleteReason = ""
    private var version: String { (Bundle.main.object(forInfoDictionaryKey: "CFBundleShortVersionString") as? String) ?? "" }
    @EnvironmentObject private var model: AppModel
    @State private var server = ""
    @State private var old = ""
    @State private var new = ""
    @State private var confirmation = ""
    private var initials: String {
        let words = model.catalog["user"]["name"].text.split(separator: " ").prefix(2)
        let letters = words.compactMap(\.first).map(String.init).joined()
        return letters.isEmpty ? "?" : letters.uppercased()
    }
    var body: some View {
        SlScroll(spacing: 14) {
            UnofficialNotice()
            VStack(alignment: .leading, spacing: 0) {
                Text("Koneksi sistem").font(SlType.titleSmall).foregroundStyle(SlColor.gray950).padding(.bottom, 12)
                SlTextField(label: "Alamat HTTPS server", text: $server, identifier: "connection.server", keyboard: .URL, content: .URL, autocapitalize: false)
                SlHelp("Mengganti server akan mengeluarkan akun dari perangkat ini.")
                Button { Task { await model.changeServer(server) } } label: { SlButtonLabel("Simpan alamat", icon: .save) }
                    .buttonStyle(SlButtonStyle(kind: .primary)).disabled(model.busy).accessibilityIdentifier("connection.save").padding(.top, 12)
            }.slCard()
            if model.authenticated {
                VStack(alignment: .leading, spacing: 0) {
                    HStack(spacing: 12) {
                        Text(initials).font(.sl(15, 750)).foregroundStyle(SlColor.chrome).frame(width: 44, height: 44).background(Circle().fill(SlColor.accent500))
                        VStack(alignment: .leading, spacing: 2) {
                            Text(model.catalog["user"]["name"].text).font(SlType.titleSmall).foregroundStyle(SlColor.gray950)
                            Text(model.catalog["user"]["email"].text).font(SlType.bodySmall).foregroundStyle(SlColor.textMuted)
                        }
                    }
                    let roles = model.catalog["user"]["roles"].items.map(\.text).filter { !$0.isEmpty }
                    if !roles.isEmpty { SlFlow { ForEach(roles, id: \.self) { SlPill(text: $0) } }.padding(.top, 12) }
                    Rectangle().fill(SlColor.border).frame(height: 1).padding(.vertical, 16)
                    Text("Ubah kata sandi").font(SlType.titleSmall).foregroundStyle(SlColor.gray950).padding(.bottom, 12)
                    SlTextField(label: "Kata sandi lama", text: $old, secure: true, content: .password, autocapitalize: false)
                    SlTextField(label: "Kata sandi baru", text: $new, secure: true, content: .newPassword, autocapitalize: false).padding(.top, 14)
                    SlTextField(label: "Ulangi kata sandi baru", text: $confirmation, secure: true, error: !confirmation.isEmpty && new != confirmation, content: .newPassword, autocapitalize: false).padding(.top, 14)
                    if !confirmation.isEmpty && new != confirmation { SlFieldError("Kata sandi baru belum sama.") }
                    Button {
                        Task { await model.perform {
                            let result = try await model.api.call("auth/password/", method: "POST", body: .object(["old_password": .string(old), "new_password": .string(new)]))
                            try await model.api.remember(result); old = ""; new = ""; confirmation = ""; model.notice = "Kata sandi diperbarui. Sesi lama telah dicabut."
                        } }
                    } label: { SlButtonLabel("Perbarui kata sandi", icon: .lock) }
                        .buttonStyle(SlButtonStyle(kind: .primary)).disabled(model.busy || old.isEmpty || new.isEmpty || new != confirmation).padding(.top, 16)
                }.slCard()
                Button { confirmLogout = true } label: { SlButtonLabel("Keluar & hapus sesi perangkat", icon: .logout) }
                    .buttonStyle(SlButtonStyle(kind: .outline, fullWidth: true)).disabled(model.busy)
                VStack(alignment: .leading, spacing: 6) {
                    Button { deletePassword = ""; deleteReason = ""; confirmDelete = true } label: { SlButtonLabel("Hapus akun", icon: .trash) }
                        .buttonStyle(SlButtonStyle(kind: .danger, fullWidth: true)).disabled(model.busy).accessibilityIdentifier("account.delete")
                    SlHelp("Akun langsung dikunci, lalu petugas menghapus akun beserta data pribadinya.")
                }
            }
            HStack {
                NavigationLink("Kebijakan privasi") { WorkflowView(path: "/portal/privasi/") }.buttonStyle(SlLinkStyle()).accessibilityIdentifier("account.privacy")
                Spacer()
                Text("SimLahan " + version).font(SlType.labelSmall).foregroundStyle(SlColor.textMuted)
            }
        }
        .task { server = model.server }
        .overlay {
            if confirmDelete {
                SlDialog(title: "Hapus akun?", icon: .trash, dismiss: { confirmDelete = false; deletePassword = "" }) {
                    Text("Akun langsung dikunci dan tidak bisa dipakai masuk lagi. Petugas lalu menghapus akun beserta data pribadinya; arsip yang wajib disimpan menurut peraturan tetap disimpan. Data lokal di perangkat ini ikut dihapus.")
                    SlTextField(label: "Kata sandi", text: $deletePassword, secure: true, content: .password, autocapitalize: false)
                    SlTextField(label: "Alasan (opsional)", text: $deleteReason)
                } actions: {
                    Button("Batal") { confirmDelete = false; deletePassword = "" }.buttonStyle(SlLinkStyle())
                    Button("Kunci & hapus akun") {
                        let password = deletePassword, reason = deleteReason
                        deletePassword = ""; confirmDelete = false
                        Task { await model.deleteAccount(password: password, reason: reason) }
                    }.buttonStyle(SlButtonStyle(kind: .dangerFill)).disabled(deletePassword.isEmpty)
                }
            }
            if confirmLogout {
                SlDialog(title: "Keluar dari perangkat ini?", icon: .logout, dismiss: { confirmLogout = false }) {
                    Text("Sesi, draf, serta \(model.outboxCount) laporan belum terkirim pada akun ini akan dihapus dari perangkat.")
                } actions: {
                    Button("Batal") { confirmLogout = false }.buttonStyle(SlLinkStyle())
                    Button("Keluar & hapus data lokal") { confirmLogout = false; Task { await model.logout() } }.buttonStyle(SlButtonStyle(kind: .dangerFill))
                }
            }
        }
    }
}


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

/// Garis kiri navy 4 pt seperti .official-disclaimer di portal.
private struct DisclaimerEdge: ViewModifier {
    func body(content: Content) -> some View {
        content.overlay(alignment: .leading) { Rectangle().fill(SlColor.chrome).frame(width: 4) }
    }
}

/// Strip tetap di bawah bilah atas pada setiap layar, sebelum maupun sesudah masuk.
struct UnofficialBar: View {
    let open: () -> Void
    var body: some View {
        let split = unofficialBarText.firstIndex(of: "·")!
        let lead = String(unofficialBarText[...split])
        let link = String(unofficialBarText[unofficialBarText.index(after: split)...])
        Button(action: open) {
            HStack(spacing: 8) {
                SlIcon(.info, size: 16).foregroundStyle(SlColor.chrome)
                (Text(lead).foregroundColor(SlColor.gray700) + Text(link).font(.sl(13, 600)).foregroundColor(SlColor.link))
                    .font(.sl(13)).multilineTextAlignment(.leading)
                Spacer(minLength: 0)
            }
            .padding(.leading, 16).padding(.trailing, 12).padding(.top, 8).padding(.bottom, 9)
            .frame(maxWidth: .infinity)
            .background(SlColor.surface)
            .overlay(alignment: .bottom) { Rectangle().fill(SlColor.border).frame(height: 1) }
            .modifier(DisclaimerEdge())
            .contentShape(Rectangle())
        }
        .buttonStyle(.plain)
        .accessibilityLabel(unofficialBarText)
        .accessibilityIdentifier("unofficial.bar").accessibilityHint("Membuka penyangkalan dan tautan sumber resmi")
    }
}

private struct OfficialLinkList: View {
    var body: some View {
        VStack(alignment: .leading, spacing: 0) {
            Text("Sumber resmi").font(SlType.labelMedium).foregroundStyle(SlColor.gray800).padding(.top, 10).padding(.bottom, 2)
            ForEach(officialLinks) { item in
                Link(destination: item.url) {
                    VStack(alignment: .leading, spacing: 0) {
                        Text(item.label + " ↗").font(.sl(15, 600)).foregroundStyle(SlColor.link)
                        Text(item.url.absoluteString).font(SlType.bodySmall).foregroundStyle(SlColor.textMuted)
                    }
                    .multilineTextAlignment(.leading)
                    .padding(.horizontal, 8).padding(.vertical, 6).frame(maxWidth: .infinity, alignment: .leading).contentShape(Rectangle())
                }
                .accessibilityIdentifier("unofficial.link")
            }
        }
    }
}

/// Dialog penyangkalan: tampil otomatis saat aplikasi pertama dibuka dan setiap kali strip diketuk.
struct UnofficialSourcesDialog: View {
    let acknowledge: () -> Void
    let dismiss: () -> Void
    let allSources: () -> Void
    var body: some View {
        SlDialog(title: "Bukan aplikasi pemerintah", icon: .info, identifier: "unofficial.dialog", dismiss: dismiss) {
            Text(unofficialNotice).accessibilityIdentifier("unofficial.sheet.notice")
            OfficialLinkList()
        } actions: {
            Button("Semua sumber", action: allSources).buttonStyle(SlLinkStyle())
            Button("Saya mengerti", action: acknowledge).buttonStyle(SlButtonStyle(kind: .primary)).accessibilityIdentifier("unofficial.ack")
        }
    }
}

/// Kartu penyangkalan di halaman masuk dan Akun (.official-disclaimer portal).
struct UnofficialNotice: View {
    var body: some View {
        VStack(alignment: .leading, spacing: 0) {
            Text("Bukan aplikasi pemerintah").font(SlType.titleSmall).foregroundStyle(SlColor.gray950)
            Text(unofficialNotice).font(SlType.bodySmall).foregroundStyle(SlColor.gray700).padding(.top, 4).accessibilityIdentifier("unofficial.notice")
            OfficialLinkList()
            NavigationLink { WorkflowView(path: officialSourcesPath) } label: { SlButtonLabel("Sumber informasi resmi", icon: .external) }
                .buttonStyle(SlLinkStyle()).accessibilityIdentifier("unofficial.sources")
        }
        .padding(.leading, 18).padding(.trailing, 14).padding(.top, 14).padding(.bottom, 8)
        .frame(maxWidth: .infinity, alignment: .leading)
        .background(SlColor.surface)
        .modifier(DisclaimerEdge())
        .clipShape(RoundedRectangle(cornerRadius: SlSize.radiusSm))
        .overlay(RoundedRectangle(cornerRadius: SlSize.radiusSm).stroke(SlColor.border, lineWidth: 1))
    }
}
