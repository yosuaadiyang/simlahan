import SwiftUI
import MapKit

/// Pilihan tampilan peta kawasan; bertahan selama pengguna membuka rincian, formulir, lalu kembali.
@MainActor final class KawasanViewState: ObservableObject {
    @Published var query = ""
    @Published var mode = ""
    @Published var keys: Set<String> = []
    @Published var zone = ""
    @Published private(set) var selected: String?
    @Published private(set) var picking = false
    @Published private(set) var picked: [String] = []
    @Published var basemap = 0
    @Published var hiddenOutlines: Set<String> = []
    @Published var layers: Set<String> = []
    @Published private(set) var camera = KawasanCamera()
    private var opened = false

    /// Isi baru dari server: yang pertama membingkai peta, berikutnya mempertahankan pilihan pengguna.
    func open(_ data: KawasanData, focus: String) {
        if data.mode(mode)?.key != mode { mode = data.modes.first?.key ?? ""; keys = [] }
        if !data.zones.contains(where: { $0.key == zone }) { zone = "" }
        picked.removeAll { data.lot($0) == nil }
        if data.lot(selected) == nil { selected = nil }
        guard !opened else { return }
        opened = true
        layers = Set(data.layers.filter(\.visible).map(\.url))
        selected = data.lot(focus)?.code
        aim(selected.map { .lot($0) } ?? .everything)
    }
    private func aim(_ target: KawasanCamera.Target) { camera = KawasanCamera(target: target, request: camera.request + 1) }
    /// Pilih satu lot. `move` = kamera ikut menuju lot (dari daftar), bukan ketukan di peta.
    func select(_ code: String?, move: Bool = false) { selected = code; if move, let code { aim(.lot(code)) } }
    func toggle(key: String) { keys.formSymmetricDifference([key]) }
    func startPicking() { picking = true; picked = selected.map { [$0] } ?? []; selected = nil }
    func stopPicking() { picking = false; picked = [] }
    func togglePicked(_ code: String) { if picked.contains(code) { picked.removeAll { $0 == code } } else { picked.append(code) } }
    func tap(_ code: String?) { if !picking { select(code) } else if let code { togglePicked(code) } }
    func go(to point: KawasanPoint) { selected = nil; aim(.point(point)) }
    func showAll() { selected = nil; aim(.everything) }
    func resetFilter() { query = ""; keys = []; zone = "" }
}

/// Peta kawasan: citra satelit dengan semua lot, saringan warna, dan panel rincian.
/// Di iPhone panelnya lembar bawah yang bisa ditarik; mulai lebar 700 pt, atau pada iPhone kecil yang direbahkan, panelnya di samping peta.
struct KawasanView: View {
    @EnvironmentObject private var model: AppModel
    @Environment(\.verticalSizeClass) private var verticalSize
    let data: KawasanData
    let focus: String
    @StateObject private var view = KawasanViewState()
    @StateObject private var location = NativeLocation()
    @State private var expanded = false
    @State private var headHeight: CGFloat = 100
    @State private var actionsHeight: CGFloat = 0
    @State private var choosingLayers = false
    @State private var layers: [KawasanLayerContent] = []
    @State private var document: SharedDocument?

    private var mode: KawasanMode? { data.mode(view.mode) }
    private func panel(_ shown: [KawasanLot]) -> some View {
        KawasanPanel(data: data, view: view, mode: mode, shown: shown, headHeight: $headHeight, actionsHeight: $actionsHeight, download: { path in Task { await download(path) } })
    }
    var body: some View {
        let shown = data.filter(query: view.query, mode: mode, keys: view.keys, zone: view.zone)
        GeometryReader { proxy in
            if kawasanIsWide(width: proxy.size.width, lyingDown: verticalSize == .compact) {
                HStack(spacing: 0) {
                    ScrollView { panel(shown).padding(.top, 16) }.frame(width: min(360, proxy.size.width * 0.48)).background(SlColor.bg)
                    Divider()
                    map(shown, covered: 0)
                }
            } else {
                // Baris tindakan ikut terlihat selama petanya masih kebagian sepertiga layar; kalau tidak, panel berhenti di tombol utama.
                let whole = KawasanSheet<EmptyView>.handle + headHeight
                let hasActions = view.selected != nil && !view.picking
                let peek = whole <= proxy.size.height * 0.66 ? whole : min(whole - (hasActions ? actionsHeight + 14 : 0), proxy.size.height * 0.8)
                ZStack(alignment: .bottom) {
                    // Peta berhenti di tepi panel ringkas, jadi lot yang dituju tidak pernah tertutup panel.
                    map(shown, covered: KawasanSheet<EmptyView>.corner).padding(.bottom, max(0, peek - KawasanSheet<EmptyView>.corner))
                        .accessibilityHidden(expanded) // tertutup panel
                    KawasanSheet(peek: peek, full: proxy.size.height * 0.9, expanded: $expanded) { panel(shown) }
                }
            }
        }
        .background(SlColor.bg)
        .searchable(text: $view.query, placement: .navigationBarDrawer(displayMode: .always), prompt: "Cari lot atau zona")
        .toolbar {
            ToolbarItem(placement: .topBarTrailing) {
                Button { choosingLayers = true } label: { Image(systemName: "square.3.layers.3d") }
                    .accessibilityLabel("Peta dasar dan lapisan").accessibilityIdentifier("kawasan.layers")
            }
        }
        .toolbar(.hidden, for: .tabBar)
        .slChrome(data.title)
        .sheet(isPresented: $choosingLayers) { KawasanLayerSheet(data: data, view: view) { choosingLayers = false } }
        .sheet(item: $document) { FileShare(url: $0.url) }
        .onAppear { view.open(data, focus: focus) }
        .onChange(of: ObjectIdentifier(data)) { view.open(data, focus: focus) }
        // Memilih lot dari daftar menurunkan panel supaya lotnya terlihat di peta.
        .onChange(of: view.camera.request) { expanded = false }
        .onChange(of: view.picking) { expanded = false }
        .onReceive(location.$position) { if let point = $0 { view.go(to: KawasanPoint(longitude: point.longitude, latitude: point.latitude)) } }
        .onChange(of: location.message) { reportLocation() }
        .task(id: view.layers) { await loadLayers() }
    }

    private func map(_ shown: [KawasanLot], covered: CGFloat) -> some View {
        let basemap = data.basemaps.indices.contains(view.basemap) ? data.basemaps[view.basemap] : .null
        let attribution = basemap["attribution"].text.replacingOccurrences(of: "&copy;", with: "©").replacingOccurrences(of: "<[^>]+>", with: "", options: .regularExpression)
        return KawasanMapCanvas(data: data, shown: shown, mode: mode, selected: view.selected, picked: view.picked, hiddenOutlines: view.hiddenOutlines,
                                basemap: basemap, layers: layers, camera: view.camera, showsDevice: location.position != nil, covered: covered, onTap: { view.tap($0) })
            .overlay(alignment: .top) { KawasanFilters(data: data, view: view, mode: mode) }
            .overlay(alignment: .bottomTrailing) {
                VStack(spacing: 10) {
                    KawasanMapButton(icon: "arrow.up.left.and.arrow.down.right", label: "Tampilkan semua lot") { view.showAll() }
                    KawasanMapButton(icon: "location", label: "Lokasi saya") { location.locate(); reportLocation() }
                }
                .padding(12).padding(.bottom, covered)
            }
            .overlay(alignment: .bottomLeading) {
                if !attribution.isEmpty {
                    Text(attribution).font(.caption2).foregroundStyle(SlColor.textMuted).lineLimit(1)
                        .padding(.horizontal, 6).padding(.vertical, 2).background(.regularMaterial, in: Capsule())
                        .padding(.leading, 12).padding(.bottom, covered + 28)
                }
            }
            .clipped()
    }
    private func reportLocation() {
        if location.message.hasPrefix("Izin") || location.message.hasPrefix("Lokasi belum") { model.error = location.message }
    }
    private func download(_ path: String) async {
        await model.perform { if case .file(let url) = try await model.openPage(path) { document = SharedDocument(url: url) } }
    }
    private func loadLayers() async {
        var loaded: [KawasanLayerContent] = []
        for layer in data.layers where view.layers.contains(layer.url) {
            if let ready = layers.first(where: { $0.url == layer.url }) { loaded.append(ready); continue }
            do { loaded.append(KawasanLayerContent(url: layer.url, geometry: try await model.pageData(layer.url))) }
            catch is CancellationError { return }
            catch { if Task.isCancelled { return }; model.error = "Lapisan \(layer.name) belum dapat dimuat. " + model.describe(error) }
        }
        layers = loaded
    }
}

// MARK: - Lembar bawah

/// Panel tetap di atas peta: ringkas (setinggi kepala panel) atau ditarik ke atas untuk isi lengkap.
/// Berada di dalam layar, bukan lembar sistem, supaya strip penyangkalan di bawahnya selalu terlihat.
private struct KawasanSheet<Content: View>: View {
    static var handle: CGFloat { 26 }
    static var corner: CGFloat { 20 }
    let peek: CGFloat, full: CGFloat
    @Binding var expanded: Bool
    @ViewBuilder var content: () -> Content
    @GestureState private var drag: CGFloat = 0
    @Environment(\.accessibilityReduceMotion) private var reduceMotion
    private var height: CGFloat { min(full, max(min(peek, full), (expanded ? full : peek) - drag)) }
    private var pull: some Gesture {
        DragGesture(minimumDistance: 8, coordinateSpace: .global)
            .updating($drag) { value, state, _ in state = value.translation.height }
            .onEnded { value in
                let distance = value.predictedEndTranslation.height
                if expanded ? distance > 120 : distance < -80 { expanded.toggle() }
            }
    }
    var body: some View {
        let shape = UnevenRoundedRectangle(topLeadingRadius: Self.corner, topTrailingRadius: Self.corner, style: .continuous)
        VStack(spacing: 0) {
            Button { expanded.toggle() } label: {
                Capsule().fill(Color(.tertiaryLabel)).frame(width: 36, height: 5).frame(maxWidth: .infinity).frame(height: Self.handle).contentShape(Rectangle())
            }
            .buttonStyle(.plain).highPriorityGesture(pull)
            .accessibilityLabel(expanded ? "Ciutkan panel" : "Perluas panel").accessibilityIdentifier("kawasan.handle")
            ScrollViewReader { reader in
                ScrollView { VStack(spacing: 0) { Color.clear.frame(height: 0).id("atas"); content() } }
                    .scrollDisabled(!expanded)
                    .onChange(of: expanded) { if !expanded { reader.scrollTo("atas", anchor: .top) } }
            }
            // Saat ringkas seluruh panel bisa ditarik; saat terbuka tarikan dipakai untuk menggulir isi.
            .highPriorityGesture(pull, including: expanded ? .subviews : .all)
        }
        .frame(height: max(0, height), alignment: .top)
        .frame(maxWidth: .infinity)
        .background(SlColor.bg)
        .clipShape(shape)
        .background { shape.fill(SlColor.bg).shadow(color: .black.opacity(0.18), radius: 10, y: -2) }
        .animation(drag == 0 && !reduceMotion ? .snappy : nil, value: height)
    }
}

// MARK: - Alat di atas peta

/// Titik warna lot; warnanya selalu disertai label di sebelahnya.
private struct KawasanDot: View {
    let color: String
    var size: CGFloat = 11
    init(_ color: String, size: CGFloat = 11) { self.color = color; self.size = size }
    var body: some View { Circle().fill(Color(uiColor: slMapColor(color))).frame(width: size, height: size).accessibilityHidden(true) }
}

private struct KawasanMapButton: View {
    let icon: String, label: String
    let action: () -> Void
    var body: some View {
        Button(action: action) {
            Image(systemName: icon).font(.body.weight(.medium)).foregroundStyle(SlColor.primary).frame(width: 44, height: 44)
                .background(.regularMaterial, in: Circle()).shadow(color: .black.opacity(0.15), radius: 4, y: 1)
        }
        .buttonStyle(.plain).accessibilityLabel(label)
    }
}

/// Saringan melayang: cara pewarnaan, zona, lalu satu tombol per warna.
private struct KawasanFilters: View {
    let data: KawasanData
    @ObservedObject var view: KawasanViewState
    let mode: KawasanMode?
    var body: some View {
        ScrollView(.horizontal, showsIndicators: false) {
            HStack(spacing: 8) {
                if data.modes.count > 1 {
                    Menu {
                        Picker("Warnai menurut", selection: Binding(get: { view.mode }, set: { view.mode = $0; view.keys = [] })) {
                            ForEach(data.modes) { Text($0.label).tag($0.key) }
                        }
                    } label: { chip(mode?.label ?? "", menu: true) }
                    .accessibilityLabel("Warnai menurut, " + (mode?.label ?? "")).accessibilityIdentifier("kawasan.mode")
                }
                if !data.zones.isEmpty {
                    let zone = data.zones.first { $0.key == view.zone }
                    Menu {
                        Picker("Zona", selection: $view.zone) {
                            Text("Semua zona").tag("")
                            ForEach(data.zones) { Text($0.label).tag($0.key) }
                        }
                    } label: { chip(zone?.label ?? "Semua zona", menu: true, selected: zone != nil) }
                    .accessibilityLabel("Zona, " + (zone?.label ?? "Semua zona")).accessibilityIdentifier("kawasan.zone")
                }
                ForEach(mode?.items ?? []) { item in
                    let selected = view.keys.contains(item.key)
                    Button { view.toggle(key: item.key) } label: { chip("\(item.label) (\(item.count))", color: item.color, selected: selected) }
                        .buttonStyle(.plain).accessibilityAddTraits(selected ? .isSelected : [])
                }
            }
            .padding(.horizontal, 12).padding(.vertical, 6)
        }
        .accessibilityElement(children: .contain).accessibilityIdentifier("kawasan.filters")
    }
    private func chip(_ text: String, color: String? = nil, menu: Bool = false, selected: Bool = false) -> some View {
        let short = menu && text.count > 28 ? String(text.prefix(27)) + "…" : text
        return HStack(spacing: 6) {
            if selected && !menu { Image(systemName: "checkmark").font(.footnote.weight(.bold)) } else if let color { KawasanDot(color) }
            Text(short).lineLimit(1).fixedSize()
            if menu { Image(systemName: "chevron.down").font(.caption2.weight(.bold)) }
        }
        .font(.subheadline.weight(.medium)).foregroundStyle(selected ? Color.white : SlColor.text)
        .padding(.horizontal, 13).frame(minHeight: 36)
        .background { if selected { Capsule().fill(SlColor.primary) } else { Capsule().fill(.regularMaterial) } }
        .shadow(color: .black.opacity(0.12), radius: 3, y: 1)
        // Bidang ketuk 44 pt tanpa membesarkan tombolnya.
        .padding(.vertical, 4).contentShape(Rectangle())
    }
}

/// Peta dasar (pilih satu), garis zona, dan lapisan petugas.
private struct KawasanLayerSheet: View {
    let data: KawasanData
    @ObservedObject var view: KawasanViewState
    let close: () -> Void
    private func member(_ key: String, _ set: ReferenceWritableKeyPath<KawasanViewState, Set<String>>, on: Bool) -> Binding<Bool> {
        Binding(get: { view[keyPath: set].contains(key) == on }, set: { if $0 == on { view[keyPath: set].insert(key) } else { view[keyPath: set].remove(key) } })
    }
    var body: some View {
        NavigationStack {
            List {
                Section("Peta dasar") {
                    ForEach(Array(data.basemaps.enumerated()), id: \.offset) { index, item in
                        Button { view.basemap = index } label: {
                            HStack {
                                Text(item["name"].text).foregroundStyle(SlColor.text)
                                Spacer()
                                if view.basemap == index { Image(systemName: "checkmark").fontWeight(.semibold).foregroundStyle(SlColor.primary) }
                            }
                            .contentShape(Rectangle())
                        }
                        .accessibilityAddTraits(view.basemap == index ? .isSelected : [])
                    }
                }
                .textCase(nil)
                Section("Lapisan") {
                    ForEach(data.outlines) { item in Toggle(item.label, isOn: member(item.key, \.hiddenOutlines, on: !item.visible)) }
                    ForEach(data.layers, id: \.url) { item in Toggle(item.name, isOn: member(item.url, \.layers, on: true)) }
                }
                .textCase(nil)
            }
            .tint(SlColor.primary)
            .navigationTitle("Peta dasar dan lapisan").navigationBarTitleDisplayMode(.inline)
            .toolbar { ToolbarItem(placement: .confirmationAction) { Button("Selesai", action: close).fontWeight(.semibold) } }
        }
        .presentationDetents([.medium, .large]).presentationDragIndicator(.visible)
    }
}

// MARK: - Panel: daftar, rincian, atau pilihan

private struct KawasanPanel: View {
    @EnvironmentObject private var model: AppModel
    @Environment(\.openURL) private var openURL
    @Environment(\.dynamicTypeSize) private var typeSize
    let data: KawasanData
    @ObservedObject var view: KawasanViewState
    let mode: KawasanMode?
    let shown: [KawasanLot]
    @Binding var headHeight: CGFloat
    @Binding var actionsHeight: CGFloat
    let download: (String) -> Void

    var body: some View {
        VStack(alignment: .leading, spacing: 0) {
            Group {
                if view.picking { selectionHead } else if let lot = data.lot(view.selected) { detailHead(lot) } else { listHead }
            }
            .padding(.horizontal, 16).padding(.bottom, 14)
            .onGeometryChange(for: CGFloat.self) { $0.size.height } action: { headHeight = $0 }
            if view.picking { selectionBody } else if let lot = data.lot(view.selected) { detailBody(lot) } else { listBody }
        }
        .frame(maxWidth: .infinity, alignment: .leading)
        .padding(.bottom, 20)
        .accessibilityElement(children: .contain)
        .accessibilityIdentifier("kawasan.panel")
    }

    // Daftar lot
    private var filtered: Bool { shown.count != data.lots.count }
    private var listHead: some View {
        HStack(alignment: .center) {
            VStack(alignment: .leading, spacing: 2) {
                Text(KawasanFormat.summary(shown)).font(.title3.weight(.semibold)).foregroundStyle(SlColor.text).accessibilityAddTraits(.isHeader)
                    .accessibilityIdentifier("kawasan.summary")
                Text(filtered ? "Sesuai saringan" : "Ketuk lot di peta atau pilih dari daftar.").font(.subheadline).foregroundStyle(SlColor.textMuted)
            }
            Spacer(minLength: 8)
            if filtered { Button("Hapus saringan") { view.resetFilter() } } else { Button("Pilih beberapa") { view.startPicking() } }
        }
        .buttonStyle(.borderless).tint(SlColor.primary)
    }
    @ViewBuilder private var listBody: some View {
        if shown.isEmpty {
            ContentUnavailableView("Tidak ada lot yang cocok", systemImage: "magnifyingglass", description: Text("Ubah kata kunci atau hapus saringannya."))
        } else {
            LazyVStack(spacing: 0) {
                ForEach(shown) { lot in
                    Button { view.select(lot.code, move: true) } label: {
                        HStack(alignment: .top, spacing: 12) {
                            KawasanDot(data.color(lot, mode), size: 14).padding(.top, 4)
                            VStack(alignment: .leading, spacing: 2) {
                                Text(lot.code).font(.body.weight(.semibold)).foregroundStyle(SlColor.text)
                                if !lot.name.isEmpty { Text(lot.name).font(.footnote).foregroundStyle(SlColor.textMuted).lineLimit(2) }
                                Text(lot.badge).font(.footnote).foregroundStyle(SlColor.textMuted)
                            }
                            .multilineTextAlignment(.leading)
                            Spacer(minLength: 8)
                            Text(lot.area).font(.subheadline.weight(.medium)).foregroundStyle(SlColor.text)
                        }
                        .padding(.horizontal, 16).padding(.vertical, 11).contentShape(Rectangle())
                    }
                    .buttonStyle(.plain)
                    Divider().padding(.leading, 42)
                }
            }
            .background(SlColor.surface, in: RoundedRectangle(cornerRadius: SlRadius.card, style: .continuous))
            .padding(.horizontal, 16)
        }
    }

    // Rincian satu lot
    private func detailHead(_ lot: KawasanLot) -> some View {
        VStack(alignment: .leading, spacing: 12) {
            VStack(alignment: .leading, spacing: 2) {
                HStack(spacing: 8) {
                    KawasanDot(lot.badgeColor)
                    Text(lot.badge).font(.subheadline.weight(.medium)).foregroundStyle(SlColor.text).lineLimit(1)
                    Spacer(minLength: 8)
                    closeButton("Tutup rincian") { view.select(nil) }
                }
                ViewThatFits(in: .horizontal) {
                    HStack(alignment: .firstTextBaseline) { title(lot.code); Spacer(minLength: 12); Text(lot.area).font(.title3) }
                    VStack(alignment: .leading) { title(lot.code); Text(lot.area).font(.title3) }
                }
                .foregroundStyle(SlColor.text)
                if !lot.name.isEmpty { Text(lot.name).font(.subheadline).foregroundStyle(SlColor.textMuted).lineLimit(1) }
            }
            if let main = mainAction(lot) {
                NavigationLink { WorkflowView(path: main.path) } label: { Text(main.label).font(.headline).frame(maxWidth: .infinity) }
                    .buttonStyle(.borderedProminent).controlSize(.large).tint(SlColor.primary).accessibilityIdentifier("kawasan.main")
            }
            Group {
                if typeSize.isAccessibilitySize {
                    // Huruf yang sangat besar: dua per baris supaya labelnya utuh.
                    VStack(spacing: 8) { HStack(spacing: 8) { lotActions(lot) }; HStack(spacing: 8) { moreActions(lot) } }
                } else {
                    HStack(alignment: .top, spacing: 8) { lotActions(lot); moreActions(lot) }
                }
            }
            .buttonStyle(.plain)
            .onGeometryChange(for: CGFloat.self) { $0.size.height } action: { actionsHeight = $0 }
        }
    }
    @ViewBuilder private func lotActions(_ lot: KawasanLot) -> some View {
        if let latitude = lot.latitude, let longitude = lot.longitude {
            Button { openURL(URL(string: "https://maps.apple.com/?daddr=\(latitude),\(longitude)&dirflg=d")!) } label: { tile("Arah", "arrow.triangle.turn.up.right.diamond") }
        }
        if !lot.detail.isEmpty { NavigationLink { WorkflowView(path: lot.detail) } label: { tile("Rincian", "info.circle") } }
    }
    @ViewBuilder private func moreActions(_ lot: KawasanLot) -> some View {
        if !lot.kml.isEmpty { Button { download(lot.kml) } label: { tile("Unduh KML", "arrow.down.circle") }.disabled(model.busy) }
        Button { view.startPicking() } label: { tile("Tambah lot", "plus.square.on.square") }
    }
    private func title(_ text: String) -> some View { Text(text).font(.title2.weight(.bold)).lineLimit(1).minimumScaleFactor(0.6).accessibilityAddTraits(.isHeader) }
    private func mainAction(_ lot: KawasanLot) -> (label: String, path: String)? {
        if !lot.manage.isEmpty { return ("Kelola lot", lot.manage) }
        if !lot.request.isEmpty { return ("Ajukan LoI", lot.request) }
        if !lot.contact.isEmpty { return ("Hubungi pengelola", lot.contact) }
        return nil
    }
    private func tile(_ label: String, _ icon: String) -> some View {
        VStack(spacing: 5) {
            Image(systemName: icon).font(.title3).foregroundStyle(SlColor.primary)
            Text(label).font(.caption).foregroundStyle(SlColor.text).lineLimit(1).minimumScaleFactor(0.8)
        }
        .frame(maxWidth: .infinity, minHeight: 58)
        .background(SlColor.surface, in: RoundedRectangle(cornerRadius: SlRadius.card, style: .continuous))
        .contentShape(Rectangle())
    }
    private func closeButton(_ label: String, action: @escaping () -> Void) -> some View {
        Button(action: action) {
            Image(systemName: "xmark.circle.fill").font(.title2).symbolRenderingMode(.hierarchical).foregroundStyle(SlColor.textMuted)
                .frame(width: 44, height: 44).contentShape(Rectangle())
        }
        .buttonStyle(.plain).padding(-7).accessibilityLabel(label)
    }
    private func detailBody(_ lot: KawasanLot) -> some View {
        VStack(alignment: .leading, spacing: 8) {
            if !lot.capacity.isEmpty {
                SlSectionLabel("Kapasitas bangunan")
                VStack(spacing: 12) {
                    ForEach(Array(lot.capacity.enumerated()), id: \.offset) { _, item in
                        VStack(spacing: 6) {
                            HStack { Text(item.label).foregroundStyle(SlColor.textMuted); Spacer(minLength: 8); Text(item.value).fontWeight(.semibold).foregroundStyle(SlColor.text) }.font(.subheadline)
                            if let percent = item.percent { ProgressView(value: min(1, max(0, percent / 100))).tint(SlColor.primary).accessibilityHidden(true) }
                        }
                    }
                }
                .slCard()
            }
            if !lot.estimate.isEmpty {
                SlKeyValue(label: "Perkiraan IPL per tahun", value: lot.estimate).slCard().padding(.top, 8)
                SlHelp("Luas lot dikali tarif \(KawasanFormat.rupiah(lot.rate)) per m². Angka indikatif, bukan tagihan.")
            }
            if !lot.rows.isEmpty {
                SlSectionLabel("Data lot")
                VStack(alignment: .leading, spacing: 10) {
                    ForEach(Array(lot.rows.enumerated()), id: \.offset) { index, row in
                        if index > 0 { Divider() }
                        SlKeyValue(label: row.label, value: row.value)
                    }
                }
                .slCard()
            }
        }
        .padding(.horizontal, 16)
    }

    // Beberapa lot sekaligus
    private var chosen: KawasanSelection { KawasanSelection(data, codes: view.picked) }
    private var selectionHead: some View {
        let chosen = chosen
        return VStack(alignment: .leading, spacing: 12) {
            HStack(alignment: .top) {
                VStack(alignment: .leading, spacing: 2) {
                    Text(chosen.lots.isEmpty ? "Pilih beberapa lot" : chosen.summary).font(.title3.weight(.semibold)).foregroundStyle(SlColor.text).accessibilityAddTraits(.isHeader)
                    Text(chosen.lots.isEmpty ? "Ketuk lot di peta untuk menambahkannya." : chosen.estimate.isEmpty ? "Ketuk lagi untuk melepas." : "Perkiraan IPL \(chosen.estimate) per tahun")
                        .font(.subheadline).foregroundStyle(SlColor.textMuted)
                }
                Spacer(minLength: 8)
                closeButton("Selesai memilih") { view.stopPicking() }
            }
            HStack(spacing: 10) {
                if !data.multiRequest.isEmpty {
                    NavigationLink { WorkflowView(path: chosen.requestPath) } label: {
                        Text(chosen.requestCount > 0 ? "Ajukan LoI \(chosen.requestCount) lot" : "Ajukan LoI").font(.headline).lineLimit(1).minimumScaleFactor(0.8).frame(maxWidth: .infinity)
                    }
                    .buttonStyle(.borderedProminent).disabled(chosen.requestPath.isEmpty).accessibilityIdentifier("kawasan.request")
                }
                Button { download(chosen.kmlPath) } label: { Label("Unduh KML", systemImage: "arrow.down.circle").lineLimit(1).minimumScaleFactor(0.8).frame(maxWidth: .infinity) }
                    .buttonStyle(.bordered).disabled(model.busy || chosen.kmlPath.isEmpty)
            }
            .controlSize(.large).tint(SlColor.primary)
        }
    }
    private var selectionBody: some View {
        let chosen = chosen
        return VStack(alignment: .leading, spacing: 8) {
            if chosen.tooMany { SlFieldError("Satu LoI memuat paling banyak \(data.multiMax) lot. Lepaskan beberapa lot.") }
            else if !chosen.refused.isEmpty { SlHelp("Tidak ikut diajukan karena sedang tidak menerima LoI: \(chosen.refused.joined(separator: ", ")).") }
            if !chosen.lots.isEmpty {
                VStack(spacing: 0) {
                    ForEach(chosen.lots) { lot in
                        HStack(spacing: 12) {
                            KawasanDot(lot.badgeColor, size: 14)
                            VStack(alignment: .leading, spacing: 2) {
                                Text(lot.code).font(.body.weight(.medium)).foregroundStyle(SlColor.text)
                                Text("\(lot.area), \(lot.badge)").font(.footnote).foregroundStyle(SlColor.textMuted)
                            }
                            Spacer(minLength: 8)
                            closeButton("Lepaskan \(lot.code)") { view.togglePicked(lot.code) }
                        }
                        .padding(.horizontal, 16).padding(.vertical, 10)
                        if lot.code != chosen.lots.last?.code { Divider().padding(.leading, 42) }
                    }
                }
                .background(SlColor.surface, in: RoundedRectangle(cornerRadius: SlRadius.card, style: .continuous))
            }
        }
        .padding(.horizontal, 16)
    }
}
