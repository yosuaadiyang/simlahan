#if DEBUG
import Foundation

/// Mode contoh khusus build Debug untuk uji UI dan gambar layar: argumen peluncuran `-sl-ui-fixture` memuat data fiktif
/// dari kontrak bersama di mobile/contracts tanpa jaringan, `-sl-dark` memaksa mode gelap. Foldernya ditunjuk lewat
/// variabel lingkungan SIMLAHAN_CONTRACTS_DIR. Tidak ikut ke build rilis.
enum SlFixture {
    static let enabled = ProcessInfo.processInfo.arguments.contains("-sl-ui-fixture")
    static let dark = ProcessInfo.processInfo.arguments.contains("-sl-dark")
    static let server = "https://contoh.simlahan.invalid"
    static func configuration() -> URLSessionConfiguration {
        let configuration = URLSessionConfiguration.ephemeral
        configuration.protocolClasses = [SlFixtureProtocol.self]
        return configuration
    }

    private static func contract(_ name: String) -> JSONValue {
        guard let folder = ProcessInfo.processInfo.environment["SIMLAHAN_CONTRACTS_DIR"],
              let data = try? Data(contentsOf: URL(fileURLWithPath: folder).appendingPathComponent(name)) else { return .null }
        return (try? JSONDecoder().decode(JSONValue.self, from: data)) ?? .null
    }
    /// Jawaban server sungguhan dari basis data contoh; dipakai juga oleh tes server dan Android.
    private static let screens = contract("app-screens.json")

    /// Jawaban fiktif per alamat API mobile.
    static func body(for url: URL, method: String) -> JSONValue {
        // URLComponents.path mempertahankan garis miring akhir (URL.path membuangnya).
        let components = URLComponents(url: url, resolvingAgainstBaseURL: false)
        let path = (components?.path ?? "").replacingOccurrences(of: "/v1/mobile/", with: "")
        let target = components?.queryItems?.first { $0.name == "path" }?.value ?? ""
        if method != "GET" {
            if target.hasPrefix("/portal/investasi/ajukan/") { return sent }
            var answer: [String: JSONValue] = ["detail": .string("Data contoh tersimpan.")]
            if path.hasPrefix("resources/") { answer["id"] = screens["record"]["id"] }
            return .object(answer)
        }
        switch path {
        case "catalog/": return screens["catalog"]
        case "home/": return screens["home"]
        case "command/": return screens["command"]
        default: break
        }
        if path.hasPrefix("rpc/") { return command(target) }
        if path.hasPrefix("workflow/") { return page(target) }
        if path.hasSuffix("/new/") { return blank }
        if path.hasPrefix("resources/") { return path.split(separator: "/").count >= 3 ? screens["record"] : screens["records"] }
        return .object([:])
    }

    /// Formulir data baru: isian rincian contoh yang dikosongkan.
    private static var blank: JSONValue {
        let fields = screens["record"]["fields"].items.map { JSONValue.object($0.dictionary.merging(["value": .string("")]) { _, new in new }) }
        return .object(["title": .string(""), "can_save": .bool(true), "can_delete": .bool(false), "fields": .array(fields)])
    }

    private static func command(_ target: String) -> JSONValue {
        if target.hasSuffix("/chat/") { return chat }
        if target.contains("/tugas/") { return target.hasSuffix("/tugas/") ? screens["tasks"] : screens["task"] }
        if target.contains("/lapisan/") { return .object(["type": .string("FeatureCollection"), "features": .array([])]) }
        return screens["region"]
    }

    private static func page(_ target: String) -> JSONValue {
        for (path, key) in [("/portal/kawasan/peta/", "public"), ("/admin/kawasan/peta/", "staff")] where target.hasPrefix(path) {
            if target.contains("isi=layar") { return .object(["data": contract("kawasan-screen.json")[key]]) }
            return .object(["title": .string("Peta kawasan"), "screen": .object(["name": .string("kawasan-map"), "data": .string(path + "?isi=layar"), "focus": .string("")])])
        }
        if target.hasPrefix("/portal/investasi/ajukan/") { return contract("loi-form.json") }
        return target.hasPrefix("/portal/investasi/") ? screens["request"] : screens["application"]
    }

    private static let sent = JSONValue.parse(#"{"title": "Permintaan terkirim", "paragraphs": ["Nomor permohonan INV-CONTOH-0001. Data contoh fiktif."]}"#)

    private static let chat = JSONValue.parse(#"""
    {"results": [
      {"id": "1", "sender": "Koordinator Contoh", "body": "Selamat pagi, tim. Patroli batas persil dimulai pukul 08.00.", "at": "08.01", "mine": false},
      {"id": "2", "sender": "Saya", "body": "Siap, menuju titik kumpul.", "at": "08.03", "mine": true},
      {"id": "3", "sender": "Petugas Contoh", "body": "Saya bawa GPS dan formulir lapangan.", "at": "08.05", "mine": false}
    ]}
    """#)
}

/// Pengganti jaringan pada mode contoh.
final class SlFixtureProtocol: URLProtocol {
    override class func canInit(with request: URLRequest) -> Bool { true }
    override class func canonicalRequest(for request: URLRequest) -> URLRequest { request }
    override func startLoading() {
        guard let url = request.url else { client?.urlProtocol(self, didFailWithError: URLError(.badURL)); return }
        let data = Data(SlFixture.body(for: url, method: request.httpMethod ?? "GET").text.utf8)
        let response = HTTPURLResponse(url: url, statusCode: 200, httpVersion: "HTTP/1.1", headerFields: ["Content-Type": "application/json"])!
        client?.urlProtocol(self, didReceive: response, cacheStoragePolicy: .notAllowed)
        client?.urlProtocol(self, didLoad: data)
        client?.urlProtocolDidFinishLoading(self)
    }
    override func stopLoading() {}
}
#endif
