import XCTest

extension XCTestCase {
    /// Tangkapan layar otomatis Xcode dimatikan, jadi layar tes yang gagal disimpan di sini.
    @MainActor func captureFailure() {
        guard let run = testRun, run.totalFailureCount > 0 else { return }
        let attachment = XCTAttachment(screenshot: XCUIScreen.main.screenshot())
        attachment.name = "gagal-" + (name.split(separator: " ").last.map { $0.replacingOccurrences(of: "]", with: "") } ?? name)
        attachment.lifetime = .keepAlways
        add(attachment)
    }
}

/// Peta kawasan dan LoI per langkah dengan data fiktif lokal (kontrak bersama di mobile/contracts).
final class KawasanSmokeTests: XCTestCase {
    override func setUpWithError() throws { continueAfterFailure = false }
    override func tearDown() async throws {
        await captureFailure()
        await MainActor.run { XCUIDevice.shared.orientation = .portrait }
    }

    @MainActor private func launch(dark: Bool = false, largeText: Bool = false) -> XCUIApplication {
        let app = XCUIApplication()
        app.launchArguments += ["-sl-ui-fixture"] + (dark ? ["-sl-dark"] : [])
            + (largeText ? ["-UIPreferredContentSizeCategoryName", "UICTContentSizeCategoryAccessibilityL"] : [])
        // Simulator dapat membaca berkas komputer, jadi kontrak dipakai langsung dari repositori.
        app.launchEnvironment["SIMLAHAN_CONTRACTS_DIR"] = URL(fileURLWithPath: #filePath).deletingLastPathComponent().deletingLastPathComponent()
            .deletingLastPathComponent().appendingPathComponent("contracts").path
        app.launch()
        return app
    }
    @MainActor private func button(_ app: XCUIApplication, containing text: String) -> XCUIElement {
        app.buttons.matching(NSPredicate(format: "label CONTAINS %@", text)).firstMatch
    }
    @MainActor private func assertDisclaimer(_ app: XCUIApplication) {
        let bar = app.buttons["unofficial.bar"]
        XCTAssertTrue(bar.waitForExistence(timeout: 5))
        XCTAssertTrue(bar.isHittable)
    }
    @MainActor private func capture(_ name: String, app: XCUIApplication) {
        let attachment = XCTAttachment(screenshot: XCUIScreen.main.screenshot())
        attachment.name = name; attachment.lifetime = .keepAlways
        add(attachment)
    }
    @MainActor private func openMap(_ app: XCUIApplication, _ name: String) -> XCUIElement {
        let entry = button(app, containing: name)
        XCTAssertTrue(entry.waitForExistence(timeout: 15))
        entry.tap()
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
        let app = launch()
        let summary = openMap(app, "Peta kawasan")
        assertDisclaimer(app)
        XCTAssertFalse(app.tabBars.firstMatch.isHittable)
        // Ubin peta dimuat dari jaringan; beri waktu supaya gambar layarnya lengkap.
        _ = app.staticTexts["tidak-ada"].waitForExistence(timeout: 4)
        capture("20-peta-kawasan", app: app)

        button(app, containing: "Tersedia (2)").tap()
        XCTAssertEqual(summary.label, "2 lot, 30,75 ha")
        app.buttons["Hapus saringan"].tap()
        XCTAssertEqual(summary.label, "11 lot, 120,24 ha")

        choose(app, "CONTOH-RMP-10")
        assertDisclaimer(app)
        _ = app.staticTexts["tidak-ada"].waitForExistence(timeout: 3)
        capture("21-peta-lot", app: app)

        XCTAssertEqual(app.buttons["kawasan.main"].label, "Ajukan LoI")
        app.buttons["kawasan.main"].tap()
        let position = app.staticTexts["steps.position"]
        XCTAssertTrue(position.waitForExistence(timeout: 10))
        XCTAssertEqual(position.label, "Langkah 1 dari 5: Lokasi")
        assertDisclaimer(app)
        capture("22-loi-lokasi", app: app)

        app.buttons["steps.next"].tap()
        XCTAssertTrue(app.staticTexts["Langkah 2 dari 5: Rencana usaha"].waitForExistence(timeout: 5))
        app.buttons["steps.next"].tap()
        XCTAssertTrue(app.staticTexts["Lengkapi isian yang ditandai."].waitForExistence(timeout: 5))
        XCTAssertEqual(position.label, "Langkah 2 dari 5: Rencana usaha")
        capture("23-loi-wajib", app: app)

        // Belum ada isian yang diubah, jadi menutup formulir langsung kembali ke lot yang sama.
        app.buttons["steps.close"].tap()
        XCTAssertTrue(app.buttons["kawasan.main"].waitForExistence(timeout: 10))
    }

    @MainActor func testLargeTextKeepsLabelsReadable() {
        let app = launch(largeText: true)
        _ = openMap(app, "Peta kawasan")
        choose(app, "CONTOH-RMP-10")
        assertDisclaimer(app)
        capture("27-peta-lot-huruf-besar", app: app)
        app.buttons["kawasan.main"].tap()
        XCTAssertTrue(app.staticTexts["steps.position"].waitForExistence(timeout: 10))
        assertDisclaimer(app)
        capture("28-loi-huruf-besar", app: app)
    }

    @MainActor func testStaffMapInDarkModeAndLandscape() {
        let app = launch(dark: true)
        _ = openMap(app, "Ruang kerja kawasan")
        choose(app, "CONTOH-RMP-06")
        XCTAssertEqual(app.buttons["kawasan.main"].label, "Kelola lot")
        assertDisclaimer(app)
        _ = app.staticTexts["tidak-ada"].waitForExistence(timeout: 3)
        capture("24-peta-petugas-gelap", app: app)
        app.buttons["Tambah lot"].tap()
        XCTAssertTrue(app.buttons["Selesai memilih"].waitForExistence(timeout: 5))
        capture("25-peta-pilih-gelap", app: app)
        app.buttons["Selesai memilih"].tap()

        XCUIDevice.shared.orientation = .landscapeLeft
        XCTAssertTrue(app.staticTexts["kawasan.summary"].waitForExistence(timeout: 5))
        assertDisclaimer(app)
        _ = app.staticTexts["tidak-ada"].waitForExistence(timeout: 6)
        capture("26-peta-lanskap-gelap", app: app)
    }
}
