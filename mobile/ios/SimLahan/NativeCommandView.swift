import SwiftUI

struct NativeCommandView: View {
    @EnvironmentObject private var model: AppModel
    @State private var config: JSONValue = .null
    @State private var deleting: JSONValue = .null
    var body: some View {
        List {
            if config["perms"]["live"].flag { Section { LivePositionControl(path: config["urls"]["position"].text) } }
            if model.outboxCount > 0 {
                Section("Belum terkirim") {
                    Text("\(model.outboxCount) laporan dalam antrean perangkat.")
                    Button("Kirim antrean") { Task { await model.sendOutbox() } }.disabled(model.busy)
                }
            }
            ForEach(Array(model.outboxItems().enumerated()), id: \.offset) { _, item in
                Section(item["title"].text) {
                    Text(item["data"]["judul"].text)
                    Button("Kirim laporan ini") { Task { await model.sendOutbox(id: item["id"].text) } }.disabled(model.busy)
                    Button("Hapus dari antrean", role: .destructive) { deleting = item }.disabled(model.busy)
                }
            }
            if config["perms"]["chat"].flag { Section { NavigationLink { CommandChatView(config: config) } label: { Label("Chat tim", systemImage: "bubble.left.and.bubble.right") } } }
            Section("Laporan & tindakan") {
                ForEach(Array(config["forms"].items.enumerated()), id: \.offset) { _, form in
                    NavigationLink { WorkflowFormView(form: form, command: true) } label: {
                        Text(form["title"].text).foregroundStyle(form["emergency"].flag ? .red : forest)
                    }
                }
            }
            Section("Informasi & pekerjaan") {
                ForEach(Array(config["reads"].items.enumerated()), id: \.offset) { _, entry in
                    NavigationLink(entry["label"].text) {
                        if entry["form"] != .null { WorkflowFormView(form:entry["form"],command:true) }
                        else { CommandReadView(entry: entry) }
                    }
                }
            }
            Section("Peta & lapisan") {
                ForEach(Array(config["maps"].items.enumerated()), id: \.offset) { _, entry in
                    NavigationLink(entry["label"].text) { CommandReadView(entry: entry) }
                }
            }
        }
        .navigationTitle("Pusat komando")
        .confirmationDialog("Hapus laporan belum terkirim beserta lampiran lokalnya?", isPresented: Binding(get: { deleting != .null }, set: { if !$0 { deleting = .null } })) { Button("Hapus laporan", role: .destructive) { let id = deleting["id"].text; Task { await model.discardOutbox(id: id) }; deleting = .null } }

        .task { await model.perform { config = JSONValue.parse(model.store.get("command") ?? "null")
            do { config = try await model.api.call("command/"); try model.store.put("command", config.text) }
            catch let error as URLError { if config == .null { throw error }; model.notice = "Mode luring. Laporan tersimpan dalam antrean sampai dikirim kembali." }
            model.outboxCount = JSONValue.parse(model.store.get("outbox") ?? "[]").items.count } }
    }
}

struct CommandReadView: View {
    @EnvironmentObject private var model: AppModel
    let entry: JSONValue
    @State private var result: JSONValue = .null
    @State private var document: SharedDocument?
    private func load() async {
        await model.perform {
            var c = URLComponents(); c.queryItems = [URLQueryItem(name: "path", value: entry["path"].text)]
            result = try await model.api.call("rpc/?" + (c.percentEncodedQuery ?? ""))
            if !result["download"].text.isEmpty { document = SharedDocument(url: try await model.api.download(result["download"].text)) }
        }
    }
    var body: some View { CommandResultView(data: result, title: entry["label"].text).task { await load() }.refreshable { await load() }.sheet(item: $document) { FileShare(url: $0.url) } }
}

struct CommandResultView: View {
    let data: JSONValue, title: String
    var files: [String: URL] = [:]
    @State private var geometry: SharedGeometry?
    private var rows: [JSONValue] { if case .array(let rows) = data { return rows }; if case .array(let rows) = data["results"] { return rows }; if case .array(let rows) = data["features"] { return rows }; if data.dictionary.count == 1, case .array(let rows) = data["photos"] { return rows }; return data == .null ? [] : [data] }
    var body: some View {
        List {
            if data["type"].text == "FeatureCollection" { Button("Lihat seluruh lapisan pada peta") { geometry = SharedGeometry(value: data) } }
            NativeCharts(data:data)
            ForEach(Array(rows.enumerated()), id: \.offset) { _, row in
                let properties = row["properties"] == .null ? row : row["properties"]
                Section {
                    ForEach(["title", "name", "number", "sender", "by", "user", "date", "status_label", "stage_label", "priority_label", "body", "description", "message", "content", "note", "at", "due_date", "korwil", "assignee", "recipient"], id: \.self) { key in
                        if !properties[key].text.isEmpty { Text(properties[key].text).textSelection(.enabled) }
                    }
                    ForEach(Array(properties["rows"].items.enumerated()), id: \.offset) { _, pair in
                        if pair.items.count >= 2 { LabeledContent(pair.items[0].text, value: pair.items[1].text) }
                        else if !pair.dictionary.isEmpty { Text(pair["name"].text.isEmpty ? pair["code"].text : pair["name"].text).font(.headline); NativeReportSummary(data: pair) }
                    }
                    if row["geometry"] != .null { Button("Lihat pada peta", systemImage: "map") { geometry = SharedGeometry(value: row["geometry"]) } }
                    let panorama = properties["photo360"].text.isEmpty ? properties["url"].text : properties["photo360"].text
                    if panorama.hasPrefix("/") && panorama.contains("/foto-360/") { NativePanoramaButton(path: panorama, title: properties["title"].text) }
                    ForEach(Array(properties["photos"].items.enumerated()), id: \.offset) { index, path in if path.text.hasPrefix("/") { NavigationLink("Foto \(index+1)") { WorkflowView(path: path.text) } } }
                    ForEach(Array(properties["attachments"].items.enumerated()), id: \.offset) { _, file in if file["url"].text.hasPrefix("/") { NavigationLink(file["name"].text) { WorkflowView(path: file["url"].text) } } }
                    ForEach(Array(properties["native_details"].items.enumerated()), id: \.offset) { _, detail in NavigationLink(detail["label"].text) { CommandReadView(entry: detail) } }
                    ForEach(Array(properties["native_actions"].items.enumerated()), id: \.offset) { _, form in NavigationLink(form["title"].text) { WorkflowFormView(form: form, command: true, inheritedFiles: files) } }
                    ForEach(["attachment", "photo", "voice_note", "file"], id: \.self) { key in
                        if properties[key].text.hasPrefix("/") { NavigationLink(key == "photo" ? "Lihat foto" : "Buka lampiran") { WorkflowView(path: properties[key].text) } }
                    }
                    NativeReportSummary(data: properties, hideChartedTrend: properties == data && NativeChartData.charts(data).contains { $0.title == "Tren dukungan" })

                }
            }
            if rows.isEmpty { Text("Belum ada data.").foregroundStyle(.secondary) }
        }
        .navigationTitle(title).navigationBarTitleDisplayMode(.inline)
        .sheet(item: $geometry) { item in NativeMapView(initial: item.value, geometryType: item.value["type"].text, readOnly: true, save: { _ in geometry = nil }) }
    }
}

struct CommandChatView: View {
    @EnvironmentObject private var model: AppModel
    @Environment(\.scenePhase) private var phase
    let config: JSONValue
    @State private var messages: [JSONValue] = []
    @State private var message = ""
    @State private var channel = ""
    @State private var network = ""
    private func path() -> String {
        var c = URLComponents(); c.queryItems = [URLQueryItem(name: "path", value: config["urls"]["chat"].text), URLQueryItem(name: "kanal", value: channel)]
        return "rpc/?" + (c.percentEncodedQuery ?? "")
    }
    private func poll() async {
        do { let result = try await model.api.call(path()); messages = result["results"].items; network = "" }
        catch { network = "Pesan belum diperbarui. Memeriksa koneksi…" }
    }
    var body: some View {
        VStack {
            Picker("Kanal", selection: $channel) {
                Text("Kanal umum").tag("")
                ForEach(Array(config["korwils"].items.enumerated()), id: \.offset) { _, item in Text(item["name"].text).tag(item["id"].text) }
            }.pickerStyle(.menu)
            if !network.isEmpty { Text(network).font(.caption) }
            ScrollViewReader { proxy in
                ScrollView { LazyVStack(spacing: 12) {
                    ForEach(Array(messages.enumerated()), id: \.offset) { _, item in
                        HStack {
                            if item["mine"].flag { Spacer(minLength: 40) }
                            VStack(alignment: .leading, spacing: 6) { Text(item["sender"].text).font(.caption.bold()); Text(item["body"].text); Text(item["at"].text).font(.caption2) }
                                .padding().background(item["mine"].flag ? forest.opacity(0.15) : Color.secondary.opacity(0.12), in: RoundedRectangle(cornerRadius: 14))
                            if !item["mine"].flag { Spacer(minLength: 40) }
                        }.id(item["id"].text)
                    }
                }.padding() }.onChange(of: messages.count) { _, _ in if let last = messages.last { proxy.scrollTo(last["id"].text, anchor: .bottom) } }
            }
            if config["perms"]["kirimChat"].flag {
                HStack {
                    TextField("Tulis pesan", text: $message, axis: .vertical).textFieldStyle(.roundedBorder).lineLimit(1...4)
                    Button("Kirim") { Task { await model.perform {
                        _ = try await model.api.call(path(), method: "POST", body: .object(["pesan": .string(message), "kanal": .string(channel)]))
                        message = ""; await poll()
                    } } }.disabled(model.busy || message.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty)
                }.padding()
            }
        }
        .navigationTitle("Chat tim").navigationBarTitleDisplayMode(.inline)
        .task(id: channel + String(describing: phase)) { while !Task.isCancelled && phase == .active { await poll(); try? await Task.sleep(for: .seconds(5)) } }
    }
}


private struct NativeReportSummary: View {
    let data: JSONValue
    var hideChartedTrend = false
    private var rows: [(String, String)] {
        let skip = Set(["title", "name", "number", "sender", "by", "user", "date", "status_label", "stage_label", "priority_label", "body", "description", "message", "content", "note", "at", "due_date", "korwil", "assignee", "recipient", "rows", "id", "client_id", "geometry", "coordinates", "native_actions", "native_details", "attachment", "photo", "voice", "voice_note", "file", "photos", "attachments", "type", "lat", "lng"])
        let labels = ["total":"Total", "count":"Jumlah", "progress":"Progres (%)", "score":"Skor", "points":"Poin", "rank":"Peringkat", "summary":"Ringkasan", "answer":"Jawaban", "text":"Hasil", "warnings":"Catatan", "events":"Riwayat", "activities":"Kegiatan", "excerpt":"Ringkasan laporan", "sub":"Keterangan"]
        var result: [(String, String)] = []
        func visit(_ value: JSONValue, path: String, depth: Int) {
            guard depth <= 5 && result.count < 300 else { return }
            switch value {
            case .object(let fields):
                for key in fields.keys.sorted() where (!skip.contains(key) || (depth > 0 && ["name", "title", "body", "description", "date", "at", "by", "note", "user", "korwil"].contains(key))) && !key.hasPrefix("can_") && !(depth == 0 && key == "trend" && hideChartedTrend) { visit(fields[key]!, path: [path, labels[key] ?? key.replacingOccurrences(of: "_", with: " ").capitalized].filter { !$0.isEmpty }.joined(separator: " · "), depth: depth + 1) }
            case .array(let items): for (index, item) in items.prefix(50).enumerated() { visit(item, path: path + " \(index+1)", depth: depth+1) }
            case .null: break
            default: if !value.text.isEmpty { result.append((path, value == .bool(true) ? "Ya" : value == .bool(false) ? "Tidak" : value.text)) }
            }
        }
        visit(data, path: "", depth: 0)
        return result
    }
    var body: some View { ForEach(Array(rows.enumerated()), id: \.offset) { _, row in LabeledContent(row.0, value: row.1).font(.caption) } }
}
