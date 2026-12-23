import XCTest
@testable import SimLahan

/// Isi layar peta kawasan dari kontrak bersama; padanan Android: KawasanTest.kt.
final class KawasanTests: XCTestCase {
    private func load(_ key: String) throws -> KawasanData { KawasanData(try sharedContract("kawasan-screen", for: Self.self)[key]) }

    func testReadsLotsModesAndLinks() throws {
        let everyone = try load("public"), staff = try load("staff")
        XCTAssertEqual(everyone.lots.count, 11)
        XCTAssertEqual(everyone.modes.map(\.key), ["status", "use"])
        XCTAssertEqual(staff.modes.map(\.key), ["stage", "status", "use"])
        for data in [everyone, staff] { for mode in data.modes { XCTAssertEqual(mode.items.reduce(0) { $0 + $1.count }, data.lots.count) } }
        let lot = try XCTUnwrap(everyone.lot("CONTOH-RMP-10"))
        XCTAssertEqual(lot.request, "/portal/investasi/ajukan/?lahan=CONTOH-RMP-10")
        XCTAssertEqual(lot.manage, "")
        XCTAssertEqual(lot.capacity.first?.percent, 60)
        XCTAssertNil(try XCTUnwrap(lot.capacity.last).percent)
        XCTAssertTrue(try XCTUnwrap(staff.lot("CONTOH-RMP-10")).manage.hasPrefix("/admin/kawasan/peta/?"))
    }
    func testFiltersByTextColorAndZoneTogether() throws {
        let data = try load("public"), status = data.mode("status")
        func codes(_ query: String = "", _ keys: Set<String> = [], _ zone: String = "") -> [String] { data.filter(query: query, mode: status, keys: keys, zone: zone).map(\.code) }
        XCTAssertEqual(codes("", ["tersedia"]).count, 2)
        XCTAssertEqual(codes("", ["tersedia", "verifikasi"]).count, 3)
        XCTAssertEqual(codes("PARIWISATA rmp-11"), ["CONTOH-RMP-11"])
        XCTAssertEqual(codes("tidak ada"), [])
        let zone = try XCTUnwrap(data.lot("CONTOH-RMP-10")).zone
        XCTAssertTrue(codes("", [], zone).contains("CONTOH-RMP-10"))
        XCTAssertTrue(data.filter(query: "", mode: status, keys: [], zone: zone).allSatisfy { $0.zone == zone })
    }
    func testColorsFollowTheChosenMode() throws {
        let data = try load("public"), lot = try XCTUnwrap(data.lot("CONTOH-RMP-10"))
        XCTAssertEqual(data.color(lot, data.mode("status")), "#22a563")
        XCTAssertNotEqual(data.color(lot, data.mode("use")), "#22a563")
    }
    func testTotalsUseTheServerFormat() throws {
        let data = try load("public"), lot = try XCTUnwrap(data.lot("CONTOH-RMP-11"))
        XCTAssertEqual(KawasanFormat.summary(data.lots), data.subtitle)
        XCTAssertEqual(KawasanFormat.rupiah((lot.areaM2 * lot.rate).rounded()), lot.estimate)
        XCTAssertEqual(KawasanFormat.hectares(1_000_000), "100 ha")
        XCTAssertEqual(KawasanFormat.hectares(12_345_000), "1.234,5 ha")
    }
    func testSelectionBuildsOneRequestAndSkipsClosedLots() throws {
        let data = try load("public")
        let chosen = KawasanSelection(data, codes: ["CONTOH-RMP-10", "CONTOH-RMP-09", "CONTOH-RMP-05"])
        XCTAssertEqual(chosen.requestPath, "/portal/investasi/ajukan/?lahan=CONTOH-RMP-10,CONTOH-RMP-09")
        XCTAssertEqual(chosen.refused, ["CONTOH-RMP-05"])
        XCTAssertTrue(chosen.kmlPath.hasSuffix("CONTOH-RMP-10,CONTOH-RMP-09,CONTOH-RMP-05"))
        XCTAssertTrue(chosen.estimate.hasPrefix("Rp"))
        XCTAssertEqual(KawasanSelection(data, codes: []).requestPath, "")
        XCTAssertEqual(KawasanSelection(try load("staff"), codes: ["CONTOH-RMP-10"]).requestPath, "")
    }
    func testShapeKnowsInsideHolesAndLines() throws {
        for lot in try load("public").lots {
            XCTAssertTrue(lot.shape.contains(longitude: try XCTUnwrap(lot.longitude), latitude: try XCTUnwrap(lot.latitude)), lot.code)
        }
        let ring = KawasanShape(JSONValue.parse(#"{"type":"Polygon","coordinates":[[[0,0],[10,0],[10,10],[0,10],[0,0]],[[4,4],[6,4],[6,6],[4,6],[4,4]]]}"#))
        XCTAssertTrue(ring.contains(longitude: 1, latitude: 1))
        XCTAssertFalse(ring.contains(longitude: 5, latitude: 5))
        XCTAssertFalse(ring.contains(longitude: 11, latitude: 5))
        let line = KawasanShape(JSONValue.parse(#"{"type":"MultiLineString","coordinates":[[[0,0],[10,0],[10,10]]]}"#))
        XCTAssertFalse(line.isEmpty); XCTAssertFalse(line.closed); XCTAssertFalse(line.contains(longitude: 9, latitude: 1))
        let empty = KawasanShape(.null)
        XCTAssertTrue(empty.isEmpty); XCTAssertFalse(empty.contains(longitude: 0, latitude: 0))
    }
    func testPanelSitsBesideTheMapOnWideScreensAndSmallPhonesOnTheirSide() {
        XCTAssertTrue(kawasanIsWide(width: 744, lyingDown: false))
        XCTAssertTrue(kawasanIsWide(width: 667, lyingDown: true))
        XCTAssertFalse(kawasanIsWide(width: 667, lyingDown: false))
        XCTAssertFalse(kawasanIsWide(width: 393, lyingDown: false))
    }
}

/// Kontrak bersama Android/iOS dari mobile/contracts (sumber daya bundel uji, atau folder lewat variabel lingkungan).
func sharedContract(_ name: String, for test: AnyClass) throws -> JSONValue {
    let url: URL
    if let directory = ProcessInfo.processInfo.environment["SIMLAHAN_CONTRACTS_DIR"] { url = URL(fileURLWithPath: directory).appendingPathComponent(name + ".json") }
    else { url = try XCTUnwrap(Bundle(for: test).url(forResource: name, withExtension: "json")) }
    return try JSONDecoder().decode(JSONValue.self, from: Data(contentsOf: url))
}
