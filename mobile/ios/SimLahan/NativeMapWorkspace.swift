import SwiftUI
import MapKit

final class NativeTileOverlay: MKTileOverlay {
    let spec: JSONValue
    let side: Int
    init(spec: JSONValue, side: Int, base: Bool) {
        self.spec=spec; self.side=side
        super.init(urlTemplate:nil)
        tileSize=CGSize(width:256,height:256); minimumZ=0
        maximumZ=min(22,max(2,spec["maxZoom"].integer == 0 ? 19 : spec["maxZoom"].integer))
        canReplaceMapContent=base
    }
    override func url(forTilePath path: MKTileOverlayPath) -> URL {
        NativeTiles.url(spec,z:path.z,x:path.x,y:path.y) ?? URL(string:"https://invalid.invalid/unavailable")!
    }
}

final class NativeSwipeRenderer: MKTileOverlayRenderer {
    private let lock=NSLock()
    private var visible=MKMapRect.null
    private var split=0.5
    func configure(visible: MKMapRect, split: Double) {
        lock.lock(); self.visible=visible; self.split=split; lock.unlock(); setNeedsDisplay()
    }
    override func draw(_ mapRect: MKMapRect, zoomScale: MKZoomScale, in context: CGContext) {
        lock.lock(); let viewport=visible, fraction=split; lock.unlock()
        context.saveGState(); defer { context.restoreGState() }
        if let tile=overlay as? NativeTileOverlay, tile.side != 0, !viewport.isNull {
            let width=viewport.size.width*fraction
            let clip=tile.side == 1 ? MKMapRect(x:viewport.minX,y:viewport.minY,width:width,height:viewport.height) : MKMapRect(x:viewport.minX+width,y:viewport.minY,width:viewport.width-width,height:viewport.height)
            context.clip(to:rect(for:clip))
        }
        super.draw(mapRect,zoomScale:zoomScale,in:context)
    }
}

struct NativeMapWorkspace: View {
    @EnvironmentObject private var model: AppModel
    @Environment(\.dismiss) private var dismiss
    let config: JSONValue
    @State private var base=0
    @State private var divider=0.5
    @State private var selected=Set<String>()
    @State private var enabledRasters=Set<Int>()
    @State private var geometry: JSONValue = .object(["type":.string("FeatureCollection"),"features":.array([])])
    @State private var loading=false
    @State private var feedback=""
    private var compare: Bool { config["left"] != .null && config["right"] != .null }
    private var rasters: [JSONValue] {
        if compare { return [config["left"],config["right"]] }
        let maps=config["basemaps"].items
        return (maps.indices.contains(base) ? [maps[base]] : []) + config["overlays"].items.enumerated().filter { enabledRasters.contains($0.offset) }.map { $0.element }
    }
    private func refresh() async {
        loading=true; feedback=""; defer { loading=false }
        do {
            var features: [JSONValue]=[]
            for layer in config["layers"].items where selected.contains(layer["url"].text) {
                // Lapisan peta lapangan datang lewat pusat komando, lainnya lewat halaman layanan.
                let data=try await config["source"].text == "rpc" ? model.commandLayer(layer["url"].text) : model.pageData(layer["url"].text)
                guard data["type"].text == "FeatureCollection" else { throw APIError(status:502,payload:.object(["detail":.string("Lapisan bukan data GeoJSON.")])) }
                features += data["features"].items
                guard features.count <= 25000 else { throw APIError(status:400,payload:.object(["detail":.string("Terlalu banyak objek. Pilih lebih sedikit lapisan atau gunakan filter.")])) }
            }
            try Task.checkCancellation()
            geometry = .object(["type":.string("FeatureCollection"),"features":.array(features)])
        } catch is CancellationError { }
        catch { feedback=error.localizedDescription; geometry = .object(["type":.string("FeatureCollection"),"features":.array([])]) }
    }
    @State private var choosingLayers=false
    @State private var layersChanged=false
    /// Lembar lapisan: peta dasar (pilih satu), lapisan citra dan data (saklar).
    private var layerSheet: some View {
        NavigationStack {
            List {
                if !config["basemaps"].items.isEmpty {
                    Section("Peta dasar") {
                        ForEach(Array(config["basemaps"].items.enumerated()), id: \.offset) { index, item in
                            Button { base = index } label: {
                                HStack {
                                    Text(item["name"].text).foregroundStyle(SlColor.text)
                                    Spacer()
                                    if base == index { Image(systemName: "checkmark").fontWeight(.semibold).foregroundStyle(SlColor.primary) }
                                }.contentShape(Rectangle())
                            }
                            .accessibilityAddTraits(base == index ? [.isSelected] : [])
                        }
                    }
                    .textCase(nil)
                }
                if !config["overlays"].items.isEmpty || !config["layers"].items.isEmpty {
                    Section {
                        ForEach(Array(config["overlays"].items.enumerated()), id: \.offset) { index, item in
                            Toggle(item["name"].text, isOn: Binding(get: { enabledRasters.contains(index) }, set: { if $0 { enabledRasters.insert(index) } else { enabledRasters.remove(index) } }))
                        }
                        ForEach(Array(config["layers"].items.enumerated()), id: \.offset) { _, item in
                            let url = item["url"].text
                            Toggle(item["name"].text, isOn: Binding(get: { selected.contains(url) }, set: { if $0 { selected.insert(url) } else { selected.remove(url) }; layersChanged = true }))
                        }
                    } header: { Text("Lapisan") } footer: {
                        Text("Ubin memerlukan jaringan dan akses penyedia. Area kosong berarti ubin belum tersedia.")
                    }
                    .textCase(nil)
                }
            }
            .tint(SlColor.primary)
            .navigationTitle("Lapisan peta")
            .navigationBarTitleDisplayMode(.inline)
            .toolbar { ToolbarItem(placement: .confirmationAction) { Button("Selesai") { choosingLayers = false }.fontWeight(.semibold) } }
            .slDisclaimer()
        }
        .presentationDetents([.medium, .large])
        .presentationDragIndicator(.visible)
    }
    private var attribution: String {
        rasters.map { $0["attribution"].text.isEmpty ? $0["name"].text : $0["attribution"].text.replacingOccurrences(of: "&copy;", with: "©") }.joined(separator: " · ")
    }
    var body: some View {
        SlFullScreen(title: compare ? "Bandingkan peta" : "Peta wilayah", subtitle: compare ? "Geser pembatas untuk membandingkan" : "", close: { dismiss() }) {
            ZStack(alignment: .bottom) {
                NativeGeoCanvas(geometry: geometry, focus: nil, onTap: nil, rasters: rasters, comparison: compare, split: divider, center: config["center"], zoom: Double(config["zoom"].text) ?? 13)
                    .ignoresSafeArea(edges: .horizontal)
                VStack(alignment: .leading, spacing: 8) {
                    if !feedback.isEmpty { SlMessage(text: feedback, failure: true) { feedback = "" } }
                    if !attribution.isEmpty {
                        Text(attribution).font(.caption2).foregroundStyle(SlColor.textMuted).lineLimit(2)
                            .padding(.horizontal, 6).padding(.vertical, 2).background(.thinMaterial, in: Capsule())
                    }
                    if compare {
                        VStack(alignment: .leading, spacing: 4) {
                            HStack {
                                Label(config["left"]["name"].text, systemImage: "rectangle.lefthalf.filled")
                                Spacer()
                                Label(config["right"]["name"].text, systemImage: "rectangle.righthalf.filled").labelStyle(TrailingIconLabelStyle())
                            }
                            .font(.footnote.weight(.semibold)).foregroundStyle(SlColor.text)
                            Slider(value: $divider, in: 0...1).tint(SlColor.primary).accessibilityLabel("Pembatas citra kiri dan kanan")
                        }
                        .padding(14)
                        .background(.regularMaterial, in: RoundedRectangle(cornerRadius: 18, style: .continuous))
                    }
                }
                .padding(12)
            }
            .toolbar {
                ToolbarItem(placement: .topBarTrailing) {
                    if loading { ProgressView().accessibilityLabel("Memuat lapisan") }
                    else if !compare {
                        Button { choosingLayers = true } label: { Image(systemName: "square.3.layers.3d") }
                            .accessibilityLabel("Lapisan peta").accessibilityIdentifier("map.layers")
                    }
                }
            }
            .sheet(isPresented: $choosingLayers, onDismiss: { if layersChanged { layersChanged = false; Task { await refresh() } } }) { layerSheet }
        }.task {
            selected=Set(config["layers"].items.filter { $0["visible"].flag }.map { $0["url"].text })
            if compare { geometry=config["focus"] } else { await refresh() }
        }
    }
}

/// Label dengan ikon di kanan teks.
private struct TrailingIconLabelStyle: LabelStyle {
    func makeBody(configuration: Configuration) -> some View { HStack(spacing: 6) { configuration.title; configuration.icon } }
}
