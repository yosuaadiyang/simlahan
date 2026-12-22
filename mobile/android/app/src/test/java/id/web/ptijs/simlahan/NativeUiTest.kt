package id.web.ptijs.simlahan

import android.app.Application
import androidx.compose.material3.MaterialTheme
import androidx.compose.ui.test.*
import androidx.compose.ui.test.junit4.createComposeRule
import androidx.compose.ui.unit.dp
import androidx.test.core.app.ApplicationProvider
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
        val model = model()
        model.acknowledgeUnofficial()
        compose.setContent { MaterialTheme { NativeApp(model) } }
        for (screen in listOf("login", "home", "modules", "field", "account")) {
            compose.runOnIdle { model.screen = screen }
            compose.onNodeWithTag("unofficial.bar").assertIsDisplayed()
            compose.onNodeWithText(UNOFFICIAL_BAR).assertIsDisplayed()
        }
        compose.onNodeWithTag("unofficial.bar").performClick()
        compose.onNodeWithTag("unofficial.dialog").assertExists()
        compose.onNode(hasText(UNOFFICIAL_NOTICE) and hasAnyAncestor(hasTestTag("unofficial.dialog"))).assertIsDisplayed()
    }

    @Test fun tabBarKeepsMarkingTheTabADetailScreenCameFrom() {
        val model = model()
        model.screen = "modules"; model.screen = "records"
        org.junit.Assert.assertEquals("modules", model.tab)
        model.screen = "home"; model.screen = "command"
        org.junit.Assert.assertEquals("home", model.tab)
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
        compose.setContent { MaterialTheme { AccountScreen(model) } }
        compose.onNode(hasText(UNOFFICIAL_NOTICE) and hasAnyAncestor(hasTestTag("unofficial.notice"))).assertIsDisplayed()
    }

    @Test fun loginShowsUnofficialNoticeWithSources() {
        val model = model()
        compose.setContent { MaterialTheme { LoginScreen(model) } }
        assertUnofficialNoticeWithSources()
    }

    @Test fun accountShowsUnofficialNoticeWithSources() {
        val model = model()
        compose.setContent { MaterialTheme { AccountScreen(model) } }
        assertUnofficialNoticeWithSources()
    }

    @Test fun privacyPolicyIsReachableWithoutAnAccount() {
        val model = model()
        compose.setContent { MaterialTheme { AccountScreen(model) } }
        // Kartu sumber resmi cukup tinggi, jadi tautan privasi bisa berada di bawah layar.
        compose.onNode(hasScrollToIndexAction()).performScrollToNode(hasText("Kebijakan privasi"))
        compose.onNodeWithText("Kebijakan privasi").assertIsDisplayed()
        compose.onNodeWithText("Hapus akun").assertDoesNotExist()
    }

    @Test fun roleCatalogOnlyRendersServerGrantedResources() {
        val model = model()
        model.resources = listOf(NativeResource("pengadaan.holiday", "Kalender kerja", "Pengadaan tanah", false))
        compose.setContent { MaterialTheme { ModulesScreen(model) } }
        compose.onNodeWithText("Kalender kerja").assertIsDisplayed()
        compose.onNodeWithText("Pengguna").assertDoesNotExist()
    }

    @Test fun viewOnlyFormCannotOfferSaveOrDelete() {
        val model = model()
        model.schema = JSONObject().put("title", "Bidang uji").put("can_save", false).put("can_delete", false).put("readonly", JSONArray())
        compose.setContent { MaterialTheme { FormScreen(model) } }
        compose.onNodeWithText("Bidang uji").assertIsDisplayed()
        compose.onNodeWithText("Simpan").assertDoesNotExist()
        compose.onNodeWithText("Hapus data").assertDoesNotExist()
    }

    @Test fun viewOnlyGeometryOffersAMapInsteadOfRawCoordinates() {
        val model = model()
        val geometry = JSONObject("""{"type":"Point","coordinates":[104.15,0.87]}""")
        val row = JSONObject().put("label", "Lokasi bidang").put("value", geometry)
        model.schema = JSONObject().put("title", "Bidang uji").put("can_save", false).put("readonly", JSONArray().put(row))
        compose.setContent { MaterialTheme { FormScreen(model) } }
        compose.onNodeWithText("Lihat di peta").assertIsDisplayed()
        compose.onNodeWithText("Simpan").assertDoesNotExist()
        compose.onNodeWithText(geometry.toString()).assertDoesNotExist()
    }

    @Test fun nativeChartSelectionShowsTheValuesForThatDay() {
        val chart=NativeChart("Tren dukungan","%",listOf(NativeChartPoint("2030-01-01","Mendukung",20.0),NativeChartPoint("2030-01-08","Mendukung",30.0)),percent=true)
        compose.setContent { MaterialTheme { NativeChartView(chart) } }
        compose.onNodeWithText("Mendukung: 20,0 %").assertIsDisplayed()
        compose.onNode(hasProgressBarRangeInfo(androidx.compose.ui.semantics.ProgressBarRangeInfo(0f,0f..1f,0))).performSemanticsAction(androidx.compose.ui.semantics.SemanticsActions.SetProgress) { it(1f) }
        compose.onNodeWithText("Mendukung: 30,0 %").assertIsDisplayed()
        compose.onNodeWithText("Mendukung: 20,0 %").assertDoesNotExist()
    }

    private fun signedIn(): AppModel {
        val model = model()
        model.acknowledgeUnofficial()
        model.api.previewSession = true
        model.catalog = JSONObject().put("user", JSONObject().put("name", "Contoh Petugas")).put("workspaces", JSONArray())
        model.resources = listOf(NativeResource("asetlahan.landasset", "Aset lahan (bank tanah)", "Aset lahan", true))
        return model
    }

    @Test fun phoneUsesBottomNavigationBar() {
        val model = signedIn()
        compose.setContent { MaterialTheme { NativeApp(model) } }
        compose.runOnIdle { model.screen = "home" }
        compose.onNodeWithTag("nav.bar").assertIsDisplayed()
        compose.onNodeWithTag("nav.rail").assertDoesNotExist()
    }

    @Config(qualifiers = "w800dp-h1280dp")
    @Test fun tabletUsesNavigationRail() {
        val model = signedIn()
        compose.setContent { MaterialTheme { NativeApp(model) } }
        compose.runOnIdle { model.screen = "home" }
        compose.onNodeWithTag("nav.rail").assertIsDisplayed()
        compose.onNodeWithTag("nav.bar").assertDoesNotExist()
        compose.onNode(hasText("Data") and hasAnyAncestor(hasTestTag("nav.rail"))).performClick()
        compose.runOnIdle { org.junit.Assert.assertEquals("modules", model.screen) }
        compose.onNodeWithTag("unofficial.bar").assertIsDisplayed()
    }

    @Test fun disclaimerStripMeetsMinimumTouchTarget() {
        compose.setContent { MaterialTheme { UnofficialBar {} } }
        compose.onNodeWithTag("unofficial.bar").assertHeightIsAtLeast(48.dp)
    }
}
