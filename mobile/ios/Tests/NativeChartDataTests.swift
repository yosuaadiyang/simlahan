import XCTest
@testable import SimLahan

final class NativeChartDataTests: XCTestCase {
    func testOnlyNumericMeasuredSeriesArePlotted() throws {
        let data=JSONValue.parse(#"{"trend":[{"date":"2030-01-01","pro_pct":20.5,"neutral_pct":30,"contra_pct":49.5,"total":1000},{"date":"2030-01-08","pro_pct":null,"neutral_pct":"missing","contra_pct":true}]}"#)
        let chart=try XCTUnwrap(NativeChartData.charts(data).first)
        XCTAssertEqual(chart.points.map(\.value),[20.5,30.0,49.5]); XCTAssertTrue(chart.percent)
    }
    func testLongPerformancePeriodsUseWeeklyTotals() throws {
        let daily=(0..<63).map { JSONValue.object(["date":.string("day-\($0)"),"activities":.whole(1)]) }
        let detail: JSONValue = .object(["daily":.array(daily),"weekly":.array([.object(["week":.string("2030-W01"),"activities":.whole(12),"points":.number(17.5)])])])
        let charts=NativeChartData.charts(.object(["detail":detail]))
        XCTAssertEqual(charts.count,2); XCTAssertEqual(charts.first?.points.first?.label,"2030-W01"); XCTAssertEqual(charts.last?.points.first?.value,17.5)
    }
}
