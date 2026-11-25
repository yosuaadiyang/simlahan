import XCTest

final class NativeSmokeTests: XCTestCase {
    override func setUpWithError() throws {
        continueAfterFailure = false
    }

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
}
