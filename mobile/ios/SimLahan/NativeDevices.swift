import SwiftUI
import UIKit
import MapKit
import CoreLocation

struct SharedGeometry: Identifiable { let id = UUID(); let value: JSONValue }
struct FileShare: UIViewControllerRepresentable {
    let url: URL
    func makeUIViewController(context: Context) -> UIActivityViewController { UIActivityViewController(activityItems: [url], applicationActivities: nil) }
    func updateUIViewController(_ controller: UIActivityViewController, context: Context) {}
}

struct CameraCapture: UIViewControllerRepresentable {
    @Environment(\.dismiss) private var dismiss
    let completion: (URL) -> Void
    func makeUIViewController(context: Context) -> UIImagePickerController {
        let controller = UIImagePickerController(); controller.sourceType = .camera; controller.delegate = context.coordinator
        return controller
    }
    func updateUIViewController(_ uiViewController: UIImagePickerController, context: Context) {}
    func makeCoordinator() -> Coordinator { Coordinator(self) }
    final class Coordinator: NSObject, UIImagePickerControllerDelegate, UINavigationControllerDelegate {
        let parent: CameraCapture
        init(_ parent: CameraCapture) { self.parent = parent }
        func imagePickerControllerDidCancel(_ picker: UIImagePickerController) { parent.dismiss() }
        func imagePickerController(_ picker: UIImagePickerController, didFinishPickingMediaWithInfo info: [UIImagePickerController.InfoKey: Any]) {
            guard let image = info[.originalImage] as? UIImage, let data = image.jpegData(compressionQuality: 0.8) else { parent.dismiss(); return }
            let target = FileManager.default.temporaryDirectory.appendingPathComponent(UUID().uuidString + ".jpg")
            do { try data.write(to: target, options: .atomic); parent.completion(target) }
            catch { let alert = UIAlertController(title: "Foto belum tersimpan", message: "Periksa ruang penyimpanan perangkat lalu coba kembali.", preferredStyle: .alert); alert.addAction(UIAlertAction(title: "Tutup", style: .default)); picker.present(alert, animated: true) }
        }
    }
}

@MainActor final class NativeLocation: NSObject, ObservableObject, @preconcurrency CLLocationManagerDelegate {
    private let manager = CLLocationManager()
    @Published var position: CLLocationCoordinate2D?
    @Published var message = ""
    @Published var accuracy: Double = 0
    private var singleRequested = false
    private var tracking = false
    override init() { super.init(); manager.delegate = self; manager.desiredAccuracy = kCLLocationAccuracyBest }
    func locate() {
        singleRequested = true
        if manager.authorizationStatus == .denied || manager.authorizationStatus == .restricted { message = "Izin lokasi ditolak. Pilih titik pada peta atau ubah izin di Pengaturan."; return }
        message = "Mencari lokasi…"
        if manager.authorizationStatus == .notDetermined { manager.requestWhenInUseAuthorization() }
        else { manager.requestLocation() }
    }
    func startTracking() {
        tracking = true
        if manager.authorizationStatus == .notDetermined { manager.requestWhenInUseAuthorization() }
        else if [.authorizedWhenInUse, .authorizedAlways].contains(manager.authorizationStatus) { manager.distanceFilter = 5; manager.startUpdatingLocation(); message = "Menunggu lokasi perangkat…" }
        else { tracking = false; message = "Izin lokasi ditolak. Ubah izin lokasi di Pengaturan." }
    }
    func stopTracking() { tracking = false; manager.stopUpdatingLocation() }
    func locationManagerDidChangeAuthorization(_ manager: CLLocationManager) {
        if [.authorizedWhenInUse, .authorizedAlways].contains(manager.authorizationStatus) {
            if tracking { manager.startUpdatingLocation() }
            else if singleRequested { manager.requestLocation() }
        }
    }
    func locationManager(_ manager: CLLocationManager, didUpdateLocations locations: [CLLocation]) {
        guard tracking || singleRequested else { return }
        singleRequested = false; accuracy = locations.last?.horizontalAccuracy ?? 0
        position = locations.last?.coordinate; message = "Lokasi ditemukan."
    }
    func locationManager(_ manager: CLLocationManager, didFailWithError error: Error) { message = "Lokasi belum tersedia. Aktifkan GPS atau pilih titik pada peta." }
}

struct NativeMapView: View {
    @Environment(\.dismiss) private var dismiss
    @StateObject private var location = NativeLocation()
    let initial: JSONValue, geometryType: String
    var readOnly = false
    var canClear = false
    let save: (JSONValue) -> Void
    @State private var type = "Point"
    @State private var points: [CLLocationCoordinate2D] = []
    @State private var parts: [JSONValue] = []
    @State private var activePart = 0
    @State private var activeRing = 0
    @State private var measuring = false
    @State private var measured: [CLLocationCoordinate2D] = []
    @State private var focus: CLLocationCoordinate2D?
    private var source: JSONValue { initial.dictionary.isEmpty ? JSONValue.parse(initial.text) : initial }
    private var area: Bool { type.contains("Polygon") }
    private var line: Bool { type.contains("LineString") }
    private var multiple: Bool { type.hasPrefix("Multi") && (area || line) }
    private func coordinate(_ point: CLLocationCoordinate2D) -> JSONValue { .array([.number(point.longitude), .number(point.latitude)]) }
    private func parsePoints(_ data: JSONValue) -> [CLLocationCoordinate2D] {
        data.items.compactMap { pair in guard pair.items.count >= 2, let lng = Double(pair.items[0].text), let lat = Double(pair.items[1].text) else { return nil }; return CLLocationCoordinate2D(latitude: lat, longitude: lng) }
    }
    private var ring: JSONValue {
        NativeGeo.sequence(points.map { [$0.longitude, $0.latitude] }, close: area)
    }
    private func savedParts() -> [JSONValue] {
        var result = parts
        if result.isEmpty { result = [area ? .array([]) : ring] }
        if area { return NativeGeo.replaceRing(result, part: activePart, ring: activeRing, coordinates: ring) }
        else if line { result[activePart] = ring }
        return result
    }
    private var geometry: JSONValue {
        if readOnly { return source }
        let coordinates: JSONValue
        if area || line { let all = savedParts(); coordinates = multiple ? .array(all) : all[0] }
        else if type == "MultiPoint" { coordinates = .array(points.map(coordinate)) }
        else { coordinates = points.first.map(coordinate) ?? .array([]) }
        return .object(["type": .string(type), "coordinates": coordinates])
    }
    private func loadPart() {
        let selected = parts.indices.contains(activePart) ? parts[activePart] : .array([])
        let selectedRing = selected.items.indices.contains(activeRing) ? selected.items[activeRing] : .array([])
        points = parsePoints(area ? selectedRing : selected)
        if area && points.count > 1 && coordinate(points[0]) == coordinate(points[points.count - 1]) { points.removeLast() }
    }
    private func load() {
        let rawType = source["type"].text
        let kinds = ["Point", "MultiPoint", "Polygon", "MultiPolygon", "LineString", "MultiLineString"]
        type = kinds.first { $0.uppercased() == geometryType.uppercased() } ?? (kinds.contains(rawType) ? rawType : "Point")
        if readOnly { return }
        let coords = source["coordinates"]
        if area || line { parts = multiple ? coords.items : [coords]; if parts.isEmpty { parts = [.array([])] }; loadPart() }
        else if type == "MultiPoint" { points = parsePoints(coords) }
        else { points = parsePoints(.array([coords])) }
    }
    private func add(_ point: CLLocationCoordinate2D) { guard !readOnly else { return }; if type == "Point" { points = [] }; points.append(point) }
    private var measuredCoordinates: [[Double]] { measured.map { [$0.longitude, $0.latitude] } }
    private var mapTap: ((CLLocationCoordinate2D) -> Void)? {
        if readOnly && !measuring { return nil }
        return { point in if readOnly { measured.append(point) } else { add(point) } }
    }
    private var validDraft: Bool {
        guard points.count >= (area ? 3 : line ? 2 : 1) else { return false }
        if area { return savedParts().allSatisfy { !$0.items.isEmpty && $0.items.allSatisfy { $0.items.count >= 4 } } }
        if multiple { return savedParts().allSatisfy { $0.items.count >= 2 } }
        return true
    }
    private func addHole() {
        parts = savedParts()
        var rings = parts[activePart].items; rings.append(.array([]))
        parts[activePart] = .array(rings); activeRing = rings.count - 1; points = []
    }
    private func deleteHole() {
        var rings = parts[activePart].items; rings.remove(at: activeRing)
        parts[activePart] = .array(rings); activeRing = 0; loadPart()
    }
    private var freeType: Bool { ["", "GEOMETRY"].contains(geometryType.uppercased()) }
    private var hasOptions: Bool { !readOnly && (freeType || multiple || area || canClear) }
    /// Pilihan bentuk, bagian, lubang, dan kosongkan dalam satu menu bilah navigasi.
    private var optionsMenu: some View {
        Menu {
            if freeType {
                Section("Bentuk") {
                    ForEach([("Point", "Titik"), ("MultiPoint", "Beberapa titik"), ("Polygon", "Bidang"), ("MultiPolygon", "Beberapa bidang"), ("LineString", "Jalur"), ("MultiLineString", "Beberapa jalur")], id: \.0) { kind, label in
                        Button { type = kind; points = []; parts = [.array([])]; activePart = 0; activeRing = 0 } label: {
                            if type == kind { Label(label, systemImage: "checkmark") } else { Text(label) }
                        }
                    }
                }
            }
            if multiple {
                Section("Bagian") {
                    ForEach(parts.indices, id: \.self) { index in
                        Button { parts = savedParts(); activePart = index; activeRing = 0; loadPart() } label: {
                            if activePart == index { Label("Bagian \(index + 1)", systemImage: "checkmark") } else { Text("Bagian \(index + 1)") }
                        }
                    }
                    Button { parts = savedParts(); parts.append(.array([])); activePart = parts.count - 1; activeRing = 0; points = [] } label: { Label("Tambah bagian", systemImage: "plus") }
                    if parts.count > 1 { Button(role: .destructive) { parts.remove(at: activePart); activePart = 0; activeRing = 0; loadPart() } label: { Label("Hapus bagian", systemImage: "trash") } }
                }
            }
            if area {
                Section("Lubang di dalam bidang") {
                    ForEach(savedParts()[activePart].items.indices, id: \.self) { index in
                        let label = index == 0 ? "Tepi luar" : "Lubang \(index)"
                        Button { parts = savedParts(); activeRing = index; loadPart() } label: {
                            if activeRing == index { Label(label, systemImage: "checkmark") } else { Text(label) }
                        }
                    }
                    Button { addHole() } label: { Label("Tambah lubang", systemImage: "plus") }.disabled(points.count < 3)
                    if activeRing > 0 { Button(role: .destructive) { deleteHole() } label: { Label("Hapus lubang", systemImage: "trash") } }
                }
            }
            if canClear {
                Button(role: .destructive) { save(.string("")) } label: { Label("Kosongkan lokasi", systemImage: "xmark.circle") }
            }
        } label: { Image(systemName: "ellipsis.circle") }
        .accessibilityLabel("Pilihan peta")
    }
    private var status: String {
        if readOnly && measuring { return "Ketuk peta. Perkiraan jarak: " + slDecimal(NativeGeo.distance(measuredCoordinates)) + " m" }
        if !readOnly && area && points.count >= 3 { return "Perkiraan luas bidang: " + slDecimal(NativeGeo.polygonArea(savedParts())) + " m²" }
        return hint
    }
    private var partLabel: String {
        var labels: [String] = []
        if multiple { labels.append("Bagian \(activePart + 1)/\(max(1, parts.count))") }
        if area { labels.append(activeRing == 0 ? "Tepi luar" : "Lubang \(activeRing)") }
        return labels.joined(separator: " · ")
    }
    /// Panel melayang di atas peta: status, lalu tombol GPS/urungkan atau ukur jarak.
    private var panel: some View {
        VStack(alignment: .leading, spacing: 10) {
            VStack(alignment: .leading, spacing: 2) {
                if !partLabel.isEmpty { Text(partLabel).font(.caption.weight(.semibold)).foregroundStyle(SlColor.textMuted) }
                Text(status).font(.subheadline.weight(.medium)).foregroundStyle(SlColor.text).fixedSize(horizontal: false, vertical: true)
                if !location.message.isEmpty { Text(location.message).font(.footnote).foregroundStyle(SlColor.textMuted) }
            }
            HStack(spacing: 8) {
                if readOnly {
                    Button { measuring.toggle(); measured = [] } label: { Label(measuring ? "Selesai" : "Ukur jarak", systemImage: measuring ? "checkmark" : "ruler") }
                    if measuring {
                        Button { if !measured.isEmpty { measured.removeLast() } } label: { Label("Urungkan", systemImage: "arrow.uturn.backward") }.disabled(measured.isEmpty)
                        Button { measured = [] } label: { Label("Ulang", systemImage: "arrow.counterclockwise") }.disabled(measured.isEmpty)
                    }
                } else {
                    Button { if !points.isEmpty { points.removeLast() } } label: { Label("Urungkan titik", systemImage: "arrow.uturn.backward") }.disabled(points.isEmpty)
                }
                Spacer(minLength: 0)
                Button { location.locate() } label: { Label("GPS saya", systemImage: "location.fill") }
            }
            .buttonStyle(.bordered).tint(SlColor.primary).labelStyle(.titleAndIcon).font(.subheadline.weight(.semibold))
        }
        .padding(14)
        .background(.regularMaterial, in: RoundedRectangle(cornerRadius: 18, style: .continuous))
        .shadow(color: .black.opacity(0.12), radius: 10, y: 3)
    }
    private var title: String { readOnly ? "Peta lahan" : area ? "Gambar batas bidang" : line ? "Gambar jalur" : "Pilih lokasi" }
    private var hint: String { readOnly ? "Geser dan perbesar peta" : area && activeRing > 0 ? "Gambar area yang dikecualikan di dalam batas bidang." : area || line ? "Ketuk peta untuk menambahkan titik berurutan." : "Ketuk peta atau gunakan GPS." }
    var body: some View {
        SlFullScreen(title: title, subtitle: readOnly ? hint : "", close: { dismiss() }) {
            ZStack(alignment: .bottom) {
                NativeGeoCanvas(geometry: NativeGeo.display(geometry,
                    measuring: readOnly && measuring ? measuredCoordinates : [],
                    vertices: readOnly ? [] : points.map { [$0.longitude, $0.latitude] },
                    position: readOnly ? focus.map { [$0.longitude, $0.latitude] } : nil), focus: focus, onTap: mapTap)
                    .ignoresSafeArea(edges: .horizontal)
                VStack(alignment: .leading, spacing: 8) {
                    Text("© OpenStreetMap contributors").font(.caption2).foregroundStyle(SlColor.textMuted)
                        .padding(.horizontal, 6).padding(.vertical, 2).background(.thinMaterial, in: Capsule())
                    panel
                }
                .padding(12)
            }
            .toolbar {
                if hasOptions { ToolbarItem(placement: .topBarTrailing) { optionsMenu } }
                if !readOnly {
                    ToolbarItem(placement: .confirmationAction) {
                        Button("Gunakan") { save(geometry) }.fontWeight(.semibold).disabled(!validDraft).accessibilityIdentifier("map.use")
                    }
                }
            }
            .task { load() }
            .onReceive(location.$position) { point in if let point { if !readOnly { add(point) }; focus = point } }
        }
    }
}

struct NativeGeoCanvas: UIViewRepresentable {
    let geometry: JSONValue
    let focus: CLLocationCoordinate2D?
    let onTap: ((CLLocationCoordinate2D) -> Void)?
    var rasters: [JSONValue] = []
    var comparison = false
    var split = 0.5
    var center: JSONValue = .null
    /// Tingkat perbesaran awal menurut ubin web (0 = seluruh dunia), sama dengan Android.
    var zoom: Double = 13
    static func decodedGeometry(_ geometry: JSONValue) -> [MKGeoJSONObject] {
        let decoder = MKGeoJSONDecoder()
        if let objects = try? decoder.decode(Data(geometry.text.utf8)) { return objects }
        var result: [MKGeoJSONObject] = []
        // A polygon being drawn may still have fewer than three vertices.
        for feature in geometry["features"].items {
            if let objects = try? decoder.decode(Data(feature.text.utf8)) { result.append(contentsOf: objects) }
        }
        return result
    }
    func makeCoordinator() -> Coordinator { Coordinator(self) }
    func makeUIView(context: Context) -> MKMapView {
        let map = MKMapView(); map.delegate = context.coordinator
        map.setRegion(MKCoordinateRegion(center: CLLocationCoordinate2D(latitude: 0.87, longitude: 104.15), span: MKCoordinateSpan(latitudeDelta: 0.05, longitudeDelta: 0.05)), animated: false)
        map.showsCompass = true; map.showsScale = true
        map.isRotateEnabled = false; map.isPitchEnabled = false
        if center.items.count >= 2, let latitude = Double(center.items[0].text), let longitude = Double(center.items[1].text) {
            let span = 360 / pow(2, min(19, max(2, zoom))) * 1.5
            map.setRegion(MKCoordinateRegion(center: CLLocationCoordinate2D(latitude: latitude, longitude: longitude), span: MKCoordinateSpan(latitudeDelta: span, longitudeDelta: span)), animated: false)
        }
        // Peta dasar OpenStreetMap, sama dengan Android (osmdroid MAPNIK); diganti bila ada peta dasar dari server.
        map.insertOverlay(OsmBaseOverlay(), at: 0, level: .aboveRoads)
        // Jangan memperbesar melewati ubin OSM tertinggi (zoom 19); sama dengan Android setMaxZoomLevel(19).
        map.cameraZoomRange = MKMapView.CameraZoomRange(minCenterCoordinateDistance: 250)
        let tap = UITapGestureRecognizer(target: context.coordinator, action: #selector(Coordinator.tap(_:)))
        tap.cancelsTouchesInView = false; tap.delegate = context.coordinator
        map.addGestureRecognizer(tap)
        return map
    }
    func updateUIView(_ map: MKMapView, context: Context) {
        context.coordinator.parent = self
        if context.coordinator.rendered != geometry {
            context.coordinator.rendered = geometry
            map.removeOverlays(map.overlays.filter { !($0 is MKTileOverlay) }); map.removeAnnotations(map.annotations)
            context.coordinator.styles = [:]; context.coordinator.annotationColors = [:]; context.coordinator.unclustered = []
            let objects = Self.decodedGeometry(geometry)
            do {
                for object in objects {
                    if let feature = object as? MKGeoJSONFeature {
                        let properties = feature.properties.flatMap { try? JSONDecoder().decode(JSONValue.self, from: $0) } ?? .null
                        for shape in feature.geometry { context.coordinator.add(shape, to: map, properties: properties) }
                    } else { context.coordinator.add(object, to: map, properties: .null) }
                }
                if !context.coordinator.fitted {
                    let bounds = slMinimumFrame(map.overlays.filter { !($0 is MKTileOverlay) }.reduce(MKMapRect.null) { $0.union($1.boundingMapRect) })
                    if !bounds.isNull { map.setVisibleMapRect(bounds, edgePadding: UIEdgeInsets(top: 30, left: 30, bottom: 30, right: 30), animated: false); context.coordinator.fitted = true }
                    else if let annotation = map.annotations.first { map.setRegion(MKCoordinateRegion(center: annotation.coordinate, span: MKCoordinateSpan(latitudeDelta: 0.02, longitudeDelta: 0.02)), animated: false); context.coordinator.fitted = true }
                }
            }
        }
        if context.coordinator.rasters != rasters {
            context.coordinator.rasters=rasters
            map.removeOverlays(map.overlays.filter { $0 is NativeTileOverlay })
            let served = rasters.contains { NativeTiles.url($0,z:0,x:0,y:0) != nil }
            let osm = map.overlays.filter { $0 is OsmBaseOverlay }
            if served { map.removeOverlays(osm) } else if osm.isEmpty { map.insertOverlay(OsmBaseOverlay(), at: 0, level: .aboveRoads) }
            for (index,spec) in rasters.enumerated() where NativeTiles.url(spec,z:0,x:0,y:0) != nil {
                map.insertOverlay(NativeTileOverlay(spec:spec,side:comparison ? index+1 : 0,base:index==0),at:min(index,map.overlays.count),level:.aboveRoads)
            }
        }
        context.coordinator.refreshTiles(map)
        if let focus, context.coordinator.lastFocus?.latitude != focus.latitude || context.coordinator.lastFocus?.longitude != focus.longitude { context.coordinator.lastFocus = focus; map.setCenter(focus, animated: true) }
    }
    final class Coordinator: NSObject, MKMapViewDelegate, UIGestureRecognizerDelegate {
        var parent: NativeGeoCanvas
        var rendered: JSONValue = .null
        var fitted = false
        var lastFocus: CLLocationCoordinate2D?
        var styles: [ObjectIdentifier: (UIColor, Bool)] = [:]
        var annotationColors: [ObjectIdentifier: UIColor] = [:]
        var unclustered: Set<ObjectIdentifier> = []
        var rasters: [JSONValue] = []
        init(_ parent: NativeGeoCanvas) { self.parent = parent }
        @objc func tap(_ recognizer: UITapGestureRecognizer) { guard let map = recognizer.view as? MKMapView else { return }; parent.onTap?(map.convert(recognizer.location(in: map), toCoordinateFrom: map)) }
        func gestureRecognizer(_ gestureRecognizer: UIGestureRecognizer, shouldRecognizeSimultaneouslyWith otherGestureRecognizer: UIGestureRecognizer) -> Bool { true }
        func add(_ object: MKGeoJSONObject, to map: MKMapView, properties: JSONValue) {
            let tint = slMapColor(properties["color"].text)
            if let overlay = object as? MKOverlay { styles[ObjectIdentifier(overlay as AnyObject)] = (tint, properties["outline"].flag); map.addOverlay(overlay) }
            if let point = object as? MKPointAnnotation {
                point.title = ["name", "title", "number"].map { properties[$0].text }.first { !$0.isEmpty } ?? "Lokasi"
                let rows = properties["rows"].items.compactMap { row in row.items.count >= 2 ? row.items[0].text + ": " + row.items[1].text : nil }
                point.subtitle = properties["description"].text.isEmpty ? rows.joined(separator: " · ") : properties["description"].text
                annotationColors[ObjectIdentifier(point)] = tint
                if properties["device"].flag { unclustered.insert(ObjectIdentifier(point)) }
                map.addAnnotation(point)
            }
        }
        func mapView(_ mapView: MKMapView, viewFor annotation: MKAnnotation) -> MKAnnotationView? {
            if annotation is MKUserLocation { return nil }
            let view = (mapView.dequeueReusableAnnotationView(withIdentifier: "native-point") as? MKMarkerAnnotationView)
                ?? MKMarkerAnnotationView(annotation: annotation, reuseIdentifier: "native-point")
            view.annotation = annotation; view.canShowCallout = true
            view.markerTintColor = annotationColors[ObjectIdentifier(annotation as AnyObject)] ?? UIColor(red: 29/255, green: 130/255, blue: 245/255, alpha: 1)
            view.clusteringIdentifier = parent.onTap == nil && !unclustered.contains(ObjectIdentifier(annotation as AnyObject)) ? "simlahan-points" : nil
            return view
        }
        func mapView(_ mapView: MKMapView, rendererFor overlay: MKOverlay) -> MKOverlayRenderer {
            if let tile=overlay as? NativeTileOverlay { let renderer=NativeSwipeRenderer(tileOverlay:tile); renderer.configure(visible:mapView.visibleMapRect,split:parent.split); return renderer }
            if let tile=overlay as? OsmBaseOverlay { return MKTileOverlayRenderer(tileOverlay:tile) }
            guard let renderer = slPathRenderer(overlay) else { return MKOverlayRenderer(overlay: overlay) }
            let style = styles[ObjectIdentifier(overlay as AnyObject)] ?? (UIColor(red: 29/255, green: 130/255, blue: 245/255, alpha: 1), false)
            renderer.strokeColor = style.0; renderer.fillColor = style.1 ? .clear : style.0.withAlphaComponent(0.2); renderer.lineWidth = 2
            return renderer
        }
        func refreshTiles(_ map: MKMapView) {
            for overlay in map.overlays where overlay is NativeTileOverlay { (map.renderer(for:overlay) as? NativeSwipeRenderer)?.configure(visible:map.visibleMapRect,split:parent.split) }
        }
        func mapView(_ mapView: MKMapView, regionDidChangeAnimated animated: Bool) { refreshTiles(mapView) }
    }
}

/// Warna "#rrggbb" dari server; biru merek bila kosong atau tidak dikenal.
func slMapColor(_ raw: String) -> UIColor {
    var text = raw.hasPrefix("#") ? String(raw.dropFirst()) : raw
    if text.count == 3 { text = text.map { String(repeating: String($0), count: 2) }.joined() }
    guard text.count == 6, let value = UInt64(text, radix: 16) else { return UIColor(red: 29/255, green: 130/255, blue: 245/255, alpha: 1) }
    return UIColor(red: CGFloat((value >> 16) & 255) / 255, green: CGFloat((value >> 8) & 255) / 255, blue: CGFloat(value & 255) / 255, alpha: 1)
}

/// Penggambar MapKit yang sesuai jenis bidang atau garisnya.
func slPathRenderer(_ overlay: any MKOverlay) -> MKOverlayPathRenderer? {
    if let polygon = overlay as? MKPolygon { return MKPolygonRenderer(polygon: polygon) }
    if let polygons = overlay as? MKMultiPolygon { return MKMultiPolygonRenderer(multiPolygon: polygons) }
    if let line = overlay as? MKPolyline { return MKPolylineRenderer(polyline: line) }
    if let lines = overlay as? MKMultiPolyline { return MKMultiPolylineRenderer(multiPolyline: lines) }
    return nil
}

/// Peta dasar OpenStreetMap standar, sumber yang sama dengan Android (osmdroid TileSourceFactory.MAPNIK).
final class OsmBaseOverlay: MKTileOverlay {
    init() {
        super.init(urlTemplate: "https://tile.openstreetmap.org/{z}/{x}/{y}.png")
        canReplaceMapContent = true; maximumZ = 19; tileSize = CGSize(width: 256, height: 256)
    }
}

/// Setengah rentang minimum bingkai bidang (±500 m), sama dengan Android NativeGeometry.MIN_HALF_SPAN.
let slMinHalfSpan = 0.0045

/// Perluas bingkai bidang ke rentang minimum di sekitar pusatnya agar jalan sekitar terlihat.
func slMinimumFrame(_ rect: MKMapRect) -> MKMapRect {
    guard !rect.isNull else { return rect }
    let center = MKMapPoint(x: rect.midX, y: rect.midY).coordinate
    let a = MKMapPoint(CLLocationCoordinate2D(latitude: center.latitude + slMinHalfSpan, longitude: center.longitude - slMinHalfSpan))
    let b = MKMapPoint(CLLocationCoordinate2D(latitude: center.latitude - slMinHalfSpan, longitude: center.longitude + slMinHalfSpan))
    return rect.union(MKMapRect(x: min(a.x, b.x), y: min(a.y, b.y), width: abs(a.x - b.x), height: abs(a.y - b.y)))
}
