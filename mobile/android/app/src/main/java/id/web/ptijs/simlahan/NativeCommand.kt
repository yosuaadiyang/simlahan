package id.web.ptijs.simlahan

import androidx.compose.foundation.background
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Modifier
import androidx.compose.ui.Alignment
import androidx.compose.ui.text.SpanStyle
import androidx.compose.ui.text.buildAnnotatedString
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.withStyle
import androidx.compose.ui.unit.dp
import androidx.lifecycle.Lifecycle
import androidx.lifecycle.compose.LocalLifecycleOwner
import androidx.lifecycle.repeatOnLifecycle
import kotlinx.coroutines.delay
import org.json.JSONObject
import org.json.JSONArray

@Composable fun CommandScreen(model: AppModel) {
    var deleting by remember { mutableStateOf<JSONObject?>(null) }
    val cfg = model.commandConfig
    LazyColumn(contentPadding = PaddingValues(16.dp), verticalArrangement = Arrangement.spacedBy(10.dp)) {
        item { SlHero("Pusat komando", "Laporan, koordinasi, dan informasi wilayah.") }
        if (cfg.optJSONObject("perms")?.optBoolean("live") == true) item { LiveLocationControl(model) }
        if (model.outboxCount > 0) item {
            SlCard(Modifier.fillMaxWidth(), color = SlColor.warning50, borderColor = SlColor.warning100) {
                Text("${model.outboxCount} laporan belum terkirim", style = SlTypography.titleSmall, color = SlColor.warning700)
                Text("Periksa jaringan, lalu kirim antrean.", style = SlTypography.bodySmall, color = SlColor.warning700)
                SlButton(onClick = { model.sendOutbox() }, enabled = !model.busy, icon = "send", modifier = Modifier.padding(top = 10.dp)) { Text("Kirim antrean") }
            }
        }
        items(model.outboxItems(), key = { "outbox:" + it.text("id") }) { item ->
            SlCard(Modifier.fillMaxWidth()) {
                Text(item.text("title"), style = SlTypography.titleSmall, color = SlColor.gray950)
                Text(item.optJSONObject("data")?.text("judul").orEmpty(), style = SlTypography.bodySmall, color = SlColor.textMuted)
                Row { SlTextButton(onClick = { model.sendOutbox(item.text("id")) }, enabled = !model.busy, icon = "send") { Text("Kirim laporan ini") }; SlTextButton(onClick = { deleting = item }, enabled = !model.busy, color = SlColor.danger600) { Text("Hapus") } }
            }
        }
        if (cfg.optJSONObject("perms")?.optBoolean("chat") == true) item { SlOutlineButton(onClick = { model.openCommandChat() }, icon = "chat", modifier = Modifier.fillMaxWidth()) { Text("Chat tim") } }
        if (cfg.items("forms").isNotEmpty()) item { SlSectionLabel("Laporan & tindakan") }
        items(cfg.items("forms")) { form ->
            if (form.optBoolean("emergency")) SlButton(onClick = { model.openCommandForm(form) }, kind = SlButtonKind.DangerFill, icon = "sos", modifier = Modifier.fillMaxWidth()) { Text(form.text("title")) }
            else SlButton(onClick = { model.openCommandForm(form) }, icon = "clipboard", modifier = Modifier.fillMaxWidth()) { Text(form.text("title")) }
        }
        item { SlSectionLabel("Informasi & pekerjaan") }
        items(cfg.items("reads")) { entry -> SlListRow(entry.text("label"), onClick = { entry.optJSONObject("form")?.let { model.openCommandForm(it) } ?: model.openCommandRead(entry) }, icon = "task") }
        item { SlSectionLabel("Peta & lapisan") }
        items(cfg.items("maps")) { entry -> SlListRow(entry.text("label"), onClick = { model.openCommandRead(entry.copyObject().put("key", "map")) }, icon = "map") }
        item { Spacer(Modifier.height(16.dp)) }
    }
    deleting?.let { item -> SlDialog(onDismissRequest = { deleting = null }, title = "Hapus laporan belum terkirim?", icon = "trash", text = { Text(item.text("title") + " beserta lampiran lokalnya akan dihapus dari antrean perangkat.") },
        confirmButton = { SlButton(onClick = { model.discardOutbox(item.text("id")); deleting = null }, kind = SlButtonKind.DangerFill) { Text("Hapus laporan") } },
        dismissButton = { SlTextButton(onClick = { deleting = null }) { Text("Batal") } }) }
}

@Composable fun CommandResultScreen(model: AppModel) {
    var geometry by remember { mutableStateOf<JSONObject?>(null) }
    val data = model.commandResult
    val rows = when { data.has("results") -> data.items("results"); data.has("features") -> data.items("features"); data.length() == 1 && data.optJSONArray("photos") != null -> data.items("photos"); else -> listOf(data) }
    LazyColumn(contentPadding = PaddingValues(16.dp), verticalArrangement = Arrangement.spacedBy(12.dp)) {
        item { SlScreenTitle(model.commandTitle) }
        item { NativeCharts(data) }
        if (data.text("type") == "FeatureCollection") item { SlOutlineButton(onClick = { geometry = data }, icon = "map") { Text("Lihat seluruh lapisan di peta") } }
        items(rows) { row ->
            val properties = row.optJSONObject("properties") ?: row
            SlCard(Modifier.fillMaxWidth()) { Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
                val title = listOf("title", "name", "number", "sender", "by", "user", "date").firstNotNullOfOrNull { key -> properties.text(key).takeIf { it.isNotBlank() } }
                if (title != null) Text(title, style = SlTypography.titleSmall, color = SlColor.gray950)
                for (key in listOf("status_label", "stage_label", "priority_label", "body", "description", "message", "content", "note", "at", "due_date", "korwil", "assignee", "recipient")) if (properties.text(key).isNotBlank()) Text(properties.text(key), style = SlTypography.bodyMedium, color = SlColor.text)
                val pairs = properties.optJSONArray("rows")
                if (pairs != null) for (index in 0 until pairs.length()) {
                    pairs.optJSONArray(index)?.let { pair -> SlKeyValue(pair.optString(0), pair.optString(1)) }
                    pairs.optJSONObject(index)?.let { entry -> Text(entry.text("name", entry.text("code", "Baris ${index+1}")), style = SlTypography.titleSmall, color = SlColor.gray950); NativeSummary(entry) }
                }
                if (row.optJSONObject("geometry") != null) SlOutlineButton(onClick = { geometry = row.getJSONObject("geometry") }, icon = "map") { Text("Lihat pada peta") }
                val panorama = properties.text("photo360").ifBlank { properties.text("url") }
                if (panorama.startsWith("/") && panorama.contains("/foto-360/")) SlOutlineButton(onClick = { model.openPanorama(panorama, properties.text("title")) }, enabled = !model.busy) { Text("Lihat foto 360°") }
                for (key in listOf("attachment", "photo", "voice_note", "file")) {
                    val path = properties.text(key)
                    if (path.startsWith('/')) SlTextButton(onClick = { model.openWorkflow(path) }) { Text(when(key) { "photo" -> "Lihat foto"; "voice_note" -> "Buka catatan suara"; else -> "Buka lampiran" }) }
                }
                properties.optJSONArray("photos")?.let { photos -> for (index in 0 until photos.length()) { val path = photos.optString(index); if (path.startsWith('/')) SlTextButton(onClick = { model.openWorkflow(path) }) { Text("Foto ${index+1}") } } }
                properties.items("attachments").forEach { file -> if (file.text("url").startsWith('/')) SlTextButton(onClick = { model.openWorkflow(file.text("url")) }) { Text(file.text("name", "Buka lampiran")) } }
                properties.items("native_details").forEach { detail -> SlTextButton(onClick = { model.openCommandRead(detail) }) { Text(detail.text("label")) } }
                properties.items("native_actions").forEach { form -> SlOutlineButton(onClick = { model.openCommandForm(form) }) { Text(form.text("title")) } }
                val resourceKey = when (model.commandKind) { "tasks" -> "asetlahan.task"; "activities" -> "operasi.activity"; "residents" -> "operasi.resident"; "dailyReports" -> "operasi.dailyreport"; "tickets" -> "operasi.ticket"; "geotech" -> "operasi.geotechpoint"; else -> "" }
                val resource = model.resources.firstOrNull { it.key == resourceKey }
                if (resource != null && row.has("id")) SlTextButton(onClick = { if (!model.busy) { model.selected = resource; model.edit(row.get("id").toString()) } }) { Text("Buka detail") }
                NativeSummary(properties)
            } }
        }
        if (rows.isEmpty() || (rows.size == 1 && data.length() == 0)) item { SlCard(Modifier.fillMaxWidth()) { Text("Belum ada data.", style = SlTypography.bodyMedium, color = SlColor.textMuted) } }
    }
    geometry?.let { geo -> NativeMapDialog(geo.toString(), geo.text("type", "Point"), { geometry = null }, { geometry = null }, readOnly=true) }
}

@Composable private fun NativeSummary(data: JSONObject) {
    for ((label, value) in summaryLines(data)) Text(buildAnnotatedString { withStyle(SpanStyle(color = SlColor.textMuted, fontWeight = FontWeight.W600)) { append("$label: ") }; append(value) }, style = SlTypography.bodySmall, color = SlColor.text)
}

/** Kunci yang sudah tampil di judul/isi kartu; di tingkat dalam tetap ditampilkan. Sama dengan iOS. */
private val SUMMARY_SHOWN = setOf("title", "name", "number", "sender", "by", "user", "date", "status_label", "stage_label", "priority_label", "body", "description", "message", "content", "note", "at", "due_date", "korwil", "assignee", "recipient", "rows")
private val ISO_DATE = Regex("""^\d{4}-\d{2}-\d{2}$""")
private val ISO_DATE_TIME = Regex("""^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}.*""")

/** Label ringkasan: dari summary-labels.json, selain itu garis bawah jadi spasi dan huruf pertama kapital. */
fun summaryLabel(key: String): String = SlSummaryLabels[key] ?: key.replace('_', ' ').replaceFirstChar { it.titlecase() }

/** Nilai ringkasan: tanggal dd-MM-yyyy, waktu lokal dd-MM-yyyy HH:mm, angka bulat tanpa ".0". */
fun summaryValue(value: Any): String = when (value) {
    true -> "Ya"
    false -> "Tidak"
    // Android org.json memberi Double, org.json JVM (uji) memberi BigDecimal: keduanya "56", bukan "56.0".
    is Double -> if (value.isFinite() && value == Math.rint(value)) value.toLong().toString() else value.toString()
    is Float -> summaryValue(value.toDouble())
    is java.math.BigDecimal -> summaryValue(value.toDouble())
    else -> value.toString().let { raw ->
        when {
            ISO_DATE.matches(raw) -> raw.substring(8, 10) + "-" + raw.substring(5, 7) + "-" + raw.substring(0, 4)
            ISO_DATE_TIME.matches(raw) -> runCatching {
                java.time.OffsetDateTime.parse(raw).atZoneSameInstant(java.time.ZoneId.systemDefault()).format(java.time.format.DateTimeFormatter.ofPattern("dd-MM-yyyy HH:mm"))
            }.recoverCatching { java.time.LocalDateTime.parse(raw).format(java.time.format.DateTimeFormatter.ofPattern("dd-MM-yyyy HH:mm")) }.getOrDefault(raw)
            else -> raw
        }
    }
}

fun summaryLines(data: JSONObject): List<Pair<String, String>> {
    val skip = SUMMARY_SHOWN + SlSummaryHidden
    val lines = mutableListOf<Pair<String, String>>()
    fun visit(value: Any?, path: String, depth: Int) {
        if (depth > 5 || lines.size >= 300 || value == null || value == JSONObject.NULL) return
        when (value) {
            // Urutan kunci abjad, sama dengan iOS (kamus Swift tidak menyimpan urutan).
            is JSONObject -> value.keys().asSequence().sorted()
                .filter { (it !in skip || (depth > 0 && it in SUMMARY_SHOWN)) && !it.startsWith("can_") && !it.endsWith("_id") }
                .forEach { key -> visit(value.opt(key), listOf(path, summaryLabel(key)).filter(String::isNotBlank).joinToString(" · "), depth + 1) }
            is JSONArray -> for (i in 0 until minOf(value.length(), 50)) visit(value.opt(i), "$path ${i + 1}", depth + 1)
            else -> if (value.toString().isNotBlank()) lines.add(path to summaryValue(value))
        }
    }
    visit(data, "", 0)
    return lines
}

@Composable fun CommandChatScreen(model: AppModel) {
    var message by remember { mutableStateOf("") }
    var channel by remember { mutableStateOf("") }
    var menu by remember { mutableStateOf(false) }
    val owner = LocalLifecycleOwner.current
    LaunchedEffect(channel, owner) { owner.lifecycle.repeatOnLifecycle(Lifecycle.State.STARTED) { while (true) { model.pollChat(channel); delay(5000) } } }
    Column(Modifier.fillMaxSize()) {
        Box(Modifier.padding(start = 16.dp, end = 16.dp, top = 12.dp)) {
            SlSelectBox("Kanal", model.commandConfig.items("korwils").firstOrNull { it.text("id") == channel }?.text("name") ?: "Kanal umum", "Kanal umum", onClick = { menu = true })
            DropdownMenu(expanded = menu, onDismissRequest = { menu = false }, containerColor = SlColor.surface) {
                DropdownMenuItem(text = { Text("Kanal umum", style = SlTypography.bodyMedium) }, onClick = { channel = ""; menu = false })
                model.commandConfig.items("korwils").forEach { item -> DropdownMenuItem(text = { Text(item.text("name"), style = SlTypography.bodyMedium) }, onClick = { channel = item.text("id"); menu = false }) }
            }
        }
        if (model.commandNetwork.isNotBlank()) Text(model.commandNetwork, Modifier.padding(horizontal = 16.dp, vertical = 8.dp), style = SlTypography.labelMedium, color = SlColor.warning700)
        LazyColumn(Modifier.weight(1f).fillMaxWidth(), contentPadding = PaddingValues(16.dp), verticalArrangement = Arrangement.spacedBy(10.dp)) {
            items(model.chatMessages, key = { it.text("id") }) { item ->
                val mine = item.optBoolean("mine")
                Row(Modifier.fillMaxWidth(), horizontalArrangement = if (mine) Arrangement.End else Arrangement.Start) {
                    SlCard(Modifier.widthIn(max = 300.dp), contentPadding = PaddingValues(12.dp), color = if (mine) SlColor.primarySoft else SlColor.surface, borderColor = if (mine) SlColor.brand100 else SlColor.border) {
                        Text(item.text("sender"), style = SlTypography.labelMedium, color = if (mine) SlColor.brand800 else SlColor.gray800)
                        Text(item.text("body"), style = SlTypography.bodyMedium, color = SlColor.text, modifier = Modifier.padding(top = 2.dp))
                        Text(item.text("at"), style = SlTypography.labelSmall, color = SlColor.textMuted, modifier = Modifier.padding(top = 4.dp))
                    }
                }
            }
        }
        if (model.commandConfig.optJSONObject("perms")?.optBoolean("kirimChat") == true) Row(Modifier.background(SlColor.surface).padding(12.dp), verticalAlignment = Alignment.Bottom) {
            SlTextField(message, { message = it }, label = null, placeholder = "Tulis pesan", modifier = Modifier.weight(1f), singleLine = false, maxLines = 4)
            Spacer(Modifier.width(8.dp))
            SlButton(onClick = { model.sendChat(message, channel) { message = "" } }, enabled = !model.busy && message.isNotBlank(), icon = "send") { Text("Kirim") }
        }
    }
}
