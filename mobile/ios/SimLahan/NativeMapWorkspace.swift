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
    private var controls: some View {
        VStack(alignment:.leading) {
            if compare {
                Text("Kiri: \(config["left"]["name"].text) • Kanan: \(config["right"]["name"].text)").font(.caption)
                Slider(value:$divider,in:0...1).accessibilityLabel("Pembatas citra kiri dan kanan")
            } else {
                Picker("Peta dasar",selection:$base) { ForEach(Array(config["basemaps"].items.enumerated()),id:\.offset) { index,item in Text(item["name"].text).tag(index) } }
                ForEach(Array(config["overlays"].items.enumerated()),id:\.offset) { index,item in
                    Toggle(item["name"].text,isOn:Binding(get:{enabledRasters.contains(index)},set:{ if $0 { enabledRasters.insert(index) } else { enabledRasters.remove(index) } }))
                }
                ForEach(Array(config["layers"].items.enumerated()),id:\.offset) { _,item in
                    Toggle(item["name"].text,isOn:Binding(get:{selected.contains(item["url"].text)},set:{ if $0 { selected.insert(item["url"].text) } else { selected.remove(item["url"].text) } }))
                }
                Button("Muat lapisan") { Task { await refresh() } }.disabled(loading)
            }
        }.padding(.horizontal)
    }
    var body: some View {
        NavigationStack { VStack(spacing:8) {
            ScrollView { controls }.frame(maxHeight:compare ? 95 : 180)
            if loading { ProgressView("Memuat lapisan…") }
            if !feedback.isEmpty { Text(feedback).font(.caption).foregroundStyle(.red) }
            NativeGeoCanvas(geometry:geometry,focus:nil,onTap:nil,rasters:rasters,comparison:compare,split:divider,center:config["center"])
            Text(rasters.map { $0["attribution"].text.isEmpty ? $0["name"].text : $0["attribution"].text.replacingOccurrences(of:"&copy;",with:"©") }.joined(separator:" • ")).font(.caption2).padding(.horizontal)
            Text("Ubin memerlukan jaringan dan akses penyedia. Area kosong berarti ubin belum tersedia.").font(.caption2).foregroundStyle(.secondary).padding(.horizontal)
        }.navigationTitle(compare ? "Pembanding citra" : "Peta & lapisan").navigationBarTitleDisplayMode(.inline)
            .toolbar { ToolbarItem(placement:.confirmationAction) { Button("Tutup") { dismiss() } } }
        }.task {
            selected=Set(config["layers"].items.filter { $0["visible"].flag }.map { $0["url"].text })
            if compare { geometry=config["focus"] } else { await refresh() }
        }
    }
}
