import SwiftUI
import UniformTypeIdentifiers
import UIKit

/// Formulir di atas layar sekarang: data, layanan bertahap (LoI), atau laporan lapangan. Aturannya di NativeForm.swift;
/// formulir pendek (balas pesan, unggah satu berkas) setengah layar, sisanya setinggi layar. Padanan Android: FormScreens.kt.
struct FormSheet: View {
    @EnvironmentObject private var model: AppModel
    @Bindable var route: FormRoute
    @State private var leaving = false
    @State private var compact = false
    @State private var detent = PresentationDetent.large

    private var form: NativeForm { route.form }
    private var guided: Bool { !form.steps.isEmpty }
    private var isAction: Bool { route.actionName != nil }
    private var hasBar: Bool { guided || route.kind != .record }
    private var title: String {
        guard route.kind == .record else { return form.title.isEmpty ? "Lengkapi isian" : form.title }
        if isAction { return form.title }
        return route.recordId == nil ? "Tambah " + (route.resource?.label ?? "").lowercased() : "Ubah data"
    }
    private func close() { if form.isEdited { leaving = true } else { model.closeForm(keep: false) } }
    private func dismissKeyboard() { UIApplication.shared.sendAction(#selector(UIResponder.resignFirstResponder), to: nil, from: nil, for: nil) }

    var body: some View {
        NavigationStack {
            Group {
                if route.hasContent { content }
                else if route.failure.isEmpty { Form { SkeletonRows() } }
                else { FailureView(text: route.failure) { model.refresh(route) } }
            }
            .navigationTitle(title).navigationBarTitleDisplayMode(.inline)
            .toolbar {
                ToolbarItem(placement: .cancellationAction) {
                    Button(action: close) { Image(systemName: "xmark") }.disabled(model.busy).accessibilityLabel("Tutup").accessibilityIdentifier(guided ? "steps.close" : "form.close")
                        .confirmationDialog("Tinggalkan formulir?", isPresented: $leaving, titleVisibility: .visible) {
                            if route.kind != .command { Button("Simpan draf") { model.closeForm(keep: true) } }
                            Button("Buang", role: .destructive) { model.closeForm(keep: false) }
                            Button("Lanjut mengisi", role: .cancel) {}
                        } message: { Text(route.kind == .command ? "Isian yang belum dikirim akan hilang." : "Simpan draf bila ingin melanjutkan isian nanti. Draf tetap berada pada perangkat ini.") }
                }
                if route.kind == .record && form.raw["can_save"].flag {
                    ToolbarItem(placement: .confirmationAction) { Button(isAction ? "Jalankan" : "Simpan") { dismissKeyboard(); model.submit(route) }.fontWeight(.semibold).disabled(model.busy).accessibilityIdentifier("form.save") }
                }
                ToolbarItemGroup(placement: .keyboard) { Spacer(); Button("Selesai", action: dismissKeyboard).fontWeight(.semibold) }
            }
            .slSheetChrome(messages: !(hasBar && route.hasContent))
        }
        .presentationDetents(compact ? [.medium, .large] : [.large], selection: $detent).presentationDragIndicator(compact ? .visible : .hidden)
        .interactiveDismissDisabled(model.busy || form.isEdited)
        .onAppear { compact = route.hasContent && form.isCompact; detent = compact ? .medium : .large }
        .filePresenters(active: true)
    }

    private var content: some View {
        ScrollViewReader { reader in
            Form { if guided { stepContent } else { fields } }
                .scrollDismissesKeyboard(.interactively)
                .onChange(of: form.firstError) { if let name = form.firstError { withAnimation { reader.scrollTo("isian:" + name, anchor: .center) } } }
        }
        .id(form.step) // tiap langkah mulai dari atas
        .safeAreaInset(edge: .bottom, spacing: 0) { if hasBar { Group { if guided { stepBar } else { FormBar { submitButton } } }.slBarMessages() } }
    }

    // MARK: Satu halaman
    @ViewBuilder private var fields: some View {
        let writable = route.kind != .record || form.raw["can_save"].flag
        let readonly = route.kind == .record && (route.recordId == nil || isAction) ? form.raw["readonly"].items : []
        if !form.errors.isEmpty {
            Section { Label(form.errors.joined(separator: "\n"), systemImage: "exclamationmark.triangle.fill").foregroundStyle(SlColor.danger700).listRowBackground(SlColor.danger100) }
        }
        if route.recordId != nil && !isAction && !form.title.isEmpty {
            SlListIntro { Text(form.title).font(.title3.weight(.semibold)).foregroundStyle(SlColor.text).accessibilityAddTraits(.isHeader).accessibilityIdentifier("form.title") }
        }
        if form.emergency { SlListIntro { Text("SOS mengirim tanda darurat dan lokasi Anda ke koordinator.").font(.subheadline).foregroundStyle(SlColor.textMuted) } }
        if !readonly.isEmpty { Section { ForEach(Array(readonly.enumerated()), id: \.offset) { _, row in SlKeyValue(label: row["label"].text, value: row["value"].text) } } }
        inputs(form.visibleFields, writable: writable)
        let inlines = form.inlines.filter { writable && $0["can_add"].flag }
        if !inlines.isEmpty {
            Section { ForEach(Array(inlines.enumerated()), id: \.offset) { _, inline in Button { withAnimation { route.form.addInline(inline) } } label: { Label("Tambah " + inline["label"].text, systemImage: "plus.circle.fill") } } }
        }
        extras(form.raw["extras"].items)
    }
    private func inputs(_ fields: [JSONValue], writable: Bool = true) -> some View {
        ForEach(fields.map { NativeField(raw: $0) }) { field in
            let locked = !writable || field.raw["disabled"].flag
            if field.kind == "file" && field.raw["multiple_upload"].flag { NativeAttachments(field: field, files: $route.form.attachments, readOnly: locked) }
            else {
                NativeFormField(field: field, value: Binding(get: { route.form.values[field.id] ?? .null }, set: { route.form.values[field.id] = $0 }),
                                file: Binding(get: { route.form.attachments[field.id] }, set: { route.form.attachments[field.id] = $0 }),
                                path: route.kind == .record ? route.recordPath : "workflow/", lookupAllowed: route.kind == .record, readOnly: locked)
                    .disabled(locked && !["geometry", "file"].contains(field.kind))
            }
        }
    }
    /// Tindakan samping: unduh surat, atau buat berkas yang langsung dilampirkan.
    @ViewBuilder private func extras(_ items: [JSONValue]) -> some View {
        if !items.isEmpty {
            Section {
                ForEach(Array(items.enumerated()), id: \.offset) { _, extra in
                    Button { model.runExtra(extra, route) } label: { Label(extra["label"].text.isEmpty ? extra["title"].text : extra["label"].text, systemImage: extra["attach"].text.isEmpty ? "arrow.down.circle" : "paperclip") }.disabled(model.busy)
                }
            }
        }
    }
    private var submitButton: some View {
        Button { dismissKeyboard(); model.submit(route) } label: {
            Label(form.submitTitle, systemImage: form.emergency ? "sos" : "paperplane.fill").font(.headline).lineLimit(1).minimumScaleFactor(0.8).frame(maxWidth: .infinity)
        }
        .buttonStyle(.borderedProminent).tint(form.emergency ? SlColor.danger600 : SlColor.primary).accessibilityIdentifier("form.submit")
    }

    // MARK: Per langkah (LoI), diakhiri ringkasan
    @ViewBuilder private var stepContent: some View {
        let step = form.steps[form.step], extra = form.extras(form.step)
        let shown = form.stepFields(form.step).filter { NativePayload.visible($0, values: form.values) }
        SlListIntro {
            VStack(alignment: .leading, spacing: 4) {
                HStack(spacing: 4) { ForEach(form.steps.indices, id: \.self) { index in Capsule().fill(index <= form.step ? SlColor.primary : Color(.systemGray4)).frame(height: 4) } }
                    .padding(.bottom, 8).accessibilityHidden(true)
                Text("Langkah \(form.step + 1) dari \(form.steps.count): \(step["title"].text)").font(.subheadline.weight(.semibold)).foregroundStyle(SlColor.primary).accessibilityIdentifier("steps.position")
                Text(step["heading"].text.isEmpty ? step["title"].text : step["heading"].text).font(.title2.weight(.bold)).foregroundStyle(SlColor.text).accessibilityAddTraits(.isHeader)
                if !step["intro"].text.isEmpty { Text(step["intro"].text).font(.subheadline).foregroundStyle(SlColor.textMuted) }
            }
        }
        if form.isLast { ForEach(0..<(form.steps.count - 1), id: \.self) { review($0) } }
        inputs(extra.isEmpty ? shown : shown.filter { $0["type"].text != "file" })
        // Unduhan mendahului isian berkas: surat diunduh, ditandatangani, lalu dilampirkan.
        extras(extra)
        if !extra.isEmpty { inputs(shown.filter { $0["type"].text == "file" }) }
    }
    /// Ringkasan satu langkah pada langkah terakhir; isian kosong tidak ditampilkan.
    private func review(_ index: Int) -> some View {
        let rows = form.stepFields(index).map { ($0["label"].text, form.answer($0)) }.filter { !$0.1.isEmpty }
        return Section {
            if rows.isEmpty { Text("Belum ada isian.").foregroundStyle(SlColor.textMuted) }
            ForEach(Array(rows.enumerated()), id: \.offset) { _, row in SlKeyValue(label: row.0, value: row.1) }
        } header: {
            HStack {
                Text(form.steps[index]["title"].text).font(.headline).foregroundStyle(SlColor.text)
                Spacer()
                Button("Ubah") { model.openStep(route, index) }.font(.subheadline.weight(.semibold)).disabled(model.busy).accessibilityLabel("Ubah " + form.steps[index]["title"].text)
            }
        }
        .textCase(nil)
    }
    private var stepBar: some View {
        FormBar {
            if form.step > 0 { Button("Kembali") { model.openStep(route, form.step - 1) }.buttonStyle(.bordered).tint(SlColor.primary).accessibilityIdentifier("steps.back") }
            Button { dismissKeyboard(); if form.isLast { model.submit(route) } else { model.nextStep(route) } } label: {
                Group { if form.isLast { Label(form.submitTitle, systemImage: "paperplane.fill") } else { Text("Lanjut") } }.font(.headline).lineLimit(1).minimumScaleFactor(0.8).frame(maxWidth: .infinity)
            }
            .buttonStyle(.borderedProminent).tint(SlColor.primary).accessibilityIdentifier("steps.next")
        }
    }
}

/// Tombol utama tetap di bawah, di atas papan ketik.
private struct FormBar<Content: View>: View {
    @EnvironmentObject private var model: AppModel
    @ViewBuilder var content: () -> Content
    var body: some View {
        HStack(spacing: 12) { content() }.controlSize(.large).disabled(model.busy)
            .padding(.horizontal, 16).padding(.vertical, 10).background(.bar)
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
                if downloadPath.contains("/foto-360/") { Button { model.openPanorama(downloadPath, title: field.title) } label: { Label("Lihat foto 360°", systemImage: "pano") }.disabled(model.busy) }
                else { Button { model.openFile(downloadPath) } label: { Label("Buka lampiran tersimpan", systemImage: "doc") }.disabled(model.busy) }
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

    /// Pilihan sedikit dan sudah lengkap: menu sistem, tanpa pindah layar.
    private var isShortChoice: Bool { field.raw["lookup"].text.isEmpty && (1...8).contains(field.raw["choices"].items.count) }
    private var shortChoices: [JSONValue] {
        let listed = field.raw["choices"].items
        return listed.contains { $0["value"].text.isEmpty } || field.raw["required"].flag && !value.text.isEmpty ? listed : [.object(["value": .string(""), "label": .string("Pilih…")])] + listed
    }
    private var choiceLabel: some View {
        let empty = selectedLabels.isEmpty && (value.text.isEmpty || field.kind == "multiple")
        return HStack {
            Text(empty ? "Pilih…" : selectedLabels.isEmpty ? value.text : selectedLabels).foregroundStyle(empty ? SlColor.textSubtle : SlColor.text).multilineTextAlignment(.leading)
            Spacer(minLength: 8)
            Image(systemName: "chevron.up.chevron.down").font(.footnote.weight(.semibold)).foregroundStyle(SlColor.textMuted)
        }
        .contentShape(Rectangle())
    }

    private var decoratedRow: some View {
            row
                .id("isian:" + field.id)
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
        case "choice" where isShortChoice:
            Menu { Picker(field.title, selection: text) { ForEach(Array(shortChoices.enumerated()), id: \.offset) { _, option in Text(option["label"].text).tag(option["value"].text) } } } label: { choiceLabel }
                .accessibilityLabel(field.title + ", " + (selectedLabels.isEmpty ? "Pilih" : selectedLabels))
        case "choice", "multiple":
            Button { choices = choices.isEmpty ? field.raw["choices"].items : choices; search = ""; choosing = true } label: {
                choiceLabel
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
        let shown = choices.filter { search.isEmpty || $0["label"].text.localizedCaseInsensitiveContains(search) }
        return NavigationStack {
            List {
                if !field.raw["required"].flag {
                    Section {
                        Button(role: .destructive) { value = field.kind == "multiple" ? .array([]) : .string(""); if field.kind == "choice" { choosing = false } } label: { Text("Kosongkan pilihan") }
                    }
                }
                Section {
                    ForEach(Array(shown.enumerated()), id: \.offset) { _, option in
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
            .overlay { if shown.isEmpty { ContentUnavailableView.search(text: search) } }
            .searchable(text: $search, placement: .navigationBarDrawer(displayMode: .always), prompt: "Cari pilihan")
            .navigationTitle(field.title)
            .navigationBarTitleDisplayMode(.inline)
            .toolbar {
                ToolbarItem(placement: field.kind == "multiple" ? .confirmationAction : .cancellationAction) {
                    Button(field.kind == "multiple" ? "Selesai" : "Tutup") { choosing = false }.fontWeight(field.kind == "multiple" ? .semibold : .regular)
                }
            }
            .slDisclaimer()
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
