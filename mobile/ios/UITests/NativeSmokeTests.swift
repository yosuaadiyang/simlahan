import XCTest

final class NativeSmokeTests: XCTestCase {
    override func setUpWithError() throws {
        continueAfterFailure = false
    }
    override func tearDown() async throws { await captureFailure() }

    @MainActor private func capture(_ name: String, app: XCUIApplication) {
        let attachment = XCTAttachment(screenshot: app.screenshot())
        attachment.name = name
        attachment.lifetime = .keepAlways
        add(attachment)
    }

    /// Lembar penyangkalan muncul saat pertama dibuka; tutup dengan "Saya mengerti" bila tampil.
    @MainActor private func acknowledgeNotice(_ app: XCUIApplication) {
        let ack = app.buttons["unofficial.ack"]
        if ack.waitForExistence(timeout: 5) { ack.tap() }
    }

    @MainActor func testDisclaimerStripAndSheetShowOfficialLinks() {
        let app = XCUIApplication()
        app.launch()
        acknowledgeNotice(app)
        let bar = app.buttons["unofficial.bar"]
        XCTAssertTrue(bar.waitForExistence(timeout: 15))
        XCTAssertTrue(bar.isHittable)
        bar.tap()
        XCTAssertTrue(app.staticTexts["unofficial.sheet.notice"].waitForExistence(timeout: 10))
        XCTAssertGreaterThanOrEqual(app.links.matching(identifier: "unofficial.link").count + app.buttons.matching(identifier: "unofficial.link").count, 1)
        capture("penyangkalan-native-ios", app: app)
        app.buttons["unofficial.ack"].tap()
        XCTAssertTrue(app.textFields["login.username"].waitForExistence(timeout: 10))
    }

    @MainActor func testLoginRequiresCredentials() {
        let app = XCUIApplication()
        app.launch()
        acknowledgeNotice(app)
        let username = app.textFields["login.username"]
        XCTAssertTrue(username.waitForExistence(timeout: 15))
        let submit = app.buttons["login.submit"]
        XCTAssertTrue(submit.exists)
        XCTAssertFalse(submit.isEnabled)
        capture("login-native-ios", app: app)
        // Kata sandi diisi lebih dulu: setelah papan ketik muncul, kolom bawah bisa tertutup papan ketik.
        let password = app.secureTextFields["login.password"]
        password.tap()
        password.typeText("Example-only-2026!")
        username.tap()
        username.typeText("native-ui-example")
        XCTAssertTrue(submit.isEnabled)
        // Do not submit credentials or make a request to the production server.
    }

    @MainActor func testConnectionSettingsUseNativeControls() {
        let app = XCUIApplication()
        app.launch()
        acknowledgeNotice(app)
        let connection = app.buttons["login.connection"]
        XCTAssertTrue(connection.waitForExistence(timeout: 15))
        if !connection.isHittable { app.swipeUp() }
        connection.tap()
        let address = app.textFields["connection.server"]
        XCTAssertTrue(address.waitForExistence(timeout: 10))
        XCTAssertTrue(app.buttons["connection.save"].exists)
        capture("pengaturan-koneksi-native-ios", app: app)
    }

    // MARK: - Layar setelah masuk (mode contoh, data fiktif lokal tanpa jaringan)

    @MainActor private func launchFixture(dark: Bool) -> XCUIApplication {
        let app = XCUIApplication()
        app.launchArguments += ["-sl-ui-fixture"] + (dark ? ["-sl-dark"] : [])
        app.launch()
        return app
    }

    @MainActor private func button(_ app: XCUIApplication, containing text: String) -> XCUIElement {
        app.buttons.matching(NSPredicate(format: "label CONTAINS %@", text)).firstMatch
    }

    /// Setiap layar menampilkan strip penyangkalan tanpa perlu menggulir.
    @MainActor private func assertDisclaimer(_ app: XCUIApplication) {
        let bar = app.buttons["unofficial.bar"]
        XCTAssertTrue(bar.waitForExistence(timeout: 5))
        XCTAssertTrue(bar.isHittable)
    }

    @MainActor private func walkSignedInScreens(dark: Bool) {
        let suffix = dark ? "-gelap" : ""
        let app = launchFixture(dark: dark)
        XCTAssertTrue(app.navigationBars["Beranda"].waitForExistence(timeout: 15))
        XCTAssertTrue(app.tabBars.buttons["Beranda"].exists)
        assertDisclaimer(app)
        capture("10-beranda\(suffix)", app: app)

        app.tabBars.buttons["Data"].tap()
        XCTAssertTrue(app.navigationBars["Data"].waitForExistence(timeout: 10))
        capture("11-data\(suffix)", app: app)

        button(app, containing: "Aset lahan (bank tanah)").tap()
        let record = button(app, containing: "Persil Contoh A-01")
        XCTAssertTrue(record.waitForExistence(timeout: 10))
        XCTAssertTrue(app.buttons["records.add"].exists)
        assertDisclaimer(app)
        capture("12-daftar\(suffix)", app: app)

        record.tap()
        let save = app.buttons["form.save"]
        XCTAssertTrue(save.waitForExistence(timeout: 10))
        XCTAssertFalse(app.tabBars.firstMatch.isHittable)
        assertDisclaimer(app)
        capture("13-formulir\(suffix)", app: app)

        button(app, containing: "Status").tap()
        XCTAssertTrue(app.navigationBars["Status"].waitForExistence(timeout: 10))
        capture("14-pilihan\(suffix)", app: app)
        app.navigationBars["Status"].buttons["Tutup"].tap()

        // Formulir menyembunyikan bilah tab; kembali ke daftar dengan tombol kembali sistem.
        app.navigationBars.buttons.element(boundBy: 0).tap()
        XCTAssertTrue(app.buttons["records.add"].waitForExistence(timeout: 10))
        XCTAssertTrue(app.tabBars.buttons["Akun"].waitForExistence(timeout: 5))
        app.tabBars.buttons["Akun"].tap()
        XCTAssertTrue(app.navigationBars["Akun"].waitForExistence(timeout: 10))
        assertDisclaimer(app)
        capture("15-akun\(suffix)", app: app)

        app.tabBars.buttons["Beranda"].tap()
        let command = app.buttons["modules.command"]
        XCTAssertTrue(command.waitForExistence(timeout: 10))
        command.tap()
        XCTAssertTrue(button(app, containing: "Laporan kegiatan").waitForExistence(timeout: 10))
        assertDisclaimer(app)
        capture("16-komando\(suffix)", app: app)

        button(app, containing: "Chat tim").tap()
        XCTAssertTrue(app.textFields["chat.message"].waitForExistence(timeout: 10) || app.textViews["chat.message"].waitForExistence(timeout: 5))
        assertDisclaimer(app)
        capture("17-chat\(suffix)", app: app)
    }

    @MainActor func testSignedInScreensLight() { walkSignedInScreens(dark: false) }

    @MainActor func testSignedInScreensDark() { walkSignedInScreens(dark: true) }
}
