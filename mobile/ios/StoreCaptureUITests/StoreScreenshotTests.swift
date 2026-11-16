import XCTest

final class StoreScreenshotTests: XCTestCase {
    override func setUpWithError() throws { continueAfterFailure=false }
    @MainActor func testStoreScreenshotSet() throws {
        let scenes=[
            ("01-beranda","Rina Pratama"), ("02-aset-lahan","AST-001 · Bidang Contoh Tanjung"),
            ("03-detail-aset","Kode aset"), ("04-pusat-komando","Laporan kegiatan"),
            ("05-laporan-kegiatan","Judul kegiatan"), ("06-peta-bidang","Ukur jarak"),
            ("07-grafik-wilayah","Tren dukungan"), ("08-portal-pemohon","Permohonan Contoh · Usaha pertanian"),
        ]
        for (scene,expected) in scenes {
            let app=XCUIApplication(bundleIdentifier:"id.web.ptijs.simlahan.screenshots")
            app.launchArguments=["--screenshot-scene",scene,"-AppleLanguages","(id)","-AppleLocale","id_ID"]
            app.launch()
            let predicate=NSPredicate(format:"label CONTAINS %@",expected)
            XCTAssertTrue(app.descendants(matching:.any).matching(predicate).firstMatch.waitForExistence(timeout:25),scene)
            XCTAssertFalse(app.staticTexts["Screenshot transport rejects this request."].exists)
            // Wait for the actual native chart/map/layout to finish rendering.
            Thread.sleep(forTimeInterval:scene=="06-peta-bidang" ? 8 : 2)
            let attachment=XCTAttachment(screenshot:app.screenshot())
            attachment.name="store-"+scene; attachment.lifetime = .keepAlways; add(attachment)
            let documents=FileManager.default.urls(for:.documentDirectory,in:.userDomainMask)[0].appendingPathComponent("StoreScreenshots")
            try FileManager.default.createDirectory(at:documents,withIntermediateDirectories:true)
            try app.screenshot().pngRepresentation.write(to:documents.appendingPathComponent(scene+".png"),options:.atomic)
            app.terminate()
        }
    }
}
