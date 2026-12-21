import SwiftUI

/// Pusat komando lapangan: daftar bergrup native (posisi Live, antrean, laporan, informasi, peta).
struct NativeCommandView: View {
    @EnvironmentObject private var model: AppModel
    @State private var config: JSONValue = .null
    @State private var deleting: JSONValue = .null
    private func load() async {
        await model.performWhenIdle {
            if config == .null { config = JSONValue.parse(model.store.get("command") ?? "null") }
            do { config = try await model.api.call("command/"); try model.store.put("command", config.text) }
            catch let error as URLError { if config == .null { throw error }; model.notice = "Mode luring. Laporan tersimpan dalam antrean sampai dikirim kembali." }
            model.outboxCount = JSONValue.parse(model.store.get("outbox") ?? "[]").items.count
        }
    }
    var body: some View {
        List {
            if config["perms"]["live"].flag {
                Section { LivePositionControl(path: config["urls"]["position"].text) } footer: {
                    Text("Berhenti otomatis ketika aplikasi ditutup atau layar ini ditinggalkan.")
                }
            }
            if model.outboxCount > 0 {
                Section {
                    ForEach(Array(model.outboxItems().enumerated()), id: \.offset) { _, item in
                        VStack(alignment: .leading, spacing: 2) {
                            Text(item["title"].text).foregroundStyle(SlColor.text)
                            if !item["data"]["judul"].text.isEmpty { Text(item["data"]["judul"].text).font(.footnote).foregroundStyle(SlColor.textMuted) }
                        }
                        .swipeActions(edge: .trailing) {
                            Button(role: .destructive) { deleting = item } label: { Label("Hapus", systemImage: "trash") }
                            Button { Task { await model.sendOutbox(id: item["id"].text) } } label: { Label("Kirim", systemImage: "paperplane") }.tint(SlColor.primary)
                        }
                        .contextMenu {
                            Button { Task { await model.sendOutbox(id: item["id"].text) } } label: { Label("Kirim laporan ini", systemImage: "paperplane") }
                            Button(role: .destructive) { deleting = item } label: { Label("Hapus dari antrean", systemImage: "trash") }
                        }
                    }
                    Button { Task { await model.sendOutbox() } } label: { Label("Kirim semua antrean", systemImage: "paperplane.fill") }
                        .disabled(model.busy)
                } header: {
                    Label("\(model.outboxCount) laporan belum terkirim", systemImage: "exclamationmark.triangle.fill").foregroundStyle(SlColor.warning700)
                } footer: {
                    Text("Periksa jaringan, lalu kirim antrean. Geser laporan untuk mengirim atau menghapusnya.")
                }
                .textCase(nil)
            }
            let forms = config["forms"].items
            if !forms.isEmpty || config["perms"]["chat"].flag {
                Section("Laporan & tindakan") {
                    ForEach(Array(forms.enumerated()), id: \.offset) { _, form in
                        NavigationLink { WorkflowFormView(form: form, command: true) } label: {
                            if form["emergency"].flag {
                                HStack(spacing: 14) {
                                    SlIconTile(icon: .sos, color: SlColor.danger600)
                                    Text(form["title"].text).fontWeight(.semibold).foregroundStyle(SlColor.danger600)
                                }
                            } else { SlRowLabel(title: form["title"].text, icon: .clipboard) }
                        }
                    }
                    if config["perms"]["chat"].flag {
                        NavigationLink { CommandChatView(config: config) } label: { SlRowLabel(title: "Chat tim", icon: .chat) }
                    }
                }
                .textCase(nil)
            }
            if !config["reads"].items.isEmpty {
                Section("Informasi & pekerjaan") {
                    ForEach(Array(config["reads"].items.enumerated()), id: \.offset) { _, entry in
                        NavigationLink {
                            if entry["form"] != .null { WorkflowFormView(form: entry["form"], command: true) }
                            else { CommandReadView(entry: entry) }
                        } label: { SlRowLabel(title: entry["label"].text, icon: .task) }
                    }
                }
                .textCase(nil)
            }
            if !config["maps"].items.isEmpty {
                Section("Peta & lapisan") {
                    ForEach(Array(config["maps"].items.enumerated()), id: \.offset) { _, entry in
                        NavigationLink { CommandReadView(entry: entry) } label: { SlRowLabel(title: entry["label"].text, icon: .map) }
                    }
                }
                .textCase(nil)
            }
        }
        .listStyle(.insetGrouped)
        .overlay { if config == .null && model.busy { ProgressView() } }
        .confirmationDialog("Hapus laporan belum terkirim?", isPresented: Binding(get: { deleting != .null }, set: { if !$0 { deleting = .null } }), titleVisibility: .visible, presenting: deleting) { item in
            Button("Hapus laporan", role: .destructive) { let id = item["id"].text; Task { await model.discardOutbox(id: id) } }
            Button("Batal", role: .cancel) {}
        } message: { item in
            Text(item["title"].text + " beserta lampiran lokalnya akan dihapus dari antrean perangkat.")
        }
        .slChrome("Pusat komando")
        .task { await load() }
        .refreshable { await load() }
    }
}

struct CommandReadView: View {
    @EnvironmentObject private var model: AppModel
    let entry: JSONValue
    @State private var result: JSONValue = .null
    @State private var document: SharedDocument?
    private func load() async {
        await model.performWhenIdle {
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
    private func heading(_ properties: JSONValue) -> String { properties["title"].text.isEmpty ? properties["name"].text : properties["title"].text }
    var body: some View {
        List {
            if data["type"].text == "FeatureCollection" {
                Section { Button { geometry = SharedGeometry(value: data) } label: { Label("Lihat seluruh lapisan di peta", systemImage: "map") } }
            }
            NativeCharts(data: data)
            ForEach(Array(rows.enumerated()), id: \.offset) { _, row in
                let properties = row["properties"] == .null ? row : row["properties"]
                Section {
                    VStack(alignment: .leading, spacing: 6) {
                        if !heading(properties).isEmpty {
                            Text(heading(properties)).font(.headline).foregroundStyle(SlColor.text).textSelection(.enabled)
                        }
                        ForEach((properties["title"].text.isEmpty ? [] : ["name"]) + ["number", "sender", "by", "user", "date", "status_label", "stage_label", "priority_label", "body", "description", "message", "content", "note", "at", "due_date", "korwil", "assignee", "recipient"], id: \.self) { key in
                            if !properties[key].text.isEmpty {
                                Text(properties[key].text).font(["body", "description", "message", "content", "note"].contains(key) ? .body : .subheadline)
                                    .foregroundStyle(["body", "description", "message", "content", "note"].contains(key) ? SlColor.text : SlColor.textMuted).textSelection(.enabled)
                            }
                        }
                        ForEach(Array(properties["rows"].items.enumerated()), id: \.offset) { _, pair in
                            if pair.items.count >= 2 { SlKeyValue(label: pair.items[0].text, value: pair.items[1].text).padding(.top, 2) }
                            else if !pair.dictionary.isEmpty { Text(pair["name"].text.isEmpty ? pair["code"].text : pair["name"].text).font(.subheadline.weight(.semibold)).foregroundStyle(SlColor.text).padding(.top, 4); NativeReportSummary(data: pair) }
                        }
                        NativeReportSummary(data: properties)
                    }
                    .padding(.vertical, 4)
                    if row["geometry"] != .null {
                        Button { geometry = SharedGeometry(value: row["geometry"]) } label: { Label("Lihat pada peta", systemImage: "map") }
                    }
                    let panorama = properties["photo360"].text.isEmpty ? properties["url"].text : properties["photo360"].text
                    if panorama.hasPrefix("/") && panorama.contains("/foto-360/") { NativePanoramaButton(path: panorama, title: properties["title"].text) }
                    ForEach(Array(properties["photos"].items.enumerated()), id: \.offset) { index, path in
                        if path.text.hasPrefix("/") { NavigationLink { WorkflowView(path: path.text) } label: { Label("Foto \(index+1)", systemImage: "photo") } }
                    }
                    ForEach(Array(properties["attachments"].items.enumerated()), id: \.offset) { _, file in
                        if file["url"].text.hasPrefix("/") { NavigationLink { WorkflowView(path: file["url"].text) } label: { Label(file["name"].text, systemImage: "paperclip") } }
                    }
                    ForEach(["attachment", "photo", "voice_note", "file"], id: \.self) { key in
                        if properties[key].text.hasPrefix("/") {
                            NavigationLink { WorkflowView(path: properties[key].text) } label: { Label(key == "photo" ? "Lihat foto" : "Buka lampiran", systemImage: key == "photo" ? "photo" : "paperclip") }
                        }
                    }
                    ForEach(Array(properties["native_details"].items.enumerated()), id: \.offset) { _, detail in
                        NavigationLink { CommandReadView(entry: detail) } label: { Label(detail["label"].text, systemImage: "list.bullet.rectangle") }
                    }
                    ForEach(Array(properties["native_actions"].items.enumerated()), id: \.offset) { _, form in
                        NavigationLink { WorkflowFormView(form: form, command: true, inheritedFiles: files) } label: { Label(form["title"].text, systemImage: "square.and.pencil") }
                    }
                }
            }
        }
        .listStyle(.insetGrouped)
        .overlay {
            if rows.isEmpty && data != .null && NativeChartData.charts(data).isEmpty { ContentUnavailableView("Belum ada data", systemImage: "tray", description: Text("Tarik ke bawah untuk memuat ulang.")) }
            else if data == .null { ProgressView() }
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
    private func send() async {
        let text = message.trimmingCharacters(in: .whitespacesAndNewlines)
        guard !text.isEmpty else { return }
        await model.perform {
            _ = try await model.api.call(path(), method: "POST", body: .object(["pesan": .string(text), "kanal": .string(channel)]))
            message = ""; await poll()
        }
    }
    var body: some View {
        ScrollViewReader { proxy in
            ScrollView {
                LazyVStack(spacing: 6) {
                    if messages.isEmpty {
                        ContentUnavailableView("Belum ada pesan", systemImage: "bubble.left.and.bubble.right", description: Text("Pesan di \(channelName) tampil di sini.")).padding(.top, 60)
                    }
                    ForEach(Array(messages.enumerated()), id: \.offset) { _, item in
                        ChatBubble(item: item).id(item["id"].text)
                    }
                }
                .padding(.horizontal, 12).padding(.vertical, 12)
            }
            .defaultScrollAnchor(.bottom)
            .scrollDismissesKeyboard(.interactively)
            .onChange(of: messages.count) { _, _ in if let last = messages.last { withAnimation { proxy.scrollTo(last["id"].text, anchor: .bottom) } } }
        }
        .background(SlColor.bg)
        .safeAreaInset(edge: .top, spacing: 0) {
            if !network.isEmpty {
                Label(network, systemImage: "wifi.exclamationmark").font(.footnote.weight(.medium)).foregroundStyle(SlColor.warning700)
                    .frame(maxWidth: .infinity).padding(.vertical, 6).background(.bar)
            }
        }
        .safeAreaInset(edge: .bottom, spacing: 0) {
            if config["perms"]["kirimChat"].flag {
                HStack(alignment: .bottom, spacing: 8) {
                    TextField("Pesan", text: $message, axis: .vertical)
                        .lineLimit(1...5)
                        .padding(.horizontal, 14).padding(.vertical, 8)
                        .background(SlColor.surface, in: RoundedRectangle(cornerRadius: 19, style: .continuous))
                        .overlay(RoundedRectangle(cornerRadius: 19, style: .continuous).strokeBorder(SlColor.border, lineWidth: 0.5))
                        .accessibilityIdentifier("chat.message")
                    Button { Task { await send() } } label: {
                        Image(systemName: "arrow.up.circle.fill").font(.system(size: 32)).symbolRenderingMode(.hierarchical)
                    }
                    .tint(SlColor.primary)
                    .disabled(model.busy || message.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty)
                    .accessibilityLabel("Kirim pesan").accessibilityIdentifier("chat.send")
                }
                .padding(.horizontal, 12).padding(.vertical, 8)
                .background(.bar)
            }
        }
        .slChrome(channelName)
        .toolbarTitleMenu {
            Button { channel = "" } label: { if channel.isEmpty { Label("Kanal umum", systemImage: "checkmark") } else { Text("Kanal umum") } }
            ForEach(Array(config["korwils"].items.enumerated()), id: \.offset) { _, item in
                Button { channel = item["id"].text } label: {
                    if channel == item["id"].text { Label(item["name"].text, systemImage: "checkmark") } else { Text(item["name"].text) }
                }
            }
        }
        .toolbar(.hidden, for: .tabBar)
        .task(id: channel + String(describing: phase)) { while !Task.isCancelled && phase == .active { await poll(); try? await Task.sleep(for: .seconds(5)) } }
    }
}

/// Gelembung pesan: milik sendiri biru di kanan, orang lain abu-abu di kiri dengan nama pengirim.
private struct ChatBubble: View {
    let item: JSONValue
    var body: some View {
        let mine = item["mine"].flag
        HStack(alignment: .bottom) {
            if mine { Spacer(minLength: 48) }
            VStack(alignment: mine ? .trailing : .leading, spacing: 2) {
                if !mine { Text(item["sender"].text).font(.caption.weight(.semibold)).foregroundStyle(SlColor.textMuted).padding(.leading, 12) }
                Text(item["body"].text)
                    .foregroundStyle(mine ? Color.white : SlColor.text)
                    .padding(.horizontal, 14).padding(.vertical, 9)
                    .background(mine ? SlColor.primary : Color(.secondarySystemGroupedBackground), in: RoundedRectangle(cornerRadius: 18, style: .continuous))
                    .textSelection(.enabled)
                Text(item["at"].text).font(.caption2).foregroundStyle(SlColor.textSubtle).padding(.horizontal, 12)
            }
            .frame(maxWidth: 300, alignment: mine ? .trailing : .leading)
            if !mine { Spacer(minLength: 48) }
        }
        .accessibilityElement(children: .combine)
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
