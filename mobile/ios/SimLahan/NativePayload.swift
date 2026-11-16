import Foundation

enum NativePayload {
    static func visible(_ field: JSONValue, values: [String: JSONValue]) -> Bool {
        let rule = field["visible_when"]
        return rule == .null || rule["values"].items.contains { $0.text == values[rule["field"].text]?.text }
    }
    static func normalize(_ value: JSONValue) -> JSONValue {
        if case .array(let rows) = value { return .array(rows.map(normalize)) }
        guard case .object(var data) = value else { return value }
        if let raw = data.removeValue(forKey: "_location") {
            let geo = raw.dictionary.isEmpty ? JSONValue.parse(raw.text) : raw
            let coordinates = geo["coordinates"].items
            if coordinates.count >= 2 { data["lng"] = coordinates[0]; data["lat"] = coordinates[1] }
        }
        return .object(data.mapValues(normalize))
    }
    private static func bounds(_ raw: JSONValue) -> JSONValue {
        let geometry = raw.dictionary.isEmpty ? JSONValue.parse(raw.text) : raw
        var pairs: [(Double, Double)] = []
        func scan(_ value: JSONValue, depth: Int) {
            guard depth <= 8 else { return }
            let rows = value.items
            if rows.count >= 2, let lng = Double(rows[0].text), let lat = Double(rows[1].text) { pairs.append((lng, lat)) }
            else { for row in rows { scan(row, depth: depth+1) } }
        }
        scan(geometry["coordinates"], depth: 0)
        guard !pairs.isEmpty else { return .array([]) }
        // operasi.satellite.parse_bbox accepts south, west, north, east.
        return .array([pairs.map { $0.1 }.min()!, pairs.map { $0.0 }.min()!, pairs.map { $0.1 }.max()!, pairs.map { $0.0 }.max()!].map(JSONValue.number))
    }
    static func build(fields: [JSONValue], values: [String: JSONValue], normalizeGeometry: Bool = true) -> JSONValue {
        var result: [String: JSONValue] = [:]
        for field in fields where visible(field, values: values) && field["type"].text != "file" {
            let name = field["name"].text, raw = values[field["name"].text] ?? .string("")
            switch field["encoding"].text {
            case "bbox": result[name] = bounds(raw)
            case "csv": result[name] = .string(raw.items.map(\.text).joined(separator: ","))
            case "stance_map":
                var map: [String: JSONValue] = [:]
                for row in raw.items where !row["warga"].text.isEmpty && !row["sikap"].text.isEmpty { map[row["warga"].text] = row["sikap"] }
                result[name] = .string(JSONValue.object(map).text)
            case "json": result[name] = .string(normalize(raw).text)
            default:
                if field["type"].text == "number" && raw.text.contains(",") && !raw.text.contains(".") { result[name] = .string(raw.text.replacingOccurrences(of: ",", with: ".")) }
                else { result[name] = raw }
            }
        }
        return normalizeGeometry ? normalize(.object(result)) : .object(result)
    }
}
