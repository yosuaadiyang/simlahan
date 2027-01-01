import XCTest
@testable import SimLahan

final class NativeChartDataTests: XCTestCase {
    func testOnlyNumericMeasuredPointsArePlotted() {
        let chart = NativeChart(JSONValue.parse(#"""
        {"type":"chart","title":"Tren dukungan","unit":"%","line":true,"full":100,"points":[
          {"label":"2030-01-01","series":"Mendukung","value":20.5},{"label":"2030-01-01","series":"Netral","value":30},
          {"label":"2030-01-08","series":"Mendukung","value":null},{"label":"2030-01-08","series":"Netral","value":"kosong"}]}
        """#))
        XCTAssertEqual(chart.points.map(\.value), [20.5, 30])
        XCTAssertEqual(chart.full, 100); XCTAssertFalse(chart.bars)
    }
    func testCountsUseBarsWithoutAFixedMaximum() {
        let chart = NativeChart(JSONValue.parse(#"{"type":"chart","title":"Kegiatan","unit":"","points":[{"label":"Minggu 1","series":"","value":12}]}"#))
        XCTAssertNil(chart.full); XCTAssertTrue(chart.bars)
    }
}
