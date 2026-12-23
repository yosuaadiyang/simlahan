import SwiftUI
import UniformTypeIdentifiers
import UIKit

/// Formulir data: Form sistem bergrup, "Simpan" di bilah navigasi, hapus lewat lembar konfirmasi.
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
        await model.performWhenIdle {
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
                UINotificationFeedbackGenerator().notificationOccurred(.success)
                if downloaded == nil { dismiss() }
            } catch let e as APIError where e.status == 400 && !e.payload["fields"].items.isEmpty {
                schema = .object(schema.dictionary.merging(e.payload.dictionary) { _, v in v })
                fields = schema["fields"].items.map { NativeField(raw: $0) }
                model.error = "Periksa isian yang ditandai."
                UINotificationFeedbackGenerator().notificationOccurred(.error)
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
    private var writable: Bool { schema["can_save"].flag }
    private var hasTools: Bool { !schema["actions"].items.isEmpty || !schema["workflows"].items.isEmpty || !schema["downloads"].items.isEmpty }
    var body: some View {
        Form {
            if schema != .null {
                Section {
                    Text(schema["title"].text.isEmpty ? route.resource.label : schema["title"].text)
                        .font(.title3.weight(.semibold)).foregroundStyle(SlColor.text).accessibilityAddTraits(.isHeader)
                        .accessibilityIdentifier("form.title")
                    ForEach(Array(schema["readonly"].items.enumerated()), id: \.offset) { _, row in
                        if NativeGeo.isGeometry(row["value"]) {
                            Button { readonlyGeometry = SharedGeometry(value: row["value"]) } label: {
                                HStack {
                                    VStack(alignment: .leading, spacing: 2) {
                                        Text(row["label"].text).font(.footnote).foregroundStyle(SlColor.textMuted)
                                        Text("Lihat di peta").foregroundStyle(SlColor.link)
                                    }
                                    Spacer()
                                    Image(systemName: "map").foregroundStyle(SlColor.link)
                                }
                            }
                        } else { SlKeyValue(label: row["label"].text, value: row["value"].text) }
                    }
                }
                ForEach(fields.filter { $0.kind != "hidden" }) { field in
                    let locked = !writable || field.raw["disabled"].flag
                    if field.kind == "file" && field.raw["multiple_upload"].flag {
                        NativeAttachments(field: field, files: $attachments, readOnly: locked)
                    } else {
                        NativeFormField(field: field, value: Binding(get: { values[field.id] ?? .null }, set: { values[field.id] = $0 }), file: Binding(get: { attachments[field.id] }, set: { attachments[field.id] = $0 }), path: path, readOnly: locked)
                            .disabled(locked && !["geometry", "file"].contains(field.kind))
                    }
                }
                let inlines = schema["inlines"].items.filter { writable && $0["can_add"].flag }
                if !inlines.isEmpty {
                    Section {
                        ForEach(Array(inlines.enumerated()), id: \.offset) { _, inline in
                            Button { addInline(inline) } label: { Label("Tambah " + inline["label"].text, systemImage: "plus.circle.fill") }
                        }
                    }
                }
                if hasTools {
                    Section("Tindakan & dokumen") {
                        ForEach(Array(schema["actions"].items.enumerated()), id: \.offset) { _, item in
                            Button { action = item["name"].text; Task { await load() } } label: { Label(item["label"].text, systemImage: "bolt") }.disabled(model.busy)
                        }
                        ForEach(Array(schema["workflows"].items.enumerated()), id: \.offset) { _, item in
                            NavigationLink { WorkflowView(path: item["path"].text) } label: { Label(item["label"].text, systemImage: "doc.text") }
                        }
                        ForEach(Array(schema["downloads"].items.enumerated()), id: \.offset) { _, item in
                            if item["path"].text.contains("/foto-360/") { NativePanoramaButton(path: item["path"].text, title: schema["title"].text) }
                            else if item["transport"].text == "workflow" { NavigationLink { WorkflowView(path: item["path"].text) } label: { Label(item["label"].text, systemImage: "arrow.down.doc") } }
                            else {
                                Button { Task { await model.perform {
                                    var c = URLComponents(); c.queryItems = [URLQueryItem(name: "path", value: item["path"].text)]
                                    let response = try await model.api.call("rpc/?" + (c.percentEncodedQuery ?? ""))
                                    downloaded = SharedDocument(url: try await model.api.download(response["download"].text))
                                } } } label: { Label(item["label"].text, systemImage: "arrow.down.doc") }
                                    .disabled(model.busy)
                            }
                        }
                    }
                    .textCase(nil)
                }
                if !schema["errors"].items.isEmpty {
                    Section {
                        Label(schema["errors"].items.map(\.text).joined(separator: "\n"), systemImage: "exclamationmark.triangle.fill")
                            .foregroundStyle(SlColor.danger600)
                    }
                }
                if writable {
                    Section {
                        Button { Task { await saveDraft() } } label: { Label("Simpan draf di perangkat", systemImage: "square.and.arrow.down") }
                            .disabled(model.busy)
                    } footer: {
                        Text("Draf disimpan terenkripsi pada perangkat ini, tanpa lampiran dan kata sandi.")
                    }
                }
                if schema["can_delete"].flag {
                    Section {
                        Button(role: .destructive) { deleteConfirmation = true } label: { Label("Hapus data", systemImage: "trash") }
                            .disabled(model.busy)
                    }
                }
            }
        }
        .overlay { if schema == .null && model.error.isEmpty { ProgressView() } }
        .scrollDismissesKeyboard(.interactively)
        .toolbar {
            if writable {
                ToolbarItem(placement: .confirmationAction) {
                    Button(action == nil ? "Simpan" : "Jalankan") { Task { await save() } }
                        .fontWeight(.semibold).disabled(model.busy).accessibilityIdentifier("form.save")
                }
            }
        }
        .confirmationDialog("Hapus data ini?", isPresented: $deleteConfirmation, titleVisibility: .visible) {
            Button("Hapus", role: .destructive) {
                Task { await model.perform { _ = try await model.api.call(path, method: "DELETE"); model.store.remove("draft:" + path); model.notice = "Data berhasil dihapus."; dismiss() } }
            }
            Button("Batal", role: .cancel) {}
        } message: {
            Text("Data terkait akan diperiksa oleh server. Penghapusan yang berhasil tidak dapat dibatalkan dari aplikasi.")
        }
        .slChrome(route.id == nil ? "Data baru" : route.resource.label)
        .toolbar(.hidden, for: .tabBar)
        .task { await load() }
        .sheet(item: $downloaded, onDismiss: { dismiss() }) { document in FileShare(url: document.url) }
        .fullScreenCover(item: $readonlyGeometry) { geometry in NativeMapView(initial: geometry.value, geometryType: geometry.value["type"].text, readOnly: true) { _ in readonlyGeometry = nil } }
    }
}

/// Judul bagian isian; tanda bintang wajib merah.
func slFieldHeader(_ label: String) -> Text {
    if label.hasSuffix(" *") { return Text(String(label.dropLast(2))) + Text(" *").foregroundColor(SlColor.danger600) }
    return Text(label)
}

/// Satu isian = satu bagian Form: judul isian di atas, kontrol di baris, keterangan/galat di bawah.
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
    private var selectedLabels: String {
        let labels = choices.filter { option in
            field.kind == "multiple" ? value.items.map(\.text).contains(option["value"].text) : value.text == option["value"].text
        }.map { $0["label"].text }
        return labels.joined(separator: labels.contains { $0.contains(",") } ? "\n" : ", ")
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
    private var errors: String { field.raw["errors"].items.map(\.text).joined(separator: "\n") }
    private var help: String { field.raw["help"].text }
    /// Saklar dan isian bertabel menaruh judulnya di dalam baris.
    private var headerInRow: Bool { field.kind == "boolean" }
    private var downloadPath: String { field.raw["download"]["path"].text }
    var body: some View {
        Section {
            if field.kind == "objects" { NativeObjects(field: field, value: $value, readOnly: readOnly) } else { decoratedRow }
            if field.kind == "file" && !downloadPath.isEmpty {
                if downloadPath.contains("/foto-360/") { NativePanoramaButton(path: downloadPath, title: field.title) }
                else { NavigationLink { WorkflowView(path: downloadPath) } label: { Label("Buka lampiran tersimpan", systemImage: "doc") } }
            }
        } header: {
            if !headerInRow { slFieldHeader(field.label) }
        } footer: {
            if !help.isEmpty || !errors.isEmpty {
                VStack(alignment: .leading, spacing: 4) {
                    if !errors.isEmpty { Label(errors, systemImage: "exclamationmark.circle.fill").foregroundStyle(SlColor.danger600) }
                    if !help.isEmpty { Text(help) }
                }
            }
        }
        .textCase(nil)
    }

    private var decoratedRow: some View {
            row
                .onAppear { if choices.isEmpty { choices = field.raw["choices"].items } }
                .fileImporter(isPresented: $importing, allowedContentTypes: [.item]) { result in
                    if case .success(let url) = result { imported(url) } else if case .failure(let error) = result { model.error = error.localizedDescription }
                }
                .sheet(isPresented: $camera) { CameraCapture { url in file = url; camera = false }.ignoresSafeArea() }
                .fullScreenCover(isPresented: $map) { NativeMapView(initial: value, geometryType: field.raw["geometry_type"].text, readOnly: readOnly, canClear: !field.raw["required"].flag) { value = $0; map = false } }
                .sheet(isPresented: $choosing) { chooser }
    }

    @ViewBuilder private var row: some View {
        switch field.kind {
        case "signature": SignatureControl(value: $value, label: field.title)
        case "boolean":
            Toggle(isOn: Binding(get: { value.flag }, set: { value = .bool($0) })) { slFieldHeader(field.label) }.tint(SlColor.primary)
        case "choice", "multiple":
            Button { choices = choices.isEmpty ? field.raw["choices"].items : choices; search = ""; choosing = true } label: {
                HStack {
                    Text(selectedLabels.isEmpty ? (value.text.isEmpty || field.kind == "multiple" ? "Pilih…" : value.text) : selectedLabels)
                        .foregroundStyle(selectedLabels.isEmpty && (value.text.isEmpty || field.kind == "multiple") ? SlColor.textSubtle : SlColor.text)
                        .multilineTextAlignment(.leading)
                    Spacer(minLength: 8)
                    Image(systemName: "chevron.up.chevron.down").font(.footnote.weight(.semibold)).foregroundStyle(SlColor.textMuted)
                }
                .contentShape(Rectangle())
            }
            .accessibilityLabel(field.title + ", " + (selectedLabels.isEmpty ? "Pilih" : selectedLabels))
        case "password":
            SecureField("", text: text, prompt: Text("Kata sandi")).textContentType(.password).accessibilityLabel(field.title)
        case "date", "datetime":
            if value.text.isEmpty {
                Button { date.wrappedValue = Date() } label: {
                    HStack { Text(field.kind == "date" ? "Tambahkan tanggal" : "Tambahkan tanggal dan jam"); Spacer(); Image(systemName: "calendar") }
                }
                .accessibilityLabel(field.title + ", kosong. Ketuk untuk mengisi hari ini.")
            } else {
                HStack {
                    DatePicker(field.title, selection: date, displayedComponents: field.kind == "date" ? [.date] : [.date, .hourAndMinute])
                        .labelsHidden().environment(\.locale, Locale(identifier: "id_ID"))
                    Spacer(minLength: 0)
                    if !field.raw["required"].flag {
                        Button { value = .string("") } label: { Image(systemName: "xmark.circle.fill").foregroundStyle(SlColor.textSubtle) }
                            .buttonStyle(.borderless).accessibilityLabel("Kosongkan tanggal")
                    }
                }
            }
        case "email", "url", "tel":
            TextField("", text: text, prompt: Text(field.raw["placeholder"].text))
                .keyboardType(field.kind == "email" ? .emailAddress : field.kind == "url" ? .URL : .phonePad)
                .textContentType(field.kind == "email" ? .emailAddress : field.kind == "url" ? .URL : .telephoneNumber)
                .textInputAutocapitalization(.never).autocorrectionDisabled().accessibilityLabel(field.title)
        case "multiline":
            TextField("", text: text, prompt: Text("Tulis di sini"), axis: .vertical).lineLimit(3...10).accessibilityLabel(field.title)
        case "number":
            TextField("", text: text, prompt: Text("0")).keyboardType(.decimalPad).accessibilityLabel(field.title)
        case "file":
            VStack(alignment: .leading, spacing: 12) {
                if let file {
                    HStack(spacing: 10) {
                        Image(systemName: "doc.fill").foregroundStyle(SlColor.primary)
                        Text(file.pathExtension.uppercased() + " dipilih").foregroundStyle(SlColor.text)
                        Spacer()
                        if !readOnly { Button("Lepaskan", role: .destructive) { self.file = nil } }
                    }
                }
                if !readOnly {
                    Menu {
                        Button { importing = true } label: { Label("Pilih berkas", systemImage: "folder") }
                        Button { if UIImagePickerController.isSourceTypeAvailable(.camera) { camera = true } else { model.error = "Kamera tidak tersedia. Gunakan pilihan berkas." } } label: { Label("Ambil foto", systemImage: "camera") }
                    } label: { Label(file == nil ? "Tambahkan lampiran" : "Ganti lampiran", systemImage: "paperclip") }
                    if field.raw["accept"].text.contains("audio") || field.id.contains("voice") || field.id.contains("suara") { VoiceRecorderControl(file: $file) }
                } else if file == nil {
                    Text("Belum ada lampiran baru.").foregroundStyle(SlColor.textMuted)
                }
            }
            .buttonStyle(.borderless)
            .padding(.vertical, 4)
        case "geometry":
            Button { map = true } label: {
                HStack {
                    Label(value.text.isEmpty ? (readOnly ? "Lihat peta" : "Pilih di peta") : "Lokasi/batas bidang sudah diisi",
                          systemImage: value.text.isEmpty ? "map" : "checkmark.circle.fill")
                        .foregroundStyle(value.text.isEmpty ? SlColor.link : SlColor.text)
                    Spacer()
                    Image(systemName: "chevron.right").font(.footnote.weight(.semibold)).foregroundStyle(SlColor.textSubtle)
                }
            }
        default:
            TextField("", text: text, prompt: Text(field.raw["placeholder"].text)).accessibilityLabel(field.title)
        }
    }

    /// Pemilih daftar: lembar sistem dengan pencarian, tanda centang, dan pencarian server bila tersedia.
    private var chooser: some View {
        NavigationStack {
            List {
                if !field.raw["required"].flag {
                    Section {
                        Button(role: .destructive) { value = field.kind == "multiple" ? .array([]) : .string(""); if field.kind == "choice" { choosing = false } } label: { Text("Kosongkan pilihan") }
                    }
                }
                Section {
                    ForEach(Array(choices.filter { search.isEmpty || $0["label"].text.localizedCaseInsensitiveContains(search) }.enumerated()), id: \.offset) { _, option in
                        let chosen = value.text == option["value"].text || value.items.map(\.text).contains(option["value"].text)
                        Button {
                            let selected = option["value"].text
                            if field.kind == "multiple" { let old = value.items.map(\.text); value = .array((old.contains(selected) ? old.filter { $0 != selected } : old + [selected]).map(JSONValue.string)) }
                            else { value = .string(selected); choosing = false }
                        } label: {
                            HStack {
                                Text(option["label"].text).foregroundStyle(SlColor.text).multilineTextAlignment(.leading)
                                Spacer()
                                if chosen { Image(systemName: "checkmark").fontWeight(.semibold).foregroundStyle(SlColor.primary) }
                            }
                            .contentShape(Rectangle())
                        }
                        .accessibilityAddTraits(chosen ? [.isSelected] : [])
                    }
                }
            }
            .listStyle(.insetGrouped)
            .overlay { if choices.isEmpty { ContentUnavailableView.search(text: search) } }
            .searchable(text: $search, placement: .navigationBarDrawer(displayMode: .always), prompt: "Cari pilihan")
            .navigationTitle(field.title)
            .navigationBarTitleDisplayMode(.inline)
            .toolbar {
                ToolbarItem(placement: field.kind == "multiple" ? .confirmationAction : .cancellationAction) {
                    Button(field.kind == "multiple" ? "Selesai" : "Tutup") { choosing = false }.fontWeight(field.kind == "multiple" ? .semibold : .regular)
                }
            }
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
        .presentationDetents([.medium, .large])
        .presentationDragIndicator(.visible)
    }
}
