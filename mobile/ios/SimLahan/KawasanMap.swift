import SwiftUI
import MapKit

/// Tujuan kamera; `request` naik setiap kali supaya lot yang sama bisa dituju lagi.
struct KawasanCamera: Equatable {
    enum Target: Equatable { case everything, lot(String), point(KawasanPoint) }
    var target = Target.everything
    var request = 0
}

/// Isi satu lapisan petugas (GeoJSON) yang sudah dimuat.
struct KawasanLayerContent { let url: String, geometry: JSONValue }

/// Peta MapKit dengan lot kawasan, garis zona, dan lapisan petugas. Padanan Android: KawasanMap.kt.
struct KawasanMapCanvas: UIViewRepresentable {
    let data: KawasanData
    let shown: [KawasanLot]
    let mode: KawasanMode?
    let selected: String?
    let picked: [String]
    let hiddenOutlines: Set<String>
    let basemap: JSONValue
    let layers: [KawasanLayerContent]
    let camera: KawasanCamera
    let showsDevice: Bool
    /// Tepi bawah peta yang tertutup sudut membulat panel.
    let covered: CGFloat
    let onTap: (String?) -> Void

    func makeCoordinator() -> Coordinator { Coordinator(self) }
    func makeUIView(context: Context) -> KawasanMKMapView {
        let map = KawasanMKMapView(); map.delegate = context.coordinator
        map.setRegion(MKCoordinateRegion(center: CLLocationCoordinate2D(latitude: 0.87, longitude: 104.15), span: MKCoordinateSpan(latitudeDelta: 0.2, longitudeDelta: 0.2)), animated: false)
        map.isRotateEnabled = false; map.isPitchEnabled = false; map.showsCompass = false
        map.pointOfInterestFilter = .excludingAll
        // Ubin satelit dan OSM tersedia sampai zoom 19; sama dengan peta lain di aplikasi.
        map.cameraZoomRange = MKMapView.CameraZoomRange(minCenterCoordinateDistance: 250)
        map.accessibilityIdentifier = "kawasan.map"
        map.onLayout = { [weak coordinator = context.coordinator, weak map] in if let map { coordinator?.settle(map) } }
        let tap = UITapGestureRecognizer(target: context.coordinator, action: #selector(Coordinator.tap(_:)))
        let zoom = UITapGestureRecognizer(target: nil, action: nil)
        zoom.numberOfTapsRequired = 2; zoom.cancelsTouchesInView = false; zoom.delegate = context.coordinator
        tap.cancelsTouchesInView = false; tap.delegate = context.coordinator
        tap.require(toFail: zoom) // ketuk dua kali untuk memperbesar tidak memilih lot
        map.addGestureRecognizer(zoom); map.addGestureRecognizer(tap)
        return map
    }
    func updateUIView(_ map: KawasanMKMapView, context: Context) {
        context.coordinator.parent = self
        context.coordinator.update(map)
    }

    @MainActor final class Coordinator: NSObject, MKMapViewDelegate, UIGestureRecognizerDelegate {
        struct Style { var stroke: UIColor, width: CGFloat, fill: UIColor?, dashed = false }
        var parent: KawasanMapCanvas
        private var styles: [ObjectIdentifier: Style] = [:]
        private var pins: [ObjectIdentifier: UIColor] = [:]
        private var groups: [String: [any MKOverlay]] = [:]
        private var signatures: [String: AnyHashable] = [:]
        private var annotations: [String: KawasanAnnotation] = [:]
        private var pinned: [MKAnnotation] = []
        private var framed = 0
        private var scale = 0.0
        init(_ parent: KawasanMapCanvas) { self.parent = parent }

        /// Jalankan `build` hanya bila isi kelompok lapisan berubah.
        private func refresh(_ group: String, on map: MKMapView, when signature: AnyHashable, build: () -> [(any MKOverlay, Style)]) {
            guard signatures[group] != signature else { return }
            signatures[group] = signature
            for overlay in groups[group] ?? [] { styles[ObjectIdentifier(overlay as AnyObject)] = nil; map.removeOverlay(overlay) }
            let built = build()
            for (overlay, style) in built { styles[ObjectIdentifier(overlay as AnyObject)] = style }
            groups[group] = built.map(\.0)
        }
        func update(_ map: KawasanMKMapView) {
            let view = parent, source = AnyHashable(ObjectIdentifier(view.data))
            if signatures["dasar"] != AnyHashable(view.basemap.text) {
                signatures["dasar"] = AnyHashable(view.basemap.text)
                map.removeOverlays(map.overlays.filter { $0 is MKTileOverlay })
                let served = NativeTiles.url(view.basemap, z: 0, x: 0, y: 0) != nil
                map.insertOverlay(served ? NativeTileOverlay(spec: view.basemap, side: 0, base: true) : OsmBaseOverlay(), at: 0, level: .aboveRoads)
            }
            refresh("garis", on: map, when: [source, AnyHashable(view.hiddenOutlines)] as [AnyHashable]) {
                view.data.outlines.filter { $0.visible != view.hiddenOutlines.contains($0.key) }.flatMap { outline in
                    outline.features.map { feature in
                        let rings = KawasanShape(feature["geometry"]).polygons.flatMap { $0 }
                        return (MKMultiPolyline(rings.map(Self.line)), Style(stroke: slMapColor(feature["properties"]["color"].text), width: 2, fill: nil, dashed: true))
                    }
                }
            }
            refresh("lapisan", on: map, when: AnyHashable(view.layers.map(\.url))) { layerOverlays(map) }
            let colors = Dictionary(view.shown.map { ($0.code, view.data.color($0, view.mode)) }, uniquingKeysWith: { first, _ in first })
            let picked = Set(view.picked)
            refresh("lot", on: map, when: [source, AnyHashable(colors), AnyHashable(picked)] as [AnyHashable]) {
                // Satu lapisan per warna supaya ratusan lot tetap ringan.
                Dictionary(grouping: view.shown) { Look(color: colors[$0.code] ?? "", picked: picked.contains($0.code)) }
                    .sorted { $0.key.color < $1.key.color }
                    .map { look, lots in
                        let tint = slMapColor(look.color)
                        return (Self.area(lots), Style(stroke: tint, width: 2, fill: tint.withAlphaComponent(look.picked ? 0.78 : 0.47)))
                    }
            }
            let chosen = view.shown.filter { $0.code == view.selected || picked.contains($0.code) }
            refresh("sorot", on: map, when: [source, AnyHashable(chosen.map(\.code))] as [AnyHashable]) {
                chosen.isEmpty ? [] : [(Self.area(chosen), Style(stroke: .white, width: 6, fill: nil)), (Self.area(chosen), Style(stroke: KawasanLotView.highlight, width: 3.5, fill: nil))]
            }
            // Urutan gambar: garis zona, lapisan petugas, lot, lalu sorotan.
            let ordered = ["garis", "lapisan", "lot", "sorot"].flatMap { groups[$0] ?? [] }
            let current = map.overlays(in: .aboveLabels)
            let kept = zip(ordered, current).prefix { $0 === $1 }.count
            if current.count > kept { map.removeOverlays(Array(current.dropFirst(kept))) }
            if ordered.count > kept { map.addOverlays(Array(ordered.dropFirst(kept)), level: .aboveLabels) }
            updateLots(map, colors: colors, picked: picked)
            if map.showsUserLocation != view.showsDevice { map.showsUserLocation = view.showsDevice }
            map.layoutMargins = UIEdgeInsets(top: 56, left: 8, bottom: view.covered + 2, right: 8)
            settle(map)
        }
        private struct Look: Hashable { let color: String, picked: Bool }

        private static func line(_ ring: [KawasanPoint]) -> MKPolyline {
            let points = ring.map { CLLocationCoordinate2D(latitude: $0.latitude, longitude: $0.longitude) }
            return MKPolyline(coordinates: points, count: points.count)
        }
        private static func area(_ lots: [KawasanLot]) -> MKMultiPolygon {
            MKMultiPolygon(lots.flatMap { $0.shape.closed ? $0.shape.polygons : [] }.map { rings in
                let parts = rings.map { ring in ring.map { CLLocationCoordinate2D(latitude: $0.latitude, longitude: $0.longitude) } }
                let holes = parts.dropFirst().map { MKPolygon(coordinates: $0, count: $0.count) }
                return MKPolygon(coordinates: parts[0], count: parts[0].count, interiorPolygons: holes)
            })
        }
        /// Lapisan GeoJSON petugas: bidang dan garis sebagai lapisan, titik sebagai penanda.
        private func layerOverlays(_ map: MKMapView) -> [(any MKOverlay, Style)] {
            map.removeAnnotations(pinned); pinned = []; pins = [:]
            var result: [(any MKOverlay, Style)] = []
            for layer in parent.layers {
                for case let feature as MKGeoJSONFeature in NativeGeoCanvas.decodedGeometry(layer.geometry) {
                    let properties = feature.properties.flatMap { try? JSONDecoder().decode(JSONValue.self, from: $0) } ?? .null
                    let tint = slMapColor(properties["color"].text)
                    for shape in feature.geometry {
                        if let overlay = shape as? any MKOverlay { result.append((overlay, Style(stroke: tint, width: 2, fill: properties["outline"].flag ? nil : tint.withAlphaComponent(0.2)))) }
                        else if let point = shape as? MKPointAnnotation {
                            point.title = ["name", "title", "number"].map { properties[$0].text }.first { !$0.isEmpty } ?? "Lokasi"
                            pins[ObjectIdentifier(point)] = tint; pinned.append(point)
                        }
                    }
                }
            }
            map.addAnnotations(pinned)
            return result
        }
        private func updateLots(_ map: MKMapView, colors: [String: String], picked: Set<String>) {
            let wanted = Set(parent.shown.map(\.code))
            let source = AnyHashable(ObjectIdentifier(parent.data))
            let stale = signatures["titik"] != source
            signatures["titik"] = source
            let removed = annotations.filter { stale || !wanted.contains($0.key) }
            map.removeAnnotations(Array(removed.values)); removed.keys.forEach { annotations[$0] = nil }
            var added: [KawasanAnnotation] = []
            for lot in parent.shown {
                guard let latitude = lot.latitude, let longitude = lot.longitude else { continue }
                let look = KawasanAnnotation.Look(color: colors[lot.code] ?? "", chosen: lot.code == parent.selected || picked.contains(lot.code))
                if let annotation = annotations[lot.code] {
                    guard annotation.look != look else { continue }
                    annotation.look = look
                    (map.view(for: annotation) as? KawasanLotView)?.apply(scale: scale)
                } else {
                    let annotation = KawasanAnnotation(lot, coordinate: CLLocationCoordinate2D(latitude: latitude, longitude: longitude), look: look)
                    annotations[lot.code] = annotation; added.append(annotation)
                }
            }
            map.addAnnotations(added)
        }

        // MARK: Kamera
        /// Dipanggil setiap tata letak selesai: MapKit hanya bisa membingkai bidang bila ukuran petanya sudah pasti.
        func settle(_ map: MKMapView) {
            guard map.bounds.width > 0, map.bounds.height > 0 else { return }
            let camera = parent.camera
            if framed != camera.request {
                let animated = framed > 0 && !UIAccessibility.isReduceMotionEnabled
                framed = camera.request
                frame(map, camera.target, animated: animated)
            }
            rescale(map)
        }
        private func frame(_ map: MKMapView, _ target: KawasanCamera.Target, animated: Bool) {
            let shapes: [KawasanShape]
            switch target {
            case .point(let point):
                map.setRegion(MKCoordinateRegion(center: CLLocationCoordinate2D(latitude: point.latitude, longitude: point.longitude), latitudinalMeters: 2000, longitudinalMeters: 2000), animated: animated)
                return
            case .lot(let code): shapes = (parent.data.lot(code).map { [$0] } ?? parent.data.lots).map(\.shape)
            case .everything: shapes = parent.data.lots.map(\.shape)
            }
            let bounds = slMinimumFrame(shapes.filter { !$0.isEmpty }.reduce(MKMapRect.null) { $0.union(KawasanAnnotation.rect($1)) })
            guard !bounds.isNull else { return }
            map.setVisibleMapRect(bounds, edgePadding: UIEdgeInsets(top: 72, left: 40, bottom: parent.covered + 40, right: 40), animated: animated)
        }

        // MARK: Kode lot dan titik
        private func rescale(_ map: MKMapView) {
            guard map.visibleMapRect.width > 0 else { return }
            let current = Double(map.bounds.width) / map.visibleMapRect.width
            guard abs(current - scale) > scale * 0.01 else { return }
            scale = current
            for annotation in annotations.values { (map.view(for: annotation) as? KawasanLotView)?.apply(scale: scale) }
        }
        func mapViewDidChangeVisibleRegion(_ mapView: MKMapView) { rescale(mapView) }
        func mapView(_ mapView: MKMapView, viewFor annotation: MKAnnotation) -> MKAnnotationView? {
            if annotation is MKUserLocation { return nil }
            if let lot = annotation as? KawasanAnnotation {
                let view = (mapView.dequeueReusableAnnotationView(withIdentifier: "lot") as? KawasanLotView) ?? KawasanLotView(annotation: lot, reuseIdentifier: "lot")
                view.annotation = lot; view.activate = { [weak self, weak mapView] in if let mapView { self?.choose(lot.lot.code, on: mapView) } }
                view.apply(scale: scale)
                return view
            }
            let view = (mapView.dequeueReusableAnnotationView(withIdentifier: "lapisan") as? MKMarkerAnnotationView) ?? MKMarkerAnnotationView(annotation: annotation, reuseIdentifier: "lapisan")
            view.annotation = annotation; view.canShowCallout = true; view.clusteringIdentifier = "lapisan"
            view.markerTintColor = pins[ObjectIdentifier(annotation as AnyObject)] ?? slMapColor("")
            return view
        }
        func mapView(_ mapView: MKMapView, rendererFor overlay: any MKOverlay) -> MKOverlayRenderer {
            if let tile = overlay as? MKTileOverlay { return MKTileOverlayRenderer(tileOverlay: tile) }
            guard let renderer = slPathRenderer(overlay), let style = styles[ObjectIdentifier(overlay as AnyObject)] else { return MKOverlayRenderer(overlay: overlay) }
            renderer.strokeColor = style.stroke; renderer.lineWidth = style.width; renderer.fillColor = style.fill ?? .clear; renderer.lineJoin = .round
            if style.dashed { renderer.lineDashPattern = [8, 5] }
            return renderer
        }

        // MARK: Ketukan
        /// Panel rincian memendekkan peta; lot yang baru diketuk digeser ke tengah bila ikut tertutup.
        private func choose(_ code: String?, on map: MKMapView) {
            parent.onTap(code)
            guard let lot = parent.data.lot(code), let latitude = lot.latitude, let longitude = lot.longitude else { return }
            DispatchQueue.main.asyncAfter(deadline: .now() + 0.4) { [weak self, weak map] in
                guard let self, let map, self.parent.selected == code else { return }
                let center = CLLocationCoordinate2D(latitude: latitude, longitude: longitude)
                if !map.bounds.insetBy(dx: 24, dy: 56).contains(map.convert(center, toPointTo: map)) { map.setCenter(center, animated: !UIAccessibility.isReduceMotionEnabled) }
            }
        }
        @objc func tap(_ recognizer: UITapGestureRecognizer) {
            guard let map = recognizer.view as? MKMapView else { return }
            let position = recognizer.location(in: map)
            let coordinate = map.convert(position, toCoordinateFrom: map)
            choose(hit(coordinate) ?? nearest(position, map), on: map)
        }
        /// Lot di titik ini; bila bertumpuk, yang paling kecil.
        private func hit(_ point: CLLocationCoordinate2D) -> String? {
            parent.shown.filter { $0.shape.contains(longitude: point.longitude, latitude: point.latitude) }.min { $0.areaM2 < $1.areaM2 }?.code
        }
        /// Jari lebih besar daripada lot saat peta diperkecil: ambil titik tengah lot terdekat dalam 24 pt.
        private func nearest(_ position: CGPoint, _ map: MKMapView) -> String? {
            var best: (code: String, distance: CGFloat)?
            for annotation in annotations.values {
                let point = map.convert(annotation.coordinate, toPointTo: map)
                let distance = hypot(point.x - position.x, point.y - position.y)
                if distance <= 24, distance < best?.distance ?? .infinity { best = (annotation.lot.code, distance) }
            }
            return best?.code
        }
        func gestureRecognizer(_ gestureRecognizer: UIGestureRecognizer, shouldRecognizeSimultaneouslyWith otherGestureRecognizer: UIGestureRecognizer) -> Bool { true }
    }
}

/// MKMapView yang memberi tahu saat tata letaknya selesai.
final class KawasanMKMapView: MKMapView {
    var onLayout: (() -> Void)?
    override func layoutSubviews() { super.layoutSubviews(); onLayout?() }
}

final class KawasanAnnotation: NSObject, MKAnnotation {
    struct Look: Equatable { let color: String, chosen: Bool }
    let lot: KawasanLot
    let coordinate: CLLocationCoordinate2D
    let bounds: MKMapRect
    var look: Look
    init(_ lot: KawasanLot, coordinate: CLLocationCoordinate2D, look: Look) {
        self.lot = lot; self.coordinate = coordinate; self.look = look; bounds = Self.rect(lot.shape)
    }
    static func rect(_ shape: KawasanShape) -> MKMapRect {
        guard !shape.isEmpty else { return .null }
        let a = MKMapPoint(CLLocationCoordinate2D(latitude: shape.north, longitude: shape.west))
        let b = MKMapPoint(CLLocationCoordinate2D(latitude: shape.south, longitude: shape.east))
        return MKMapRect(x: a.x, y: a.y, width: b.x - a.x, height: b.y - a.y)
    }
}

/// Kode lot bila muat di dalam bidangnya, atau titik berwarna bila bidangnya terlalu kecil di layar.
final class KawasanLotView: MKAnnotationView {
    static let highlight = UIColor(red: 245/255, green: 183/255, blue: 0, alpha: 1)
    var activate: () -> Void = {}
    private let label = UILabel()
    private let ring = UIView()
    private let dot = UIView()
    override init(annotation: MKAnnotation?, reuseIdentifier: String?) {
        super.init(annotation: annotation, reuseIdentifier: reuseIdentifier)
        bounds = CGRect(x: 0, y: 0, width: 28, height: 28)
        // Ketukan ditangani peta (bidang lot lebih luas daripada kodenya).
        isEnabled = false; canShowCallout = false; displayPriority = .required; collisionMode = .none
        label.font = .systemFont(ofSize: 12, weight: .bold); label.textColor = .white; label.textAlignment = .center
        label.layer.shadowColor = UIColor(red: 15/255, green: 43/255, blue: 70/255, alpha: 1).cgColor
        label.layer.shadowRadius = 2; label.layer.shadowOpacity = 1; label.layer.shadowOffset = .zero
        label.isAccessibilityElement = false
        for view in [ring, dot] { view.isUserInteractionEnabled = false; addSubview(view) }
        addSubview(label)
        isAccessibilityElement = true; accessibilityTraits = .button
    }
    @available(*, unavailable) required init?(coder: NSCoder) { fatalError("init(coder:) tidak dipakai") }
    override func accessibilityActivate() -> Bool { activate(); return true }

    /// `scale` = poin layar per satuan peta.
    func apply(scale: Double) {
        guard let annotation = annotation as? KawasanAnnotation else { return }
        let lot = annotation.lot, look = annotation.look
        accessibilityLabel = [lot.code, lot.badge, lot.area].filter { !$0.isEmpty }.joined(separator: ", ")
        accessibilityTraits = look.chosen ? [.button, .selected] : .button
        let area = annotation.bounds
        let width = area.isNull ? 0 : area.width * scale, height = area.isNull ? 0 : area.height * scale
        let tiny = max(width, height) < 10
        ring.isHidden = !tiny; dot.isHidden = !tiny
        if tiny {
            place(ring, size: look.chosen ? 22 : 16, color: look.chosen ? Self.highlight : .white)
            place(dot, size: 12, color: slMapColor(look.color))
            label.isHidden = true
            return
        }
        if label.text != lot.code { label.text = lot.code; label.sizeToFit(); label.center = CGPoint(x: bounds.midX, y: bounds.midY) }
        label.isHidden = Double(label.bounds.width) > width * 0.92 || height < 16
    }
    private func place(_ view: UIView, size: CGFloat, color: UIColor) {
        view.bounds = CGRect(x: 0, y: 0, width: size, height: size); view.center = CGPoint(x: bounds.midX, y: bounds.midY)
        view.layer.cornerRadius = size / 2; view.backgroundColor = color
    }
}
