import SwiftUI
import UIKit

/*
 * Komponen native iOS bersama: SF Symbols, tombol gaya sistem (bordered/borderedProminent),
 * kartu dan sel seperti daftar bergrup, isian berlatar sel, pesan melayang, dan bingkai
 * layar penuh dengan NavigationStack. Padanan Android ada di SlComponents.kt.
 */

// MARK: - Ikon & gambar

/// Ikon SF Symbol. Ukuran = kotak ikon; tebal mengikuti `stroke` lama (>= 2 = tebal).
struct SlIcon: View {
    let name: SlIconName
    var size: CGFloat = 20
    var stroke: CGFloat = 1.8
    /// Ikut Dynamic Type: ikon membesar bersama teks di sebelahnya.
    @ScaledMetric(relativeTo: .body) private var scale: CGFloat = 1
    init(_ name: SlIconName, size: CGFloat = 20, stroke: CGFloat = 1.8) { self.name = name; self.size = size; self.stroke = stroke }
    var body: some View {
        Image(systemName: name.symbol)
            .font(.system(size: size * scale * 0.82, weight: stroke >= 2 ? .semibold : .regular))
            .frame(width: size * scale, height: size * scale)
            .accessibilityHidden(true)
    }
}

/// Ikon putih di ubin berwarna, seperti daftar aplikasi Pengaturan.
struct SlIconTile: View {
    let icon: SlIconName
    var color: Color?
    var size: CGFloat = 30
    init(icon: SlIconName, color: Color? = nil, size: CGFloat = 30) { self.icon = icon; self.color = color; self.size = size }
    /// Ikut Dynamic Type, seperti ubin ikon di Pengaturan.
    @ScaledMetric(relativeTo: .body) private var scale: CGFloat = 1
    var body: some View {
        Image(systemName: icon.symbol)
            .font(.system(size: size * scale * 0.5, weight: .semibold))
            .foregroundStyle(.white)
            .frame(width: size * scale, height: size * scale)
            .background((color ?? icon.tileColor).gradient, in: RoundedRectangle(cornerRadius: SlRadius.tile, style: .continuous))
            .accessibilityHidden(true)
    }
}

private func drawLayers(_ layers: [SlVectorLayer], in context: inout GraphicsContext, scale: CGFloat, alpha: Double = 1) {
    let transform = CGAffineTransform(scaleX: scale, y: scale)
    for layer in layers {
        let path = layer.path.applying(transform)
        if let fill = layer.fill { context.fill(path, with: .color(fill.opacity(layer.opacity * alpha))) }
        if let stroke = layer.stroke {
            context.stroke(path, with: .color(stroke.opacity(layer.opacity * alpha)),
                           style: StrokeStyle(lineWidth: layer.width * scale, lineCap: .round, lineJoin: .round, dash: layer.dash.map { $0 * scale }))
        }
    }
}

/// Logo SimLahan (logo-mark.svg).
struct SlLogo: View {
    var size: CGFloat = 34
    var body: some View {
        Canvas { context, canvas in drawLayers(slLogoLayers, in: &context, scale: canvas.width / 32) }
            .frame(width: size, height: size).accessibilityHidden(true)
    }
}

/// Pola persil (--sl-parcels) samar di kartu sambutan.
struct SlParcelsHero: View {
    var alpha: Double = 0.3
    var body: some View {
        Canvas { context, canvas in
            let height = canvas.height * 1.2
            let scale = height / slParcelsSize.height
            let width = slParcelsSize.width * scale
            context.translateBy(x: (canvas.width - width) * 0.4, y: canvas.height - height)
            drawLayers(slParcelLayers, in: &context, scale: scale, alpha: alpha)
        }
        .allowsHitTesting(false).accessibilityHidden(true)
    }
}

// MARK: - Tab

enum SlTab: String, CaseIterable, Identifiable {
    case home, modules, field, account
    var id: String { rawValue }
    var label: String { switch self { case .home: "Beranda"; case .modules: "Data"; case .field: "Lapangan"; case .account: "Akun" } }
    var icon: SlIconName { switch self { case .home: .home; case .modules: .grid; case .field: .pin; case .account: .user } }
    /// Judul layar akar tab; sama dengan Android screenTitle.
    var title: String { switch self { case .home: "Beranda"; case .modules: "Data"; case .field: "Lapangan"; case .account: "Akun" } }
}

// MARK: - Kartu & teks

/// Kartu seperti sel daftar bergrup: latar sel sistem, sudut 12 berkesinambungan, tanpa garis.
struct SlCardModifier: ViewModifier {
    var padding: CGFloat = 16
    var color: Color = SlColor.surface
    var border: Color?
    var radius: CGFloat = SlRadius.card
    func body(content: Content) -> some View {
        content.padding(padding).frame(maxWidth: .infinity, alignment: .leading)
            .background(color, in: RoundedRectangle(cornerRadius: radius, style: .continuous))
            .overlay { if let border { RoundedRectangle(cornerRadius: radius, style: .continuous).strokeBorder(border, lineWidth: 1) } }
    }
}

extension View {
    func slCard(padding: CGFloat = 16, color: Color = SlColor.surface, border: Color? = nil, radius: CGFloat = SlRadius.card) -> some View {
        modifier(SlCardModifier(padding: padding, color: color, border: border, radius: radius))
    }
}

/// Isi baris untuk List: ubin ikon, judul, keterangan. Panah ditambahkan sistem oleh NavigationLink.
struct SlRowLabel: View {
    let title: String
    var subtitle: String = ""
    var icon: SlIconName?
    var tint: Color?
    var body: some View {
        HStack(spacing: 14) {
            if let icon { SlIconTile(icon: icon, color: tint) }
            VStack(alignment: .leading, spacing: 2) {
                Text(title).font(.body).foregroundStyle(SlColor.text).multilineTextAlignment(.leading)
                if !subtitle.isEmpty { Text(subtitle).font(.footnote).foregroundStyle(SlColor.textMuted).multilineTextAlignment(.leading).lineLimit(3) }
            }
        }
        .padding(.vertical, 2)
    }
}

/// Baris berbentuk sel tersendiri (di luar List): ubin ikon, judul, keterangan, panah.
struct SlListRow: View {
    let title: String
    var subtitle: String = ""
    var icon: SlIconName?
    var body: some View {
        HStack(spacing: 12) {
            SlRowLabel(title: title, subtitle: subtitle, icon: icon)
            Spacer(minLength: 0)
            Image(systemName: "chevron.right").font(.footnote.weight(.semibold)).foregroundStyle(Color(.tertiaryLabel))
        }
        .padding(.horizontal, 16).padding(.vertical, 11)
        .frame(maxWidth: .infinity, alignment: .leading)
        .background(SlColor.surface, in: RoundedRectangle(cornerRadius: SlRadius.card, style: .continuous))
        .contentShape(Rectangle())
    }
}

/// Judul besar di dalam isi layar.
struct SlScreenTitle: View {
    let title: String
    var subtitle: String = ""
    var body: some View {
        VStack(alignment: .leading, spacing: 4) {
            Text(title).font(SlType.headline).foregroundStyle(SlColor.text).accessibilityAddTraits(.isHeader)
            if !subtitle.isEmpty { Text(subtitle).font(.subheadline).foregroundStyle(SlColor.textMuted) }
        }.frame(maxWidth: .infinity, alignment: .leading)
    }
}

/// Judul kelompok seperti judul bagian daftar bergrup (huruf biasa, bukan kapital semua).
struct SlSectionLabel: View {
    let text: String
    init(_ text: String) { self.text = text }
    var body: some View {
        Text(text).font(.footnote).foregroundStyle(SlColor.textMuted).padding(.top, 12).padding(.leading, 16)
            .frame(maxWidth: .infinity, alignment: .leading).accessibilityAddTraits(.isHeader)
    }
}

/// Label kecil membulat (peran, status).
struct SlPill: View {
    let text: String
    var background: Color = Color(.tertiarySystemFill)
    var foreground: Color = SlColor.text
    var border: Color?
    var body: some View {
        Text(text).font(.caption.weight(.medium)).foregroundStyle(foreground).lineLimit(1)
            .padding(.horizontal, 10).padding(.vertical, 4)
            .background(background, in: Capsule())
            .overlay { if let border { Capsule().strokeBorder(border, lineWidth: 1) } }
    }
}

/// Baris yang membungkus ke bawah (FlowRow Android).
struct SlFlow: Layout {
    var spacing: CGFloat = 6
    var alignment: HorizontalAlignment = .leading
    func sizeThatFits(proposal: ProposedViewSize, subviews: Subviews, cache: inout ()) -> CGSize {
        let width = proposal.width ?? .infinity
        var x: CGFloat = 0, y: CGFloat = 0, line: CGFloat = 0, widest: CGFloat = 0
        for view in subviews {
            let size = view.sizeThatFits(.unspecified)
            if x > 0 && x + size.width > width { y += line + spacing; x = 0; line = 0 }
            x += size.width + spacing; line = max(line, size.height); widest = max(widest, x - spacing)
        }
        return CGSize(width: proposal.width ?? widest, height: y + line)
    }
    func placeSubviews(in bounds: CGRect, proposal: ProposedViewSize, subviews: Subviews, cache: inout ()) {
        var rows: [[(LayoutSubview, CGSize)]] = [[]]
        var x: CGFloat = 0
        for view in subviews {
            let size = view.sizeThatFits(.unspecified)
            if x > 0 && x + size.width > bounds.width { rows.append([]); x = 0 }
            rows[rows.count - 1].append((view, size)); x += size.width + spacing
        }
        var y = bounds.minY
        for row in rows {
            let rowWidth = row.map { $0.1.width }.reduce(0, +) + spacing * CGFloat(max(0, row.count - 1))
            var cursor = alignment == .center ? bounds.minX + (bounds.width - rowWidth) / 2 : bounds.minX
            let height = row.map { $0.1.height }.max() ?? 0
            for (view, size) in row {
                view.place(at: CGPoint(x: cursor, y: y + (height - size.height) / 2), proposal: ProposedViewSize(size))
                cursor += size.width + spacing
            }
            y += height + spacing
        }
    }
}

/// Kartu sambutan berwarna merek dengan pola persil samar.
struct SlHero: View {
    let title: String
    var subtitle: String = ""
    var chips: [String] = []
    var body: some View {
        VStack(alignment: .leading, spacing: 0) {
            Text(title).font(.title2.weight(.bold)).foregroundStyle(.white)
            if !subtitle.isEmpty { Text(subtitle).font(.subheadline).foregroundStyle(.white.opacity(0.85)).padding(.top, 4) }
            if !chips.isEmpty {
                SlFlow { ForEach(chips, id: \.self) { SlPill(text: $0, background: .white.opacity(0.18), foreground: .white) } }
                    .padding(.top, 12)
            }
        }
        .padding(20)
        .frame(maxWidth: .infinity, alignment: .leading)
        .background {
            ZStack {
                LinearGradient(colors: [SlColor.chrome, SlColor.chromeRaised], startPoint: .topLeading, endPoint: .bottomTrailing)
                SlParcelsHero()
            }
        }
        .clipShape(RoundedRectangle(cornerRadius: 16, style: .continuous))
    }
}

/// Baris label–nilai.
struct SlKeyValue: View {
    let label: String
    let value: String
    var body: some View {
        VStack(alignment: .leading, spacing: 2) {
            Text(label).font(.footnote).foregroundStyle(SlColor.textMuted)
            Text(value.isEmpty ? "–" : value).font(.body).foregroundStyle(SlColor.text).textSelection(.enabled)
        }
        .frame(maxWidth: .infinity, alignment: .leading)
        .accessibilityElement(children: .combine)
    }
}

// MARK: - Tombol

enum SlButtonKind { case primary, outline, accent, danger, dangerFill, onDark }

/// Tombol sistem iOS: borderedProminent (utama), bordered (sekunder), warna merah untuk hapus.
struct SlButtonStyle: PrimitiveButtonStyle {
    var kind: SlButtonKind = .primary
    var fullWidth = false
    var minHeight: CGFloat = 44
    var fontSize: CGFloat = 15
    @ViewBuilder func makeBody(configuration: Configuration) -> some View {
        let label = configuration.label.frame(maxWidth: fullWidth ? .infinity : nil)
        let button = Button(role: configuration.role, action: configuration.trigger) { label }
            .controlSize(fullWidth || minHeight > 46 ? .large : .regular)
        switch kind {
        case .primary: button.buttonStyle(.borderedProminent).tint(SlColor.primary)
        case .dangerFill: button.buttonStyle(.borderedProminent).tint(SlColor.danger600)
        case .accent: button.buttonStyle(.borderedProminent).tint(SlColor.accent500).foregroundStyle(Color.black)
        case .outline: button.buttonStyle(.bordered).tint(SlColor.primary)
        case .danger: button.buttonStyle(.bordered).tint(SlColor.danger600)
        case .onDark: button.buttonStyle(.bordered).tint(.white)
        }
    }
}

/// Isi tombol: SF Symbol + teks.
struct SlButtonLabel: View {
    let text: String
    var icon: SlIconName?
    init(_ text: String, icon: SlIconName? = nil) { self.text = text; self.icon = icon }
    var body: some View {
        if let icon { Label(text, systemImage: icon.symbol) } else { Text(text) }
    }
}

/// Tombol teks tanpa bingkai (gaya tautan sistem).
struct SlLinkStyle: PrimitiveButtonStyle {
    var color: Color = SlColor.link
    var font: Font = .body
    func makeBody(configuration: Configuration) -> some View {
        Button(role: configuration.role, action: configuration.trigger) { configuration.label }
            .buttonStyle(.borderless).tint(color).font(font)
            .frame(minHeight: 36)
    }
}

/// Tombol ikon bundar (alat peta, panorama).
struct SlIconButton: View {
    let icon: SlIconName
    let description: String
    let action: () -> Void
    var body: some View {
        Button(action: action) { Image(systemName: icon.symbol).font(.body.weight(.semibold)).frame(width: 24, height: 24) }
            .buttonStyle(.bordered).buttonBorderShape(.circle).controlSize(.large).tint(SlColor.primary)
            .accessibilityLabel(description)
    }
}

// MARK: - Isian

/// Label isian di atas kotak; tanda bintang wajib merah.
struct SlFieldLabel: View {
    let text: String
    init(_ text: String) { self.text = text }
    var body: some View {
        Group {
            if text.hasSuffix(" *") { Text(String(text.dropLast(2))) + Text(" *").foregroundColor(SlColor.danger600) }
            else { Text(text) }
        }
        .font(.footnote.weight(.medium)).foregroundStyle(SlColor.textMuted).padding(.bottom, 6).padding(.leading, 4)
        .frame(maxWidth: .infinity, alignment: .leading)
    }
}

/// Kotak isian: latar sel sistem, sudut 10, garis tint saat fokus dan merah saat galat.
struct SlFieldBox: ViewModifier {
    var focused = false
    var error = false
    var enabled = true
    func body(content: Content) -> some View {
        let shape = RoundedRectangle(cornerRadius: SlRadius.field, style: .continuous)
        return content
            .padding(.horizontal, 14).padding(.vertical, 12)
            .frame(maxWidth: .infinity, minHeight: 46, alignment: .leading)
            .background(enabled ? SlColor.surface : Color(.tertiarySystemFill), in: shape)
            .overlay {
                if error { shape.strokeBorder(SlColor.danger600, lineWidth: 1.5) }
                else if focused { shape.strokeBorder(SlColor.primary, lineWidth: 1.5) }
            }
    }
}

/// Isian teks dengan label di atas.
struct SlTextField: View {
    let label: String?
    @Binding var text: String
    var placeholder = ""
    var icon: SlIconName?
    var secure = false
    var multiline = false
    var error = false
    var identifier: String?
    var keyboard: UIKeyboardType = .default
    var content: UITextContentType?
    var autocapitalize = true
    @FocusState private var focused: Bool
    @State private var reveal = false
    @Environment(\.isEnabled) private var enabled
    var body: some View {
        VStack(alignment: .leading, spacing: 0) {
            if let label { SlFieldLabel(label) }
            HStack(alignment: multiline ? .top : .center, spacing: 10) {
                if let icon { SlIcon(icon, size: 18).foregroundStyle(SlColor.textMuted) }
                field
                    .font(.body).foregroundStyle(enabled ? SlColor.text : SlColor.textMuted)
                    .focused($focused)
                    .keyboardType(keyboard).textContentType(content)
                    .textInputAutocapitalization(autocapitalize ? .sentences : .never).autocorrectionDisabled(!autocapitalize)
                    .accessibilityLabel(label ?? placeholder)
                    .modifier(OptionalIdentifier(identifier: identifier))
                if secure {
                    Button { reveal.toggle() } label: { Image(systemName: reveal ? "eye.slash" : "eye").foregroundStyle(SlColor.textMuted) }
                        .buttonStyle(.borderless).accessibilityLabel(reveal ? "Sembunyikan kata sandi" : "Lihat kata sandi")
                }
            }
            .modifier(SlFieldBox(focused: focused, error: error, enabled: enabled))
        }
    }
    @ViewBuilder private var field: some View {
        let prompt = Text(placeholder)
        if secure && !reveal { SecureField("", text: $text, prompt: prompt) }
        else if multiline { TextField("", text: $text, prompt: prompt, axis: .vertical).lineLimit(4...10) }
        else { TextField("", text: $text, prompt: prompt) }
    }
}

struct OptionalIdentifier: ViewModifier {
    let identifier: String?
    func body(content: Content) -> some View {
        if let identifier { content.accessibilityIdentifier(identifier) } else { content }
    }
}

/// Kotak pilihan: tampak seperti isian, diketuk untuk memilih.
struct SlSelectBox: View {
    let label: String?
    let value: String
    var placeholder = "Pilih…"
    var icon: SlIconName = .chevronDown
    let action: () -> Void
    @Environment(\.isEnabled) private var enabled
    var body: some View {
        VStack(alignment: .leading, spacing: 0) {
            if let label { SlFieldLabel(label) }
            Button(action: action) {
                HStack(spacing: 10) {
                    Text(value.isEmpty ? placeholder : value).font(.body)
                        .foregroundStyle(value.isEmpty ? SlColor.textSubtle : enabled ? SlColor.text : SlColor.textMuted)
                        .multilineTextAlignment(.leading)
                    Spacer(minLength: 0)
                    Image(systemName: icon == .chevronDown ? "chevron.up.chevron.down" : icon.symbol).font(.footnote.weight(.semibold)).foregroundStyle(SlColor.textMuted)
                }
                .modifier(SlFieldBox(enabled: enabled)).contentShape(Rectangle())
            }
            .buttonStyle(.plain).accessibilityLabel((label ?? "") + ", " + (value.isEmpty ? placeholder : value))
        }
    }
}

/// Teks pembuka di atas daftar bergrup. Dipasang sebagai kepala bagian, karena isi baris dipotong
/// mengikuti sudut membulat kelompoknya sehingga huruf di tepinya bisa hilang.
struct SlListIntro<Content: View>: View {
    @ViewBuilder let content: Content
    var body: some View {
        Section {} header: {
            content.frame(maxWidth: .infinity, alignment: .leading)
                .listRowInsets(EdgeInsets(top: 4, leading: 4, bottom: 4, trailing: 4))
        }
        .textCase(nil) // tiap bagian sendiri-sendiri: bila List-nya juga diberi, iOS 18 kembali memakai huruf kapital
    }
}

struct SlHelp: View {
    let text: String
    init(_ text: String) { self.text = text }
    var body: some View { Text(text).font(.footnote).foregroundStyle(SlColor.textMuted).padding(.top, 6).padding(.horizontal, 4).frame(maxWidth: .infinity, alignment: .leading) }
}

struct SlFieldError: View {
    let text: String
    init(_ text: String) { self.text = text }
    var body: some View {
        Label(text, systemImage: "exclamationmark.circle.fill").font(.footnote).foregroundStyle(SlColor.danger600)
            .padding(.top, 6).padding(.horizontal, 4).frame(maxWidth: .infinity, alignment: .leading)
    }
}

/// Saklar sistem.
struct SlToggle: View {
    let label: String
    @Binding var isOn: Bool
    var body: some View {
        Toggle(isOn: $isOn) { Text(label).font(.body).foregroundStyle(SlColor.text) }.tint(SlColor.primary)
    }
}

// MARK: - Pesan

/// Pesan melayang: galat (merah) atau info (centang hijau) dengan latar material.
struct SlMessage: View {
    let text: String
    let failure: Bool
    var dismiss: (() -> Void)?
    var body: some View {
        HStack(alignment: .top, spacing: 10) {
            Image(systemName: failure ? "exclamationmark.triangle.fill" : "checkmark.circle.fill")
                .font(.body).foregroundStyle(failure ? SlColor.danger600 : SlColor.success600)
            Text(text).font(.subheadline).foregroundStyle(SlColor.text).frame(maxWidth: .infinity, alignment: .leading)
                .fixedSize(horizontal: false, vertical: true)
            if let dismiss {
                Button(action: dismiss) { Image(systemName: "xmark").font(.footnote.weight(.semibold)).foregroundStyle(SlColor.textMuted).frame(width: 28, height: 28)
                    // Area ketuk 44×44 pt (HIG) tanpa mengubah tata letak pesan.
                    .padding(8).contentShape(Rectangle()).padding(-8) }
                    .buttonStyle(.borderless).accessibilityLabel("Tutup pesan")
            }
        }
        .padding(.leading, 14).padding(.trailing, 8).padding(.vertical, 12)
        .background(.regularMaterial, in: RoundedRectangle(cornerRadius: 14, style: .continuous))
        .overlay { RoundedRectangle(cornerRadius: 14, style: .continuous).strokeBorder(failure ? SlColor.danger600.opacity(0.35) : SlColor.border, lineWidth: 0.5) }
        .shadow(color: .black.opacity(0.12), radius: 12, y: 4)
        .accessibilityElement(children: .contain)
    }
}

/// Indikator proses tipis di bawah bilah atas (peta, lapisan).
struct SlProgress: View {
    var body: some View {
        TimelineView(.animation) { timeline in
            GeometryReader { geometry in
                let phase = timeline.date.timeIntervalSinceReferenceDate.truncatingRemainder(dividingBy: 1.4) / 1.4
                let width = geometry.size.width * 0.35
                Rectangle().fill(SlColor.primary.opacity(0.15))
                    .overlay(alignment: .leading) { Capsule().fill(SlColor.primary).frame(width: width).offset(x: -width + (geometry.size.width + width) * phase) }
                    .clipped()
            }
        }
        .frame(height: 2).accessibilityLabel("Memproses")
    }
}

// MARK: - Bingkai layar

/// Layar penuh (peta, panorama, tanda tangan) dengan bilah navigasi sistem, tombol Tutup, dan strip penyangkalan.
struct SlFullScreen<Content: View>: View {
    let title: String
    var subtitle = ""
    let close: () -> Void
    @ViewBuilder var content: () -> Content
    var body: some View {
        NavigationStack {
            content()
                .frame(maxWidth: .infinity, maxHeight: .infinity, alignment: .top)
                .background(SlColor.bg.ignoresSafeArea())
                .navigationBarTitleDisplayMode(.inline)
                .toolbar {
                    ToolbarItem(placement: .principal) {
                        VStack(spacing: 0) {
                            Text(title).font(.headline).lineLimit(1)
                            if !subtitle.isEmpty { Text(subtitle).font(.caption2).foregroundStyle(SlColor.textMuted).lineLimit(1) }
                        }
                        .accessibilityElement(children: .combine).accessibilityAddTraits(.isHeader)
                    }
                    ToolbarItem(placement: .cancellationAction) {
                        Button(action: close) { Image(systemName: "xmark") }
                            .accessibilityLabel("Tutup").accessibilityIdentifier("chrome.back")
                    }
                }
                .slSheetChrome()
        }
    }
}

/// Isi layar bergulir dengan jarak antarbaris dan tepi 16 di atas latar bergrup sistem.
struct SlScroll<Content: View>: View {
    var spacing: CGFloat = 10
    @ViewBuilder var content: () -> Content
    var body: some View {
        ScrollView { VStack(alignment: .leading, spacing: spacing) { content() }.padding(16).padding(.bottom, 16) }
            .background(SlColor.bg)
            .scrollDismissesKeyboard(.interactively)
    }
}

// MARK: - Bilah navigasi, pesan, dan penyangkalan per layar

/// Bilah navigasi sistem (judul besar untuk akar tab), indikator proses, pesan melayang,
/// dan strip penyangkalan di bawah layar. Dipakai semua layar dalam NavigationStack.
struct SlChrome: ViewModifier {
    @EnvironmentObject private var model: AppModel
    let title: String
    let large: Bool
    func body(content: Content) -> some View {
        content
            .navigationTitle(title)
            .navigationBarTitleDisplayMode(large ? .large : .inline)
            .toolbar {
                ToolbarItem(placement: .topBarTrailing) {
                    if model.busy { ProgressView().accessibilityLabel("Memproses") }
                }
            }
            .overlay(alignment: .bottom) { SlMessages().padding(.horizontal, 12).padding(.bottom, 8) }
            .slDisclaimer()
    }
}

/// Pesan galat/info aktif. Info hilang sendiri setelah 4 detik; galat ditutup pengguna.
struct SlMessages: View {
    @EnvironmentObject private var model: AppModel
    var body: some View {
        VStack(spacing: 8) {
            if !model.error.isEmpty {
                SlMessage(text: model.error, failure: true) { withAnimation { model.error = "" } }
                    .transition(.move(edge: .bottom).combined(with: .opacity))
            }
            if !model.notice.isEmpty {
                SlMessage(text: model.notice, failure: false) { withAnimation { model.notice = "" } }
                    .transition(.move(edge: .bottom).combined(with: .opacity))
                    .task(id: model.notice) {
                        let shown = model.notice
                        try? await Task.sleep(for: .seconds(4))
                        if !Task.isCancelled && model.notice == shown { withAnimation { model.notice = "" } }
                    }
            }
        }
        .animation(.snappy, value: model.error)
        .animation(.snappy, value: model.notice)
    }
}

extension View {
    /// Layar dengan bilah navigasi sistem. `large` = judul besar (akar tab).
    func slChrome(_ title: String, large: Bool = false) -> some View {
        modifier(SlChrome(title: title, large: large))
    }
    /// Strip "Bukan aplikasi resmi pemerintah" tetap di bawah layar, dengan lembar sumber resmi.
    func slDisclaimer() -> some View { modifier(SlDisclaimer()) }
    /// Lembar/layar penuh di atas layar lain: pesan melayang dan strip penyangkalan sendiri.
    func slSheetChrome() -> some View {
        overlay(alignment: .bottom) { SlMessages().padding(.horizontal, 12).padding(.bottom, 8) }.slDisclaimer()
    }
}
