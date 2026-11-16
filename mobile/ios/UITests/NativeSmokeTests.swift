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

    @MainActor func testLoginRequiresCredentials() {
        let app = XCUIApplication()
        app.launch()
        let username = app.textFields["login.username"]
        XCTAssertTrue(username.waitForExistence(timeout: 15))
        let submit = app.buttons["login.submit"]
        XCTAssertTrue(submit.exists)
        XCTAssertFalse(submit.isEnabled)
        capture("login-native-ios", app: app)
        username.tap()
        username.typeText("native-ui-example")
        let password = app.secureTextFields["login.password"]
        password.tap()
        password.typeText("Example-only-2026!")
        XCTAssertTrue(submit.isEnabled)
        // Do not submit credentials or make a request to the production server.
    }

    @MainActor func testConnectionSettingsUseNativeControls() {
        let app = XCUIApplication()
        app.launch()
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
