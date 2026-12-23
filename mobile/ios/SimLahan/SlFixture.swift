#if DEBUG
import Foundation

/// Mode contoh khusus build Debug untuk uji UI dan gambar layar CI: argumen peluncuran
/// `-sl-ui-fixture` memuat data fiktif lokal tanpa jaringan, `-sl-dark` memaksa mode gelap.
/// Tidak ikut ke build rilis.
enum SlFixture {
    static let enabled = ProcessInfo.processInfo.arguments.contains("-sl-ui-fixture")
    static let dark = ProcessInfo.processInfo.arguments.contains("-sl-dark")
    static let server = "https://contoh.simlahan.invalid"
    static func configuration() -> URLSessionConfiguration {
        let configuration = URLSessionConfiguration.ephemeral
        configuration.protocolClasses = [SlFixtureProtocol.self]
        return configuration
    }

    /// Jawaban JSON fiktif per alamat API mobile.
    static func body(for url: URL, method: String) -> String {
        // URLComponents.path mempertahankan garis miring akhir (URL.path membuangnya).
        let components = URLComponents(url: url, resolvingAgainstBaseURL: false)
        let path = (components?.path ?? "").replacingOccurrences(of: "/v1/mobile/", with: "")
        let target = components?.queryItems?.first { $0.name == "path" }?.value ?? ""
        if method != "GET" { return target.hasPrefix("/portal/investasi/ajukan/") ? sent : #"{"detail": "Data contoh tersimpan."}"# }
        if path == "catalog/" { return catalog }
        if path == "command/" { return command }
        if path.hasPrefix("rpc/") { return target.contains("chat") ? chat : tasks }
        if path.hasPrefix("workflow/") { return page(target) }
        if path.hasPrefix("resources/") {
            if path.hasSuffix("/new/") { return record(new: true) }
            return path.split(separator: "/").count >= 3 ? record(new: false) : list
        }
        return "{}"
    }

    /// Peta kawasan dan LoI memakai kontrak bersama di mobile/contracts; uji UI menunjuk foldernya lewat variabel lingkungan.
    private static func contract(_ name: String) -> JSONValue {
        guard let folder = ProcessInfo.processInfo.environment["SIMLAHAN_CONTRACTS_DIR"],
              let data = try? Data(contentsOf: URL(fileURLWithPath: folder).appendingPathComponent(name)) else { return .null }
        return (try? JSONDecoder().decode(JSONValue.self, from: data)) ?? .null
    }
    private static func page(_ target: String) -> String {
        for (path, key) in [("/portal/kawasan/peta/", "public"), ("/admin/kawasan/peta/", "staff")] where target.hasPrefix(path) {
            if target.contains("isi=layar") { return JSONValue.object(["data": contract("kawasan-screen.json")[key]]).text }
            return #"{"title": "Peta kawasan", "paragraphs": [], "links": [], "forms": [], "screen": {"name": "kawasan-map", "data": "\#(path)?isi=layar", "focus": ""}}"#
        }
        return target.hasPrefix("/portal/investasi/ajukan/") ? contract("loi-form.json").text : workflow
    }

    private static let sent = #"""
    {"title": "Permintaan terkirim", "paragraphs": ["Nomor permohonan INV-CONTOH-0001. Data contoh fiktif."], "links": [], "forms": []}
    """#

    private static let catalog = #"""
    {"user": {"id": "1", "name": "Contoh Petugas Aset", "roles": ["Petugas Aset Lahan"]},
     "has_command": true,
     "workspaces": [{"label": "Panduan layanan publik", "path": "/portal/"}, {"label": "Peta kawasan", "path": "/portal/kawasan/peta/"}, {"label": "Ruang kerja kawasan", "path": "/admin/kawasan/peta/"}],
     "resources": [
       {"key": "asetlahan.landasset", "label": "Aset lahan (bank tanah)", "module": "Aset lahan", "can_add": true},
       {"key": "asetlahan.fieldreport", "label": "Laporan lapangan", "module": "Aset lahan", "can_add": true},
       {"key": "pengadaan.holiday", "label": "Kalender kerja", "module": "Pengadaan tanah", "can_add": false}
     ]}
    """#

    private static let list = #"""
    {"count": 3, "has_next": false, "results": [
      {"id": "1", "title": "Persil Contoh A-01", "values": ["Kelurahan Contoh", "1.250 m²", "Tersedia"]},
      {"id": "2", "title": "Persil Contoh A-02", "values": ["Kelurahan Contoh", "980 m²", "Disewakan"]},
      {"id": "3", "title": "Persil Contoh B-07", "values": ["Kampung Fiktif", "2.430,5 m²", "Tersedia"]}
    ]}
    """#

    private static func record(new: Bool) -> String {
        let value = { (text: String) in new ? "\"\"" : "\"\(text)\"" }
        let readonly = new ? "[]" : #"[{"label": "Kode aset", "value": "A-01"}, {"label": "Diperbarui", "value": "02-12-2026 09.30"}]"#
        return """
        {"title": "\(new ? "" : "Persil Contoh A-01")", "can_save": true, "can_delete": \(new ? "false" : "true"),
         "readonly": \(readonly),
         "fields": [
           {"name": "nama", "label": "Nama aset", "type": "text", "required": true, "value": \(value("Persil Contoh A-01"))},
           {"name": "status", "label": "Status", "type": "choice", "required": true, "value": \(value("tersedia")),
            "choices": [{"value": "tersedia", "label": "Tersedia"}, {"value": "sewa", "label": "Disewakan"}, {"value": "sengketa", "label": "Dalam penyelesaian"}]},
           {"name": "luas", "label": "Luas (m²)", "type": "number", "value": \(value("1250")), "help": "Luas menurut pengukuran terakhir."},
           {"name": "tanggal", "label": "Tanggal perolehan", "type": "date", "value": \(value("2026-11-03"))},
           {"name": "aktif", "label": "Masih dikelola", "type": "boolean", "value": \(new ? "false" : "true")},
           {"name": "catatan", "label": "Catatan", "type": "multiline", "value": \(value("Data contoh fiktif untuk tampilan aplikasi."))},
           {"name": "batas", "label": "Batas bidang", "type": "geometry", "geometry_type": "Polygon", "value": ""},
           {"name": "foto", "label": "Foto lapangan", "type": "file", "value": ""}
         ],
         "actions": [], "workflows": [], "downloads": [], "inlines": [], "errors": []}
        """
    }

    private static let command = #"""
    {"perms": {"live": true, "chat": true, "kirimChat": true},
     "urls": {"position": "/komando/contoh/posisi/", "chat": "/komando/contoh/chat/"},
     "korwils": [{"id": "1", "name": "Korwil Contoh A"}, {"id": "2", "name": "Korwil Contoh B"}],
     "forms": [
       {"title": "Laporan kegiatan", "path": "/komando/contoh/lapor/", "method": "POST",
        "fields": [{"name": "judul", "label": "Judul laporan", "type": "text", "required": true, "value": ""},
                   {"name": "isi", "label": "Uraian", "type": "multiline", "value": ""}]},
       {"title": "Kirim SOS", "emergency": true, "path": "/komando/contoh/sos/", "method": "POST", "fields": []}
     ],
     "reads": [{"label": "Tugas saya", "path": "/komando/contoh/tugas/"}, {"label": "Pengumuman", "path": "/komando/contoh/pengumuman/"}],
     "maps": [{"label": "Peta wilayah kerja", "path": "/komando/contoh/peta/"}]}
    """#

    private static let chat = #"""
    {"results": [
      {"id": "1", "sender": "Koordinator Contoh", "body": "Selamat pagi, tim. Patroli batas persil dimulai pukul 08.00.", "at": "08.01", "mine": false},
      {"id": "2", "sender": "Saya", "body": "Siap, menuju titik kumpul.", "at": "08.03", "mine": true},
      {"id": "3", "sender": "Petugas Contoh", "body": "Saya bawa GPS dan formulir lapangan.", "at": "08.05", "mine": false}
    ]}
    """#

    private static let tasks = #"""
    {"results": [
      {"title": "Patroli batas persil A-01", "status_label": "Berjalan", "due_date": "2026-12-22", "description": "Periksa patok batas sisi utara. Data contoh fiktif."},
      {"title": "Verifikasi laporan warga", "status_label": "Menunggu", "due_date": "2026-12-23", "description": "Cocokkan foto dengan lokasi. Data contoh fiktif."}
    ]}
    """#

    private static let workflow = #"""
    {"title": "Panduan layanan publik", "paragraphs": ["Halaman contoh dengan data fiktif untuk pemeriksaan tampilan."], "links": [], "forms": []}
    """#
}

/// Pengganti jaringan pada mode contoh.
final class SlFixtureProtocol: URLProtocol {
    override class func canInit(with request: URLRequest) -> Bool { true }
    override class func canonicalRequest(for request: URLRequest) -> URLRequest { request }
    override func startLoading() {
        guard let url = request.url else { client?.urlProtocol(self, didFailWithError: URLError(.badURL)); return }
        let data = Data(SlFixture.body(for: url, method: request.httpMethod ?? "GET").utf8)
        let response = HTTPURLResponse(url: url, statusCode: 200, httpVersion: "HTTP/1.1", headerFields: ["Content-Type": "application/json"])!
        client?.urlProtocol(self, didReceive: response, cacheStoragePolicy: .notAllowed)
        client?.urlProtocol(self, didLoad: data)
        client?.urlProtocolDidFinishLoading(self)
    }
    override func stopLoading() {}
}
#endif
