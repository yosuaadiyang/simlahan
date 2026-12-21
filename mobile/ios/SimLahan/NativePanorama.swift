import SwiftUI
import MetalKit
import ImageIO

enum PanoramaImage {
    static func load(_ url: URL, maximum: Int = 4096) throws -> CGImage {
        guard let source = CGImageSourceCreateWithURL(url as CFURL, [kCGImageSourceShouldCache: false] as CFDictionary),
              let image = CGImageSourceCreateThumbnailAtIndex(source, 0, [
                kCGImageSourceCreateThumbnailFromImageAlways: true,
                kCGImageSourceThumbnailMaxPixelSize: maximum,
                kCGImageSourceCreateThumbnailWithTransform: true,
            ] as CFDictionary) else { throw CocoaError(.fileReadCorruptFile) }
        return image
    }
}

// Construction runs on a worker; the completed renderer is then owned by MTKView.
final class PanoramaRenderer: NSObject, MTKViewDelegate, @unchecked Sendable {
    struct Camera { var yaw: Float; var pitch: Float; var tangent: Float; var aspect: Float }
    var yaw: Float = 0
    var pitch: Float = 0
    var fov: Float = 65
    private let queue: MTLCommandQueue
    private let pipeline: MTLRenderPipelineState
    private let texture: MTLTexture
    static func makePipeline(_ device: MTLDevice) throws -> MTLRenderPipelineState {
        let library = try device.makeDefaultLibrary(bundle: .main)
        let descriptor = MTLRenderPipelineDescriptor()
        descriptor.vertexFunction = library.makeFunction(name: "panoramaVertex")
        descriptor.fragmentFunction = library.makeFunction(name: "panoramaFragment")
        descriptor.colorAttachments[0].pixelFormat = .bgra8Unorm
        return try device.makeRenderPipelineState(descriptor: descriptor)
    }
    init(device: MTLDevice, file: URL) throws {
        guard let queue = device.makeCommandQueue() else { throw CocoaError(.featureUnsupported) }
        self.queue = queue
        pipeline = try Self.makePipeline(device)
        texture = try MTKTextureLoader(device: device).newTexture(cgImage: PanoramaImage.load(file), options: [.SRGB: false])
        super.init()
    }
    func mtkView(_ view: MTKView, drawableSizeWillChange size: CGSize) {}
    func draw(in view: MTKView) {
        guard let drawable = view.currentDrawable, let pass = view.currentRenderPassDescriptor,
              let command = queue.makeCommandBuffer(), let encoder = command.makeRenderCommandEncoder(descriptor: pass) else { return }
        var camera = Camera(yaw: yaw, pitch: pitch, tangent: tan(fov * .pi / 360),
                            aspect: Float(view.drawableSize.width / max(1, view.drawableSize.height)))
        encoder.setRenderPipelineState(pipeline)
        encoder.setFragmentBytes(&camera, length: MemoryLayout<Camera>.stride, index: 0)
        encoder.setFragmentTexture(texture, index: 0)
        encoder.drawPrimitives(type: .triangleStrip, vertexStart: 0, vertexCount: 4)
        encoder.endEncoding(); command.present(drawable); command.commit()
    }
}

private struct PanoramaCanvas: UIViewRepresentable {
    let file: URL
    let yaw: Float, pitch: Float, fov: Float
    let error: (String) -> Void
    final class Coordinator {
        var renderer: PanoramaRenderer?
        var loading: Task<Void, Never>?
        var yaw: Float = 0
        var pitch: Float = 0
        var fov: Float = 65
    }
    func makeCoordinator() -> Coordinator { Coordinator() }
    func makeUIView(context: Context) -> MTKView {
        let view = MTKView()
        view.device = MTLCreateSystemDefaultDevice()
        view.colorPixelFormat = .bgra8Unorm
        view.isPaused = true; view.enableSetNeedsDisplay = true
        let source = file
        let coordinator = context.coordinator
        coordinator.loading = Task { @MainActor [weak view, weak coordinator] in
            do {
                guard let device = view?.device else { throw CocoaError(.featureUnsupported) }
                let renderer = try await Task.detached(priority: .userInitiated) { try PanoramaRenderer(device: device, file: source) }.value
                guard !Task.isCancelled, let view, let coordinator else { return }
                renderer.yaw = coordinator.yaw; renderer.pitch = coordinator.pitch; renderer.fov = coordinator.fov
                coordinator.renderer = renderer; view.delegate = renderer; view.setNeedsDisplay()
            } catch {
                if !Task.isCancelled { self.error("Foto 360° belum dapat ditampilkan. Buka berkas asli atau unduh ulang.") }
            }
        }
        return view
    }
    func updateUIView(_ view: MTKView, context: Context) {
        context.coordinator.yaw = yaw; context.coordinator.pitch = pitch; context.coordinator.fov = fov
        context.coordinator.renderer?.yaw = yaw
        context.coordinator.renderer?.pitch = pitch
        context.coordinator.renderer?.fov = fov
        view.setNeedsDisplay()
    }
    static func dismantleUIView(_ view: MTKView, coordinator: Coordinator) {
        coordinator.loading?.cancel(); view.delegate = nil; coordinator.renderer = nil
    }
}

struct NativePanoramaView: View {
    @Environment(\.dismiss) private var dismiss
    let file: URL, title: String
    @State private var yaw: Float = 0
    @State private var pitch: Float = 0
    @State private var fov: Float = 65
    @State private var dragStart: SIMD2<Float>?
    @State private var zoomStart: Float?
    @State private var error = ""
    @State private var sharing = false
    var body: some View {
        SlFullScreen(title: title.isEmpty ? "Foto 360°" : title, subtitle: "Geser untuk melihat sekeliling", close: { dismiss() }) {
            ZStack(alignment: .bottom) {
                PanoramaCanvas(file: file, yaw: yaw, pitch: pitch, fov: fov) { error = $0 }
                    .frame(maxWidth: .infinity, maxHeight: .infinity)
                    .background(Color.black)
                    .ignoresSafeArea(edges: .horizontal)
                    .gesture(DragGesture(minimumDistance: 1).onChanged { event in
                        if dragStart == nil { dragStart = SIMD2(yaw, pitch) }
                        yaw = (dragStart?.x ?? 0) - Float(event.translation.width) * 0.003
                        pitch = min(1.48, max(-1.48, (dragStart?.y ?? 0) + Float(event.translation.height) * 0.003))
                    }.onEnded { _ in dragStart = nil })
                    .simultaneousGesture(MagnificationGesture().onChanged { scale in
                        if zoomStart == nil { zoomStart = fov }
                        fov = min(100, max(25, (zoomStart ?? 65) / Float(scale)))
                    }.onEnded { _ in zoomStart = nil })
                VStack(spacing: 8) {
                    if !error.isEmpty { SlMessage(text: error, failure: true) }
                    HStack(spacing: 4) {
                        panoramaButton("chevron.left", "Putar ke kiri") { yaw -= 0.35 }
                        panoramaButton("minus.magnifyingglass", "Perkecil") { fov = min(100, fov * 1.25) }
                        panoramaButton("scope", "Atur ulang") { yaw = 0; pitch = 0; fov = 65 }
                        panoramaButton("plus.magnifyingglass", "Perbesar") { fov = max(25, fov * 0.8) }
                        panoramaButton("chevron.right", "Putar ke kanan") { yaw += 0.35 }
                    }
                    .padding(6)
                    .background(.regularMaterial, in: Capsule())
                }
                .padding(12)
            }
            .toolbar {
                ToolbarItem(placement: .topBarTrailing) {
                    Button { sharing = true } label: { Image(systemName: "square.and.arrow.up") }.accessibilityLabel("Bagikan berkas asli")
                }
            }
            .sheet(isPresented: $sharing) { FileShare(url: file) }
        }
    }
    private func panoramaButton(_ symbol: String, _ label: String, action: @escaping () -> Void) -> some View {
        Button(action: action) { Image(systemName: symbol).font(.body.weight(.semibold)).frame(width: 44, height: 40) }
            .foregroundStyle(SlColor.text).accessibilityLabel(label)
    }
}

struct NativePanoramaButton: View {
    @EnvironmentObject private var model: AppModel
    let path: String, title: String
    @State private var file: SharedDocument?
    var body: some View {
        Button {
            Task { await model.perform {
                var c = URLComponents(); c.queryItems = [URLQueryItem(name: "path", value: path)]
                let result = try await model.api.call("workflow/?" + (c.percentEncodedQuery ?? ""))
                guard !result["download"].text.isEmpty else { throw CocoaError(.fileReadCorruptFile) }
                file = SharedDocument(url: try await model.api.download(result["download"].text))
            } }
        } label: { Label("Lihat foto 360°", systemImage: SlIconName.panorama.symbol) }
        .disabled(model.busy)
        .fullScreenCover(item: $file) { item in NativePanoramaView(file: item.url, title: title) }
    }
}
