@file:OptIn(androidx.compose.material3.ExperimentalMaterial3Api::class, androidx.compose.foundation.layout.ExperimentalLayoutApi::class)
package id.web.ptijs.simlahan

import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.lazy.rememberLazyListState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.text.input.KeyboardCapitalization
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
    val perms = cfg.optJSONObject("perms")
    SlScreen(model, "Pusat komando", large = true, onBack = { model.goBack() }) { padding ->
        LazyColumn(Modifier.fillMaxSize(), contentPadding = PaddingValues(start = 16.dp, end = 16.dp, top = padding.calculateTopPadding() + 8.dp, bottom = padding.calculateBottomPadding() + 32.dp),
            verticalArrangement = Arrangement.spacedBy(20.dp)) {
            item("pengantar") { Text("Laporan, koordinasi, dan informasi wilayah.", Modifier.padding(horizontal = 4.dp), style = MaterialTheme.typography.bodyLarge, color = SlColor.textMuted) }
            if (perms?.optBoolean("live") == true) item("live") { LiveLocationControl(model) }
            val outbox = model.outboxItems()
            if (model.outboxCount > 0 || outbox.isNotEmpty()) item("antrean") {
                SlGroup(title = "Antrean perangkat", footer = "Laporan tersimpan di perangkat saat jaringan terputus. Kirim ketika sinyal kembali.") {
                    outbox.forEach { entry ->
                        SlRow(entry.text("title"), supporting = entry.optJSONObject("data")?.text("judul"), icon = "clock",
                            iconContainer = MaterialTheme.colorScheme.tertiaryContainer, iconContent = MaterialTheme.colorScheme.onTertiaryContainer,
                            trailing = {
                                Row {
                                    IconButton(onClick = { model.sendOutbox(entry.text("id")) }, enabled = !model.busy) { SlIcon("send", "Kirim laporan ini") }
                                    IconButton(onClick = { deleting = entry }, enabled = !model.busy) { SlIcon("trash", "Hapus laporan ini", tint = MaterialTheme.colorScheme.error) }
                                }
                            })
                    }
                    SlButton(onClick = { model.sendOutbox() }, enabled = !model.busy, icon = "send", modifier = Modifier.fillMaxWidth().padding(horizontal = 16.dp, vertical = 8.dp)) { Text("Kirim semua (${model.outboxCount})") }
                }
            }
            val forms = cfg.items("forms")
            if (forms.isNotEmpty() || perms?.optBoolean("chat") == true) item("laporan") {
                SlGroup(title = "Laporan & tindakan") {
                    forms.forEach { form ->
                        if (form.optBoolean("emergency")) SlRow(form.text("title"), supporting = "Kirim tanda darurat ke koordinator", icon = "sos", enabled = !model.busy,
                            iconContainer = MaterialTheme.colorScheme.error, iconContent = MaterialTheme.colorScheme.onError, headlineColor = MaterialTheme.colorScheme.error,
                            onClick = { model.openCommandForm(form) })
                        else SlRow(form.text("title"), icon = "clipboard", enabled = !model.busy, onClick = { model.openCommandForm(form) })
                    }
                    if (perms?.optBoolean("chat") == true) SlRow("Chat tim", supporting = "Koordinasi per kanal wilayah", icon = "chat", enabled = !model.busy, onClick = { model.openCommandChat() })
                }
            }
            val reads = cfg.items("reads")
            if (reads.isNotEmpty()) item("informasi") {
                SlGroup(title = "Informasi & pekerjaan") {
                    reads.forEach { entry -> SlRow(entry.text("label"), icon = "task", enabled = !model.busy, onClick = { entry.optJSONObject("form")?.let { model.openCommandForm(it) } ?: model.openCommandRead(entry) }) }
                }
            }
            val maps = cfg.items("maps")
            if (maps.isNotEmpty()) item("peta") {
                SlGroup(title = "Peta & lapisan") {
                    maps.forEach { entry -> SlRow(entry.text("label"), icon = "map", enabled = !model.busy, onClick = { model.openCommandRead(entry.copyObject().put("key", "map")) }) }
                }
            }
        }
    }
    deleting?.let { entry -> SlDialog(onDismissRequest = { deleting = null }, title = "Hapus laporan belum terkirim?", icon = "trash", text = { Text(entry.text("title") + " beserta lampiran lokalnya akan dihapus dari antrean perangkat.") },
        confirmButton = { SlDialogButton("Hapus", { model.discardOutbox(entry.text("id")); deleting = null }, destructive = true) },
        dismissButton = { SlDialogButton("Batal", { deleting = null }) }) }
}

@Composable fun CommandResultScreen(model: AppModel) {
    var geometry by remember { mutableStateOf<JSONObject?>(null) }
    val data = model.commandResult
    val rows = when { data.has("results") -> data.items("results"); data.has("features") -> data.items("features"); data.length() == 1 && data.optJSONArray("photos") != null -> data.items("photos"); else -> listOf(data) }
    SlScreen(model, model.commandTitle, onBack = { model.goBack() }, actions = {
        if (data.text("type") == "FeatureCollection") IconButton(onClick = { geometry = data }) { SlIcon("map", "Lihat seluruh lapisan di peta") }
    }) { padding ->
        LazyColumn(Modifier.fillMaxSize(), contentPadding = PaddingValues(start = 16.dp, end = 16.dp, top = padding.calculateTopPadding() + 8.dp, bottom = padding.calculateBottomPadding() + 32.dp),
            verticalArrangement = Arrangement.spacedBy(12.dp)) {
            item { NativeCharts(data) }
            if (data.text("type") == "FeatureCollection") item { SlButton(onClick = { geometry = data }, kind = SlButtonKind.Accent, icon = "map", modifier = Modifier.fillMaxWidth()) { Text("Lihat seluruh lapisan di peta") } }
            items(rows) { row ->
                val properties = row.optJSONObject("properties") ?: row
                SlCard(Modifier.fillMaxWidth()) { Column(verticalArrangement = Arrangement.spacedBy(6.dp)) {
                    val title = listOf("title", "name", "number", "sender", "by", "user", "date").firstNotNullOfOrNull { key -> properties.text(key).takeIf { it.isNotBlank() } }
                    if (title != null) Text(title, style = MaterialTheme.typography.titleMedium, color = SlColor.text)
                    val chips = listOf("status_label", "stage_label", "priority_label").mapNotNull { properties.text(it).takeIf(String::isNotBlank) }
                    if (chips.isNotEmpty()) Row(horizontalArrangement = Arrangement.spacedBy(6.dp)) { chips.forEach { SlPill(it) } }
                    for (key in listOf("body", "description", "message", "content", "note", "at", "due_date", "korwil", "assignee", "recipient")) if (properties.text(key).isNotBlank()) Text(properties.text(key), style = MaterialTheme.typography.bodyMedium, color = SlColor.text)
                    val pairs = properties.optJSONArray("rows")
                    if (pairs != null) for (index in 0 until pairs.length()) {
                        pairs.optJSONArray(index)?.let { pair -> SlKeyValue(pair.optString(0), pair.optString(1)) }
                        pairs.optJSONObject(index)?.let { entry -> Text(entry.text("name", entry.text("code", "Baris ${index+1}")), style = MaterialTheme.typography.titleSmall, color = SlColor.text); NativeSummary(entry) }
                    }
                    NativeSummary(properties)
                    FlowRow(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                        if (row.optJSONObject("geometry") != null) AssistChip(onClick = { geometry = row.getJSONObject("geometry") }, label = { Text("Lihat pada peta") }, leadingIcon = { SlIcon("map", null, size = AssistChipDefaults.IconSize) })
                        val panorama = properties.text("photo360").ifBlank { properties.text("url") }
                        if (panorama.startsWith("/") && panorama.contains("/foto-360/")) AssistChip(onClick = { model.openPanorama(panorama, properties.text("title")) }, enabled = !model.busy, label = { Text("Lihat foto 360°") }, leadingIcon = { SlIcon("panorama", null, size = AssistChipDefaults.IconSize) })
                        for (key in listOf("attachment", "photo", "voice_note", "file")) {
                            val path = properties.text(key)
                            if (path.startsWith('/')) AssistChip(onClick = { model.openWorkflow(path) }, label = { Text(when (key) { "photo" -> "Lihat foto"; "voice_note" -> "Buka catatan suara"; else -> "Buka lampiran" }) },
                                leadingIcon = { SlIcon(if (key == "photo") "image" else if (key == "voice_note") "mic" else "paperclip", null, size = AssistChipDefaults.IconSize) })
                        }
                        properties.optJSONArray("photos")?.let { photos -> for (index in 0 until photos.length()) { val path = photos.optString(index); if (path.startsWith('/')) AssistChip(onClick = { model.openWorkflow(path) }, label = { Text("Foto ${index+1}") }, leadingIcon = { SlIcon("image", null, size = AssistChipDefaults.IconSize) }) } }
                        properties.items("attachments").forEach { file -> if (file.text("url").startsWith('/')) AssistChip(onClick = { model.openWorkflow(file.text("url")) }, label = { Text(file.text("name", "Buka lampiran")) }, leadingIcon = { SlIcon("paperclip", null, size = AssistChipDefaults.IconSize) }) }
                        properties.items("native_details").forEach { detail -> AssistChip(onClick = { model.openCommandRead(detail) }, label = { Text(detail.text("label")) }) }
                    }
                    val actions = properties.items("native_actions")
                    val resourceKey = when (model.commandKind) { "tasks" -> "asetlahan.task"; "activities" -> "operasi.activity"; "residents" -> "operasi.resident"; "dailyReports" -> "operasi.dailyreport"; "tickets" -> "operasi.ticket"; "geotech" -> "operasi.geotechpoint"; else -> "" }
                    val resource = model.resources.firstOrNull { it.key == resourceKey }
                    if (actions.isNotEmpty() || (resource != null && row.has("id"))) FlowRow(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                        actions.forEach { form -> SlButton(onClick = { model.openCommandForm(form) }, kind = SlButtonKind.Accent) { Text(form.text("title")) } }
                        if (resource != null && row.has("id")) SlTextButton(onClick = { if (!model.busy) { model.selected = resource; model.edit(row.get("id").toString()) } }) { Text("Buka detail") }
                    }
                } }
            }
            if (rows.isEmpty() || (rows.size == 1 && data.length() == 0)) item { SlEmptyState("folder", "Belum ada data", "Data akan tampil di sini setelah tersedia.") }
        }
    }
    geometry?.let { geo -> NativeMapDialog(geo.toString(), geo.text("type", "Point"), { geometry = null }, { geometry = null }, readOnly = true) }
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
    val list = rememberLazyListState()
    LaunchedEffect(channel, owner) { owner.lifecycle.repeatOnLifecycle(Lifecycle.State.STARTED) { while (true) { model.pollChat(channel); delay(5000) } } }
    LaunchedEffect(model.chatMessages.size) { if (model.chatMessages.isNotEmpty()) list.animateScrollToItem(model.chatMessages.lastIndex) }
    val channelName = model.commandConfig.items("korwils").firstOrNull { it.text("id") == channel }?.text("name") ?: "Kanal umum"
    val canSend = model.commandConfig.optJSONObject("perms")?.optBoolean("kirimChat") == true
    SlScreen(model, "Chat tim", onBack = { model.goBack() }, titleContent = {
        Box {
            Row(Modifier.clip(RoundedCornerShape(12.dp)).clickable(role = Role.DropdownList, onClickLabel = "Ganti kanal") { menu = true }.padding(end = 4.dp), verticalAlignment = Alignment.CenterVertically) {
                Column {
                    Text("Chat tim", maxLines = 1)
                    Text(channelName, style = MaterialTheme.typography.bodySmall, color = SlColor.textMuted, maxLines = 1)
                }
                SlIcon("chevron_down", null, size = 20.dp, modifier = Modifier.padding(start = 4.dp))
            }
            DropdownMenu(expanded = menu, onDismissRequest = { menu = false }) {
                DropdownMenuItem(text = { Text("Kanal umum") }, onClick = { channel = ""; menu = false }, trailingIcon = { if (channel.isEmpty()) SlIcon("check", null) })
                model.commandConfig.items("korwils").forEach { entry -> DropdownMenuItem(text = { Text(entry.text("name")) }, onClick = { channel = entry.text("id"); menu = false }, trailingIcon = { if (channel == entry.text("id")) SlIcon("check", null) }) }
            }
        }
    }, bottomBar = {
        if (canSend) Surface(color = MaterialTheme.colorScheme.surfaceContainer) {
            Row(Modifier.fillMaxWidth().navigationBarsPadding().imePadding().padding(horizontal = 12.dp, vertical = 8.dp), verticalAlignment = Alignment.Bottom) {
                TextField(message, { message = it }, Modifier.weight(1f), placeholder = { Text("Tulis pesan") }, maxLines = 4, shape = RoundedCornerShape(24.dp),
                    keyboardOptions = KeyboardOptions(capitalization = KeyboardCapitalization.Sentences),
                    colors = TextFieldDefaults.colors(focusedContainerColor = MaterialTheme.colorScheme.surfaceContainerHighest, unfocusedContainerColor = MaterialTheme.colorScheme.surfaceContainerHighest,
                        focusedIndicatorColor = Color.Transparent, unfocusedIndicatorColor = Color.Transparent))
                Spacer(Modifier.width(8.dp))
                FilledIconButton(onClick = { model.sendChat(message, channel) { message = "" } }, enabled = !model.busy && message.isNotBlank(), modifier = Modifier.size(52.dp)) { SlIcon("send", "Kirim pesan") }
            }
        }
    }) { padding ->
        Column(Modifier.fillMaxSize().padding(padding)) {
            if (model.commandNetwork.isNotBlank()) SlMessage(model.commandNetwork, false, Modifier.padding(start = 16.dp, end = 16.dp, top = 8.dp))
            LazyColumn(Modifier.weight(1f).fillMaxWidth(), state = list, contentPadding = PaddingValues(16.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
                if (model.chatMessages.isEmpty()) item { SlEmptyState("chat", "Belum ada pesan", "Pesan di $channelName akan tampil di sini.") }
                items(model.chatMessages, key = { it.text("id") }) { entry ->
                    val mine = entry.optBoolean("mine")
                    Column(Modifier.fillMaxWidth(), horizontalAlignment = if (mine) Alignment.End else Alignment.Start) {
                        if (!mine) Text(entry.text("sender"), Modifier.padding(start = 12.dp, bottom = 2.dp), style = MaterialTheme.typography.labelMedium, color = SlColor.textMuted)
                        Surface(Modifier.widthIn(max = 300.dp), color = if (mine) MaterialTheme.colorScheme.primary else MaterialTheme.colorScheme.surfaceContainerHigh,
                            contentColor = if (mine) MaterialTheme.colorScheme.onPrimary else SlColor.text,
                            shape = RoundedCornerShape(topStart = 20.dp, topEnd = 20.dp, bottomStart = if (mine) 20.dp else 4.dp, bottomEnd = if (mine) 4.dp else 20.dp)) {
                            Text(entry.text("body"), Modifier.padding(horizontal = 14.dp, vertical = 10.dp), style = MaterialTheme.typography.bodyLarge)
                        }
                        Text(summaryValue(entry.text("at")), Modifier.padding(horizontal = 12.dp, vertical = 2.dp), style = MaterialTheme.typography.labelSmall, color = SlColor.textMuted)
                    }
                }
            }
        }
    }
}
