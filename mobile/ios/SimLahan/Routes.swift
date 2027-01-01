import Foundation
import Observation

/*
 * Satu Route = satu layar pada tumpukan navigasi. Isi layar disimpan di sini, jadi tombol kembali langsung
 * menampilkan layar sebelumnya di posisi semula. Padanan Android: Routes.kt.
 */
@MainActor @Observable class Route: Identifiable {
    /// Isi sedang diambil; layar tanpa isi menampilkan kerangka (skeleton).
    var loading = false
    /// Alasan isi tidak bisa ditampilkan; hanya dipakai selama layar belum punya isi.
    var failure = ""
    /// Data di server mungkin sudah berubah: muat ulang diam-diam saat layar tampil lagi.
    var stale = false
    @ObservationIgnored var job: Task<Void, Never>?
    /// Nomor pemuatan terakhir; pemuatan lama yang dibatalkan tidak mematikan tanda proses yang baru.
    @ObservationIgnored var turn = 0
    @ObservationIgnored let opened = Date()
    var hasContent: Bool { true }
}

/// Butir tumpukan NavigationStack; dua butir sama bila layarnya memang layar yang sama.
struct StackItem: Hashable {
    let route: Route
    static func == (left: StackItem, right: StackItem) -> Bool { left.route === right.route }
    func hash(into hasher: inout Hasher) { hasher.combine(ObjectIdentifier(route)) }
}

final class LoginRoute: Route {}
final class AccountRoute: Route {}
final class DataRoute: Route {}
final class CommandRoute: Route {}
final class ChatRoute: Route {}
final class ModuleRoute: Route {
    let module: String
    init(_ module: String) { self.module = module }
}

@Observable final class HomeRoute: Route {
    var content: JSONValue = .null
    override var hasContent: Bool { content != .null }
}

/// Hasil pusat komando (tugas, warga, kinerja, …) sebagai blok native. `form` = saringan di atas daftar, `add` = formulir
/// yang menambah isinya, `more` = ekspor dan bacaan lain. `kept` = jawaban kiriman yang tidak bisa diambil ulang.
@Observable final class ResultRoute: Route {
    let title: String
    var path: String
    var data: JSONValue
    let form: JSONValue
    let add: [JSONValue]
    let addLabel: String
    let more: [JSONValue]
    let kept: Bool
    init(_ title: String, path: String, data: JSONValue = .null, form: JSONValue = .null, add: [JSONValue] = [], addLabel: String = "Tambah", more: [JSONValue] = [], kept: Bool = false) {
        self.title = title; self.path = path; self.data = data; self.form = form
        self.add = add; self.addLabel = addLabel; self.more = more; self.kept = kept
    }
    override var hasContent: Bool { data != .null }
    var blocks: [JSONValue] { data["blocks"].items }
}

/// Halaman layanan sebagai blok native. `kept` = hasil kiriman tanpa alamat sendiri (nomor dan PIN pelacakan
/// hanya diberikan server sekali), jadi tidak pernah dimuat ulang.
@Observable final class PageRoute: Route {
    var target: String
    let label: String
    var page: JSONValue
    let kept: Bool
    /// Halaman peta kawasan: isi peta dan pilihan tampilannya.
    var kawasan: KawasanData?
    @ObservationIgnored let view = KawasanViewState()
    init(_ target: String, label: String = "", page: JSONValue = .null, kept: Bool = false) {
        self.target = target; self.label = label; self.page = page; self.kept = kept
    }
    override var hasContent: Bool { page != .null || kawasan != nil }
    var title: String { [page["header"]["title"].text, page["title"].text, label].first { !$0.isEmpty } ?? "SimLahan" }
    var blocks: [JSONValue] { page["blocks"].items }
    func form(_ index: Int) -> JSONValue { let forms = page["forms"].items; return forms.indices.contains(index) ? forms[index] : .null }
    func same(_ path: String) -> Bool { !kept && slBasePath(target) == slBasePath(path) }
}

@Observable final class RecordsRoute: Route {
    let resource: Resource
    let label: String
    var query: String
    var filters: [String: String]
    /// Nomor kolom urutan dari server; awalan "-" berarti menurun.
    var sort = ""
    var page = 1
    var data: JSONValue = .null
    var loadingMore = false
    init(_ resource: Resource, label: String = "", filters: [String: String] = [:], query: String = "") {
        self.resource = resource; self.label = label.isEmpty ? resource.label : label; self.filters = filters; self.query = query
    }
    override var hasContent: Bool { data != .null }
    func address(_ page: Int) -> String {
        "resources/\(resource.key)/?" + slQuery([("q", query)] + filters.sorted { $0.key < $1.key }.map { ($0.key, $0.value) } + (sort.isEmpty ? [] : [("o", sort)]) + [("page", String(page))])
    }
}

@Observable final class RecordRoute: Route {
    let resource: Resource
    let recordId: String
    let label: String
    var data: JSONValue = .null
    /// Halaman proses (lampiran, persetujuan, riwayat) milik data ini; diambil saat bagiannya dibuka.
    var process: PageRoute?
    var showProcess = false
    init(_ resource: Resource, id: String, label: String = "") { self.resource = resource; recordId = id; self.label = label }
    override var hasContent: Bool { data != .null }
    var title: String { [data["title"].text, label, resource.label].first { !$0.isEmpty } ?? "" }
    var path: String { "resources/\(resource.key)/\(recordId)/" }
}

/// Formulir di atas layar sekarang: data, layanan, atau laporan lapangan. Isinya NativeForm.
@Observable final class FormRoute: Route {
    enum Kind { case record, page, command }
    let kind: Kind
    let resource: Resource?
    let recordId: String?
    let actionName: String?
    /// Halaman tempat tombol formulirnya ditekan.
    let origin: PageRoute?
    var form = NativeForm()
    init(_ kind: Kind, resource: Resource? = nil, recordId: String? = nil, action: String? = nil, origin: PageRoute? = nil) {
        self.kind = kind; self.resource = resource; self.recordId = recordId; actionName = action; self.origin = origin
    }
    override var hasContent: Bool { form.raw != .null }
    /// Alamat API formulir data.
    var recordPath: String { "resources/\(resource?.key ?? "")/\(recordId ?? "new")/" + (actionName.map { "actions/\($0)/" } ?? "") }
    var draftKey: String { kind == .record ? "draft:" + recordPath : form.draftKey }
}
