import SwiftUI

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
                    .font(.footnote).lineLimit(4).multilineTextAlignment(.leading)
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
                Section("Sumber resmi") { ForEach(officialLinks) { OfficialLinkRow(item: $0) } }.textCase(nil)
            }
            .listStyle(.insetGrouped)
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
    @EnvironmentObject private var model: AppModel
    let close: () -> Void
    @State private var route = PageRoute(officialSourcesPath, label: "Sumber informasi")
    var body: some View {
        NavigationStack {
            PageScreen(route: route)
                .toolbar { ToolbarItem(placement: .cancellationAction) { Button("Tutup", action: close) } }
        }
        // Tautan ke halaman lain terbuka di layar di belakang, jadi lembar ini ditutup.
        .onChange(of: ObjectIdentifier(model.current)) { close() }
    }
}

/// Bagian penyangkalan di halaman masuk dan Akun.
struct UnofficialNoticeSection: View {
    @EnvironmentObject private var model: AppModel
    var body: some View {
        Section {
            Text(unofficialNotice).font(.subheadline).foregroundStyle(SlColor.textMuted).padding(.vertical, 2)
                .accessibilityIdentifier("unofficial.notice")
            ForEach(officialLinks) { OfficialLinkRow(item: $0) }
            OpenRow(title: "Sumber informasi resmi") { model.openPage(officialSourcesPath, label: "Sumber informasi") }
                .accessibilityIdentifier("unofficial.sources")
        } header: { SlHeader("Bukan aplikasi pemerintah") }
        .textCase(nil)
    }
}
