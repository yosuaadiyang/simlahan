import XCTest
@testable import SimLahan

final class NativeTilesTests: XCTestCase {
    func testXYZOrderAndTMSRows() {
        let spec: JSONValue = .object(["url":.string("https://{s}.tiles.example/{z}/{y}/{x}/{-y}{r}.png?key=keep")])
        XCTAssertEqual(NativeTiles.url(spec,z:2,x:3,y:1)?.absoluteString,"https://a.tiles.example/2/1/3/2.png?key=keep")
    }
    func testWMSMercatorAndProviderQuery() throws {
        let spec: JSONValue = .object(["wms":.string("https://tiles.example/wms?token=keep&SRS=wrong&version=1.3.0"),"layers":.string("before,after")])
        let url=try XCTUnwrap(NativeTiles.url(spec,z:1,x:1,y:0))
        let query=Dictionary(uniqueKeysWithValues:URLComponents(url:url,resolvingAgainstBaseURL:false)!.queryItems!.map { ($0.name,$0.value ?? "") })
        XCTAssertEqual(query["token"],"keep"); XCTAssertEqual(query["SRS"],"EPSG:3857"); XCTAssertEqual(query["VERSION"],"1.1.1"); XCTAssertEqual(query["LAYERS"],"before,after")
        let bbox=try XCTUnwrap(query["BBOX"]).split(separator:",").compactMap { Double($0) }
        XCTAssertEqual(bbox.count,4)
        for (i,value) in [0.0,0.0,20037508.342789244,20037508.342789244].enumerated() { XCTAssertEqual(bbox[i],value,accuracy:0.000001) }
    }
    func testRejectsInsecureCredentialsAndInvalidTiles() {
        for url in ["http://tiles.example/{x}","https://user:secret@tiles.example/{x}","file:///tmp/{x}"] { XCTAssertNil(NativeTiles.url(.object(["url":.string(url)]),z:0,x:0,y:0)) }
        XCTAssertNil(NativeTiles.url(.object(["url":.string("https://tiles.example/{x}")]),z:2,x:4,y:0))
    }
}
