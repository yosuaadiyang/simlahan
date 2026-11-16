package id.web.ptijs.simlahan

import org.json.JSONObject
import java.net.URI
import java.net.URLEncoder
import java.security.MessageDigest
import kotlin.math.pow

/** Public map-provider requests carry no SimLahan token or session cookie. */
object NativeTiles {
    fun key(spec: JSONObject): String = MessageDigest.getInstance("SHA-256").digest(spec.toString().toByteArray()).joinToString("") { "%02x".format(it) }
    fun url(spec: JSONObject, z: Int, x: Int, y: Int): String? {
        if (z !in 0..22 || x < 0 || y < 0 || x >= (1L shl z) || y >= (1L shl z)) return null
        val wms = spec.text("wms")
        var target = if (wms.isNotBlank()) wms else spec.text("url")
            .replace("{s}", "a").replace("{z}", "$z").replace("{x}", "$x").replace("{y}", "$y")
            .replace("{-y}", "${(1L shl z) - y - 1}").replace("{r}", "")
        val uri = try { URI(target) } catch (_: Exception) { return null }
        if (uri.scheme != "https" || uri.host == null || uri.userInfo != null || uri.fragment != null) return null
        if (wms.isNotBlank()) {
            if (spec.text("layers").isBlank()) return null
            val span = 40075016.68557849 / 2.0.pow(z)
            val west = -20037508.342789244 + x * span
            val north = 20037508.342789244 - y * span
            val params = linkedMapOf("SERVICE" to "WMS", "REQUEST" to "GetMap", "VERSION" to "1.1.1", "SRS" to "EPSG:3857", "LAYERS" to spec.text("layers"), "STYLES" to "", "FORMAT" to "image/png", "TRANSPARENT" to "true", "WIDTH" to "256", "HEIGHT" to "256", "BBOX" to listOf(west,north-span,west+span,north).joinToString(","))
            val reserved = params.keys
            val original = uri.rawQuery.orEmpty().split("&").filter { it.isNotEmpty() && java.net.URLDecoder.decode(it.substringBefore('='), "UTF-8").uppercase() !in reserved }
            target = target.substringBefore('?') + "?" + (original + params.map { (k,v) -> k + "=" + URLEncoder.encode(v,"UTF-8") }).joinToString("&")
        }
        return target
    }
}
