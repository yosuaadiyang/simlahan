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
        do { shadowOf(Looper.getMainLooper()).idle(); Thread.sleep(5) } while (model.busy && System.currentTimeMillis() < limit)
        assertFalse("Permintaan tidak selesai", model.busy)
    }
    private fun page(title: String, vararg forms: JSONObject) = JSONObject().put("title", title).put("paragraphs", JSONArray(listOf(title))).put("forms", JSONArray(forms.toList()))
    private fun form(path: String) = JSONObject().put("title", "Kirim").put("path", path).put("method", "POST").put("fields", JSONArray().put(JSONObject().put("name", "nomor").put("type", "text").put("value", "")))

    @Test fun submittedPageSurvivesRefreshAndBack() {
        answers["GET /portal/a/"] = 200 to page("Formulir", form("/portal/a/"))
        answers["POST /portal/a/"] = 200 to page("PIN pelacakan 123456")
        answers["GET /portal/lacak/"] = 200 to page("Lacak", form("/portal/lacak/"))
        answers["POST /portal/lacak/"] = 200 to page("Sedang ditinjau")
        val model = model()
        model.openWorkflow("/portal/a/"); settle(model)
        model.openWorkflowForm(model.workflowPage.items("forms").first()); model.submitWorkflow(); settle(model)
        assertEquals("PIN pelacakan 123456", model.workflowPage.text("title"))
        // Server hanya memberikan PIN sekali: tarik untuk memuat ulang dan tombol kembali tidak boleh menghapusnya.
        model.refreshWorkflow(); settle(model)
        assertEquals("PIN pelacakan 123456", model.workflowPage.text("title"))
        model.openWorkflow("/portal/lacak/"); settle(model)
        model.openWorkflowForm(model.workflowPage.items("forms").first()); model.submitWorkflow(); settle(model)
        assertEquals("Sedang ditinjau", model.workflowPage.text("title"))
        model.goBack(); settle(model)
        assertEquals("PIN pelacakan 123456", model.workflowPage.text("title"))
        assertEquals(1, requests.count { it == "GET /portal/a/" })
    }

    @Test fun redirectedSubmissionReloadsFromTheServer() {
        answers["GET /portal/a/"] = 200 to page("Formulir", form("/portal/a/"))
        answers["POST /portal/a/"] = 200 to JSONObject().put("redirect", "/portal/investasi/INV-1/")
        answers["GET /portal/investasi/INV-1/"] = 200 to page("Permintaan INV-1")
        val model = model()
        model.openWorkflow("/portal/a/"); settle(model)
        model.openWorkflowForm(model.workflowPage.items("forms").first()); model.submitWorkflow(); settle(model)
        model.refreshWorkflow(); settle(model)
        assertEquals("Permintaan INV-1", model.workflowPage.text("title"))
        assertEquals(2, requests.count { it == "GET /portal/investasi/INV-1/" })
    }

    @Test fun refusedSubmissionExplainsWhyAndKeepsTheForm() {
        val refusal = "Permintaan dari perangkat Anda dibatasi sementara. Coba lagi beberapa menit lagi."
        answers["GET /portal/investasi/ajukan/"] = 200 to JSONObject(javaClass.getResource("/loi-form.json")!!.readText())
        answers["POST /portal/investasi/ajukan/?lahan=CONTOH-RMP-10"] = 429 to page(refusal)
        val model = model()
        model.openWorkflow("/portal/investasi/ajukan/"); settle(model)
        assertEquals("workflow_form", model.screen)
        model.values["project_name"] = "Pabrik panel"
        model.submitWorkflow(); settle(model)
        assertEquals(refusal, model.error)
        assertEquals("workflow_form", model.screen)
        assertEquals("Pabrik panel", model.values["project_name"])
    }
}
