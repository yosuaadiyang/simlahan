import XCTest
@testable import SimLahan

final class NativeContractTests: XCTestCase {
    func testSatelliteBoundsMatchTheBackendValidatedContract() throws {
        let field = JSONValue.parse("{\"name\":\"bbox\",\"type\":\"geometry\",\"encoding\":\"bbox\"}")
        let url: URL
        if let directory = ProcessInfo.processInfo.environment["SIMLAHAN_CONTRACTS_DIR"] {
            url = URL(fileURLWithPath: directory).appendingPathComponent("satellite-bbox.json")
        } else {
            url = try XCTUnwrap(Bundle(for: Self.self).url(forResource: "satellite-bbox", withExtension: "json"))
        }
        let fixture = try JSONDecoder().decode(JSONValue.self, from: Data(contentsOf: url))
        let result = NativePayload.build(fields: [field], values: ["bbox": fixture["geometry"]])
        XCTAssertEqual(result["bbox"], fixture["api_bbox"])
    }
    func testHiddenReportSubtypeIsOmitted() {
        let fields = JSONValue.parse("[{\"name\":\"owner\",\"type\":\"text\",\"visible_when\":{\"field\":\"jenis\",\"values\":[\"temuan_ilegal\"]}}]").items
        let result = NativePayload.build(fields: fields, values: ["jenis": .string("komsos"), "owner": .string("stale")])
        XCTAssertEqual(result["owner"], .null)
    }
    func testNestedReportPreservesGPSAndLargeIdentifiers() {
        let fields = JSONValue.parse("[{\"name\":\"temuan\",\"type\":\"objects\",\"encoding\":\"json\"},{\"name\":\"warga\",\"type\":\"multiple\",\"encoding\":\"csv\"}]").items
        let rows = JSONValue.parse("[{\"deskripsi\":\"Temuan\",\"_location\":{\"type\":\"Point\",\"coordinates\":[104.15,0.87]}}]")
        let result = NativePayload.build(fields: fields, values: ["temuan": rows, "warga": .array([.string("9007199254740993")])])
        let row = JSONValue.parse(result["temuan"].text).items[0]
        XCTAssertEqual(row["lng"], .number(104.15))
        XCTAssertEqual(row["lat"], .number(0.87))
        XCTAssertEqual(result["warga"].text, "9007199254740993")
        XCTAssertEqual(JSONValue.parse("9007199254740993").text, "9007199254740993")
    }
    func testDecimalAndStanceMapUseServerContract() {
        let fields = JSONValue.parse("[{\"name\":\"luas\",\"type\":\"number\"},{\"name\":\"sikap\",\"type\":\"objects\",\"encoding\":\"stance_map\"}]").items
        let result = NativePayload.build(fields: fields, values: ["luas": .string("1,25"), "sikap": JSONValue.parse("[{\"warga\":\"42\",\"sikap\":\"pro\"}]")])
        XCTAssertEqual(result["luas"].text, "1.25")
        XCTAssertEqual(JSONValue.parse(result["sikap"].text)["42"].text, "pro")
    }
    func testProductionAddressAndTrailingSlash() throws {
        XCTAssertEqual(try ServerAddress.normalize(" rempang.ptijs.web.id/ "), "https://rempang.ptijs.web.id")
    }
    func testExternalCleartextAndCredentialsAreRejected() {
        for input in ["http://example.org", "https://user:secret@example.org", "https://example.org/path", "https://example.org?token=secret", "file:///etc/passwd"] {
            XCTAssertThrowsError(try ServerAddress.normalize(input))
        }
    }
    func testNativeFormContractPreservesFalseAndMultipleValues() throws {
        let json = JSONValue.parse("{\"can_save\":false,\"fields\":[{\"name\":\"date\",\"label\":\"Tanggal\",\"type\":\"date\",\"required\":true,\"value\":\"2030-01-02\"}],\"selected\":[\"1\",\"2\"]}")
        XCTAssertFalse(json["can_save"].flag)
        let field = NativeField(raw: try XCTUnwrap(json["fields"].items.first))
        XCTAssertEqual(field.kind, "date")
        XCTAssertEqual(field.id, "date")
        XCTAssertEqual(json["selected"].items.map(\.text), ["1", "2"])
        let encoded = try JSONEncoder().encode(json)
        XCTAssertEqual(try JSONDecoder().decode(JSONValue.self, from: encoded), json)
    }
}
