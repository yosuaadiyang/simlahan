package id.web.ptijs.simlahan

import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.mutableStateListOf
import androidx.compose.runtime.mutableStateMapOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.setValue
import kotlinx.coroutines.Job
import org.json.JSONArray
import org.json.JSONObject
import java.io.File
import java.util.concurrent.atomic.AtomicInteger

/*
 * Satu Route = satu layar pada tumpukan navigasi (Navigation 3). Isi layar disimpan di sini, jadi tombol kembali
 * langsung menampilkan layar sebelumnya di posisi semula. Padanan iOS: Routes.swift.
 */
private val routeNumber = AtomicInteger()

sealed class Route {
    val id = routeNumber.incrementAndGet()
    /** Isi sedang diambil; layar tanpa isi menampilkan kerangka (skeleton). */
    var loading by mutableStateOf(false)
    /** Alasan isi tidak bisa ditampilkan; hanya dipakai selama layar belum punya isi. */
    var failure by mutableStateOf("")
    /** Data di server mungkin sudah berubah: muat ulang diam-diam saat layar tampil lagi. */
    var stale by mutableStateOf(false)
    /** Dinaikkan saat tab yang sedang aktif diketuk lagi: daftar kembali ke atas. */
    var scrollToTop by mutableIntStateOf(0)
    var job: Job? = null
    /** Nomor pemuatan terakhir; pemuatan lama yang dibatalkan tidak mematikan tanda proses yang baru. */
    var turn = 0
    open val hasContent get() = true
    override fun toString() = "${javaClass.simpleName}-$id"
}

class LoginRoute : Route()
class AccountRoute : Route()
class DataRoute : Route()
class ModuleRoute(val module: String) : Route()
class ChatRoute : Route()

class HomeRoute : Route() {
    var content by mutableStateOf<JSONObject?>(null)
    override val hasContent get() = content != null
}

class CommandRoute : Route()

/**
 * Hasil pusat komando (tugas, warga, kinerja, …) sebagai blok native. `form` = saringan di atas daftar,
 * `add` = formulir yang menambah isinya, `more` = ekspor dan bacaan lain. `kept` = jawaban kiriman yang tidak bisa diambil ulang.
 */
class ResultRoute(val title: String, path: String, data: JSONObject? = null, val form: JSONObject? = null,
                  val add: List<JSONObject> = emptyList(), val addLabel: String = "Tambah", val more: List<JSONObject> = emptyList(), val kept: Boolean = false) : Route() {
    var path by mutableStateOf(path)
    var data by mutableStateOf(data)
    override val hasContent get() = data != null
    val blocks get() = data?.items("blocks").orEmpty()
}

/**
 * Halaman layanan sebagai blok native. `kept` = hasil kiriman tanpa alamat sendiri (nomor dan PIN pelacakan
 * hanya diberikan server sekali), jadi tidak pernah dimuat ulang.
 */
class PageRoute(target: String, val label: String = "", page: JSONObject? = null, val kept: Boolean = false) : Route() {
    var target by mutableStateOf(target)
    var page by mutableStateOf(page)
    /** Halaman peta kawasan: isi peta dan pilihan tampilannya. */
    var kawasan by mutableStateOf<KawasanData?>(null)
    var view by mutableStateOf(KawasanViewState(""))
    override val hasContent get() = page != null || kawasan != null
    val title get() = page?.optJSONObject("header")?.text("title").orEmpty().ifBlank { page?.text("title").orEmpty() }.ifBlank { label }
    val blocks get() = page?.items("blocks").orEmpty()
    fun form(index: Int): JSONObject? = page?.items("forms")?.getOrNull(index)
    fun same(path: String) = !kept && target.substringBefore('?').substringBefore('#') == path.substringBefore('?').substringBefore('#')
}

class RecordsRoute(val resource: NativeResource, val label: String = resource.label, filters: Map<String, String> = emptyMap(), query: String = "") : Route() {
    var query by mutableStateOf(query)
    val filters = mutableStateMapOf<String, String>().apply { putAll(filters) }
    /** Nomor kolom urutan dari server; awalan "-" berarti menurun. */
    var sort by mutableStateOf("")
    var page by mutableIntStateOf(1)
    var data by mutableStateOf<JSONObject?>(null)
    var loadingMore by mutableStateOf(false)
    override val hasContent get() = data != null
    fun address(page: Int): String {
        val parameters = linkedMapOf("q" to query) + filters + (if (sort.isBlank()) emptyMap() else mapOf("o" to sort)) + ("page" to page.toString())
        return "resources/${resource.key}/?" + parameters.entries.joinToString("&") { (name, value) -> encoded(name) + "=" + encoded(value) }
    }
}

class RecordRoute(val resource: NativeResource, val recordId: String, val label: String = "") : Route() {
    var data by mutableStateOf<JSONObject?>(null)
    /** Halaman proses (lampiran, persetujuan, riwayat) milik data ini; diambil saat tabnya dibuka. */
    var process by mutableStateOf<PageRoute?>(null)
    var showProcess by mutableStateOf(false)
    override val hasContent get() = data != null
    val title get() = data?.text("title").orEmpty().ifBlank { label }.ifBlank { resource.label }
}

/** Formulir: isian, lampiran, dan langkahnya. Dipakai untuk data, layanan, dan laporan lapangan. */
class FormRoute(val kind: Kind, val resource: NativeResource? = null, val recordId: String? = null, val actionName: String? = null, val direct: Boolean = false) : Route() {
    enum class Kind { RECORD, PAGE, COMMAND }

    /** Skema dari server: tombol kirim, langkah, dan izin. */
    var schema by mutableStateOf(JSONObject())
    var fields by mutableStateOf(emptyList<JSONObject>())
    val values = mutableStateMapOf<String, String>()
    val attachments = mutableStateMapOf<String, File>()
    val inlines = mutableStateListOf<JSONObject>()
    var step by mutableIntStateOf(0)
    private var initial = emptyMap<String, String>()
    override val hasContent get() = schema.length() > 0

    val title get() = schema.text("title")
    val emergency get() = schema.optBoolean("emergency")
    /** Alamat API formulir data. */
    val recordPath get() = "resources/${resource?.key}/${recordId ?: "new"}/" + (actionName?.let { "actions/$it/" } ?: "")
    val draftKey get() = if (kind == Kind.RECORD) "draft:$recordPath" else "draft:workflow:" + schema.text("path").substringBefore('?')
    /** Formulir pendek tampil sebagai lembar bawah; yang panjang mendapat layar sendiri. */
    val compact get() = kind != Kind.RECORD && steps.isEmpty() && visibleFields.size <= 3 && visibleFields.none { it.text("type") in setOf("geometry", "objects", "signature") }
    val visibleFields get() = fields.filter { it.text("type") != "hidden" && NativePayload.visible(it, values) }

    fun fill(source: JSONObject) {
        schema = source; fields = source.items("fields")
        values.clear(); attachments.clear(); inlines.clear(); inlines.addAll(source.items("inlines")); step = 0
        fields.forEach { values[it.getString("name")] = it.text("value") }
        initial = values.toMap()
    }
    /** Server menolak: isian dan lampiran di perangkat tetap dipakai, hanya galatnya yang diperbarui. */
    fun reject(source: JSONObject) {
        val errors = source.items("fields").associate { it.text("name") to it.optJSONArray("errors") }
        fields = fields.map { field -> field.copyObject().put("errors", errors[field.text("name")] ?: JSONArray()) }
        schema = schema.copyObject().put("errors", source.optJSONArray("messages") ?: source.optJSONArray("errors") ?: JSONArray())
        if (steps.isNotEmpty()) step = steps.indexOfFirst { step -> stepFields(step).any(::hasErrors) }.coerceAtLeast(0)
    }
    val edited get() = attachments.isNotEmpty() || values.any { (name, value) -> !name.startsWith('@') && value != initial[name].orEmpty() }
    fun payload(): JSONObject = NativePayload.build(fields, values)
    fun sentFiles(): Map<String, File> {
        val names = fields.filter { NativePayload.visible(it, values) }.map { it.text("name") }.toSet()
        return attachments.filterKeys { it.substringBefore('\u001f') in names }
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

    /** Draf tidak pernah memuat sandi atau lampiran. */
    fun draft(): JSONObject = JSONObject().apply {
        fields.filter { it.text("type") !in setOf("password", "file", "hidden") }.forEach { put(it.getString("name"), values[it.getString("name")].orEmpty()) }
    }
    fun restore(draft: JSONObject) = fields.forEach { field ->
        val name = field.getString("name")
        // Lot yang baru dipilih di peta didahulukan daripada lot di draf.
        if (draft.has(name) && !(kind == Kind.PAGE && field.text("type") == "multiple" && values[name].orEmpty().length > 2)) values[name] = draft.text(name)
    }

    // ------------------------------------------------------------ Formulir bertahap
    val steps get() = schema.items("steps")
    /** Isian satu langkah menurut urutan halaman; isian di luar langkah mana pun ikut langkah terakhir. */
    fun stepFields(step: JSONObject): List<JSONObject> {
        val names = stepNames(step)
        val last = step.text("title") == steps.last().text("title")
        val others = if (last) steps.flatMap(::stepNames).toSet() else emptySet()
        return fields.filter { it.text("type") != "hidden" && (it.getString("name") in names || last && it.getString("name") !in others) }
    }
    private fun stepNames(step: JSONObject): List<String> = step.optJSONArray("fields")?.let { array -> (0 until array.length()).map { array.optString(it) } }.orEmpty()
    private fun hasErrors(field: JSONObject) = (field.optJSONArray("errors")?.length() ?: 0) > 0
    fun isFilled(field: JSONObject): Boolean {
        val name = field.getString("name"); val value = values[name].orEmpty()
        return when (field.text("type")) {
            "file" -> attachments.keys.any { it.substringBefore('\u001f') == name } || field.optJSONObject("download") != null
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
    /** Tandai isian wajib yang kosong; true bila lengkap. */
    fun check(among: List<JSONObject>): Boolean {
        val names = among.map { it.getString("name") }.toSet()
        var complete = true
        fields = fields.map { field ->
            if (field.getString("name") !in names) return@map field
            val missing = field.optBoolean("required") && !field.optBoolean("disabled") && !isFilled(field)
            if (missing) complete = false
            if (missing || hasErrors(field)) field.copyObject().put("errors", if (missing) JSONArray().put("Isian ini wajib diisi.") else JSONArray()) else field
        }
        return complete
    }
    fun checkStep(index: Int = step) = check(stepFields(steps[index]))
}

fun encoded(value: String): String = java.net.URLEncoder.encode(value, "UTF-8")
