package id.web.ptijs.simlahan

import android.content.Context
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.sync.Mutex
import kotlinx.coroutines.sync.withLock
import kotlinx.coroutines.withContext
import org.json.JSONObject
import org.json.JSONArray
import java.io.File
import java.net.HttpURLConnection
import java.net.URI
import java.net.URL
import java.net.CookieManager
import java.net.CookiePolicy
import java.util.UUID

class ApiClient(context: Context, val store: SecureStore) {
    private val downloadFolder = File(context.cacheDir, "downloads").apply { mkdirs() }
    private val preferences = context.getSharedPreferences("simlahan-connection", Context.MODE_PRIVATE)
    var server: String
        get() = preferences.getString("server", BuildConfig.DEFAULT_SERVER)!!
        @Synchronized set(value) {
            val normalized = ServerAddress.normalize(value, BuildConfig.DEBUG)
            if (normalized != server) { store.clearCredentials(); cookies = CookieManager(null, CookiePolicy.ACCEPT_ORIGINAL_SERVER) }
            check(preferences.edit().putString("server", normalized).commit()) { "Alamat server belum tersimpan." }
        }
    private val refreshLock = Mutex()
    private var cookies = CookieManager(null, CookiePolicy.ACCEPT_ORIGINAL_SERVER)
    private class Snapshot(val origin: String, val owner: String, val access: String?, val cookies: CookieManager)
    /** Hanya untuk uji tangkapan layar (Robolectric tidak punya AndroidKeyStore). */
    internal var previewSession = false
    val hasSession: Boolean get() = previewSession || store.get("refresh") != null
    @Synchronized fun rememberTokens(json: JSONObject, expectedServer: String? = null, expectedRefresh: String? = null) {
        check(expectedServer == null || server == expectedServer) { "Server berubah. Masuk kembali." }
        check(expectedRefresh == null || store.get("refresh") == expectedRefresh) { "Sesi berubah. Buka ulang layar." }
        if (json.text("access").isBlank() || json.text("refresh").isBlank() || json.optJSONObject("user")?.text("id").isNullOrBlank()) throw ApiException(502, JSONObject().put("detail", "Respons autentikasi tidak sesuai. Periksa API mobile pada server."))
        val owner = server + "|" + json.getJSONObject("user").get("id")
        if (store.owner() != owner) cookies = CookieManager(null, CookiePolicy.ACCEPT_ORIGINAL_SERVER)
        store.setSession(json.getString("access"), json.getString("refresh"), owner)
        json.optJSONObject("user")?.let { store.put("user", it.toString()) }
    }

    suspend fun call(path: String, method: String = "GET", data: JSONObject? = null, files: Map<String, File> = emptyMap(), authenticated: Boolean = true): JSONObject = withContext(Dispatchers.IO) {
        val context = synchronized(this@ApiClient) { Snapshot(server, store.owner(), if (authenticated) store.get("access") else null, cookies) }
        val origin = context.origin; val owner = context.owner; val access = context.access
        fun checkContext() = synchronized(this@ApiClient) {
            check(server == origin && (!authenticated || store.owner() == owner)) { "Akun atau server berubah. Buka ulang layar." }
        }
        fun invoke(path: String, method: String, data: JSONObject?, files: Map<String, File>, token: String?): JSONObject {
            try { val result = execute(path, method, data, files, token, origin, context.cookies); checkContext(); return result }
            catch (error: Exception) { checkContext(); throw error }
        }
        try {
            val result = invoke(path, method, data, files, access)
            checkContext(); result
        } catch (e: ApiException) {
            checkContext()
            if (e.status != 401 || !authenticated) throw e
            refreshLock.withLock {
                checkContext()
                if (store.get("access") == access) {
                    val refresh = synchronized(this@ApiClient) { store.get("refresh") } ?: throw e
                    try {
                        val tokens = invoke("auth/refresh/", "POST", JSONObject().put("refresh", refresh), emptyMap(), null)
                        rememberTokens(tokens, origin, refresh)
                    } catch (failure: ApiException) {
                        synchronized(this@ApiClient) { if (server == origin && store.get("refresh") == refresh && failure.status == 401) store.clearCredentials() }
                        throw failure
                    }
                }
            }
            val retry = synchronized(this@ApiClient) {
                checkContext()
                val body = if (path == "auth/logout/") (data?.copyObject() ?: JSONObject()).put("refresh", store.get("refresh")) else data
                body to store.get("access")
            }
            val result = invoke(path, method, retry.first, files, retry.second)
            checkContext(); result
        } catch (e: java.io.IOException) { checkContext(); throw e }
    }

    private fun execute(path: String, method: String, data: JSONObject?, files: Map<String, File>, token: String?, origin: String, requestCookies: CookieManager): JSONObject {
        require(!path.startsWith('/') && !path.contains("://") && !path.contains(".."))
        val connection = URL("$origin/v1/mobile/$path").openConnection() as HttpURLConnection
        connection.requestMethod = method
        connection.connectTimeout = 15000; connection.readTimeout = 60000
        connection.instanceFollowRedirects = false
        connection.setRequestProperty("Accept", "application/json")
        connection.setRequestProperty("Accept-Language", "id")
        requestCookies.get(connection.url.toURI(), emptyMap()).forEach { (name, values) -> connection.setRequestProperty(name, values.joinToString("; ")) }
        token?.let { connection.setRequestProperty("Authorization", "Bearer $it") }
        try {
            if (data != null || files.isNotEmpty()) {
                connection.doOutput = true
                if (files.isEmpty()) {
                    connection.setRequestProperty("Content-Type", "application/json; charset=utf-8")
                    connection.outputStream.use { it.write((data ?: JSONObject()).toString().toByteArray()) }
                } else {
                    val boundary = "SimLahan${UUID.randomUUID()}"
                    connection.setRequestProperty("Content-Type", "multipart/form-data; boundary=$boundary")
                    connection.setChunkedStreamingMode(65536)
                    connection.outputStream.buffered().use { out ->
                        fun line(text: String) { out.write((text + "\r\n").toByteArray()) }
                        data?.keys()?.forEach { key ->
                            val value = data.opt(key)
                            val values = if (value is JSONArray) (0 until value.length()).map { value.opt(it) } else listOf(value)
                            for (item in values) { line("--$boundary"); line("Content-Disposition: form-data; name=\"${key.replace("\"", "")}\""); line(""); line(if (item == true) "on" else if (item == false || item == null || item == JSONObject.NULL) "" else item.toString()) }
                        }
                        for ((key, file) in files) {
                            line("--$boundary"); line("Content-Disposition: form-data; name=\"${key.substringBefore('\u001f').replace("\"", "")}\"; filename=\"${file.name.replace("\"", "")}\"")
                            line("Content-Type: application/octet-stream"); line(""); file.inputStream().use { it.copyTo(out) }; line("")
                        }
                        line("--$boundary--")
                    }
                }
            }
            val code = connection.responseCode
            requestCookies.put(connection.url.toURI(), connection.headerFields)
            val stream = if (code in 200..299) connection.inputStream else connection.errorStream
            val content = stream?.bufferedReader()?.use { it.readText() }.orEmpty()
            val json = try { if (content.isBlank()) JSONObject() else if (content.trimStart().startsWith("[")) JSONObject().put("results", JSONArray(content)) else JSONObject(content) } catch (_: Exception) {
                if (code in 200..299) throw ApiException(502, JSONObject().put("detail", "Respons server bukan JSON API. Periksa alamat dan versi backend."))
                JSONObject()
            }
            if (code !in 200..299) throw ApiException(code, json)
            return json
        } finally { connection.disconnect() }
    }

    /** Forget local credentials after the server already ended the account. */
    @Synchronized fun forgetSession() { store.clear(); cookies = CookieManager(null, CookiePolicy.ACCEPT_ORIGINAL_SERVER) }

    suspend fun logout() {
        val context = synchronized(this@ApiClient) { server to store.owner() }
        try { call("auth/logout/", "POST", JSONObject().put("refresh", store.get("refresh"))) }
        finally { synchronized(this@ApiClient) { if (server == context.first && store.owner() == context.second) { store.clear(); cookies = CookieManager(null, CookiePolicy.ACCEPT_ORIGINAL_SERVER) } } }
    }

    suspend fun download(path: String): File = withContext(Dispatchers.IO) {
        require(path.startsWith("downloads/") && !path.contains("..") && !path.contains("://"))
        val (origin, owner, access) = synchronized(this@ApiClient) { Triple(server, store.owner(), store.get("access")) }
        val connection = URL("$origin/v1/mobile/$path").openConnection() as HttpURLConnection
        connection.instanceFollowRedirects = false; connection.connectTimeout = 15000; connection.readTimeout = 90000
        access?.let { connection.setRequestProperty("Authorization", "Bearer $it") }
        try {
            val status = connection.responseCode
            if (status !in 200..299) throw ApiException(status, JSONObject().put("detail", "Unduhan belum tersedia atau sudah kedaluwarsa."))
            val header = connection.getHeaderField("Content-Disposition").orEmpty()
            val extension = Regex("filename[^=]*=.*?\\.([A-Za-z0-9]{1,8})").find(header)?.groupValues?.get(1) ?: "bin"
            val file = File(downloadFolder, "dokumen-${UUID.randomUUID()}.$extension")
            try { connection.inputStream.use { input -> file.outputStream().use { output ->
                val buffer = ByteArray(65536); var total = 0L
                while (true) { val size = input.read(buffer); if (size < 0) break; total += size; require(total <= 100L*1024*1024) { "Berkas terlalu besar." }; output.write(buffer, 0, size) }
            } }; synchronized(this@ApiClient) { check(server == origin && store.owner() == owner) { "Akun atau server berubah. Ulangi unduhan." } } } catch (e: Exception) { file.delete(); throw e }
            file
        } finally { connection.disconnect() }
    }
}
