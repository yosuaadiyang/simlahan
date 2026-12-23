import Foundation

/// Formulir panjang yang dibagi server menjadi langkah (mis. LoI): isian, pemeriksaan per langkah,
/// ringkasan, dan draf. Tampilannya di WorkflowSteps.swift; padanan Android di AppModel.kt.
struct GuidedForm {
    private(set) var raw: JSONValue
    private(set) var fields: [JSONValue]
    var values: [String: JSONValue]
    var attachments: [String: URL] = [:]
    private(set) var step = 0

    init(_ form: JSONValue) {
        raw = form; fields = form["fields"].items
        values = Dictionary(fields.map { ($0["name"].text, $0["value"]) }, uniquingKeysWith: { first, _ in first })
    }

    var title: String { raw["title"].text.isEmpty ? "Kirim" : raw["title"].text }
    var steps: [JSONValue] { raw["steps"].items }
    var isLast: Bool { step == steps.count - 1 }
    var draftKey: String { "draft:workflow:" + (raw["path"].text.components(separatedBy: "?").first ?? "") }

    /// Isian satu langkah menurut urutan halaman; isian di luar langkah mana pun ikut langkah terakhir.
    func stepFields(_ index: Int) -> [JSONValue] {
        let names = Set(steps[index]["fields"].items.map(\.text))
        let known = Set(steps.flatMap { $0["fields"].items.map(\.text) })
        return fields.filter { field in
            let name = field["name"].text
            return field["type"].text != "hidden" && (names.contains(name) || (index == steps.count - 1 && !known.contains(name)))
        }
    }
    /// Tindakan samping (unduh surat, buat peta area) milik satu langkah.
    func extras(_ index: Int) -> [JSONValue] { raw["extras"].items.filter { $0["step"] != .null && $0["step"].integer == index } }

    private func files(_ field: JSONValue) -> [URL] {
        let name = field["name"].text
        return attachments.filter { $0.key.components(separatedBy: "\u{001f}")[0] == name }.sorted { $0.key < $1.key }.map(\.value)
    }
    private func hasErrors(_ field: JSONValue) -> Bool { !field["errors"].items.isEmpty }
    func isFilled(_ field: JSONValue) -> Bool {
        let value = values[field["name"].text] ?? .null
        switch field["type"].text {
        case "file": return !files(field).isEmpty
        case "boolean": return value.flag
        case "multiple": return !value.items.isEmpty
        default: return !value.text.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty
        }
    }
    /// Isian sebagai teks untuk ringkasan sebelum mengirim; sandi tidak pernah ditampilkan.
    func answer(_ field: JSONValue) -> String {
        let value = values[field["name"].text] ?? .null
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
            let value = values[field["name"].text] ?? .null
            return field["type"].text != "hidden" && value != field["value"] && value.text != field["value"].text
        }
    }

    /// Tandai isian wajib yang kosong pada satu langkah; true bila boleh lanjut.
    mutating func check(_ index: Int) -> Bool {
        let names = Set(stepFields(index).map { $0["name"].text })
        var complete = true
        fields = fields.map { field in
            guard names.contains(field["name"].text) else { return field }
            let missing = field["required"].flag && !isFilled(field)
            if missing { complete = false }
            guard missing || hasErrors(field) else { return field }
            return .object(field.dictionary.merging(["errors": .array(missing ? [.string("Isian ini wajib diisi.")] : [])]) { _, new in new })
        }
        return complete
    }
    mutating func next() -> Bool {
        guard check(step) else { return false }
        open(step + 1)
        return true
    }
    mutating func open(_ index: Int) { step = min(max(0, index), steps.count - 1) }
    /// Periksa semua langkah sebelum mengirim; berhenti di langkah pertama yang belum lengkap.
    mutating func readyToSubmit() -> Bool {
        for index in steps.indices where !check(index) { step = index; return false }
        return true
    }
    /// Server menolak kiriman: isian dan lampiran di perangkat tetap dipakai, server hanya menandai yang keliru.
    mutating func reject(_ form: JSONValue) -> String {
        raw = form; fields = form["fields"].items
        for field in fields where values[field["name"].text] == nil { values[field["name"].text] = field["value"] }
        step = steps.indices.first { stepFields($0).contains(where: hasErrors) } ?? 0
        let message = (form["messages"].items.first?.text ?? "").components(separatedBy: " Berkas yang tadi")[0]
        return message.isEmpty ? "Periksa isian yang ditandai." : message
    }

    /// Draf tanpa sandi dan lampiran.
    var draft: JSONValue {
        let saved = fields.filter { !["password", "file", "hidden"].contains($0["type"].text) }.map { $0["name"].text }
        return .object(values.filter { saved.contains($0.key) })
    }
    mutating func restore(_ draft: JSONValue) {
        for field in fields {
            let name = field["name"].text
            guard let saved = draft.dictionary[name], !["password", "file", "hidden"].contains(field["type"].text) else { continue }
            // Lot yang baru dipilih di peta didahulukan daripada lot di draf.
            if field["type"].text == "multiple", !(values[name]?.items.isEmpty ?? true) { continue }
            values[name] = saved
        }
    }
}
