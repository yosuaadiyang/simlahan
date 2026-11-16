import Foundation

enum NativeGeo {
    static func isGeometry(_ value: JSONValue) -> Bool {
        ["Point", "MultiPoint", "LineString", "MultiLineString", "Polygon", "MultiPolygon", "GeometryCollection", "Feature", "FeatureCollection"].contains(value["type"].text)
    }
    static func sequence(_ points: [[Double]], close: Bool) -> JSONValue {
        var result = points.map { JSONValue.array($0.map(JSONValue.number)) }
        if close && points.count >= 3 && points.first != points.last { result.append(result[0]) }
        return .array(result)
    }
    static func replaceRing(_ parts: [JSONValue], part: Int, ring: Int, coordinates: JSONValue) -> [JSONValue] {
        var result = parts.isEmpty ? [.array([])] : parts
        precondition(result.indices.contains(part) && (0...result[part].items.count).contains(ring))
        var rings = result[part].items
        if ring == rings.count { rings.append(coordinates) } else { rings[ring] = coordinates }
        result[part] = .array(rings)
        return result
    }
    static func distance(_ points: [[Double]]) -> Double {
        guard points.count > 1 else { return 0 }
        var total = 0.0
        for index in 1..<points.count {
            let a = points[index - 1], b = points[index]
            let lat1 = a[1] * .pi / 180, lat2 = b[1] * .pi / 180
            let h = pow(sin((lat2 - lat1) / 2), 2) + cos(lat1) * cos(lat2) * pow(sin((b[0] - a[0]) * .pi / 360), 2)
            total += 2 * 6371008.8 * asin(sqrt(min(1, max(0, h))))
        }
        return total
    }
    static func area(_ points: [[Double]]) -> Double {
        guard points.count >= 3 else { return 0 }
        var sum = 0.0
        for index in points.indices {
            let a = points[index], b = points[(index + 1) % points.count]
            var difference = (b[0] - a[0]) * .pi / 180
            if difference > .pi { difference -= 2 * .pi } else if difference < -.pi { difference += 2 * .pi }
            sum += difference * (2 + sin(a[1] * .pi / 180) + sin(b[1] * .pi / 180))
        }
        return abs(sum) * 6371008.8 * 6371008.8 / 2
    }
    static func polygonArea(_ parts: [JSONValue]) -> Double {
        parts.reduce(0) { total, part in
            let rings = part.items.map { ring in ring.items.map { pair in pair.items.map { Double($0.text) ?? 0 } } }
            guard let exterior = rings.first else { return total }
            return total + max(0, area(exterior) - rings.dropFirst().reduce(0) { $0 + area($1) })
        }
    }
    static func display(_ geometry: JSONValue, measuring: [[Double]], vertices: [[Double]] = [], position: [Double]? = nil) -> JSONValue {
        var features = geometry["type"].text == "FeatureCollection" ? geometry["features"].items
            : [geometry["type"].text == "Feature" ? geometry : .object(["type": .string("Feature"), "properties": .object([:]), "geometry": geometry])]
        if !measuring.isEmpty {
            let coordinates: JSONValue = measuring.count == 1 ? .array(measuring[0].map(JSONValue.number))
                : .array(measuring.map { .array($0.map(JSONValue.number)) })
            features.append(.object(["type": .string("Feature"),
                "properties": .object(["title": .string("Pengukuran jarak"), "color": .string("#f59e0b")]),
                "geometry": .object(["type": .string(measuring.count == 1 ? "Point" : "LineString"), "coordinates": coordinates])]))
        }
        for (index, point) in vertices.enumerated() {
            features.append(.object(["type": .string("Feature"),
                "properties": .object(["title": .string("Titik \(index + 1)"), "color": .string("#ef4444")]),
                "geometry": .object(["type": .string("Point"), "coordinates": .array(point.map(JSONValue.number))])]))
        }
        if let position {
            features.append(.object(["type": .string("Feature"),
                "properties": .object(["title": .string("Lokasi perangkat"), "color": .string("#2563eb"), "device": .bool(true)]),
                "geometry": .object(["type": .string("Point"), "coordinates": .array(position.map(JSONValue.number))])]))
        }
        return .object(["type": .string("FeatureCollection"), "features": .array(features)])
    }
}
