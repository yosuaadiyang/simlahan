package id.web.ptijs.simlahan

import android.app.Application
import android.view.View
import androidx.compose.runtime.CompositionLocalProvider
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.platform.LocalView
import androidx.compose.ui.semantics.SemanticsActions
import androidx.compose.ui.test.*
import androidx.compose.ui.test.junit4.createComposeRule
import androidx.compose.ui.text.TextLayoutResult
import androidx.compose.ui.unit.Density
import androidx.compose.ui.unit.dp
import androidx.core.graphics.Insets
import androidx.core.view.ViewCompat
import androidx.core.view.WindowInsetsCompat
import androidx.test.core.app.ApplicationProvider
import org.json.JSONArray
import org.json.JSONObject
import org.junit.Assert.*
import org.junit.Before
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import org.robolectric.annotation.Config
import org.robolectric.annotation.GraphicsMode

/** Layar peta kawasan dan LoI per langkah dengan isi dari kontrak bersama. */
@RunWith(RobolectricTestRunner::class)
@GraphicsMode(GraphicsMode.Mode.NATIVE) // ukuran huruf sungguhan
@Config(sdk = [35], qualifiers = "w393dp-h852dp-xhdpi")
class KawasanUiTest {
    @get:Rule val compose = createComposeRule()
    private fun contract(name: String) = JSONObject(javaClass.getResource("/$name")!!.readText())
    private fun model() = AppModel(ApplicationProvider.getApplicationContext<Application>()).apply { acknowledgeUnofficial() }
    private val inPanel = hasAnyAncestor(hasTestTag("kawasan.panel"))

    @Before fun keys() = FakeKeyStore.install()

    private fun AppModel.map(focus: String) { val route = PageRoute(KAWASAN_PATH, "Peta kawasan"); showKawasan(route, KawasanData(contract("kawasan-screen.json").getJSONObject("public")), focus); push(route) }
    private val AppModel.kawasanView get() = (current as PageRoute).view
    private val AppModel.form get() = current as FormRoute
    private fun openMap(model: AppModel, focus: String = "") {
        compose.setContent { SlTheme { NativeApp(model) } }
        compose.runOnIdle { model.map(focus) }
    }
    private fun openForm(model: AppModel) {
        compose.setContent { SlTheme { NativeApp(model) } }
        compose.runOnIdle { model.openForm(contract("loi-form.json").items("forms").first()) }
    }

    @Test fun mapShowsTotalsFiltersAndTheDisclaimer() {
        val model = model(); openMap(model)
        compose.onNodeWithTag("unofficial.bar").assertIsDisplayed()
        compose.onNodeWithText("11 lot, 120,24 ha").assertIsDisplayed()
        compose.onNodeWithTag("kawasan.filters").performScrollToNode(hasText("Tersedia (2)"))
        compose.onNodeWithText("Tersedia (2)").performClick()
        compose.onNodeWithText("2 lot, 30,75 ha sesuai saringan").assertExists()
        compose.onNodeWithText("Hapus saringan").performClick()
        compose.onNodeWithText("11 lot, 120,24 ha").assertExists()
        compose.onNodeWithText("Cari lot atau zona").performTextInput("rmp-11")
        compose.onNode(hasText("1 lot", substring = true) and inPanel).assertExists()
    }

    /** Peta dengan bilah navigasi sistem setinggi [bottom] dp dan ukuran huruf perangkat. */
    private fun openMapOnDevice(lot: String, bottom: Int, fontScale: Float) {
        val model = model(); lateinit var view: View
        compose.setContent {
            view = LocalView.current
            CompositionLocalProvider(LocalDensity provides Density(LocalDensity.current.density, fontScale)) { SlTheme { NativeApp(model) } }
        }
        compose.runOnIdle { model.map(lot) }
        compose.runOnIdle {
            val height = (bottom * view.resources.displayMetrics.density).toInt()
            ViewCompat.dispatchApplyWindowInsets(view, WindowInsetsCompat.Builder().setInsets(WindowInsetsCompat.Type.navigationBars(), Insets.of(0, 0, 0, height)).build())
        }
        compose.waitForIdle()
    }
    private fun box(text: String) = compose.onNode(hasText(text) and hasClickAction() and inPanel).getUnclippedBoundsInRoot()
    private fun screen() = compose.onRoot().getUnclippedBoundsInRoot().bottom
    private val actions = listOf("Arah", "Rincian", "Unduh KML", "Tambah lot")

    /** Baris tindakan terlihat utuh di atas bilah navigasi, atau sama sekali belum terlihat. */
    private fun assertNothingIsCut(bottom: Int, visible: Boolean) {
        assertTrue("tombol utama", box("Ajukan LoI").bottom <= screen() - bottom.dp)
        for (label in actions) {
            if (visible) assertTrue("$label di atas bilah navigasi", box(label).bottom <= screen() - bottom.dp)
            else assertTrue("$label di bawah layar", box(label).top >= screen())
        }
    }

    @Config(qualifiers = "w360dp-h640dp-xhdpi")
    @Test fun smallPhoneShowsEveryAction() { openMapOnDevice("CONTOH-RMP-10", bottom = 24, fontScale = 1f); assertNothingIsCut(24, visible = true) }
    @Config(qualifiers = "w360dp-h640dp-xhdpi")
    @Test fun smallPhoneWithNavigationButtons() { openMapOnDevice("CONTOH-RMP-10", bottom = 48, fontScale = 1f); assertNothingIsCut(48, visible = true) }
    @Test fun largeTextKeepsEveryAction() { openMapOnDevice("CONTOH-RMP-10", bottom = 24, fontScale = 1.3f); assertNothingIsCut(24, visible = true) }
    @Config(qualifiers = "w360dp-h640dp-xhdpi")
    @Test fun hugeTextHidesTheActionsInsteadOfCuttingThem() { openMapOnDevice("CONTOH-RMP-10", bottom = 48, fontScale = 2f); assertNothingIsCut(48, visible = false) }

    @Config(qualifiers = "w640dp-h360dp-xhdpi")
    @Test fun smallPhoneOnItsSidePutsThePanelBesideTheMap() {
        openMap(model(), "CONTOH-RMP-10")
        val panel = compose.onNodeWithTag("kawasan.panel").getUnclippedBoundsInRoot()
        assertTrue(panel.right < 320.dp); assertEquals(screen(), panel.bottom)
        compose.onNodeWithText("Ajukan LoI").assertIsDisplayed()
    }

    @Config(qualifiers = "w360dp-h640dp-xhdpi")
    @Test fun chosenLotIsReadableInFull() {
        openForm(model())
        val label = "CONTOH-RMP-10 Kawasan Logistik Rempang Blok D (CONTOH) 19,68 ha, Logistik & pergudangan, Sewa lahan, Alokasi lahan (UWT)"
        val layouts = mutableListOf<TextLayoutResult>()
        compose.onNodeWithText(label).performSemanticsAction(SemanticsActions.GetTextLayoutResult) { it(layouts) }
        val field = compose.onNodeWithText(label).getUnclippedBoundsInRoot()
        assertTrue(layouts.single().lineCount > 3)
        assertTrue(with(compose.density) { layouts.single().size.height.toDp() } < field.bottom - field.top)
    }

    @Test fun lotSheetOffersTheRightActions() {
        val model = model(); openMap(model, "CONTOH-RMP-10")
        compose.onNode(hasText("CONTOH-RMP-10") and inPanel).assertIsDisplayed()
        compose.onNodeWithText("Ajukan LoI").assertIsDisplayed().assertIsEnabled()
        compose.onNodeWithText("Kelola lot").assertDoesNotExist()
        compose.onNodeWithTag("kawasan.panel").onChildren().filterToOne(hasScrollToNodeAction()).performTouchInput { swipeUp() }
        compose.onNodeWithText("Perkiraan IPL per tahun", substring = true).assertExists()
        // Lot yang tidak menerima LoI mengarah ke pengelola.
        compose.runOnIdle { model.kawasanView.select("CONTOH-RMP-05") }
        compose.onNode(hasText("Hubungi pengelola") and hasClickAction()).assertIsDisplayed()
        compose.onNodeWithText("Ajukan LoI").assertDoesNotExist()
    }

    @Test fun pickingSeveralLotsMakesOneRequest() {
        val model = model(); openMap(model, "CONTOH-RMP-10")
        compose.runOnIdle { model.kawasanView.startPicking(); model.kawasanView.togglePicked("CONTOH-RMP-09"); model.kawasanView.togglePicked("CONTOH-RMP-05") }
        compose.onNodeWithText("Ajukan LoI 2 lot").assertIsEnabled()
        compose.onNodeWithText("Tidak ikut diajukan karena sedang tidak menerima LoI: CONTOH-RMP-05.").assertExists()
        compose.onNodeWithContentDescription("Selesai memilih").performClick()
        compose.onNodeWithText("11 lot, 120,24 ha").assertExists()
    }

    @Test fun backClosesTheLotBeforeLeavingTheMap() {
        val model = model(); openMap(model, "CONTOH-RMP-10")
        compose.onNodeWithContentDescription("Tutup rincian").performClick()
        compose.runOnIdle { assertNull(model.kawasanView.selected); assertTrue(model.current is PageRoute) }
        compose.onNodeWithContentDescription("Kembali").performClick()
        compose.runOnIdle { assertTrue(model.current is LoginRoute) }
    }

    @Test fun stepsStopAtEmptyRequiredFields() {
        val model = model(); openForm(model)
        compose.onNodeWithText("Langkah 1 dari 5: Lokasi").assertIsDisplayed()
        compose.onNodeWithText("Lanjut").performClick()
        compose.onNodeWithText("Langkah 2 dari 5: Rencana usaha").assertIsDisplayed()
        compose.onNodeWithText("Lanjut").performClick()
        compose.runOnIdle {
            assertEquals(1, model.form.step)
            val marked = model.form.fields.filter { (it.optJSONArray("errors")?.length() ?: 0) > 0 }.map { it.getString("name") }
            assertEquals(listOf("project_name", "activity", "investment_value"), marked)
            model.form.values["project_name"] = "Pabrik"; model.form.values["activity"] = "Produksi"; model.form.values["investment_value"] = "30000000000"
        }
        compose.onNodeWithText("Lanjut").performClick()
        compose.onNodeWithText("Langkah 3 dari 5: Perusahaan").assertIsDisplayed()
        compose.onNodeWithText("Kembali").performClick()
        compose.onNodeWithText("Langkah 2 dari 5: Rencana usaha").assertIsDisplayed()
    }

    @Test fun letterStepOffersDownloadsAndReviewShowsAnswers() {
        val model = model(); openForm(model)
        compose.runOnIdle { model.form.values["project_name"] = "Pabrik panel"; model.form.values["investment_value"] = "30000000000"; model.form.values["akun-password1"] = "rahasia-sekali"; model.form.step = 3 }
        compose.onNodeWithTag("isian").performScrollToNode(hasText("Buat dan lampirkan peta area"))
        compose.onNodeWithText("Unduh surat LoI (PDF)").assertExists()
        compose.runOnIdle { model.form.step = 4 }
        compose.onNodeWithTag("isian").performScrollToNode(hasAnyDescendant(hasText("30.000.000.000")))
        compose.onNodeWithText("Pabrik panel").assertExists()
        compose.onNodeWithText("rahasia-sekali").assertDoesNotExist()
        compose.onNode(hasText("Kirim Letter of Intent") and hasClickAction()).assertIsDisplayed().assertIsEnabled()
    }

    @Test fun draftSurvivesWithoutPasswordAndKeepsTheLotJustPicked() {
        val first = model(); openForm(first)
        compose.runOnIdle {
            first.form.values["project_name"] = "Pabrik panel"; first.form.values["akun-password1"] = "rahasia-sekali"; first.form.values["plots"] = JSONArray(listOf("99")).toString()
            first.goBack(); assertNotNull(first.leaving)
        }
        compose.onNodeWithText("Simpan draf").performClick()
        val second = model()
        compose.runOnIdle {
            second.openForm(contract("loi-form.json").items("forms").first())
            assertEquals("Pabrik panel", second.form.values["project_name"])
            assertEquals("", second.form.values["akun-password1"])
            assertEquals("[\"10\"]", second.form.values["plots"])
            second.leaving = second.form; second.leaveForm(keep = false)
            second.openForm(contract("loi-form.json").items("forms").first())
            assertEquals("", second.form.values["project_name"])
        }
    }

    @Test fun sideActionsStayInsideTheirForm() {
        val model = model()
        compose.setContent { SlTheme { NativeApp(model) } }
        compose.runOnIdle { model.push(PageRoute("/portal/investasi/ajukan/", page = contract("loi-form.json"))) }
        compose.onNode(hasScrollToNodeAction()).performScrollToNode(hasText("Kirim Letter of Intent"))
        compose.onNodeWithText("Kirim Letter of Intent").assertExists()
        compose.onNodeWithText("Unduh surat LoI (PDF)").assertDoesNotExist()
    }
}
