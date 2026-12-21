import SwiftUI

/// Isian berulang (daftar objek) sebagai baris-baris Form: ketuk untuk membuka, geser untuk menghapus.
struct NativeObjects: View {
    let field: NativeField
    @Binding var value: JSONValue
    var readOnly: Bool
    @State private var editing = false
    @State private var index = 0
    @State private var row: [String: JSONValue] = [:]
    private var fields: [NativeField] { field.raw["fields"].items.map { NativeField(raw: $0) } }
    private var full: Bool { value.items.count >= max(1, field.raw["maximum"].integer) }
    private func open(_ selected: Int) {
        index = selected
        row = selected < value.items.count ? value.items[selected].dictionary : Dictionary(uniqueKeysWithValues: fields.map { ($0.id, $0.raw["value"]) })
        editing = true
    }
    private func title(_ item: JSONValue) -> String {
        ["nama", "deskripsi", "warga", "kategori"].map { item[$0].text }.first { !$0.isEmpty } ?? "Data"
    }
    /// Lembar penyunting dipasang pada satu baris saja agar tidak tampil ganda.
    private func host<V: View>(_ view: V, _ active: Bool) -> some View {
        view.sheet(isPresented: active ? $editing : .constant(false)) { editor }
    }
    var body: some View {
        if value.items.isEmpty && readOnly {
            host(Text("Belum ada isian.").foregroundStyle(SlColor.textMuted), true)
        }
        ForEach(Array(value.items.enumerated()), id: \.offset) { position, item in
            host(
                Button { open(position) } label: {
                    HStack {
                        Text("\(position + 1). " + title(item)).foregroundStyle(SlColor.text).multilineTextAlignment(.leading)
                        Spacer(minLength: 8)
                        Image(systemName: "chevron.right").font(.footnote.weight(.semibold)).foregroundStyle(Color(.tertiaryLabel))
                    }
                    .contentShape(Rectangle())
                }
                .swipeActions(edge: .trailing, allowsFullSwipe: true) {
                    if !readOnly {
                        Button(role: .destructive) { var rows = value.items; rows.remove(at: position); value = .array(rows) } label: { Label("Hapus", systemImage: "trash") }
                    }
                },
                position == 0
            )
        }
        if !readOnly {
            host(
                Button { open(value.items.count) } label: { Label("Tambah " + field.title.lowercased(), systemImage: "plus.circle.fill") }.disabled(full),
                value.items.isEmpty
            )
        }
    }

    private var editor: some View {
        NavigationStack {
            Form {
                ForEach(fields) { child in
                    NativeFormField(field: child, value: Binding(get: { row[child.id] ?? .null }, set: { row[child.id] = $0 }), file: .constant(nil), path: "workflow/", lookupAllowed: false, readOnly: readOnly)
                        .disabled(readOnly && child.kind != "geometry")
                }
            }
            .scrollDismissesKeyboard(.interactively)
            .navigationTitle(field.title + " \(index + 1)")
            .navigationBarTitleDisplayMode(.inline)
            .toolbar {
                ToolbarItem(placement: .cancellationAction) { Button(readOnly ? "Tutup" : "Batal") { editing = false } }
                if !readOnly {
                    ToolbarItem(placement: .confirmationAction) {
                        Button("Simpan") {
                            var rows = value.items
                            let built = NativePayload.build(fields: field.raw["fields"].items, values: row, normalizeGeometry: false)
                            if index < rows.count { rows[index] = built } else { rows.append(built) }
                            value = .array(rows); editing = false
                        }.fontWeight(.semibold)
                    }
                }
            }
            .slSheetChrome()
        }
        .interactiveDismissDisabled(!readOnly)
    }
}
