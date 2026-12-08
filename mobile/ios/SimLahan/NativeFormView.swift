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
    private var writable: Bool { schema["can_save"].flag }
    var body: some View {
        SlScroll(spacing: 14) {
            if schema != .null {
                SlScreenTitle(title: schema["title"].text)
                if !schema["readonly"].items.isEmpty {
                    VStack(alignment: .leading, spacing: 0) {
                        ForEach(Array(schema["readonly"].items.enumerated()), id: \.offset) { index, row in
                            if index > 0 { Rectangle().fill(SlColor.border).frame(height: 1).padding(.vertical, 10) }
                            if NativeGeo.isGeometry(row["value"]) {
                                Text(row["label"].text).font(SlType.labelMedium).foregroundStyle(SlColor.textMuted)
                                Button { readonlyGeometry = SharedGeometry(value: row["value"]) } label: { SlButtonLabel("Lihat di peta", icon: .map) }
                                    .buttonStyle(SlButtonStyle(kind: .outline)).padding(.top, 6)
                            } else { SlKeyValue(label: row["label"].text, value: row["value"].text) }
                        }
                    }.slCard()
                }
                ForEach(fields.filter { $0.kind != "hidden" }) { field in
                    if field.kind == "file" && field.raw["multiple_upload"].flag {
                        NativeAttachments(field: field, files: $attachments, readOnly: !writable || field.raw["disabled"].flag)
                    } else {
                        NativeFormField(field: field, value: Binding(get: { values[field.id] ?? .null }, set: { values[field.id] = $0 }), file: Binding(get: { attachments[field.id] }, set: { attachments[field.id] = $0 }), path: path, readOnly: !writable || field.raw["disabled"].flag)
                            .disabled((!writable || field.raw["disabled"].flag) && !["geometry", "file"].contains(field.kind))
                    }
                }
                ForEach(Array(schema["inlines"].items.enumerated()), id: \.offset) { _, inline in
                    if writable && inline["can_add"].flag {
                        Button { addInline(inline) } label: { SlButtonLabel("Tambah " + inline["label"].text, icon: .plus) }.buttonStyle(SlButtonStyle(kind: .outline, fullWidth: true))
                    }
                }
                ForEach(Array(schema["actions"].items.enumerated()), id: \.offset) { _, item in
                    Button(item["label"].text) { action = item["name"].text; Task { await load() } }.buttonStyle(SlButtonStyle(kind: .outline, fullWidth: true)).disabled(model.busy)
                }
                ForEach(Array(schema["workflows"].items.enumerated()), id: \.offset) { _, item in
                    NavigationLink(item["label"].text) { WorkflowView(path: item["path"].text) }.buttonStyle(SlButtonStyle(kind: .outline, fullWidth: true))
                }
                ForEach(Array(schema["downloads"].items.enumerated()), id: \.offset) { _, item in
                    if item["path"].text.contains("/foto-360/") { NativePanoramaButton(path: item["path"].text, title: schema["title"].text) }
                    else if item["transport"].text == "workflow" { NavigationLink { WorkflowView(path: item["path"].text) } label: { SlButtonLabel(item["label"].text, icon: .download) }.buttonStyle(SlButtonStyle(kind: .outline, fullWidth: true)) }
                    else {
                        Button { Task { await model.perform {
                            var c = URLComponents(); c.queryItems = [URLQueryItem(name: "path", value: item["path"].text)]
                            let response = try await model.api.call("rpc/?" + (c.percentEncodedQuery ?? ""))
                            downloaded = SharedDocument(url: try await model.api.download(response["download"].text))
                        } } } label: { SlButtonLabel(item["label"].text, icon: .download) }
                            .buttonStyle(SlButtonStyle(kind: .outline, fullWidth: true)).disabled(model.busy)
                    }
                }
                if !schema["errors"].items.isEmpty { SlMessage(text: schema["errors"].items.map(\.text).joined(separator: "\n"), failure: true) }
                if writable {
                    Button { Task { await save() } } label: { SlButtonLabel(action == nil ? "Simpan" : "Jalankan tindakan", icon: .check) }
                        .buttonStyle(SlButtonStyle(kind: .primary, fullWidth: true, minHeight: 48)).disabled(model.busy).accessibilityIdentifier("form.save")
                    Button { Task { await saveDraft() } } label: { SlButtonLabel("Simpan draf di perangkat", icon: .save) }
                        .buttonStyle(SlButtonStyle(kind: .outline, fullWidth: true)).disabled(model.busy)
                }
                if schema["can_delete"].flag {
                    Button { deleteConfirmation = true } label: { SlButtonLabel("Hapus data", icon: .trash) }
                        .buttonStyle(SlButtonStyle(kind: .danger, fullWidth: true)).disabled(model.busy)
                }
            }
        }
        .overlay {
            if deleteConfirmation {
                SlDialog(title: "Hapus data ini?", icon: .trash, dismiss: { deleteConfirmation = false }) {
                    Text("Data terkait akan diperiksa oleh server. Penghapusan yang berhasil tidak dapat dibatalkan dari aplikasi.")
                } actions: {
                    Button("Batal") { deleteConfirmation = false }.buttonStyle(SlLinkStyle())
                    Button("Hapus") { deleteConfirmation = false; Task { await model.perform { _ = try await model.api.call(path, method: "DELETE"); model.store.remove("draft:" + path); dismiss() } } }
                        .buttonStyle(SlButtonStyle(kind: .dangerFill)).disabled(model.busy)
                }
            }
        }
        .slChrome(route.resource.label)
        .onAppear { model.hideTabs = true }
        .onDisappear { model.hideTabs = false }
        .task { await load() }
        .sheet(item: $downloaded, onDismiss: { dismiss() }) { document in FileShare(url: document.url) }
        .fullScreenCover(item: $readonlyGeometry) { geometry in NativeMapView(initial: geometry.value, geometryType: geometry.value["type"].text, readOnly: true) { _ in readonlyGeometry = nil } }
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
    private var label: String { field.label + (field.raw["required"].flag ? " *" : "") }
    private var hasError: Bool { !field.raw["errors"].items.isEmpty }
    private var dateLabel: String {
        guard !value.text.isEmpty else { return "" }
        let formatter = DateFormatter(); formatter.locale = Locale(identifier: "id_ID")
        formatter.dateStyle = .long; formatter.timeStyle = field.kind == "date" ? .none : .short
        return formatter.string(from: date.wrappedValue)
    }
    @State private var datePicking = false
    var body: some View {
        VStack(alignment: .leading, spacing: 0) {
            switch field.kind {
            case "objects": NativeObjects(field: field, value: $value, readOnly: readOnly)
            case "signature": SignatureControl(value: $value, label: label)
            case "boolean": SlToggle(label: label, isOn: Binding(get: { value.flag }, set: { value = .bool($0) }))
            case "choice", "multiple":
                SlSelectBox(label: label, value: choiceLabel == "Pilih…" ? "" : choiceLabel) { choices = field.raw["choices"].items; choosing = true }
            case "password": SlTextField(label: label, text: text, secure: true, error: hasError, content: .password, autocapitalize: false)
            case "date", "datetime":
                SlSelectBox(label: label, value: dateLabel, placeholder: "Pilih tanggal", icon: .calendar) { datePicking = true }
                HStack(spacing: 0) {
                    if value.text.isEmpty { Button("Isi tanggal hari ini") { date.wrappedValue = Date() }.buttonStyle(SlLinkStyle(font: .sl(13, 600))) }
                    if !field.raw["required"].flag && !value.text.isEmpty { Button("Kosongkan tanggal") { value = .string("") }.buttonStyle(SlLinkStyle(font: .sl(13, 600))) }
                }
            case "multiline": SlTextField(label: label, text: text, multiline: true, error: hasError)
            case "number": SlTextField(label: label, text: text, error: hasError, keyboard: .decimalPad)
            case "file":
                SlFieldLabel(label)
                HStack(spacing: 8) {
                    Button { importing = true } label: { SlButtonLabel("Pilih berkas", icon: .paperclip) }.buttonStyle(SlButtonStyle(kind: .outline)).disabled(readOnly)
                    Button { if UIImagePickerController.isSourceTypeAvailable(.camera) { camera = true } else { model.error = "Kamera tidak tersedia. Gunakan pilihan berkas." } } label: { SlButtonLabel("Kamera", icon: .camera) }
                        .buttonStyle(SlButtonStyle(kind: .outline)).disabled(readOnly)
                }
                if let file {
                    HStack {
                        SlIcon(.paperclip, size: 16).foregroundStyle(SlColor.textMuted)
                        Text(file.pathExtension.uppercased() + " dipilih").font(SlType.bodySmall).foregroundStyle(SlColor.text)
                        Spacer()
                        Button("Lepaskan berkas") { self.file = nil }.buttonStyle(SlLinkStyle(color: SlColor.danger600, font: .sl(13, 600)))
                    }.padding(.top, 8)
                }
                if field.raw["accept"].text.contains("audio") || field.id.contains("voice") || field.id.contains("suara") { VoiceRecorderControl(file: $file).disabled(readOnly).padding(.top, 8) }
                if !field.raw["download"]["path"].text.isEmpty {
                    if field.raw["download"]["path"].text.contains("/foto-360/") { NativePanoramaButton(path: field.raw["download"]["path"].text, title: field.label).padding(.top, 8) }
                    else { NavigationLink { WorkflowView(path: field.raw["download"]["path"].text) } label: { SlButtonLabel("Buka lampiran tersimpan", icon: .download) }.buttonStyle(SlLinkStyle()) }
                }
            case "geometry":
                SlSelectBox(label: label, value: value.text.isEmpty ? "" : "Lokasi/batas bidang sudah diisi", placeholder: "Pilih di peta", icon: .map) { map = true }
            default: SlTextField(label: label, text: text, error: hasError)
            }
            if !field.raw["help"].text.isEmpty { SlHelp(field.raw["help"].text) }
            if hasError { SlFieldError(field.raw["errors"].items.map(\.text).joined(separator: "\n")) }
        }
        .frame(maxWidth: .infinity, alignment: .leading)
        .onAppear { choices = field.raw["choices"].items }
        .fileImporter(isPresented: $importing, allowedContentTypes: [.item]) { result in if case .success(let url) = result { imported(url) } else if case .failure(let error) = result { model.error = error.localizedDescription } }
        .sheet(isPresented: $camera) { CameraCapture { url in file = url; camera = false } }
        .fullScreenCover(isPresented: $map) { NativeMapView(initial: value, geometryType: field.raw["geometry_type"].text, readOnly: readOnly, canClear: !field.raw["required"].flag) { value = $0; map = false } }
        .sheet(isPresented: $datePicking) {
            SlFullScreen(title: field.label, subtitle: field.kind == "date" ? "Pilih tanggal" : "Pilih tanggal dan jam", close: { datePicking = false }) {
                VStack(spacing: 12) {
                    DatePicker(field.label, selection: date, displayedComponents: field.kind == "date" ? [.date] : [.date, .hourAndMinute])
                        .datePickerStyle(.graphical).labelsHidden().tint(SlColor.primary).environment(\.locale, Locale(identifier: "id_ID"))
                        .slCard()
                    Button { if value.text.isEmpty { date.wrappedValue = date.wrappedValue }; datePicking = false } label: { SlButtonLabel("Gunakan tanggal", icon: .check) }
                        .buttonStyle(SlButtonStyle(kind: .primary, fullWidth: true))
                }.padding(16)
            }
            .presentationDetents([.large])
        }
        .fullScreenCover(isPresented: $choosing) {
            SlFullScreen(title: field.raw["label"].text, subtitle: field.kind == "multiple" ? "Pilih satu atau lebih" : "Pilih satu", close: { choosing = false }) {
                VStack(spacing: 0) {
                    SlTextField(label: nil, text: $search, placeholder: "Cari pilihan", icon: .search, autocapitalize: false).padding(16)
                    ScrollView {
                        VStack(spacing: 8) {
                            if !field.raw["required"].flag {
                                Button { value = field.kind == "multiple" ? .array([]) : .string(""); if field.kind == "choice" { choosing = false } } label: {
                                    Text("Kosongkan pilihan").font(SlType.label).foregroundStyle(SlColor.danger600).frame(maxWidth: .infinity, alignment: .leading)
                                        .padding(.horizontal, 14).padding(.vertical, 12).contentShape(Rectangle())
                                }.buttonStyle(.plain)
                            }
                            ForEach(Array(choices.filter { search.isEmpty || $0["label"].text.localizedCaseInsensitiveContains(search) }.enumerated()), id: \.offset) { _, option in
                                let chosen = value.text == option["value"].text || value.items.map(\.text).contains(option["value"].text)
                                Button {
                                    let selected = option["value"].text
                                    if field.kind == "multiple" { let old = value.items.map(\.text); value = .array((old.contains(selected) ? old.filter { $0 != selected } : old + [selected]).map(JSONValue.string)) }
                                    else { value = .string(selected); choosing = false }
                                } label: {
                                    HStack {
                                        Text(option["label"].text).font(.sl(15, chosen ? 600 : 400)).foregroundStyle(chosen ? SlColor.brand800 : SlColor.text).multilineTextAlignment(.leading)
                                        Spacer()
                                        if chosen { SlIcon(.check, size: 18, stroke: 2.1).foregroundStyle(SlColor.primary) }
                                    }
                                    .padding(.horizontal, 14).padding(.vertical, 12)
                                    .background(RoundedRectangle(cornerRadius: SlSize.radius).fill(chosen ? SlColor.primarySoft : SlColor.surface))
                                    .overlay(RoundedRectangle(cornerRadius: SlSize.radius).stroke(chosen ? SlColor.brand100 : SlColor.border, lineWidth: 1))
                                    .contentShape(Rectangle())
                                }
                                .buttonStyle(.plain).accessibilityAddTraits(chosen ? [.isSelected] : [])
                            }
                        }.padding(.horizontal, 16).padding(.bottom, 16)
                    }
                    if field.kind == "multiple" {
                        Button { choosing = false } label: { SlButtonLabel("Selesai", icon: .check) }.buttonStyle(SlButtonStyle(kind: .primary, fullWidth: true)).padding(16)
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
        }
    }
}
