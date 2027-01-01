import SwiftUI

/*
 * Lapangan (pusat komando): yang harus dikerjakan hari ini di atas, lalu pekerjaan per pokok. Daftar membawa tombol tambah dan
 * ekspornya sendiri, jadi tidak ada pilihan ganda. Padanan Android: NativeCommand.kt.
 */
struct CommandScreen: View {
    @EnvironmentObject private var model: AppModel
    let route: CommandRoute
    @State private var map = false
    @State private var deleting: JSONValue?
    private var loaded: Bool { model.command != .null }
    var body: some View {
        let menu = model.command["menu"], perms = model.command["perms"]
        RouteList(route: route) {
            if !loaded { if route.failure.isEmpty { SkeletonRows() } }
            if perms["sos"].flag { sos }
            if menu["today"] != .null { today(menu["today"], live: perms["live"].flag) }
            if !menu["report"].text.isEmpty {
                SlListIntro {
                    Button { model.openCommandForm(menu["report"].text) } label: { Label("Lapor kegiatan", systemImage: "plus").font(.headline).frame(maxWidth: .infinity) }
                        .buttonStyle(.borderedProminent).controlSize(.large).tint(SlColor.primary).disabled(model.busy).accessibilityIdentifier("command.report")
                }
            }
            if model.outboxCount > 0 { outbox }
            ForEach(Array(menu["groups"].items.enumerated()), id: \.offset) { _, group in
                Section {
                    ForEach(Array(group["items"].items.enumerated()), id: \.offset) { _, item in
                        OpenRow(title: item["label"].text, icon: item["icon"].text, count: item["count"].integer) { model.openMenu(item) }
                    }
                } header: { SlHeader(group["title"].text) }
                .textCase(nil)
            }
        }
        .overlay { if !loaded && !route.failure.isEmpty { FailureView(text: route.failure) { model.refresh(route) } } }
        .toolbar {
            ToolbarItemGroup(placement: .topBarTrailing) {
                if menu["map"] != .null { Button { map = true } label: { Image(systemName: "map") }.accessibilityLabel("Peta lapangan").accessibilityIdentifier("command.map") }
                if perms["chat"].flag { Button { model.push(ChatRoute()) } label: { Image(systemName: "bubble.left.and.bubble.right") }.accessibilityLabel("Chat tim").accessibilityIdentifier("command.chat") }
            }
        }
        .confirmationDialog("Hapus laporan belum terkirim?", isPresented: Binding(get: { deleting != nil }, set: { if !$0 { deleting = nil } }), titleVisibility: .visible, presenting: deleting) { item in
            Button("Hapus", role: .destructive) { model.discardReport(item["id"].text) }
            Button("Batal", role: .cancel) {}
        } message: { Text($0["title"].text + " beserta lampiran lokalnya akan dihapus dari antrean perangkat.") }
        .fullScreenCover(isPresented: $map) { NativeMapWorkspace(config: menu["map"]).environmentObject(model) }
        .slChrome("Lapangan", large: true)
    }
    private var sos: some View {
        Section {
            Button { model.openCommandForm("Kirim SOS") } label: {
                HStack(spacing: 14) {
                    Image(systemName: "sos").font(.headline).foregroundStyle(.white).frame(width: 48, height: 48).background(SlColor.danger700, in: Circle()).accessibilityHidden(true)
                    VStack(alignment: .leading, spacing: 2) {
                        Text("Kirim SOS").font(.headline)
                        Text("Tanda darurat dan lokasi Anda ke koordinator").font(.subheadline)
                    }
                    .foregroundStyle(SlColor.danger700).multilineTextAlignment(.leading).frame(maxWidth: .infinity, alignment: .leading)
                    SlChevron()
                }
                .padding(.vertical, 2).contentShape(Rectangle())
            }
            .accessibilityIdentifier("command.sos")
        }
        .listRowBackground(SlColor.danger100)
    }
    /// Absensi hari ini dengan langkah berikutnya, dan sakelar berbagi posisi.
    private func today(_ today: JSONValue, live: Bool) -> some View {
        Section {
            HStack(spacing: 14) {
                BlockIconTile(name: "jam")
                VStack(alignment: .leading, spacing: 2) {
                    Text("Absensi hari ini").font(.footnote).foregroundStyle(SlColor.textMuted)
                    Text(today["text"].text).foregroundStyle(SlColor.text)
                }
                .frame(maxWidth: .infinity, alignment: .leading)
                if !today["form"].text.isEmpty { Button(today["form"].text) { model.openCommandForm(today["form"].text) }.font(.subheadline.weight(.semibold)).buttonStyle(.bordered).buttonBorderShape(.capsule).tint(SlColor.primary).disabled(model.busy) }
            }
            if live {
                Toggle(isOn: Binding(get: { model.sharing }, set: { if $0 { model.startSharing() } else { model.stopSharing() } })) {
                    HStack(spacing: 14) {
                        SymbolTile(symbol: "location", color: model.sharing ? Color(.systemGreen) : Color(.systemGray))
                        VStack(alignment: .leading, spacing: 2) {
                            Text("Bagikan posisi").foregroundStyle(SlColor.text)
                            Text(model.sharingNote.isEmpty ? "Koordinator melihat posisi Anda selama aplikasi terbuka" : model.sharingNote).font(.footnote).foregroundStyle(model.sharing ? SlColor.success700 : SlColor.textMuted)
                        }
                    }
                }
                .tint(Color(.systemGreen)).accessibilityIdentifier("command.live")
            }
        }
    }
    private var outbox: some View {
        Section {
            ForEach(Array(model.outboxItems().enumerated()), id: \.offset) { _, item in
                HStack(spacing: 14) {
                    SymbolTile(symbol: "clock", color: Color(.systemOrange))
                    VStack(alignment: .leading, spacing: 2) {
                        Text(item["title"].text).foregroundStyle(SlColor.text)
                        if !item["data"]["judul"].text.isEmpty { Text(item["data"]["judul"].text).font(.footnote).foregroundStyle(SlColor.textMuted) }
                    }
                    .frame(maxWidth: .infinity, alignment: .leading)
                }
                .swipeActions(edge: .trailing) {
                    Button(role: .destructive) { deleting = item } label: { Label("Hapus", systemImage: "trash") }
                    Button { model.sendReports(item["id"].text) } label: { Label("Kirim", systemImage: "paperplane") }.tint(SlColor.primary)
                }
                .contextMenu {
                    Button { model.sendReports(item["id"].text) } label: { Label("Kirim laporan ini", systemImage: "paperplane") }
                    Button(role: .destructive) { deleting = item } label: { Label("Hapus laporan ini", systemImage: "trash") }
                }
            }
            Button { model.sendReports() } label: { Label(model.outboxCount > 1 ? "Kirim semua (\(model.outboxCount))" : "Kirim sekarang", systemImage: "paperplane") }.disabled(model.busy)
        } header: { SlHeader("Menunggu jaringan") } footer: { Text("Tersimpan di perangkat ini dan dikirim otomatis saat jaringan kembali. Geser laporan untuk mengirim atau menghapusnya.") }
        .textCase(nil)
    }
}

// MARK: - Hasil

/// Daftar, grafik, dan rincian pusat komando, dengan pencarian di tempat, saringan, dan tombol tambah.
struct ResultScreen: View {
    @EnvironmentObject private var model: AppModel
    let route: ResultRoute
    @State private var dialogs = BlockDialogs()
    @State private var query = ""
    var body: some View {
        let scope = BlockScope(model, dialogs: dialogs)
        let shown = NativeBlocks.filter(route.blocks, query: query)
        let list = RouteList(route: route, title: route.title) {
            if route.form != .null { SlListIntro { FormFilters(form: route.form) { model.turn(route, to: $0) } } }
            if !query.isEmpty && NativeBlocks.countRows(shown) == 0 { Section { ContentUnavailableView.search(text: query) }.listRowBackground(Color.clear) } else { BlockSections(blocks: shown, scope: scope) }
        }
        .toolbar {
            ToolbarItemGroup(placement: .topBarTrailing) {
                if !route.more.isEmpty {
                    Menu { ForEach(Array(route.more.enumerated()), id: \.offset) { _, entry in Button(entry["label"].text) { model.openCommandRead(entry) } } } label: { Image(systemName: "ellipsis.circle") }.accessibilityLabel("Pilihan lain")
                }
                if route.add.count == 1 { Button { model.presentCommand(route.add[0]) } label: { Image(systemName: "plus") }.accessibilityLabel(route.addLabel).accessibilityIdentifier("records.add") }
                else if !route.add.isEmpty {
                    Menu { ForEach(Array(route.add.enumerated()), id: \.offset) { _, form in Button(form["title"].text) { model.presentCommand(form) } } } label: { Image(systemName: "plus") }.accessibilityLabel(route.addLabel).accessibilityIdentifier("records.add")
                }
            }
        }
        .blockHost(scope)
        .slChrome(route.title, large: !slLongTitle(route.title))
        // Daftar pendek tidak perlu kolom cari.
        if NativeBlocks.countRows(route.blocks) > 12 { list.searchable(text: $query, placement: .navigationBarDrawer(displayMode: .automatic), prompt: "Cari di daftar ini") } else { list }
    }
}

// MARK: - Chat

struct ChatScreen: View {
    @EnvironmentObject private var model: AppModel
    @Environment(\.scenePhase) private var phase
    @State private var messages: [JSONValue] = []
    @State private var message = ""
    @State private var channel = ""
    @State private var network = ""
    @State private var loaded = false
    @State private var sending = false
    private var channels: [JSONValue] { [.object(["id": .string(""), "name": .string("Kanal umum")])] + model.command["korwils"].items }
    private var canSend: Bool { model.command["perms"]["kirimChat"].flag }
    private var channelName: String { channels.first { $0["id"].text == channel }?["name"].text ?? "Kanal umum" }
    private func poll() async {
        let asked = channel
        do { let fresh = try await model.chat(asked); if asked == channel { if fresh != messages { messages = fresh }; network = ""; loaded = true } }
        catch { if !Task.isCancelled { network = "Pesan belum diperbarui. Memeriksa koneksi…" } }
    }
    private func send() {
        let text = message.trimmingCharacters(in: .whitespacesAndNewlines)
        guard !text.isEmpty, !sending else { return }
        sending = true
        Task {
            defer { sending = false }
            do { try await model.sendChat(text, channel: channel); message = ""; await poll() } catch { model.error = model.describe(error) }
        }
    }
    var body: some View {
        ScrollView {
            LazyVStack(spacing: 10) {
                ForEach(Array(messages.enumerated()), id: \.element["id"].text) { _, item in
                    ChatBubble(author: item["sender"].text, text: item["body"].text, time: summaryValue(item["at"]), mine: item["mine"].flag) { EmptyView() }
                        .contextMenu { Button { slCopy(item["body"].text, model) } label: { Label("Salin", systemImage: "doc.on.doc") } }
                }
            }
            .padding(.horizontal, 12).padding(.vertical, 12)
        }
        // Mulai dari pesan terbaru dan tetap di sana selama pengguna tidak menggulir ke atas.
        .defaultScrollAnchor(.bottom)
        .scrollDismissesKeyboard(.interactively)
        .frame(maxWidth: .infinity, maxHeight: .infinity).background(SlColor.bg)
        .overlay {
            if messages.isEmpty { if loaded { ContentUnavailableView("Belum ada pesan", systemImage: "bubble.left.and.bubble.right", description: Text("Pesan di \(channelName) akan tampil di sini.")) } else if network.isEmpty { ProgressView() } }
        }
        .safeAreaInset(edge: .top, spacing: 0) {
            if !network.isEmpty { Label(network, systemImage: "wifi.exclamationmark").font(.footnote.weight(.medium)).foregroundStyle(SlColor.warning700).frame(maxWidth: .infinity).padding(.vertical, 6).background(.bar) }
        }
        .safeAreaInset(edge: .bottom, spacing: 0) { if canSend { composer.slBarMessages() } }
        .toolbarTitleMenu { Picker("Kanal", selection: $channel) { ForEach(Array(channels.enumerated()), id: \.offset) { _, item in Text(item["name"].text).tag(item["id"].text) } } }
        .toolbar(.hidden, for: .tabBar)
        .slChrome(channelName, messages: !canSend)
        .onChange(of: channel) { messages = []; loaded = false }
        .task(id: channel + "|\(phase == .active)") { while !Task.isCancelled && phase == .active { await poll(); try? await Task.sleep(for: .seconds(5)) } }
    }
    private var composer: some View {
        HStack(alignment: .bottom, spacing: 8) {
            TextField("Tulis pesan", text: $message, axis: .vertical).lineLimit(1...5)
                .padding(.horizontal, 14).padding(.vertical, 8).frame(minHeight: 38)
                .background(SlColor.surface, in: RoundedRectangle(cornerRadius: 19, style: .continuous))
                .overlay(RoundedRectangle(cornerRadius: 19, style: .continuous).strokeBorder(SlColor.border, lineWidth: 0.5))
                .accessibilityIdentifier("chat.message")
            Button(action: send) { Image(systemName: "arrow.up.circle.fill").font(.system(size: 34)).symbolRenderingMode(.palette).foregroundStyle(.white, SlColor.bubble).frame(width: 44, height: 44) }
                .disabled(sending || message.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty).padding(-3)
                .accessibilityLabel("Kirim pesan").accessibilityIdentifier("chat.send")
        }
        .padding(.horizontal, 12).padding(.vertical, 8).background(.bar)
    }
}
