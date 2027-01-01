import SwiftUI

/// Satu layar menurut rutenya.
struct RouteView: View {
    let route: Route
    var body: some View {
        switch route {
        case let route as HomeRoute: HomeScreen(route: route)
        case let route as DataRoute: DataScreen(route: route)
        case let route as ModuleRoute: ModuleScreen(route: route)
        case let route as RecordsRoute: RecordsScreen(route: route)
        case let route as RecordRoute: RecordScreen(route: route)
        case let route as PageRoute: PageScreen(route: route)
        case let route as CommandRoute: CommandScreen(route: route)
        case let route as ResultRoute: ResultScreen(route: route)
        case is ChatRoute: ChatScreen()
        case let route as AccountRoute: AccountScreen(route: route)
        default: LoginScreen()
        }
    }
}

// MARK: - Kerangka layar

/// Muat isi saat layar tampil, dan muat ulang diam-diam bila datanya sudah usang.
private struct RouteLoader: ViewModifier {
    @EnvironmentObject private var model: AppModel
    let route: Route
    func body(content: Content) -> some View {
        content
            .onAppear { model.appear(route) }
            .onChange(of: route.stale) { if route.stale && model.current === route { model.appear(route) } }
    }
}

/// Kerangka abu-abu selama isi pertama dimuat.
struct SkeletonRows: View {
    var rows = 6
    @Environment(\.accessibilityReduceMotion) private var still
    @State private var dim = false
    var body: some View {
        Section {
            ForEach(0..<rows, id: \.self) { index in
                VStack(alignment: .leading, spacing: 6) {
                    Text(String(repeating: "x", count: 14 + index * 5 % 11)).font(.body)
                    Text(String(repeating: "x", count: 24 + index * 7 % 9)).font(.footnote)
                }
                .redacted(reason: .placeholder).opacity(dim ? 0.45 : 1).padding(.vertical, 2)
            }
        }
        .accessibilityElement(children: .ignore).accessibilityLabel("Memuat")
        .onAppear { if !still { withAnimation(.easeInOut(duration: 0.9).repeatForever()) { dim = true } } }
    }
}

/// Alasan layar belum bisa dibuka, dengan tombol coba lagi.
struct FailureView: View {
    let text: String
    let retry: () -> Void
    var body: some View {
        ContentUnavailableView {
            Label("Belum bisa dibuka", systemImage: "wifi.exclamationmark")
        } description: { Text(text) } actions: { Button("Coba lagi", action: retry).buttonStyle(.borderedProminent).tint(SlColor.primary) }
    }
}

/// Daftar bergrup sistem untuk satu rute: kerangka, galat dengan tombol ulang, lalu isinya; tarik untuk memuat ulang.
struct RouteList<Content: View>: View {
    @EnvironmentObject private var model: AppModel
    let route: Route
    var title = ""
    var extra: Route?
    @ViewBuilder var content: () -> Content
    @State private var headingShown = true
    var body: some View {
        List {
            if route.hasContent {
                // Judul panjang tidak muat di bilah navigasi: ditulis utuh di awal isi, lalu pindah ke bilah saat tergulir.
                if slLongTitle(title) {
                    SlListIntro {
                        Text(title).font(.title2.weight(.bold)).foregroundStyle(SlColor.text).accessibilityAddTraits(.isHeader)
                            .onAppear { headingShown = true }.onDisappear { headingShown = false }
                    }
                }
                content()
            } else if route.failure.isEmpty { SkeletonRows() }
        }
        .listStyle(.insetGrouped).listSectionSpacing(18)
        .overlay { if !route.hasContent && !route.failure.isEmpty { FailureView(text: route.failure) { model.refresh(route) } } }
        .refreshable {
            let side = extra.flatMap { model.refresh($0) }
            await model.refresh(route)?.value
            await side?.value
        }
        .scrollDismissesKeyboard(.interactively)
        .toolbar {
            if slLongTitle(title) && route.hasContent {
                ToolbarItem(placement: .principal) {
                    Text(title).font(.headline).lineLimit(1).opacity(headingShown ? 0 : 1).animation(.easeInOut(duration: 0.2), value: headingShown).accessibilityHidden(headingShown)
                }
            }
        }
        .modifier(RouteLoader(route: route))
    }
}

func slLongTitle(_ title: String) -> Bool { title.count > 24 }

/// Kepala bagian daftar, sejajar dengan tepi kelompoknya seperti judul dan teks lain di layar.
struct SlHeader: View {
    let text: String
    /// Sudah dipasang tanpa jarak tepi bawaan daftar.
    var flush = false
    init(_ text: String, flush: Bool = false) { self.text = text; self.flush = flush }
    var body: some View { Text(text).font(.title3.weight(.semibold)).foregroundStyle(SlColor.text).accessibilityAddTraits(.isHeader).padding(.leading, flush ? 0 : -slHeaderInset) }
}
/// Jarak tepi bawaan kepala bagian pada daftar bergrup.
let slHeaderInset: CGFloat = 16

/// Baris yang membuka layar lain.
struct OpenRow: View {
    let title: String
    var subtitle = ""
    var icon = ""
    var symbol = ""
    var color: Color = SlColor.primary
    var count = 0
    let action: () -> Void
    var body: some View {
        Button(action: action) {
            HStack(spacing: 14) {
                if !icon.isEmpty { BlockIconTile(name: icon) } else if !symbol.isEmpty { SymbolTile(symbol: symbol, color: color) }
                VStack(alignment: .leading, spacing: 2) {
                    Text(title).foregroundStyle(SlColor.text)
                    if !subtitle.isEmpty { Text(subtitle).font(.footnote).foregroundStyle(SlColor.textMuted) }
                }
                .multilineTextAlignment(.leading).frame(maxWidth: .infinity, alignment: .leading)
                if count > 0 { Text("\(count)").font(.footnote.weight(.semibold)).monospacedDigit().foregroundStyle(.white).padding(.horizontal, 8).padding(.vertical, 2).background(SlColor.bubble, in: Capsule()).accessibilityLabel("\(count) menunggu") }
                SlChevron()
            }
            .contentShape(Rectangle())
        }
    }
}

struct SymbolTile: View {
    let symbol: String
    var color: Color = SlColor.primary
    @ScaledMetric(relativeTo: .body) private var side: CGFloat = 30
    var body: some View {
        Image(systemName: symbol).symbolVariant(.fill).font(.system(size: side * 0.5, weight: .semibold)).foregroundStyle(.white).frame(width: side, height: side)
            .background(color.gradient, in: RoundedRectangle(cornerRadius: SlRadius.tile, style: .continuous)).accessibilityHidden(true)
    }
}

/// Inisial nama dalam lingkaran.
struct SlAvatar: View {
    let name: String
    var size: CGFloat = 60
    var body: some View {
        let initials = name.split(separator: " ").prefix(2).compactMap(\.first).map(String.init).joined().uppercased()
        Text(initials.isEmpty ? "S" : initials).font(.system(size: size * 0.38, weight: .semibold, design: .rounded)).foregroundStyle(.white)
            .frame(width: size, height: size).background(SlColor.bubble.gradient, in: Circle()).accessibilityHidden(true)
    }
}

// MARK: - Beranda

struct HomeScreen: View {
    @EnvironmentObject private var model: AppModel
    let route: HomeRoute
    @State private var dialogs = BlockDialogs()
    @State private var page = PageRoute("/portal/akun/")
    private var title: String {
        let user = model.catalog["user"]["name"].text, name = user.isEmpty ? route.content["header"]["title"].text : user
        return name.split(separator: " ").first.map { "Halo, \($0)" } ?? "Beranda"
    }
    var body: some View {
        let scope = BlockScope(model, page: page, dialogs: dialogs)
        RouteList(route: route) {
            if model.outboxCount > 0 {
                Section {
                    HStack(spacing: 12) {
                        Label("\(model.outboxCount) laporan menunggu jaringan.", systemImage: "clock.badge.exclamationmark").foregroundStyle(SlColor.warning700).frame(maxWidth: .infinity, alignment: .leading)
                        Button("Kirim") { model.sendReports() }.buttonStyle(.bordered).tint(SlColor.warning700).disabled(model.busy)
                    }
                    .font(.subheadline).listRowBackground(SlColor.warning100)
                }
            }
            BlockSections(blocks: route.content["blocks"].items, scope: scope)
            if !model.recents.isEmpty { RecentsSection() }
        }
        .onAppear { page.page = route.content }
        .onChange(of: route.content) { page.page = route.content }
        .blockHost(scope)
        .slChrome(title, large: true)
    }
}

private struct RecentsSection: View {
    @EnvironmentObject private var model: AppModel
    var body: some View {
        Section {} header: {
            VStack(alignment: .leading, spacing: 10) {
                SlHeader("Terakhir dibuka", flush: true)
                SlChipRow {
                    ForEach(Array(model.recents.enumerated()), id: \.offset) { _, entry in
                        Button { model.follow(entry, label: entry["title"].text) } label: {
                            VStack(alignment: .leading, spacing: 4) {
                                Text(entry["kind"].text).font(.caption).foregroundStyle(SlColor.textMuted).lineLimit(1)
                                Text(entry["title"].text).font(.subheadline.weight(.medium)).foregroundStyle(SlColor.text).lineLimit(2).multilineTextAlignment(.leading)
                                Spacer(minLength: 0)
                            }
                            .padding(14).frame(width: 184, alignment: .leading).frame(minHeight: 92)
                            .background(SlColor.surface, in: RoundedRectangle(cornerRadius: SlRadius.card, style: .continuous))
                        }
                        .buttonStyle(.plain)
                    }
                }
            }
            .listRowInsets(EdgeInsets(top: 4, leading: 0, bottom: 4, trailing: 0))
        }
        .textCase(nil)
    }
}

// MARK: - Data & layanan

struct DataScreen: View {
    @EnvironmentObject private var model: AppModel
    let route: DataRoute
    @State private var search = ""
    private var word: String { search.trimmingCharacters(in: .whitespaces) }
    private var found: [Resource] { model.resources.filter { word.isEmpty || ($0.label + " " + $0.module).localizedCaseInsensitiveContains(word) } }
    // Panduan peran ada di tab Akun.
    private var pages: [JSONValue] { model.catalog["workspaces"].items.filter { $0["path"].text != guidePath && (word.isEmpty || $0["label"].text.localizedCaseInsensitiveContains(word)) } }
    private func modules(_ found: [Resource]) -> [String] { var seen = Set<String>(); return found.map(\.module).filter { seen.insert($0).inserted } }
    @ViewBuilder private func workspaces(_ title: String) -> some View {
        Section {
            ForEach(Array(pages.enumerated()), id: \.offset) { _, page in OpenRow(title: page["label"].text, icon: page["icon"].text.isEmpty ? "papan" : page["icon"].text) { model.follow(page) } }
        } header: { if !title.isEmpty { SlHeader(title) } }
        .textCase(nil)
    }
    @ViewBuilder private var officerContent: some View {
        let found = found, modules = modules(found)
        if !pages.isEmpty && !word.isEmpty { workspaces("Dasbor & layanan") }
        if word.isEmpty && found.count > 12 {
            // Banyak modul: satu tingkat per modul. Sedikit, atau sedang mencari: langsung datanya.
            Section {
                ForEach(modules, id: \.self) { name in
                    let look = slModuleIcon(name)
                    OpenRow(title: name, subtitle: "\(found.filter { $0.module == name }.count) jenis data", symbol: look.symbol, color: look.color) { model.push(ModuleRoute(name)) }
                }
            } header: { SlHeader("Modul") }
            .textCase(nil)
        } else {
            ForEach(modules, id: \.self) { name in
                Section { ForEach(found.filter { $0.module == name }) { entry in OpenRow(title: entry.label) { model.push(RecordsRoute(entry)) } } } header: { SlHeader(name) }.textCase(nil)
            }
        }
        if !pages.isEmpty && word.isEmpty { workspaces("Dasbor & layanan") }
    }
    var body: some View {
        let list = RouteList(route: route) { if model.isOfficer { officerContent } else { workspaces("") } }
            .overlay {
                if pages.isEmpty && (found.isEmpty || !model.isOfficer) && !route.loading && route.failure.isEmpty {
                    if word.isEmpty { ContentUnavailableView("Belum ada menu", systemImage: "square.grid.2x2", description: Text("Belum ada menu untuk akun ini. Hubungi administrator untuk memeriksa hak akses.")) }
                    else { ContentUnavailableView.search(text: search) }
                }
            }
            .slChrome(model.isOfficer ? "Data" : "Layanan", large: true)
        if model.isOfficer { list.searchable(text: $search, placement: .navigationBarDrawer(displayMode: .always), prompt: "Cari data atau dasbor") } else { list }
    }
}

func slModuleIcon(_ module: String) -> (symbol: String, color: Color) {
    let name = module.lowercased()
    if name.contains("komando") { return ("scope", Color(.systemRed)) }
    if name.contains("lahan") || name.contains("kawasan") { return ("map", Color(.systemGreen)) }
    if name.contains("okumen") || name.contains("surat") { return ("doc.text", Color(.systemOrange)) }
    if name.contains("engguna") { return ("person.2", Color(.systemIndigo)) }
    return ("folder", SlColor.primary)
}

struct ModuleScreen: View {
    @EnvironmentObject private var model: AppModel
    let route: ModuleRoute
    var body: some View {
        let entries = model.resources.filter { $0.module == route.module }
        RouteList(route: route, title: route.module) { Section { ForEach(entries) { entry in OpenRow(title: entry.label) { model.push(RecordsRoute(entry)) } } } }
            .overlay { if entries.isEmpty && !route.loading { ContentUnavailableView("Belum ada data", systemImage: "folder", description: Text("Modul ini belum tersedia untuk akun Anda.")) } }
            .slChrome(route.module, large: !slLongTitle(route.module))
    }
}

// MARK: - Daftar data

struct RecordsScreen: View {
    @EnvironmentObject private var model: AppModel
    let route: RecordsRoute
    @State private var query: String
    @State private var dialogs = BlockDialogs()
    init(route: RecordsRoute) { self.route = route; _query = State(initialValue: route.query) }
    /// Jawaban server lama (tanpa `item`): nilai kolom digabung sebagai keterangan.
    private func item(_ record: JSONValue) -> JSONValue {
        if record["item"] != .null { return record["item"] }
        let text = record["values"].items.map { NativeGeo.isGeometry($0) ? "Lokasi/batas bidang" : $0.text }.filter { !$0.isEmpty }.joined(separator: " · ")
        return .object(["title": record["title"], "subtitle": .string(text)])
    }
    private func open(_ record: JSONValue) { model.push(RecordRoute(route.resource, id: record["id"].text, label: record["title"].text)) }
    private var blank: Bool { query.isEmpty && route.filters.isEmpty }
    var body: some View {
        let results = route.data["results"].items, filters = route.data["filters"].items, canAdd = route.data["can_add"].flag
        let scope = BlockScope(model, dialogs: dialogs)
        RouteList(route: route, title: route.label) {
            if !filters.isEmpty {
                SlListIntro {
                    // Saringan yang sedang dipakai selalu di depan supaya terlihat tanpa menggeser.
                    SlChipRow { ForEach(filters.filter { $0["active"].flag } + filters.filter { !$0["active"].flag }, id: \.["label"].text) { RecordFilter(filter: $0, route: route) } }
                }
            }
            if !results.isEmpty {
                Section {
                    ForEach(Array(results.enumerated()), id: \.offset) { index, record in
                        BlockRow(item: item(record), scope: scope) { open(record) }
                            .contextMenu {
                                Button { open(record) } label: { Label("Buka", systemImage: "arrow.forward") }
                                Button { slCopy(record["title"].text, model) } label: { Label("Salin nama", systemImage: "doc.on.doc") }
                            }
                            .onAppear { if index >= results.count - 6 { model.loadMore(route) } }
                    }
                } header: { Text(KawasanFormat.number(Double(route.data["count"].integer), digits: 0) + " data").font(.subheadline).foregroundStyle(SlColor.textMuted).padding(.leading, -slHeaderInset) }
                footer: { if route.loadingMore { ProgressView().frame(maxWidth: .infinity).padding(.vertical, 8) } }
                .textCase(nil)
            } else if !route.loading {
                Section {
                    ContentUnavailableView {
                        Label(blank ? "Belum ada data" : "Tidak ditemukan", systemImage: blank ? "tray" : "magnifyingglass")
                    } description: {
                        Text(!blank ? "Ubah kata kunci atau saringannya." : canAdd ? "Ketuk + untuk menambahkan data pertama." : "Data akan tampil di sini setelah tersedia.")
                    } actions: {
                        if !blank { Button("Hapus semua saringan") { query = ""; route.query = ""; route.filters = [:]; model.refresh(route) }.buttonStyle(.bordered) }
                    }
                }
                .listRowBackground(Color.clear)
            }
        }
        .searchable(text: $query, placement: .navigationBarDrawer(displayMode: .always), prompt: "Cari " + route.label.lowercased())
        .toolbar {
            ToolbarItemGroup(placement: .topBarTrailing) {
                SortMenu(route: route)
                if canAdd { Button { if !model.busy { model.newRecord(route.resource) } } label: { Image(systemName: "plus") }.accessibilityLabel("Tambah data").accessibilityIdentifier("records.add") }
            }
        }
        .slChrome(route.label, large: !slLongTitle(route.label))
        .task(id: query) {
            guard query != route.query else { return }
            try? await Task.sleep(for: .milliseconds(400))
            if !Task.isCancelled { route.query = query; model.refresh(route) }
        }
    }
}

private struct RecordFilter: View {
    @EnvironmentObject private var model: AppModel
    let filter: JSONValue
    let route: RecordsRoute
    @State private var choosing = false
    private func pick(_ index: Int) {
        let choices = filter["choices"].items
        for name in filter["params"].items.map(\.text) + choices.flatMap({ $0["params"].dictionary.keys }) { route.filters[name] = nil }
        if choices.indices.contains(index) { for (name, value) in choices[index]["params"].dictionary { route.filters[name] = value.text } }
        model.refresh(route)
    }
    var body: some View {
        let choices = filter["choices"].items, active = filter["active"].flag
        let selected = choices.firstIndex { $0["selected"].flag } ?? 0
        let chip = SlChip(text: active && choices.indices.contains(selected) ? choices[selected]["label"].text : filter["label"].text, selected: active, menu: true)
        if choices.count <= 12 {
            Menu { Picker(filter["label"].text, selection: Binding(get: { selected }, set: { pick($0) })) { ForEach(choices.indices, id: \.self) { Text(choices[$0]["label"].text).tag($0) } } } label: { chip }
                .accessibilityLabel(filter["label"].text)
        } else {
            Button { choosing = true } label: { chip }.buttonStyle(.plain).accessibilityLabel(filter["label"].text)
                .sheet(isPresented: $choosing) {
                    OptionSheet(title: filter["label"].text, options: choices.enumerated().map { (String($0.offset), $0.element["label"].text) }, selected: [String(selected)]) { pick(Int($0.first ?? "0") ?? 0) }
                }
        }
    }
}

private struct SortMenu: View {
    @EnvironmentObject private var model: AppModel
    let route: RecordsRoute
    private func direction(_ sort: JSONValue) -> String {
        let value = sort["value"].text
        return route.sort == value ? "asc" : route.sort == "-" + value ? "desc" : route.sort.isEmpty ? sort["selected"].text : ""
    }
    var body: some View {
        let sorts = route.data["sorts"].items
        if !sorts.isEmpty {
            Menu {
                Section("Urutkan menurut") {
                    ForEach(Array(sorts.enumerated()), id: \.offset) { _, sort in
                        let now = direction(sort)
                        Button { route.sort = (now == "asc" ? "-" : "") + sort["value"].text; model.refresh(route) } label: {
                            if now == "asc" { Label(sort["label"].text, systemImage: "chevron.up") } else if now == "desc" { Label(sort["label"].text, systemImage: "chevron.down") } else { Text(sort["label"].text) }
                        }
                    }
                }
            } label: { Image(systemName: "arrow.up.arrow.down") }
            .accessibilityLabel("Urutkan")
        }
    }
}

// MARK: - Rincian data

struct RecordScreen: View {
    @EnvironmentObject private var model: AppModel
    let route: RecordRoute
    @State private var dialogs = BlockDialogs()
    @State private var deleting = false
    private var process: PageRoute? { route.showProcess ? route.process : nil }
    private var section: Binding<Bool> {
        Binding(get: { route.showProcess }, set: { route.showProcess = $0; if $0 { model.openProcess(route) } })
    }
    @ViewBuilder private func details(_ scope: BlockScope) -> some View {
        let data = route.data, blocks = data["details"].items
        if blocks.isEmpty {
            Section {
                ForEach(Array(data["readonly"].items.enumerated()), id: \.offset) { _, row in
                    FactRow(fact: .object(["label": row["label"], "value": .string(NativeGeo.isGeometry(row["value"]) ? "Lokasi/batas bidang" : row["value"].text)]), scope: scope)
                }
            }
        } else { BlockSections(blocks: blocks, scope: scope) }
        let actions = data["actions"].items, downloads = data["downloads"].items
        if !actions.isEmpty || !downloads.isEmpty {
            Section {
                ForEach(Array(actions.enumerated()), id: \.offset) { _, action in
                    Button { model.openAction(route, name: action["name"].text) } label: { Label(action["label"].text, systemImage: "checkmark.circle") }
                }
                ForEach(Array(downloads.enumerated()), id: \.offset) { _, file in
                    Button { model.openDownload(file, title: route.title) } label: { Label(file["label"].text, systemImage: "arrow.down.circle") }
                }
            } header: { SlHeader("Tindakan") }
            .textCase(nil).disabled(model.busy)
        }
    }
    var body: some View {
        let scope = BlockScope(model, page: process, dialogs: dialogs), data = route.data
        RouteList(route: route, title: route.title, extra: process) {
            if data["badge"] != .null || !data["process"].text.isEmpty {
                SlListIntro {
                    VStack(alignment: .leading, spacing: 12) {
                        if data["badge"] != .null { SlBadge(badge: data["badge"]) }
                        if !data["process"].text.isEmpty {
                            Picker("Bagian", selection: section) { Text("Rincian").tag(false); Text("Proses & lampiran").tag(true) }.pickerStyle(.segmented).labelsHidden()
                        }
                    }
                }
            }
            if let process {
                if process.hasContent { BlockSections(blocks: process.blocks, scope: scope) }
                else if process.failure.isEmpty { SkeletonRows(rows: 4) }
                else { Section { FailureView(text: process.failure) { model.refresh(process) } }.listRowBackground(Color.clear) }
            } else { details(scope) }
        }
        .onChange(of: process?.stale) { if let process, process.stale, model.current === route { model.appear(process) } }
        .toolbar {
            ToolbarItemGroup(placement: .topBarTrailing) {
                if data["can_save"].flag { Button("Ubah") { model.editRecord(route) }.disabled(model.busy).accessibilityIdentifier("record.edit") }
                if route.hasContent {
                    Menu {
                        ShareLink(item: NativeBlocks.summary(route.title, blocks: data["details"].items)) { Label("Bagikan ringkasan", systemImage: "square.and.arrow.up") }
                        if data["can_delete"].flag { Button(role: .destructive) { deleting = true } label: { Label("Hapus data", systemImage: "trash") }.disabled(model.busy) }
                    } label: { Image(systemName: "ellipsis.circle") }
                    .accessibilityLabel("Pilihan lain")
                    .confirmationDialog("Hapus data ini?", isPresented: $deleting, titleVisibility: .visible) {
                        Button("Hapus", role: .destructive) { model.delete(route) }
                        Button("Batal", role: .cancel) {}
                    } message: { Text("Data yang sudah dihapus tidak bisa dikembalikan dari aplikasi. Server menolak bila data masih dipakai di tempat lain.") }
                }
            }
        }
        .blockHost(scope)
        .slChrome(route.title, large: !slLongTitle(route.title))
    }
}

// MARK: - Halaman layanan

struct PageScreen: View {
    @EnvironmentObject private var model: AppModel
    let route: PageRoute
    @State private var dialogs = BlockDialogs()
    var body: some View {
        if let data = route.kawasan { KawasanView(data: data, view: route.view).modifier(RouteLoader(route: route)) } else { list }
    }
    private var list: some View {
        let scope = BlockScope(model, page: route, dialogs: dialogs), page = route.page
        return RouteList(route: route, title: route.title) {
            if page["header"]["badge"] != .null { SlListIntro { SlBadge(badge: page["header"]["badge"]) } }
            if route.blocks.isEmpty { PlainPage(page: page, scope: scope) } else { BlockSections(blocks: route.blocks, scope: scope) }
        }
        .toolbar {
            if page["map"] != .null {
                ToolbarItem(placement: .topBarTrailing) {
                    Button { dialogs.mapOpen = true } label: { Image(systemName: "map") }.accessibilityLabel(page["map"]["left"] != .null ? "Buka pembanding citra" : "Buka peta & lapisan")
                }
            }
        }
        .blockHost(scope)
        .slChrome(route.title, large: !slLongTitle(route.title))
    }
}

/// Server lama tanpa blok: paragraf, formulir, dan tautan apa adanya.
private struct PlainPage: View {
    let page: JSONValue
    let scope: BlockScope
    var body: some View {
        let texts = (page["paragraphs"].items + [page["detail"]]).map(\.text).filter { !$0.isEmpty }
        let forms = page["forms"].items.enumerated().filter { !$0.element["extra"].flag }
        let links = page["links"].items + page["external_links"].items
        SlListIntro {
            VStack(alignment: .leading, spacing: 12) {
                ForEach(Array(texts.enumerated()), id: \.offset) { Text($0.element).font(.body).foregroundStyle(SlColor.text) }
                ForEach(Array(forms), id: \.offset) { index, form in
                    Button { scope.open(.object(["form": .whole(Int64(index))])) } label: { Text(form["title"].text.isEmpty ? "Lanjutkan" : form["title"].text).font(.headline).frame(maxWidth: .infinity) }
                        .buttonStyle(.borderedProminent).controlSize(.large).tint(SlColor.primary).disabled(scope.busy)
                }
            }
        }
        if !links.isEmpty { Section { ForEach(Array(links.enumerated()), id: \.offset) { _, link in OpenRow(title: link["label"].text) { scope.open(link) } } } }
    }
}
