package id.web.ptijs.simlahan

import android.Manifest
import android.app.Application
import android.content.pm.PackageManager
import android.location.Location
import android.location.LocationListener
import android.location.LocationManager
import android.net.ConnectivityManager
import android.net.Network
import android.net.Uri
import android.os.Looper
import androidx.compose.runtime.*
import androidx.core.content.ContextCompat
import androidx.lifecycle.AndroidViewModel
import androidx.lifecycle.viewModelScope
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.Job
import kotlinx.coroutines.launch
import org.json.JSONArray
import org.json.JSONObject
import java.io.File
import java.io.IOException

const val UNOFFICIAL_ACK_KEY = "unofficial_ack_v1"
private const val OFFLINE = "Koneksi terputus. Periksa jaringan lalu coba kembali."

/** Keadaan aplikasi: sesi, tumpukan layar per tab, dan semua permintaan ke server. Padanan iOS: AppModel.swift. */
class AppModel(application: Application) : AndroidViewModel(application) {
    val store = SecureStore(application)
    val api = ApiClient(application, store)
    /** Kiriman sedang berjalan (simpan, kirim, hapus); pemuatan layar memakai Route.loading. */
    var busy by mutableStateOf(false)
    var error by mutableStateOf("")
    var notice by mutableStateOf("")
    var catalog by mutableStateOf(JSONObject())
    var resources by mutableStateOf(emptyList<NativeResource>())
    var downloaded by mutableStateOf<File?>(null)
    var panoramaFile by mutableStateOf<File?>(null)
    var panoramaTitle by mutableStateOf("")
    var otpToken by mutableStateOf("")
    private val preferences = application.getSharedPreferences("simlahan-notice", android.content.Context.MODE_PRIVATE)
    /** Dialog penyangkalan tampil otomatis sampai pengguna menekan "Saya mengerti". */
    var showUnofficialDialog by mutableStateOf(!preferences.getBoolean(UNOFFICIAL_ACK_KEY, false))
    fun acknowledgeUnofficial() {
        preferences.edit().putBoolean(UNOFFICIAL_ACK_KEY, true).apply()
        showUnofficialDialog = false
    }
    private fun <T> cached(name: String, read: (String) -> T): T? = runCatching { store.get(name)?.let(read) }.getOrNull()

    // ------------------------------------------------------------ Navigasi
    private var stacks by mutableStateOf(freshStacks())
    val guest = mutableStateListOf<Route>(LoginRoute())
    var tab by mutableStateOf("home"); private set
    private var signedIn by mutableStateOf(api.hasSession)
    /** Formulir pendek yang tampil sebagai lembar bawah di atas layar sekarang. */
    var sheet by mutableStateOf<FormRoute?>(null); private set
    /** Formulir yang menunggu jawaban "Tinggalkan formulir?". */
    var leaving by mutableStateOf<FormRoute?>(null)

    val accountType get() = catalog.optJSONObject("user")?.text("account_type").orEmpty()
    val isOfficer get() = accountType !in setOf("applicant", "investor")
    val hasCommand get() = catalog.optBoolean("has_command")
    /** Tab menurut pekerjaan pengguna: petugas lapangan mendapat pusat komando, lainnya peta; pemohon mendapat layanan. */
    val tabs: List<SlTabItem> get() = MainTabs.filter { item ->
        when (item.route) {
            "data" -> isOfficer
            "services" -> !isOfficer
            "command" -> isOfficer && hasCommand
            "map" -> !isOfficer || !hasCommand
            else -> true
        }
    }
    private fun root(name: String): Route = when (name) {
        "home" -> HomeRoute()
        "map" -> PageRoute(KAWASAN_PATH, "Peta kawasan")
        "command" -> CommandRoute()
        "account" -> AccountRoute()
        else -> DataRoute()
    }
    private fun freshStacks() = MainTabs.associate { it.route to mutableStateListOf(root(it.route)) }
    fun stackOf(name: String) = stacks.getValue(name)
    val session get() = signedIn
    val stack get() = if (signedIn) stackOf(tab) else guest
    val current get() = stack.last()
    val canGoBack get() = stack.size > 1 || (signedIn && tab != "home")

    /** Layar ini punya layar di bawahnya, jadi bilahnya menampilkan tombol kembali. */
    fun canPop(route: Route) = (stacks.values + listOf(guest)).none { it.firstOrNull() === route }

    fun push(route: Route) { stack.add(route) }
    private fun remove(route: Route) {
        route.job?.cancel()
        for (list in stacks.values + listOf(guest)) if (list.size > 1) list.remove(route)
    }
    private fun replace(route: Route, next: Route) {
        val list = (stacks.values + listOf(guest)).firstOrNull { route in it } ?: return
        list[list.indexOf(route)] = next
    }
    /** Ketuk tab: pindah; ketuk tab yang aktif: kembali ke akar, lalu ke atas daftar. */
    fun selectTab(name: String) {
        if (busy) return
        if (name != tab) { tab = name; return }
        if (stack.size > 1) stack.subList(1, stack.size).toList().forEach { remove(it) } else current.scrollToTop++
    }
    fun goBack() {
        if (busy) return
        val top = current
        if (top is FormRoute && top.edited) { leaving = top; return }
        if (stack.size > 1) remove(top) else if (signedIn && tab != "home") tab = "home"
    }
    /** Dipanggil gerakan kembali sistem; urutannya sama dengan goBack. */
    fun closeSheet() {
        val form = sheet ?: return
        if (busy) return
        if (form.edited) leaving = form else sheet = null
    }
    /** Jawaban atas "Tinggalkan formulir?". */
    fun leaveForm(keep: Boolean) {
        val form = leaving ?: return
        leaving = null
        if (keep) saveDraft(form) else removeDraft(form)
        dismiss(form)
        if (keep) notice = "Draf tersimpan di perangkat ini."
    }
    private fun dismiss(form: FormRoute) { if (sheet === form) sheet = null else remove(form) }
    /** Setelah ada perubahan, layar lain memuat ulang isinya saat tampil kembali. */
    private fun markStale() { for (list in stacks.values + listOf(guest)) list.forEach { it.stale = true } }

    /** Ikuti tautan dari server: layar native, berkas, atau halaman. Tautan luar dibuka oleh pemanggil. */
    fun follow(link: JSONObject, label: String = link.text("label").ifBlank { link.text("title") }) {
        val target = link.optJSONObject("open")
        when {
            target != null && openNative(target, label) -> Unit
            link.optBoolean("download") -> openFile(link.text("path"))
            link.text("path").isNotBlank() -> openPage(link.text("path"), label)
        }
    }
    private fun openNative(target: JSONObject, label: String = ""): Boolean {
        val resource = resources.firstOrNull { it.key == target.text("key") }
            ?: target.text("key").takeIf { it.isNotBlank() }?.let { NativeResource(it, target.text("label"), target.text("module"), false) }
        when (target.text("screen")) {
            "login" -> if (signedIn) return false else { while (guest.size > 1) remove(guest.last()) }
            "command" -> if (tabs.any { it.route == "command" }) tab = "command" else return false
            "data" -> tab = if (isOfficer) "data" else "services"
            "module" -> push(ModuleRoute(target.text("module")))
            "records" -> push(RecordsRoute(resource ?: return false, label.ifBlank { resource.label }, target.optJSONObject("filters").strings(), target.text("query")))
            "record" -> push(RecordRoute(resource ?: return false, target.text("id"), label))
            "new" -> newRecord(resource ?: return false, target.optJSONObject("initial").strings())
            else -> return false
        }
        return true
    }
    private fun JSONObject?.strings(): Map<String, String> = this?.keys()?.asSequence()?.associateWith { text(it) }.orEmpty()
    fun openPage(path: String, label: String = "") {
        // Peta kawasan punya tab sendiri untuk sebagian peran; dari tab lain tetap dibuka di tumpukan ini supaya bisa kembali.
        push(PageRoute(path, label))
    }
    fun openModule(module: String) = push(ModuleRoute(module))
    fun openRecords(resource: NativeResource) = push(RecordsRoute(resource))
    fun openRecord(resource: NativeResource, id: String, label: String = "") = push(RecordRoute(resource, id, label))
    fun openChat() = push(ChatRoute())
    var commandMap by mutableStateOf(false)
    fun openAccount() { if (signedIn) tab = "account" else push(AccountRoute()) }
    /** Pintasan ikon aplikasi: peta, data, atau lapangan. */
    fun openShortcut(name: String) {
        when {
            name == "map" && (!signedIn || tabs.none { it.route == "map" }) -> { if (signedIn) tab = "home"; openPage(KAWASAN_PATH, "Peta kawasan") }
            signedIn && tabs.any { it.route == name } -> tab = name
        }
    }

    // ------------------------------------------------------------ Memuat layar
    private fun describe(e: Exception): String = when (e) {
        is ApiException -> e.message ?: "Permintaan gagal."
        is IOException -> OFFLINE
        else -> e.message ?: "Terjadi kendala. Silakan coba kembali."
    }
    private fun load(route: Route, action: suspend () -> Unit) {
        route.job?.cancel()
        route.loading = true; route.failure = ""
        val turn = ++route.turn
        route.job = viewModelScope.launch {
            try { action(); route.stale = false }
            catch (e: CancellationException) { throw e }
            catch (e: Exception) {
                if (e is ApiException && e.status == 401 && signedIn && !api.hasSession) signedOut()
                else if (route.hasContent) { route.stale = false; error = describe(e) } else route.failure = describe(e)
            }
            finally { if (route.turn == turn) route.loading = false }
        }
    }
    /** Layar baru tampil: ambil isinya bila belum ada atau sudah usang. */
    fun appear(route: Route) { if (!route.loading && route.failure.isBlank() && (route.stale || !route.hasContent || route is CommandRoute && commandConfig.length() == 0)) refresh(route) }
    fun refresh(route: Route) {
        when (route) {
            is HomeRoute -> load(route) {
                if (route.content == null) route.content = cached("home", ::JSONObject)
                catalogNow()
                val content = api.call("home/")
                route.content = content; runCatching { store.put("home", content.toString()) }
            }
            is DataRoute, is ModuleRoute, is AccountRoute -> if (signedIn) load(route) { catalogNow() } else route.stale = false
            is CommandRoute -> load(route) { commandNow() }
            is ResultRoute -> if (!route.kept) load(route) {
                val path = route.path
                val result = command(path)
                if (result.has("download")) { remove(route); downloaded = api.download(result.getString("download")) } else if (route.path == path) route.data = result
            } else route.stale = false
            is PageRoute -> if (!route.kept) load(route) { arrive(route, page(route.address())) } else route.stale = false
            is RecordsRoute -> load(route) {
                val query = route.query
                val data = api.call(route.address(1))
                if (route.query == query) { route.data = data; route.page = 1 }
            }
            is RecordRoute -> load(route) {
                route.data = api.call("resources/${route.resource.key}/${route.recordId}/")
                route.process?.let { it.stale = true }
                remember(route.title, route.resource.label, JSONObject().put("open", JSONObject().put("screen", "record").put("key", route.resource.key)
                    .put("label", route.resource.label).put("module", route.resource.module).put("id", route.recordId)))
            }
            is FormRoute -> if (route.kind == FormRoute.Kind.RECORD && !route.hasContent) load(route) { fillRecord(route, api.call(route.recordPath)) } else route.stale = false
            is LoginRoute, is ChatRoute -> route.stale = false
        }
    }
    /** Alamat halaman; di peta termasuk lot yang dipilih supaya kembali ke lot yang sama. */
    private fun PageRoute.address() = view.selected?.takeIf { kawasan != null }?.let { "${view.base}?lot=${encoded(it)}" } ?: target
    /** Ganti isi halaman di tempat (tab, saringan, nomor halaman) tanpa menambah tumpukan. */
    fun turnTo(route: PageRoute, path: String) { route.target = path; route.scrollToTop++; refresh(route) }
    /** Halaman berikutnya ditambahkan ke daftar (gulir tanpa batas). */
    fun loadMore(route: RecordsRoute) {
        val data = route.data ?: return
        if (route.loading || route.loadingMore || !data.optBoolean("has_next")) return
        val next = route.page + 1
        route.loadingMore = true
        route.job = viewModelScope.launch {
            try {
                val result = api.call(route.address(next))
                if (route.data === data) { route.data = result.copyObject().put("results", JSONArray(data.items("results") + result.items("results"))); route.page = next }
            } catch (e: CancellationException) { throw e }
            catch (e: Exception) { error = describe(e) }
            finally { route.loadingMore = false }
        }
    }
    fun openProcess(route: RecordRoute) {
        route.showProcess = true
        if (route.process == null) route.data?.text("process")?.takeIf { it.isNotBlank() }?.let { route.process = PageRoute(it, route.title) }
    }

    /** Halaman, berkas, atau layar native di ujung sebuah alamat; pengalihan diikuti. */
    private class Arrival(val target: String, val payload: JSONObject, val messages: List<JSONObject>)
    private suspend fun request(path: String, method: String = "GET", data: JSONObject? = null, files: Map<String, File> = emptyMap()) =
        // `hasil=1`: pesan hasil kiriman ikut di jawabannya, tidak menunggu halaman berikutnya.
        api.call("workflow/?${if (method == "GET") "" else "hasil=1&"}path=${encoded(path)}", method, data, files, authenticated = api.hasSession)
    private suspend fun page(target: String, first: JSONObject? = null): Arrival {
        var current = target
        var result = first ?: request(target)
        val messages = result.items("messages").toMutableList()
        var remaining = 6
        while (result.has("redirect") && remaining-- > 0) {
            if (result.optJSONObject("open") != null) break
            current = result.getString("redirect")
            result = request(current)
            messages += result.items("messages")
        }
        return Arrival(current, result, messages)
    }
    private suspend fun arrive(route: PageRoute, arrival: Arrival) {
        val result = arrival.payload
        show(arrival.messages)
        val native = result.optJSONObject("open")
        when {
            result.has("download") -> { remove(route); downloaded = api.download(result.getString("download")) }
            native != null -> { remove(route); openNative(native) }
            else -> {
                val map = result.optJSONObject("screen")?.takeIf { it.text("name") == "kawasan-map" }
                val content = map?.let { kawasanNow(it.text("data")) }
                val guided = result.items("forms").singleOrNull { it.items("steps").isNotEmpty() }
                if (content != null) { route.target = arrival.target; showKawasan(route, content, map.text("focus")) }
                else if (guided != null) replace(route, FormRoute(FormRoute.Kind.PAGE, direct = true).also { it.fill(guided); loadDraft(it) })
                else {
                    route.target = arrival.target; route.page = result
                    if (signedIn && route in stack) remember(route.title, "Layanan", JSONObject().put("path", arrival.target))
                }
            }
        }
    }
    /** Isi layar peta; tanpa lot (atau server lama) halaman ringkasnya yang tampil. */
    private suspend fun kawasanNow(path: String): KawasanData? = try {
        request(path).optJSONObject("data")?.let(::KawasanData)?.takeIf { it.lots.isNotEmpty() }
    } catch (_: ApiException) { null }
    fun showKawasan(route: PageRoute, content: KawasanData, focus: String) {
        val base = route.target.substringBefore('?')
        if (route.view.base != base) route.view = KawasanViewState(base)
        route.view.open(content, focus)
        route.kawasan = content
    }
    fun openFile(path: String) = task { fileNow(path) }
    private suspend fun fileNow(path: String) {
        val result = request(path)
        check(result.text("download").isNotBlank()) { "Berkas belum tersedia. Muat ulang layar lalu coba lagi." }
        downloaded = api.download(result.getString("download"))
    }
    /** Gambar di dalam halaman; berkasnya disimpan sementara selama aplikasi terbuka. */
    private val images = mutableMapOf<String, File>()
    suspend fun image(path: String): File? = images[path]?.takeIf { it.isFile } ?: try {
        request(path).text("download").takeIf { it.isNotBlank() }?.let { api.download(it) }?.also { images[path] = it }
    } catch (e: CancellationException) { throw e } catch (_: Exception) { null }

    // ------------------------------------------------------------ Terakhir dibuka
    var recents by mutableStateOf(cached("recents") { JSONArray(it).objects() }.orEmpty()); private set
    private fun remember(title: String, kind: String, link: JSONObject) {
        if (title.isBlank()) return
        val entry = link.copyObject().put("title", title).put("kind", kind)
        val same = { other: JSONObject -> other.text("path") == entry.text("path") && other.optJSONObject("open")?.toString().orEmpty() == entry.optJSONObject("open")?.toString().orEmpty() }
        recents = (listOf(entry) + recents.filterNot(same)).take(8)
        runCatching { store.put("recents", JSONArray(recents).toString()) }
    }

    // ------------------------------------------------------------ Sesi
    private val network = application.getSystemService(ConnectivityManager::class.java)
    private val reconnected = object : ConnectivityManager.NetworkCallback() {
        override fun onAvailable(network: Network) { viewModelScope.launch { if (signedIn && outboxCount > 0 && !busy) sendOutbox() } }
    }
    override fun onCleared() { runCatching { network?.unregisterNetworkCallback(reconnected) }; locations.removeUpdates(listener) }
    init {
        if (signedIn) { cached("catalog", ::JSONObject)?.let(::apply) }
        // Laporan yang tertahan terkirim sendiri begitu jaringan kembali.
        runCatching { network?.registerDefaultNetworkCallback(reconnected) }
    }
    fun task(action: suspend () -> Unit) {
        if (busy) return
        viewModelScope.launch {
            busy = true; error = ""; notice = ""
            try { action() }
            catch (e: CancellationException) { throw e }
            catch (e: Exception) { error = describe(e); if (e is ApiException && e.status == 401 && signedIn && !api.hasSession) signedOut() }
            finally { busy = false }
        }
    }
    /** Sesi contoh untuk tes dan gambar layar: isi layar diberikan langsung, tanpa server. */
    @androidx.annotation.VisibleForTesting internal fun preview(value: JSONObject) { api.previewSession = true; apply(value); enter() }
    private fun signedOut() {
        if (sharing) { locations.removeUpdates(listener); sharing = false }; sharingNote = ""; commandMap = false
        catalog = JSONObject(); resources = emptyList(); recents = emptyList()
        commandConfig = JSONObject(); commandFiles = emptyMap(); chatMessages = emptyList(); commandNetwork = ""
        stacks.values.flatten().forEach { it.job?.cancel() }
        stacks = freshStacks(); guest.clear(); guest.add(LoginRoute()); tab = "home"; sheet = null; leaving = null
        downloaded = null; outboxCount = 0; panoramaFile = null; panoramaTitle = ""; images.clear()
        signedIn = false
    }
    private fun enter() {
        recents = cached("recents") { JSONArray(it).objects() }.orEmpty(); outboxCount = outboxItems().size
        stacks = freshStacks(); tab = "home"; guest.clear(); guest.add(LoginRoute()); signedIn = true
    }
    private fun apply(value: JSONObject) {
        catalog = value; resources = value.items("resources").map(NativeResource::from)
        if (tabs.none { it.route == tab }) tab = "home"
    }
    private suspend fun catalogNow() {
        val value = api.call("catalog/")
        apply(value); runCatching { store.put("catalog", value.toString()) }
    }
    fun login(username: String, password: String, code: String) = task {
        val json = if (otpToken.isNotBlank()) api.call("auth/otp/", "POST", JSONObject().put("otp_token", otpToken).put("code", code), authenticated = false)
        else api.call("auth/login/", "POST", JSONObject().put("username", username).put("password", password), authenticated = false)
        if (json.optBoolean("otp_required")) { otpToken = json.getString("otp_token"); notice = "Kode OTP dikirim ke ${json.text("email")}." }
        else { api.rememberTokens(json); otpToken = ""; catalogNow(); enter() }
    }
    fun changeServer(address: String) = task {
        val normalized = ServerAddress.normalize(address, BuildConfig.DEBUG)
        if (api.server != normalized) { api.server = normalized; otpToken = ""; signedOut() }
        notice = "Alamat server disimpan."
    }
    private fun discardOutboxFiles() = outboxItems().forEach { File(getApplication<Application>().filesDir, "outbox/${it.text("id")}").deleteRecursively() }
    fun logout() = task { discardOutboxFiles(); try { api.logout() } finally { signedOut() } }
    fun deleteAccount(password: String, reason: String) = task {
        api.call("auth/hapus-akun/", "POST", JSONObject().put("password", password).put("reason", reason))
        discardOutboxFiles(); api.forgetSession(); otpToken = ""; signedOut()
        notice = "Permintaan hapus akun diterima. Akun sudah dikunci dan akan dihapus petugas."
    }
    fun password(old: String, new: String) = task {
        val json = api.call("auth/password/", "POST", JSONObject().put("old_password", old).put("new_password", new))
        api.rememberTokens(json); notice = "Kata sandi diperbarui. Sesi lama telah dicabut."
    }

    // ------------------------------------------------------------ Kunci layar
    /** Buka aplikasi dengan sidik jari, wajah, atau PIN ponsel. */
    var lockEnabled by mutableStateOf(preferences.getBoolean("lock", false)); private set
    var locked by mutableStateOf(lockEnabled && api.hasSession)
    private var leftAt = 0L
    fun setLock(on: Boolean) { lockEnabled = on; preferences.edit().putBoolean("lock", on).apply() }
    fun enterBackground() { leftAt = System.currentTimeMillis(); if (sharing) stopSharing("Berhenti karena aplikasi ditinggalkan. Nyalakan lagi bila perlu."); (sheet ?: current as? FormRoute)?.takeIf { it.edited }?.let(::saveDraft) }
    fun enterForeground() { if (lockEnabled && signedIn && leftAt > 0 && System.currentTimeMillis() - leftAt > 60_000) locked = true }

    // ------------------------------------------------------------ Data
    fun newRecord(resource: NativeResource, initial: Map<String, String> = emptyMap()) {
        pendingInitial = initial
        push(FormRoute(FormRoute.Kind.RECORD, resource))
    }
    private var pendingInitial = emptyMap<String, String>()
    fun editRecord(route: RecordRoute) {
        val form = FormRoute(FormRoute.Kind.RECORD, route.resource, route.recordId)
        route.data?.takeIf { it.has("fields") && !route.stale }?.let { fillRecord(form, it) }
        push(form)
    }
    private fun fillRecord(form: FormRoute, schema: JSONObject) {
        form.fill(schema)
        if (form.recordId == null) { pendingInitial.forEach { (name, value) -> if (form.values.containsKey(name)) form.values[name] = value }; pendingInitial = emptyMap() }
        if (form.actionName == null) loadDraft(form)
    }
    fun openAction(route: RecordRoute, name: String) = task {
        val form = FormRoute(FormRoute.Kind.RECORD, route.resource, route.recordId, name)
        form.fill(api.call(form.recordPath))
        if (form.visibleFields.isEmpty() && form.schema.items("readonly").isEmpty()) saveNow(form) else push(form)
    }
    fun openDownload(entry: JSONObject, title: String = "") = task {
        val path = entry.getString("path")
        when {
            path.contains("/foto-360/") -> panoramaNow(path, title.ifBlank { "Foto 360°" })
            entry.text("transport") == "rpc" -> downloaded = api.download(api.call("rpc/?path=${encoded(path)}").getString("download"))
            else -> fileNow(path)
        }
    }
    private suspend fun panoramaNow(path: String, title: String) {
        val response = request(path)
        check(response.text("download").isNotBlank()) { "Foto belum tersedia. Buka kembali galeri." }
        val file = api.download(response.text("download"))
        panoramaTitle = title; panoramaFile = file
    }
    fun openPanorama(path: String, title: String) = task { panoramaNow(path, title) }
    fun save(form: FormRoute) {
        // Baris inline kosong diabaikan server, jadi hanya isian utama yang diperiksa di perangkat.
        if (!busy && !form.check(form.visibleFields.filter { '-' !in it.getString("name") })) { error = "Lengkapi isian yang ditandai."; return }
        task { saveNow(form) }
    }
    private suspend fun saveNow(form: FormRoute) {
        val result = try { api.call(form.recordPath, "POST", form.payload(), form.attachments.toMap()) }
        catch (e: ApiException) {
            if (e.status != 400 || !e.payload.has("fields")) throw e
            form.fields = e.payload.items("fields")
            form.schema = form.schema.copyObject().apply { e.payload.keys().forEach { put(it, e.payload.get(it)) } }
            error = "Periksa isian yang ditandai."; return
        }
        if (result.optBoolean("requires_input")) { form.fill(result); if (form !in stack) push(form); return }
        if (result.has("download")) downloaded = api.download(result.getString("download"))
        removeDraft(form); markStale()
        val created = result.text("id").takeIf { form.recordId == null && it.isNotBlank() }
        if (created != null) replace(form, RecordRoute(form.resource!!, created)) else remove(form)
        notice = result.text("detail", "Data berhasil disimpan.")
    }
    fun delete(route: RecordRoute) = task {
        api.call("resources/${route.resource.key}/${route.recordId}/", "DELETE")
        runCatching { store.remove("draft:resources/${route.resource.key}/${route.recordId}/") }
        recents = recents.filterNot { it.optJSONObject("open")?.let { open -> open.text("key") == route.resource.key && open.text("id") == route.recordId } == true }
        markStale(); remove(route); notice = "Data berhasil dihapus."
    }

    // ------------------------------------------------------------ Draf
    fun saveDraft(form: FormRoute) { if (form.hasContent) runCatching { store.put(form.draftKey, form.draft().toString()) } }
    private fun removeDraft(form: FormRoute) { runCatching { store.remove(form.draftKey) } }
    private fun loadDraft(form: FormRoute) {
        if (form.kind == FormRoute.Kind.COMMAND) return
        val draft = cached(form.draftKey, ::JSONObject) ?: return
        form.restore(draft); notice = "Draf sebelumnya dimuat."
    }

    // ------------------------------------------------------------ Formulir layanan
    /** Tombol formulir di halaman: langsung dikirim bila tidak ada isian, lembar bawah bila pendek, layar sendiri bila panjang. */
    fun openForm(form: JSONObject, origin: PageRoute? = null) {
        if (busy) return
        val route = FormRoute(FormRoute.Kind.PAGE).also { it.fill(form); this.origin = origin }
        when {
            route.visibleFields.isEmpty() -> submit(route)
            route.compact -> sheet = route
            else -> { loadDraft(route); push(route) }
        }
    }
    private var origin: PageRoute? = null
    fun nextStep(form: FormRoute) {
        if (busy) return
        if (form.checkStep()) { error = ""; saveDraft(form); form.step = (form.step + 1).coerceAtMost(form.steps.lastIndex) } else error = "Lengkapi isian yang ditandai."
    }
    fun openStep(form: FormRoute, index: Int) { if (!busy) { saveDraft(form); form.step = index.coerceIn(0, form.steps.lastIndex) } }
    /** Tindakan samping formulir (unduh surat, buat peta area): formulir tetap terbuka. */
    fun runExtra(form: FormRoute, extra: JSONObject) = task {
        if (form.steps.isNotEmpty()) saveDraft(form)
        val data = form.payload()
        extra.optJSONObject("submit")?.takeIf { it.text("name").isNotBlank() }?.let { data.put(it.text("name"), it.text("value")) }
        val result = request(extra.getString("path"), extra.text("method", "POST"), data)
        check(result.text("download").isNotBlank()) { "Berkas belum dapat dibuat. Lengkapi isian lalu coba kembali." }
        val file = api.download(result.getString("download"))
        val target = extra.text("attach")
        if (target.isBlank()) downloaded = file
        else { form.attachments[target] = file; notice = "Berkas dibuat dan dilampirkan ke isian." }
    }
    fun submit(form: FormRoute) {
        if (busy) return
        val missing = if (form.steps.isNotEmpty()) form.steps.indices.firstOrNull { !form.checkStep(it) } else null
        if (missing != null) { form.step = missing; error = "Lengkapi isian yang ditandai."; return }
        if (form.steps.isEmpty() && !form.check(form.visibleFields)) { error = "Lengkapi isian yang ditandai."; return }
        error = ""
        task { if (form.kind == FormRoute.Kind.COMMAND) submitCommand(form) else submitPage(form) }
    }
    /** Alamat kiriman GET (pencarian, saringan) beserta isiannya. */
    fun searchAddress(form: JSONObject, values: Map<String, String>): String {
        val data = NativePayload.build(form.items("fields"), values)
        form.optJSONObject("submit")?.takeIf { it.text("name").isNotBlank() }?.let { data.put(it.text("name"), it.text("value")) }
        val uri = Uri.parse(form.getString("path")).buildUpon().clearQuery().fragment(null)
        data.keys().forEach { key ->
            val value = data.opt(key)
            if (value is JSONArray) for (index in 0 until value.length()) uri.appendQueryParameter(key, value.optString(index))
            else if (value == true) uri.appendQueryParameter(key, "on")
            else if (value != false && data.text(key).isNotBlank()) uri.appendQueryParameter(key, data.text(key))
        }
        return uri.build().toString()
    }
    private suspend fun submitPage(form: FormRoute) {
        val from = origin?.takeIf { it in stack } ?: stack.lastOrNull { it is PageRoute && it !== form } as? PageRoute
        if (form.schema.text("method", "POST") == "GET") {
            val target = searchAddress(form.schema, form.values)
            dismiss(form)
            if (from != null && from.same(target)) turnTo(from, target) else openPage(target, form.title)
            return
        }
        val data = form.payload()
        form.schema.optJSONObject("submit")?.takeIf { it.text("name").isNotBlank() }?.let { data.put(it.text("name"), it.text("value")) }
        val path = form.schema.getString("path")
        val first = request(path, "POST", data, form.attachments.toMap())
        if (first.has("download")) { downloaded = api.download(first.getString("download")); dismiss(form); return }
        if (!first.has("redirect")) {
            val again = first.items("forms").firstOrNull { it.text("path").substringBefore('?') == path.substringBefore('?') && it.text("title") == form.title && it.optBoolean("has_errors") }
            if (again != null) {
                form.reject(again)
                val reasons = again.optJSONArray("messages")
                error = reasons?.optString(0).orEmpty().substringBefore(" Berkas yang tadi").ifBlank { "Periksa isian yang ditandai." }
                return
            }
            removeDraft(form); markStale(); dismiss(form)
            if (first.has("detail") && first.items("blocks").isEmpty()) { notice = first.text("detail"); from?.let(::refresh) }
            else push(PageRoute(path, form.title, first, kept = true))
            return
        }
        removeDraft(form); markStale(); dismiss(form)
        show(first.items("messages"))
        val native = first.optJSONObject("open")
        val target = first.getString("redirect")
        if (native != null) {
            val existing = stack.lastOrNull { it is RecordRoute && it.recordId == native.text("id") && it.resource.key == native.text("key") }
            if (existing != null) popTo(existing) else if (native.text("screen") != "records" || stack.none { it is RecordsRoute && it.resource.key == native.text("key") }) openNative(native)
            return
        }
        val existing = stack.lastOrNull { it is PageRoute && it.same(target) } as? PageRoute
        // Beranda pemohon adalah isi halaman akun portal; tidak dibuka dua kali.
        if (signedIn && !isOfficer && target.substringBefore('?').substringBefore('#') == "/portal/akun/") { popTo(stack.first()); tab = "home"; popTo(stack.first()); refresh(stack.first()); return }
        when {
            existing != null -> { popTo(existing); existing.target = target; refresh(existing) }
            (current as? RecordRoute)?.process?.same(target) == true -> (current as RecordRoute).process?.let { it.target = target; refresh(it); refresh(current) }
            else -> openPage(target)
        }
    }
    private fun popTo(route: Route) { while (stack.last() !== route && stack.size > 1) remove(stack.last()) }
    private fun show(messages: List<JSONObject>) {
        val problem = messages.filter { it.text("tone") in setOf("danger", "warning") }.joinToString("\n") { it.text("text") }
        val fine = messages.filter { it.text("tone") !in setOf("danger", "warning") }.joinToString("\n") { it.text("text") }
        if (problem.isNotBlank()) error = problem else if (fine.isNotBlank()) notice = fine
    }

    // ------------------------------------------------------------ Pusat komando
    var commandConfig by mutableStateOf(JSONObject())
    private var commandFiles: Map<String, File> = emptyMap()
    var chatMessages by mutableStateOf(emptyList<JSONObject>())
    var commandNetwork by mutableStateOf("")
    private var positionJob: Job? = null
    fun outboxItems(): List<JSONObject> = cached("outbox") { JSONArray(it).objects() }.orEmpty()
    var outboxCount by mutableIntStateOf(outboxItems().size)

    private suspend fun commandNow() {
        if (commandConfig.length() == 0) cached("command", ::JSONObject)?.takeIf { it.has("menu") }?.let { commandConfig = it }
        try { commandConfig = api.call("command/"); runCatching { store.put("command", commandConfig.toString()) } }
        catch (e: IOException) { if (commandConfig.length() == 0) throw e; notice = "Mode luring. Laporan disimpan di perangkat dan dikirim saat jaringan kembali." }
    }
    private suspend fun command(path: String): JSONObject {
        return api.call(commandAddress(path))
    }
    /** `blok=1` meminta jawaban sebagai blok native; tanpa itu server memberi data mentah untuk aplikasi lama. */
    private fun commandAddress(path: String): String {
        val parsed = Uri.parse(path)
        return "rpc/?blok=1&path=${encoded(parsed.path.orEmpty())}" + parsed.encodedQuery?.let { "&$it" }.orEmpty()
    }
    /** Lapisan peta lapangan. */
    suspend fun commandLayer(path: String) = api.call("rpc/?path=${encoded(path)}")
    private fun commandForm(title: String) = commandConfig.items("forms").firstOrNull { it.text("title") == title }
    private fun commandRead(key: String) = commandConfig.items("reads").firstOrNull { it.text("key") == key }
    fun openCommandForm(title: String) { commandForm(title)?.let(::openCommandForm) }
    /** Satu pilihan di layar Lapangan: bacaan beserta formulir tambah dan ekspornya, atau formulir. */
    fun openMenu(item: JSONObject) {
        item.text("form").takeIf { it.isNotBlank() }?.let { return openCommandForm(it) }
        val entry = commandRead(item.text("read")) ?: return
        val form = entry.optJSONObject("form")
        val start = form?.let { searchAddress(it, it.items("fields").associate { field -> field.getString("name") to field.text("value") }) } ?: entry.getString("path")
        push(ResultRoute(item.text("label"), start, form = form, add = item.names("add").mapNotNull(::commandForm), addLabel = item.text("add_label", "Tambah"),
            more = item.items("more").mapNotNull { other -> commandRead(other.text("read"))?.copyObject()?.put("label", other.text("label")) }))
    }
    private fun JSONObject.names(key: String) = optJSONArray(key)?.let { array -> (0 until array.length()).map { array.optString(it) } }.orEmpty()
    /** Ganti saringan hasil di tempat. */
    fun turnTo(route: ResultRoute, path: String) { route.path = path; route.scrollToTop++; refresh(route) }
    fun openRead(path: String, title: String) = push(ResultRoute(title, path))
    fun openCommandForm(form: JSONObject) {
        if (busy) return
        val copy = form.copyObject()
        copy.items("fields").forEach { field ->
            if (field.text("name") == "client_id") field.put("value", java.util.UUID.randomUUID().toString())
            if (field.text("name") == "waktu") field.put("value", java.time.OffsetDateTime.now().toString())
        }
        val route = FormRoute(FormRoute.Kind.COMMAND).also { it.fill(copy) }
        if (form.optBoolean("reuse_files")) route.attachments.putAll(commandFiles)
        when {
            route.visibleFields.isEmpty() && !route.emergency -> submit(route)
            route.compact && !route.emergency -> sheet = route
            else -> push(route)
        }
    }
    fun openCommandRead(entry: JSONObject) {
        entry.optJSONObject("form")?.let { return openCommandForm(it) }
        openRead(entry.getString("path"), entry.text("label"))
    }
    private suspend fun submitCommand(form: FormRoute) {
        val data = form.payload(); val files = form.sentFiles(); val method = form.schema.text("method", "POST")
        val button = form.schema.optJSONObject("submit")
        if (button != null && button.text("name").isNotBlank()) data.put(button.text("name"), button.text("value"))
        val target = if (method == "GET") searchAddress(form.schema, form.values) else form.schema.getString("path")
        try {
            commandFiles = files
            val result = api.call(commandAddress(target), method, if (method == "POST") data else null, if (method == "POST") files else emptyMap())
            dismiss(form)
            if (result.has("download")) { downloaded = api.download(result.getString("download")); return }
            if (method == "POST") markStale()
            // Jawaban singkat cukup sebagai pesan; hasil yang bisa dibaca mendapat layar sendiri.
            if (result.has("blocks")) push(ResultRoute(form.title, target, result, kept = method == "POST"))
            else notice = result.text("detail").ifBlank { "${form.title}: terkirim." }
        } catch (e: IOException) {
            if (!form.schema.optBoolean("offline_safe")) throw e
            val id = data.text("client_id").ifBlank { java.util.UUID.randomUUID().toString() }
            val folder = File(getApplication<Application>().filesDir, "outbox/$id").apply { mkdirs() }
            val savedFiles = JSONObject()
            files.forEach { (key, source) -> val copy = File(folder, source.name); source.copyTo(copy, overwrite = true); savedFiles.put(key, copy.absolutePath) }
            val queue = JSONArray(outboxItems().filter { it.text("id") != id })
            queue.put(JSONObject().put("id", id).put("path", target).put("data", data).put("files", savedFiles).put("title", form.title))
            store.put("outbox", queue.toString()); outboxCount = queue.length(); dismiss(form)
            if (form.emergency) error = "SOS BELUM terkirim. Periksa jaringan atau hubungi koordinator langsung. SOS dikirim otomatis saat jaringan kembali."
            else notice = "Belum ada jaringan. Laporan disimpan dan dikirim otomatis saat jaringan kembali."
        }
    }
    suspend fun pollChat(channel: String) {
        try {
            val path = commandConfig.getJSONObject("urls").getString("chat")
            val result = api.call("rpc/?path=${encoded(path)}&kanal=${encoded(channel)}")
            chatMessages = result.items("results"); commandNetwork = ""
        } catch (e: CancellationException) { throw e }
        catch (_: Exception) { commandNetwork = "Pesan belum diperbarui. Memeriksa koneksi…" }
    }
    fun sendChat(text: String, channel: String, sent: () -> Unit) = task {
        val path = commandConfig.getJSONObject("urls").getString("chat")
        api.call("rpc/?path=${encoded(path)}", "POST", JSONObject().put("pesan", text).put("kanal", channel))
        sent(); pollChat(channel)
    }
    /** Berbagi posisi ke koordinator: tetap berjalan saat berpindah layar, berhenti saat aplikasi ditinggalkan. */
    var sharing by mutableStateOf(false); private set
    var sharingNote by mutableStateOf(""); private set
    private var lastSent = 0L
    private val locations = application.getSystemService(LocationManager::class.java)
    private val listener = object : LocationListener {
        override fun onLocationChanged(location: Location) {
            if (System.currentTimeMillis() - lastSent < 15_000) return
            lastSent = System.currentTimeMillis()
            val data = JSONObject().put("lat", location.latitude).put("lng", location.longitude).put("accuracy", location.accuracy.toDouble())
            sharingNote = "Posisi sedang dibagikan."
            position(data) { sharingNote = "Posisi belum terkirim. Periksa jaringan." }
        }
        @Deprecated("Diperlukan Android 10 ke bawah") override fun onStatusChanged(provider: String?, status: Int, extras: android.os.Bundle?) = Unit
        override fun onProviderEnabled(provider: String) = Unit
        override fun onProviderDisabled(provider: String) { sharingNote = "Layanan lokasi dimatikan." }
    }
    @android.annotation.SuppressLint("MissingPermission")
    fun startSharing() {
        val context = getApplication<Application>()
        try {
            val precise = ContextCompat.checkSelfPermission(context, Manifest.permission.ACCESS_FINE_LOCATION) == PackageManager.PERMISSION_GRANTED
            val provider = if (precise && locations.isProviderEnabled(LocationManager.GPS_PROVIDER)) LocationManager.GPS_PROVIDER else LocationManager.NETWORK_PROVIDER
            locations.requestLocationUpdates(provider, 15_000L, 5f, listener, Looper.getMainLooper())
            sharing = true; lastSent = 0; sharingNote = "Menunggu lokasi perangkat…"
        } catch (_: Exception) { sharing = false; sharingNote = "Lokasi belum tersedia. Periksa GPS dan izin lokasi." }
    }
    /** Server juga menghapus posisi yang tidak aktif. */
    fun stopSharing(note: String = "Berbagi posisi dihentikan.") {
        if (!sharing) { sharingNote = note; return }
        locations.removeUpdates(listener); sharing = false; sharingNote = note
        position(JSONObject().put("stop", "1")) { }
    }
    private fun position(data: JSONObject, failed: () -> Unit) {
        val owner = store.owner()
        val path = commandConfig.optJSONObject("urls")?.text("position").orEmpty()
        if (path.isBlank()) return
        val previous = positionJob
        positionJob = viewModelScope.launch {
            previous?.join()
            if (store.owner() != owner || !api.hasSession) return@launch
            try { api.call("rpc/?path=${encoded(path)}", "POST", data) }
            catch (e: CancellationException) { throw e }
            catch (_: Exception) { if (store.owner() == owner) failed() }
        }
    }
    fun discardOutbox(id: String) = task {
        val queue = outboxItems().filter { it.text("id") != id }
        store.put("outbox", JSONArray(queue).toString()); outboxCount = queue.size
        File(getApplication<Application>().filesDir, "outbox/$id").deleteRecursively()
        notice = "Laporan dihapus dari antrean perangkat."
    }
    fun sendOutbox(id: String? = null) = task {
        val queue = JSONArray(outboxItems())
        while (queue.length() > 0) {
            val index = if (id == null) 0 else (0 until queue.length()).firstOrNull { queue.getJSONObject(it).text("id") == id } ?: break
            val item = queue.getJSONObject(index)
            val files = item.getJSONObject("files").let { json -> json.keys().asSequence().associateWith { File(json.getString(it)) } }
            require(files.values.all { it.isFile }) { "Lampiran antrean tidak tersedia. Hapus item yang rusak lalu isi ulang laporan." }
            api.call("rpc/?path=${encoded(item.getString("path"))}", "POST", item.getJSONObject("data"), files)
            queue.remove(index); store.put("outbox", queue.toString()); outboxCount = queue.length()
            File(getApplication<Application>().filesDir, "outbox/${item.getString("id")}").deleteRecursively()
            if (id != null) break
        }
        notice = if (outboxCount == 0) "Semua laporan tertunda sudah terkirim." else "Laporan terkirim. $outboxCount laporan masih menunggu."
    }
}
