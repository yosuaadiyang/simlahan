import XCTest

/// Alat bersama uji layar: aplikasi dengan data fiktif lokal (kontrak bersama di mobile/contracts) dan gambar layar.
extension XCTestCase {
    @MainActor func launchSample(dark: Bool = false, largeText: Bool = false) -> XCUIApplication {
        let app = XCUIApplication()
        app.launchArguments += ["-sl-ui-fixture"] + (dark ? ["-sl-dark"] : [])
            + (largeText ? ["-UIPreferredContentSizeCategoryName", "UICTContentSizeCategoryAccessibilityL"] : [])
        // Simulator dapat membaca berkas komputer, jadi kontrak dipakai langsung dari repositori.
        app.launchEnvironment["SIMLAHAN_CONTRACTS_DIR"] = URL(fileURLWithPath: #filePath).deletingLastPathComponent().deletingLastPathComponent()
            .deletingLastPathComponent().appendingPathComponent("contracts").path
        app.launch()
        return app
    }
    @MainActor func button(_ app: XCUIApplication, containing text: String) -> XCUIElement {
        app.buttons.matching(NSPredicate(format: "label CONTAINS %@", text)).firstMatch
    }
    /// Gulir ke bawah sampai tombolnya terlihat; daftar sistem hanya membuat baris yang tampil.
    @MainActor func reveal(_ app: XCUIApplication, containing text: String) -> XCUIElement { reveal(app, button(app, containing: text), text) }
    @MainActor @discardableResult func reveal(_ app: XCUIApplication, _ wanted: XCUIElement, _ name: String) -> XCUIElement {
        // isHittable tetap benar untuk baris di balik strip penyangkalan, padahal ketukannya jatuh ke strip itu.
        let strip = app.buttons.matching(identifier: "unofficial.bar").allElementsBoundByIndex.first { $0.isHittable }
        let edge = strip?.frame.minY ?? app.frame.maxY
        func clear() -> Bool { wanted.exists && wanted.isHittable && wanted.frame.midY < edge - 8 }
        for _ in 0..<10 where !clear() { app.swipeUp(velocity: .slow) }
        XCTAssertTrue(clear(), name)
        return wanted
    }
    /// Setiap layar menampilkan strip penyangkalan tanpa perlu menggulir.
    @MainActor func assertDisclaimer(_ app: XCUIApplication) {
        let bar = app.buttons["unofficial.bar"].firstMatch
        XCTAssertTrue(bar.waitForExistence(timeout: 5))
        XCTAssertTrue(app.buttons.matching(identifier: "unofficial.bar").allElementsBoundByIndex.contains { $0.isHittable })
    }
    @MainActor func capture(_ name: String) {
        let attachment = XCTAttachment(screenshot: XCUIScreen.main.screenshot())
        attachment.name = name; attachment.lifetime = .keepAlways
        add(attachment)
    }
    /// Tangkapan layar otomatis Xcode dimatikan, jadi layar tes yang gagal disimpan di sini.
    @MainActor func captureFailure() {
        guard let run = testRun, run.totalFailureCount > 0 else { return }
        capture("gagal-" + (name.split(separator: " ").last.map { $0.replacingOccurrences(of: "]", with: "") } ?? name))
    }
}
