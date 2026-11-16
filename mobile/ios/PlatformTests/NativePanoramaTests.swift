import XCTest
import MetalKit
import ImageIO
@testable import SimLahan

final class NativePanoramaTests: XCTestCase {
    func testPanoramaMetalPipelineUsesTheCompiledAppLibrary() throws {
        guard let device = MTLCreateSystemDefaultDevice() else { throw XCTSkip("Metal device unavailable on this simulator.") }
        _ = try PanoramaRenderer.makePipeline(device)
    }

    func testLargePanoramaIsDownsampledBeforeTextureAllocation() throws {
        let width = 3000, height = 1500
        let data = Data(repeating: 0, count: width * height * 4)
        let provider = try XCTUnwrap(CGDataProvider(data: data as CFData))
        let image = try XCTUnwrap(CGImage(width: width, height: height, bitsPerComponent: 8, bitsPerPixel: 32,
            bytesPerRow: width * 4, space: CGColorSpaceCreateDeviceRGB(),
            bitmapInfo: CGBitmapInfo(rawValue: CGImageAlphaInfo.noneSkipLast.rawValue), provider: provider,
            decode: nil, shouldInterpolate: false, intent: .defaultIntent))
        let file = FileManager.default.temporaryDirectory.appendingPathComponent(UUID().uuidString + ".png")
        defer { try? FileManager.default.removeItem(at: file) }
        let destination = try XCTUnwrap(CGImageDestinationCreateWithURL(file as CFURL, "public.png" as CFString, 1, nil))
        CGImageDestinationAddImage(destination, image, nil)
        XCTAssertTrue(CGImageDestinationFinalize(destination))
        let decoded = try PanoramaImage.load(file, maximum: 1024)
        XCTAssertLessThanOrEqual(decoded.width, 1024)
        XCTAssertLessThanOrEqual(decoded.height, 1024)
        XCTAssertGreaterThan(decoded.width, 0)
    }

    func testInvalidPanoramaIsRejectedWithoutCreatingATexture() throws {
        let file = FileManager.default.temporaryDirectory.appendingPathComponent(UUID().uuidString + ".jpg")
        defer { try? FileManager.default.removeItem(at: file) }
        try Data("This is not an image".utf8).write(to: file)
        XCTAssertThrowsError(try PanoramaImage.load(file))
    }
}
