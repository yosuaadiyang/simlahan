import Foundation

/*
 * Isi layar peta kawasan (`screen.data` dari server). Label, warna, dan angka sudah jadi dari
 * server supaya Android dan iOS menampilkan hal yang sama; di sini hanya penyaringan dan jumlah.
 * Padanan Android: Kawasan.kt. Kontrak bersama: mobile/contracts/kawasan-screen.json.
 */

let kawasanPath = "/portal/kawasan/peta/"
/// Panel di samping peta mulai lebar 700, atau pada ponsel kecil yang direbahkan; sama dengan Android.
func kawasanIsWide(width: Double, lyingDown: Bool) -> Bool { width >= 700 || lyingDown && width >= 560 }
private let indonesian = Locale(identifier: "id_ID")

struct KawasanItem: Identifiable, Equatable {
    let key: String, label: String, color: String, count: Int, area: String
    var id: String { key }
}
struct KawasanMode: Identifiable, Equatable {
    let key: String, label: String, items: [KawasanItem]
    var id: String { key }
}
struct KawasanOption: Identifiable, Equatable {
    let key: String, label: String
    var id: String { key }
}
struct KawasanCapacity: Equatable { let label: String, value: String, percent: Double? }
struct KawasanLayer: Equatable { let name: String, url: String, visible: Bool }
struct KawasanOutline: Identifiable, Equatable {
    let key: String, label: String, visible: Bool, features: [JSONValue]
    var id: String { key }
}

struct KawasanLot: Identifiable {
    let code: String, name: String, area: String, areaM2: Double, rate: Double, estimate: String
    let badge: String, badgeColor: String, zone: String
    let longitude: Double?, latitude: Double?
    let shape: KawasanShape
    let rows: [(label: String, value: String)]
    let capacity: [KawasanCapacity]
    let request: String, detail: String, kml: String, contact: String, manage: String
    private let values: [String: String]
    private let search: String
    var id: String { code }

    init(_ json: JSONValue) {
        code = json["code"].text; name = json["name"].text; area = json["area"].text
        areaM2 = json["area_m2"].number ?? 0; rate = json["rate"].number ?? 0; estimate = json["estimate"].text
        badge = json["badge"]["label"].text; badgeColor = json["badge"]["color"].text; zone = json["zone"].text
        let center = json["center"].items
        longitude = center.count >= 2 ? center[0].number : nil
        latitude = center.count >= 2 ? center[1].number : nil
        shape = KawasanShape(json["geometry"])
        rows = json["rows"].items.compactMap { $0.items.count >= 2 ? ($0.items[0].text, $0.items[1].text) : nil }
        capacity = json["capacity"].items.map { KawasanCapacity(label: $0["label"].text, value: $0["value"].text, percent: $0["percent"].number) }
        let links = json["links"]
        request = links["request"].text; detail = links["detail"].text; kml = links["kml"].text
        contact = links["contact"].text; manage = links["manage"].text
        values = ["status": json["status"].text, "use": json["use"].text, "stage": json["stage"].text]
        search = ([code, name, badge] + rows.map(\.value)).joined(separator: " ").lowercased(with: indonesian)
    }

    func value(_ mode: String) -> String { values[mode] ?? "" }
    func matches(_ text: String) -> Bool {
        text.lowercased(with: indonesian).split(whereSeparator: \.isWhitespace).allSatisfy { search.contains($0) }
    }
}

final class KawasanData {
    let title: String, subtitle: String
    let modes: [KawasanMode], zones: [KawasanOption], lots: [KawasanLot]
    let outlines: [KawasanOutline], layers: [KawasanLayer], basemaps: [JSONValue]
    let multiRequest: String, multiKml: String, multiMax: Int

    init(_ json: JSONValue) {
        title = json["title"].text.isEmpty ? "Peta kawasan" : json["title"].text
        subtitle = json["subtitle"].text
        modes = json["modes"].items.map { mode in
            KawasanMode(key: mode["key"].text, label: mode["label"].text, items: mode["items"].items.map {
                KawasanItem(key: $0["key"].text, label: $0["label"].text, color: $0["color"].text, count: $0["count"].integer, area: $0["area"].text)
            })
        }
        zones = json["zones"].items.map { KawasanOption(key: $0["key"].text, label: $0["label"].text) }
        lots = json["lots"].items.map(KawasanLot.init)
        outlines = json["outlines"].items.map { KawasanOutline(key: $0["key"].text, label: $0["label"].text, visible: $0["visible"].flag, features: $0["features"]["features"].items) }
        layers = json["layers"].items.map { KawasanLayer(name: $0["name"].text, url: $0["url"].text, visible: $0["visible"].flag) }
        basemaps = json["basemaps"].items
        multiRequest = json["multi"]["request"].text; multiKml = json["multi"]["kml"].text
        multiMax = json["multi"]["max"] == .null ? 10 : json["multi"]["max"].integer
    }

    func lot(_ code: String?) -> KawasanLot? { lots.first { $0.code == code } }
    func mode(_ key: String) -> KawasanMode? { modes.first { $0.key == key } ?? modes.first }

    /// Warna lot menurut cara pewarnaan yang sedang dipakai.
    func color(_ lot: KawasanLot, _ mode: KawasanMode?) -> String {
        guard let mode else { return lot.badgeColor }
        return mode.items.first { $0.key == lot.value(mode.key) }?.color ?? lot.badgeColor
    }
    func filter(query: String, mode: KawasanMode?, keys: Set<String>, zone: String) -> [KawasanLot] {
        lots.filter { lot in
            (zone.isEmpty || lot.zone == zone) && (mode == nil || keys.isEmpty || keys.contains(lot.value(mode!.key))) && lot.matches(query)
        }
    }
}

/// Ringkasan beberapa lot yang dipilih bersama, mis. untuk satu LoI.
struct KawasanSelection {
    private let data: KawasanData
    private let requestable: [KawasanLot]
    let lots: [KawasanLot]
    init(_ data: KawasanData, codes: [String]) {
        self.data = data
        lots = codes.compactMap { data.lot($0) }
        requestable = lots.filter { !$0.request.isEmpty }
    }
    /// Lot yang ikut dipilih tetapi sedang tidak menerima LoI.
    var refused: [String] { data.multiRequest.isEmpty ? [] : lots.filter { $0.request.isEmpty }.map(\.code) }
    var requestCount: Int { requestable.count }
    var tooMany: Bool { requestable.count > data.multiMax }
    var summary: String { KawasanFormat.summary(lots) }
    var estimate: String {
        let total = lots.reduce(0) { $0 + $1.areaM2 * $1.rate }
        return total > 0 ? KawasanFormat.rupiah(total) : ""
    }
    var requestPath: String { data.multiRequest.isEmpty || requestable.isEmpty || tooMany ? "" : data.multiRequest + join(requestable) }
    var kmlPath: String { data.multiKml.isEmpty || lots.isEmpty ? "" : data.multiKml + join(lots) }
    private func join(_ items: [KawasanLot]) -> String {
        let plain = CharacterSet(charactersIn: "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-._")
        return items.map { $0.code.addingPercentEncoding(withAllowedCharacters: plain) ?? "" }.joined(separator: ",")
    }
}

/// Format angka sama dengan server: 120,24 ha dan Rp1.234.567.
enum KawasanFormat {
    static func number(_ value: Double, digits: Int, rounding: NumberFormatter.RoundingMode = .halfUp) -> String {
        let formatter = NumberFormatter()
        formatter.locale = indonesian; formatter.numberStyle = .decimal; formatter.roundingMode = rounding
        formatter.usesGroupingSeparator = true; formatter.groupingSeparator = "."; formatter.decimalSeparator = ","
        formatter.minimumFractionDigits = 0; formatter.maximumFractionDigits = digits
        return formatter.string(from: NSNumber(value: value)) ?? String(value)
    }
    static func hectares(_ squareMeters: Double) -> String { number(squareMeters / 10000, digits: 2, rounding: .halfEven) + " ha" }
    static func rupiah(_ value: Double) -> String { "Rp" + number(value, digits: 0) }
    static func summary(_ lots: [KawasanLot]) -> String { "\(lots.count) lot, " + hectares(lots.reduce(0) { $0 + $1.areaM2 }) }
}

struct KawasanPoint: Equatable { let longitude: Double, latitude: Double }

/// Bentuk lot atau garis zona sebagai deret koordinat dan uji titik di dalamnya.
struct KawasanShape {
    /// Bidang tertutup; garis (batas wilayah) digambar tanpa menutup ujungnya.
    let closed: Bool
    /// Poligon, lalu cincin, lalu titik; cincin pertama tepi luar, sisanya lubang.
    let polygons: [[[KawasanPoint]]]
    let west: Double, east: Double, south: Double, north: Double
    var isEmpty: Bool { polygons.isEmpty }

    init(_ geometry: JSONValue) {
        let type = geometry["type"].text, coordinates = geometry["coordinates"]
        closed = type.hasSuffix("Polygon")
        let parts: [JSONValue]
        switch type {
        case "Polygon", "MultiLineString": parts = [coordinates]
        case "LineString": parts = [.array([coordinates])]
        case "MultiPolygon": parts = coordinates.items
        default: parts = []
        }
        polygons = parts.map { rings in
            rings.items.map { ring in
                ring.items.compactMap { pair in
                    let values = pair.items
                    guard values.count >= 2, let x = values[0].number, let y = values[1].number else { return nil }
                    return KawasanPoint(longitude: x, latitude: y)
                }
            }.filter { $0.count >= 2 }
        }.filter { !$0.isEmpty }
        let points = polygons.joined().joined()
        west = points.map(\.longitude).min() ?? .infinity; east = points.map(\.longitude).max() ?? -.infinity
        south = points.map(\.latitude).min() ?? .infinity; north = points.map(\.latitude).max() ?? -.infinity
    }

    func contains(longitude: Double, latitude: Double) -> Bool {
        guard closed, (west...max(west, east)).contains(longitude), (south...max(south, north)).contains(latitude) else { return false }
        // Aturan genap-ganjil: titik di dalam lubang dihitung di luar.
        return polygons.contains { rings in rings.filter { Self.inside($0, longitude, latitude) }.count % 2 == 1 }
    }

    private static func inside(_ ring: [KawasanPoint], _ x: Double, _ y: Double) -> Bool {
        var result = false
        var previous = ring[ring.count - 1]
        for point in ring {
            if (point.latitude > y) != (previous.latitude > y),
               x < (previous.longitude - point.longitude) * (y - point.latitude) / (previous.latitude - point.latitude) + point.longitude { result.toggle() }
            previous = point
        }
        return result
    }
}
