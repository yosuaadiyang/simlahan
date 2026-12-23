package id.web.ptijs.simlahan

import org.json.JSONArray
import org.json.JSONObject
import java.net.URI

fun JSONArray.objects(): List<JSONObject> = (0 until length()).mapNotNull { optJSONObject(it) }
fun JSONObject.text(key: String, fallback: String = ""): String = if (isNull(key)) fallback else opt(key)?.toString() ?: fallback
fun JSONObject.items(key: String): List<JSONObject> = optJSONArray(key)?.objects() ?: emptyList()
fun JSONObject.copyObject(): JSONObject = JSONObject(toString())

object ServerAddress {
    fun normalize(input: String, development: Boolean = false): String {
        val raw = input.trim().trimEnd('/')
        val uri = URI(if (raw.contains("://")) raw else "https://$raw")
        require(uri.host != null && uri.userInfo == null && uri.query == null && uri.fragment == null) { "Masukkan alamat server yang valid." }
        require(uri.path.isNullOrEmpty() || uri.path == "/") { "Gunakan alamat utama server tanpa jalur tambahan." }
        val debugHost = uri.host in setOf("localhost", "127.0.0.1", "10.0.2.2")
        require(uri.scheme == "https" || (development && debugHost && uri.scheme == "http")) { "Server harus memakai HTTPS." }
        return uri.toASCIIString().trimEnd('/')
    }
}

data class NativeResource(val key: String, val label: String, val module: String, val canAdd: Boolean) {
    companion object {
        fun from(json: JSONObject) = NativeResource(json.getString("key"), json.getString("label"), json.getString("module"), json.optBoolean("can_add"))
    }
}
class ApiException(val status: Int, val payload: JSONObject) : Exception(
    payload.text("detail").ifBlank { payload.text("error") }.ifBlank {
        payload.optJSONObject("errors")?.let { errors -> errors.keys().asSequence().joinToString("\n") { key -> "$key: ${errors.opt(key)}" } }
            // Halaman portal yang menolak (mis. batas percobaan) menjelaskan sebabnya di paragrafnya.
            ?: payload.optJSONArray("paragraphs")?.let { lines -> (0 until lines.length()).joinToString("\n") { lines.optString(it) } }?.ifBlank { null }
            ?: if (status == 404) "Data atau layanan tidak ditemukan. Periksa pembaruan backend jika aplikasi baru dipasang." else "Permintaan gagal ($status)."
    }
)
