import XCTest
import MapKit
@testable import SimLahan

final class NativeMapTests: XCTestCase {
    @MainActor func testComparisonUsesPublicTileURLsAndExplicitSides() throws {
        let spec: JSONValue = .object(["url":.string("https://tiles.example/{z}/{x}/{y}.png")])
        let overlay=NativeTileOverlay(spec:spec,side:2,base:false)
        XCTAssertEqual(overlay.side,2)
        XCTAssertFalse(overlay.canReplaceMapContent)
        let path=MKTileOverlayPath(x:2,y:1,z:3,contentScaleFactor:1)
        XCTAssertEqual(overlay.url(forTilePath:path).absoluteString,"https://tiles.example/3/2/1.png")
    }
    @MainActor func testFirstTwoPolygonVerticesRemainVisibleBeforeClosingTheRing() throws {
        let coordinates = [[104.15, 0.87], [104.151, 0.87]]
        let polygon: JSONValue = .object(["type": .string("Polygon"), "coordinates": .array([NativeGeo.sequence(coordinates, close: false)])])
        let display = NativeGeo.display(polygon, measuring: [], vertices: coordinates)
        let objects = NativeGeoCanvas.decodedGeometry(display)
        let vertices = try objects.compactMap { $0 as? MKGeoJSONFeature }.filter { feature in
            guard let properties = feature.properties else { return false }
            let data = try JSONDecoder().decode(JSONValue.self, from: properties)
            return data["title"].text.hasPrefix("Titik ")
        }
        XCTAssertEqual(vertices.count, 2)
        XCTAssertTrue(vertices.allSatisfy { $0.geometry.contains { $0 is MKPointAnnotation } })
    }
}
