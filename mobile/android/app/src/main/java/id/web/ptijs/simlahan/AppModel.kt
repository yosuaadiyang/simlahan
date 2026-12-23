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
    /** Peta kawasan (halaman dengan `screen` = kawasan-map) dan pilihan tampilannya. */
    var kawasan by mutableStateOf<KawasanData?>(null)
    var kawasanView by mutableStateOf(KawasanViewState("")); private set
    /** Langkah yang sedang diisi pada formulir bertahap (mis. LoI). */
    var formStep by mutableIntStateOf(0)
    /** Formulir yang langsung dibuka tanpa halaman pengantar; tombol kembali menuju halaman sebelumnya. */
    private var formDirect = false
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
        workflowPage = JSONObject(); workflowForm = JSONObject(); workflowHistory.clear(); submittedPages.clear()
        kawasan = null; kawasanView = KawasanViewState("")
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
    fun refreshWorkflow() = task { workflowNow(currentTarget()) }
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
            "workflow_form" -> if (hasSteps && isEdited()) confirmLeave = true else workflowBack()
            "workflow", "kawasan" -> workflowBack()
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

    /** Halaman hasil kiriman tanpa alamat sendiri: nomor dan PIN pelacakan hanya diberikan server sekali. */
    private val submittedPages = mutableMapOf<String, JSONObject>()

    /** Buka satu halaman layanan. Mengembalikan false bila hasilnya berkas unduhan (layar tidak berpindah). */
    private suspend fun workflowNow(target: String, method: String = "GET", data: JSONObject? = null, files: Map<String, File> = emptyMap()): Boolean {
        submittedPages[target]?.let { workflowTarget = target; workflowPage = it; screen = "workflow"; return true }
        var current = target
        var result = api.call("workflow/?path=${URLEncoder.encode(current, "UTF-8")}", method, data, files, authenticated = api.hasSession)
        var remaining = 6
        var submitted = method == "POST"
        while (result.has("redirect") && remaining-- > 0) {
            submitted = false
            current = result.getString("redirect")
            result = api.call("workflow/?path=${URLEncoder.encode(current, "UTF-8")}", authenticated = api.hasSession)
        }
        if (result.has("download")) { downloaded = api.download(result.getString("download")); return false }
        val map = result.optJSONObject("screen")?.takeIf { it.text("name") == "kawasan-map" }
        val content = map?.let { kawasanNow(it.text("data")) }
        workflowTarget = current; workflowPage = result
        val guided = result.items("forms").singleOrNull { it.items("steps").isNotEmpty() }
        when {
            content != null -> showKawasan(content, current, map.text("focus"))
            guided != null -> showForm(guided, direct = true, rejected = method == "POST" && guided.optBoolean("has_errors"))
            else -> {
                if (method == "POST" && hasSteps) removeWorkflowDraft()
                if (submitted) { workflowTarget = "hasil:${submittedPages.size}"; submittedPages[workflowTarget] = result }
                screen = "workflow"
            }
        }
        return true
    }
    /** Isi layar peta; tanpa lot (atau server lama) halaman ringkasnya yang tampil. */
    private suspend fun kawasanNow(path: String): KawasanData? = try {
        api.call("workflow/?path=${URLEncoder.encode(path, "UTF-8")}", authenticated = api.hasSession).optJSONObject("data")?.let(::KawasanData)?.takeIf { it.lots.isNotEmpty() }
    } catch (_: ApiException) { null }
    fun showKawasan(content: KawasanData, target: String, focus: String) {
        val base = target.substringBefore('?')
        if (kawasanView.base != base) kawasanView = KawasanViewState(base)
        kawasanView.open(content, focus)
        kawasan = content; screen = "kawasan"
    }
    /** Alamat halaman yang sedang tampil; di peta termasuk lot yang dipilih supaya kembali ke lot yang sama. */
    private fun currentTarget() = kawasanView.selected?.takeIf { screen == "kawasan" }?.let { "${kawasanView.base}?lot=${URLEncoder.encode(it, "UTF-8")}" } ?: workflowTarget
    fun openWorkflow(target: String) = task {
        val previous = if (screen == "workflow" || screen == "kawasan") currentTarget() else null
        if (workflowNow(target)) { if (previous == null) { workflowHistory.clear(); submittedPages.clear() } else workflowHistory.add(previous) }
    }
    fun workflowBack() {
        if (busy) return
        if (screen == "workflow_form" && !formDirect) { screen = if (workflowForm.optBoolean("native_command")) "command" else "workflow"; return }
        if (workflowHistory.isEmpty()) { screen = if (api.hasSession) "home" else "login"; return }
        val previous = workflowHistory.last()
        task { workflowNow(previous); workflowHistory.removeAt(workflowHistory.lastIndex) }
    }
    fun openWorkflowForm(form: JSONObject) { if (!busy) showForm(form, direct = false, rejected = false) }
    private fun showForm(form: JSONObject, direct: Boolean, rejected: Boolean) {
        workflowForm = form; fields = form.items("fields"); formDirect = direct
        if (rejected) {
            // Isian dan lampiran di perangkat tetap dipakai; server hanya menandai yang keliru.
            formStep = steps.indexOfFirst { step -> stepFields(step).any { hasErrors(it) } }.coerceAtLeast(0)
            error = form.optJSONArray("messages")?.optString(0).orEmpty().substringBefore(" Berkas yang tadi").ifBlank { "Periksa isian yang ditandai." }
        } else {
            values.clear(); attachments.clear(); formStep = 0
            fields.forEach { values[it.getString("name")] = it.text("value") }
            if (hasSteps) loadWorkflowDraft()
        }
        screen = "workflow_form"
    }

    // ------------------------------------------------------------ Formulir bertahap
    val steps get() = workflowForm.items("steps")
    val hasSteps get() = steps.isNotEmpty()
    /** Isian satu langkah menurut urutan halaman; isian di luar langkah mana pun ikut langkah terakhir. */
    fun stepFields(step: JSONObject): List<JSONObject> {
        val names = stepNames(step)
        val last = step.text("title") == steps.last().text("title")
        val others = if (last) steps.flatMap(::stepNames).toSet() else emptySet()
        return fields.filter { it.text("type") != "hidden" && (it.getString("name") in names || last && it.getString("name") !in others) }
    }
    private fun stepNames(step: JSONObject): List<String> = step.optJSONArray("fields")?.let { array -> (0 until array.length()).map { array.optString(it) } }.orEmpty()
    private fun hasErrors(field: JSONObject) = (field.optJSONArray("errors")?.length() ?: 0) > 0
    private fun isFilled(field: JSONObject): Boolean {
        val name = field.getString("name"); val value = values[name].orEmpty()
        return when (field.text("type")) {
            "file" -> attachments.keys.any { it.substringBefore('\u001f') == name }
            "boolean" -> value.equals("true", true) || value == "on"
            "multiple" -> value.isNotBlank() && value != "[]"
            else -> value.isNotBlank()
        }
    }
    /** Isian sebagai teks untuk ringkasan sebelum mengirim; sandi tidak pernah ditampilkan. */
    fun answer(field: JSONObject): String {
        val name = field.getString("name"); val value = values[name].orEmpty()
        val labels = field.items("choices").associate { it.text("value") to it.text("label") }
        return when (field.text("type")) {
            "password" -> ""
            "file" -> attachments.filterKeys { it.substringBefore('\u001f') == name }.values.joinToString(", ") { "Berkas ${it.extension.uppercase()} terlampir" }
            "boolean" -> if (isFilled(field)) "Ya" else "Tidak"
            "choice" -> if (value.isBlank()) "" else labels[value] ?: value
            "multiple" -> runCatching { JSONArray(value).let { array -> (0 until array.length()).joinToString("\n") { labels[array.optString(it)] ?: array.optString(it) } } }.getOrDefault("")
            "geometry" -> if (value.isBlank()) "" else "Sudah digambar di peta"
            "number" -> value.toBigDecimalOrNull()?.let { number -> "%,.${number.scale().coerceIn(0, 2)}f".format(SlLocaleId, number) } ?: value
            "date", "datetime" -> if (value.isBlank()) "" else summaryValue(value)
            else -> value
        }
    }
    private fun isEdited() = attachments.isNotEmpty() || fields.any { values[it.getString("name")].orEmpty() != it.text("value") }
    /** Tandai isian wajib yang kosong pada langkah ini; true bila boleh lanjut. */
    fun checkStep(index: Int = formStep): Boolean {
        val names = stepFields(steps[index]).map { it.getString("name") }.toSet()
        var complete = true
        fields = fields.map { field ->
            if (field.getString("name") !in names) return@map field
            val missing = field.optBoolean("required") && !isFilled(field)
            if (missing) complete = false
            if (missing || hasErrors(field)) field.copyObject().put("errors", if (missing) JSONArray().put("Isian ini wajib diisi.") else JSONArray()) else field
        }
        if (!complete) error = "Lengkapi isian yang ditandai."
        return complete
    }
    fun nextStep() { if (!busy && checkStep()) { error = ""; saveWorkflowDraft(); formStep = (formStep + 1).coerceAtMost(steps.lastIndex) } }
    fun openStep(index: Int) { if (!busy) { saveWorkflowDraft(); formStep = index.coerceIn(0, steps.lastIndex) } }
    fun submitSteps() {
        val missing = steps.indices.firstOrNull { !checkStep(it) }
        if (missing == null) { error = ""; submitWorkflow() } else formStep = missing
    }
    /** Tindakan samping formulir (unduh surat, buat peta area): formulir tetap terbuka. */
    fun runExtra(extra: JSONObject) = task {
        if (hasSteps) saveWorkflowDraft()
        val data = payload()
        extra.optJSONObject("submit")?.takeIf { it.text("name").isNotBlank() }?.let { data.put(it.text("name"), it.text("value")) }
        val result = api.call("workflow/?path=${URLEncoder.encode(extra.getString("path"), "UTF-8")}", extra.text("method", "POST"), data, authenticated = api.hasSession)
        check(result.text("download").isNotBlank()) { "Berkas belum dapat dibuat. Lengkapi isian lalu coba kembali." }
        val file = api.download(result.getString("download"))
        val target = extra.text("attach")
        if (target.isBlank()) downloaded = file
        else { attachments[target] = file; notice = "Berkas dibuat dan dilampirkan ke isian." }
    }
    private val draftKey get() = "draft:workflow:" + workflowForm.text("path").substringBefore('?')
    /** Isian LoI bisa tertunda berhari-hari menunggu tanda tangan, jadi draf disimpan tiap pindah langkah (tanpa sandi dan lampiran). */
    private fun saveWorkflowDraft() {
        val draft = JSONObject()
        fields.filter { it.text("type") !in setOf("password", "file", "hidden") }.forEach { draft.put(it.getString("name"), values[it.getString("name")].orEmpty()) }
        runCatching { store.put(draftKey, draft.toString()) }
    }
    private fun removeWorkflowDraft() { runCatching { store.remove(draftKey) } }
    private fun loadWorkflowDraft() {
        val draft = runCatching { store.get(draftKey)?.let(::JSONObject) }.getOrNull() ?: return
        // Lot yang baru dipilih di peta didahulukan daripada lot di draf.
        fields.forEach { field ->
            val name = field.getString("name")
            if (draft.has(name) && !(field.text("type") == "multiple" && values[name].orEmpty().length > 2)) values[name] = draft.text(name)
        }
        notice = "Draf sebelumnya dimuat."
    }
    /** Jawaban atas "Tinggalkan formulir?". */
    fun leaveForm(keep: Boolean) {
        confirmLeave = false
        if (screen != "workflow_form") { if (keep) saveDraft(back = true) else returnFromForm(); return }
        if (keep) saveWorkflowDraft() else removeWorkflowDraft()
        workflowBack()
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
