import SwiftUI

extension JSONValue {
    /// Formulir bertahap satu-satunya di halaman (LoI): langsung dibuka tanpa daftar pengantar.
    var guidedForm: JSONValue? {
        let guided = self["forms"].items.filter { !$0["steps"].items.isEmpty }
        return guided.count == 1 ? guided[0] : nil
    }
}

/// Halaman layanan (alur portal) sebagai daftar bergrup native, atau layar khusus bila server menandainya
/// (peta kawasan, formulir bertahap).
struct WorkflowView: View {
    @EnvironmentObject private var model: AppModel
    var initial: JSONValue = .null
    @State private var path: String
    @State private var page: JSONValue = .null
    @State private var kawasan: KawasanData?
    @State private var document: SharedDocument?
    @State private var mapOpen=false
    init(path: String, initial: JSONValue = .null) { _path = State(initialValue: path); self.initial = initial }
    private func load() async {
        if initial != .null && page == .null { page = initial; return }
        // Isian yang sedang dikerjakan tidak dimuat ulang saat layarnya tampil kembali, begitu juga
        // hasil kiriman tanpa alamat: nomor dan PIN pelacakan hanya diberikan server sekali.
        if page.guidedForm != nil || path.isEmpty { return }
        await model.performWhenIdle { try await show(try await model.openPage(path)) }
    }
    private func show(_ result: AppModel.Page) async throws {
        switch result {
        case .file(let url): document = SharedDocument(url: url)
        case .content(let content, let target):
            var map: KawasanData?
            if content["screen"]["name"].text == "kawasan-map" {
                // Tanpa lot (atau server lama) halaman ringkasnya yang tampil.
                do { let data = KawasanData(try await model.pageData(content["screen"]["data"].text)); map = data.lots.isEmpty ? nil : data }
                catch is APIError { map = nil }
            }
            path = target; page = content; kawasan = map
        }
    }
    private var title: String { page["title"].text.isEmpty ? "SimLahan" : page["title"].text }
    var body: some View {
        // ZStack, bukan Group: pemuatan di bawah harus sekali saja walau isi layarnya berganti.
        ZStack {
            if let kawasan { KawasanView(data: kawasan, focus: page["screen"]["focus"].text) }
            else if let form = page.guidedForm {
                WorkflowStepsView(form: form) { result in Task { await model.performWhenIdle { try await show(result) } } }
            } else { content }
        }
        .task { await load() }
        .sheet(item: $document) { FileShare(url: $0.url) }
    }
    /// Tindakan samping formulir bertahap tidak berdiri sendiri sebagai formulir.
    private var forms: [JSONValue] { page["forms"].items.filter { !$0["extra"].flag } }
    private var content: some View {
        List {
            Section {
                Text(title).font(.title3.weight(.semibold)).foregroundStyle(SlColor.text).accessibilityAddTraits(.isHeader)
                if page["map"] != .null {
                    Button { mapOpen = true } label: { Label(page["map"]["left"] == .null ? "Buka peta & lapisan" : "Buka pembanding citra", systemImage: "map") }
                }
                ForEach(Array(page["paragraphs"].items.enumerated()), id: \.offset) { _, paragraph in
                    Text(paragraph.text).foregroundStyle(SlColor.text).textSelection(.enabled)
                }
                if !page["detail"].text.isEmpty { Text(page["detail"].text).foregroundStyle(SlColor.text).textSelection(.enabled) }
            }
            ForEach(Array(page["tables"].items.enumerated()), id: \.offset) { _, table in
                Section {
                    ScrollView(.horizontal) {
                        Grid(alignment: .leading, horizontalSpacing: 16, verticalSpacing: 0) {
                            ForEach(Array(table.items.enumerated()), id: \.offset) { index, row in
                                GridRow {
                                    ForEach(Array(row.items.enumerated()), id: \.offset) { _, cell in
                                        Text(cell.text).font(index == 0 ? .footnote.weight(.semibold) : .subheadline)
                                            .foregroundStyle(index == 0 ? SlColor.textMuted : SlColor.text)
                                            .frame(minWidth: 90, maxWidth: 220, alignment: .leading)
                                            .textSelection(.enabled)
                                    }
                                }
                                .padding(.vertical, 9)
                                if index < table.items.count - 1 { Divider() }
                            }
                        }
                        .padding(.vertical, 2)
                    }
                    .scrollIndicators(.visible)
                }
            }
            if !forms.isEmpty {
                Section {
                    ForEach(Array(forms.enumerated()), id: \.offset) { _, form in
                        NavigationLink { WorkflowFormView(form: form) } label: { Label(form["title"].text.isEmpty ? "Lanjutkan" : form["title"].text, systemImage: "square.and.pencil") }
                    }
                }
            }
            if !page["links"].items.isEmpty {
                Section {
                    ForEach(Array(page["links"].items.enumerated()), id: \.offset) { _, link in
                        NavigationLink { WorkflowView(path: link["path"].text) } label: { Text(link["label"].text).foregroundStyle(SlColor.text) }
                    }
                }
            }
            let external = page["external_links"].items.filter { $0["url"].text.hasPrefix("https://") && URL(string: $0["url"].text) != nil }
            if !external.isEmpty {
                Section("Sumber resmi terkait") {
                    ForEach(Array(external.enumerated()), id: \.offset) { _, link in
                        Link(destination: URL(string: link["url"].text)!) {
                            HStack { Text(link["label"].text).foregroundStyle(SlColor.link); Spacer(); Image(systemName: "arrow.up.right").font(.footnote.weight(.semibold)).foregroundStyle(SlColor.textMuted) }
                        }
                    }
                }
                .textCase(nil)
            }
        }
        .listStyle(.insetGrouped)
        .overlay { if page == .null && document == nil && !model.busy && !model.error.isEmpty { ContentUnavailableView("Halaman belum dapat dimuat", systemImage: "wifi.exclamationmark", description: Text("Tarik ke bawah untuk mencoba lagi.")) } }
        .overlay { if page == .null && model.busy { ProgressView() } }
        .slChrome(page["title"].text.isEmpty ? "Layanan" : page["title"].text)
        .refreshable { await load() }
        .fullScreenCover(isPresented: $mapOpen) { NativeMapWorkspace(config: page["map"]) }
    }
}

let extraAttachedNotice = "Berkas dibuat dan dilampirkan ke isian."

/// Tombol tindakan samping di dalam formulir.
struct WorkflowExtras: View {
    @EnvironmentObject private var model: AppModel
    let extras: [JSONValue]
    let run: (JSONValue) -> Void
    var body: some View {
        if !extras.isEmpty {
            Section {
                ForEach(Array(extras.enumerated()), id: \.offset) { _, extra in
                    Button { run(extra) } label: {
                        Label(extra["label"].text.isEmpty ? extra["title"].text : extra["label"].text, systemImage: extra["attach"].text.isEmpty ? "arrow.down.doc" : "paperclip")
                    }
                    .disabled(model.busy)
                }
            }
        }
    }
}

/// Isian alur layanan/komando: Form sistem dengan tombol kirim tetap di bawah.
struct WorkflowFormView: View {
    @EnvironmentObject private var model: AppModel
    let form: JSONValue
    var command = false
    var inheritedFiles: [String: URL] = [:]
    @State private var values: [String: JSONValue] = [:]
    @State private var attachments: [String: URL] = [:]
    @State private var result: JSONValue = .null
    @State private var resultPath = ""
    @State private var finished = false
    @State private var document: SharedDocument?
    private var fields: [NativeField] { form["fields"].items.map { NativeField(raw: $0) } }
    /// Tindakan samping (unduh surat, buat peta): formulir tetap terbuka.
    private func run(_ extra: JSONValue) async {
        await model.perform {
            let file = try await model.runExtra(extra, fields: form["fields"].items, values: values)
            let target = extra["attach"].text
            if target.isEmpty { document = SharedDocument(url: file) } else { attachments[target] = file; model.notice = extraAttachedNotice }
        }
    }
    private func submit() async {
        await model.perform {
            var data = NativePayload.build(fields: form["fields"].items, values: values).dictionary
            if !form["submit"]["name"].text.isEmpty { data[form["submit"]["name"].text] = form["submit"]["value"] }
            var target = form["path"].text
            let method = form["method"].text
            if method == "GET" {
                var url = URLComponents(string: target)!
                url.queryItems = (url.queryItems ?? []) + data.flatMap { key, value -> [URLQueryItem] in
                    if case .array(let items) = value { return items.map { URLQueryItem(name: key, value: $0.text) } }
                    return [URLQueryItem(name: key, value: value.text)]
                }
                target = url.string!
            }
            var c = URLComponents(); c.queryItems = [URLQueryItem(name: "path", value: target)]
            if command, let url = URLComponents(string: target) { c.queryItems = [URLQueryItem(name: "path", value: url.path)] + (url.queryItems ?? []) }
            let visible = Set(form["fields"].items.filter { NativePayload.visible($0, values: values) }.map { $0["name"].text })
            let files = attachments.filter { visible.contains($0.key.components(separatedBy: "\u{001f}")[0]) }
            do { result = try await model.api.call((command ? "rpc/?" : "workflow/?") + (c.percentEncodedQuery ?? ""), method: method, body: method == "POST" ? .object(data) : nil, files: method == "POST" ? files : [:], authenticated: model.authenticated) }
            catch let error as URLError where command && form["offline_safe"].flag {
                guard [.notConnectedToInternet, .timedOut, .networkConnectionLost, .cannotConnectToHost].contains(error.code) else { throw error }
                try model.queueCommand(path: target, title: form["title"].text, data: .object(data), files: files)
                model.notice = form["emergency"].flag ? "SOS BELUM terkirim. Periksa jaringan atau hubungi koordinator langsung. SOS disimpan dalam antrean perangkat." : "Laporan belum terkirim. Kirim antrean saat jaringan kembali tersedia."
                return
            }
            catch let e as APIError where !e.payload["paragraphs"].items.isEmpty { result = e.payload }
            if !result["download"].text.isEmpty { document = SharedDocument(url: try await model.api.download(result["download"].text)) }
            else { resultPath = result["redirect"].text.isEmpty ? (method == "POST" ? "" : target) : result["redirect"].text; finished = true }
        }
    }
    private var emergency: Bool { form["emergency"].flag }
    private var submitTitle: String { form["title"].text.isEmpty ? "Kirim" : form["title"].text }
    var body: some View {
        Form {
            ForEach(fields.filter { $0.kind != "hidden" && NativePayload.visible($0.raw, values: values) }) { field in
                if field.kind == "file" && field.raw["multiple_upload"].flag {
                    NativeAttachments(field: field, files: $attachments, readOnly: field.raw["disabled"].flag)
                } else {
                    NativeFormField(field: field, value: Binding(get: { values[field.id] ?? .null }, set: { values[field.id] = $0 }), file: Binding(get: { attachments[field.id] }, set: { attachments[field.id] = $0 }), path: "workflow/", lookupAllowed: false)
                        .disabled(field.raw["disabled"].flag)
                }
            }
            WorkflowExtras(extras: form["extras"].items) { extra in Task { await run(extra) } }
        }
        .scrollDismissesKeyboard(.interactively)
        .safeAreaInset(edge: .bottom, spacing: 0) {
            Button { Task { await submit() } } label: {
                Label(submitTitle, systemImage: emergency ? "sos" : "paperplane.fill").font(.headline).frame(maxWidth: .infinity)
            }
            .buttonStyle(.borderedProminent).controlSize(.large).tint(emergency ? SlColor.danger600 : SlColor.primary)
            .disabled(model.busy).accessibilityIdentifier("workflow.submit")
            .padding(.horizontal, 16).padding(.vertical, 10)
            .background(.bar)
        }
        .slChrome(form["title"].text.isEmpty ? "Isian" : form["title"].text)
        .task {
            guard values.isEmpty else { return }
            values = Dictionary(uniqueKeysWithValues: fields.map { ($0.id, command && $0.id == "client_id" ? .string(UUID().uuidString) : $0.raw["value"]) })
            if form["reuse_files"].flag { attachments = inheritedFiles }
            if command && values["waktu"] != nil { values["waktu"] = .string(ISO8601DateFormatter().string(from: Date())) }
        }
        .navigationDestination(isPresented: $finished) {
            if command { CommandResultView(data: result, title: form["title"].text, files: attachments) }
            else { WorkflowView(path: resultPath, initial: result["redirect"].text.isEmpty ? result : .null) }
        }
        .sheet(item: $document) { FileShare(url: $0.url) }
    }
}
