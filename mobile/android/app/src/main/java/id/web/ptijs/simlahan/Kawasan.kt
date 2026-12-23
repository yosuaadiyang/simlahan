package id.web.ptijs.simlahan

import org.json.JSONArray
import org.json.JSONObject

/*
 * Isi layar peta kawasan (`screen.data` dari server). Label, warna, dan angka sudah jadi dari
 * server supaya Android dan iOS menampilkan hal yang sama; di sini hanya penyaringan dan jumlah.
 * Padanan iOS: Kawasan.swift. Kontrak bersama: mobile/contracts/kawasan-screen.json.
 */

data class KawasanItem(val key: String, val label: String, val color: String, val count: Int, val area: String)
data class KawasanMode(val key: String, val label: String, val items: List<KawasanItem>)
data class KawasanOption(val key: String, val label: String)
data class KawasanCapacity(val label: String, val value: String, val percent: Double?)
data class KawasanLayer(val name: String, val url: String, val visible: Boolean)
data class KawasanOutline(val key: String, val label: String, val visible: Boolean, val features: JSONObject)

class KawasanLot(json: JSONObject) {
    val code = json.text("code")
    val name = json.text("name")
    val area = json.text("area")
    val areaM2 = json.optDouble("area_m2", 0.0).let { if (it.isNaN()) 0.0 else it }
    val rate = json.optDouble("rate", 0.0).let { if (it.isNaN()) 0.0 else it }
    val estimate = json.text("estimate")
    val badge = json.optJSONObject("badge")?.text("label").orEmpty()
    val badgeColor = json.optJSONObject("badge")?.text("color").orEmpty()
    val zone = json.text("zone")
    val geometry: JSONObject? = json.optJSONObject("geometry")
    val longitude: Double?
    val latitude: Double?
    val rows: List<Pair<String, String>> = json.optJSONArray("rows").rows()
    val capacity = json.items("capacity").map { KawasanCapacity(it.text("label"), it.text("value"), if (it.isNull("percent")) null else it.optDouble("percent")) }
    private val links = json.optJSONObject("links") ?: JSONObject()
    val request get() = links.text("request")
    val detail get() = links.text("detail")
    val kml get() = links.text("kml")
    val contact get() = links.text("contact")
    val manage get() = links.text("manage")
    private val values = listOf("status", "use", "stage").associateWith { json.text(it) }
    private val search = (listOf(code, name, badge) + rows.map { it.second }).joinToString(" ").lowercase(SlLocaleId)

    init {
        val center = json.optJSONArray("center")
        longitude = center?.optDouble(0)?.takeIf { !it.isNaN() }
        latitude = center?.optDouble(1)?.takeIf { !it.isNaN() }
    }

    fun value(mode: String) = values[mode].orEmpty()
    fun matches(text: String) = text.lowercase(SlLocaleId).split(' ').all { it.isBlank() || it in search }
}

private fun JSONArray?.rows(): List<Pair<String, String>> =
    if (this == null) emptyList() else (0 until length()).mapNotNull { index -> optJSONArray(index)?.let { it.optString(0) to it.optString(1) } }

class KawasanData(json: JSONObject) {
    val title = json.text("title", "Peta kawasan")
    val subtitle = json.text("subtitle")
    val modes = json.items("modes").map { mode ->
        KawasanMode(mode.text("key"), mode.text("label"), mode.items("items").map { KawasanItem(it.text("key"), it.text("label"), it.text("color"), it.optInt("count"), it.text("area")) })
    }
    val zones = json.items("zones").map { KawasanOption(it.text("key"), it.text("label")) }
    val lots = json.items("lots").map(::KawasanLot)
    val outlines = json.items("outlines").map { KawasanOutline(it.text("key"), it.text("label"), it.optBoolean("visible"), it.optJSONObject("features") ?: JSONObject()) }
    val layers = json.items("layers").map { KawasanLayer(it.text("name"), it.text("url"), it.optBoolean("visible")) }
    val basemaps = json.items("basemaps")
    private val multi = json.optJSONObject("multi") ?: JSONObject()
    val multiRequest = multi.text("request")
    val multiKml = multi.text("kml")
    val multiMax = multi.optInt("max", 10)

    fun lot(code: String?) = lots.firstOrNull { it.code == code }
    fun mode(key: String) = modes.firstOrNull { it.key == key } ?: modes.firstOrNull()

    /** Warna lot menurut cara pewarnaan yang sedang dipakai. */
    fun color(lot: KawasanLot, mode: KawasanMode?): String =
        mode?.items?.firstOrNull { it.key == lot.value(mode.key) }?.color ?: lot.badgeColor

    fun filter(query: String, mode: KawasanMode?, keys: Set<String>, zone: String): List<KawasanLot> = lots.filter { lot ->
        (zone.isEmpty() || lot.zone == zone) && (mode == null || keys.isEmpty() || lot.value(mode.key) in keys) && (query.isBlank() || lot.matches(query))
    }
}

/** Ringkasan beberapa lot yang dipilih bersama, mis. untuk satu LoI. */
class KawasanSelection(private val data: KawasanData, codes: List<String>) {
    val lots = codes.mapNotNull { data.lot(it) }
    private val requestable = lots.filter { it.request.isNotBlank() }
    val refused = if (data.multiRequest.isBlank()) emptyList() else lots.filter { it.request.isBlank() }.map { it.code }
    val summary get() = KawasanFormat.summary(lots)
    val estimate get() = lots.sumOf { it.areaM2 * it.rate }.takeIf { it > 0 }?.let { KawasanFormat.rupiah(it) }.orEmpty()
    val tooMany get() = requestable.size > data.multiMax
    val requestPath get() = if (data.multiRequest.isBlank() || requestable.isEmpty() || tooMany) "" else data.multiRequest + join(requestable)
    val kmlPath get() = if (data.multiKml.isBlank() || lots.isEmpty()) "" else data.multiKml + join(lots)
    val requestCount get() = requestable.size
    private fun join(items: List<KawasanLot>) = items.joinToString(",") { java.net.URLEncoder.encode(it.code, "UTF-8") }
}

/** Format angka sama dengan server: 120,24 ha dan Rp1.234.567. */
object KawasanFormat {
    fun hectares(squareMeters: Double): String {
        val value = java.math.BigDecimal(squareMeters / 10000).setScale(2, java.math.RoundingMode.HALF_EVEN).stripTrailingZeros()
        val digits = value.scale().coerceIn(0, 2)
        return "%,.${digits}f ha".format(SlLocaleId, value)
    }
    fun rupiah(value: Double) = "Rp" + "%,.0f".format(SlLocaleId, value)
    fun summary(lots: List<KawasanLot>) = "${lots.size} lot, ${hectares(lots.sumOf { it.areaM2 })}"
}

/** Bentuk lot atau garis zona sebagai deret koordinat (bujur, lintang) dan uji titik di dalamnya. */
class KawasanShape(geometry: JSONObject?) {
    /** Bidang tertutup; garis (batas wilayah) digambar tanpa menutup ujungnya. */
    val closed = geometry?.text("type").orEmpty().endsWith("Polygon")
    /** Poligon → cincin → titik; cincin pertama tepi luar, sisanya lubang. */
    val polygons: List<List<DoubleArray>> = parse(geometry)
    val west = bound(0, Double.POSITIVE_INFINITY, ::minOf)
    val east = bound(0, Double.NEGATIVE_INFINITY, ::maxOf)
    val south = bound(1, Double.POSITIVE_INFINITY, ::minOf)
    val north = bound(1, Double.NEGATIVE_INFINITY, ::maxOf)
    val isEmpty get() = polygons.isEmpty()

    fun contains(longitude: Double, latitude: Double): Boolean {
        if (!closed || longitude < west || longitude > east || latitude < south || latitude > north) return false
        // Aturan genap-ganjil: titik di dalam lubang dihitung di luar.
        return polygons.any { rings -> rings.count { inside(it, longitude, latitude) } % 2 == 1 }
    }

    private fun bound(offset: Int, start: Double, pick: (Double, Double) -> Double): Double {
        var result = start
        for (rings in polygons) for (ring in rings) for (i in offset until ring.size step 2) result = pick(result, ring[i])
        return result
    }

    private companion object {
        fun parse(geometry: JSONObject?): List<List<DoubleArray>> {
            val coordinates = geometry?.optJSONArray("coordinates") ?: return emptyList()
            val parts = when (geometry.text("type")) {
                "Polygon" -> listOf(coordinates)
                "LineString" -> listOf(JSONArray().put(coordinates))
                "MultiLineString" -> listOf(coordinates)
                "MultiPolygon" -> (0 until coordinates.length()).mapNotNull { coordinates.optJSONArray(it) }
                else -> emptyList()
            }
            return parts.map { rings -> (0 until rings.length()).mapNotNull { rings.optJSONArray(it)?.let(::ring) }.filter { it.size >= 4 } }.filter { it.isNotEmpty() }
        }
        fun ring(points: JSONArray): DoubleArray {
            val out = DoubleArray(points.length() * 2)
            for (i in 0 until points.length()) { val p = points.getJSONArray(i); out[2 * i] = p.getDouble(0); out[2 * i + 1] = p.getDouble(1) }
            return out
        }
        fun inside(ring: DoubleArray, x: Double, y: Double): Boolean {
            var result = false
            var j = ring.size - 2
            var i = 0
            while (i < ring.size) {
                if ((ring[i + 1] > y) != (ring[j + 1] > y) && x < (ring[j] - ring[i]) * (y - ring[i + 1]) / (ring[j + 1] - ring[i + 1]) + ring[i]) result = !result
                j = i; i += 2
            }
            return result
        }
    }
}
