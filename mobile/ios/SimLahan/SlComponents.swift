import SwiftUI
import UIKit

/*
 * Komponen SimLahan "bingkai peta", sama dengan web (backend/utils/static/simlahan/tokens.css)
 * dan Android (SlComponents.kt): bilah navy + garis tepi peta, huruf Plus Jakarta Sans,
 * kartu putih bergaris, tombol radius 6, isian berlabel di atas. Ubah keduanya bersamaan.
 */

// MARK: - Huruf

extension Font {
    /// Plus Jakarta Sans (instans statis 400–800 dari huruf variabel web).
    static func sl(_ size: CGFloat, _ weight: Int = 400, relativeTo style: Font.TextStyle = .body) -> Font {
        .custom("PlusJakartaSansSL-W\(weight)", size: size, relativeTo: style)
    }
}

/// Skala huruf web, sama dengan SlTypography di Android.
enum SlType {
    static let headline = Font.sl(22, 750, relativeTo: .title2)
    static let titleLarge = Font.sl(19, 700, relativeTo: .title3)
    static let titleMedium = Font.sl(17, 650, relativeTo: .headline)
    static let titleSmall = Font.sl(15, 650, relativeTo: .headline)
    static let bodyLarge = Font.sl(16, 400, relativeTo: .body)
    static let body = Font.sl(15, 400, relativeTo: .body)
    static let bodySmall = Font.sl(13, 400, relativeTo: .footnote)
    static let label = Font.sl(15, 600, relativeTo: .body)
    static let labelMedium = Font.sl(13, 600, relativeTo: .footnote)
    static let labelSmall = Font.sl(12, 500, relativeTo: .caption)
}

// MARK: - Ikon & gambar

/// Ikon garis web (24×24, garis 1,8, ujung bulat). Warna mengikuti foregroundStyle.
struct SlIcon: View {
    let name: SlIconName
    var size: CGFloat = 20
    var stroke: CGFloat = 1.8
    init(_ name: SlIconName, size: CGFloat = 20, stroke: CGFloat = 1.8) { self.name = name; self.size = size; self.stroke = stroke }
    var body: some View {
        Canvas { context, canvas in
            let scale = canvas.width / 24
            let transform = CGAffineTransform(scaleX: scale, y: scale)
            for (path, filled) in name.parts {
                let scaled = path.applying(transform)
                if filled { context.fill(scaled, with: .foreground) }
                else { context.stroke(scaled, with: .foreground, style: StrokeStyle(lineWidth: stroke * scale, lineCap: .round, lineJoin: .round)) }
            }
        }
        .frame(width: size, height: size)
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

/// Garis tepi peta: segmen 28 pt kuning/putih (--sl-neatline) atau kuning/navy di atas putih.
struct SlNeatline: View {
    var colors: [Color] = slNeatlineColors
    var height: CGFloat = 3
    var body: some View {
        Canvas { context, canvas in
            var x: CGFloat = 0, index = 0
            while x < canvas.width {
                context.fill(Path(CGRect(x: x, y: 0, width: min(SlSize.neatlineSegment, canvas.width - x), height: canvas.height)), with: .color(colors[index % colors.count]))
                x += SlSize.neatlineSegment; index += 1
            }
        }
        .frame(height: height).frame(maxWidth: .infinity).accessibilityHidden(true)
    }
}

/// Pola persil (--sl-parcels) halaman masuk: kanan -120, bawah -40, lebar min(1100, 140%).
struct SlParcelsLogin: View {
    var body: some View {
        Canvas { context, canvas in
            let width = min(1100, canvas.width * 1.4)
            let scale = width / slParcelsSize.width
            let height = slParcelsSize.height * scale
            context.translateBy(x: canvas.width + 120 - width, y: canvas.height + 40 - height)
            drawLayers(slParcelLayers, in: &context, scale: scale)
        }
        .allowsHitTesting(false).accessibilityHidden(true)
    }
}

/// Pola persil kartu navy (portal di HP: posisi 40% 100%, tinggi 120%, opasitas .35).
struct SlParcelsHero: View {
    var alpha: Double = 0.35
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

// MARK: - Bilah atas & tab

/// Bilah atas navy + garis tepi peta, seperti .topbar pusat komando.
struct SlTopBar<Actions: View>: View {
    let title: String
    let subtitle: String
    var back: (() -> Void)?
    @ViewBuilder var actions: () -> Actions
    var body: some View {
        VStack(spacing: 0) {
            HStack(spacing: 10) {
                if let back {
                    Button(action: back) { SlIcon(.back, size: 22).frame(width: 40, height: 44).contentShape(Rectangle()) }
                        .buttonStyle(.plain).foregroundStyle(SlColor.chromeFg).accessibilityLabel("Kembali").accessibilityIdentifier("chrome.back")
                }
                SlLogo(size: 34)
                VStack(alignment: .leading, spacing: 0) {
                    Text(title).font(.sl(16, 750)).tracking(-0.16).foregroundStyle(SlColor.chromeFg).lineLimit(1)
                    if !subtitle.isEmpty { Text(subtitle).font(.sl(12)).foregroundStyle(SlColor.chromeMuted).lineLimit(1) }
                }
                Spacer(minLength: 0)
                actions()
            }
            .padding(.leading, back == nil ? 14 : 2).padding(.trailing, 10).padding(.vertical, 6)
            .frame(minHeight: 58)
            SlNeatline()
        }
        .background(SlColor.chrome.ignoresSafeArea(edges: .top))
    }
}

/// Tombol kecil di bilah navy (.topbar .btn-small).
struct SlChromeButton: View {
    let icon: SlIconName
    let description: String
    var label: String?
    let action: () -> Void
    @Environment(\.isEnabled) private var enabled
    var body: some View {
        Button(action: action) {
            HStack(spacing: 6) {
                SlIcon(icon, size: 18)
                if let label { Text(label).font(.sl(13, 600)) }
            }
            .foregroundStyle(SlColor.chromeFg.opacity(enabled ? 1 : 0.5))
            .padding(.horizontal, 9).padding(.vertical, 6).frame(minWidth: 40, minHeight: 40)
            .overlay(RoundedRectangle(cornerRadius: SlSize.radius).stroke(SlColor.chromeLine, lineWidth: 1))
            .contentShape(Rectangle())
        }
        .buttonStyle(.plain).accessibilityLabel(description)
    }
}

enum SlTab: String, CaseIterable, Identifiable {
    case home, modules, field, account
    var id: String { rawValue }
    var label: String { switch self { case .home: "Beranda"; case .modules: "Data"; case .field: "Lapangan"; case .account: "Akun" } }
    var icon: SlIconName { switch self { case .home: .home; case .modules: .grid; case .field: .pin; case .account: .user } }
    /// Keterangan di bawah judul bilah atas; sama dengan Android screenSubtitle.
    var subtitle: String { switch self { case .home: "Beranda"; case .modules: "Data"; case .field: "Lapangan"; case .account: "Akun & koneksi" } }
}

/// Bilah tab bawah (.tabbar): tab aktif bergaris kuning di atas, latar abu muda, ikon lebih tebal.
struct SlTabBar: View {
    @Binding var selected: SlTab
    var body: some View {
        VStack(spacing: 0) {
            Rectangle().fill(SlColor.border).frame(height: 1)
            HStack(spacing: 0) {
                ForEach(SlTab.allCases) { tab in
                    let active = tab == selected
                    Button { selected = tab } label: {
                        VStack(spacing: 3) {
                            SlIcon(tab.icon, size: 22, stroke: active ? 2.1 : 1.8)
                            Text(tab.label).font(.sl(11, active ? 750 : 500)).lineLimit(1)
                        }
                        .foregroundStyle(active ? SlColor.chrome : SlColor.textMuted)
                        .frame(maxWidth: .infinity, minHeight: 58)
                        .background(active ? SlColor.gray50 : Color.clear)
                        .overlay(alignment: .top) { if active { Rectangle().fill(SlColor.accent500).frame(height: 3) } }
                        .contentShape(Rectangle())
                    }
                    .buttonStyle(.plain)
                    .accessibilityAddTraits(active ? [.isSelected] : [])
                    .accessibilityIdentifier("tab." + tab.rawValue)
                }
            }
        }
        .background(SlColor.surface.ignoresSafeArea(edges: .bottom))
    }
}

// MARK: - Kartu & teks

/// Kartu putih bergaris (.card): radius 12, garis #e0e7ee, bayangan xs.
struct SlCardModifier: ViewModifier {
    var padding: CGFloat = 16
    var color: Color = SlColor.surface
    var border: Color = SlColor.border
    var radius: CGFloat = SlSize.radiusLg
    func body(content: Content) -> some View {
        content.padding(padding).frame(maxWidth: .infinity, alignment: .leading)
            .background(RoundedRectangle(cornerRadius: radius).fill(color).shadow(color: SlColor.chrome.opacity(0.05), radius: 0, x: 0, y: 1))
            .overlay(RoundedRectangle(cornerRadius: radius).stroke(border, lineWidth: 1))
    }
}

extension View {
    func slCard(padding: CGFloat = 16, color: Color = SlColor.surface, border: Color = SlColor.border, radius: CGFloat = SlSize.radiusLg) -> some View {
        modifier(SlCardModifier(padding: padding, color: color, border: border, radius: radius))
    }
}

/// Isi baris daftar (.list li): ikon dalam kotak biru muda, judul, keterangan, panah.
struct SlListRow: View {
    let title: String
    var subtitle: String = ""
    var icon: SlIconName?
    var body: some View {
        HStack(spacing: 12) {
            if let icon {
                SlIcon(icon, size: 20).foregroundStyle(SlColor.brand700)
                    .frame(width: 36, height: 36).background(RoundedRectangle(cornerRadius: SlSize.radius).fill(SlColor.primarySoft))
            }
            VStack(alignment: .leading, spacing: 2) {
                Text(title).font(.sl(15, 600)).foregroundStyle(SlColor.text).multilineTextAlignment(.leading)
                if !subtitle.isEmpty { Text(subtitle).font(SlType.bodySmall).foregroundStyle(SlColor.textMuted).multilineTextAlignment(.leading) }
            }
            Spacer(minLength: 0)
            SlIcon(.chevronRight, size: 18).foregroundStyle(SlColor.gray400)
        }
        .padding(.horizontal, 14).padding(.vertical, 12)
        .frame(maxWidth: .infinity, alignment: .leading)
        .background(RoundedRectangle(cornerRadius: 10).fill(SlColor.surface).shadow(color: SlColor.chrome.opacity(0.05), radius: 0, x: 0, y: 1))
        .overlay(RoundedRectangle(cornerRadius: 10).stroke(SlColor.border, lineWidth: 1))
        .contentShape(Rectangle())
    }
}

/// Judul layar dengan keterangan abu.
struct SlScreenTitle: View {
    let title: String
    var subtitle: String = ""
    var body: some View {
        VStack(alignment: .leading, spacing: 4) {
            Text(title).font(SlType.headline).tracking(-0.44).foregroundStyle(SlColor.gray950)
            if !subtitle.isEmpty { Text(subtitle).font(SlType.body).foregroundStyle(SlColor.textMuted) }
        }.frame(maxWidth: .infinity, alignment: .leading)
    }
}

/// Judul kelompok (tanpa huruf kapital semua).
struct SlSectionLabel: View {
    let text: String
    init(_ text: String) { self.text = text }
    var body: some View {
        Text(text).font(.sl(13, 700)).foregroundStyle(SlColor.textMuted).padding(.top, 10)
            .frame(maxWidth: .infinity, alignment: .leading).accessibilityAddTraits(.isHeader)
    }
}

/// Label kecil membulat (.pill).
struct SlPill: View {
    let text: String
    var background: Color = SlColor.gray100
    var foreground: Color = SlColor.text
    var border: Color?
    var body: some View {
        Text(text).font(.sl(12, 600)).foregroundStyle(foreground).lineLimit(1)
            .padding(.horizontal, 9).padding(.vertical, 3)
            .background(Capsule().fill(background))
            .overlay { if let border { Capsule().stroke(border, lineWidth: 1) } }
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

/// Kartu navy dengan pola persil (hero portal).
struct SlHero: View {
    let title: String
    var subtitle: String = ""
    var chips: [String] = []
    var body: some View {
        VStack(alignment: .leading, spacing: 0) {
            Text(title).font(SlType.headline).tracking(-0.44).foregroundStyle(SlColor.chromeFg)
            if !subtitle.isEmpty { Text(subtitle).font(SlType.body).foregroundStyle(SlColor.chromeMuted).padding(.top, 6) }
            if !chips.isEmpty {
                SlFlow { ForEach(chips, id: \.self) { SlPill(text: $0, background: SlColor.chromeRaised, foreground: SlColor.chromeFg, border: SlColor.chromeLine) } }
                    .padding(.top, 14)
            }
        }
        .padding(.horizontal, 20).padding(.vertical, 22)
        .frame(maxWidth: .infinity, alignment: .leading)
        .background { ZStack { SlColor.chrome; SlParcelsHero() } }
        .clipShape(RoundedRectangle(cornerRadius: SlSize.radiusLg))
    }
}

/// Baris label–nilai (tabel kv web).
struct SlKeyValue: View {
    let label: String
    let value: String
    var body: some View {
        VStack(alignment: .leading, spacing: 2) {
            Text(label).font(SlType.labelMedium).foregroundStyle(SlColor.textMuted)
            Text(value).font(SlType.body).foregroundStyle(SlColor.text).textSelection(.enabled)
        }.frame(maxWidth: .infinity, alignment: .leading)
    }
}

// MARK: - Tombol

enum SlButtonKind { case primary, outline, accent, danger, dangerFill, onDark }

/// Tombol web (.btn): radius 6, tinggi min 44, 15/600; nonaktif opasitas .5.
struct SlButtonStyle: ButtonStyle {
    var kind: SlButtonKind = .primary
    var fullWidth = false
    var minHeight: CGFloat = 44
    var fontSize: CGFloat = 15
    @Environment(\.isEnabled) private var enabled
    func makeBody(configuration: Configuration) -> some View {
        let pressed = configuration.isPressed
        let (container, foreground, line): (Color, Color, Color) = {
            switch kind {
            case .primary: return (pressed ? SlColor.primaryHover : SlColor.primaryFill, SlColor.primaryFg, pressed ? SlColor.primaryHover : SlColor.primaryFill)
            case .outline: return (pressed ? SlColor.gray50 : SlColor.surface, SlColor.gray900, SlColor.borderStrong)
            case .accent: return (pressed ? SlColor.accent600 : SlColor.accent500, SlColor.chrome, pressed ? SlColor.accent600 : SlColor.accent500)
            case .danger: return (pressed ? SlColor.danger50 : SlColor.surface, SlColor.danger600, Color(red: 252/255, green: 165/255, blue: 165/255))
            case .dangerFill: return (pressed ? SlColor.danger700 : SlColor.danger600, .white, pressed ? SlColor.danger700 : SlColor.danger600)
            case .onDark: return (pressed ? Color.white.opacity(0.08) : .clear, .white, Color.white.opacity(0.4))
            }
        }()
        return configuration.label
            .font(.sl(fontSize, kind == .accent ? 700 : 600))
            .foregroundStyle(foreground)
            .multilineTextAlignment(.center)
            .padding(.horizontal, 18).padding(.vertical, 9)
            .frame(maxWidth: fullWidth ? .infinity : nil, minHeight: minHeight)
            .background(RoundedRectangle(cornerRadius: SlSize.radiusSm).fill(container))
            .overlay(RoundedRectangle(cornerRadius: SlSize.radiusSm).stroke(line, lineWidth: 1))
            .contentShape(RoundedRectangle(cornerRadius: SlSize.radiusSm))
            .opacity(enabled ? 1 : 0.5)
    }
}

/// Isi tombol: ikon 18 + teks.
struct SlButtonLabel: View {
    let text: String
    var icon: SlIconName?
    init(_ text: String, icon: SlIconName? = nil) { self.text = text; self.icon = icon }
    var body: some View {
        HStack(spacing: 8) {
            if let icon { SlIcon(icon, size: 18) }
            Text(text)
        }
    }
}

/// Tautan aksi (biru #0b5fcc, tebal 600).
struct SlLinkStyle: ButtonStyle {
    var color: Color = SlColor.link
    var font: Font = SlType.label
    @Environment(\.isEnabled) private var enabled
    func makeBody(configuration: Configuration) -> some View {
        configuration.label.font(font).foregroundStyle(color)
            .padding(.horizontal, 8).padding(.vertical, 6).frame(minHeight: 36)
            .contentShape(Rectangle())
            .opacity(enabled ? (configuration.isPressed ? 0.6 : 1) : 0.5)
    }
}

/// Tombol ikon persegi bergaris (alat peta web: 44×44, radius 6).
struct SlIconButton: View {
    let icon: SlIconName
    let description: String
    let action: () -> Void
    @Environment(\.isEnabled) private var enabled
    var body: some View {
        Button(action: action) {
            SlIcon(icon, size: 20).foregroundStyle(SlColor.gray900)
                .frame(width: 44, height: 44)
                .background(RoundedRectangle(cornerRadius: SlSize.radiusSm).fill(SlColor.surface))
                .overlay(RoundedRectangle(cornerRadius: SlSize.radiusSm).stroke(SlColor.borderStrong, lineWidth: 1))
                .opacity(enabled ? 1 : 0.5)
        }
        .buttonStyle(.plain).accessibilityLabel(description)
    }
}

// MARK: - Isian

/// Label isian 14/600; tanda bintang wajib merah.
struct SlFieldLabel: View {
    let text: String
    init(_ text: String) { self.text = text }
    var body: some View {
        Group {
            if text.hasSuffix(" *") { Text(String(text.dropLast(2))) + Text(" *").foregroundColor(SlColor.danger600) }
            else { Text(text) }
        }
        .font(.sl(14, 600)).foregroundStyle(SlColor.gray800).padding(.bottom, 6)
        .frame(maxWidth: .infinity, alignment: .leading)
    }
}

/// Kotak isian web: putih, garis #cbd5df radius 6, cincin fokus biru 3 pt.
struct SlFieldBox: ViewModifier {
    var focused = false
    var error = false
    var enabled = true
    func body(content: Content) -> some View {
        let line = error ? SlColor.danger600 : focused ? SlColor.primary : SlColor.borderStrong
        return content
            .padding(.horizontal, 12).padding(.vertical, 10)
            .frame(maxWidth: .infinity, minHeight: 44, alignment: .leading)
            .background(RoundedRectangle(cornerRadius: SlSize.radiusSm).fill(enabled ? SlColor.surface : SlColor.gray50))
            .overlay(RoundedRectangle(cornerRadius: SlSize.radiusSm).stroke(line, lineWidth: 1))
            .background(RoundedRectangle(cornerRadius: SlSize.radiusSm + 3).fill(focused ? SlColor.primary.opacity(0.35) : .clear).padding(-3))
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
                    .font(SlType.bodyLarge).foregroundStyle(enabled ? SlColor.text : SlColor.textMuted).tint(SlColor.primary)
                    .focused($focused)
                    .keyboardType(keyboard).textContentType(content)
                    .textInputAutocapitalization(autocapitalize ? .sentences : .never).autocorrectionDisabled(!autocapitalize)
                    .accessibilityLabel(label ?? placeholder)
                    .modifier(OptionalIdentifier(identifier: identifier))
                if secure {
                    Button(reveal ? "Sembunyikan" : "Lihat") { reveal.toggle() }
                        .font(.sl(13, 600)).foregroundStyle(SlColor.link).buttonStyle(.plain)
                }
            }
            .modifier(SlFieldBox(focused: focused, error: error, enabled: enabled))
        }
    }
    @ViewBuilder private var field: some View {
        let prompt = Text(placeholder).foregroundColor(SlColor.textSubtle)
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

/// Kotak pilihan (select web): tampak seperti isian, diketuk untuk memilih.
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
                    Text(value.isEmpty ? placeholder : value).font(SlType.bodyLarge)
                        .foregroundStyle(value.isEmpty ? SlColor.textSubtle : enabled ? SlColor.text : SlColor.textMuted)
                        .multilineTextAlignment(.leading)
                    Spacer(minLength: 0)
                    SlIcon(icon, size: 18).foregroundStyle(SlColor.textMuted)
                }
                .modifier(SlFieldBox(enabled: enabled)).contentShape(Rectangle())
            }
            .buttonStyle(.plain).accessibilityLabel((label ?? "") + ", " + (value.isEmpty ? placeholder : value))
        }
    }
}

struct SlHelp: View {
    let text: String
    init(_ text: String) { self.text = text }
    var body: some View { Text(text).font(SlType.bodySmall).foregroundStyle(SlColor.textMuted).padding(.top, 5).frame(maxWidth: .infinity, alignment: .leading) }
}

struct SlFieldError: View {
    let text: String
    init(_ text: String) { self.text = text }
    var body: some View { Text(text).font(.sl(13, 500)).foregroundStyle(SlColor.danger700).padding(.top, 5).frame(maxWidth: .infinity, alignment: .leading) }
}

/// Saklar dengan warna biru web.
struct SlToggle: View {
    let label: String
    @Binding var isOn: Bool
    var body: some View {
        Toggle(isOn: $isOn) { Text(label).font(.sl(14, 600)).foregroundStyle(SlColor.gray800) }.tint(SlColor.primary)
    }
}

// MARK: - Pesan & dialog

/// Pesan (.galat / .info halaman masuk): kotak radius 6 bergaris tipis.
struct SlMessage: View {
    let text: String
    let failure: Bool
    var dismiss: (() -> Void)?
    var body: some View {
        let background = failure ? SlColor.danger50 : SlColor.primarySoft
        let line = failure ? SlColor.danger100 : SlColor.brand100
        let ink = failure ? SlColor.danger700 : SlColor.brand800
        HStack(spacing: 4) {
            Text(text).font(.sl(14)).foregroundStyle(ink).frame(maxWidth: .infinity, alignment: .leading).padding(.vertical, 6)
            if let dismiss {
                Button(action: dismiss) { SlIcon(.close, size: 18).frame(width: 40, height: 40).contentShape(Rectangle()) }
                    .buttonStyle(.plain).foregroundStyle(ink).accessibilityLabel("Tutup pesan")
            }
        }
        .padding(.leading, 12).padding(.vertical, 4).padding(.trailing, 4)
        .background(RoundedRectangle(cornerRadius: SlSize.radiusSm).fill(background))
        .overlay(RoundedRectangle(cornerRadius: SlSize.radiusSm).stroke(line, lineWidth: 1))
    }
}

/// Dialog putih radius 12 di tengah layar dengan judul 19/700 (sama dengan dialog Android).
struct SlDialog<Content: View, Actions: View>: View {
    let title: String
    var icon: SlIconName?
    var identifier: String?
    let dismiss: () -> Void
    @ViewBuilder var content: () -> Content
    @ViewBuilder var actions: () -> Actions
    var body: some View {
        ZStack {
            SlColor.gray950.opacity(0.45).ignoresSafeArea().onTapGesture(perform: dismiss).accessibilityHidden(true)
            VStack(alignment: .leading, spacing: 0) {
                if let icon { SlIcon(icon, size: 26).foregroundStyle(SlColor.chrome).frame(maxWidth: .infinity).padding(.bottom, 16) }
                Text(title).font(SlType.titleLarge).tracking(-0.38).foregroundStyle(SlColor.gray950)
                    .frame(maxWidth: .infinity, alignment: icon == nil ? .leading : .center).multilineTextAlignment(icon == nil ? .leading : .center)
                    .padding(.bottom, 16).accessibilityAddTraits(.isHeader)
                ViewThatFits(in: .vertical) {
                    dialogContent(content)
                    ScrollView { dialogContent(content) }.scrollBounceBehavior(.basedOnSize)
                }
                HStack(spacing: 8) { Spacer(minLength: 0); actions() }.padding(.top, 20)
            }
            .padding(24)
            .frame(maxWidth: 420)
            .background(RoundedRectangle(cornerRadius: SlSize.radiusLg).fill(SlColor.surface))
            .padding(.horizontal, 24).padding(.vertical, 48)
            // Wadah dulu, baru pengenal: tanpa urutan ini pengenal dialog menimpa pengenal tombol di dalamnya.
            .accessibilityElement(children: .contain)
            .modifier(OptionalIdentifier(identifier: identifier))
            .accessibilityAddTraits(.isModal)
        }
        .transition(.opacity)
    }
    private func dialogContent(_ content: () -> Content) -> some View {
        VStack(alignment: .leading, spacing: 10) { content() }
            .font(SlType.body).foregroundStyle(SlColor.gray700).frame(maxWidth: .infinity, alignment: .leading)
    }
}

/// Indikator proses tipis biru di bawah bilah atas.
struct SlProgress: View {
    var body: some View {
        TimelineView(.animation) { timeline in
            GeometryReader { geometry in
                let phase = timeline.date.timeIntervalSinceReferenceDate.truncatingRemainder(dividingBy: 1.4) / 1.4
                let width = geometry.size.width * 0.35
                Rectangle().fill(SlColor.primarySoft)
                    .overlay(alignment: .leading) { Rectangle().fill(SlColor.primary).frame(width: width).offset(x: -width + (geometry.size.width + width) * phase) }
                    .clipped()
            }
        }
        .frame(height: 3).accessibilityLabel("Memproses")
    }
}

/// Bingkai layar penuh (peta, panorama, pilihan): bilah atas navy + isi pada latar abu.
struct SlFullScreen<Content: View>: View {
    let title: String
    var subtitle = ""
    let close: () -> Void
    @ViewBuilder var content: () -> Content
    @AppStorage(unofficialAckKey) private var acknowledged = false
    @State private var sources = false
    @State private var sourcesPage = false
    var body: some View {
        VStack(spacing: 0) {
            SlTopBar(title: title, subtitle: subtitle, back: close) { EmptyView() }
            // Strip penyangkalan juga tampil di layar penuh (peta, panorama, isian), sama dengan Android.
            UnofficialBar { sources = true }
            content().frame(maxWidth: .infinity, maxHeight: .infinity, alignment: .top)
        }
        .background(SlColor.bg.ignoresSafeArea())
        .overlay {
            if sources {
                UnofficialSourcesDialog(acknowledge: { acknowledged = true; sources = false }, dismiss: { sources = false },
                                        allSources: { acknowledged = true; sources = false; sourcesPage = true })
            }
        }
        .fullScreenCover(isPresented: $sourcesPage) { NavigationStack { WorkflowView(path: officialSourcesPath) } }
    }
}

/// Isi layar bergulir dengan jarak antarbaris 10 dan tepi 16, seperti LazyColumn Android.
struct SlScroll<Content: View>: View {
    var spacing: CGFloat = 10
    @ViewBuilder var content: () -> Content
    var body: some View {
        ScrollView { VStack(alignment: .leading, spacing: spacing) { content() }.padding(16).padding(.bottom, 16) }
            .background(SlColor.bg)
            .scrollDismissesKeyboard(.interactively)
    }
}

// MARK: - Navigasi

/// Sembunyikan bilah navigasi sistem tetapi tetap izinkan geser-kembali dari tepi kiri.
extension UINavigationController: @retroactive UIGestureRecognizerDelegate {
    override open func viewDidLoad() {
        super.viewDidLoad()
        interactivePopGestureRecognizer?.delegate = self
    }
    public func gestureRecognizerShouldBegin(_ gestureRecognizer: UIGestureRecognizer) -> Bool {
        viewControllers.count > 1
    }
}
