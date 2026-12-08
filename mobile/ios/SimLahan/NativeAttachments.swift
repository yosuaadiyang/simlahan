import SwiftUI
import UniformTypeIdentifiers
import UIKit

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
    var body: some View {
        VStack(alignment: .leading, spacing: 0) {
            SlFieldLabel(field.label + (field.raw["required"].flag ? " *" : ""))
            HStack(spacing: 8) {
                Button { importing = true } label: { SlButtonLabel("Pilih berkas", icon: .paperclip) }.buttonStyle(SlButtonStyle(kind: .outline))
                Button {
                    if UIImagePickerController.isSourceTypeAvailable(.camera) { camera = true }
                    else { model.error = "Kamera tidak tersedia. Gunakan pilihan berkas." }
                } label: { SlButtonLabel("Kamera", icon: .camera) }.buttonStyle(SlButtonStyle(kind: .outline))
            }.disabled(readOnly || selected.count >= maximum)
            Text("\(selected.count)/\(maximum) berkas dipilih").font(SlType.bodySmall).foregroundStyle(SlColor.textMuted).padding(.top, 6)
            ForEach(selected, id: \.self) { key in
                HStack {
                    SlIcon(.paperclip, size: 16).foregroundStyle(SlColor.textMuted)
                    Text(files[key]?.pathExtension.uppercased() ?? "Berkas").font(SlType.bodySmall).foregroundStyle(SlColor.text)
                    Spacer()
                    if !readOnly { Button("Lepaskan") { files.removeValue(forKey: key) }.buttonStyle(SlLinkStyle(color: SlColor.danger600, font: .sl(13, 600))) }
                }.padding(.top, 4)
            }
            if !field.raw["help"].text.isEmpty { SlHelp(field.raw["help"].text) }
            if !field.raw["errors"].items.isEmpty { SlFieldError(field.raw["errors"].items.map(\.text).joined(separator: "\n")) }
        }
        .frame(maxWidth: .infinity, alignment: .leading)
        .fileImporter(isPresented: $importing, allowedContentTypes: [.item], allowsMultipleSelection: true) { result in
            switch result {
            case .success(let urls): Task { await model.perform { for url in urls.prefix(maximum - selected.count) { try await add(url, copy: true) } } }
            case .failure(let error): model.error = error.localizedDescription
            }
        }
        .sheet(isPresented: $camera) { CameraCapture { url in Task { await model.perform { try await add(url, copy: false); camera = false } } } }
    }
}
