import SwiftUI

// MARK: - Masuk

/// Halaman masuk: logo, isian dalam daftar bergrup, tombol utama besar, lalu layanan yang terbuka tanpa akun.
struct LoginScreen: View {
    @EnvironmentObject private var model: AppModel
    @State private var username = ""
    @State private var password = ""
    @State private var code = ""
    @State private var reveal = false
    @State private var connection = false
    private enum Field { case username, password }
    @FocusState private var focus: Field?
    private var canSubmit: Bool { !model.busy && (model.otpToken.isEmpty ? !username.isEmpty && !password.isEmpty : !code.isEmpty) }
    private var serverHost: String { URL(string: model.server)?.host ?? model.server }
    private func submit() {
        guard canSubmit else { return }
        focus = nil
        Task { await model.login(username: username, password: password, code: code); if model.authenticated || !model.otpToken.isEmpty { password = "" } }
    }
    private func page(_ title: String, _ path: String, _ symbol: String, _ color: Color, subtitle: String = "") -> some View {
        OpenRow(title: title, subtitle: subtitle, symbol: symbol, color: color) { model.openPage(path, label: title) }
    }
    var body: some View {
        List {
            SlListIntro {
                VStack(spacing: 8) {
                    SlLogo(size: 76).shadow(color: .black.opacity(0.15), radius: 8, y: 4).padding(.bottom, 6)
                    Text("Masuk ke SimLahan").font(.title.weight(.bold)).foregroundStyle(SlColor.text).accessibilityAddTraits(.isHeader)
                    Text("Kelola lahan dan pekerjaan sesuai peran Anda.").font(.subheadline).foregroundStyle(SlColor.textMuted)
                }
                .multilineTextAlignment(.center).frame(maxWidth: .infinity).padding(.top, 20)
            }
            Section {
                if model.otpToken.isEmpty {
                    TextField("Nama pengguna atau surel", text: $username)
                        .textContentType(.username).keyboardType(.emailAddress).textInputAutocapitalization(.never).autocorrectionDisabled()
                        .focused($focus, equals: .username).submitLabel(.next).onSubmit { focus = .password }
                        .accessibilityLabel("Nama pengguna / surel").accessibilityIdentifier("login.username")
                    HStack {
                        Group { if reveal { TextField("Kata sandi", text: $password) } else { SecureField("Kata sandi", text: $password) } }
                            .textContentType(.password).textInputAutocapitalization(.never).autocorrectionDisabled()
                            .focused($focus, equals: .password).submitLabel(.go).onSubmit(submit).accessibilityLabel("Kata sandi").accessibilityIdentifier("login.password")
                        Button { reveal.toggle() } label: { Image(systemName: reveal ? "eye.slash" : "eye").foregroundStyle(SlColor.textMuted).frame(width: 36, height: 30).contentShape(Rectangle()) }
                            .buttonStyle(.borderless).accessibilityLabel(reveal ? "Sembunyikan kata sandi" : "Lihat kata sandi")
                    }
                } else {
                    TextField("Kode OTP dari surel", text: $code).keyboardType(.numberPad).textContentType(.oneTimeCode)
                        .accessibilityLabel("Kode OTP dari surel").accessibilityIdentifier("login.code")
                }
            } footer: { if !model.otpToken.isEmpty { Text("Kode kedaluwarsa atau ingin memakai akun lain? Ulangi login untuk meminta kode baru.") } }
            SlListIntro {
                VStack(spacing: 8) {
                    Button(action: submit) {
                        ZStack { Text(model.otpToken.isEmpty ? "Masuk" : "Verifikasi & masuk").opacity(model.busy ? 0 : 1); if model.busy { ProgressView().tint(.white) } }
                            .font(.headline).frame(maxWidth: .infinity)
                    }
                    .buttonStyle(.borderedProminent).controlSize(.large).tint(SlColor.primary).disabled(!canSubmit).accessibilityIdentifier("login.submit")
                    if !model.otpToken.isEmpty { Button("Ulangi login") { model.otpToken = ""; code = ""; password = ""; model.error = ""; model.notice = "" }.font(.body).buttonStyle(.borderless).frame(minHeight: 36) }
                }
            }
            Section {
                page("Peta kawasan", kawasanPath, "map", Color(.systemGreen), subtitle: "Lihat lot yang tersedia dan ajukan LoI").accessibilityIdentifier("login.kawasan")
                page("Lahan & layanan publik", "/portal/", "building.2", Color(.systemTeal))
            } header: { SlHeader("Tanpa akun") }
            .textCase(nil)
            Section {
                page("Daftar akun pemohon", "/portal/daftar/", "person.badge.plus", SlColor.primary)
                page("Daftar akun investor", "/portal/investasi/daftar/", "briefcase", Color(.systemIndigo))
                page("Lupa kata sandi portal", "/portal/lupa-sandi/", "key", Color(.systemOrange))
            } header: { SlHeader("Akun portal") }
            .textCase(nil)
            Section {
                OpenRow(title: "Pengaturan koneksi", subtitle: serverHost, symbol: "server.rack", color: Color(.systemGray)) { connection = true }.accessibilityIdentifier("login.connection")
                page("Kebijakan privasi", "/portal/privasi/", "hand.raised", Color(.systemGray))
            } footer: { Text("Versi " + slVersion) }
            UnofficialNoticeSection()
        }
        .listStyle(.insetGrouped).listSectionSpacing(18)
        .scrollDismissesKeyboard(.interactively)
        .slChrome("Masuk")
        .toolbar(.hidden, for: .navigationBar)
        .sheet(isPresented: $connection) { ServerSheet().environmentObject(model) }
    }
}

let slVersion: String = {
    let short = (Bundle.main.object(forInfoDictionaryKey: "CFBundleShortVersionString") as? String) ?? "", build = (Bundle.main.object(forInfoDictionaryKey: "CFBundleVersion") as? String) ?? ""
    return build.isEmpty ? short : "\(short) (\(build))"
}()

// MARK: - Akun

struct AccountScreen: View {
    @EnvironmentObject private var model: AppModel
    let route: AccountRoute
    private enum Sheet: String, Identifiable { case password, server; var id: String { rawValue } }
    @State private var sheet: Sheet?
    @State private var confirmLogout = false
    @State private var confirmDelete = false
    @State private var deletePassword = ""
    @State private var deleteReason = ""
    var body: some View {
        let user = model.catalog["user"], roles = user["roles"].items.map(\.text).filter { !$0.isEmpty }
        RouteList(route: route) {
            SlListIntro {
                VStack(spacing: 4) {
                    SlAvatar(name: user["name"].text, size: 76).padding(.bottom, 8)
                    Text(user["name"].text).font(.title2.weight(.bold)).foregroundStyle(SlColor.text).accessibilityAddTraits(.isHeader)
                    if !user["email"].text.isEmpty { Text(user["email"].text).font(.subheadline).foregroundStyle(SlColor.textMuted) }
                    if !roles.isEmpty { Text(roles.joined(separator: " · ")).font(.subheadline).foregroundStyle(SlColor.textMuted) }
                }
                .multilineTextAlignment(.center).frame(maxWidth: .infinity)
            }
            Section {
                if model.accountType == "applicant" { OpenRow(title: "Profil pemohon", subtitle: "Data diri dan kontak untuk pengajuan", symbol: "person", color: SlColor.primary) { model.openPage("/portal/akun/profil/", label: "Profil pemohon") } }
                OpenRow(title: "Ganti kata sandi", symbol: "key", color: Color(.systemOrange)) { sheet = .password }
                Toggle(isOn: Binding(get: { model.lockEnabled }, set: { on in Task { await model.setLock(on) } })) {
                    HStack(spacing: 14) {
                        SymbolTile(symbol: "faceid", color: Color(.systemGreen))
                        VStack(alignment: .leading, spacing: 2) {
                            Text("Kunci aplikasi").foregroundStyle(SlColor.text)
                            Text(model.canLock ? "Minta Face ID, Touch ID, atau kode sandi saat dibuka kembali" : "Pasang kode sandi di Pengaturan perangkat dulu").font(.footnote).foregroundStyle(SlColor.textMuted)
                        }
                    }
                }
                .tint(Color(.systemGreen)).disabled(!model.canLock).accessibilityIdentifier("account.lock")
            } header: { SlHeader("Akun & keamanan") }
            .textCase(nil)
            Section {
                if model.isOfficer { OpenRow(title: "Panduan peran", subtitle: "Langkah kerja sesuai peran Anda", symbol: "book", color: Color(.systemTeal)) { model.openPage(guidePath, label: "Panduan peran") } }
                OpenRow(title: "Alamat server", subtitle: URL(string: model.server)?.host ?? model.server, symbol: "server.rack", color: Color(.systemGray)) { sheet = .server }
                OpenRow(title: "Kebijakan privasi", symbol: "hand.raised", color: SlColor.primary) { model.openPage("/portal/privasi/", label: "Kebijakan privasi") }.accessibilityIdentifier("account.privacy")
                LabeledContent("Versi aplikasi", value: slVersion)
            } header: { SlHeader("Aplikasi") }
            .textCase(nil)
            UnofficialNoticeSection()
            Section {
                Button("Keluar", role: .destructive) { confirmLogout = true }.frame(maxWidth: .infinity).accessibilityIdentifier("account.logout")
                    .confirmationDialog("Keluar dari akun?", isPresented: $confirmLogout, titleVisibility: .visible) {
                        Button("Keluar", role: .destructive) { Task { await model.logout() } }
                        Button("Batal", role: .cancel) {}
                    } message: {
                        Text(model.outboxCount > 0 ? "\(model.outboxCount) laporan yang belum terkirim, sesi, dan draf pada akun ini akan dihapus dari perangkat." : "Sesi dan draf pada akun ini akan dihapus dari perangkat.")
                    }
            } footer: { Text("Sesi dan data lokal di perangkat ini ikut dihapus.") }
            Section {
                Button("Hapus akun", role: .destructive) { deletePassword = ""; deleteReason = ""; confirmDelete = true }.frame(maxWidth: .infinity).accessibilityIdentifier("account.delete")
            } footer: { Text("Akun langsung dikunci, lalu petugas menghapus akun beserta data pribadinya.") }
        }
        .slChrome("Akun", large: true)
        .sheet(item: $sheet) { item in Group { if item == .password { PasswordSheet() } else { ServerSheet() } }.environmentObject(model) }
        .alert("Hapus akun?", isPresented: $confirmDelete) {
            SecureField("Kata sandi", text: $deletePassword)
            TextField("Alasan (opsional)", text: $deleteReason)
            Button("Batal", role: .cancel) { deletePassword = "" }
            Button("Kunci & hapus", role: .destructive) {
                let password = deletePassword, reason = deleteReason
                deletePassword = ""
                Task { await model.deleteAccount(password: password, reason: reason) }
            }
        } message: {
            Text("Akun langsung dikunci dan tidak bisa dipakai masuk lagi. Petugas lalu menghapus akun beserta data pribadinya; arsip yang wajib disimpan menurut peraturan tetap disimpan. Data lokal di perangkat ini ikut dihapus.")
        }
    }
}

/// Lembar pengaturan pendek: isian dengan Batal dan Simpan di bilah navigasi.
private struct SettingSheet<Content: View>: View {
    @EnvironmentObject private var model: AppModel
    @Environment(\.dismiss) private var dismiss
    let title: String
    let ready: Bool
    let identifier: String
    /// Menyimpan; lembar tertutup bila tidak ada galat.
    let save: () async -> Void
    @ViewBuilder var content: () -> Content
    var body: some View {
        NavigationStack {
            Form { content() }
                .navigationTitle(title).navigationBarTitleDisplayMode(.inline)
                .toolbar {
                    ToolbarItem(placement: .cancellationAction) { Button("Batal") { model.error = ""; dismiss() }.disabled(model.busy) }
                    ToolbarItem(placement: .confirmationAction) {
                        Button("Simpan") { Task { await save(); if model.error.isEmpty { dismiss() } } }.fontWeight(.semibold).disabled(model.busy || !ready).accessibilityIdentifier(identifier)
                    }
                }
                .slSheetChrome()
        }
        .presentationDetents([.medium, .large]).presentationDragIndicator(.visible).interactiveDismissDisabled(model.busy)
    }
}

private struct PasswordSheet: View {
    @EnvironmentObject private var model: AppModel
    @State private var old = ""
    @State private var new = ""
    @State private var again = ""
    var body: some View {
        SettingSheet(title: "Ganti kata sandi", ready: !old.isEmpty && !new.isEmpty && new == again, identifier: "password.save", save: { await model.changePassword(old: old, new: new) }) {
            Section { SecureField("Kata sandi lama", text: $old).textContentType(.password) }
            Section {
                SecureField("Kata sandi baru", text: $new).textContentType(.newPassword)
                SecureField("Ulangi kata sandi baru", text: $again).textContentType(.newPassword)
            } footer: { if !again.isEmpty && new != again { Text("Kata sandi baru belum sama.").foregroundStyle(SlColor.danger700) } }
        }
    }
}

private struct ServerSheet: View {
    @EnvironmentObject private var model: AppModel
    @State private var server = ""
    var body: some View {
        SettingSheet(title: "Alamat server", ready: !server.isEmpty && server != model.server, identifier: "connection.save", save: { await model.changeServer(server) }) {
            Section {
                TextField("https://alamat-server", text: $server).keyboardType(.URL).textContentType(.URL).textInputAutocapitalization(.never).autocorrectionDisabled()
                    .accessibilityLabel("Alamat HTTPS server").accessibilityIdentifier("connection.server")
            } footer: { Text(model.authenticated ? "Mengganti alamat akan mengeluarkan Anda dari akun ini." : "Gunakan alamat HTTPS dari administrator sistem.") }
        }
        .onAppear { if server.isEmpty { server = model.server } }
    }
}
