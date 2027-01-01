import Foundation

/// Isi satu formulir: isian, lampiran, pemeriksaan, langkah (LoI), ringkasan, dan draf.
/// Tampilannya di FormViews.swift; padanan Android: FormRoute di Routes.kt.
struct NativeForm {
    private(set) var raw: JSONValue
    private(set) var fields: [JSONValue]
    private(set) var inlines: [JSONValue]
    var values: [String: JSONValue]
    var attachments: [String: URL] = [:]
    private(set) var step = 0
    private var initial: [String: JSONValue]

    init(_ form: JSONValue = .null) {
        raw = form; fields = form["fields"].items; inlines = form["inlines"].items
        values = Dictionary(fields.map { ($0["name"].text, $0["value"]) }, uniquingKeysWith: { first, _ in first })
        initial = values
    }

    var title: String { raw["title"].text }
    var emergency: Bool { raw["emergency"].flag }
    /// Tulisan tombol kirim, mis. "Kirim laporan"; tanpa itu judul formulirnya.
    var submitTitle: String { [raw["button"].text, title].first { !$0.isEmpty } ?? "Kirim" }
    var errors: [String] { (raw["errors"].items + raw["messages"].items).map(\.text).filter { !$0.isEmpty } }
    /// Isian yang terlihat saat ini (isian bersyarat ikut pilihan pengguna).
    var visibleFields: [JSONValue] { fields.filter { $0["type"].text != "hidden" && NativePayload.visible($0, values: values) } }
    /// Formulir pendek tampil sebagai lembar setengah layar.
    var isCompact: Bool { steps.isEmpty && visibleFields.count <= 3 && !visibleFields.contains { ["geometry", "objects", "signature"].contains($0["type"].text) } }

    // MARK: Isian
    private func name(_ field: JSONValue) -> String { field["name"].text }
    private func files(_ field: JSONValue) -> [URL] {
        attachments.filter { $0.key.components(separatedBy: "\u{001f}")[0] == name(field) }.sorted { $0.key < $1.key }.map(\.value)
    }
    private func hasErrors(_ field: JSONValue) -> Bool { !field["errors"].items.isEmpty }
    func isFilled(_ field: JSONValue) -> Bool {
        let value = values[name(field)] ?? .null
        switch field["type"].text {
        case "file": return !files(field).isEmpty || field["download"] != .null
        case "boolean": return value.flag
        case "multiple": return !value.items.isEmpty
        default: return !value.text.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty
        }
    }
    /// Isian sebagai teks untuk ringkasan sebelum mengirim; sandi tidak pernah ditampilkan.
    func answer(_ field: JSONValue) -> String {
        let value = values[name(field)] ?? .null
        func label(_ key: String) -> String { field["choices"].items.first { $0["value"].text == key }?["label"].text ?? key }
        switch field["type"].text {
        case "password": return ""
        case "file": return files(field).map { "Berkas \($0.pathExtension.uppercased()) terlampir" }.joined(separator: ", ")
        case "boolean": return value.flag ? "Ya" : "Tidak"
        case "choice": return value.text.isEmpty ? "" : label(value.text)
        case "multiple": return value.items.map { label($0.text) }.joined(separator: "\n")
        case "geometry": return value.text.isEmpty ? "" : "Sudah digambar di peta"
        case "number":
            let text = value.text.contains(".") ? value.text : value.text.replacingOccurrences(of: ",", with: ".")
            return Double(text).map { KawasanFormat.number($0, digits: 2) } ?? value.text
        case "date", "datetime": return summaryValue(.string(value.text))
        default: return value.text
        }
    }
    var isEdited: Bool {
        !attachments.isEmpty || fields.contains { field in
            let value = values[name(field)] ?? .null, before = initial[name(field)] ?? .null
            return field["type"].text != "hidden" && value != before && value.text != before.text
        }
    }
    /// Isi kiriman beserta nilai tombolnya.
    func payload(button: JSONValue) -> JSONValue {
        var data = NativePayload.build(fields: fields, values: values).dictionary
        if !button["name"].text.isEmpty { data[button["name"].text] = button["value"] }
        return .object(data)
    }
    /// Lampiran milik isian yang terlihat.
    var sentFiles: [String: URL] {
        let names = Set(fields.filter { NativePayload.visible($0, values: values) }.map(name))
        return attachments.filter { names.contains($0.key.components(separatedBy: "\u{001f}")[0]) }
    }
    /// Baris tambahan (mis. satu foto lagi) menurut pola dari server.
    mutating func addInline(_ inline: JSONValue) {
        let key = inline["prefix"].text + "-TOTAL_FORMS"
        let count = values[key]?.integer ?? 0
        guard count < (inline["max_num"] == .null ? 1000 : inline["max_num"].integer) else { return }
        for template in inline["template"].items {
            let field = template.dictionary.merging(["name": .string(name(template).replacingOccurrences(of: "__prefix__", with: String(count)))]) { _, new in new }
            fields.append(.object(field)); values[field["name"]!.text] = template["value"]
        }
        values[key] = .whole(Int64(count + 1))
    }

    // MARK: Pemeriksaan
    /// Tandai isian wajib yang kosong; true bila lengkap.
    private mutating func check(_ among: [JSONValue]) -> Bool {
        let names = Set(among.map(name))
        var complete = true
        fields = fields.map { field in
            guard names.contains(name(field)) else { return field }
            let missing = field["required"].flag && !field["disabled"].flag && !isFilled(field)
            if missing { complete = false }
            guard missing || hasErrors(field) else { return field }
            return .object(field.dictionary.merging(["errors": .array(missing ? [.string("Isian ini wajib diisi.")] : [])]) { _, new in new })
        }
        return complete
    }
    /// Periksa semua isian sebelum mengirim; formulir bertahap berhenti di langkah pertama yang belum lengkap.
    mutating func readyToSubmit() -> Bool {
        // Baris inline kosong diabaikan server, jadi hanya isian utama yang diperiksa di perangkat.
        guard !steps.isEmpty else { return check(visibleFields.filter { inlines.isEmpty || !name($0).contains("-") }) }
        for index in steps.indices where !check(visible(index)) { step = index; return false }
        return true
    }
    /// Isian pertama yang salah, supaya layar bergulir ke sana.
    var firstError: String? { (steps.isEmpty ? visibleFields : visible(step)).first(where: hasErrors).map(name) }
    /// Server menolak kiriman: isian dan lampiran di perangkat tetap dipakai, server hanya menandai yang keliru.
    mutating func reject(_ form: JSONValue) -> String {
        raw = .object(raw.dictionary.merging(form.dictionary) { _, new in new }); fields = form["fields"].items
        for field in fields where values[name(field)] == nil { values[name(field)] = field["value"] }
        step = steps.indices.first { stepFields($0).contains(where: hasErrors) } ?? 0
        let message = (form["messages"].items.first?.text ?? "").components(separatedBy: " Berkas yang tadi")[0]
        return message.isEmpty ? "Periksa isian yang ditandai." : message
    }

    // MARK: Langkah
    var steps: [JSONValue] { raw["steps"].items }
    var isLast: Bool { step == steps.count - 1 }
    /// Isian satu langkah menurut urutan halaman; isian di luar langkah mana pun ikut langkah terakhir.
    func stepFields(_ index: Int) -> [JSONValue] {
        let names = Set(steps[index]["fields"].items.map(\.text))
        let known = Set(steps.flatMap { $0["fields"].items.map(\.text) })
        return fields.filter { field in
            field["type"].text != "hidden" && (names.contains(name(field)) || (index == steps.count - 1 && !known.contains(name(field))))
        }
    }
    private func visible(_ index: Int) -> [JSONValue] { stepFields(index).filter { NativePayload.visible($0, values: values) } }
    /// Tindakan samping (unduh surat, buat peta area) milik satu langkah, atau milik formulir biasa.
    func extras(_ index: Int?) -> [JSONValue] {
        raw["extras"].items.filter { extra in index == nil || (extra["step"] != .null && extra["step"].integer == index) }
    }
    mutating func next() -> Bool {
        guard check(visible(step)) else { return false }
        open(step + 1)
        return true
    }
    mutating func open(_ index: Int) { step = min(max(0, index), steps.count - 1) }

    // MARK: Draf
    /// Kunci draf formulir layanan; formulir data memakai alamat datanya (FormRoute).
    var draftKey: String { "draft:workflow:" + slBasePath(raw["path"].text) }
    /// Draf tanpa sandi dan lampiran.
    var draft: JSONValue {
        let saved = fields.filter { !["password", "file", "hidden"].contains($0["type"].text) }.map(name)
        return .object(values.filter { saved.contains($0.key) })
    }
    mutating func restore(_ draft: JSONValue) {
        for field in fields {
            guard let saved = draft.dictionary[name(field)], !["password", "file", "hidden"].contains(field["type"].text) else { continue }
            // Lot yang baru dipilih di peta didahulukan daripada lot di draf.
            if !steps.isEmpty, field["type"].text == "multiple", !(values[name(field)]?.items.isEmpty ?? true) { continue }
            values[name(field)] = saved
        }
    }
}

// MARK: - Alamat

/// Parameter alamat dengan semua tanda khusus disandikan ("+" pada kata cari tidak berubah menjadi spasi).
func slQuery(_ items: [(String, String)]) -> String {
    let safe = CharacterSet(charactersIn: "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-._~")
    func encoded(_ text: String) -> String { text.addingPercentEncoding(withAllowedCharacters: safe) ?? "" }
    return items.map { encoded($0.0) + "=" + encoded($0.1) }.joined(separator: "&")
}

/// Alamat tanpa saringan dan jangkar.
func slBasePath(_ path: String) -> String { String(path.prefix { $0 != "?" && $0 != "#" }) }

/// Alamat kiriman GET (pencarian, saringan) beserta isiannya; isian kosong tidak ikut.
func slSearchAddress(_ form: JSONValue, values: [String: JSONValue]) -> String {
    var data = NativePayload.build(fields: form["fields"].items, values: values).dictionary
    if !form["submit"]["name"].text.isEmpty { data[form["submit"]["name"].text] = form["submit"]["value"] }
    var items: [(String, String)] = []
    for key in data.keys.sorted() {
        switch data[key]! {
        case .array(let rows): items += rows.map { (key, $0.text) }
        case .bool(let on): if on { items.append((key, "on")) }
        case let value: if !value.text.isEmpty { items.append((key, value.text)) }
        }
    }
    let base = slBasePath(form["path"].text)
    return items.isEmpty ? base : base + "?" + slQuery(items)
}
