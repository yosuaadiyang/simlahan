import SwiftUI
import UniformTypeIdentifiers
import UIKit

/// Lampiran ganda sebagai satu bagian Form: daftar berkas (geser untuk melepas) dan menu tambah lampiran.
struct NativeAttachments: View {
    @EnvironmentObject private var model: AppModel
    let field: NativeField
    @Binding var files: [String: URL]
    var readOnly = false
    @State private var importing = false
    @State private var camera = false
    private var selected: [String] { files.keys.filter { $0 == field.id || $0.hasPrefix(field.id + "\u{001f}") }.sorted() }
    private var maximum: Int { max(1, field.raw["maximum_files"].integer) }
    @MainActor private func add(_ url: URL, copy: Bool) async throws {
        guard selected.count < maximum else { throw CocoaError(.fileWriteOutOfSpace) }
        var available: String?
        for index in 0..<maximum {
            let suffix = index == 0 ? "" : "\u{001f}" + String(index)
            let candidate = field.id + suffix
            if files[candidate] == nil { available = candidate; break }
        }
        guard let key = available else { throw CocoaError(.fileWriteOutOfSpace) }
        let target: URL
        if copy { target = try await NativeFileImport.copy(url) } else { target = url }
        files[key] = target
    }
    private var errors: String { field.raw["errors"].items.map(\.text).joined(separator: "\n") }
    var body: some View {
        Section {
            ForEach(selected, id: \.self) { key in
                Label(files[key].map { $0.pathExtension.uppercased() + " · " + $0.lastPathComponent } ?? "Berkas", systemImage: "doc.fill")
                    .lineLimit(1).truncationMode(.middle)
                    .swipeActions { if !readOnly { Button(role: .destructive) { files.removeValue(forKey: key) } label: { Label("Lepaskan", systemImage: "trash") } } }
            }
            HStack {
                Menu {
                    Button { importing = true } label: { Label("Pilih berkas", systemImage: "folder") }
                    Button {
                        if UIImagePickerController.isSourceTypeAvailable(.camera) { camera = true }
                        else { model.error = "Kamera tidak tersedia. Gunakan pilihan berkas." }
                    } label: { Label("Ambil foto", systemImage: "camera") }
                } label: { Label("Tambahkan lampiran", systemImage: "paperclip") }
                    .disabled(readOnly || selected.count >= maximum)
                Spacer()
                Text("\(selected.count)/\(maximum)").font(.subheadline).foregroundStyle(SlColor.textMuted).monospacedDigit()
            }
            .fileImporter(isPresented: $importing, allowedContentTypes: [.item], allowsMultipleSelection: true) { result in
                switch result {
                case .success(let urls): Task { await model.perform { for url in urls.prefix(maximum - selected.count) { try await add(url, copy: true) } } }
                case .failure(let error): model.error = error.localizedDescription
                }
            }
            .sheet(isPresented: $camera) { CameraCapture { url in Task { await model.perform { try await add(url, copy: false); camera = false } } }.ignoresSafeArea() }
        } header: {
            slFieldHeader(field.label)
        } footer: {
            if !field.raw["help"].text.isEmpty || !errors.isEmpty {
                VStack(alignment: .leading, spacing: 4) {
                    if !errors.isEmpty { Label(errors, systemImage: "exclamationmark.circle.fill").foregroundStyle(SlColor.danger600) }
                    if !field.raw["help"].text.isEmpty { Text(field.raw["help"].text) }
                }
            }
        }
        .textCase(nil)
    }
}
