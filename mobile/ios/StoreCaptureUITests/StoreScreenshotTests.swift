import XCTest

final class StoreScreenshotTests: XCTestCase {
    override func setUpWithError() throws { continueAfterFailure=false }
    @MainActor private func capture(_ scene: String,_ expected: String) throws {
            let app=XCUIApplication(bundleIdentifier:"id.web.ptijs.simlahan.screenshots")
            app.launchArguments=["--screenshot-scene",scene,"-AppleLanguages","(id)","-AppleLocale","id_ID"]
            app.terminate(); app.launch()
            let predicate=NSPredicate(format:"label CONTAINS %@",expected)
            XCTAssertTrue(app.descendants(matching:.any).matching(predicate).firstMatch.waitForExistence(timeout:25),"Missing native content for "+scene+": "+expected)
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
    @MainActor func test01Home() throws { try capture("01-beranda","Rina Pratama") }
    @MainActor func test02Assets() throws { try capture("02-aset-lahan","AST-001 · Bidang Contoh Tanjung") }
    @MainActor func test03AssetDetail() throws { try capture("03-detail-aset","AST-001") }
    @MainActor func test04Command() throws { try capture("04-pusat-komando","Laporan kegiatan") }
    @MainActor func test05ActivityReport() throws { try capture("05-laporan-kegiatan","Jenis kegiatan") }
    @MainActor func test06Map() throws { try capture("06-peta-bidang","Ukur jarak") }
    @MainActor func test07Chart() throws { try capture("07-grafik-wilayah","Tren dukungan") }
    @MainActor func test08Portal() throws { try capture("08-portal-pemohon","Permohonan Contoh · Usaha pertanian") }
}
