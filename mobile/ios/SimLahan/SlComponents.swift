import SwiftUI
import UIKit

/*
 * Komponen native iOS bersama: SF Symbols, tombol gaya sistem (bordered/borderedProminent),
 * kartu dan sel seperti daftar bergrup, isian berlatar sel, pesan melayang, dan bingkai
 * layar penuh dengan NavigationStack. Padanan Android ada di SlComponents.kt.
 */

// MARK: - Ikon & gambar

private func drawLayers(_ layers: [SlVectorLayer], in context: inout GraphicsContext, scale: CGFloat) {
    let transform = CGAffineTransform(scaleX: scale, y: scale)
    for layer in layers {
        let path = layer.path.applying(transform)
        if let fill = layer.fill { context.fill(path, with: .color(fill)) }
        if let stroke = layer.stroke { context.stroke(path, with: .color(stroke), style: StrokeStyle(lineWidth: layer.width * scale, lineCap: .round, lineJoin: .round)) }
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

// MARK: - Tab

/// Nama kasus dipakai pintasan ikon aplikasi (map, data, command).
enum SlTab: String, CaseIterable, Identifiable {
    case home, data, services, command, map, account
    var id: String { rawValue }
    var label: String { switch self { case .home: "Beranda"; case .data: "Data"; case .services: "Layanan"; case .command: "Lapangan"; case .map: "Peta"; case .account: "Akun" } }
    var symbol: String { switch self { case .home: "house"; case .data: "folder"; case .services: "square.grid.2x2"; case .command: "mappin.and.ellipse"; case .map: "map"; case .account: "person.crop.circle" } }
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

/// Judul kelompok seperti judul bagian daftar bergrup (huruf biasa, bukan kapital semua).
struct SlSectionLabel: View {
    let text: String
    init(_ text: String) { self.text = text }
    var body: some View {
        Text(text).font(.footnote).foregroundStyle(SlColor.textMuted).padding(.top, 12).padding(.leading, 16)
            .frame(maxWidth: .infinity, alignment: .leading).accessibilityAddTraits(.isHeader)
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

// MARK: - Bilah navigasi, pesan, dan penyangkalan per layar

/// Bilah navigasi sistem (judul besar untuk akar tab), pesan melayang, dan strip penyangkalan di bawah layar.
/// Dipakai semua layar dalam NavigationStack.
struct SlChrome: ViewModifier {
    let title: String
    let large: Bool
    func body(content: Content) -> some View {
        content
            .navigationTitle(title)
            .navigationBarTitleDisplayMode(large ? .large : .inline)
            .overlay(alignment: .bottom) { SlMessages().padding(.horizontal, 12).padding(.bottom, 8) }
            .slDisclaimer()
    }
}

/// Pesan galat/info aktif, dan tanda proses bila server lebih lama dari sekejap. Info hilang sendiri setelah 4 detik; galat ditutup pengguna.
struct SlMessages: View {
    @EnvironmentObject private var model: AppModel
    @State private var waiting = false
    var body: some View {
        VStack(spacing: 8) {
            if waiting && model.busy {
                HStack(spacing: 10) { ProgressView(); Text("Memproses…").font(.subheadline).foregroundStyle(SlColor.text) }
                    .padding(.horizontal, 16).padding(.vertical, 10)
                    .background(.regularMaterial, in: Capsule())
                    .overlay { Capsule().strokeBorder(SlColor.border, lineWidth: 0.5) }
                    .shadow(color: .black.opacity(0.12), radius: 12, y: 4)
                    .accessibilityElement(children: .combine).accessibilityIdentifier("busy")
                    .transition(.move(edge: .bottom).combined(with: .opacity))
            }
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
        .task(id: model.busy) {
            if model.busy { try? await Task.sleep(for: .milliseconds(400)) }
            if !Task.isCancelled { withAnimation(.snappy) { waiting = model.busy } }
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
