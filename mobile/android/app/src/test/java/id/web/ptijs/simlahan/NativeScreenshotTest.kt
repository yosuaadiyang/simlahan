package id.web.ptijs.simlahan

import android.app.Application
import android.graphics.Bitmap
import android.graphics.Canvas
import android.view.View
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
 * perbandingan piksel, hanya bukti bahwa layar Material 3 tampil benar dalam mode terang dan gelap.
 */
@RunWith(RobolectricTestRunner::class)
@GraphicsMode(GraphicsMode.Mode.NATIVE)
@Config(sdk = [35], qualifiers = "w393dp-h852dp-xhdpi")
class NativeScreenshotTest {
    @get:Rule val compose = createComposeRule()
    private fun model() = AppModel(ApplicationProvider.getApplicationContext<Application>())

    /** Setiap jendela (layar utama dan dialog) digambar dengan View.draw; PixelCopy tidak tersedia di Robolectric. */
    private fun save(name: String) {
        compose.mainClock.advanceTimeBy(1_000)
        compose.waitForIdle()
        val dir = File("build/sl-screens").apply { mkdirs() }
        val global = Class.forName("android.view.WindowManagerGlobal")
        val instance = global.getMethod("getInstance").invoke(null)
        val field = global.getDeclaredField("mViews").apply { isAccessible = true }
        val views = (field.get(instance) as List<*>).filterIsInstance<View>().filter { it.width > 0 && it.height > 0 }
        views.forEachIndexed { index, view ->
            val bitmap = Bitmap.createBitmap(view.width, view.height, Bitmap.Config.ARGB_8888)
            view.draw(Canvas(bitmap))
            val suffix = if (views.size > 1) "-$index" else ""
            File(dir, "$name$suffix.png").outputStream().use { bitmap.compress(Bitmap.CompressFormat.PNG, 100, it) }
        }
    }

    private fun signedIn(): AppModel {
        val model = model()
        model.acknowledgeUnofficial()
        model.api.previewSession = true
        model.catalog = JSONObject()
            .put("user", JSONObject().put("name", "Contoh Petugas Aset").put("roles", JSONArray().put("Petugas Aset Lahan")))
            .put("has_command", true)
            .put("workspaces", JSONArray().put(JSONObject().put("label", "Layanan portal publik").put("path", "/portal/")))
        model.resources = listOf(
            NativeResource("asetlahan.landasset", "Aset lahan (bank tanah)", "Aset lahan", true),
            NativeResource("asetlahan.fieldreport", "Laporan lapangan", "Aset lahan", true),
            NativeResource("pengadaan.holiday", "Kalender kerja", "Pengadaan tanah", false),
        )
        return model
    }

    private fun show(model: AppModel, dark: Boolean = false, screen: String? = null) {
        compose.setContent { SlTheme(dark = dark) { NativeApp(model) } }
        if (screen != null) compose.runOnIdle { model.screen = screen }
    }

    private fun records(model: AppModel) {
        model.selected = model.resources.first()
        model.records = JSONObject().put("count", 3).put("can_add", true).put("has_next", false).put("results", JSONArray()
            .put(JSONObject().put("id", "1").put("title", "Bidang contoh 01").put("values", JSONArray().put("Kampung Contoh").put("1.250 m²")))
            .put(JSONObject().put("id", "2").put("title", "Bidang contoh 02").put("values", JSONArray().put("Kampung Contoh").put("830 m²")))
            .put(JSONObject().put("id", "3").put("title", "Bidang contoh 03").put("values", JSONArray().put("Pulau Contoh").put("2.400 m²"))))
    }

    private fun form(model: AppModel) {
        model.selected = model.resources[1]
        model.schema = JSONObject().put("title", "Laporan lapangan baru").put("can_save", true).put("can_delete", false).put("readonly", JSONArray())
        val fields = listOf(
            JSONObject().put("name", "judul").put("label", "Judul laporan").put("type", "text").put("required", true),
            JSONObject().put("name", "kategori").put("label", "Kategori").put("type", "choice")
                .put("choices", JSONArray().put(JSONObject().put("value", "patok").put("label", "Patok batas")).put(JSONObject().put("value", "lain").put("label", "Lainnya"))),
            JSONObject().put("name", "tanggal").put("label", "Tanggal kunjungan").put("type", "date"),
            JSONObject().put("name", "lokasi").put("label", "Lokasi temuan").put("type", "geometry").put("geometry_type", "POINT"),
            JSONObject().put("name", "selesai").put("label", "Tindak lanjut selesai").put("type", "boolean"),
            JSONObject().put("name", "catatan").put("label", "Catatan").put("type", "multiline").put("help", "Tulis kondisi lahan secara singkat."),
        )
        model.fields = fields
        model.values["judul"] = "Patok batas bergeser"; model.values["kategori"] = "patok"; model.values["tanggal"] = "2030-01-15"
    }

    private fun command(model: AppModel) {
        model.commandConfig = JSONObject()
            .put("perms", JSONObject().put("live", true).put("chat", true))
            .put("forms", JSONArray().put(JSONObject().put("title", "SOS darurat").put("emergency", true)).put(JSONObject().put("title", "Laporan kejadian")))
            .put("reads", JSONArray().put(JSONObject().put("label", "Tugas saya")).put(JSONObject().put("label", "Kegiatan wilayah")))
            .put("maps", JSONArray().put(JSONObject().put("label", "Peta taktis")))
    }

    @Test fun firstLaunch() { show(model()); save("01-penyangkalan") }

    @Test fun login() {
        val model = model()
        model.acknowledgeUnofficial()
        show(model)
        save("02-masuk")
    }

    @Test fun home() { show(signedIn(), screen = "home"); save("03-beranda") }
    @Test fun modules() { show(signedIn(), screen = "modules"); save("04-modul") }
    @Test fun account() { show(signedIn(), screen = "account"); save("05-akun") }
    @Test fun recordList() { val model = signedIn(); records(model); show(model, screen = "records"); save("06-data") }
    @Test fun formEntry() { val model = signedIn(); form(model); show(model, screen = "form"); save("07-formulir") }
    @Test fun commandCenter() { val model = signedIn(); command(model); show(model, screen = "command"); save("08-komando") }

    @Test fun loginDark() { val model = model(); model.acknowledgeUnofficial(); show(model, dark = true); save("12-masuk-gelap") }
    @Test fun homeDark() { show(signedIn(), dark = true, screen = "home"); save("13-beranda-gelap") }
    @Test fun recordListDark() { val model = signedIn(); records(model); show(model, dark = true, screen = "records"); save("16-data-gelap") }
    @Test fun formEntryDark() { val model = signedIn(); form(model); show(model, dark = true, screen = "form"); save("17-formulir-gelap") }
    @Test fun commandCenterDark() { val model = signedIn(); command(model); show(model, dark = true, screen = "command"); save("18-komando-gelap") }
    @Config(qualifiers = "w800dp-h1280dp-xhdpi")
    @Test fun tabletRecordList() { val model = signedIn(); records(model); show(model, screen = "records"); save("21-tablet-data") }
    @Config(qualifiers = "w1280dp-h800dp-xhdpi")
    @Test fun tabletLandscapeHome() { show(signedIn(), screen = "home"); save("22-tablet-lanskap-beranda") }

    private fun contract(name: String) = JSONObject(javaClass.getResource("/$name")!!.readText())
    private fun kawasan(model: AppModel, part: String, focus: String = "", dark: Boolean = false) {
        show(model, dark)
        compose.runOnIdle { model.showKawasan(KawasanData(contract("kawasan-screen.json").getJSONObject(part)), if (part == "staff") "/admin/kawasan/peta/" else KAWASAN_PATH, focus) }
    }
    private fun guest() = model().apply { acknowledgeUnofficial() }
    private fun loi(model: AppModel, step: Int, dark: Boolean = false) {
        show(model, dark)
        compose.runOnIdle {
            model.openWorkflowForm(contract("loi-form.json").items("forms").first())
            model.values["project_name"] = "Pabrik panel surya (contoh)"; model.values["investment_value"] = "30000000000"
            model.formStep = step
        }
    }

    @Test fun kawasanMap() { kawasan(guest(), "public"); save("31-peta-kawasan") }
    @Test fun kawasanLot() { kawasan(guest(), "public", "CONTOH-RMP-10"); save("32-peta-lot") }
    @Test fun kawasanStaffDark() { kawasan(signedIn(), "staff", "CONTOH-RMP-06", dark = true); save("33-peta-petugas-gelap") }
    @Test fun kawasanPicking() {
        val model = guest(); kawasan(model, "public", "CONTOH-RMP-10")
        compose.runOnIdle { model.kawasanView.startPicking(); model.kawasanView.togglePicked("CONTOH-RMP-09") }
        save("34-peta-pilih-lot")
    }
    @Config(qualifiers = "w1280dp-h800dp-xhdpi")
    @Test fun kawasanTablet() { kawasan(signedIn(), "public", "CONTOH-RMP-10"); save("35-tablet-peta") }
    @Config(qualifiers = "w360dp-h640dp-xhdpi")
    @Test fun kawasanSmallPhone() { kawasan(guest(), "public", "CONTOH-RMP-10"); save("39-ponsel-kecil-peta") }
    @Config(qualifiers = "w360dp-h640dp-xhdpi", fontScale = 2f)
    @Test fun kawasanHugeText() { kawasan(guest(), "public", "CONTOH-RMP-10"); save("42-huruf-besar-peta") }
    @Config(qualifiers = "w393dp-h852dp-xhdpi", fontScale = 1.3f)
    @Test fun kawasanLargeText() { kawasan(guest(), "public", "CONTOH-RMP-10"); save("43-huruf-sedang-peta") }
    @Config(qualifiers = "w640dp-h360dp-xhdpi")
    @Test fun kawasanSmallPhoneLandscape() { kawasan(guest(), "public", "CONTOH-RMP-10"); save("40-ponsel-kecil-lanskap") }
    @Config(qualifiers = "w360dp-h640dp-xhdpi")
    @Test fun loiSmallPhone() { loi(guest(), 0); save("41-ponsel-kecil-loi") }
    @Test fun loiFirstStep() { loi(guest(), 0); save("36-loi-lokasi") }
    @Test fun loiLetterStep() { loi(guest(), 3); save("37-loi-surat") }
    @Test fun loiReviewDark() { loi(guest(), 4, dark = true); save("38-loi-periksa-gelap") }

    @org.junit.After fun light() { SlColor.dark = false }
}
