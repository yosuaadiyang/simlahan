import SwiftUI
import UIKit

/// Formulir bertahap (mis. LoI): satu langkah per layar dan diakhiri ringkasan. Aturannya di GuidedForm.swift.
struct WorkflowStepsView: View {
    @EnvironmentObject private var model: AppModel
    @Environment(\.dismiss) private var dismiss
    @State private var form: GuidedForm
    /// Halaman hasil dari server setelah kiriman diterima.
    let finished: (AppModel.Page) -> Void
    @State private var leaving = false
    @State private var document: SharedDocument?
    @State private var restored = false
    init(form: JSONValue, finished: @escaping (AppModel.Page) -> Void) { _form = State(initialValue: GuidedForm(form)); self.finished = finished }

    private var step: JSONValue { form.steps[form.step] }
    var body: some View {
        let fields = form.stepFields(form.step).filter { NativePayload.visible($0, values: form.values) }
        let extras = form.extras(form.step)
        Form {
            header
            if form.isLast { ForEach(0..<(form.steps.count - 1), id: \.self) { review($0) } }
            inputs(extras.isEmpty ? fields : fields.filter { $0["type"].text != "file" })
            // Unduhan mendahului isian berkas: surat diunduh, ditandatangani, lalu dilampirkan.
            if !extras.isEmpty {
                WorkflowExtras(extras: extras) { extra in Task { await run(extra) } }
                inputs(fields.filter { $0["type"].text == "file" })
            }
        }
        .id(form.step) // tiap langkah mulai dari atas
        .scrollDismissesKeyboard(.interactively)
        .safeAreaInset(edge: .bottom, spacing: 0) { actions }
        .navigationBarBackButtonHidden(true)
        .toolbar {
            ToolbarItem(placement: .topBarLeading) {
                Button { if form.isEdited { leaving = true } else { dismiss() } } label: { Image(systemName: "xmark") }
                    .disabled(model.busy).accessibilityLabel("Tutup").accessibilityIdentifier("steps.close")
            }
        }
        .confirmationDialog("Tinggalkan formulir?", isPresented: $leaving, titleVisibility: .visible) {
            Button("Simpan draf") { saveDraft(); dismiss() }
            Button("Buang", role: .destructive) { model.store.remove(form.draftKey); dismiss() }
            Button("Batal", role: .cancel) {}
        } message: { Text("Simpan draf bila ingin melanjutkan isian nanti. Draf tetap berada pada perangkat ini.") }
        .toolbar(.hidden, for: .tabBar)
        .slChrome(form.title)
        .sheet(item: $document) { FileShare(url: $0.url) }
        .onAppear {
            guard !restored else { return }
            restored = true
            if let draft = model.store.get(form.draftKey) { form.restore(JSONValue.parse(draft)); model.notice = "Draf sebelumnya dimuat." }
        }
    }

    private var header: some View {
        Section {
            VStack(alignment: .leading, spacing: 4) {
                HStack(spacing: 4) {
                    ForEach(form.steps.indices, id: \.self) { index in Capsule().fill(index <= form.step ? SlColor.primary : Color(.systemGray4)).frame(height: 4) }
                }
                .padding(.bottom, 8).accessibilityHidden(true)
                Text("Langkah \(form.step + 1) dari \(form.steps.count): \(step["title"].text)").font(.subheadline.weight(.semibold)).foregroundStyle(SlColor.primary)
                    .accessibilityIdentifier("steps.position")
                Text(step["heading"].text.isEmpty ? step["title"].text : step["heading"].text).font(.title2.weight(.bold)).foregroundStyle(SlColor.text).accessibilityAddTraits(.isHeader)
                if !step["intro"].text.isEmpty { Text(step["intro"].text).font(.subheadline).foregroundStyle(SlColor.textMuted) }
            }
        }
        .listRowBackground(Color.clear).listRowInsets(EdgeInsets(top: 4, leading: 4, bottom: 0, trailing: 4))
    }
    private func inputs(_ fields: [JSONValue]) -> some View {
        ForEach(fields.map { NativeField(raw: $0) }) { field in
            if field.kind == "file" && field.raw["multiple_upload"].flag {
                NativeAttachments(field: field, files: $form.attachments, readOnly: field.raw["disabled"].flag)
            } else {
                NativeFormField(field: field, value: Binding(get: { form.values[field.id] ?? .null }, set: { form.values[field.id] = $0 }),
                                file: Binding(get: { form.attachments[field.id] }, set: { form.attachments[field.id] = $0 }), path: "workflow/", lookupAllowed: false)
                    .disabled(field.raw["disabled"].flag)
            }
        }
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
                Button("Ubah") { open(index) }.font(.subheadline.weight(.semibold)).disabled(model.busy)
                    .accessibilityLabel("Ubah " + form.steps[index]["title"].text)
            }
        }
        .textCase(nil)
    }
    private var actions: some View {
        HStack(spacing: 12) {
            if form.step > 0 { Button("Kembali") { open(form.step - 1) }.buttonStyle(.bordered).accessibilityIdentifier("steps.back") }
            Button { if form.isLast { Task { await submit() } } else { advance() } } label: {
                Group { if form.isLast { Label(form.title, systemImage: "paperplane.fill") } else { Text("Lanjut") } }
                    .font(.headline).lineLimit(1).minimumScaleFactor(0.8).frame(maxWidth: .infinity)
            }
            .buttonStyle(.borderedProminent).accessibilityIdentifier("steps.next")
        }
        .controlSize(.large).tint(SlColor.primary).disabled(model.busy)
        .padding(.horizontal, 16).padding(.vertical, 10)
        .background(.bar)
    }

    // MARK: Tindakan
    private func fail(_ message: String) {
        model.error = message
        UINotificationFeedbackGenerator().notificationOccurred(.error)
    }
    /// Isian LoI bisa tertunda berhari-hari menunggu tanda tangan, jadi draf disimpan tiap pindah langkah.
    private func saveDraft() { try? model.store.put(form.draftKey, form.draft.text) }
    private func open(_ index: Int) { saveDraft(); model.error = ""; form.open(index) }
    private func advance() {
        saveDraft()
        if form.next() { model.error = "" } else { fail("Lengkapi isian yang ditandai.") }
    }
    private func submit() async {
        guard form.readyToSubmit() else { fail("Lengkapi isian yang ditandai."); return }
        saveDraft()
        await model.perform {
            var data = NativePayload.build(fields: form.fields, values: form.values).dictionary
            let button = form.raw["submit"]
            if !button["name"].text.isEmpty { data[button["name"].text] = button["value"] }
            let page = try await model.send(form.raw["path"].text, data: data, files: form.attachments)
            if case .content(let content, _) = page, let rejected = content.guidedForm, rejected["has_errors"].flag {
                fail(form.reject(rejected))
                return
            }
            if case .file(let url) = page { document = SharedDocument(url: url); return }
            model.store.remove(form.draftKey)
            UINotificationFeedbackGenerator().notificationOccurred(.success)
            finished(page)
        }
    }
    /// Tindakan samping (unduh surat, buat peta area): formulir tetap terbuka.
    private func run(_ extra: JSONValue) async {
        saveDraft()
        await model.perform {
            let file = try await model.runExtra(extra, fields: form.fields, values: form.values)
            let target = extra["attach"].text
            if target.isEmpty { document = SharedDocument(url: file) } else { form.attachments[target] = file; model.notice = extraAttachedNotice }
        }
    }
}
