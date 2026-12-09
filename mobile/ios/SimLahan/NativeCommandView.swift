import SwiftUI

struct NativeCommandView: View {
    @EnvironmentObject private var model: AppModel
    @State private var config: JSONValue = .null
    @State private var deleting: JSONValue = .null
    var body: some View {
        SlScroll {
            SlHero(title: "Pusat komando", subtitle: "Laporan, koordinasi, dan informasi wilayah.")
            if config["perms"]["live"].flag { LivePositionControl(path: config["urls"]["position"].text) }
            if model.outboxCount > 0 {
                VStack(alignment: .leading, spacing: 2) {
                    Text("\(model.outboxCount) laporan belum terkirim").font(SlType.titleSmall).foregroundStyle(SlColor.warning700)
                    Text("Periksa jaringan, lalu kirim antrean.").font(SlType.bodySmall).foregroundStyle(SlColor.warning700)
                    Button { Task { await model.sendOutbox() } } label: { SlButtonLabel("Kirim antrean", icon: .send) }
                        .buttonStyle(SlButtonStyle(kind: .primary)).disabled(model.busy).padding(.top, 10)
                }.slCard(color: SlColor.warning50, border: SlColor.warning100)
            }
            ForEach(Array(model.outboxItems().enumerated()), id: \.offset) { _, item in
                VStack(alignment: .leading, spacing: 2) {
                    Text(item["title"].text).font(SlType.titleSmall).foregroundStyle(SlColor.gray950)
                    Text(item["data"]["judul"].text).font(SlType.bodySmall).foregroundStyle(SlColor.textMuted)
                    HStack(spacing: 0) {
                        Button { Task { await model.sendOutbox(id: item["id"].text) } } label: { SlButtonLabel("Kirim laporan ini", icon: .send) }.buttonStyle(SlLinkStyle()).disabled(model.busy)
                        Button("Hapus") { deleting = item }.buttonStyle(SlLinkStyle(color: SlColor.danger600)).disabled(model.busy)
                    }
                }.slCard()
            }
            if config["perms"]["chat"].flag {
                NavigationLink { CommandChatView(config: config) } label: { SlButtonLabel("Chat tim", icon: .chat) }.buttonStyle(SlButtonStyle(kind: .outline, fullWidth: true))
            }
            if !config["forms"].items.isEmpty { SlSectionLabel("Laporan & tindakan") }
            ForEach(Array(config["forms"].items.enumerated()), id: \.offset) { _, form in
                NavigationLink { WorkflowFormView(form: form, command: true) } label: { SlButtonLabel(form["title"].text, icon: form["emergency"].flag ? .sos : .clipboard) }
                    .buttonStyle(SlButtonStyle(kind: form["emergency"].flag ? .dangerFill : .primary, fullWidth: true))
            }
            SlSectionLabel("Informasi & pekerjaan")
            ForEach(Array(config["reads"].items.enumerated()), id: \.offset) { _, entry in
                NavigationLink {
                    if entry["form"] != .null { WorkflowFormView(form: entry["form"], command: true) }
                    else { CommandReadView(entry: entry) }
                } label: { SlListRow(title: entry["label"].text, icon: .task) }.buttonStyle(.plain)
            }
            SlSectionLabel("Peta & lapisan")
            ForEach(Array(config["maps"].items.enumerated()), id: \.offset) { _, entry in
                NavigationLink { CommandReadView(entry: entry) } label: { SlListRow(title: entry["label"].text, icon: .map) }.buttonStyle(.plain)
            }
        }
        .overlay {
            if deleting != .null {
                SlDialog(title: "Hapus laporan belum terkirim?", icon: .trash, dismiss: { deleting = .null }) {
                    Text(deleting["title"].text + " beserta lampiran lokalnya akan dihapus dari antrean perangkat.")
                } actions: {
                    Button("Batal") { deleting = .null }.buttonStyle(SlLinkStyle())
                    Button("Hapus laporan") { let id = deleting["id"].text; Task { await model.discardOutbox(id: id) }; deleting = .null }.buttonStyle(SlButtonStyle(kind: .dangerFill))
                }
            }
        }
        .slChrome("Pusat komando lapangan")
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
        SlScroll(spacing: 12) {
            SlScreenTitle(title: title)
            if data["type"].text == "FeatureCollection" {
                Button { geometry = SharedGeometry(value: data) } label: { SlButtonLabel("Lihat seluruh lapisan di peta", icon: .map) }.buttonStyle(SlButtonStyle(kind: .outline))
            }
            NativeCharts(data: data)
            ForEach(Array(rows.enumerated()), id: \.offset) { _, row in
                let properties = row["properties"] == .null ? row : row["properties"]
                VStack(alignment: .leading, spacing: 8) {
                    ForEach(["title", "name", "number", "sender", "by", "user", "date", "status_label", "stage_label", "priority_label", "body", "description", "message", "content", "note", "at", "due_date", "korwil", "assignee", "recipient"], id: \.self) { key in
                        if !properties[key].text.isEmpty {
                            Text(properties[key].text).font(key == "title" || key == "name" ? SlType.titleSmall : SlType.body)
                                .foregroundStyle(key == "title" || key == "name" ? SlColor.gray950 : SlColor.text).textSelection(.enabled)
                        }
                    }
                    ForEach(Array(properties["rows"].items.enumerated()), id: \.offset) { _, pair in
                        if pair.items.count >= 2 { SlKeyValue(label: pair.items[0].text, value: pair.items[1].text) }
                        else if !pair.dictionary.isEmpty { Text(pair["name"].text.isEmpty ? pair["code"].text : pair["name"].text).font(SlType.titleSmall).foregroundStyle(SlColor.gray950); NativeReportSummary(data: pair) }
                    }
                    if row["geometry"] != .null {
                        Button { geometry = SharedGeometry(value: row["geometry"]) } label: { SlButtonLabel("Lihat pada peta", icon: .map) }.buttonStyle(SlButtonStyle(kind: .outline))
                    }
                    let panorama = properties["photo360"].text.isEmpty ? properties["url"].text : properties["photo360"].text
                    if panorama.hasPrefix("/") && panorama.contains("/foto-360/") { NativePanoramaButton(path: panorama, title: properties["title"].text) }
                    ForEach(Array(properties["photos"].items.enumerated()), id: \.offset) { index, path in
                        if path.text.hasPrefix("/") { NavigationLink { WorkflowView(path: path.text) } label: { SlButtonLabel("Foto \(index+1)", icon: .image) }.buttonStyle(SlLinkStyle()) }
                    }
                    ForEach(Array(properties["attachments"].items.enumerated()), id: \.offset) { _, file in
                        if file["url"].text.hasPrefix("/") { NavigationLink { WorkflowView(path: file["url"].text) } label: { SlButtonLabel(file["name"].text, icon: .paperclip) }.buttonStyle(SlLinkStyle()) }
                    }
                    ForEach(Array(properties["native_details"].items.enumerated()), id: \.offset) { _, detail in
                        NavigationLink { CommandReadView(entry: detail) } label: { SlListRow(title: detail["label"].text, icon: .task) }.buttonStyle(.plain)
                    }
                    ForEach(Array(properties["native_actions"].items.enumerated()), id: \.offset) { _, form in
                        NavigationLink { WorkflowFormView(form: form, command: true, inheritedFiles: files) } label: { SlButtonLabel(form["title"].text, icon: .clipboard) }.buttonStyle(SlButtonStyle(kind: .outline, fullWidth: true))
                    }
                    ForEach(["attachment", "photo", "voice_note", "file"], id: \.self) { key in
                        if properties[key].text.hasPrefix("/") {
                            NavigationLink { WorkflowView(path: properties[key].text) } label: { SlButtonLabel(key == "photo" ? "Lihat foto" : "Buka lampiran", icon: key == "photo" ? .image : .paperclip) }.buttonStyle(SlLinkStyle())
                        }
                    }
                    NativeReportSummary(data: properties)
                }.slCard()
            }
            if rows.isEmpty && data != .null { Text("Belum ada data.").font(SlType.body).foregroundStyle(SlColor.textMuted).slCard() }
        }
        .slChrome(title)
        .fullScreenCover(item: $geometry) { item in NativeMapView(initial: item.value, geometryType: item.value["type"].text, readOnly: true, save: { _ in geometry = nil }) }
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
    private var channelName: String { config["korwils"].items.first(where: { $0["id"].text == channel })?["name"].text ?? "Kanal umum" }
    var body: some View {
        VStack(spacing: 0) {
            Menu {
                Button("Kanal umum") { channel = "" }
                ForEach(Array(config["korwils"].items.enumerated()), id: \.offset) { _, item in Button(item["name"].text) { channel = item["id"].text } }
            } label: {
                VStack(alignment: .leading, spacing: 0) {
                    SlFieldLabel("Kanal")
                    HStack { Text(channelName).font(SlType.bodyLarge).foregroundStyle(SlColor.text); Spacer(); SlIcon(.chevronDown, size: 18).foregroundStyle(SlColor.textMuted) }
                        .modifier(SlFieldBox())
                }
            }
            .padding(.horizontal, 16).padding(.top, 12)
            if !network.isEmpty { Text(network).font(SlType.labelMedium).foregroundStyle(SlColor.warning700).padding(.horizontal, 16).padding(.vertical, 8).frame(maxWidth: .infinity, alignment: .leading) }
            ScrollViewReader { proxy in
                ScrollView { LazyVStack(spacing: 10) {
                    ForEach(Array(messages.enumerated()), id: \.offset) { _, item in
                        let mine = item["mine"].flag
                        HStack {
                            if mine { Spacer(minLength: 40) }
                            VStack(alignment: .leading, spacing: 0) {
                                Text(item["sender"].text).font(SlType.labelMedium).foregroundStyle(mine ? SlColor.brand800 : SlColor.gray800)
                                Text(item["body"].text).font(SlType.body).foregroundStyle(SlColor.text).padding(.top, 2)
                                Text(item["at"].text).font(SlType.labelSmall).foregroundStyle(SlColor.textMuted).padding(.top, 4)
                            }
                            .padding(12)
                            .background(RoundedRectangle(cornerRadius: SlSize.radiusLg).fill(mine ? SlColor.primarySoft : SlColor.surface))
                            .overlay(RoundedRectangle(cornerRadius: SlSize.radiusLg).stroke(mine ? SlColor.brand100 : SlColor.border, lineWidth: 1))
                            .frame(maxWidth: 300, alignment: mine ? .trailing : .leading)
                            if !mine { Spacer(minLength: 40) }
                        }.id(item["id"].text)
                    }
                }.padding(16) }.onChange(of: messages.count) { _, _ in if let last = messages.last { proxy.scrollTo(last["id"].text, anchor: .bottom) } }
            }
            if config["perms"]["kirimChat"].flag {
                HStack(alignment: .bottom, spacing: 8) {
                    SlTextField(label: nil, text: $message, placeholder: "Tulis pesan", multiline: true)
                    Button { Task { await model.perform {
                        _ = try await model.api.call(path(), method: "POST", body: .object(["pesan": .string(message), "kanal": .string(channel)]))
                        message = ""; await poll()
                    } } } label: { SlButtonLabel("Kirim", icon: .send) }
                        .buttonStyle(SlButtonStyle(kind: .primary)).disabled(model.busy || message.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty)
                }
                .padding(12).background(SlColor.surface)
                .overlay(alignment: .top) { Rectangle().fill(SlColor.border).frame(height: 1) }
            }
        }
        .slChrome("Chat tim")
        .task(id: channel + String(describing: phase)) { while !Task.isCancelled && phase == .active { await poll(); try? await Task.sleep(for: .seconds(5)) } }
    }
}


private struct NativeReportSummary: View {
    let data: JSONValue
    private var rows: [(String, String)] { summaryLines(data) }
    var body: some View {
        ForEach(Array(rows.enumerated()), id: \.offset) { _, row in
            (Text(row.0 + ": ").font(.sl(13, 600)).foregroundColor(SlColor.textMuted) + Text(row.1).foregroundColor(SlColor.text))
                .font(SlType.bodySmall).frame(maxWidth: .infinity, alignment: .leading)
        }
    }
}


/// Kunci yang sudah tampil di judul/isi kartu; di tingkat dalam tetap ditampilkan. Sama dengan Android.
private let summaryShown: Set<String> = ["title", "name", "number", "sender", "by", "user", "date", "status_label", "stage_label", "priority_label", "body", "description", "message", "content", "note", "at", "due_date", "korwil", "assignee", "recipient", "rows"]

/// Label ringkasan: dari summary-labels.json, selain itu garis bawah jadi spasi dan huruf pertama kapital.
func summaryLabel(_ key: String) -> String {
    if let label = slSummaryLabels[key] { return label }
    let text = key.replacingOccurrences(of: "_", with: " ")
    return text.prefix(1).uppercased() + text.dropFirst()
}

/// Nilai ringkasan: tanggal dd-MM-yyyy, waktu lokal dd-MM-yyyy HH:mm, angka bulat tanpa ".0".
func summaryValue(_ value: JSONValue) -> String {
    if value == .bool(true) { return "Ya" }
    if value == .bool(false) { return "Tidak" }
    let raw = value.text
    guard case .string = value else { return raw }
    if raw.range(of: #"^\d{4}-\d{2}-\d{2}$"#, options: .regularExpression) != nil {
        let parts = raw.split(separator: "-")
        return "\(parts[2])-\(parts[1])-\(parts[0])"
    }
    if raw.range(of: #"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}"#, options: .regularExpression) != nil {
        let output = DateFormatter(); output.dateFormat = "dd-MM-yyyy HH:mm"; output.locale = Locale(identifier: "en_US_POSIX")
        let withFraction = ISO8601DateFormatter(); withFraction.formatOptions = [.withInternetDateTime, .withFractionalSeconds]
        if let date = withFraction.date(from: raw) ?? ISO8601DateFormatter().date(from: raw) { return output.string(from: date) }
        let local = DateFormatter(); local.locale = Locale(identifier: "en_US_POSIX")
        for format in ["yyyy-MM-dd'T'HH:mm:ss.SSSSSS", "yyyy-MM-dd'T'HH:mm:ss", "yyyy-MM-dd'T'HH:mm"] {
            local.dateFormat = format
            if let date = local.date(from: raw) { return output.string(from: date) }
        }
    }
    return raw
}

func summaryLines(_ data: JSONValue) -> [(String, String)] {
    let skip = summaryShown.union(slSummaryHidden)
    var result: [(String, String)] = []
    func visit(_ value: JSONValue, path: String, depth: Int) {
        guard depth <= 5 && result.count < 300 else { return }
        switch value {
        case .object(let fields):
            for key in fields.keys.sorted() where (!skip.contains(key) || (depth > 0 && summaryShown.contains(key))) && !key.hasPrefix("can_") && !key.hasSuffix("_id") {
                visit(fields[key]!, path: [path, summaryLabel(key)].filter { !$0.isEmpty }.joined(separator: " · "), depth: depth + 1)
            }
        case .array(let items): for (index, item) in items.prefix(50).enumerated() { visit(item, path: path + " \(index + 1)", depth: depth + 1) }
        case .null: break
        default: if !value.text.isEmpty { result.append((path, summaryValue(value))) }
        }
    }
    visit(data, path: "", depth: 0)
    return result
}
