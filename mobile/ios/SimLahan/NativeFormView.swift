import SwiftUI
import UniformTypeIdentifiers
import UIKit

struct NativeFormView: View {
    @EnvironmentObject private var model: AppModel
    @Environment(\.dismiss) private var dismiss
    let route: RecordRoute
    @State private var schema: JSONValue = .null
    @State private var fields: [NativeField] = []
    @State private var values: [String: JSONValue] = [:]
    @State private var attachments: [String: URL] = [:]
    @State private var deleteConfirmation = false
    @State private var action: String?
    @State private var downloaded: SharedDocument?
    @State private var readonlyGeometry: SharedGeometry?
    private var path: String { "resources/\(route.resource.key)/\(route.id ?? "new")/" + (action.map { "actions/\($0)/" } ?? "") }
    private func load() async {
        await model.perform {
            schema = try await model.api.call(path)
            fields = schema["fields"].items.map { NativeField(raw: $0) }
            values = Dictionary(uniqueKeysWithValues: fields.map { ($0.id, $0.raw["value"]) })
            if let draft = model.store.get("draft:" + path) {
                values.merge(JSONValue.parse(draft).dictionary.filter { values[$0.key] != nil }) { _, value in value }
                model.notice = "Draf perangkat dimuat. Periksa kembali sebelum menyimpan."
            }
        }
    }
    private func saveDraft() async {
        await model.perform {
            let permitted = Set(fields.filter { !["file", "password"].contains($0.kind) }.map(\.id))
            try model.store.put("draft:" + path, JSONValue.object(values.filter { permitted.contains($0.key) }).text)
            model.notice = "Draf tersimpan pada perangkat ini."
        }
    }
    private func save() async {
        await model.perform {
            do {
                let result = try await model.api.call(path, method: "POST", body: NativePayload.build(fields: fields.map(\.raw), values: values), files: attachments)
                if result["requires_input"].flag {
                    schema = result; fields = result["fields"].items.map { NativeField(raw: $0) }
                    values = Dictionary(uniqueKeysWithValues: fields.map { ($0.id, $0.raw["value"]) }); attachments = [:]
                    return
                }
                if !result["download"].text.isEmpty { downloaded = SharedDocument(url: try await model.api.download(result["download"].text)) }
                model.store.remove("draft:" + path); model.notice = result["detail"].text.isEmpty ? "Data berhasil disimpan." : result["detail"].text
                if downloaded == nil { dismiss() }
            } catch let e as APIError where e.status == 400 && !e.payload["fields"].items.isEmpty {
                schema = .object(schema.dictionary.merging(e.payload.dictionary) { _, v in v })
                fields = schema["fields"].items.map { NativeField(raw: $0) }
                model.error = "Periksa isian yang ditandai."
            }
        }
    }
    private func addInline(_ inline: JSONValue) {
        let key = inline["prefix"].text + "-TOTAL_FORMS"
        let index = values[key]?.integer ?? 0
        guard index < inline["max_num"].integer else { return }
        for template in inline["template"].items {
            var raw = template.dictionary
            let name = template["name"].text.replacingOccurrences(of: "__prefix__", with: String(index))
            raw["name"] = .string(name); fields.append(NativeField(raw: .object(raw))); values[name] = template["value"]
        }
        values[key] = .number(Double(index + 1))
    }
    var body: some View {
        Form {
            if schema != .null {
                Section {
                    ForEach(Array(schema["readonly"].items.enumerated()), id: \.offset) { _, row in
                        LabeledContent(row["label"].text) {
                            if NativeGeo.isGeometry(row["value"]) { Button("Lihat di peta") { readonlyGeometry = SharedGeometry(value: row["value"]) } }
                            else { Text(row["value"].text).textSelection(.enabled) }
                        }
                    }
                    ForEach(fields.filter { $0.kind != "hidden" }) { field in
                        if field.kind == "file" && field.raw["multiple_upload"].flag {
                            NativeAttachments(field: field, files: $attachments, readOnly: !schema["can_save"].flag || field.raw["disabled"].flag)
                        } else {
                        NativeFormField(field: field, value: Binding(get: { values[field.id] ?? .null }, set: { values[field.id] = $0 }), file: Binding(get: { attachments[field.id] }, set: { attachments[field.id] = $0 }), path: path, readOnly:!schema["can_save"].flag || field.raw["disabled"].flag)
                            .disabled((!schema["can_save"].flag || field.raw["disabled"].flag) && !["geometry","file"].contains(field.kind))
                        }
                    }
                }
                ForEach(Array(schema["inlines"].items.enumerated()), id: \.offset) { _, inline in
                    if schema["can_save"].flag && inline["can_add"].flag {
                        Section { Button("Tambah " + inline["label"].text, systemImage: "plus") { addInline(inline) } }
                    }
                }
                if !schema["errors"].items.isEmpty { Section { Text(schema["errors"].items.map(\.text).joined(separator: "\n")).foregroundStyle(.red) } }
                ForEach(Array(schema["actions"].items.enumerated()), id: \.offset) { _, item in
                    Section { Button(item["label"].text) { action = item["name"].text; Task { await load() } }.disabled(model.busy) }
                }
                ForEach(Array(schema["workflows"].items.enumerated()), id: \.offset) { _, item in
                    Section { NavigationLink(item["label"].text) { WorkflowView(path:item["path"].text) } }
                }
                ForEach(Array(schema["downloads"].items.enumerated()), id: \.offset) { _, item in
                    Section {
                        if item["path"].text.contains("/foto-360/") { NativePanoramaButton(path: item["path"].text, title: schema["title"].text) }
                        else if item["transport"].text=="workflow" { NavigationLink(item["label"].text) { WorkflowView(path:item["path"].text) } }
                        else { Button(item["label"].text) { Task { await model.perform {
                            var c=URLComponents();c.queryItems=[URLQueryItem(name:"path",value:item["path"].text)]
                            let response=try await model.api.call("rpc/?"+(c.percentEncodedQuery ?? ""))
                            downloaded=SharedDocument(url:try await model.api.download(response["download"].text))
                        } } } }
                    }
                }
                if schema["can_save"].flag {
                    Section { Button(action == nil ? "Simpan" : "Jalankan tindakan", systemImage: "checkmark.circle") { Task { await save() } }.disabled(model.busy)
                        Button("Simpan draf di perangkat", systemImage: "square.and.arrow.down") { Task { await saveDraft() } }.disabled(model.busy) }
                }
                if schema["can_delete"].flag { Section { Button("Hapus data", role: .destructive) { deleteConfirmation = true }.disabled(model.busy) } }
            }
        }
        .navigationTitle(schema["title"].text).navigationBarTitleDisplayMode(.inline)
        .task { await load() }
        .sheet(item: $downloaded, onDismiss: { dismiss() }) { document in FileShare(url: document.url) }
        .sheet(item: $readonlyGeometry) { geometry in NativeMapView(initial: geometry.value, geometryType: geometry.value["type"].text, readOnly: true) { _ in readonlyGeometry = nil } }
        .confirmationDialog("Hapus data ini? Penghapusan yang berhasil tidak dapat dibatalkan dari aplikasi.", isPresented: $deleteConfirmation, titleVisibility: .visible) {
            Button("Hapus", role: .destructive) { Task { await model.perform { _ = try await model.api.call(path, method: "DELETE"); model.store.remove("draft:" + path); dismiss() } } }
        }
    }
}

struct NativeFormField: View {
    @EnvironmentObject private var model: AppModel
    let field: NativeField
    @Binding var value: JSONValue
    @Binding var file: URL?
    let path: String
    var lookupAllowed = true
    var readOnly = false
    @State private var choices: [JSONValue] = []
    @State private var choosing = false
    @State private var importing = false
    @State private var camera = false
    @State private var map = false
    @State private var search = ""
    private var text: Binding<String> { Binding(get: { value.text }, set: { value = .string($0) }) }
    private var choiceLabel: String {
        let selected = choices.filter { option in
            field.kind == "multiple" ? value.items.map(\.text).contains(option["value"].text) : value.text == option["value"].text
        }.map { $0["label"].text }.joined(separator: ", ")
        return selected.isEmpty ? "Pilih…" : selected
    }
    private var date: Binding<Date> {
        Binding(get: { let f = DateFormatter(); f.dateFormat = "yyyy-MM-dd"; let iso = ISO8601DateFormatter(); iso.formatOptions = [.withInternetDateTime, .withFractionalSeconds]; return iso.date(from: value.text) ?? ISO8601DateFormatter().date(from: value.text) ?? f.date(from: value.text) ?? Date() }, set: {
            if field.kind == "date" { let f = DateFormatter(); f.dateFormat = "yyyy-MM-dd"; value = .string(f.string(from: $0)) }
            else { value = .string(ISO8601DateFormatter().string(from: $0)) }
        })
    }
    private func imported(_ url: URL) {
        Task { await model.perform { file = try await NativeFileImport.copy(url) } }
    }
    var body: some View {
        VStack(alignment: .leading, spacing: 7) {
            // A placeholder disappears after entry; keep the field name visible.
            if !["objects", "signature", "boolean", "choice", "multiple", "date", "datetime", "file", "geometry"].contains(field.kind) {
                Text(field.label).font(.caption).foregroundStyle(.secondary)
            }
            switch field.kind {
            case "objects": NativeObjects(field: field, value: $value, readOnly: readOnly)
            case "signature": SignatureControl(value: $value)
            case "boolean": Toggle(field.label, isOn: Binding(get: { value.flag }, set: { value = .bool($0) }))
            case "choice", "multiple":
                Button { choices = field.raw["choices"].items; choosing = true } label: {
                    VStack(alignment: .leading) { Text(field.label).font(.caption).foregroundStyle(.secondary)
                        Text(choiceLabel)
                    }
                }
            case "password": SecureField(field.label, text: text)
            case "date", "datetime":
                DatePicker(field.label, selection: date, displayedComponents: field.kind == "date" ? [.date] : [.date, .hourAndMinute])
                if value.text.isEmpty { Button("Isi tanggal hari ini") { date.wrappedValue = Date() }.font(.caption) }
                if !field.raw["required"].flag { Button("Kosongkan tanggal") { value = .string("") }.font(.caption) }
            case "multiline": TextField(field.label, text: text, axis: .vertical).lineLimit(3...8)
            case "number": TextField(field.label, text: text).keyboardType(.decimalPad)
            case "file":
                Text(field.label).font(.caption).foregroundStyle(.secondary)
                HStack { Button("Pilih berkas", systemImage: "paperclip") { importing = true }.disabled(readOnly)
                    Spacer(); Button("Kamera", systemImage: "camera") { if UIImagePickerController.isSourceTypeAvailable(.camera) { camera = true } else { model.error = "Kamera tidak tersedia. Gunakan pilihan berkas." } }.disabled(readOnly) }
                if let file { Text(file.pathExtension.uppercased() + " dipilih").font(.caption); Button("Lepaskan berkas") { self.file = nil }.font(.caption) }
                if field.raw["accept"].text.contains("audio") || field.id.contains("voice") || field.id.contains("suara") { VoiceRecorderControl(file: $file).disabled(readOnly) }
                if !field.raw["download"]["path"].text.isEmpty {
                    if field.raw["download"]["path"].text.contains("/foto-360/") { NativePanoramaButton(path: field.raw["download"]["path"].text, title: field.label) }
                    else { NavigationLink("Buka lampiran tersimpan") { WorkflowView(path:field.raw["download"]["path"].text) } }
                }
            case "geometry":
                Button(field.label + " — pilih di peta", systemImage: "map") { map = true }
                if !value.text.isEmpty { Text("Lokasi/batas bidang sudah diisi.").font(.caption) }
            default: TextField(field.label, text: text)
            }
            if !field.raw["help"].text.isEmpty { Text(field.raw["help"].text).font(.caption).foregroundStyle(.secondary) }
            if !field.raw["errors"].items.isEmpty { Text(field.raw["errors"].items.map(\.text).joined(separator: "\n")).font(.caption).foregroundStyle(.red) }
        }
        .onAppear { choices = field.raw["choices"].items }
        .fileImporter(isPresented: $importing, allowedContentTypes: [.item]) { result in if case .success(let url) = result { imported(url) } else if case .failure(let error) = result { model.error = error.localizedDescription } }
        .sheet(isPresented: $camera) { CameraCapture { url in file = url; camera = false } }
        .sheet(isPresented: $map) { NativeMapView(initial: value, geometryType: field.raw["geometry_type"].text, readOnly: readOnly, canClear: !field.raw["required"].flag) { value = $0; map = false } }
        .sheet(isPresented: $choosing) {
            NavigationStack {
                List {
                    if !field.raw["required"].flag { Button("Kosongkan pilihan") { value = field.kind == "multiple" ? .array([]) : .string(""); if field.kind == "choice" { choosing = false } } }
                    ForEach(Array(choices.filter { search.isEmpty || $0["label"].text.localizedCaseInsensitiveContains(search) }.enumerated()), id: \.offset) { _, option in
                        Button {
                            let selected = option["value"].text
                            if field.kind == "multiple" { let old = value.items.map(\.text); value = .array((old.contains(selected) ? old.filter { $0 != selected } : old + [selected]).map(JSONValue.string)) }
                            else { value = .string(selected); choosing = false }
                        } label: {
                            HStack { Text(option["label"].text); Spacer(); if value.text == option["value"].text || value.items.map(\.text).contains(option["value"].text) { Image(systemName: "checkmark") } }
                        }
                    }
                }
                .searchable(text: $search, prompt: "Cari pilihan").navigationTitle(field.raw["label"].text)
                .toolbar { Button("Selesai") { choosing = false } }
                .task(id: search) {
                    try? await Task.sleep(for: .milliseconds(350))
                    if (!field.raw["lookup"].text.isEmpty || (lookupAllowed && !search.isEmpty && !field.id.contains("-"))) && !Task.isCancelled {
                        var c = URLComponents(); c.queryItems = [URLQueryItem(name: "q", value: search)]
                        let lookup = field.raw["lookup"].text
                        let route = lookup.isEmpty ? path + "choices/" + field.id + "/?" : lookup + "&"
                        if let result = try? await model.api.call(route + (c.percentEncodedQuery ?? "")) {
                            var seen = Set<String>(); choices = (field.raw["choices"].items + result["results"].items).filter { seen.insert($0["value"].text).inserted }
                        }
                    }
                }
            }
        }
    }
}
