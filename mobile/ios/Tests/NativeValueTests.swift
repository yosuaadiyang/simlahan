import XCTest
@testable import SimLahan

/// Nilai yang sama dengan Android NativeValueTest: tanggal dan angka mudah dibaca dalam bahasa Indonesia.
final class NativeValueTests: XCTestCase {
    func testDecimalsUseIndonesianSeparatorsLikeAndroid() {
        XCTAssertEqual([56.0, 100.0, 1234.5].map(slDecimal), ["56", "100", "1.234,5"])
    }
    func testChartGeometryAndLabelsMatchAndroid() {
        XCTAssertEqual(chartLabel("2026-12-09"), "09-12-2026")
        XCTAssertEqual(chartLabel("Minggu 49"), "Minggu 49")
        XCTAssertEqual(chartX(index: 0, count: 1, inset: 8, width: 100), 58)
        XCTAssertEqual((0...2).map { chartX(index: $0, count: 3, inset: 8, width: 100) }, [8, 58, 108])
        XCTAssertEqual([0.0, 58, 100, 116].map { chartIndex(at: $0, total: 116, inset: 8, count: 3) }, [0, 1, 2, 2])
        XCTAssertEqual(summaryValue(.string("2026-12-07")), "07-12-2026")
    }
}
