import SwiftUI

let forest = Color(red: 12/255, green: 68/255, blue: 59/255)

@main @MainActor struct SimLahanApp: App {
    @StateObject private var model = AppModel()
    var body: some Scene {
        WindowGroup { RootView().environmentObject(model).tint(forest).task { await model.restore() } }
    }
}

struct RootView: View {
    @EnvironmentObject private var model: AppModel
    @AppStorage(unofficialAckKey) private var acknowledged = false
    @State private var showSources = false
    var body: some View {
        VStack(spacing: 0) {
            UnofficialBar { showSources = true }
            if model.busy { ProgressView().frame(maxWidth: .infinity).padding(6) }
            if !model.error.isEmpty { MessageBanner(text: model.error, failure: true) { model.error = "" } }
            if !model.notice.isEmpty { MessageBanner(text: model.notice, failure: false) { model.notice = "" } }
            if model.authenticated {
                TabView {
                    NavigationStack { ModuleList(title: "Beranda", fieldOnly: false) }.tabItem { Label("Beranda", systemImage: "house") }
                    NavigationStack { ModuleList(title: "Data", fieldOnly: false) }.tabItem { Label("Data", systemImage: "square.grid.2x2") }
                    NavigationStack { ModuleList(title: "Lapangan", fieldOnly: true) }.tabItem { Label("Lapangan", systemImage: "location") }
                    NavigationStack { AccountView() }.tabItem { Label("Akun", systemImage: "person") }
                }
            } else { NavigationStack { LoginView() } }
        }.disabled(model.busy)
        .onAppear { if !acknowledged { showSources = true } }
        .sheet(isPresented: $showSources) {
            UnofficialSourcesSheet { acknowledged = true; showSources = false }.interactiveDismissDisabled(!acknowledged)
        }
    }
}

struct MessageBanner: View {
    let text: String, failure: Bool
    let dismiss: () -> Void
    var body: some View {
        HStack { Text(text).font(.callout); Spacer(); Button(action: dismiss) { Image(systemName: "xmark").accessibilityLabel("Tutup pesan") } }
            .padding().background(failure ? Color.red.opacity(0.12) : Color.green.opacity(0.12))
    }
}

struct LoginView: View {
    @EnvironmentObject private var model: AppModel
    @State private var username = ""
    @State private var password = ""
    @State private var code = ""
    var body: some View {
        Form {
            Section {
                Image(systemName: "mountain.2.fill").font(.system(size: 52)).foregroundStyle(forest)
                Text("Selamat datang").font(.largeTitle.bold())
                Text("Masuk untuk mengelola lahan dan pekerjaan sesuai peran Anda.").foregroundStyle(.secondary)
                Text(model.server).font(.caption)
            }
            Section {
                if model.otpToken.isEmpty {
                    TextField("Nama pengguna / surel", text: $username).textInputAutocapitalization(.never).autocorrectionDisabled().textContentType(.username).accessibilityIdentifier("login.username")
                    SecureField("Kata sandi", text: $password).textContentType(.password).accessibilityIdentifier("login.password")
                } else { TextField("Kode OTP", text: $code).keyboardType(.numberPad).textContentType(.oneTimeCode) }
                Button(model.otpToken.isEmpty ? "Masuk" : "Verifikasi & masuk") {
                    Task { await model.login(username: username, password: password, code: code); if model.authenticated || !model.otpToken.isEmpty { password = "" } }
                }.disabled(model.busy || (model.otpToken.isEmpty ? username.isEmpty || password.isEmpty : code.isEmpty)).accessibilityIdentifier("login.submit")
                if !model.otpToken.isEmpty {
                    Text("Kode kedaluwarsa atau ingin memakai akun lain? Ulangi login untuk meminta kode baru.").font(.caption)
                    Button("Ulangi login") { model.otpToken = ""; code = ""; password = ""; model.error = ""; model.notice = "" }
                }
            }
            Section { NavigationLink("Pengaturan koneksi") { AccountView() }.accessibilityIdentifier("login.connection") }
            UnofficialNoticeSection()
            Section("Layanan publik") {
                NavigationLink("Lihat lahan & layanan") { WorkflowView(path: "/portal/") }
                NavigationLink("Daftar pemohon") { WorkflowView(path: "/portal/daftar/") }
                NavigationLink("Daftar investor") { WorkflowView(path: "/portal/investasi/daftar/") }
                NavigationLink("Lupa kata sandi portal") { WorkflowView(path: "/portal/lupa-sandi/") }
                NavigationLink("Kebijakan privasi") { WorkflowView(path: "/portal/privasi/") }
            }
        }.navigationTitle("SimLahan")
    }
}

struct ModuleList: View {
    @EnvironmentObject private var model: AppModel
    let title: String, fieldOnly: Bool
    @State private var query = ""
    private var visible: [Resource] {
        model.resources.filter { (!fieldOnly || ["Pusat komando", "Aset lahan"].contains($0.module)) && (query.isEmpty || ($0.label + " " + $0.module).localizedCaseInsensitiveContains(query)) }
    }
    var body: some View {
        List {
            if model.catalog["has_command"].flag { Section { NavigationLink { NativeCommandView() } label: { Label("Pusat komando lapangan", systemImage: "location.circle.fill") } } }
            Section {
                VStack(alignment: .leading, spacing: 10) {
                    Text(fieldOnly ? "Kerja lapangan" : "Halo, " + model.catalog["user"]["name"].text).font(.title2.bold())
                    Text(fieldOnly ? "Catat temuan, kegiatan, dan kondisi lahan." : "Pilih ruang kerja untuk mulai.")
                    Text(model.catalog["user"]["roles"].items.map(\.text).joined(separator: " · ")).font(.caption)
                }.foregroundStyle(.white).padding(.vertical, 12).listRowBackground(forest)
            }
            ForEach(Array(Set(visible.map(\.module))).sorted(), id: \.self) { module in
                Section(module) {
                    ForEach(visible.filter { $0.module == module }) { resource in
                        NavigationLink(value: resource) { Label(resource.label, systemImage: module == "Pusat komando" ? "location.circle" : "folder") }.padding(.vertical, 4)
                    }
                }
            }
            if !fieldOnly { Section("Layanan & panduan") {
                ForEach(Array(model.catalog["workspaces"].items.enumerated()), id: \.offset) { _, workspace in
                    NavigationLink(workspace["label"].text) { WorkflowView(path: workspace["path"].text) }
                }
            } }
            if visible.isEmpty && !model.busy { Text("Belum ada menu yang tersedia untuk akun ini. Hubungi administrator untuk memeriksa hak akses.").foregroundStyle(.secondary) }
        }
        .searchable(text: $query, prompt: "Cari menu atau modul")
        .navigationTitle(title)
        .navigationDestination(for: Resource.self) { ResourceList(resource: $0) }
        .navigationDestination(for: RecordRoute.self) { NativeFormView(route: $0) }
        .refreshable { await model.perform { try await model.loadCatalog() } }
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
        List {
            Section {
                Text("\(result["count"].integer) data").font(.caption).foregroundStyle(.secondary)
                ForEach(Array(result["results"].items.enumerated()), id: \.offset) { _, record in
                    NavigationLink(value: RecordRoute(resource: resource, id: record["id"].text)) {
                        VStack(alignment: .leading, spacing: 6) {
                            Text(record["title"].text).font(.headline)
                            Text(record["values"].items.map { NativeGeo.isGeometry($0) ? "Lokasi/batas bidang" : $0.text }.filter { !$0.isEmpty }.joined(separator: " · ")).font(.caption).foregroundStyle(.secondary)
                        }.padding(.vertical, 5)
                    }
                }
                if result["results"].items.isEmpty && !model.busy { Text("Data belum tersedia. Coba pencarian lain.").foregroundStyle(.secondary) }
            }
            Section {
                HStack {
                    Button("Sebelumnya") { page -= 1; Task { await load() } }.disabled(page <= 1 || model.busy)
                    Spacer(); Text("Hal. \(page)").font(.caption); Spacer()
                    Button("Berikutnya") { page += 1; Task { await load() } }.disabled(!result["has_next"].flag || model.busy)
                }
            }
        }
        .navigationTitle(resource.label).navigationBarTitleDisplayMode(.inline)
        .toolbar { if resource.canAdd { NavigationLink(value: RecordRoute(resource: resource, id: nil)) { Image(systemName: "plus").accessibilityLabel("Tambah data") } } }
        .searchable(text: $query, prompt: "Cari data")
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
    var body: some View {
        Form {
            UnofficialNoticeSection()
            Section("Koneksi sistem") {
                TextField("Alamat HTTPS server", text: $server).textInputAutocapitalization(.never).autocorrectionDisabled().keyboardType(.URL).accessibilityIdentifier("connection.server")
                Text("Mengganti server akan mengeluarkan akun dari perangkat ini.").font(.caption).foregroundStyle(.secondary)
                Button("Simpan alamat") { Task { await model.changeServer(server) } }.disabled(model.busy).accessibilityIdentifier("connection.save")
            }
            if model.authenticated {
                Section(model.catalog["user"]["name"].text) {
                    Text(model.catalog["user"]["email"].text)
                    Text(model.catalog["user"]["roles"].items.map(\.text).joined(separator: ", ")).font(.caption)
                }
                Section("Ubah kata sandi") {
                    SecureField("Kata sandi lama", text: $old).textContentType(.password)
                    SecureField("Kata sandi baru", text: $new).textContentType(.newPassword)
                    SecureField("Ulangi kata sandi baru", text: $confirmation).textContentType(.newPassword)
                    Button("Perbarui kata sandi") {
                        Task { await model.perform {
                            let result = try await model.api.call("auth/password/", method: "POST", body: .object(["old_password": .string(old), "new_password": .string(new)]))
                            try await model.api.remember(result); old = ""; new = ""; confirmation = ""; model.notice = "Kata sandi diperbarui. Sesi lama telah dicabut."
                        } }
                    }.disabled(model.busy || old.isEmpty || new.isEmpty || new != confirmation)
                }
                Section { Button("Keluar & hapus sesi perangkat", role: .destructive) { confirmLogout = true }.disabled(model.busy) }
                Section {
                    Button("Hapus akun", role: .destructive) { deletePassword = ""; deleteReason = ""; confirmDelete = true }.disabled(model.busy).accessibilityIdentifier("account.delete")
                } footer: { Text("Akun langsung dikunci, lalu petugas menghapus akun beserta data pribadinya.") }
            }
            Section {
                NavigationLink("Kebijakan privasi") { WorkflowView(path: "/portal/privasi/") }.accessibilityIdentifier("account.privacy")
                Text("SimLahan " + version).font(.caption).foregroundStyle(.secondary)
            }
        }.navigationTitle("Akun & koneksi").task { server = model.server }
        .alert("Hapus akun?", isPresented: $confirmDelete) {
            SecureField("Kata sandi", text: $deletePassword)
            TextField("Alasan (opsional)", text: $deleteReason)
            Button("Kunci & hapus akun", role: .destructive) {
                let password = deletePassword, reason = deleteReason
                deletePassword = ""
                Task { await model.deleteAccount(password: password, reason: reason) }
            }.disabled(deletePassword.isEmpty)
            Button("Batal", role: .cancel) { deletePassword = "" }
        } message: {
            Text("Akun langsung dikunci dan tidak bisa dipakai masuk lagi. Petugas lalu menghapus akun beserta data pribadinya; arsip yang wajib disimpan menurut peraturan tetap disimpan. Data lokal di perangkat ini ikut dihapus.")
        }
        .confirmationDialog("Keluar dan hapus sesi, draf, serta \(model.outboxCount) laporan belum terkirim pada akun ini?", isPresented: $confirmLogout) {
            Button("Keluar & hapus data lokal", role: .destructive) { Task { await model.logout() } }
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
private let noticeInk = Color(red: 61/255, green: 46/255, blue: 0)
private let noticeBackground = Color(red: 1, green: 241/255, blue: 194/255)

/// Strip tetap di bagian atas setiap layar, sebelum maupun sesudah masuk.
struct UnofficialBar: View {
    let open: () -> Void
    var body: some View {
        Button(action: open) {
            HStack(spacing: 8) {
                Image(systemName: "info.circle.fill")
                Text(unofficialBarText).font(.footnote.weight(.semibold)).multilineTextAlignment(.leading)
                Spacer(minLength: 0)
            }.foregroundStyle(noticeInk).padding(.horizontal, 16).padding(.vertical, 8).frame(maxWidth: .infinity).background(noticeBackground)
        }.buttonStyle(.plain).accessibilityIdentifier("unofficial.bar").accessibilityHint("Membuka penyangkalan dan tautan sumber resmi")
    }
}

/// Lembar penyangkalan: tampil otomatis saat aplikasi pertama dibuka dan setiap kali strip diketuk.
struct UnofficialSourcesSheet: View {
    let acknowledge: () -> Void
    var body: some View {
        NavigationStack {
            List {
                Section {
                    Text(unofficialNotice).accessibilityIdentifier("unofficial.sheet.notice")
                }
                Section("Sumber resmi") {
                    ForEach(officialLinks) { item in
                        Link(destination: item.url) {
                            VStack(alignment: .leading, spacing: 2) {
                                Text(item.label + " ↗")
                                Text(item.url.absoluteString).font(.caption).foregroundStyle(.secondary)
                            }
                        }.accessibilityIdentifier("unofficial.link")
                    }
                }
            }
            .navigationTitle("Bukan aplikasi pemerintah")
            .navigationBarTitleDisplayMode(.inline)
            .safeAreaInset(edge: .bottom) {
                Button(action: acknowledge) { Text("Saya mengerti").frame(maxWidth: .infinity) }
                    .buttonStyle(.borderedProminent).padding().accessibilityIdentifier("unofficial.ack")
            }
        }
    }
}

struct UnofficialNoticeSection: View {
    var body: some View {
        Section {
            Text("Bukan aplikasi pemerintah").font(.headline)
            Text(unofficialNotice).font(.footnote).foregroundStyle(.secondary).accessibilityIdentifier("unofficial.notice")
            ForEach(officialLinks) { item in
                Link(destination: item.url) {
                    VStack(alignment: .leading, spacing: 2) {
                        Text(item.label + " ↗").font(.footnote)
                        Text(item.url.absoluteString).font(.caption2).foregroundStyle(.secondary)
                    }
                }.accessibilityIdentifier("unofficial.link")
            }
            NavigationLink("Sumber informasi resmi") { WorkflowView(path: officialSourcesPath) }.accessibilityIdentifier("unofficial.sources")
        }
    }
}
