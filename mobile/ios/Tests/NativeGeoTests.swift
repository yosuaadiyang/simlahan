import XCTest
@testable import SimLahan

final class NativeGeoTests: XCTestCase {
    func testARouteDoesNotGainAnExtraReturnLeg() {
        let points = [[104.15,0.87],[104.151,0.87],[104.151,0.871]]
        XCTAssertEqual(NativeGeo.sequence(points, close: false).items.count, 3)
        XCTAssertEqual(NativeGeo.sequence(points, close: true).items.count, 4)
    }
    func testExteriorEditingPreservesHolesAndOtherParts() {
        let original = JSONValue.parse("[[[[0,0],[1,0],[1,1],[0,0]],[[0.3,0.1],[0.4,0.1],[0.35,0.2],[0.3,0.1]]],[[[3,3],[4,3],[4,4],[3,3]]]]").items
        let exterior = JSONValue.parse("[[0,0],[2,0],[2,2],[0,0]]")
        let changed = NativeGeo.replaceRing(original, part: 0, ring: 0, coordinates: exterior)
        XCTAssertEqual(changed[0].items[1], original[0].items[1])
        XCTAssertEqual(changed[1], original[1])
        XCTAssertNotEqual(original[0].items[0], exterior)
        let hole = JSONValue.parse("[[0.6,0.1],[0.7,0.1],[0.65,0.2],[0.6,0.1]]")
        let added = NativeGeo.replaceRing(changed, part: 0, ring: 2, coordinates: hole)
        XCTAssertEqual(added[0].items.count, 3)
        XCTAssertEqual(added[0].items[0], exterior)
        XCTAssertEqual(changed[0].items.count, 2)
    }
    func testDistanceAndNetAreaUseGeoJSONCoordinates() {
        XCTAssertEqual(NativeGeo.distance([[104.15,0.87],[104.151,0.87]]), 111.18, accuracy: 1)
        let exterior = JSONValue.parse("[[0,0],[1,0],[1,1],[0,0]]")
        let hole = JSONValue.parse("[[0.3,0.1],[0.4,0.1],[0.35,0.2],[0.3,0.1]]")
        let original: [JSONValue] = [.array([exterior, hole])]
        XCTAssertLessThan(NativeGeo.polygonArea(original), NativeGeo.polygonArea([.array([exterior])]))
        XCTAssertGreaterThan(NativeGeo.polygonArea(original), 0)
    }
}
