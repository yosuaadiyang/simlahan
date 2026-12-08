import SwiftUI

struct WorkflowView: View {
    @EnvironmentObject private var model: AppModel
    let path: String
    var initial: JSONValue = .null
    @State private var page: JSONValue = .null
    @State private var document: SharedDocument?
    @State private var mapOpen=false
    private func load() async {
        if initial != .null && page == .null { page = initial; return }
        await model.perform {
            var target = path
            for _ in 0..<6 {
                var c = URLComponents(); c.queryItems = [URLQueryItem(name: "path", value: target)]
                let result = try await model.api.call("workflow/?" + (c.percentEncodedQuery ?? ""), authenticated: model.authenticated)
                if !result["redirect"].text.isEmpty { target = result["redirect"].text; continue }
                if !result["download"].text.isEmpty { document = SharedDocument(url: try await model.api.download(result["download"].text)) }
                else { page = result }
                return
            }
            throw URLError(.httpTooManyRedirects)
        }
    }
    private var title: String { page["title"].text.isEmpty ? "SimLahan" : page["title"].text }
    var body: some View {
        SlScroll(spacing: 12) {
            SlScreenTitle(title: title)
            if page["map"] != .null {
                Button { mapOpen = true } label: { SlButtonLabel(page["map"]["left"] == .null ? "Buka peta & lapisan" : "Buka pembanding citra", icon: .map) }
                    .buttonStyle(SlButtonStyle(kind: .primary, fullWidth: true))
            }
            ForEach(Array(page["paragraphs"].items.enumerated()), id: \.offset) { _, paragraph in
                Text(paragraph.text).font(SlType.body).foregroundStyle(SlColor.text).textSelection(.enabled).frame(maxWidth: .infinity, alignment: .leading)
            }
            ForEach(Array(page["tables"].items.enumerated()), id: \.offset) { _, table in
                ScrollView(.horizontal) {
                    VStack(alignment: .leading, spacing: 0) {
                        ForEach(Array(table.items.enumerated()), id: \.offset) { index, row in
                            HStack(alignment: .top, spacing: 0) {
                                ForEach(Array(row.items.enumerated()), id: \.offset) { _, cell in
                                    Text(cell.text).font(index == 0 ? SlType.labelMedium : SlType.bodySmall).foregroundStyle(index == 0 ? SlColor.gray700 : SlColor.text)
                                        .frame(minWidth: 100, maxWidth: 220, alignment: .leading).padding(.horizontal, 8)
                                }
                            }
                            .padding(.vertical, 10).padding(.horizontal, 6)
                            .background(index == 0 ? SlColor.gray50 : SlColor.surface)
                            if index < table.items.count - 1 { Rectangle().fill(SlColor.border).frame(height: 1) }
                        }
                    }
                }
                .background(SlColor.surface)
                .clipShape(RoundedRectangle(cornerRadius: SlSize.radiusLg))
                .overlay(RoundedRectangle(cornerRadius: SlSize.radiusLg).stroke(SlColor.border, lineWidth: 1))
            }
            ForEach(Array(page["forms"].items.enumerated()), id: \.offset) { _, form in
                NavigationLink(form["title"].text.isEmpty ? "Lanjutkan" : form["title"].text) { WorkflowFormView(form: form) }
                    .buttonStyle(SlButtonStyle(kind: .primary, fullWidth: true))
            }
            ForEach(Array(page["links"].items.enumerated()), id: \.offset) { _, link in
                NavigationLink { WorkflowView(path: link["path"].text) } label: { SlListRow(title: link["label"].text) }.buttonStyle(.plain)
            }
            ForEach(Array(page["external_links"].items.enumerated()), id: \.offset) { _, link in
                if link["url"].text.hasPrefix("https://"), let url = URL(string: link["url"].text) {
                    Link(destination: url) { SlButtonLabel(link["label"].text, icon: .external).frame(maxWidth: .infinity, alignment: .leading) }.buttonStyle(SlLinkStyle())
                }
            }
            if !page["detail"].text.isEmpty { Text(page["detail"].text).font(SlType.body).foregroundStyle(SlColor.text).frame(maxWidth: .infinity, alignment: .leading) }
            Button { Task { await load() } } label: { SlButtonLabel("Segarkan halaman", icon: .refresh) }.buttonStyle(SlLinkStyle()).disabled(model.busy)
        }
        .slChrome(page["title"].text.isEmpty ? "Layanan" : page["title"].text)
        .task { await load() }
        .refreshable { await load() }.sheet(item: $document) { FileShare(url: $0.url) }
        .fullScreenCover(isPresented: $mapOpen) { NativeMapWorkspace(config: page["map"]) }
    }
}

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
            else { resultPath = result["redirect"].text.isEmpty ? target : result["redirect"].text; finished = true }
        }
    }
    var body: some View {
        SlScroll(spacing: 14) {
            SlScreenTitle(title: form["title"].text.isEmpty ? "Lengkapi isian" : form["title"].text)
            ForEach(fields.filter { $0.kind != "hidden" && NativePayload.visible($0.raw, values: values) }) { field in
                if field.kind == "file" && field.raw["multiple_upload"].flag {
                    NativeAttachments(field: field, files: $attachments, readOnly: field.raw["disabled"].flag)
                } else {
                    NativeFormField(field: field, value: Binding(get: { values[field.id] ?? .null }, set: { values[field.id] = $0 }), file: Binding(get: { attachments[field.id] }, set: { attachments[field.id] = $0 }), path: "workflow/", lookupAllowed: false)
                        .disabled(field.raw["disabled"].flag)
                }
            }
            Button { Task { await submit() } } label: { SlButtonLabel(form["title"].text.isEmpty ? "Kirim" : form["title"].text, icon: form["emergency"].flag ? .sos : .send) }
                .buttonStyle(SlButtonStyle(kind: form["emergency"].flag ? .dangerFill : .primary, fullWidth: true, minHeight: 48)).disabled(model.busy)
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
