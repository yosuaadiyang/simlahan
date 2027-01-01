import XCTest

final class NativeSmokeTests: XCTestCase {
    override func setUpWithError() throws { continueAfterFailure = false }
    override func tearDown() async throws { await captureFailure() }

    /// Aplikasi sungguhan sebelum masuk. Lembar penyangkalan muncul saat pertama dibuka; tutup dengan "Saya mengerti" bila tampil.
    @MainActor private func launchSignedOut() -> XCUIApplication {
        let app = XCUIApplication()
        app.launch()
        let ack = app.buttons["unofficial.ack"]
        if ack.waitForExistence(timeout: 5) { ack.tap() }
        return app
    }

    @MainActor func testDisclaimerStripAndSheetShowOfficialLinks() {
        let app = launchSignedOut()
        let bar = app.buttons["unofficial.bar"]
        XCTAssertTrue(bar.waitForExistence(timeout: 15))
        XCTAssertTrue(bar.isHittable)
        bar.tap()
        XCTAssertTrue(app.staticTexts["unofficial.sheet.notice"].waitForExistence(timeout: 10))
        XCTAssertGreaterThanOrEqual(app.links.matching(identifier: "unofficial.link").count + app.buttons.matching(identifier: "unofficial.link").count, 1)
        capture("02-penyangkalan")
        app.buttons["unofficial.ack"].tap()
        XCTAssertTrue(app.textFields["login.username"].waitForExistence(timeout: 10))
    }

    @MainActor func testLoginRequiresCredentials() {
        let app = launchSignedOut()
        let username = app.textFields["login.username"]
        XCTAssertTrue(username.waitForExistence(timeout: 15))
        let submit = app.buttons["login.submit"]
        XCTAssertTrue(submit.exists)
        XCTAssertFalse(submit.isEnabled)
        capture("01-masuk")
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
        let app = launchSignedOut()
        let connection = app.buttons["login.connection"]
        XCTAssertTrue(app.textFields["login.username"].waitForExistence(timeout: 15))
        reveal(app, connection, "Pengaturan koneksi").tap()
        XCTAssertTrue(app.textFields["connection.server"].waitForExistence(timeout: 10))
        XCTAssertFalse(app.buttons["connection.save"].isEnabled)
        capture("03-alamat-server")
    }

    // MARK: - Layar setelah masuk

    /// Baca: beranda, data, rincian, halaman layanan, dan akun.
    @MainActor private func walkData(dark: Bool) {
        let suffix = dark ? "-gelap" : ""
        let app = launchSample(dark: dark)
        XCTAssertTrue(app.navigationBars["Halo, Contoh"].waitForExistence(timeout: 20))
        XCTAssertTrue(app.tabBars.buttons["Beranda"].exists)
        assertDisclaimer(app)
        capture("10-beranda\(suffix)")

        app.tabBars.buttons["Data"].tap()
        XCTAssertTrue(app.navigationBars["Data"].waitForExistence(timeout: 10))
        capture("11-data\(suffix)")
        reveal(app, containing: "Aset lahan").tap()
        let resource = button(app, containing: "Aset lahan (bank tanah)")
        XCTAssertTrue(resource.waitForExistence(timeout: 10))
        resource.tap()
        let record = button(app, containing: "CONTOH-AST-03")
        XCTAssertTrue(record.waitForExistence(timeout: 10))
        let add = app.buttons.matching(NSPredicate(format: "identifier == %@ OR label BEGINSWITH %@", "records.add", "Tambah")).firstMatch
        XCTAssertTrue(add.waitForExistence(timeout: 5))
        assertDisclaimer(app)
        capture("12-daftar\(suffix)")

        record.tap()
        XCTAssertTrue(app.buttons["record.edit"].waitForExistence(timeout: 10))
        assertDisclaimer(app)
        capture("13-rincian\(suffix)")

        // Ketukan kedua pada tab yang aktif kembali ke akarnya.
        app.tabBars.buttons["Data"].tap()
        XCTAssertTrue(app.navigationBars["Data"].waitForExistence(timeout: 10))
        reveal(app, containing: "Alokasi & persetujuan").tap()
        XCTAssertTrue(app.staticTexts.matching(NSPredicate(format: "label CONTAINS %@", "ALK-2026-00006")).firstMatch.waitForExistence(timeout: 10))
        assertDisclaimer(app)
        capture("14-halaman\(suffix)")

        app.tabBars.buttons["Akun"].tap()
        XCTAssertTrue(app.navigationBars["Akun"].waitForExistence(timeout: 10))
        assertDisclaimer(app)
        capture("15-akun\(suffix)")
    }

    @MainActor func testDataScreensLight() { walkData(dark: false) }
    @MainActor func testDataScreensDark() { walkData(dark: true) }

    /// Lapangan: pekerjaan hari ini, tugas, chat, dan laporan.
    @MainActor private func walkCommand(dark: Bool) {
        let suffix = dark ? "-gelap" : ""
        let app = launchSample(dark: dark)
        let tab = app.tabBars.buttons["Lapangan"]
        XCTAssertTrue(tab.waitForExistence(timeout: 20))
        tab.tap()
        XCTAssertTrue(app.buttons["command.report"].waitForExistence(timeout: 10))
        XCTAssertTrue(app.buttons["command.sos"].exists)
        assertDisclaimer(app)
        capture("16-lapangan\(suffix)")

        app.buttons.matching(NSPredicate(format: "label BEGINSWITH %@", "Tugas")).firstMatch.tap()
        let task = button(app, containing: "Lengkapi pendataan warga Korwil B")
        XCTAssertTrue(task.waitForExistence(timeout: 10))
        capture("17-tugas\(suffix)")
        task.tap()
        XCTAssertTrue(button(app, containing: "Buka data lengkap").waitForExistence(timeout: 10))
        assertDisclaimer(app)
        capture("18-rincian-tugas\(suffix)")

        tab.tap()
        XCTAssertTrue(app.buttons["command.chat"].waitForExistence(timeout: 10))
        app.buttons["command.chat"].tap()
        XCTAssertTrue(app.textFields["chat.message"].waitForExistence(timeout: 10) || app.textViews["chat.message"].waitForExistence(timeout: 5))
        assertDisclaimer(app)
        capture("19-chat\(suffix)")
    }

    @MainActor func testCommandScreensLight() { walkCommand(dark: false) }
    @MainActor func testCommandScreensDark() { walkCommand(dark: true) }

    /// Formulir naik sebagai lembar, menjaga isian yang belum disimpan, dan menutup dirinya setelah tersimpan.
    @MainActor func testFormsOpenAsSheetsAndProtectUnsavedInput() {
        let app = launchSample()
        app.tabBars.buttons["Data"].tap()
        reveal(app, containing: "Aset lahan").tap()
        button(app, containing: "Aset lahan (bank tanah)").tap()
        let record = button(app, containing: "CONTOH-AST-03")
        XCTAssertTrue(record.waitForExistence(timeout: 10))
        record.tap()
        let edit = app.buttons["record.edit"]
        XCTAssertTrue(edit.waitForExistence(timeout: 10))
        edit.tap()
        let save = app.buttons["form.save"]
        XCTAssertTrue(save.waitForExistence(timeout: 10))
        assertDisclaimer(app)
        capture("30-formulir")

        // Belum ada yang berubah: langsung tertutup tanpa bertanya.
        app.buttons["form.close"].tap()
        XCTAssertTrue(save.waitForNonExistence(timeout: 10))
        edit.tap()
        XCTAssertTrue(save.waitForExistence(timeout: 10))
        reveal(app, containing: "Status penguasaan").tap()
        let choice = app.buttons["Sengketa"]
        XCTAssertTrue(choice.waitForExistence(timeout: 5))
        capture("31-pilihan")
        choice.tap()
        XCTAssertTrue(button(app, containing: "Status penguasaan, Sengketa").waitForExistence(timeout: 5))
        app.buttons["form.close"].tap()
        XCTAssertTrue(app.buttons["Simpan draf"].waitForExistence(timeout: 5))
        capture("32-tinggalkan-formulir")
        // Di iOS 26 dialognya menempel pada tombol tutup dan pilihan batalnya adalah mengetuk di luar.
        if app.buttons["Lanjut mengisi"].exists { app.buttons["Lanjut mengisi"].tap() } else { app.buttons["Simpan draf"].tap(); edit.tap() }
        XCTAssertTrue(save.waitForExistence(timeout: 10))
        save.tap()
        // Pesannya hilang sendiri setelah 4 detik, jadi dicari sebelum memeriksa lembarnya.
        XCTAssertTrue(app.staticTexts["Data contoh tersimpan."].firstMatch.waitForExistence(timeout: 10))
        XCTAssertTrue(save.waitForNonExistence(timeout: 10))

        app.tabBars.buttons["Lapangan"].tap()
        let sos = app.buttons["command.sos"]
        XCTAssertTrue(sos.waitForExistence(timeout: 10))
        sos.tap()
        XCTAssertTrue(app.buttons["form.close"].waitForExistence(timeout: 10))
        assertDisclaimer(app)
        capture("33-sos")
    }
}
