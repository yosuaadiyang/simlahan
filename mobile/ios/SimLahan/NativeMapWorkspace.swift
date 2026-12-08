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
                var c=URLComponents(); c.queryItems=[URLQueryItem(name:"path",value:layer["url"].text)]
                let response=try await model.api.call("workflow/?"+(c.percentEncodedQuery ?? ""))
                guard response["data"]["type"].text == "FeatureCollection" else { throw APIError(status:502,payload:.object(["detail":.string("Lapisan bukan data GeoJSON.")])) }
                features += response["data"]["features"].items
                guard features.count <= 25000 else { throw APIError(status:400,payload:.object(["detail":.string("Terlalu banyak objek. Pilih lebih sedikit lapisan atau gunakan filter.")])) }
            }
            try Task.checkCancellation()
            geometry = .object(["type":.string("FeatureCollection"),"features":.array(features)])
        } catch is CancellationError { }
        catch { feedback=error.localizedDescription; geometry = .object(["type":.string("FeatureCollection"),"features":.array([])]) }
    }
    private func layerRow(_ label: String, on: Bool, radio: Bool, toggle: @escaping () -> Void) -> some View {
        Button(action: toggle) {
            HStack(spacing: 10) {
                ZStack {
                    if radio {
                        Circle().stroke(on ? SlColor.primary : SlColor.gray400, lineWidth: 2).frame(width: 20, height: 20)
                        if on { Circle().fill(SlColor.primary).frame(width: 10, height: 10) }
                    } else {
                        RoundedRectangle(cornerRadius: 3).fill(on ? SlColor.primary : .clear).frame(width: 18, height: 18)
                            .overlay(RoundedRectangle(cornerRadius: 3).stroke(on ? SlColor.primary : SlColor.gray400, lineWidth: 2))
                        if on { SlIcon(.check, size: 14, stroke: 2.6).foregroundStyle(.white) }
                    }
                }.frame(width: 24, height: 24)
                Text(label).font(SlType.body).foregroundStyle(SlColor.text).multilineTextAlignment(.leading)
                Spacer(minLength: 0)
            }.frame(minHeight: 40).contentShape(Rectangle())
        }
        .buttonStyle(.plain)
        .accessibilityAddTraits(on ? [.isSelected] : [])
    }
    private var controls: some View {
        VStack(alignment: .leading, spacing: 0) {
            if compare {
                Text("Kiri: \(config["left"]["name"].text) · Kanan: \(config["right"]["name"].text)").font(SlType.labelMedium).foregroundStyle(SlColor.gray800)
                Slider(value: $divider, in: 0...1).tint(SlColor.primary).accessibilityLabel("Pembatas citra kiri dan kanan")
            } else {
                if !config["basemaps"].items.isEmpty { SlSectionLabel("Peta dasar").padding(.leading, 4) }
                ForEach(Array(config["basemaps"].items.enumerated()), id: \.offset) { index, item in
                    layerRow(item["name"].text, on: base == index, radio: true) { base = index }
                }
                if !config["overlays"].items.isEmpty || !config["layers"].items.isEmpty { SlSectionLabel("Lapisan").padding(.leading, 4) }
                ForEach(Array(config["overlays"].items.enumerated()), id: \.offset) { index, item in
                    layerRow(item["name"].text, on: enabledRasters.contains(index), radio: false) { if enabledRasters.contains(index) { enabledRasters.remove(index) } else { enabledRasters.insert(index) } }
                }
                ForEach(Array(config["layers"].items.enumerated()), id: \.offset) { _, item in
                    let url = item["url"].text
                    layerRow(item["name"].text, on: selected.contains(url), radio: false) { if selected.contains(url) { selected.remove(url) } else { selected.insert(url) } }
                }
            }
        }
        .padding(.horizontal, 12).padding(.vertical, 6)
    }
    var body: some View {
        SlFullScreen(title: compare ? "Bandingkan peta" : "Peta wilayah", subtitle: compare ? "Geser untuk membandingkan" : "Pilih peta dasar dan lapisan", close: { dismiss() }) {
            VStack(spacing: 0) {
                ScrollView { controls }.frame(maxHeight: compare ? 95 : 200).background(SlColor.surface)
                if !compare {
                    HStack { Spacer(); Button { Task { await refresh() } } label: { SlButtonLabel("Muat lapisan", icon: .refresh) }.buttonStyle(SlLinkStyle()).disabled(loading) }
                        .padding(.horizontal, 8).background(SlColor.surface)
                }
                Rectangle().fill(SlColor.border).frame(height: 1)
                if loading { SlProgress() }
                if !feedback.isEmpty { SlMessage(text: feedback, failure: true).padding(12) }
                NativeGeoCanvas(geometry: geometry, focus: nil, onTap: nil, rasters: rasters, comparison: compare, split: divider, center: config["center"])
                VStack(alignment: .leading, spacing: 2) {
                    Text(rasters.map { $0["attribution"].text.isEmpty ? $0["name"].text : $0["attribution"].text.replacingOccurrences(of: "&copy;", with: "©") }.joined(separator: " · "))
                    Text("Ubin memerlukan jaringan dan akses penyedia. Area kosong berarti ubin belum tersedia.")
                }
                .font(SlType.labelSmall).foregroundStyle(SlColor.textMuted)
                .padding(.horizontal, 12).padding(.vertical, 6).frame(maxWidth: .infinity, alignment: .leading).background(SlColor.surface)
            }
        }
        }.task {
            selected=Set(config["layers"].items.filter { $0["visible"].flag }.map { $0["url"].text })
            if compare { geometry=config["focus"] } else { await refresh() }
        }
    }
}
