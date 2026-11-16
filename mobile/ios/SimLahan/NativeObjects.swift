import SwiftUI

struct NativeObjects: View {
    let field: NativeField
    @Binding var value: JSONValue
    var readOnly: Bool
    @State private var editing = false
    @State private var index = 0
    @State private var row: [String: JSONValue] = [:]
    private var fields: [NativeField] { field.raw["fields"].items.map { NativeField(raw: $0) } }
    private func open(_ selected: Int) {
        index = selected
        row = selected < value.items.count ? value.items[selected].dictionary : Dictionary(uniqueKeysWithValues: fields.map { ($0.id, $0.raw["value"]) })
        editing = true
    }
    var body: some View {
        VStack(alignment: .leading, spacing: 12) {
            Text(field.label).font(.headline)
            ForEach(Array(value.items.enumerated()), id: \.offset) { position, item in
                HStack {
                    Button("\(position + 1). " + (["nama", "deskripsi", "warga", "kategori"].map { item[$0].text }.first { !$0.isEmpty } ?? "Data")) { open(position) }
                    Spacer()
                    if !readOnly { Button("Hapus", role: .destructive) { var rows = value.items; rows.remove(at: position); value = .array(rows) } }
                }
            }
            if !readOnly { Button("Tambah data", systemImage: "plus") { open(value.items.count) }.disabled(value.items.count >= max(1, field.raw["maximum"].integer)) }
        }
        .sheet(isPresented: $editing) {
            NavigationStack {
                Form {
                    ForEach(fields) { child in
                        NativeFormField(field: child, value: Binding(get: { row[child.id] ?? .null }, set: { row[child.id] = $0 }), file: .constant(nil), path: "workflow/", lookupAllowed: false, readOnly: readOnly)
                            .disabled(readOnly && child.kind != "geometry")
                    }
                }
                .navigationTitle(field.label).navigationBarTitleDisplayMode(.inline)
                .toolbar {
                    ToolbarItem(placement: .cancellationAction) { Button("Tutup") { editing = false } }
                    if !readOnly { ToolbarItem(placement: .confirmationAction) { Button("Simpan") { var rows = value.items; if index < rows.count { rows[index] = NativePayload.build(fields: field.raw["fields"].items, values: row, normalizeGeometry: false) } else { rows.append(NativePayload.build(fields: field.raw["fields"].items, values: row, normalizeGeometry: false)) }; value = .array(rows); editing = false } } }
                }
            }
        }
    }
}
