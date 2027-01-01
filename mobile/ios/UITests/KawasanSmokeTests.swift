import XCTest

/// Peta kawasan dan LoI per langkah dengan data fiktif lokal (kontrak bersama di mobile/contracts).
final class KawasanSmokeTests: XCTestCase {
    override func setUpWithError() throws { continueAfterFailure = false }
    override func tearDown() async throws {
        await captureFailure()
        await MainActor.run { XCUIDevice.shared.orientation = .portrait }
    }

    @MainActor private func openMap(_ app: XCUIApplication, _ name: String) -> XCUIElement {
        let data = app.tabBars.buttons["Data"]
        XCTAssertTrue(data.waitForExistence(timeout: 20))
        data.tap()
        XCTAssertTrue(app.navigationBars["Data"].waitForExistence(timeout: 10))
        reveal(app, containing: name).tap()
        let summary = app.staticTexts["kawasan.summary"]
        XCTAssertTrue(summary.waitForExistence(timeout: 15))
        XCTAssertEqual(summary.label, "11 lot, 120,24 ha")
        return summary
    }
    /// Cari lot, buka panel, lalu pilih dari daftar.
    @MainActor private func choose(_ app: XCUIApplication, _ code: String) {
        let search = app.searchFields.firstMatch
        search.tap(); search.typeText(code + "\n")
        let handle = app.buttons["kawasan.handle"]
        if handle.exists { handle.tap() }
        // Lot yang sama juga ada di peta, jadi dicari di dalam panel.
        let row = app.otherElements["kawasan.panel"].buttons.matching(NSPredicate(format: "label CONTAINS %@", code + ",")).firstMatch
        XCTAssertTrue(row.waitForExistence(timeout: 5))
        row.tap()
        XCTAssertTrue(app.buttons["kawasan.main"].waitForExistence(timeout: 5))
    }

    @MainActor func testMapFiltersLotsAndOpensTheGuidedForm() {
        let app = launchSample()
        let summary = openMap(app, "Peta kawasan")
        assertDisclaimer(app)
        // Ubin peta dimuat dari jaringan; beri waktu supaya gambar layarnya lengkap.
        _ = app.staticTexts["tidak-ada"].waitForExistence(timeout: 4)
        capture("20-peta-kawasan")

        button(app, containing: "Tersedia (2)").tap()
        XCTAssertEqual(summary.label, "2 lot, 30,75 ha")
        app.buttons["Hapus saringan"].tap()
        XCTAssertEqual(summary.label, "11 lot, 120,24 ha")

        choose(app, "CONTOH-RMP-10")
        assertDisclaimer(app)
        _ = app.staticTexts["tidak-ada"].waitForExistence(timeout: 3)
        capture("21-peta-lot")

        XCTAssertEqual(app.buttons["kawasan.main"].label, "Ajukan LoI")
        app.buttons["kawasan.main"].tap()
        let position = app.staticTexts["steps.position"]
        XCTAssertTrue(position.waitForExistence(timeout: 10))
        XCTAssertEqual(position.label, "Langkah 1 dari 5: Lokasi")
        assertDisclaimer(app)
        capture("22-loi-lokasi")

        app.buttons["steps.next"].tap()
        XCTAssertTrue(app.staticTexts["Langkah 2 dari 5: Rencana usaha"].waitForExistence(timeout: 5))
        app.buttons["steps.next"].tap()
        XCTAssertTrue(app.staticTexts["Lengkapi isian yang ditandai."].waitForExistence(timeout: 5))
        XCTAssertEqual(position.label, "Langkah 2 dari 5: Rencana usaha")
        XCTAssertTrue(app.buttons["steps.next"].isHittable) // pesannya melayang di atas tombol, bukan menutupinya
        capture("23-loi-wajib")

        // Belum ada isian yang diubah, jadi menutup formulir langsung kembali ke lot yang sama.
        app.buttons["steps.close"].tap()
        XCTAssertTrue(app.buttons["kawasan.main"].waitForExistence(timeout: 10))
    }

    @MainActor func testLargeTextKeepsLabelsReadable() {
        let app = launchSample(largeText: true)
        _ = openMap(app, "Peta kawasan")
        choose(app, "CONTOH-RMP-10")
        assertDisclaimer(app)
        capture("27-peta-lot-huruf-besar")
        app.buttons["kawasan.main"].tap()
        XCTAssertTrue(app.staticTexts["steps.position"].waitForExistence(timeout: 10))
        assertDisclaimer(app)
        capture("28-loi-huruf-besar")
    }

    @MainActor func testStaffMapInDarkModeAndLandscape() {
        let app = launchSample(dark: true)
        _ = openMap(app, "Ruang kerja kawasan")
        choose(app, "CONTOH-RMP-06")
        XCTAssertEqual(app.buttons["kawasan.main"].label, "Kelola lot")
        assertDisclaimer(app)
        _ = app.staticTexts["tidak-ada"].waitForExistence(timeout: 3)
        capture("24-peta-petugas-gelap")
        app.buttons["Tambah lot"].tap()
        XCTAssertTrue(app.buttons["Selesai memilih"].waitForExistence(timeout: 5))
        capture("25-peta-pilih-gelap")
        app.buttons["Selesai memilih"].tap()

        XCUIDevice.shared.orientation = .landscapeLeft
        XCTAssertTrue(app.staticTexts["kawasan.summary"].waitForExistence(timeout: 5))
        assertDisclaimer(app)
        _ = app.staticTexts["tidak-ada"].waitForExistence(timeout: 6)
        capture("26-peta-lanskap-gelap")
    }
}
