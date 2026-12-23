package id.web.ptijs.simlahan

import android.app.Application
import androidx.compose.ui.test.*
import androidx.compose.ui.test.junit4.createComposeRule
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

/** Layar peta kawasan dan LoI per langkah dengan isi dari kontrak bersama. */
@RunWith(RobolectricTestRunner::class)
@Config(sdk = [35], qualifiers = "w393dp-h852dp-xhdpi")
class KawasanUiTest {
    @get:Rule val compose = createComposeRule()
    private fun contract(name: String) = JSONObject(javaClass.getResource("/$name")!!.readText())
    private fun model() = AppModel(ApplicationProvider.getApplicationContext<Application>()).apply { acknowledgeUnofficial() }
    private val inPanel = hasAnyAncestor(hasTestTag("kawasan.panel"))

    @Before fun keys() = FakeKeyStore.install()

    private fun openMap(model: AppModel, focus: String = "") {
        compose.setContent { SlTheme { NativeApp(model) } }
        compose.runOnIdle { model.showKawasan(KawasanData(contract("kawasan-screen.json").getJSONObject("public")), KAWASAN_PATH, focus) }
    }
    private fun openForm(model: AppModel) {
        compose.setContent { SlTheme { NativeApp(model) } }
        compose.runOnIdle { model.openWorkflowForm(contract("loi-form.json").items("forms").first()) }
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
        compose.runOnIdle { assertNull(model.kawasanView.selected); assertEquals("kawasan", model.screen) }
        compose.onNodeWithContentDescription("Kembali").performClick()
        compose.runOnIdle { assertEquals("login", model.screen) }
    }

    @Test fun stepsStopAtEmptyRequiredFields() {
        val model = model(); openForm(model)
        compose.onNodeWithText("Langkah 1 dari 5: Lokasi").assertIsDisplayed()
        compose.onNodeWithText("Lanjut").performClick()
        compose.onNodeWithText("Langkah 2 dari 5: Rencana usaha").assertIsDisplayed()
        compose.onNodeWithText("Lanjut").performClick()
        compose.runOnIdle {
            assertEquals(1, model.formStep)
            val marked = model.fields.filter { (it.optJSONArray("errors")?.length() ?: 0) > 0 }.map { it.getString("name") }
            assertEquals(listOf("project_name", "activity", "investment_value"), marked)
            model.values["project_name"] = "Pabrik"; model.values["activity"] = "Produksi"; model.values["investment_value"] = "30000000000"
        }
        compose.onNodeWithText("Lanjut").performClick()
        compose.onNodeWithText("Langkah 3 dari 5: Perusahaan").assertIsDisplayed()
        compose.onNodeWithText("Kembali").performClick()
        compose.onNodeWithText("Langkah 2 dari 5: Rencana usaha").assertIsDisplayed()
    }

    @Test fun letterStepOffersDownloadsAndReviewShowsAnswers() {
        val model = model(); openForm(model)
        compose.runOnIdle { model.values["project_name"] = "Pabrik panel"; model.values["investment_value"] = "30000000000"; model.values["akun-password1"] = "rahasia-sekali"; model.formStep = 3 }
        compose.onNodeWithTag("langkah").performScrollToNode(hasText("Buat dan lampirkan peta area"))
        compose.onNodeWithText("Unduh surat LoI (PDF)").assertExists()
        compose.runOnIdle { model.formStep = 4 }
        compose.onNodeWithTag("langkah").performScrollToNode(hasAnyDescendant(hasText("30.000.000.000")))
        compose.onNodeWithText("Pabrik panel").assertExists()
        compose.onNodeWithText("rahasia-sekali").assertDoesNotExist()
        compose.onNode(hasText("Kirim Letter of Intent") and hasClickAction()).assertIsDisplayed().assertIsEnabled()
    }

    @Test fun draftSurvivesWithoutPasswordAndKeepsTheLotJustPicked() {
        val first = model(); openForm(first)
        compose.runOnIdle {
            first.values["project_name"] = "Pabrik panel"; first.values["akun-password1"] = "rahasia-sekali"; first.values["plots"] = JSONArray(listOf("99")).toString()
            first.goBack(); assertTrue(first.confirmLeave)
        }
        compose.onNodeWithText("Simpan draf").performClick()
        val second = model()
        compose.runOnIdle {
            second.openWorkflowForm(contract("loi-form.json").items("forms").first())
            assertEquals("Pabrik panel", second.values["project_name"])
            assertEquals("", second.values["akun-password1"])
            assertEquals("[\"10\"]", second.values["plots"])
            second.leaveForm(keep = false)
            second.openWorkflowForm(contract("loi-form.json").items("forms").first())
            assertEquals("", second.values["project_name"])
        }
    }

    @Test fun sideActionsStayInsideTheirForm() {
        val model = model()
        compose.setContent { SlTheme { NativeApp(model) } }
        compose.runOnIdle { model.workflowPage = contract("loi-form.json"); model.screen = "workflow" }
        compose.onNode(hasScrollToNodeAction()).performScrollToNode(hasText("Kirim Letter of Intent"))
        compose.onNodeWithText("Kirim Letter of Intent").assertExists()
        compose.onNodeWithText("Unduh surat LoI (PDF)").assertDoesNotExist()
    }
}
