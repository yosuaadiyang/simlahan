package id.web.ptijs.simlahan

import android.app.Application
import android.graphics.Bitmap
import android.graphics.Canvas
import android.view.View
import androidx.compose.ui.test.junit4.createComposeRule
import androidx.compose.ui.test.onNodeWithTag
import androidx.compose.ui.test.performTouchInput
import androidx.compose.ui.test.swipeUp
import androidx.test.core.app.ApplicationProvider
import org.json.JSONObject
import id.web.ptijs.simlahan.TestScreens.page
import id.web.ptijs.simlahan.TestScreens.record
import id.web.ptijs.simlahan.TestScreens.records
import id.web.ptijs.simlahan.TestScreens.result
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
    @org.junit.Before fun keys() = FakeKeyStore.install()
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

    private fun show(model: AppModel, dark: Boolean = false, open: AppModel.() -> Unit = {}) {
        compose.setContent { SlTheme(dark = dark) { NativeApp(model) } }
        compose.runOnIdle { model.open() }
    }
    private fun signedIn() = TestScreens.signedIn()
    /** Pemohon: tabnya Beranda, Peta, Layanan, dan Akun. */
    private fun applicant() = TestScreens.signedIn(TestScreens.screen("catalog").put("has_command", false).apply { getJSONObject("user").put("account_type", "applicant") })
    private fun tab(name: String): AppModel.() -> Unit = { if (tab != name) selectTab(name) }

    @Test fun firstLaunch() { show(model()); save("01-penyangkalan") }
    @Test fun login() { show(guest()); save("02-masuk") }
    @Test fun home() { show(signedIn()); save("03-beranda") }
    @Test fun data() { show(signedIn(), open = tab("data")); save("04-data") }
    @Test fun account() { show(signedIn(), open = tab("account")); save("05-akun") }
    @Test fun recordList() { show(signedIn()) { records() }; save("06-daftar") }
    @Test fun recordDetail() { show(signedIn()) { record() }; save("07-rincian") }
    @Test fun recordForm() { show(signedIn()) { editRecord(record()) }; save("08-formulir") }
    @Test fun field() { show(signedIn(), open = tab("command")); save("09-lapangan") }
    @Test fun fieldResult() { show(signedIn()) { result("region", "Ringkasan wilayah") }; save("10-ringkasan-wilayah") }
    @Test fun tasks() { show(signedIn()) { result("tasks", "Tugas", "Laporan kegiatan") }; save("11-tugas") }
    @Test fun task() { show(signedIn()) { result("task", "[contoh] Lengkapi pendataan warga Korwil B") }; save("12-rincian-tugas") }
    @Test fun application() { show(applicant()) { page("application") }; save("13-permohonan") }
    @Test fun request() { show(applicant()) { page("request") }; save("14-permintaan-investasi") }
    @Test fun report() { show(signedIn()) { openCommandForm("Laporan kegiatan") }; save("15-laporan") }
    @Test fun sheet() {
        show(signedIn()) { result("tasks", "Tugas"); openCommandForm(JSONObject("""{"title":"Tanggapi tiket","path":"/x/","method":"POST","fields":[{"name":"catatan","label":"Catatan","type":"multiline","value":"","required":true}]}""")) }
        save("16-lembar-formulir")
    }
    @Test fun chat() {
        show(signedIn()) { openChat(); chatMessages = listOf(JSONObject("""{"id":1,"sender":"Korwil Contoh","body":"Tim sudah di lokasi patok 12.","at":"2030-01-15T09:10:00+07:00","mine":false}"""), JSONObject("""{"id":2,"sender":"Saya","body":"Siap, saya menyusul.","at":"2030-01-15T09:12:00+07:00","mine":true}""")) }
        save("17-chat")
    }
    @Test fun locked() { org.robolectric.Shadows.shadowOf(ApplicationProvider.getApplicationContext<Application>().getSystemService(android.app.KeyguardManager::class.java)).setIsDeviceSecure(true); val model = signedIn(); model.locked = true; show(model); save("18-terkunci") }

    /** Akhir layar Beranda, Akun, dan rincian: bagian yang baru terlihat setelah digulir. */
    private fun scrolled(name: String, model: AppModel, open: AppModel.() -> Unit = {}) { show(model, open = open); compose.onNodeWithTag("isi").performTouchInput { swipeUp(durationMillis = 120) }; save(name) }
    @Test fun homeEnd() { scrolled("19-beranda-bawah", signedIn()) }
    @Test fun accountEnd() { scrolled("20-akun-bawah", signedIn(), tab("account")) }
    @Test fun regionEnd() { scrolled("21-wilayah-bawah", signedIn()) { result("region", "Ringkasan wilayah") } }
    /** Grafik di tengah layar setelah digulir perlahan, tanpa lemparan. */
    @Test fun regionChart() { show(signedIn()) { result("region", "Ringkasan wilayah") }; compose.onNodeWithTag("isi").performTouchInput { swipeUp(startY = height * 0.8f, endY = height * 0.3f, durationMillis = 2_000) }; save("45-wilayah-grafik") }
    @Test fun performance() { show(signedIn()) { openMenu(JSONObject().put("label", "Kinerja").put("read", "performance")); (current as ResultRoute).data = TestScreens.screen("region") }; save("44-kinerja-saringan") }

    @Test fun loginDark() { show(guest(), dark = true); save("22-masuk-gelap") }
    @Test fun homeDark() { show(signedIn(), dark = true); save("23-beranda-gelap") }
    @Test fun recordListDark() { show(signedIn(), dark = true) { records() }; save("24-daftar-gelap") }
    @Test fun recordDetailDark() { show(signedIn(), dark = true) { record() }; save("25-rincian-gelap") }
    @Test fun fieldDark() { show(signedIn(), dark = true, open = tab("command")); save("26-lapangan-gelap") }
    @Test fun requestDark() { show(applicant(), dark = true) { page("request") }; save("27-permintaan-gelap") }
    @Config(qualifiers = "w800dp-h1280dp-xhdpi")
    @Test fun tabletRecordList() { show(signedIn()) { records() }; save("28-tablet-daftar") }
    @Config(qualifiers = "w1280dp-h800dp-xhdpi")
    @Test fun tabletLandscapeHome() { show(signedIn()); save("29-tablet-lanskap-beranda") }
    @Config(qualifiers = "w360dp-h640dp-xhdpi", fontScale = 2f)
    @Test fun hugeTextHome() { show(signedIn()); save("30-huruf-besar-beranda") }

    private fun contract(name: String) = JSONObject(javaClass.getResource("/$name")!!.readText())
    private fun kawasan(model: AppModel, part: String, focus: String = "", dark: Boolean = false) {
        show(model, dark)
        val route = PageRoute(if (part == "staff") "/admin/kawasan/peta/" else KAWASAN_PATH, "Peta kawasan")
        compose.runOnIdle { model.showKawasan(route, KawasanData(contract("kawasan-screen.json").getJSONObject(part)), focus); model.push(route) }
    }
    private fun guest() = model().apply { acknowledgeUnofficial() }
    private fun loi(model: AppModel, step: Int, dark: Boolean = false) {
        show(model, dark)
        compose.runOnIdle {
            model.openForm(contract("loi-form.json").items("forms").first())
            val form = model.current as FormRoute
            form.values["project_name"] = "Pabrik panel surya (contoh)"; form.values["investment_value"] = "30000000000"
            form.step = step
        }
    }

    @Test fun kawasanMap() { kawasan(guest(), "public"); save("31-peta-kawasan") }
    @Test fun kawasanLot() { kawasan(guest(), "public", "CONTOH-RMP-10"); save("32-peta-lot") }
    @Test fun kawasanStaffDark() { kawasan(signedIn(), "staff", "CONTOH-RMP-06", dark = true); save("33-peta-petugas-gelap") }
    @Test fun kawasanPicking() {
        val model = guest(); kawasan(model, "public", "CONTOH-RMP-10")
        compose.runOnIdle { val view = (model.current as PageRoute).view; view.startPicking(); view.togglePicked("CONTOH-RMP-09") }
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
