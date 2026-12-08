import Foundation

enum JSONValue: Codable, Equatable, Sendable {
    case object([String: JSONValue]), array([JSONValue]), string(String), number(Double), whole(Int64), bool(Bool), null
    init(from decoder: Decoder) throws {
        let c = try decoder.singleValueContainer()
        if c.decodeNil() { self = .null }
        else if let v = try? c.decode(Bool.self) { self = .bool(v) }
        else if let v = try? c.decode(Int64.self) { self = .whole(v) }
        else if let v = try? c.decode(Double.self) { self = .number(v) }
        else if let v = try? c.decode(String.self) { self = .string(v) }
        else if let v = try? c.decode([JSONValue].self) { self = .array(v) }
        else { self = .object(try c.decode([String: JSONValue].self)) }
    }
    func encode(to encoder: Encoder) throws {
        var c = encoder.singleValueContainer()
        switch self {
        case .object(let v): try c.encode(v)
        case .array(let v): try c.encode(v)
        case .string(let v): try c.encode(v)
        case .number(let v): try c.encode(v)
        case .whole(let v): try c.encode(v)
        case .bool(let v): try c.encode(v)
        case .null: try c.encodeNil()
        }
    }
    subscript(_ key: String) -> JSONValue { if case .object(let v) = self { return v[key] ?? .null }; return .null }
    var items: [JSONValue] { if case .array(let v) = self { return v }; return [] }
    var dictionary: [String: JSONValue] { if case .object(let v) = self { return v }; return [:] }
    var text: String {
        switch self {
        case .string(let v): return v
        case .number(let v): return v.rounded() == v ? String(format: "%.0f", v) : String(v)
        case .whole(let v): return String(v)
        case .bool(let v): return v ? "true" : "false"
        case .null: return ""
        default: return (try? String(data: JSONEncoder().encode(self), encoding: .utf8)) ?? ""
        }
    }
    var flag: Bool { if case .bool(let v) = self { return v }; return text == "true" || text == "on" }
    var integer: Int { Int(text) ?? 0 }
    static func parse(_ string: String) -> JSONValue { (try? JSONDecoder().decode(JSONValue.self, from: Data(string.utf8))) ?? .null }
}

struct Resource: Identifiable, Hashable {
    let key: String, label: String, module: String, canAdd: Bool
    var id: String { key }
    init(_ json: JSONValue) { key = json["key"].text; label = json["label"].text; module = json["module"].text; canAdd = json["can_add"].flag }
}
struct RecordRoute: Hashable { let resource: Resource; let id: String? }
struct NativeField: Identifiable {
    var raw: JSONValue
    var id: String { raw["name"].text }
    /// Label isian; wajib diisi diakhiri " *" (SlFieldLabel mewarnainya merah).
    var label: String { title + (raw["required"].flag ? " *" : "") }
    /// Label tanpa tanda wajib, untuk judul layar dan tombol.
    var title: String { raw["label"].text }
    var kind: String { raw["type"].text }
}

struct APIError: Error, LocalizedError {
    let status: Int, payload: JSONValue
    var errorDescription: String? {
        let message = payload["detail"].text.isEmpty ? payload["error"].text : payload["detail"].text
        if !message.isEmpty { return message }
        return status == 404 ? "API mobile belum tersedia di server. Pasang pembaruan backend terlebih dahulu." : "Permintaan gagal (\(status))."
    }
}

enum ServerAddress {
    static func normalize(_ input: String) throws -> String {
        let raw = input.trimmingCharacters(in: .whitespacesAndNewlines)
        guard var c = URLComponents(string: raw.contains("://") ? raw : "https://" + raw), c.host != nil,
              c.user == nil, c.password == nil, c.query == nil, c.fragment == nil,
              c.path.isEmpty || c.path == "/" else { throw URLError(.badURL) }
        #if DEBUG
        let development = c.scheme == "http" && ["localhost", "127.0.0.1"].contains(c.host ?? "")
        #else
        let development = false
        #endif
        guard c.scheme?.lowercased() == "https" || development else { throw URLError(.secureConnectionFailed) }
        c.path = ""
        guard let url = c.url else { throw URLError(.badURL) }
        return url.absoluteString
    }
}
