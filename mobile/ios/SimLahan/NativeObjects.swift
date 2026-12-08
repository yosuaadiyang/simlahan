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
        VStack(alignment: .leading, spacing: 6) {
            Text(field.title).font(SlType.titleSmall).foregroundStyle(SlColor.gray950)
            if value.items.isEmpty { Text("Belum ada isian.").font(SlType.bodySmall).foregroundStyle(SlColor.textMuted) }
            ForEach(Array(value.items.enumerated()), id: \.offset) { position, item in
                HStack {
                    Button("\(position + 1). " + (["nama", "deskripsi", "warga", "kategori"].map { item[$0].text }.first { !$0.isEmpty } ?? "Data")) { open(position) }
                        .buttonStyle(SlLinkStyle()).frame(maxWidth: .infinity, alignment: .leading)
                    if !readOnly { Button("Hapus") { var rows = value.items; rows.remove(at: position); value = .array(rows) }.buttonStyle(SlLinkStyle(color: SlColor.danger600)) }
                }
            }
            if !readOnly {
                Button { open(value.items.count) } label: { SlButtonLabel("Tambah " + field.title.lowercased(), icon: .plus) }
                    .buttonStyle(SlLinkStyle()).disabled(value.items.count >= max(1, field.raw["maximum"].integer))
            }
        }
        .slCard(padding: 14)
        .fullScreenCover(isPresented: $editing) {
            SlFullScreen(title: field.title, subtitle: "Isian \(index + 1)", close: { editing = false }) {
                VStack(spacing: 0) {
                    SlScroll(spacing: 14) {
                        ForEach(fields) { child in
                            NativeFormField(field: child, value: Binding(get: { row[child.id] ?? .null }, set: { row[child.id] = $0 }), file: .constant(nil), path: "workflow/", lookupAllowed: false, readOnly: readOnly)
                                .disabled(readOnly && child.kind != "geometry")
                        }
                    }
                    HStack(spacing: 12) {
                        Button("Tutup") { editing = false }.buttonStyle(SlButtonStyle(kind: .outline))
                        if !readOnly {
                            Button {
                                var rows = value.items
                                let built = NativePayload.build(fields: field.raw["fields"].items, values: row, normalizeGeometry: false)
                                if index < rows.count { rows[index] = built } else { rows.append(built) }
                                value = .array(rows); editing = false
                            } label: { SlButtonLabel("Simpan ke laporan", icon: .check) }.buttonStyle(SlButtonStyle(kind: .primary, fullWidth: true))
                        }
                    }
                    .padding(16).background(SlColor.surface.ignoresSafeArea(edges: .bottom))
                    .overlay(alignment: .top) { Rectangle().fill(SlColor.border).frame(height: 1) }
                }
            }
        }
    }
}
