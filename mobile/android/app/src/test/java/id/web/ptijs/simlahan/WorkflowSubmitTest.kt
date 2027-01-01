package id.web.ptijs.simlahan

import android.app.Application
import android.os.Looper
import androidx.test.core.app.ApplicationProvider
import org.json.JSONArray
import org.json.JSONObject
import org.junit.After
import org.junit.Assert.*
import org.junit.Before
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import org.robolectric.Shadows.shadowOf
import org.robolectric.annotation.Config
import java.net.InetAddress
import java.net.ServerSocket
import java.net.URLDecoder
import kotlin.concurrent.thread

/** Kiriman formulir layanan ke server HTTP lokal: hasil, penolakan, dan tombol kembali. */
@RunWith(RobolectricTestRunner::class)
@Config(sdk = [35])
class WorkflowSubmitTest {
    private val socket = ServerSocket(0, 5, InetAddress.getByName("127.0.0.1"))
    /** Jawaban per "METODE alamat"; permintaan yang tidak dikenal dijawab 404. */
    private val answers = mutableMapOf<String, Pair<Int, JSONObject>>()
    private val requests = java.util.Collections.synchronizedList(mutableListOf<String>())

    @Before fun start() {
        FakeKeyStore.install()
        thread(isDaemon = true) {
            while (!socket.isClosed) runCatching {
                socket.accept().use { client ->
                    val input = client.getInputStream().bufferedReader(Charsets.ISO_8859_1)
                    val (method, url) = input.readLine().split(" ")
                    val headers = generateSequence { input.readLine().takeIf { it.isNotEmpty() } }.toList()
                    val length = headers.firstOrNull { it.startsWith("Content-Length:", true) }?.substringAfter(':')?.trim()?.toInt() ?: 0
                    repeat(length) { input.read() }
                    val key = "$method ${URLDecoder.decode(url.substringAfter("path="), "UTF-8")}"
                    requests.add(key)
                    val (status, body) = answers[key] ?: (404 to JSONObject())
                    val bytes = body.toString().toByteArray()
                    client.getOutputStream().apply {
                        write("HTTP/1.1 $status X\r\nContent-Type: application/json\r\nContent-Length: ${bytes.size}\r\nConnection: close\r\n\r\n".toByteArray()); write(bytes); flush()
                    }
                }
            }
        }
    }
    @After fun stop() = socket.close()

    private fun model() = AppModel(ApplicationProvider.getApplicationContext<Application>()).apply { api.server = "http://127.0.0.1:${socket.localPort}" }
    private fun settle(model: AppModel) {
        val limit = System.currentTimeMillis() + 10_000
        do { shadowOf(Looper.getMainLooper()).idle(); Thread.sleep(5) } while ((model.busy || model.current.loading) && System.currentTimeMillis() < limit)
        assertFalse("Permintaan tidak selesai", model.busy || model.current.loading)
    }
    /** Seperti layar yang baru tampil: isinya diambil bila belum ada atau sudah usang. */
    private fun open(model: AppModel, path: String) { model.openPage(path); arrive(model) }
    private fun arrive(model: AppModel) { model.appear(model.current); settle(model) }
    private val AppModel.title get() = (current as PageRoute).title
    private fun send(model: AppModel) { val route = model.current as PageRoute; model.openForm(route.form(0)!!, route); model.submit(model.sheet ?: model.current as FormRoute); settle(model); arrive(model) }
    private fun page(title: String, vararg forms: JSONObject) = JSONObject().put("title", title).put("paragraphs", JSONArray(listOf(title))).put("forms", JSONArray(forms.toList()))
    private fun form(path: String) = JSONObject().put("title", "Kirim").put("path", path).put("method", "POST").put("fields", JSONArray().put(JSONObject().put("name", "nomor").put("type", "text").put("value", "")))

    @Test fun submittedPageSurvivesRefreshAndBack() {
        answers["GET /portal/a/"] = 200 to page("Formulir", form("/portal/a/"))
        answers["POST /portal/a/"] = 200 to page("PIN pelacakan 123456")
        answers["GET /portal/lacak/"] = 200 to page("Lacak", form("/portal/lacak/"))
        answers["POST /portal/lacak/"] = 200 to page("Sedang ditinjau")
        val model = model()
        open(model, "/portal/a/"); send(model)
        assertEquals("PIN pelacakan 123456", model.title)
        // Server hanya memberikan PIN sekali: tarik untuk memuat ulang dan tombol kembali tidak boleh menghapusnya.
        model.refresh(model.current); settle(model)
        assertEquals("PIN pelacakan 123456", model.title)
        open(model, "/portal/lacak/"); send(model)
        assertEquals("Sedang ditinjau", model.title)
        while (model.title != "PIN pelacakan 123456") { model.goBack(); arrive(model) }
        assertEquals(1, requests.count { it == "GET /portal/a/" })
    }

    @Test fun redirectedSubmissionReloadsFromTheServer() {
        answers["GET /portal/a/"] = 200 to page("Formulir", form("/portal/a/"))
        answers["POST /portal/a/"] = 200 to JSONObject().put("redirect", "/portal/investasi/INV-1/")
        answers["GET /portal/investasi/INV-1/"] = 200 to page("Permintaan INV-1")
        val model = model()
        open(model, "/portal/a/"); send(model)
        assertEquals("Permintaan INV-1", model.title)
        val before = requests.count { it == "GET /portal/investasi/INV-1/" }
        model.refresh(model.current); settle(model)
        assertEquals("Permintaan INV-1", model.title)
        assertEquals(before + 1, requests.count { it == "GET /portal/investasi/INV-1/" })
    }

    @Test fun refusedSubmissionExplainsWhyAndKeepsTheForm() {
        val refusal = "Permintaan dari perangkat Anda dibatasi sementara. Coba lagi beberapa menit lagi."
        answers["GET /portal/investasi/ajukan/"] = 200 to TestScreens.contract("loi-form.json")
        answers["POST /portal/investasi/ajukan/?lahan=CONTOH-RMP-10"] = 429 to page(refusal)
        val model = model()
        open(model, "/portal/investasi/ajukan/")
        val form = model.current as FormRoute
        form.fields.filter { it.optBoolean("required") && form.values[it.getString("name")].isNullOrBlank() }.forEach { form.values[it.getString("name")] = "Contoh" }
        form.values["project_name"] = "Pabrik panel"; form.values["agree"] = "true"
        model.submit(form); settle(model)
        assertEquals(refusal, model.error)
        assertSame(form, model.current)
        assertEquals("Pabrik panel", form.values["project_name"])
    }

    /** Laporan tanpa jaringan masuk antrean, lalu terkirim dari antrean. */
    @Test fun offlineReportWaitsInTheOutbox() {
        answers["POST /komando/api/kegiatan/"] = 200 to JSONObject().put("detail", "Tersimpan.")
        val model = model(); val address = model.api.server
        model.api.server = "http://127.0.0.1:1"
        model.openCommandForm(JSONObject("""{"title":"Laporan kegiatan","path":"/komando/api/kegiatan/","method":"POST","offline_safe":true,"fields":[{"name":"client_id","type":"hidden","value":""},{"name":"judul","label":"Judul","type":"text","value":"Komsos"}]}"""))
        model.submit(model.sheet ?: model.current as FormRoute); settle(model)
        assertEquals(1, model.outboxCount); assertNull(model.sheet)
        model.api.server = address
        model.sendOutbox(); settle(model)
        assertEquals(0, model.outboxCount)
        assertEquals(1, requests.count { it == "POST /komando/api/kegiatan/" })
    }
}
