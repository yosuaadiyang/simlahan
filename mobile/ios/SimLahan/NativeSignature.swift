import SwiftUI
import UIKit

/// Baris tanda tangan: ketuk untuk menggambar di layar penuh.
struct SignatureControl: View {
    @Binding var value: JSONValue
    var label = "Tanda tangan"
    @State private var drawing = false
    var body: some View {
        Button { drawing = true } label: {
            HStack {
                Label(value.text.isEmpty ? "Gambar tanda tangan" : "Tanda tangan sudah diisi",
                      systemImage: value.text.isEmpty ? "signature" : "checkmark.circle.fill")
                    .foregroundStyle(value.text.isEmpty ? SlColor.link : SlColor.text)
                Spacer()
                if !value.text.isEmpty { Text("Gambar ulang").font(.subheadline).foregroundStyle(SlColor.link) }
            }
            .contentShape(Rectangle())
        }
        .accessibilityLabel(label + (value.text.isEmpty ? ", belum diisi" : ", sudah diisi"))
        .fullScreenCover(isPresented: $drawing) { SignaturePad(title: label) { value = .string($0); drawing = false } }
    }
}

private struct SignaturePad: View {
    @Environment(\.dismiss) private var dismiss
    let title: String
    let save: (String) -> Void
    @State private var strokes: [[CGPoint]] = []
    @State private var active = false
    @State private var size = CGSize(width: 600, height: 200)
    private func finish() {
        let format = UIGraphicsImageRendererFormat(); format.opaque = false
        let image = UIGraphicsImageRenderer(size: CGSize(width: 600, height: 200), format: format).image { context in
            let ink = context.cgContext
            ink.scaleBy(x: 600/max(size.width,1), y: 200/max(size.height,1))
            ink.setStrokeColor(UIColor.black.cgColor); ink.setLineWidth(3); ink.setLineCap(.round); ink.setLineJoin(.round)
            for line in strokes where line.count>1 { ink.beginPath(); ink.move(to: line[0]); ink.addLines(between: Array(line.dropFirst())); ink.strokePath() }
        }
        if let png = image.pngData() { save("data:image/png;base64," + png.base64EncodedString()) }
    }
    var body: some View {
        SlFullScreen(title: title, subtitle: "Gambar dengan jari pada kotak", close: { dismiss() }) {
            VStack(alignment: .leading, spacing: 12) {
                GeometryReader { geometry in
                    // Kertas putih dengan tinta hitam di mode terang maupun gelap, sama dengan hasil PNG.
                    Canvas { context, _ in
                        for line in strokes where line.count>1 { var path = Path(); path.addLines(line); context.stroke(path, with: .color(.black), style: StrokeStyle(lineWidth: 3, lineCap: .round, lineJoin: .round)) }
                    }
                    .background(Color.white)
                    .overlay(alignment: .bottomLeading) {
                        Rectangle().fill(Color.black.opacity(0.25)).frame(height: 1).padding(.horizontal, 20).padding(.bottom, 36)
                    }
                    .clipShape(RoundedRectangle(cornerRadius: SlRadius.card, style: .continuous))
                    .overlay(RoundedRectangle(cornerRadius: SlRadius.card, style: .continuous).strokeBorder(SlColor.border, lineWidth: 1))
                    .gesture(DragGesture(minimumDistance: 0).onChanged { event in
                        if !active { strokes.append([event.location]); active = true }
                        else if !strokes.isEmpty { strokes[strokes.count-1].append(event.location) }
                    }.onEnded { _ in active = false })
                    .onAppear { size = geometry.size }
                    .onChange(of: geometry.size) { _, new in size = new }
                    .accessibilityLabel("Area tanda tangan")
                }.aspectRatio(3, contentMode: .fit)
                Button(role: .destructive) { strokes = [] } label: { Label("Bersihkan", systemImage: "arrow.counterclockwise") }
                    .buttonStyle(.borderless).disabled(strokes.isEmpty)
                Spacer()
            }
            .padding(16)
            .toolbar {
                ToolbarItem(placement: .confirmationAction) {
                    Button("Gunakan") { finish() }.fontWeight(.semibold).disabled(!strokes.contains { $0.count>1 })
                }
            }
        }
    }
}
