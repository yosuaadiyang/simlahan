import XCTest
@testable import SimLahan

/// Blok dari kontrak bersama server; padanan Android: NativeUiTest.kt.
final class NativeBlockTests: XCTestCase {
    private func types(_ blocks: [JSONValue]) -> Set<String> {
        blocks.reduce(into: []) { $0.insert($1["type"].text); $0.formUnion(types($1["blocks"].items)) }
    }
    func testEveryServerBlockHasANativeView() throws {
        var seen = types(try sharedContract("page-blocks", for: Self.self)["blocks"].items)
        seen.formUnion(types(try sharedContract("command-blocks", for: Self.self)["blocks"].items))
        for (_, screen) in try sharedContract("app-screens", for: Self.self).dictionary { seen.formUnion(types(screen["blocks"].items + screen["details"].items)) }
        XCTAssertGreaterThan(seen.count, 12)
        XCTAssertEqual(seen.subtracting(nativeBlockTypes), [])
    }
    func testSectionTitleSticksToItsFirstBlock() {
        let blocks = JSONValue.parse(#"""
        [{"type":"text","text":"Pembuka"},
         {"type":"section","title":"Data","blocks":[{"type":"facts","items":[]},{"type":"text","text":"x"}]},
         {"type":"section","title":"Luar","blocks":[{"type":"section","title":"Dalam","blocks":[{"type":"list","items":[]}]}]},
         {"type":"section","title":"Kosong","blocks":[]}, {"type":"belum-dikenal"}]
        """#).items
        let groups = BlockGroup.make(blocks)
        XCTAssertEqual(groups.map { $0.header["title"].text + ":" + $0.block["type"].text }, [":text", "Data:facts", ":text", "Luar:", "Dalam:list", "Kosong:"])
        XCTAssertEqual(Set(groups.map(\.id)).count, groups.count)
    }
    func testSearchKeepsOnlyMatchingRows() throws {
        let blocks = try XCTUnwrap(sharedContract("app-screens", for: Self.self)["tasks"]["blocks"].items)
        let rows = NativeBlocks.countRows(blocks)
        XCTAssertGreaterThan(rows, 1)
        XCTAssertEqual(NativeBlocks.countRows(NativeBlocks.filter(blocks, query: " ")), rows)
        XCTAssertEqual(NativeBlocks.filter(blocks, query: "tidak mungkin ada"), [])
        XCTAssertEqual(NativeBlocks.countRows(NativeBlocks.filter(JSONValue.parse(#"[{"type":"list","items":[{"title":"Patroli"},{"title":"B","facts":[{"label":"Korwil","value":"Pátroli"}]},{"title":"C"}]}]"#).items, query: "PATROLI")), 2)
    }
    func testOutlinesReadEveryGeometryKind() {
        func outline(_ text: String) -> [[[Double]]] { NativeBlocks.outlines(JSONValue.parse(text)).map { $0.map { [$0.0, $0.1] } } }
        XCTAssertEqual(outline(#"{"type":"Point","coordinates":[104.1,0.9]}"#), [[[104.1, 0.9]]])
        XCTAssertEqual(outline(#"{"type":"Polygon","coordinates":[[[1,2],[3,4],[1,2]]]}"#), [[[1, 2], [3, 4], [1, 2]]])
        XCTAssertEqual(outline(#"{"type":"FeatureCollection","features":[{"type":"Feature","geometry":{"type":"MultiPolygon","coordinates":[[[[1,2],[3,4]]],[[[5,6],[7,8]]]]}},{"type":"Feature","geometry":null}]}"#).count, 2)
        XCTAssertEqual(outline("{}"), [])
    }
    func testCostSimulationMatchesThePortal() {
        let simulator = CostSimulator(block: JSONValue.parse(#"{"area":"1250.50","lease_rate":"15000","uwt_rate":"85000","uwt_term":30,"lease_min":1,"lease_max":5,"admin_fee":"2500000"}"#))
        XCTAssertEqual(CostSimulator.rupiah(simulator.total("sewa", years: 2)), "Rp 37.515.000")
        XCTAssertEqual(CostSimulator.rupiah(simulator.total("uwt", years: 1)), "Rp 106.292.500")
        XCTAssertEqual(simulator.years("sewa"), 1...5); XCTAssertEqual(simulator.years("uwt"), 30...30)
        XCTAssertEqual(simulator.note("sewa"), "Masa sewa 1–5 tahun. Perkiraan, belum termasuk pajak.")
        XCTAssertEqual(simulator.note("uwt"), "UWT untuk 30 tahun + biaya administrasi Rp 2.500.000. Perkiraan.")
    }
    func testSharedSummaryListsTheFacts() throws {
        let record = try sharedContract("app-screens", for: Self.self)["record"]
        let text = NativeBlocks.summary(record["title"].text, blocks: record["details"].items)
        XCTAssertTrue(text.hasPrefix(record["title"].text + "\n"))
        XCTAssertGreaterThan(text.split(separator: "\n").count, 4)
    }
    func testSearchAddressSkipsEmptyAnswersAndEncodesText() {
        let form = JSONValue.parse(#"{"path":"/portal/lahan/?page=3#hasil","submit":{"name":"cari","value":"1"},"fields":[{"name":"q","type":"text"},{"name":"luas","type":"number"},{"name":"jenis","type":"multiple"},{"name":"siap","type":"boolean"},{"name":"arsip","type":"boolean"}]}"#)
        XCTAssertEqual(slSearchAddress(form, values: ["q": .string("a+b & c"), "luas": .string(""), "jenis": .array([.string("1"), .string("2")]), "siap": .bool(true), "arsip": .bool(false)]),
                       "/portal/lahan/?cari=1&jenis=1&jenis=2&q=a%2Bb%20%26%20c&siap=on")
        XCTAssertEqual(slSearchAddress(JSONValue.parse(#"{"path":"/x/","fields":[]}"#), values: [:]), "/x/")
    }
}
