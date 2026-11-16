import SwiftUI
import UIKit

struct SignatureControl: View {
    @Binding var value: JSONValue
    @State private var drawing = false
    var body: some View {
        Button(value.text.isEmpty ? "Gambar tanda tangan" : "Tanda tangan sudah diisi — gambar ulang", systemImage: "signature") { drawing = true }
            .sheet(isPresented: $drawing) { SignaturePad { value = .string($0); drawing = false } }
    }
}

private struct SignaturePad: View {
    @Environment(\.dismiss) private var dismiss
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
        NavigationStack {
            VStack(alignment: .leading, spacing: 20) {
                Text("Gambar dengan jari pada kotak di bawah.")
                GeometryReader { geometry in
                    Canvas { context, _ in
                        for line in strokes where line.count>1 { var path = Path(); path.addLines(line); context.stroke(path, with: .color(.black), style: StrokeStyle(lineWidth: 3, lineCap: .round, lineJoin: .round)) }
                    }
                    .background(.white).overlay(Rectangle().stroke(.gray))
                    .gesture(DragGesture(minimumDistance: 0).onChanged { event in
                        if !active { strokes.append([event.location]); active = true }
                        else if !strokes.isEmpty { strokes[strokes.count-1].append(event.location) }
                    }.onEnded { _ in active = false })
                    .onAppear { size = geometry.size }
                    .onChange(of: geometry.size) { _, new in size = new }
                }.aspectRatio(3, contentMode: .fit)
                Button("Bersihkan") { strokes = [] }
                Spacer()
            }.padding()
            .navigationTitle("Tanda tangan").navigationBarTitleDisplayMode(.inline)
            .toolbar { ToolbarItem(placement: .cancellationAction) { Button("Batal") { dismiss() } }; ToolbarItem(placement: .confirmationAction) { Button("Gunakan") { finish() }.disabled(!strokes.contains { $0.count>1 }) } }
        }
    }
}
