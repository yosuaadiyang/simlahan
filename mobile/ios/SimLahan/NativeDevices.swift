import SwiftUI
import UIKit
import MapKit
import CoreLocation

struct SharedDocument: Identifiable { let id = UUID(); let url: URL }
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
    let save: (JSONValue) -> Void
    @State private var type = "Point"
    @State private var points: [CLLocationCoordinate2D] = []
    @State private var parts: [JSONValue] = []
    @State private var activePart = 0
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
        var values = points.map(coordinate)
        if area && values.count >= 3 && values.first != values.last { values.append(values[0]) }
        return .array(values)
    }
    private func savedParts() -> [JSONValue] {
        var result = parts
        if result.isEmpty { result = [area ? .array([]) : ring] }
        if area {
            var rings = result[activePart].items
            if rings.isEmpty { rings = [ring] } else { rings[0] = ring }
            result[activePart] = .array(rings)
        } else if line { result[activePart] = ring }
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
        points = parsePoints(area ? selected.items.first ?? .array([]) : selected)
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
    var body: some View {
        NavigationStack {
            VStack(spacing: 12) {
                if !readOnly {
                    Text(area || line ? "Ketuk peta untuk menambahkan titik berurutan. Lubang bidang yang sudah ada tetap disimpan." : "Ketuk peta atau gunakan GPS.").font(.callout).padding(.horizontal)
                    if ["", "GEOMETRY"].contains(geometryType.uppercased()) {
                        Picker("Bentuk", selection: Binding(get: { type }, set: { type = $0; points = []; parts = [.array([])]; activePart = 0 })) {
                            ForEach(["Point", "LineString", "Polygon", "MultiPoint", "MultiLineString", "MultiPolygon"], id: \.self) { Text($0).tag($0) }
                        }
                    }
                    if multiple {
                        HStack {
                            Menu("Bagian \(activePart + 1) dari \(parts.count)") {
                                ForEach(parts.indices, id: \.self) { index in Button("Bagian \(index + 1)") { parts = savedParts(); activePart = index; loadPart() } }
                            }
                            Button("Tambah bagian") { parts = savedParts(); parts.append(.array([])); activePart = parts.count - 1; points = [] }
                            if parts.count > 1 { Button("Hapus bagian", role: .destructive) { parts.remove(at: activePart); activePart = 0; loadPart() } }
                        }.font(.caption)
                    }
                }
                NativeGeoCanvas(geometry: geometry, focus: focus, onTap: readOnly ? nil : add)
                if !readOnly {
                    HStack { Button("GPS saya", systemImage: "location") { location.locate() }; Spacer(); Button("Urungkan titik", systemImage: "arrow.uturn.backward") { if !points.isEmpty { points.removeLast() } }.disabled(points.isEmpty) }.padding(.horizontal)
                    Text(location.message).font(.caption)
                }
            }
            .navigationTitle(readOnly ? "Peta" : area ? "Batas bidang" : line ? "Jalur" : "Pilih lokasi").navigationBarTitleDisplayMode(.inline)
            .toolbar {
                ToolbarItem(placement: .cancellationAction) { Button("Tutup") { dismiss() } }
                if !readOnly { ToolbarItem(placement: .confirmationAction) { Button("Gunakan") { save(geometry) }.disabled(points.count < (area ? 3 : line ? 2 : 1)) } }
            }
            .task { load() }
            .onReceive(location.$position) { point in if let point, !readOnly { add(point); focus = point } }
        }
    }
}

struct NativeGeoCanvas: UIViewRepresentable {
    let geometry: JSONValue
    let focus: CLLocationCoordinate2D?
    let onTap: ((CLLocationCoordinate2D) -> Void)?
    func makeCoordinator() -> Coordinator { Coordinator(self) }
    func makeUIView(context: Context) -> MKMapView {
        let map = MKMapView(); map.delegate = context.coordinator
        map.setRegion(MKCoordinateRegion(center: CLLocationCoordinate2D(latitude: 0.87, longitude: 104.15), span: MKCoordinateSpan(latitudeDelta: 0.05, longitudeDelta: 0.05)), animated: false)
        map.showsCompass = true; map.showsScale = true
        map.addGestureRecognizer(UITapGestureRecognizer(target: context.coordinator, action: #selector(Coordinator.tap(_:))))
        return map
    }
    func updateUIView(_ map: MKMapView, context: Context) {
        context.coordinator.parent = self
        if context.coordinator.rendered != geometry {
            context.coordinator.rendered = geometry
            map.removeOverlays(map.overlays); map.removeAnnotations(map.annotations)
            if let objects = try? MKGeoJSONDecoder().decode(Data(geometry.text.utf8)) {
                for object in objects {
                    if let feature = object as? MKGeoJSONFeature {
                        let properties = feature.properties.flatMap { try? JSONDecoder().decode(JSONValue.self, from: $0) } ?? .null
                        for shape in feature.geometry { context.coordinator.add(shape, to: map, properties: properties) }
                    } else { context.coordinator.add(object, to: map, properties: .null) }
                }
                if !context.coordinator.fitted {
                    let bounds = map.overlays.reduce(MKMapRect.null) { $0.union($1.boundingMapRect) }
                    if !bounds.isNull { map.setVisibleMapRect(bounds, edgePadding: UIEdgeInsets(top: 30, left: 30, bottom: 30, right: 30), animated: false); context.coordinator.fitted = true }
                    else if let annotation = map.annotations.first { map.setRegion(MKCoordinateRegion(center: annotation.coordinate, span: MKCoordinateSpan(latitudeDelta: 0.02, longitudeDelta: 0.02)), animated: false); context.coordinator.fitted = true }
                }
            }
        }
        if let focus, context.coordinator.lastFocus?.latitude != focus.latitude || context.coordinator.lastFocus?.longitude != focus.longitude { context.coordinator.lastFocus = focus; map.setCenter(focus, animated: true) }
    }
    final class Coordinator: NSObject, MKMapViewDelegate {
        var parent: NativeGeoCanvas
        var rendered: JSONValue = .null
        var fitted = false
        var lastFocus: CLLocationCoordinate2D?
        init(_ parent: NativeGeoCanvas) { self.parent = parent }
        @objc func tap(_ recognizer: UITapGestureRecognizer) { guard let map = recognizer.view as? MKMapView else { return }; parent.onTap?(map.convert(recognizer.location(in: map), toCoordinateFrom: map)) }
        func add(_ object: MKGeoJSONObject, to map: MKMapView, properties: JSONValue) {
            if let overlay = object as? MKOverlay { map.addOverlay(overlay) }
            if let point = object as? MKPointAnnotation {
                point.title = ["name", "title", "number"].map { properties[$0].text }.first { !$0.isEmpty } ?? "Lokasi"
                point.subtitle = properties["description"].text; map.addAnnotation(point)
            }
        }
        func mapView(_ mapView: MKMapView, rendererFor overlay: MKOverlay) -> MKOverlayRenderer {
            let renderer: MKOverlayPathRenderer
            if let polygon = overlay as? MKPolygon { renderer = MKPolygonRenderer(polygon: polygon) }
            else if let polygons = overlay as? MKMultiPolygon { renderer = MKMultiPolygonRenderer(multiPolygon: polygons) }
            else if let line = overlay as? MKPolyline { renderer = MKPolylineRenderer(polyline: line) }
            else if let lines = overlay as? MKMultiPolyline { renderer = MKMultiPolylineRenderer(multiPolyline: lines) }
            else { return MKOverlayRenderer(overlay: overlay) }
            renderer.strokeColor = UIColor(red: 0.08, green: 0.35, blue: 0.27, alpha: 1); renderer.fillColor = renderer.strokeColor?.withAlphaComponent(0.2); renderer.lineWidth = 2
            return renderer
        }
    }
}
