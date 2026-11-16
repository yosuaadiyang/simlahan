package id.web.ptijs.simlahan

import android.app.Application
import androidx.compose.material3.MaterialTheme
import androidx.compose.ui.test.*
import androidx.compose.ui.test.junit4.createComposeRule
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
        compose.onNodeWithText("Masuk", useUnmergedTree = true).assertIsNotEnabled()
        compose.onNodeWithText("Nama pengguna / surel").performTextInput("petugas")
        compose.onNodeWithText("Kata sandi").performTextInput("secret")
        compose.onNodeWithText("Masuk", useUnmergedTree = true).assertIsEnabled()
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
}
