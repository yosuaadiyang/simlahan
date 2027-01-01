import SwiftUI
import UIKit

/*
 * Halaman layanan, rincian data, dan Beranda datang dari server sebagai blok bermakna (daftar, angka, fakta, langkah, …),
 * lalu digambar di sini sebagai bagian-bagian List sistem. Pengolahannya di NativeBlocks.swift; padanan Android: NativeBlocks.kt.
 */

// MARK: - Yang dibutuhkan blok

/// Tampilan yang dibuka dari sebuah blok: konfirmasi, peta berlapis, dan peta satu bidang.
@MainActor @Observable final class BlockDialogs {
    /// Tindakan yang menunggu "Ya" dari pengguna.
    var asking: JSONValue?
    var mapOpen = false
    var geometry: SharedGeometry?
}

@MainActor struct BlockScope {
    let model: AppModel
    let page: PageRoute?
    let dialogs: BlockDialogs
    /// Kiriman sedang berjalan: tombol tindakan dimatikan.
    let busy: Bool
    init(_ model: AppModel, page: PageRoute? = nil, dialogs: BlockDialogs) { self.model = model; self.page = page; self.dialogs = dialogs; busy = model.busy }
    func open(_ link: JSONValue) { if link["confirm"].text.isEmpty { run(link) } else { dialogs.asking = link } }
    func run(_ link: JSONValue) {
        dialogs.asking = nil
        if link["form"] != .null { if let page { model.present(page.form(link["form"].integer), origin: page) } }
        else if let url = URL(string: link["url"].text) { UIApplication.shared.open(url) { done in if !done { Task { @MainActor in model.error = "Tidak ada aplikasi untuk membuka tautan ini." } } } }
        else if link["command"] != .null { model.presentCommand(link["command"]) }
        else if !link["read"].text.isEmpty { model.openRead(link["read"].text, title: link["title"].text.isEmpty ? link["label"].text : link["title"].text) }
        else if !link["panorama"].text.isEmpty { model.openPanorama(link["panorama"].text, title: link["title"].text) }
        else { model.follow(link) }
    }
    func turn(_ path: String) { if let page, !path.isEmpty { model.turn(page, to: path) } }
}

/// Dialog dan layar penuh yang menyertai blok di satu layar.
private struct BlockHost: ViewModifier {
    @EnvironmentObject private var model: AppModel
    let scope: BlockScope
    func body(content: Content) -> some View {
        @Bindable var dialogs = scope.dialogs
        let asking = dialogs.asking ?? .null
        return content
            .confirmationDialog(asking["label"].text + "?", isPresented: Binding(get: { dialogs.asking != nil }, set: { if !$0 { dialogs.asking = nil } }), titleVisibility: .visible, presenting: dialogs.asking) { action in
                Button(action["label"].text, role: action["style"].text == "danger" ? .destructive : nil) { scope.run(action) }
                Button("Batal", role: .cancel) {}
            } message: { Text($0["confirm"].text) }
            .fullScreenCover(isPresented: $dialogs.mapOpen) { NativeMapWorkspace(config: scope.page?.page["map"] ?? .null).environmentObject(model) }
            .fullScreenCover(item: $dialogs.geometry) { item in
                NativeMapView(initial: item.value, geometryType: item.value["type"].text, readOnly: true) { _ in dialogs.geometry = nil }.environmentObject(model)
            }
    }
}
extension View { func blockHost(_ scope: BlockScope) -> some View { modifier(BlockHost(scope: scope)) } }

func slCopy(_ text: String, _ model: AppModel) {
    UIPasteboard.general.string = text
    Task { @MainActor in model.notice = "Disalin." }
}

// MARK: - Warna & ikon makna

struct SlTone {
    let fill: Color, ink: Color
    init(_ tone: String) {
        switch tone {
        case "success": fill = SlColor.success100; ink = SlColor.success700
        case "warning": fill = SlColor.warning100; ink = SlColor.warning700
        case "danger": fill = SlColor.danger100; ink = SlColor.danger700
        case "info": fill = SlColor.primarySoft; ink = SlColor.brand800
        default: fill = Color(.tertiarySystemFill); ink = Color(.label)
        }
    }
}

/// Ikon server (lot, surat, …): SF Symbol dan warna ubinnya.
func slBlockIcon(_ name: String) -> (symbol: String, color: Color) {
    switch name {
    case "lot": ("map", Color(.systemGreen))
    case "surat": ("envelope", SlColor.primary)
    case "berkas": ("doc.text", Color(.systemOrange))
    case "lacak": ("magnifyingglass", Color(.systemTeal))
    case "grafik": ("chart.line.uptrend.xyaxis", Color(.systemIndigo))
    case "papan": ("square.grid.2x2", SlColor.primary)
    case "orang": ("person.2", Color(.systemIndigo))
    case "gedung": ("building.2", Color(.systemBrown))
    case "kalkulator": ("plus.forwardslash.minus", Color(.systemGray))
    case "centang": ("checkmark.circle", Color(.systemGreen))
    case "buku": ("book", Color(.systemTeal))
    case "jam": ("clock", Color(.systemOrange))
    case "foto": ("pano", Color(.systemPurple))
    case "pesan": ("bubble.left.and.bubble.right", Color(.systemGreen))
    case "sos": ("sos", Color(.systemRed))
    default: ("square.stack.3d.up", SlColor.primary)
    }
}

/// Ubin ikon dari nama ikon server.
struct BlockIconTile: View {
    let name: String
    var size: CGFloat = 30
    @ScaledMetric(relativeTo: .body) private var scale: CGFloat = 1
    var body: some View {
        let icon = slBlockIcon(name)
        Image(systemName: icon.symbol).symbolVariant(name == "sos" ? .none : .fill).font(.system(size: size * scale * 0.5, weight: .semibold)).foregroundStyle(.white)
            .frame(width: size * scale, height: size * scale)
            .background(icon.color.gradient, in: RoundedRectangle(cornerRadius: size * scale * 0.24, style: .continuous))
            .accessibilityHidden(true)
    }
}

/// Warna "#rrggbb" dari server.
func slServerColor(_ text: String) -> Color? { text.hasPrefix("#") ? Color(uiColor: slMapColor(text)) : nil }

/// Status berwarna; teksnya selalu menjelaskan maknanya.
struct SlBadge: View {
    let badge: JSONValue
    var body: some View {
        let tone = SlTone(badge["tone"].text)
        Text(badge["text"].text).font(.caption.weight(.semibold)).foregroundStyle(tone.ink).lineLimit(2).multilineTextAlignment(.leading)
            .padding(.horizontal, 8).padding(.vertical, 4)
            .background(tone.fill, in: RoundedRectangle(cornerRadius: 7, style: .continuous))
    }
}

/// Panah baris yang membuka layar lain.
struct SlChevron: View {
    var body: some View { Image(systemName: "chevron.right").font(.footnote.weight(.semibold)).foregroundStyle(Color(.tertiaryLabel)).accessibilityHidden(true) }
}

// MARK: - Susunan halaman

/// Blok-blok satu halaman sebagai bagian daftar bergrup.
struct BlockSections: View {
    let blocks: [JSONValue]
    let scope: BlockScope
    var body: some View { ForEach(BlockGroup.make(blocks)) { BlockSection(group: $0, scope: scope) } }
}

/// Jenis blok yang isinya baris List; selebihnya (angka, tombol, teks) berdiri bebas di atas latar daftar.
private let rowBlockTypes: Set<String> = ["facts", "links", "list", "bars", "steps", "progress", "bullets", "chart", "map", "image", "simulator", "notice", "disclosure"]

private struct BlockSection: View {
    let group: BlockGroup
    let scope: BlockScope
    var body: some View {
        let type = group.block["type"].text
        if rowBlockTypes.contains(type) {
            Section { BlockRows(block: group.block, scope: scope) } header: { if group.header != .null { BlockHeader(block: group.header, scope: scope).padding(.horizontal, -slHeaderInset) } }
                .textCase(nil)
        } else {
            // Dipasang sebagai kepala bagian: isi baris List dipotong mengikuti sudut membulat kelompoknya.
            Section {} header: {
                VStack(alignment: .leading, spacing: 12) {
                    if group.header != .null { BlockHeader(block: group.header, scope: scope) }
                    if group.block != .null { BlockPlain(block: group.block, scope: scope) }
                }
                .frame(maxWidth: .infinity, alignment: .leading)
                .listRowInsets(EdgeInsets(top: 4, leading: 0, bottom: 4, trailing: 0))
            }
            .textCase(nil).listSectionSpacing(8)
        }
    }
}

/// Judul bagian, statusnya, dan tautan "Semua".
struct BlockHeader: View {
    let block: JSONValue
    let scope: BlockScope
    var body: some View {
        let more = block["more"] != .null ? block["more"] : block["link"]
        HStack(alignment: .firstTextBaseline, spacing: 8) {
            Text(block["title"].text).font(.title3.weight(.semibold)).foregroundStyle(SlColor.text).accessibilityAddTraits(.isHeader)
                .frame(maxWidth: .infinity, alignment: .leading)
            if block["badge"] != .null { SlBadge(badge: block["badge"]) }
            if more != .null { Button(more["label"].text.isEmpty ? "Semua" : more["label"].text) { scope.open(more) }.font(.subheadline).buttonStyle(.borderless).tint(SlColor.link) }
        }
        .padding(.bottom, 2)
    }
}

/// Isi blok sebagai baris-baris List.
private struct BlockRows: View {
    let block: JSONValue
    let scope: BlockScope
    private var rows: [(offset: Int, element: JSONValue)] { Array(block["items"].items.enumerated()) }
    var body: some View {
        switch block["type"].text {
        case "facts": ForEach(rows, id: \.offset) { FactRow(fact: $0.element, scope: scope) }
        case "links": ForEach(rows, id: \.offset) { LinkRow(link: $0.element, scope: scope) }
        case "list": ListRows(block: block, scope: scope)
        case "bars": ForEach(rows, id: \.offset) { BarRow(item: $0.element) }
        case "bullets": ForEach(rows, id: \.offset) { BulletRow(item: $0.element, number: block["ordered"].flag ? $0.offset + 1 : nil, scope: scope) }
        case "steps": StepsView(items: block["items"].items, variant: block["variant"].text)
        case "progress": ProgressRow(percent: block["percent"].number ?? 0)
        case "chart": ChartRow(block: block)
        case "map": MapRow(block: block, scope: scope)
        case "image": ImageRow(path: block["path"].text, label: block["label"].text, model: scope.model)
        case "simulator": SimulatorView(block: block)
        case "notice": NoticeRow(block: block, scope: scope)
        case "disclosure": DisclosureRow(block: block, scope: scope)
        default: BlockPlain(block: block, scope: scope).padding(.vertical, 4)
        }
    }
}

/// Blok yang berdiri bebas di atas latar daftar.
private struct BlockPlain: View {
    let block: JSONValue
    let scope: BlockScope
    var body: some View {
        let items = block["items"].items
        switch block["type"].text {
        case "heading": HeadingView(block: block, scope: scope)
        case "text": LinkedText(block: block, scope: scope).font(block["style"].text == "muted" ? .subheadline : .body).foregroundStyle(block["style"].text == "muted" ? SlColor.textMuted : SlColor.text)
        case "stats": StatsView(items: items, scope: scope)
        case "chips": ChipsView(items: items, scope: scope)
        case "thread": ThreadView(items: items, scope: scope)
        case "actions": ActionsView(items: items, scope: scope)
        case "filter": if let page = scope.page { FormFilters(form: page.form(block["form"].integer), others: block["others"].items, open: { scope.open($0) }) { scope.turn($0) } }
        case "form": FormButton(block: block, scope: scope)
        case "tabs": TabsView(items: items, scope: scope)
        case "pager": PagerView(block: block, scope: scope)
        case "shortcuts": ShortcutsView(items: items, scope: scope)
        default: EmptyView()
        }
    }
}

// MARK: - Teks

/// Teks dengan tautan di dalam kalimatnya.
private struct LinkedText: View {
    let block: JSONValue
    let scope: BlockScope
    private var marked: AttributedString {
        let text = block["text"].text
        var result = AttributedString(), from = text.startIndex
        for (index, link) in block["links"].items.enumerated() {
            let label = link["label"].text
            guard !label.isEmpty, let range = text.range(of: label, range: from..<text.endIndex) else { continue }
            result += AttributedString(String(text[from..<range.lowerBound]))
            var part = AttributedString(label)
            part.link = URL(string: "simlahan-blok:\(index)"); part.foregroundColor = SlColor.link
            result += part
            from = range.upperBound
        }
        return result + AttributedString(String(text[from...]))
    }
    var body: some View {
        Text(marked).multilineTextAlignment(.leading).fixedSize(horizontal: false, vertical: true)
            .environment(\.openURL, OpenURLAction { url in
                let links = block["links"].items
                guard url.scheme == "simlahan-blok", let index = Int(url.absoluteString.dropFirst("simlahan-blok:".count)), links.indices.contains(index) else { return .systemAction }
                scope.open(links[index])
                return .handled
            })
    }
}

private struct HeadingView: View {
    let block: JSONValue
    let scope: BlockScope
    var body: some View {
        let link = block["more"] != .null ? block["more"] : block["link"]
        HStack(alignment: .firstTextBaseline, spacing: 8) {
            Text(block["text"].text).font((block["level"].number ?? 2) <= 2 ? .title3.weight(.semibold) : .headline).foregroundStyle(SlColor.text)
                .frame(maxWidth: .infinity, alignment: .leading).accessibilityAddTraits(.isHeader)
            if block["badge"] != .null { SlBadge(badge: block["badge"]) }
            if link != .null { Button(link["label"].text.isEmpty ? "Buka" : link["label"].text) { scope.open(link) }.font(.subheadline).buttonStyle(.borderless).tint(SlColor.link) }
        }
    }
}

private struct NoticeRow: View {
    let block: JSONValue
    let scope: BlockScope
    var body: some View {
        let name = block["tone"].text.isEmpty ? "info" : block["tone"].text, tone = SlTone(name)
        HStack(alignment: .firstTextBaseline, spacing: 12) {
            Image(systemName: name == "success" ? "checkmark.circle.fill" : ["warning", "danger"].contains(name) ? "exclamationmark.triangle.fill" : "info.circle.fill").accessibilityHidden(true)
            VStack(alignment: .leading, spacing: 6) {
                if !block["title"].text.isEmpty { Text(block["title"].text).font(.headline) }
                if !block["text"].text.isEmpty { Text(block["text"].text).font(.subheadline) }
                ForEach(Array(block["links"].items.enumerated()), id: \.offset) { _, link in
                    Button(link["label"].text) { scope.open(link) }.font(.subheadline.weight(.semibold)).buttonStyle(.borderless).tint(SlColor.link)
                }
            }
            .frame(maxWidth: .infinity, alignment: .leading)
        }
        .foregroundStyle(tone.ink).padding(.vertical, 4)
        .listRowBackground(tone.fill)
    }
}

// MARK: - Fakta & angka

/// Label dan nilai: sebaris bila pendek, bertumpuk bila panjang. Tekan lama untuk menyalin.
struct FactRow: View {
    let fact: JSONValue
    let scope: BlockScope
    @Environment(\.dynamicTypeSize) private var typeSize
    private var ink: Color {
        switch fact["tone"].text {
        case "danger": SlColor.danger700
        case "success": SlColor.success700
        case "warning": SlColor.warning700
        default: NativeBlocks.opens(fact) ? SlColor.link : SlColor.text
        }
    }
    @ViewBuilder private var content: some View {
        let label = fact["label"].text, value = fact["value"].text.isEmpty ? "–" : fact["value"].text
        if label.isEmpty { Text(value).foregroundStyle(ink).frame(maxWidth: .infinity, alignment: .leading) }
        else if label.count <= 24 && value.count <= 22 && !value.contains("\n") && !typeSize.isAccessibilitySize {
            HStack(alignment: .firstTextBaseline, spacing: 12) {
                Text(label).foregroundStyle(SlColor.textMuted).frame(maxWidth: .infinity, alignment: .leading)
                Text(value).foregroundStyle(ink).multilineTextAlignment(.trailing)
            }
        } else {
            VStack(alignment: .leading, spacing: 2) {
                Text(label).font(.footnote).foregroundStyle(SlColor.textMuted)
                Text(value).foregroundStyle(ink)
            }
            .multilineTextAlignment(.leading).frame(maxWidth: .infinity, alignment: .leading)
        }
    }
    var body: some View {
        Group {
            if NativeBlocks.opens(fact) { Button { scope.open(fact) } label: { HStack(spacing: 8) { content; SlChevron() }.contentShape(Rectangle()) } }
            else { content.accessibilityElement(children: .combine) }
        }
        .contextMenu { Button { slCopy(fact["value"].text, scope.model) } label: { Label("Salin", systemImage: "doc.on.doc") } }
    }
}

private struct StatsView: View {
    let items: [JSONValue]
    let scope: BlockScope
    @Environment(\.horizontalSizeClass) private var width
    @Environment(\.dynamicTypeSize) private var typeSize
    private func card(_ item: JSONValue) -> some View {
        let opens = NativeBlocks.opens(item)
        return VStack(alignment: .leading, spacing: 4) {
            Text(item["value"].text).font(item["value"].text.count > 12 ? .headline : .title2.weight(.semibold)).monospacedDigit()
                .foregroundStyle(opens ? SlColor.link : SlColor.text).minimumScaleFactor(0.7).contentTransition(.numericText())
            Text(item["label"].text).font(.subheadline).foregroundStyle(SlColor.textMuted)
            if !item["note"].text.isEmpty { Text(item["note"].text).font(.footnote).foregroundStyle(SlColor.textMuted) }
        }
        .multilineTextAlignment(.leading)
        .padding(14).frame(maxWidth: .infinity, maxHeight: .infinity, alignment: .topLeading)
        .background(SlColor.surface, in: RoundedRectangle(cornerRadius: SlRadius.card, style: .continuous))
        .accessibilityElement(children: .combine)
    }
    var body: some View {
        let columns = max(1, min(items.count, typeSize.isAccessibilitySize ? 1 : width == .regular ? 4 : 2))
        Grid(horizontalSpacing: 10, verticalSpacing: 10) {
            ForEach(Array(stride(from: 0, to: items.count, by: columns)), id: \.self) { start in
                GridRow {
                    ForEach(start..<min(start + columns, items.count), id: \.self) { index in
                        if NativeBlocks.opens(items[index]) { Button { scope.open(items[index]) } label: { card(items[index]) }.buttonStyle(.plain) } else { card(items[index]) }
                    }
                }
            }
        }
        .fixedSize(horizontal: false, vertical: true)
    }
}

/// Pita horizontal 0–100%.
private struct SlBar: View {
    let percent: Double
    var color: Color = SlColor.primary
    var body: some View {
        GeometryReader { proxy in
            Capsule().fill(Color(.tertiarySystemFill))
                .overlay(alignment: .leading) { Capsule().fill(color).frame(width: proxy.size.width * min(1, max(0, percent / 100))) }
        }
        .frame(height: 8).accessibilityHidden(true)
    }
}

private struct BarRow: View {
    let item: JSONValue
    var body: some View {
        VStack(spacing: 8) {
            HStack(alignment: .firstTextBaseline, spacing: 12) {
                Text(item["label"].text).foregroundStyle(SlColor.text).frame(maxWidth: .infinity, alignment: .leading)
                Text(item["value"].text).fontWeight(.medium).monospacedDigit().foregroundStyle(SlColor.text)
            }
            .font(.subheadline)
            SlBar(percent: item["percent"].number ?? 0, color: slServerColor(item["color"].text) ?? SlColor.primary)
        }
        .padding(.vertical, 2).accessibilityElement(children: .combine)
    }
}

private struct ProgressRow: View {
    let percent: Double
    var body: some View {
        HStack(spacing: 12) {
            SlBar(percent: percent)
            Text("\(Int(min(100, max(0, percent))))%").font(.subheadline.weight(.medium)).monospacedDigit().foregroundStyle(SlColor.textMuted)
        }
        .accessibilityElement(children: .ignore).accessibilityLabel("Kemajuan").accessibilityValue("\(Int(percent)) persen")
    }
}

private struct ChartRow: View {
    let block: JSONValue
    var body: some View {
        let chart = NativeChart(block)
        if chart.points.isEmpty { Text("Belum ada data.").foregroundStyle(SlColor.textMuted) } else { NativeChartView(chart: chart) }
    }
}

// MARK: - Daftar

private struct ListRows: View {
    let block: JSONValue
    let scope: BlockScope
    @State private var all = false
    var body: some View {
        let items = block["items"].items
        let limit = (1..<max(1, items.count)).contains(block["limit"].integer) ? block["limit"].integer : items.count
        if items.isEmpty { Text(block["empty"].text.isEmpty ? "Belum ada data." : block["empty"].text).foregroundStyle(SlColor.textMuted) }
        ForEach(Array((all ? items : Array(items.prefix(limit))).enumerated()), id: \.offset) { BlockRow(item: $0.element, scope: scope) }
        if limit < items.count {
            Button(all ? "Tampilkan lebih sedikit" : "Tampilkan semua (\(items.count))") { withAnimation { all.toggle() } }.tint(SlColor.link)
        }
    }
}

/// Satu baris daftar: kode, judul, status, fakta ringkas, dan tindakannya.
struct BlockRow: View {
    let item: JSONValue
    let scope: BlockScope
    var action: (() -> Void)?
    @Environment(\.dynamicTypeSize) private var typeSize
    private var open: (() -> Void)? {
        if let action { return action }
        if NativeBlocks.opens(item) { return { scope.open(item) } }
        return nil
    }
    private var factLine: Text {
        item["facts"].items.enumerated().reduce(Text("")) { line, entry in
            let label = entry.element["label"].text
            return line + Text(entry.offset > 0 ? "  ·  " : "").foregroundColor(SlColor.textMuted) + Text(label.isEmpty ? "" : label + " ").foregroundColor(SlColor.textMuted)
                + Text(entry.element["value"].text).fontWeight(.medium).foregroundColor(SlColor.text)
        }
    }
    @ViewBuilder private var lead: some View {
        if !item["image"].text.isEmpty { RemoteImage(path: item["image"].text, label: item["title"].text, model: scope.model).frame(width: 56, height: 56).clipShape(RoundedRectangle(cornerRadius: 8, style: .continuous)) }
        else if !item["icon"].text.isEmpty { BlockIconTile(name: item["icon"].text) }
        else if let color = slServerColor(item["color"].text) { Circle().fill(color).frame(width: 12, height: 12).padding(.top, 5).accessibilityHidden(true) }
    }
    private var words: some View {
        VStack(alignment: .leading, spacing: 3) {
            let badge = item["badge"]
            let stacked = typeSize.isAccessibilitySize || badge["text"].text.count > 18
            HStack(alignment: .top, spacing: 8) {
                VStack(alignment: .leading, spacing: 2) {
                    if !item["overline"].text.isEmpty { Text(item["overline"].text).font(.caption).foregroundStyle(SlColor.textMuted) }
                    Text([item["title"].text, item["overline"].text].first { !$0.isEmpty } ?? "Tanpa nama").font(.body.weight(.medium)).foregroundStyle(SlColor.text)
                }
                .frame(maxWidth: .infinity, alignment: .leading)
                if badge != .null && !stacked { SlBadge(badge: badge) }
            }
            if badge != .null && stacked { SlBadge(badge: badge).padding(.vertical, 2) }
            // Baris yang bisa dibuka cukup cuplikannya; isi lengkapnya ada di layar berikutnya.
            if !item["subtitle"].text.isEmpty { Text(item["subtitle"].text).font(.subheadline).foregroundStyle(SlColor.textMuted).lineLimit(open == nil ? nil : 2) }
            if !item["facts"].items.isEmpty { factLine.font(.footnote) }
            if let percent = item["percent"].number { SlBar(percent: percent).padding(.top, 4) }
        }
        .multilineTextAlignment(.leading)
        .fixedSize(horizontal: false, vertical: true) // tanpa ini iOS 26 memotong judul dua baris menjadi satu
    }
    private var row: some View {
        HStack(alignment: .center, spacing: 10) {
            HStack(alignment: .top, spacing: 12) { lead; words }
            if open != nil { if item["url"].text.isEmpty { SlChevron() } else { Image(systemName: "arrow.up.right").font(.footnote.weight(.semibold)).foregroundStyle(Color(.tertiaryLabel)).accessibilityLabel("Buka di peramban") } }
        }
        .contentShape(Rectangle())
    }
    var body: some View {
        let actions = item["actions"].items, chips = item["chips"].items
        if actions.isEmpty && chips.isEmpty {
            if let open { Button(action: open) { row }.padding(.vertical, 2) } else { row.padding(.vertical, 2).accessibilityElement(children: .combine) }
        } else {
            VStack(alignment: .leading, spacing: 10) {
                if let open { Button(action: open) { row }.buttonStyle(.plain) } else { row.accessibilityElement(children: .combine) }
                if !chips.isEmpty { ChipsView(items: chips, scope: scope) }
                if !actions.isEmpty { SlFlow(spacing: 8) { ForEach(Array(actions.enumerated()), id: \.offset) { ActionButton(action: $0.element, scope: scope, prominent: false) } } }
            }
            .padding(.vertical, 4)
        }
    }
}

private struct LinkRow: View {
    let link: JSONValue
    let scope: BlockScope
    var body: some View {
        Button { scope.open(link) } label: {
            HStack(spacing: 12) {
                Text(link["label"].text).foregroundStyle(SlColor.text).multilineTextAlignment(.leading).frame(maxWidth: .infinity, alignment: .leading)
                if !link["url"].text.isEmpty { Image(systemName: "arrow.up.right").font(.footnote.weight(.semibold)).foregroundStyle(Color(.tertiaryLabel)) }
                else if link["download"].flag { Image(systemName: "arrow.down.circle").foregroundStyle(SlColor.link) } else { SlChevron() }
            }
            .contentShape(Rectangle())
        }
    }
}

private struct BulletRow: View {
    let item: JSONValue
    let number: Int?
    let scope: BlockScope
    var body: some View {
        let title = item["title"].text
        HStack(alignment: .firstTextBaseline, spacing: 12) {
            if let number { Text("\(number)").font(.subheadline.weight(.semibold)).monospacedDigit().foregroundStyle(SlColor.link).frame(minWidth: 16, alignment: .trailing) }
            else { Image(systemName: "circle.fill").font(.system(size: 6)).foregroundStyle(SlColor.primary).baselineOffset(3).accessibilityHidden(true) }
            VStack(alignment: .leading, spacing: 2) {
                if !title.isEmpty { Text(title).fontWeight(.medium).foregroundStyle(SlColor.text) }
                if !item["text"].text.isEmpty { LinkedText(block: item, scope: scope).font(title.isEmpty ? .body : .subheadline).foregroundStyle(title.isEmpty ? SlColor.text : SlColor.textMuted) }
            }
        }
    }
}

// MARK: - Langkah & riwayat

private struct StepsView: View {
    let items: [JSONValue]
    let variant: String
    private func step(_ index: Int) -> some View {
        let item = items[index], state = item["state"].text
        let done = state == "done", current = state == "current", timeline = variant == "timeline", last = index == items.count - 1
        let color = slServerColor(item["color"].text) ?? (done || current || timeline ? SlColor.primary : Color(.systemGray3))
        return HStack(alignment: .top, spacing: 12) {
            VStack(spacing: 4) {
                if timeline { Circle().fill(color).frame(width: 10, height: 10).padding(.top, 6) }
                else {
                    ZStack {
                        Circle().fill(done || current ? color : Color(.tertiarySystemFill))
                        if done { Image(systemName: "checkmark").font(.caption.weight(.bold)).foregroundStyle(.white) }
                        else { Text("\(index + 1)").font(.caption.weight(.semibold)).foregroundStyle(current ? Color.white : SlColor.textMuted) }
                    }
                    .frame(width: 24, height: 24)
                }
                if !last { Capsule().fill(done || timeline ? color.opacity(0.35) : Color(.systemGray5)).frame(width: 2).frame(maxHeight: .infinity) }
            }
            .frame(width: 24)
            VStack(alignment: .leading, spacing: 2) {
                Text(item["title"].text).fontWeight(current ? .semibold : .medium)
                    .foregroundStyle(done || current || timeline || (variant == "numbered" && state.isEmpty) ? SlColor.text : SlColor.textMuted)
                if !item["text"].text.isEmpty { Text(item["text"].text).font(.subheadline).foregroundStyle(SlColor.textMuted) }
            }
            .padding(.bottom, last ? 0 : 16).frame(maxWidth: .infinity, alignment: .leading)
        }
        .fixedSize(horizontal: false, vertical: true)
        .accessibilityElement(children: .combine).accessibilityValue(done ? "Selesai" : current ? "Sedang berjalan" : "")
    }
    var body: some View { VStack(alignment: .leading, spacing: 0) { ForEach(items.indices, id: \.self) { step($0) } }.padding(.vertical, 4) }
}

private struct ChipsView: View {
    let items: [JSONValue]
    let scope: BlockScope
    var body: some View {
        SlFlow(spacing: 8) {
            ForEach(Array(items.enumerated()), id: \.offset) { _, chip in
                if NativeBlocks.opens(chip) { Button(chip["text"].text) { scope.open(chip) }.font(.footnote.weight(.medium)).buttonStyle(.bordered).buttonBorderShape(.capsule).controlSize(.small).tint(SlColor.primary) }
                else if let color = slServerColor(chip["color"].text) {
                    HStack(spacing: 6) { Circle().fill(color).frame(width: 8, height: 8); Text(chip["text"].text).font(.caption.weight(.medium)).foregroundStyle(SlColor.text) }
                        .padding(.horizontal, 8).padding(.vertical, 4).background(Color(.tertiarySystemFill), in: RoundedRectangle(cornerRadius: 7, style: .continuous))
                } else { SlBadge(badge: chip) }
            }
        }
    }
}

// MARK: - Percakapan

private struct ThreadView: View {
    let items: [JSONValue]
    let scope: BlockScope
    private func attachment(_ entry: JSONValue) -> JSONValue? {
        if entry["attachment"]["path"] != .null || entry["attachment"]["label"] != .null { return entry["attachment"] }
        guard !entry["path"].text.isEmpty else { return nil }
        return .object(["path": entry["path"], "download": .bool(true), "label": .string(entry["attachment"].text.isEmpty ? "Buka lampiran" : entry["attachment"].text)])
    }
    var body: some View {
        VStack(spacing: 10) {
            if items.isEmpty { Text("Belum ada pesan.").font(.subheadline).foregroundStyle(SlColor.textMuted).frame(maxWidth: .infinity, alignment: .leading) }
            ForEach(Array(items.enumerated()), id: \.offset) { _, entry in
                ChatBubble(author: entry["author"].text, text: entry["text"].text, time: entry["time"].text, mine: entry["mine"].flag) {
                    if let file = attachment(entry) {
                        Button { scope.open(file) } label: { Label(file["label"].text.isEmpty ? "Buka lampiran" : file["label"].text, systemImage: "paperclip").lineLimit(1) }
                            .font(.footnote.weight(.medium)).buttonStyle(.bordered).buttonBorderShape(.capsule).controlSize(.small).tint(SlColor.primary)
                    }
                }
            }
        }
    }
}

/// Gelembung pesan: milik sendiri biru di kanan, orang lain di kiri dengan nama pengirim.
struct ChatBubble<Extra: View>: View {
    let author: String, text: String, time: String, mine: Bool
    @ViewBuilder var extra: () -> Extra
    var body: some View {
        HStack(alignment: .bottom, spacing: 0) {
            if mine { Spacer(minLength: 48) }
            VStack(alignment: mine ? .trailing : .leading, spacing: 3) {
                if !mine && !author.isEmpty { Text(author).font(.caption.weight(.semibold)).foregroundStyle(SlColor.textMuted).padding(.leading, 12) }
                Text(text).font(.body).foregroundStyle(mine ? Color.white : SlColor.text).multilineTextAlignment(.leading)
                    .padding(.horizontal, 14).padding(.vertical, 9)
                    .background(mine ? SlColor.bubble : SlColor.surface, in: UnevenRoundedRectangle(topLeadingRadius: 18, bottomLeadingRadius: mine ? 18 : 5, bottomTrailingRadius: mine ? 5 : 18, topTrailingRadius: 18, style: .continuous))
                extra()
                if !time.isEmpty { Text(time).font(.caption2).foregroundStyle(SlColor.textMuted).padding(.horizontal, 12) }
            }
            if !mine { Spacer(minLength: 48) }
        }
        .frame(maxWidth: .infinity)
        .accessibilityElement(children: .contain)
    }
}

// MARK: - Peta & gambar

/// Cuplikan peta bidang; ketuk untuk membuka peta penuh.
private struct MapRow: View {
    let block: JSONValue
    let scope: BlockScope
    @State private var shape: JSONValue = .null
    @State private var failed = false
    private var layered: Bool { block["layers"].flag }
    private var ready: Bool { layered || shape != .null }
    var body: some View {
        Button { if layered { scope.dialogs.mapOpen = true } else if shape != .null { scope.dialogs.geometry = SharedGeometry(value: shape) } } label: {
            VStack(spacing: 0) {
                if !layered {
                    ZStack {
                        Color(.tertiarySystemFill)
                        if shape != .null { NativeGeoCanvas(geometry: shape, focus: nil, onTap: nil) } else if !failed { ProgressView() } else { Image(systemName: "map").font(.title).foregroundStyle(SlColor.textMuted) }
                    }
                    .frame(height: 170).clipped().allowsHitTesting(false).accessibilityHidden(true)
                }
                HStack(spacing: 12) {
                    BlockIconTile(name: "lot")
                    Text(block["label"].text.isEmpty ? "Peta" : block["label"].text).foregroundStyle(SlColor.text).multilineTextAlignment(.leading).frame(maxWidth: .infinity, alignment: .leading)
                    Text(failed ? "Belum dapat dimuat" : ready ? "Buka peta" : "Memuat…").font(.subheadline).foregroundStyle(failed ? SlColor.textMuted : SlColor.link)
                }
                .padding(.horizontal, 16).padding(.vertical, 12)
            }
            .contentShape(Rectangle())
        }
        .listRowInsets(EdgeInsets()).accessibilityIdentifier("blok.peta")
        .task(id: block) {
            shape = block["geometry"]; failed = false
            guard shape == .null, !block["source"].text.isEmpty else { return }
            do { shape = try await scope.model.pageData(block["source"].text); failed = shape == .null } catch { if !Task.isCancelled { failed = true } }
        }
    }
}

/// Gambar dari server, diperkecil sesuai ukurannya di layar.
struct RemoteImage: View {
    let path: String, label: String
    let model: AppModel
    var width: CGFloat = 400
    @State private var picture: UIImage?
    @State private var failed = false
    var body: some View {
        Color(.tertiarySystemFill)
            .overlay {
                if let picture { Image(uiImage: picture).resizable().scaledToFill() }
                else if failed { Image(systemName: "photo").foregroundStyle(SlColor.textMuted) }
            }
            .clipped().accessibilityElement(children: .ignore).accessibilityLabel(failed ? "Gambar belum dapat dimuat" : label.isEmpty ? "Gambar" : label).accessibilityAddTraits(.isImage)
            .task(id: path) {
                guard let file = await model.image(path), let full = UIImage(contentsOfFile: file.path) else { failed = true; return }
                let side = width * 2, ratio = min(1, side / max(1, full.size.width))
                picture = await full.byPreparingThumbnail(ofSize: CGSize(width: full.size.width * ratio, height: full.size.height * ratio)) ?? full
            }
    }
}

private struct ImageRow: View {
    let path: String, label: String
    let model: AppModel
    var body: some View {
        Button { Task { if let file = await model.image(path) { model.document = file } } } label: {
            RemoteImage(path: path, label: label, model: model, width: 800).aspectRatio(16 / 9, contentMode: .fit)
        }
        .listRowInsets(EdgeInsets()).accessibilityHint("Ketuk untuk memperbesar")
    }
}

// MARK: - Tindakan

private struct ActionButton: View {
    let action: JSONValue
    let scope: BlockScope
    var prominent = true
    var wide = false
    @State private var asking = false
    private var confirm: String { action["confirm"].text }
    var body: some View {
        // Konfirmasi menempel pada tombolnya sendiri (di iOS 26 tampil sebagai gelembung dari tombol itu).
        button.confirmationDialog(action["label"].text + "?", isPresented: $asking, titleVisibility: .visible) {
            Button(action["label"].text, role: action["style"].text == "danger" ? .destructive : nil) { scope.run(action) }
            Button("Batal", role: .cancel) {}
        } message: { Text(confirm) }
    }
    @ViewBuilder private var button: some View {
        let icon: String? = action["download"].flag ? "arrow.down.circle" : action["url"].text.isEmpty ? nil : "arrow.up.right"
        let danger = action["style"].text == "danger"
        let button = Button(role: danger ? .destructive : nil) { if confirm.isEmpty { scope.run(action) } else { asking = true } } label: {
            Group { if let icon { Label(action["label"].text, systemImage: icon) } else { Text(action["label"].text) } }
                .font(wide ? .body.weight(.semibold) : .subheadline.weight(.medium)).multilineTextAlignment(.center).frame(maxWidth: wide ? .infinity : nil)
        }
        .controlSize(wide ? .large : .regular).tint(danger ? SlColor.danger600 : SlColor.primary).disabled(scope.busy)
        if prominent && action["style"].text == "primary" { button.buttonStyle(.borderedProminent) } else { button.buttonStyle(.bordered) }
    }
}

private struct ActionsView: View {
    let items: [JSONValue]
    let scope: BlockScope
    @Environment(\.horizontalSizeClass) private var width
    var body: some View {
        if width == .regular || (items.count > 1 && items.allSatisfy { $0["label"].text.count <= 12 }) {
            SlFlow(spacing: 8) { ForEach(Array(items.enumerated()), id: \.offset) { ActionButton(action: $0.element, scope: scope) } }
        } else {
            VStack(spacing: 10) { ForEach(Array(items.enumerated()), id: \.offset) { ActionButton(action: $0.element, scope: scope, wide: true) } }
        }
    }
}

private struct FormButton: View {
    let block: JSONValue
    let scope: BlockScope
    var body: some View {
        VStack(alignment: .leading, spacing: 10) {
            if !block["intro"].text.isEmpty { Text(block["intro"].text).font(.subheadline).foregroundStyle(SlColor.textMuted) }
            ActionButton(action: .object(block.dictionary.merging(["style": .string(block["style"].text == "danger" ? "danger" : "primary"), "label": .string(block["label"].text.isEmpty ? "Lanjutkan" : block["label"].text)]) { _, new in new }), scope: scope, wide: true)
            ForEach(Array(block["others"].items.enumerated()), id: \.offset) { ActionButton(action: $0.element, scope: scope, prominent: false, wide: true) }
            if !block["note"].text.isEmpty { Text(block["note"].text).font(.footnote).foregroundStyle(SlColor.textMuted) }
        }
    }
}

private struct TabsView: View {
    let items: [JSONValue]
    let scope: BlockScope
    private func label(_ item: JSONValue) -> String { item["label"].text + (item["count"].text.isEmpty ? "" : " (\(item["count"].text))") }
    private func choose(_ index: Int) { if items[index]["open"] != .null { scope.open(items[index]) } else { scope.turn(items[index]["path"].text) } }
    var body: some View {
        let active = items.firstIndex { $0["active"].flag } ?? 0
        if items.count <= 3 && items.allSatisfy({ label($0).count <= 14 }) {
            Picker("Bagian", selection: Binding(get: { active }, set: { if $0 != active { choose($0) } })) { ForEach(items.indices, id: \.self) { Text(label(items[$0])).tag($0) } }
                .pickerStyle(.segmented).labelsHidden()
        } else {
            SlChipRow {
                ForEach(items.indices, id: \.self) { index in
                    Button { if index != active { choose(index) } } label: { SlChip(text: label(items[index]), selected: index == active) }
                        .buttonStyle(.plain).accessibilityAddTraits(index == active ? .isSelected : [])
                }
            }
        }
    }
}

private struct PagerView: View {
    let block: JSONValue
    let scope: BlockScope
    private func step(_ key: String, _ icon: String, _ label: String) -> some View {
        Button { scope.turn(block[key].text) } label: { Image(systemName: icon).font(.body.weight(.semibold)).frame(width: 28, height: 28) }
            .buttonStyle(.bordered).buttonBorderShape(.circle).tint(SlColor.primary).disabled(block[key].text.isEmpty).accessibilityLabel(label)
    }
    var body: some View {
        HStack {
            step("previous", "chevron.left", "Halaman sebelumnya")
            Text(block["label"].text).font(.subheadline).foregroundStyle(SlColor.textMuted).frame(maxWidth: .infinity)
            step("next", "chevron.right", "Halaman berikutnya")
        }
    }
}

private struct DisclosureRow: View {
    let block: JSONValue
    let scope: BlockScope
    @State private var open = false
    var body: some View {
        DisclosureGroup(isExpanded: $open) {
            ForEach(BlockGroup.make(block["blocks"].items)) { group in
                if group.header != .null { Text(group.header["title"].text).font(.headline).foregroundStyle(SlColor.text).accessibilityAddTraits(.isHeader) }
                if group.block != .null { BlockRows(block: group.block, scope: scope) }
            }
        } label: { Text(block["title"].text).fontWeight(.medium).foregroundStyle(SlColor.text) }
        .tint(SlColor.primary)
        .onAppear { if block["open"].flag { open = true } }
    }
}

private struct ShortcutsView: View {
    let items: [JSONValue]
    let scope: BlockScope
    @ScaledMetric(relativeTo: .caption) private var width: CGFloat = 76
    var body: some View {
        LazyVGrid(columns: [GridItem(.adaptive(minimum: width, maximum: 120), spacing: 8, alignment: .top)], spacing: 16) {
            ForEach(Array(items.enumerated()), id: \.offset) { _, item in
                Button { scope.open(item) } label: {
                    VStack(spacing: 7) {
                        BlockIconTile(name: item["icon"].text, size: 52)
                        Text(item["label"].text).font(.caption).foregroundStyle(SlColor.text).multilineTextAlignment(.center).lineLimit(2)
                    }
                    .frame(maxWidth: .infinity).contentShape(Rectangle())
                }
                .buttonStyle(.plain)
            }
        }
        .padding(.vertical, 4)
    }
}

// MARK: - Simulasi biaya

private struct SimulatorView: View {
    let block: JSONValue
    @State private var chosen = ""
    @State private var years = 0.0
    var body: some View {
        let schemes = block["schemes"].items, simulator = CostSimulator(block: block)
        let scheme = chosen.isEmpty ? schemes.first?["value"].text ?? "" : chosen
        let range = simulator.years(scheme)
        let length = min(range.upperBound, max(range.lowerBound, Int(years.rounded())))
        VStack(alignment: .leading, spacing: 10) {
            if schemes.count > 1 {
                Picker("Skema", selection: Binding(get: { scheme }, set: { chosen = $0; years = 0 })) { ForEach(schemes, id: \.["value"].text) { Text($0["label"].text).tag($0["value"].text) } }
                    .pickerStyle(.segmented).labelsHidden()
            }
            Text(CostSimulator.rupiah(simulator.total(scheme, years: length))).font(.title.weight(.bold)).monospacedDigit().foregroundStyle(SlColor.text).minimumScaleFactor(0.6).lineLimit(1)
                .contentTransition(.numericText()).animation(.snappy, value: length)
            Text(CostSimulator.rupiah(simulator.total(scheme, years: 1)) + " per tahun").font(.subheadline).foregroundStyle(SlColor.textMuted)
            Text("Lama: \(length) tahun").font(.subheadline.weight(.medium)).foregroundStyle(SlColor.text).padding(.top, 4)
            if range.count > 1 {
                Slider(value: Binding(get: { Double(length) }, set: { years = $0 }), in: Double(range.lowerBound)...Double(range.upperBound), step: 1)
                    .tint(SlColor.primary).accessibilityLabel("Lama dalam tahun").accessibilityValue("\(length) tahun").sensoryFeedback(.selection, trigger: length)
            }
            Text(simulator.note(scheme)).font(.footnote).foregroundStyle(SlColor.textMuted)
        }
        .padding(.vertical, 6)
    }
}

// MARK: - Saringan

/// Deretan chip yang bisa digeser sampai tepi layar.
struct SlChipRow<Content: View>: View {
    @ViewBuilder var content: () -> Content
    var body: some View {
        ScrollView(.horizontal, showsIndicators: false) { HStack(spacing: 8) { content() } }.scrollClipDisabled()
    }
}

struct SlChip: View {
    let text: String
    var selected = false
    var menu = false
    var body: some View {
        HStack(spacing: 5) {
            Text(text).lineLimit(1).frame(maxWidth: text.count > 30 ? 240 : nil).fixedSize(horizontal: text.count <= 30, vertical: true)
            if menu { Image(systemName: "chevron.down").font(.caption2.weight(.bold)) }
        }
        .font(.subheadline.weight(.medium)).foregroundStyle(selected ? Color.white : SlColor.text)
        .padding(.horizontal, 13).frame(minHeight: 34)
        .background(selected ? SlColor.bubble : SlColor.surface, in: Capsule())
        // Bidang ketuk 44 pt tanpa membesarkan tombolnya.
        .padding(.vertical, 5).contentShape(Rectangle())
    }
}

/// Isian formulir pencarian (GET) sebagai kolom cari dan chip; `turn` menerima alamat dengan isian yang baru.
struct FormFilters: View {
    let form: JSONValue
    var others: [JSONValue] = []
    var open: (JSONValue) -> Void = { _ in }
    let turn: (String) -> Void
    @State private var values: [String: JSONValue] = [:]
    @State private var known: JSONValue = .null
    private var fields: [JSONValue] { form["fields"].items.filter { $0["type"].text != "hidden" && !$0["disabled"].flag } }
    private var search: JSONValue? { fields.first { ["text", "search", ""].contains($0["type"].text) && $0["choices"].items.isEmpty } }
    private func apply(_ name: String, _ value: JSONValue) { values[name] = value; turn(slSearchAddress(form, values: values)) }
    var body: some View {
        VStack(alignment: .leading, spacing: 8) {
            if let search {
                let name = search["name"].text
                SlSearchField(text: Binding(get: { values[name]?.text ?? "" }, set: { values[name] = .string($0) }), prompt: search["label"].text.isEmpty ? "Cari" : search["label"].text) {
                    if (values[name]?.text ?? "") != search["value"].text { apply(name, values[name] ?? .string("")) }
                }
            }
            let rest = fields.filter { $0["name"] != search?["name"] }
            if !rest.isEmpty || !others.isEmpty {
                SlChipRow {
                    ForEach(rest, id: \.["name"].text) { field in FilterChip(field: field, value: values[field["name"].text] ?? .null) { apply(field["name"].text, $0) } }
                    ForEach(Array(others.enumerated()), id: \.offset) { _, other in Button { open(other) } label: { SlChip(text: other["label"].text) }.buttonStyle(.plain) }
                }
            }
        }
        .onAppear { sync() }
        .onChange(of: form) { sync() }
    }
    private func sync() {
        guard known != form else { return }
        known = form
        values = Dictionary(form["fields"].items.map { ($0["name"].text, $0["value"]) }, uniquingKeysWith: { first, _ in first })
    }
}

/// Kolom cari di dalam isi halaman, serupa kolom cari sistem.
struct SlSearchField: View {
    @Binding var text: String
    let prompt: String
    let submit: () -> Void
    @FocusState private var focused: Bool
    var body: some View {
        HStack(spacing: 7) {
            Image(systemName: "magnifyingglass").foregroundStyle(SlColor.textMuted).accessibilityHidden(true)
            TextField(prompt, text: $text).focused($focused).submitLabel(.search).autocorrectionDisabled().textInputAutocapitalization(.never).foregroundStyle(SlColor.text)
                .onSubmit(submit)
            if !text.isEmpty {
                Button { text = ""; focused = false; submit() } label: { Image(systemName: "xmark.circle.fill").foregroundStyle(SlColor.textMuted).frame(width: 30, height: 30).contentShape(Rectangle()) }
                    .buttonStyle(.plain).accessibilityLabel("Hapus pencarian")
            }
        }
        .font(.body).padding(.leading, 10).padding(.trailing, text.isEmpty ? 10 : 4).frame(minHeight: 40)
        .background(SlColor.surface, in: RoundedRectangle(cornerRadius: 11, style: .continuous))
        .contentShape(Rectangle()).onTapGesture { focused = true }
    }
}

/// Satu saringan: saklar, menu pilihan, tanggal, atau isian singkat.
private struct FilterChip: View {
    let field: JSONValue
    let value: JSONValue
    let change: (JSONValue) -> Void
    @State private var editing = false
    @State private var typed = ""
    @State private var date = Date()
    private var label: String { field["label"].text }
    private var picked: [String] { field["type"].text == "multiple" ? value.items.map(\.text) : value.text.isEmpty ? [] : [value.text] }
    private var caption: String {
        guard !picked.isEmpty else { return label }
        let names = field["choices"].items.filter { picked.contains($0["value"].text) }.map { $0["label"].text }
        return label + ": " + (names.isEmpty ? summaryValue(.string(value.text)) : names.joined(separator: ", "))
    }
    private static let day: DateFormatter = { let format = DateFormatter(); format.locale = Locale(identifier: "en_US_POSIX"); format.dateFormat = "yyyy-MM-dd"; return format }()
    var body: some View {
        let type = field["type"].text, choices = field["choices"].items
        if type == "boolean" {
            Button { change(.bool(!value.flag)) } label: { SlChip(text: label, selected: value.flag) }.buttonStyle(.plain).accessibilityAddTraits(value.flag ? .isSelected : [])
        } else if !choices.isEmpty && type != "multiple" && choices.count <= 12 {
            Menu { Picker(label, selection: Binding(get: { value.text }, set: { change(.string($0)) })) { ForEach(choices, id: \.["value"].text) { Text($0["label"].text).tag($0["value"].text) } } }
                label: { SlChip(text: caption, selected: !picked.isEmpty, menu: true) }
        } else {
            Button { typed = value.text; date = Self.day.date(from: String(value.text.prefix(10))) ?? Date(); editing = true } label: { SlChip(text: caption, selected: !picked.isEmpty, menu: true) }
                .buttonStyle(.plain)
                .sheet(isPresented: $editing) { editor(type, choices) }
        }
    }
    @ViewBuilder private func editor(_ type: String, _ choices: [JSONValue]) -> some View {
        if !choices.isEmpty {
            OptionSheet(title: label, options: choices.map { ($0["value"].text, $0["label"].text) }, selected: picked, multiple: type == "multiple") { chosen in
                change(type == "multiple" ? .array(chosen.map(JSONValue.string)) : .string(chosen.first ?? ""))
            }
        } else {
            NavigationStack {
                Form {
                    if type == "date" { DatePicker(label, selection: $date, displayedComponents: .date).datePickerStyle(.graphical).labelsHidden().environment(\.locale, Locale(identifier: "id_ID")) }
                    else { TextField(label, text: $typed).keyboardType(type == "number" ? .decimalPad : .default) }
                    if !value.text.isEmpty { Button("Hapus saringan", role: .destructive) { editing = false; change(.string("")) } }
                }
                .navigationTitle(label).navigationBarTitleDisplayMode(.inline)
                .toolbar {
                    ToolbarItem(placement: .cancellationAction) { Button("Batal") { editing = false } }
                    ToolbarItem(placement: .confirmationAction) { Button("Terapkan") { editing = false; change(.string(type == "date" ? Self.day.string(from: date) : typed)) }.fontWeight(.semibold) }
                }
                .slDisclaimer()
            }
            .presentationDetents(type == "date" ? [.large] : [.medium]).presentationDragIndicator(.visible)
        }
    }
}

/// Lembar berisi pilihan; dengan pencarian bila pilihannya banyak.
struct OptionSheet: View {
    @Environment(\.dismiss) private var dismiss
    let title: String
    let options: [(value: String, label: String)]
    var multiple = false
    let pick: ([String]) -> Void
    @State private var chosen: [String]
    @State private var lookup = ""
    init(title: String, options: [(String, String)], selected: [String] = [], multiple: Bool = false, pick: @escaping ([String]) -> Void) {
        self.title = title; self.options = options.map { (value: $0.0, label: $0.1) }; self.multiple = multiple; self.pick = pick
        _chosen = State(initialValue: selected)
    }
    private var shown: [(value: String, label: String)] { lookup.isEmpty ? options : options.filter { $0.label.localizedCaseInsensitiveContains(lookup) } }
    private func row(_ option: (value: String, label: String)) -> some View {
        let on = chosen.contains(option.value) || (chosen.isEmpty && option.value.isEmpty)
        return Button {
            if multiple { if on { chosen.removeAll { $0 == option.value } } else { chosen.append(option.value) } } else { dismiss(); pick([option.value]) }
        } label: {
            HStack {
                Text(option.label).foregroundStyle(SlColor.text).multilineTextAlignment(.leading).frame(maxWidth: .infinity, alignment: .leading)
                if on { Image(systemName: "checkmark").fontWeight(.semibold).foregroundStyle(SlColor.primary) }
            }
            .contentShape(Rectangle())
        }
        .accessibilityAddTraits(on ? .isSelected : [])
    }
    private var list: some View {
        List { ForEach(Array(shown.enumerated()), id: \.offset) { row($0.element) } }.listStyle(.insetGrouped)
            .overlay { if shown.isEmpty { ContentUnavailableView.search(text: lookup) } }
    }
    var body: some View {
        NavigationStack {
            Group { if options.count > 8 { list.searchable(text: $lookup, placement: .navigationBarDrawer(displayMode: .always), prompt: "Cari pilihan") } else { list } }
                .navigationTitle(title).navigationBarTitleDisplayMode(.inline)
                .toolbar {
                    ToolbarItem(placement: .cancellationAction) { Button("Batal") { dismiss() } }
                    if multiple { ToolbarItem(placement: .confirmationAction) { Button("Terapkan") { dismiss(); pick(chosen) }.fontWeight(.semibold) } }
                }
                .slDisclaimer()
        }
        .presentationDetents([.medium, .large]).presentationDragIndicator(.visible)
    }
}
