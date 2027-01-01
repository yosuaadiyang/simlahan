package id.web.ptijs.simlahan

import android.app.Application
import androidx.compose.material3.MaterialTheme
import androidx.compose.ui.test.*
import androidx.compose.ui.test.junit4.createComposeRule
import androidx.compose.ui.unit.dp
import androidx.test.core.app.ApplicationProvider
import id.web.ptijs.simlahan.TestScreens.page
import id.web.ptijs.simlahan.TestScreens.record
import id.web.ptijs.simlahan.TestScreens.records
import id.web.ptijs.simlahan.TestScreens.result
import androidx.compose.runtime.getValue
import androidx.compose.runtime.setValue
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import org.robolectric.annotation.Config
import org.json.JSONArray
import org.json.JSONObject

@RunWith(RobolectricTestRunner::class)
@Config(sdk = [35])
class NativeUiTest {
    @get:Rule val compose = createComposeRule()
    private fun model() = AppModel(ApplicationProvider.getApplicationContext<Application>())
    @org.junit.Before fun keys() = FakeKeyStore.install()
    private fun show(model: AppModel) = compose.setContent { SlTheme { NativeApp(model) } }

    @Test fun loginRequiresCredentialsAndUsesNativeInputs() {
        val model = model()
        compose.setContent { MaterialTheme { LoginScreen(model) } }
        compose.onNodeWithText("Selamat datang").assertIsDisplayed()
        compose.onNode(hasText("Masuk") and hasClickAction()).assertIsNotEnabled()
        compose.onNodeWithText("Nama pengguna / surel").performTextInput("petugas")
        compose.onNodeWithText("Kata sandi").performTextInput("secret")
        compose.onNode(hasText("Masuk") and hasClickAction()).assertIsEnabled()
    }

    @Test fun expiredOtpCanReturnToCredentialEntry() {
        val model = model()
        model.otpToken = "expired-test-challenge"
        compose.setContent { MaterialTheme { LoginScreen(model) } }
        compose.onNodeWithText("Kode OTP dari surel").assertIsDisplayed()
        compose.onNodeWithText("Ulangi login").performClick()
        compose.onNodeWithText("Nama pengguna / surel").assertIsDisplayed()
        compose.onNodeWithText("Kode OTP dari surel").assertDoesNotExist()
        compose.onNode(hasText("Masuk") and hasClickAction()).assertIsNotEnabled()
    }

    private fun assertUnofficialNoticeWithSources() {
        val list = compose.onNode(hasScrollToIndexAction())
        val inNotice = hasAnyAncestor(hasTestTag("unofficial.notice"))
        list.performScrollToNode(hasText(UNOFFICIAL_NOTICE))
        compose.onNode(hasText(UNOFFICIAL_NOTICE) and inNotice).assertIsDisplayed()
        for ((label, url) in OFFICIAL_LINKS) {
            val link = hasText(url, substring = true) and hasText(label, substring = true) and hasClickAction() and inNotice
            list.performScrollToNode(link)
            compose.onNode(link).assertIsDisplayed()
        }
        val sources = hasText("Sumber informasi resmi") and hasClickAction() and inNotice
        list.performScrollToNode(sources)
        compose.onNode(sources).assertIsDisplayed()
    }

    @Test fun officialLinksAreHttpsGovernmentSites() {
        org.junit.Assert.assertTrue(OFFICIAL_LINKS.size >= 4)
        for ((_, url) in OFFICIAL_LINKS) {
            val host = java.net.URI(url).host
            org.junit.Assert.assertTrue(url, url.startsWith("https://") && host.endsWith(".go.id"))
        }
    }

    @Test fun firstLaunchShowsDisclaimerDialogUntilAcknowledged() {
        val model = model()
        org.junit.Assert.assertTrue(model.showUnofficialDialog)
        compose.setContent { MaterialTheme { NativeApp(model) } }
        val inDialog = hasAnyAncestor(hasTestTag("unofficial.dialog"))
        compose.onNodeWithTag("unofficial.dialog").assertExists()
        compose.onNode(hasText(UNOFFICIAL_NOTICE) and inDialog).assertIsDisplayed()
        for ((_, url) in OFFICIAL_LINKS) compose.onNode(hasText(url, substring = true) and hasClickAction() and inDialog).assertExists()
        compose.onNodeWithTag("unofficial.ack").performClick()
        compose.onNodeWithTag("unofficial.dialog").assertDoesNotExist()
        org.junit.Assert.assertFalse(model().showUnofficialDialog)
    }

    @Test fun disclaimerStripIsVisibleWithoutScrollingOnEveryScreen() {
        val guest = TestScreens.model(); var model by androidx.compose.runtime.mutableStateOf(guest)
        compose.setContent { androidx.compose.runtime.key(model) { SlTheme { NativeApp(model) } } }
        fun check(name: String) {
            compose.onAllNodesWithTag("unofficial.bar").assertCountEquals(1)
            compose.onNodeWithTag("unofficial.bar").assertIsDisplayed()
            org.junit.Assert.assertTrue(name, compose.onAllNodesWithText(UNOFFICIAL_BAR).fetchSemanticsNodes().isNotEmpty())
        }
        check("masuk")
        compose.runOnIdle { model = TestScreens.signedIn() }
        for (tab in model.tabs.map { it.route }) { compose.runOnIdle { if (model.tab != tab) model.selectTab(tab) }; check(tab) }
        compose.runOnIdle { model.selectTab("data") }
        val screens = listOf<AppModel.() -> Unit>({ records() }, { record() }, { page("application") }, { page("request") }, { result("region", "Ringkasan wilayah") }, { openModule("Aset lahan") }, { openChat() },
            { editRecord(record()) }, { openCommandForm("Laporan kegiatan") })
        screens.forEachIndexed { index, open -> compose.runOnIdle { model.open() }; compose.mainClock.advanceTimeBy(1_000); check("layar $index") }
        compose.onNodeWithTag("unofficial.bar").performClick()
        compose.onNodeWithTag("unofficial.dialog").assertExists()
        compose.onNode(hasText(UNOFFICIAL_NOTICE) and hasAnyAncestor(hasTestTag("unofficial.dialog"))).assertIsDisplayed()
    }

    @Test fun everyTabKeepsItsOwnStack() {
        val model = TestScreens.signedIn(); show(model)
        compose.onNode(hasText("Data") and hasAnyAncestor(hasTestTag("nav.bar"))).performClick()
        compose.runOnIdle { model.record() }
        compose.onNode(hasText("Beranda") and hasAnyAncestor(hasTestTag("nav.bar"))).performClick()
        compose.runOnIdle { org.junit.Assert.assertTrue(model.current is HomeRoute) }
        compose.onNode(hasText("Data") and hasAnyAncestor(hasTestTag("nav.bar"))).performClick()
        compose.runOnIdle { org.junit.Assert.assertTrue(model.current is RecordRoute) }
        // Ketuk tab yang sedang aktif: kembali ke akarnya.
        compose.onNode(hasText("Data") and hasAnyAncestor(hasTestTag("nav.bar"))).performClick()
        compose.runOnIdle { org.junit.Assert.assertTrue(model.current is DataRoute); model.goBack(); org.junit.Assert.assertEquals("home", model.tab) }
    }

    @Test fun fullScreenViewsAlsoShowTheDisclaimerStrip() {
        compose.setContent { MaterialTheme { SlFullScreen("Peta lahan", "Geser dan perbesar peta", close = {}) { } } }
        compose.onNodeWithTag("unofficial.bar").assertIsDisplayed().performClick()
        compose.onNodeWithTag("unofficial.dialog").assertExists()
        compose.onNodeWithTag("unofficial.ack").performClick()
        compose.onNodeWithTag("unofficial.dialog").assertDoesNotExist()
    }

    @Test fun accountShowsDisclaimerCardFirst() {
        val model = model()
        compose.setContent { MaterialTheme { AccountScreen(model, AccountRoute()) } }
        compose.onNode(hasText(UNOFFICIAL_NOTICE) and hasAnyAncestor(hasTestTag("unofficial.notice"))).assertIsDisplayed()
    }

    @Test fun loginShowsUnofficialNoticeWithSources() {
        val model = model()
        compose.setContent { MaterialTheme { LoginScreen(model) } }
        assertUnofficialNoticeWithSources()
    }

    @Test fun accountShowsUnofficialNoticeWithSources() {
        val model = model()
        compose.setContent { MaterialTheme { AccountScreen(model, AccountRoute()) } }
        assertUnofficialNoticeWithSources()
    }

    @Test fun privacyPolicyIsReachableWithoutAnAccount() {
        val model = model()
        compose.setContent { MaterialTheme { AccountScreen(model, AccountRoute()) } }
        // Kartu sumber resmi cukup tinggi, jadi tautan privasi bisa berada di bawah layar.
        compose.onNode(hasScrollToIndexAction()).performScrollToNode(hasText("Kebijakan privasi"))
        compose.onNodeWithText("Kebijakan privasi").assertIsDisplayed()
        compose.onNodeWithText("Hapus akun").assertDoesNotExist()
    }

    @Test fun roleCatalogOnlyRendersServerGrantedResources() {
        val catalog = JSONObject("""{"user":{"name":"Contoh Petugas","account_type":"officer"},"workspaces":[],"resources":[{"key":"pengadaan.holiday","label":"Kalender kerja","module":"Pengadaan tanah","can_add":false}]}""")
        val model = TestScreens.signedIn(catalog); show(model)
        compose.onNodeWithText("Lapangan").assertDoesNotExist() // tanpa hak pusat komando
        compose.runOnIdle { model.selectTab("data") }
        compose.onNodeWithText("Kalender kerja").assertIsDisplayed()
        compose.onNodeWithText("Pengguna").assertDoesNotExist()
    }

    @Test fun viewOnlyRecordCannotOfferEditOrDelete() {
        val model = TestScreens.signedIn(); show(model)
        compose.runOnIdle { model.record().data = TestScreens.screen("record").put("can_save", false).put("can_delete", false) }
        compose.onNodeWithContentDescription("Ubah data").assertDoesNotExist()
        compose.onNodeWithContentDescription("Pilihan lain").performClick()
        compose.onNodeWithText("Bagikan ringkasan").assertIsDisplayed()
        compose.onNodeWithText("Hapus data").assertDoesNotExist()
    }

    @Test fun editableRecordOffersEditAndConfirmsDelete() {
        val model = TestScreens.signedIn(); show(model)
        compose.runOnIdle { model.record().data = TestScreens.screen("record").put("can_save", true).put("can_delete", true) }
        compose.onNodeWithContentDescription("Pilihan lain").performClick()
        compose.onNodeWithText("Hapus data").performClick()
        compose.onNodeWithText("Hapus data ini?").assertIsDisplayed()
        compose.onNodeWithText("Batal").performClick()
        compose.onNodeWithContentDescription("Ubah data").performClick()
        compose.runOnIdle { org.junit.Assert.assertTrue(model.current is FormRoute) }
        compose.onNode(hasText("Simpan") and hasClickAction()).assertIsDisplayed()
    }

    @Test fun geometryIsNeverShownAsRawCoordinates() {
        val model = TestScreens.signedIn(); show(model)
        val blocks = """{"title":"Bidang uji","blocks":[{"type":"map","label":"Lokasi bidang","geometry":{"type":"Point","coordinates":[104.15,0.87]}}]}"""
        compose.runOnIdle { model.push(PageRoute("/portal/x/", page = JSONObject(blocks))) }
        compose.onNodeWithText("Lokasi bidang").assertExists()
        compose.onNodeWithText("coordinates", substring = true).assertDoesNotExist()
        compose.onNodeWithText("104.15", substring = true).assertDoesNotExist()
    }

    /** Semua jenis blok dalam kontrak server tampil tanpa galat; tindakannya bisa diketuk. */
    @Test fun everyServerBlockHasANativeView() {
        val model = TestScreens.signedIn(); show(model)
        val contract = TestScreens.contract("page-blocks.json")
        val blocks = contract.items("blocks") + TestScreens.contract("command-blocks.json").items("blocks")
        val types = mutableSetOf<String>()
        fun visit(items: List<JSONObject>) { items.forEach { types += it.text("type"); visit(it.items("blocks")) } }
        visit(blocks)
        compose.runOnIdle { model.push(PageRoute("/portal/x/", page = contract.copyObject().put("title", "Kontrak"))) }
        val list = compose.onNodeWithTag("isi")
        blocks.indices.forEach { _ -> list.performTouchInput { swipeUp() } }
        compose.runOnIdle { model.push(ResultRoute("Pusat komando", "/komando/api/x/", TestScreens.contract("command-blocks.json"))) }
        compose.onNodeWithTag("isi").performTouchInput { swipeUp() }
        org.junit.Assert.assertEquals(emptySet<String>(), types - NativeBlockTypes)
    }

    @Test fun commandMenuOpensListsWithTheirOwnAddButton() {
        val model = TestScreens.signedIn(); show(model)
        compose.onNode(hasText("Lapangan") and hasAnyAncestor(hasTestTag("nav.bar"))).performClick()
        compose.onNodeWithText("Kirim SOS").assertIsDisplayed()
        compose.onNodeWithText("Belum absen hari ini").assertIsDisplayed()
        compose.onNodeWithTag("isi").performScrollToNode(hasText("Data warga"))
        compose.onNodeWithText("Data warga").performClick()
        compose.runOnIdle {
            val route = model.current as ResultRoute
            org.junit.Assert.assertEquals("Data warga", route.title)
            // Daftar dengan pilihan periode langsung terbuka dengan saringannya, bukan formulir lebih dulu.
            model.openMenu(JSONObject().put("label", "Kinerja").put("read", "performance"))
            org.junit.Assert.assertNotNull((model.current as ResultRoute).form)
        }
    }

    @Test fun resultsAreSearchedInPlace() {
        val rows = (1..20).map { JSONObject().put("title", "Warga %02d".format(it)).put("facts", JSONArray().put(JSONObject().put("label", "Kampung").put("value", if (it == 7) "Galang" else "Rempang"))) }
        val blocks = listOf(JSONObject().put("type", "section").put("title", "Warga").put("blocks", JSONArray().put(JSONObject().put("type", "list").put("items", JSONArray(rows)))))
        org.junit.Assert.assertEquals(20, countRows(blocks))
        org.junit.Assert.assertEquals(listOf("Warga 07"), filterBlocks(blocks, "galang").single().items("blocks").single().items("items").map { it.text("title") })
        org.junit.Assert.assertEquals(0, countRows(filterBlocks(blocks, "tidak ada")))
    }

    @Test fun shortCommandFormsOpenAsASheetAndKeepTheListBehind() {
        val model = TestScreens.signedIn(); show(model)
        val form = JSONObject("""{"title":"Tanggapi tiket","path":"/komando/api/tiket/1/status/","method":"POST","fields":[{"name":"catatan","label":"Catatan","type":"text","value":"","required":true}]}""")
        compose.runOnIdle { model.result("tasks", "Tugas"); model.openCommandForm(form) }
        compose.onNodeWithTag("lembar.formulir").assertExists()
        compose.onNode(hasText("Catatan", substring = true) and hasSetTextAction()).performTextInput("Sudah dicek")
        compose.runOnIdle { model.closeSheet(); org.junit.Assert.assertNotNull(model.leaving) }
        compose.onNodeWithText("Buang").performClick()
        compose.runOnIdle { org.junit.Assert.assertNull(model.sheet); org.junit.Assert.assertTrue(model.current is ResultRoute) }
    }

    @Test fun lockedAppHidesItsContentButKeepsTheDisclaimer() {
        val keyguard = ApplicationProvider.getApplicationContext<Application>().getSystemService(android.app.KeyguardManager::class.java)
        org.robolectric.Shadows.shadowOf(keyguard).setIsDeviceSecure(true)
        val model = TestScreens.signedIn(); model.locked = true; show(model)
        compose.onNodeWithTag("kunci").assertExists()
        compose.onNode(hasTestTag("unofficial.bar") and hasAnyAncestor(hasTestTag("kunci"))).assertIsDisplayed()
    }

    @Test fun nativeLinksOpenNativeScreens() {
        val model = TestScreens.signedIn()
        model.follow(JSONObject("""{"label":"Aset","open":{"screen":"records","key":"asetlahan.landasset","filters":{"status__exact":"aktif"}}}"""))
        val records = model.current as RecordsRoute
        org.junit.Assert.assertEquals("aktif", records.filters["status__exact"])
        model.follow(JSONObject("""{"label":"Bidang 1","open":{"screen":"record","key":"asetlahan.landasset","id":"1"}}"""))
        org.junit.Assert.assertEquals("1", (model.current as RecordRoute).recordId)
        model.follow(JSONObject("""{"label":"Lapangan","open":{"screen":"command"}}"""))
        org.junit.Assert.assertTrue(model.current is CommandRoute)
    }

    @Test fun nativeChartSelectionShowsTheValuesForThatDay() {
        val chart=NativeChart("Tren dukungan","%",listOf(NativeChartPoint("2030-01-01","Mendukung",20.0),NativeChartPoint("2030-01-08","Mendukung",30.0)),full=100.0)
        compose.setContent { MaterialTheme { NativeChartView(chart) } }
        compose.onNodeWithText("Mendukung: 30 %").assertIsDisplayed() // nilai terbaru
        compose.onNode(hasProgressBarRangeInfo(androidx.compose.ui.semantics.ProgressBarRangeInfo(1f,0f..1f,0))).performSemanticsAction(androidx.compose.ui.semantics.SemanticsActions.SetProgress) { it(0f) }
        compose.onNodeWithText("Mendukung: 20 %").assertIsDisplayed()
        compose.onNodeWithText("Mendukung: 30 %").assertDoesNotExist()
    }

    @Test fun phoneUsesBottomNavigationBar() {
        show(TestScreens.signedIn())
        compose.onNodeWithTag("nav.bar").assertIsDisplayed()
        compose.onNodeWithTag("nav.rail").assertDoesNotExist()
    }

    @Config(qualifiers = "w800dp-h1280dp")
    @Test fun tabletUsesNavigationRail() {
        val model = TestScreens.signedIn(); show(model)
        compose.onNodeWithTag("nav.rail").assertIsDisplayed()
        compose.onNodeWithTag("nav.bar").assertDoesNotExist()
        compose.onNode(hasText("Data") and hasAnyAncestor(hasTestTag("nav.rail"))).performClick()
        compose.runOnIdle { org.junit.Assert.assertEquals("data", model.tab) }
        compose.onNodeWithTag("unofficial.bar").assertIsDisplayed()
    }

    @Test fun disclaimerStripMeetsMinimumTouchTarget() {
        compose.setContent { MaterialTheme { UnofficialBar {} } }
        compose.onNodeWithTag("unofficial.bar").assertHeightIsAtLeast(48.dp)
    }
}
