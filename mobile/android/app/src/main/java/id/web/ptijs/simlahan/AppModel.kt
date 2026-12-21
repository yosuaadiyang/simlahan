package id.web.ptijs.simlahan

import android.app.Application
import androidx.compose.runtime.*
import androidx.lifecycle.AndroidViewModel
import androidx.lifecycle.viewModelScope
import kotlinx.coroutines.launch
import org.json.JSONArray
import org.json.JSONObject
import java.io.File
import java.net.URLEncoder

const val UNOFFICIAL_ACK_KEY = "unofficial_ack_v1"

class AppModel(application: Application) : AndroidViewModel(application) {
    val store = SecureStore(application)
    val api = ApiClient(application, store)
    private var screenState by mutableStateOf(if (api.hasSession) "home" else "login")
    /** Tab yang ditandai di bilah bawah. Layar turunan (data, formulir, komando) tetap menandai tab asalnya, sama dengan iOS. */
    var tab by mutableStateOf("home"); private set
    var screen: String
        get() = screenState
        set(value) { screenState = value; if (MainTabs.any { it.route == value }) tab = value }
    var busy by mutableStateOf(false)
    var error by mutableStateOf("")
    var notice by mutableStateOf("")
    var catalog by mutableStateOf(JSONObject())
    var resources by mutableStateOf(emptyList<NativeResource>())
    var selected by mutableStateOf<NativeResource?>(null)
    var records by mutableStateOf(JSONObject())
    var query by mutableStateOf("")
    var page by mutableIntStateOf(1)
    var schema by mutableStateOf(JSONObject())
    var recordId by mutableStateOf<String?>(null)
    var actionName by mutableStateOf<String?>(null)
    private var formReturnScreen = "records"
    var downloaded by mutableStateOf<File?>(null)
    var panoramaFile by mutableStateOf<File?>(null)
    var panoramaTitle by mutableStateOf("")
    var otpToken by mutableStateOf("")
    var workflowPage by mutableStateOf(JSONObject())
    var workflowTarget by mutableStateOf("/portal/")
    var workflowForm by mutableStateOf(JSONObject())
    val workflowHistory = mutableStateListOf<String>()
    var commandConfig by mutableStateOf(JSONObject())
    var commandResult by mutableStateOf(JSONObject())
    var commandKind by mutableStateOf("")
    private val noticePreferences = application.getSharedPreferences("simlahan-notice", android.content.Context.MODE_PRIVATE)
    /** Dialog penyangkalan tampil otomatis sampai pengguna menekan "Saya mengerti". */
    var showUnofficialDialog by mutableStateOf(!noticePreferences.getBoolean(UNOFFICIAL_ACK_KEY, false))
    fun acknowledgeUnofficial() {
        noticePreferences.edit().putBoolean(UNOFFICIAL_ACK_KEY, true).apply()
        showUnofficialDialog = false
    }
    private var positionJob: kotlinx.coroutines.Job? = null
    private var commandFiles: Map<String, File> = emptyMap()
    var commandTitle by mutableStateOf("")
    var chatMessages by mutableStateOf(emptyList<JSONObject>())
    var commandNetwork by mutableStateOf("")
    var outboxCount by mutableIntStateOf(store.get("outbox")?.let { JSONArray(it).length() } ?: 0)
    val values = mutableStateMapOf<String, String>()
    val attachments = mutableStateMapOf<String, File>()
    val inlines = mutableStateListOf<JSONObject>()
    var fields by mutableStateOf(emptyList<JSONObject>())
    val formPath get() = "resources/${selected!!.key}/${recordId ?: "new"}/" + (actionName?.let { "actions/$it/" } ?: "")
    init { if (api.hasSession) loadCatalog() }

    fun task(action: suspend () -> Unit) {
        if (busy) return
        viewModelScope.launch {
            busy = true; error = ""; notice = ""
            try { action() }
            catch (e: ApiException) {
                error = e.message ?: "Permintaan gagal."
                if (e.status == 401 && !api.hasSession) { screen = "login"; clearPrivateViews() }
                if (e.status == 400 && e.payload.has("fields")) {
                    schema = schema.copyObject().apply { e.payload.keys().forEach { key -> put(key, e.payload.get(key)) } }; fields = e.payload.items("fields")
                    error = "Periksa isian yang ditandai."
                }
            }
            catch (_: java.io.IOException) { error = "Koneksi terputus. Periksa jaringan lalu coba kembali. Isian belum dikirim ulang otomatis." }
            catch (e: Exception) { error = e.message ?: "Terjadi kendala. Silakan coba kembali." }
            finally { busy = false }
        }
    }

    private fun clearPrivateViews() {
        catalog = JSONObject(); resources = emptyList(); records = JSONObject(); schema = JSONObject()
        commandConfig = JSONObject(); commandResult = JSONObject(); commandFiles = emptyMap(); chatMessages = emptyList(); commandNetwork = ""
        workflowPage = JSONObject(); workflowForm = JSONObject(); workflowHistory.clear()
        values.clear(); attachments.clear(); fields = emptyList(); inlines.clear(); selected = null; downloaded = null; outboxCount = 0
        panoramaFile = null; panoramaTitle = ""
    }
    private suspend fun catalogNow() {
        catalog = api.call("catalog/")
        resources = catalog.items("resources").map(NativeResource::from)
        store.put("catalog", catalog.toString())
        outboxCount = JSONArray(store.get("outbox") ?: "[]").length()
    }
    fun loadCatalog() = task {
        store.get("catalog")?.let { cached -> catalog = JSONObject(cached); resources = catalog.items("resources").map(NativeResource::from) }
        catalogNow(); screen = "home"
    }
    fun login(username: String, password: String, code: String) = task {
        val json = if (otpToken.isNotBlank()) api.call("auth/otp/", "POST", JSONObject().put("otp_token", otpToken).put("code", code), authenticated = false)
        else api.call("auth/login/", "POST", JSONObject().put("username", username).put("password", password), authenticated = false)
        if (json.optBoolean("otp_required")) { otpToken = json.getString("otp_token"); notice = "Kode OTP dikirim ke ${json.text("email")}." }
        else { api.rememberTokens(json); clearPrivateViews(); otpToken = ""; catalogNow(); screen = "home" }
    }
    private suspend fun panoramaNow(path: String, title: String) {
        val response = api.call("workflow/?path=" + URLEncoder.encode(path, "UTF-8"))
        check(response.text("download").isNotBlank()) { "Foto belum tersedia. Buka kembali galeri." }
        val file = api.download(response.text("download"))
        panoramaTitle = title; panoramaFile = file
    }
    fun openPanorama(path: String, title: String) = task { panoramaNow(path, title) }
    fun changeServer(address: String) = task {
        val normalized = ServerAddress.normalize(address, BuildConfig.DEBUG)
        if (api.server != normalized) { api.server = normalized; clearPrivateViews(); otpToken = ""; screen = "login" }
        notice = "Alamat server disimpan."
    }
    /** Muat ulang menu tanpa berpindah layar (tarik untuk memuat ulang). */
    fun refreshCatalog() = task { catalogNow() }
    /** Halaman berikutnya ditambahkan ke daftar (gulir tanpa batas). */
    var loadingMore by mutableStateOf(false); private set
    fun loadMore() {
        val resource = selected ?: return
        if (busy || loadingMore || !records.optBoolean("has_next")) return
        val text = query; val next = page + 1
        viewModelScope.launch {
            loadingMore = true
            try {
                val result = api.call("resources/${resource.key}/?q=${URLEncoder.encode(text, "UTF-8")}&page=$next")
                if (selected?.key == resource.key && query == text) {
                    records = result.copyObject().put("results", JSONArray(records.items("results") + result.items("results"))); page = next
                }
            } catch (_: java.io.IOException) { error = "Koneksi terputus. Tarik ke bawah untuk memuat ulang." }
            catch (e: Exception) { error = e.message ?: "Data berikutnya belum dapat dimuat." }
            finally { loadingMore = false }
        }
    }
    fun refreshWorkflow() = task { workflowNow(workflowTarget) }
    fun open(resource: NativeResource) { if (busy) return; selected = resource; query = ""; page = 1; records = JSONObject(); screen = "records"; search("", 1) }
    fun search(text: String, nextPage: Int = 1) = task {
        query = text; page = nextPage
        records = api.call("resources/${selected!!.key}/?q=${URLEncoder.encode(text, "UTF-8")}&page=$nextPage")
    }
    fun edit(id: String?) = task {
        if (screen != "form") formReturnScreen = if (screen == "command_result") "command_result" else "records"
        actionName = null
        recordId = id
        schema = api.call(formPath)
        fields = schema.items("fields"); values.clear(); attachments.clear(); inlines.clear(); inlines.addAll(schema.items("inlines"))
        fields.forEach { values[it.getString("name")] = it.text("value") }
        store.get("draft:$formPath")?.let { saved ->
            val draft = JSONObject(saved)
            draft.keys().forEach { key -> if (values.containsKey(key)) values[key] = draft.text(key) }
            notice = "Draf perangkat dimuat. Periksa kembali sebelum menyimpan."
        }
        screen = "form"
    }
    fun openAction(name: String) = task {
        actionName = name
        schema = api.call(formPath); fields = schema.items("fields"); values.clear(); attachments.clear(); inlines.clear()
        fields.forEach { values[it.getString("name")] = it.text("value") }
    }
    fun openDownload(entry: JSONObject) = task {
        if (entry.text("path").contains("/foto-360/")) {
            panoramaNow(entry.getString("path"), schema.text("title", "Foto 360°"))
        } else if (entry.text("transport") == "rpc") {
            val result = api.call("rpc/?path=${URLEncoder.encode(entry.getString("path"), "UTF-8")}")
            downloaded = api.download(result.getString("download"))
        } else workflowNow(entry.getString("path"))
    }
    fun addInline(section: JSONObject) {
        val prefix = section.getString("prefix")
        val key = "$prefix-TOTAL_FORMS"
        val count = values[key]?.toIntOrNull() ?: 0
        if (count >= section.optInt("max_num", 1000)) return
        val extra = section.items("template").map { template -> template.copyObject().apply { put("name", getString("name").replace("__prefix__", count.toString())) } }
        extra.forEach { values[it.getString("name")] = it.text("value") }
        values[key] = (count + 1).toString(); fields = fields + extra
    }
    fun saveDraft(back: Boolean = false) = task {
        val draft = JSONObject()
        fields.filter { it.text("type") != "password" && it.text("type") != "file" }.forEach { draft.put(it.getString("name"), values[it.getString("name")].orEmpty()) }
        store.put("draft:$formPath", draft.toString()); notice = "Draf tersimpan terenkripsi pada perangkat."
        if (back) screen = formReturnScreen
    }
    fun returnFromForm() { if (!busy) screen = formReturnScreen }
    /** Konfirmasi meninggalkan formulir (simpan draf atau buang). */
    var confirmLeave by mutableStateOf(false)
    /** Tombol kembali sistem dan panah kembali di bilah aplikasi. */
    fun goBack() {
        if (busy) return
        when (screen) {
            "workflow", "workflow_form" -> workflowBack()
            "form" -> if (schema.optBoolean("can_save")) confirmLeave = true else returnFromForm()
            "command_result", "command_chat" -> screen = "command"
            "records", "command" -> screen = if (api.hasSession) tab else "login"
            else -> screen = if (api.hasSession) "home" else "login"
        }
    }
    private fun payload(): JSONObject = NativePayload.build(fields, values)
    fun save() = task {
        val result = api.call(formPath, "POST", payload(), attachments.toMap())
        if (result.optBoolean("requires_input")) {
            schema = result; fields = result.items("fields"); values.clear(); attachments.clear()
            fields.forEach { values[it.getString("name")] = it.text("value") }
            return@task
        }
        if (result.has("download")) downloaded = api.download(result.getString("download"))
        store.remove("draft:$formPath"); notice = result.text("detail", "Data berhasil disimpan.")
        records = api.call("resources/${selected!!.key}/?page=1"); page = 1; query = ""; screen = "records"
    }
    fun delete() = task {
        api.call(formPath, "DELETE"); store.remove("draft:$formPath")
        records = api.call("resources/${selected!!.key}/"); page = 1; screen = "records"; notice = "Data berhasil dihapus."
    }
    fun logout() = task {
        outboxItems().forEach { File(getApplication<Application>().filesDir, "outbox/${it.text("id")}").deleteRecursively() }
        try { api.logout() } finally { clearPrivateViews(); screen = "login" }
    }
    fun deleteAccount(password: String, reason: String) = task {
        api.call("auth/hapus-akun/", "POST", JSONObject().put("password", password).put("reason", reason))
        outboxItems().forEach { File(getApplication<Application>().filesDir, "outbox/${it.text("id")}").deleteRecursively() }
        api.forgetSession(); clearPrivateViews(); otpToken = ""; screen = "login"
        notice = "Permintaan hapus akun diterima. Akun sudah dikunci dan akan dihapus petugas."
    }
    fun password(old: String, new: String) = task {
        val json = api.call("auth/password/", "POST", JSONObject().put("old_password", old).put("new_password", new))
        api.rememberTokens(json); notice = "Kata sandi diperbarui. Sesi lama telah dicabut."
    }

    private suspend fun workflowNow(target: String, method: String = "GET", data: JSONObject? = null, files: Map<String, File> = emptyMap()) {
        var current = target
        var result = api.call("workflow/?path=${URLEncoder.encode(current, "UTF-8")}", method, data, files, authenticated = api.hasSession)
        var remaining = 6
        while (result.has("redirect") && remaining-- > 0) {
            current = result.getString("redirect")
            result = api.call("workflow/?path=${URLEncoder.encode(current, "UTF-8")}", authenticated = api.hasSession)
        }
        if (result.has("download")) { downloaded = api.download(result.getString("download")); return }
        workflowTarget = current; workflowPage = result; screen = "workflow"
    }
    fun openWorkflow(target: String) = task {
        if (screen == "workflow") workflowHistory.add(workflowTarget) else workflowHistory.clear()
        workflowNow(target)
    }
    fun workflowBack() {
        if (busy) return
        if (screen == "workflow_form") { screen = if (workflowForm.optBoolean("native_command")) "command" else "workflow"; return }
        if (workflowHistory.isEmpty()) { screen = if (api.hasSession) "home" else "login"; return }
        val previous = workflowHistory.removeAt(workflowHistory.lastIndex)
        task { workflowNow(previous) }
    }
    fun openWorkflowForm(form: JSONObject) {
        if (busy) return
        workflowForm = form; fields = form.items("fields"); values.clear(); attachments.clear()
        fields.forEach { values[it.getString("name")] = it.text("value") }
        screen = "workflow_form"
    }
    fun submitWorkflow() = task {
        val data = payload()
        val button = workflowForm.optJSONObject("submit")
        if (button != null && button.text("name").isNotBlank()) data.put(button.text("name"), button.text("value"))
        var target = workflowForm.getString("path")
        val method = workflowForm.text("method", "POST")
        if (method == "GET") {
            val uri = android.net.Uri.parse(target).buildUpon()
            data.keys().forEach { key ->
                val value = data.opt(key)
                if (value is JSONArray) for (index in 0 until value.length()) uri.appendQueryParameter(key, value.optString(index))
                else uri.appendQueryParameter(key, data.text(key))
            }
            target = uri.build().toString()
        }
        if (workflowForm.optBoolean("native_command")) {
            val visibleNames = fields.filter { NativePayload.visible(it, values) }.map { it.text("name") }.toSet()
            val files = attachments.filterKeys { it.substringBefore('\u001f') in visibleNames }
            try {
                val parsed = android.net.Uri.parse(target)
                val route = "rpc/?path=${URLEncoder.encode(parsed.path.orEmpty(), "UTF-8")}" + parsed.encodedQuery?.let { "&$it" }.orEmpty()
                commandFiles = files.toMap()
                commandResult = api.call(route, method, if (method == "POST") data else null, if (method == "POST") files else emptyMap())
                if (commandResult.has("download")) { downloaded = api.download(commandResult.getString("download")); return@task }
                commandTitle = workflowForm.text("title"); commandKind = ""; screen = "command_result"; notice = "Permintaan berhasil diterima server."
            } catch (e: java.io.IOException) {
                if (!workflowForm.optBoolean("offline_safe")) throw e
                val id = data.text("client_id").ifBlank { java.util.UUID.randomUUID().toString() }
                val folder = File(getApplication<Application>().filesDir, "outbox/$id").apply { mkdirs() }
                val savedFiles = JSONObject()
                files.forEach { (key, source) -> val copy = File(folder, source.name); source.copyTo(copy, overwrite = true); savedFiles.put(key, copy.absolutePath) }
                val queue = JSONArray(JSONArray(store.get("outbox") ?: "[]").objects().filter { it.text("id") != id })
                queue.put(JSONObject().put("id", id).put("path", target).put("data", data).put("files", savedFiles).put("title", workflowForm.text("title")))
                store.put("outbox", queue.toString()); outboxCount = queue.length(); screen = "command"
                notice = if (workflowForm.optBoolean("emergency")) "SOS BELUM terkirim. Periksa jaringan atau hubungi koordinator langsung. SOS disimpan dalam antrean perangkat." else "Laporan belum terkirim. Draf disimpan dalam antrean perangkat; kirim saat jaringan kembali tersedia."
            }
        } else workflowNow(target, method, if (method == "POST") data else null, attachments.toMap())
    }
    fun openCommand() = task {
        store.get("command")?.let { commandConfig = JSONObject(it) }
        try { commandConfig = api.call("command/"); store.put("command", commandConfig.toString()) }
        catch (e: java.io.IOException) { if (commandConfig.length() == 0) throw e; notice = "Mode luring. Laporan disimpan di antrean perangkat sampai Anda mengirimkannya." }
        screen = "command"
    }
    fun openCommandForm(form: JSONObject) {
        if (busy) return
        val copy = form.copyObject().put("native_command", true)
        copy.items("fields").forEach { field ->
            if (field.text("name") == "client_id") field.put("value", java.util.UUID.randomUUID().toString())
            if (field.text("name") == "waktu") field.put("value", java.time.OffsetDateTime.now().toString())
        }
        val previousFiles = if (form.optBoolean("reuse_files")) commandFiles else emptyMap()
        openWorkflowForm(copy)
        attachments.putAll(previousFiles)
    }
    fun openCommandRead(entry: JSONObject) = task {
        val parsed = android.net.Uri.parse(entry.getString("path"))
        commandResult = api.call("rpc/?path=${URLEncoder.encode(parsed.path.orEmpty(), "UTF-8")}" + parsed.encodedQuery?.let { "&$it" }.orEmpty())
        if (commandResult.has("download")) { downloaded = api.download(commandResult.getString("download")); return@task }
        commandTitle = entry.text("label"); commandKind = entry.text("key"); screen = "command_result"
    }
    fun openCommandChat() { if (busy) return; screen = "command_chat" }
    suspend fun pollChat(channel: String) {
        try {
            val path = commandConfig.getJSONObject("urls").getString("chat")
            val result = api.call("rpc/?path=${URLEncoder.encode(path, "UTF-8")}&kanal=${URLEncoder.encode(channel, "UTF-8")}")
            chatMessages = result.items("results"); commandNetwork = ""
        } catch (_: Exception) { commandNetwork = "Pesan belum diperbarui. Memeriksa koneksi…" }
    }
    fun sendChat(text: String, channel: String, sent: () -> Unit) = task {
        val path = commandConfig.getJSONObject("urls").getString("chat")
        api.call("rpc/?path=${URLEncoder.encode(path, "UTF-8")}", "POST", JSONObject().put("pesan", text).put("kanal", channel))
        sent(); pollChat(channel)
    }
    fun sharePosition(lat: Double, lng: Double, accuracy: Double) {
        val owner = store.owner()
        val path = commandConfig.optJSONObject("urls")?.text("position").orEmpty()
        if (path.isBlank()) return
        val previous = positionJob
        positionJob = viewModelScope.launch {
            previous?.join()
            if (store.owner() != owner || !api.hasSession) return@launch
            try {
                api.call("rpc/?path=${URLEncoder.encode(path, "UTF-8")}", "POST", JSONObject().put("lat", lat).put("lng", lng).put("accuracy", accuracy))
            } catch (_: Exception) { if (store.owner() == owner) commandNetwork = "Posisi belum terkirim. Periksa jaringan." }
        }
    }
    fun stopSharing() {
        val owner = store.owner()
        val path = commandConfig.optJSONObject("urls")?.text("position").orEmpty()
        if (path.isBlank()) return
        val previous = positionJob
        positionJob = viewModelScope.launch {
            previous?.join()
            if (store.owner() != owner || !api.hasSession) return@launch
            try { api.call("rpc/?path=${URLEncoder.encode(path, "UTF-8")}", "POST", JSONObject().put("stop", "1")) }
            catch (_: Exception) { /* The server also expires inactive positions. */ }
        }
    }
    fun outboxItems(): List<JSONObject> = JSONArray(store.get("outbox") ?: "[]").objects()
    fun discardOutbox(id: String) = task {
        val queue = outboxItems().filter { it.text("id") != id }
        store.put("outbox", JSONArray(queue).toString()); outboxCount = queue.size
        File(getApplication<Application>().filesDir, "outbox/$id").deleteRecursively()
        notice = "Laporan dihapus dari antrean perangkat."
    }
    fun sendOutbox(id: String? = null) = task {
        val queue = JSONArray(store.get("outbox") ?: "[]")
        while (queue.length() > 0) {
            val index = if (id == null) 0 else (0 until queue.length()).firstOrNull { queue.getJSONObject(it).text("id") == id } ?: break
            val item = queue.getJSONObject(index)
            val files = item.getJSONObject("files").let { json -> json.keys().asSequence().associateWith { File(json.getString(it)) } }
            require(files.values.all { it.isFile }) { "Lampiran antrean tidak tersedia. Hapus item yang rusak lalu isi ulang laporan." }
            api.call("rpc/?path=${URLEncoder.encode(item.getString("path"), "UTF-8")}", "POST", item.getJSONObject("data"), files)
            queue.remove(index); store.put("outbox", queue.toString()); outboxCount = queue.length()
            File(getApplication<Application>().filesDir, "outbox/${item.getString("id")}").deleteRecursively()
            if (id != null) break
        }
        notice = if (outboxCount == 0) "Seluruh antrean berhasil diterima server." else "Laporan diterima server. $outboxCount laporan masih dalam antrean."
    }
}
