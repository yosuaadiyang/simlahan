package id.web.ptijs.simlahan

import android.app.Application
import android.graphics.Bitmap
import androidx.compose.material3.MaterialTheme
import androidx.compose.ui.graphics.asAndroidBitmap
import androidx.compose.ui.test.captureToImage
import androidx.compose.ui.test.isRoot
import androidx.compose.ui.test.junit4.createComposeRule
import androidx.test.core.app.ApplicationProvider
import org.json.JSONArray
import org.json.JSONObject
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import org.robolectric.annotation.Config
import org.robolectric.annotation.GraphicsMode
import java.io.File

/**
 * Gambar layar untuk pemeriksaan visual di CI (folder build/sl-screens): bukan uji
 * perbandingan piksel, hanya bukti bahwa layar tampil dengan desain "bingkai peta".
 */
@RunWith(RobolectricTestRunner::class)
@GraphicsMode(GraphicsMode.Mode.NATIVE)
@Config(sdk = [35], qualifiers = "w393dp-h852dp-xhdpi")
class NativeScreenshotTest {
    @get:Rule val compose = createComposeRule()
    private fun model() = AppModel(ApplicationProvider.getApplicationContext<Application>())

    private fun save(name: String) {
        compose.waitForIdle()
        val dir = File("build/sl-screens").apply { mkdirs() }
        val roots = compose.onAllNodes(isRoot())
        val count = roots.fetchSemanticsNodes().size
        for (index in 0 until count) {
            val bitmap = roots[index].captureToImage().asAndroidBitmap()
            val suffix = if (count > 1) "-$index" else ""
            File(dir, "$name$suffix.png").outputStream().use { bitmap.compress(Bitmap.CompressFormat.PNG, 100, it) }
        }
    }

    private fun signedIn(): AppModel {
        val model = model()
        model.acknowledgeUnofficial()
        model.catalog = JSONObject()
            .put("user", JSONObject().put("name", "Contoh Petugas Aset").put("roles", JSONArray().put("Petugas Aset Lahan")))
            .put("has_command", true)
            .put("workspaces", JSONArray())
        model.resources = listOf(
            NativeResource("asetlahan.landasset", "Aset lahan (bank tanah)", "Aset lahan", true),
            NativeResource("asetlahan.fieldreport", "Laporan lapangan", "Aset lahan", true),
            NativeResource("pengadaan.holiday", "Kalender kerja", "Pengadaan tanah", false),
        )
        return model
    }

    @Test fun firstLaunch() {
        compose.setContent { MaterialTheme { NativeApp(model()) } }
        save("01-penyangkalan")
    }

    @Test fun login() {
        val model = model()
        model.acknowledgeUnofficial()
        compose.setContent { MaterialTheme { NativeApp(model) } }
        save("02-masuk")
    }

    @Test fun home() {
        val model = signedIn()
        compose.setContent { MaterialTheme { NativeApp(model) } }
        compose.runOnIdle { model.screen = "home" }
        save("03-beranda")
    }

    @Test fun modules() {
        val model = signedIn()
        compose.setContent { MaterialTheme { NativeApp(model) } }
        compose.runOnIdle { model.screen = "modules" }
        save("04-modul")
    }

    @Test fun account() {
        val model = signedIn()
        compose.setContent { MaterialTheme { NativeApp(model) } }
        compose.runOnIdle { model.screen = "account" }
        save("05-akun")
    }
}
