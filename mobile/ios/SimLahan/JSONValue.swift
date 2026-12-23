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
    var number: Double? {
        switch self {
        case .number(let v): return v
        case .whole(let v): return Double(v)
        case .string(let v): return Double(v)
        default: return nil
        }
    }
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
        // Halaman portal yang menolak (mis. batas percobaan) menjelaskan sebabnya di paragrafnya.
        let page = payload["paragraphs"].items.map(\.text).joined(separator: "\n")
        if !page.isEmpty { return page }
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

/// Nilai ringkasan: tanggal dd-MM-yyyy, waktu lokal dd-MM-yyyy HH:mm, angka bulat tanpa ".0".
func summaryValue(_ value: JSONValue) -> String {
    if value == .bool(true) { return "Ya" }
    if value == .bool(false) { return "Tidak" }
    let raw = value.text
    guard case .string = value else { return raw }
    if raw.range(of: #"^\d{4}-\d{2}-\d{2}$"#, options: .regularExpression) != nil {
        let parts = raw.split(separator: "-")
        return "\(parts[2])-\(parts[1])-\(parts[0])"
    }
    if raw.range(of: #"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}"#, options: .regularExpression) != nil {
        let output = DateFormatter(); output.dateFormat = "dd-MM-yyyy HH:mm"; output.locale = Locale(identifier: "en_US_POSIX")
        let withFraction = ISO8601DateFormatter(); withFraction.formatOptions = [.withInternetDateTime, .withFractionalSeconds]
        if let date = withFraction.date(from: raw) ?? ISO8601DateFormatter().date(from: raw) { return output.string(from: date) }
        let local = DateFormatter(); local.locale = Locale(identifier: "en_US_POSIX")
        for format in ["yyyy-MM-dd'T'HH:mm:ss.SSSSSS", "yyyy-MM-dd'T'HH:mm:ss", "yyyy-MM-dd'T'HH:mm"] {
            local.dateFormat = format
            if let date = local.date(from: raw) { return output.string(from: date) }
        }
    }
    return raw
}
