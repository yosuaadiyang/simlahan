package id.web.ptijs.simlahan

import androidx.compose.foundation.background
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Modifier
import androidx.compose.ui.Alignment
import androidx.compose.ui.text.font.FontWeight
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
    LazyColumn(contentPadding = PaddingValues(20.dp), verticalArrangement = Arrangement.spacedBy(12.dp)) {
        item { Text("Pusat komando", style = MaterialTheme.typography.headlineSmall, fontWeight = FontWeight.Bold); Text("Laporan, koordinasi, dan informasi wilayah.") }
        if (cfg.optJSONObject("perms")?.optBoolean("live") == true) item { LiveLocationControl(model) }
        if (model.outboxCount > 0) item { OutlinedCard(Modifier.fillMaxWidth()) { Column(Modifier.padding(16.dp)) { Text("${model.outboxCount} laporan belum terkirim", fontWeight = FontWeight.Bold); Text("Periksa jaringan, lalu kirim antrean."); Button(onClick = { model.sendOutbox() }, enabled = !model.busy) { Text("Kirim antrean") } } } }
        items(model.outboxItems(), key = { "outbox:" + it.text("id") }) { item ->
            OutlinedCard(Modifier.fillMaxWidth()) { Column(Modifier.padding(12.dp)) {
                Text(item.text("title"), fontWeight = FontWeight.Bold)
                Text(item.optJSONObject("data")?.text("judul").orEmpty(), style = MaterialTheme.typography.bodySmall)
                Row { TextButton(onClick = { model.sendOutbox(item.text("id")) }, enabled = !model.busy) { Text("Kirim laporan ini") }; TextButton(onClick = { deleting = item }, enabled = !model.busy) { Text("Hapus") } }
            } }
        }
        if (cfg.optJSONObject("perms")?.optBoolean("chat") == true) item { Button(onClick = { model.openCommandChat() }, modifier = Modifier.fillMaxWidth()) { Text("Chat tim") } }
        items(cfg.items("forms")) { form ->
            Button(onClick = { model.openCommandForm(form) }, modifier = Modifier.fillMaxWidth(), colors = if (form.optBoolean("emergency")) ButtonDefaults.buttonColors(containerColor = MaterialTheme.colorScheme.error) else ButtonDefaults.buttonColors()) { Text(form.text("title")) }
        }
        item { Text("Informasi & pekerjaan", style = MaterialTheme.typography.titleMedium, modifier = Modifier.padding(top = 10.dp)) }
        items(cfg.items("reads")) { entry -> OutlinedButton(onClick = { entry.optJSONObject("form")?.let { model.openCommandForm(it) } ?: model.openCommandRead(entry) }, modifier = Modifier.fillMaxWidth()) { Text(entry.text("label")) } }
        item { Text("Peta & lapisan", style = MaterialTheme.typography.titleMedium, modifier = Modifier.padding(top = 10.dp)) }
        items(cfg.items("maps")) { entry -> OutlinedButton(onClick = { model.openCommandRead(entry.copyObject().put("key", "map")) }, modifier = Modifier.fillMaxWidth()) { Text(entry.text("label")) } }
    }
    deleting?.let { item -> AlertDialog(onDismissRequest = { deleting = null }, title = { Text("Hapus laporan belum terkirim?") }, text = { Text(item.text("title") + " beserta lampiran lokalnya akan dihapus dari antrean perangkat.") }, confirmButton = { TextButton(onClick = { model.discardOutbox(item.text("id")); deleting = null }) { Text("Hapus laporan") } }, dismissButton = { TextButton(onClick = { deleting = null }) { Text("Batal") } }) }

}

@Composable fun CommandResultScreen(model: AppModel) {
    var geometry by remember { mutableStateOf<JSONObject?>(null) }
    val data = model.commandResult
    val rows = when { data.has("results") -> data.items("results"); data.has("features") -> data.items("features"); data.length() == 1 && data.optJSONArray("photos") != null -> data.items("photos"); else -> listOf(data) }
    LazyColumn(contentPadding = PaddingValues(20.dp), verticalArrangement = Arrangement.spacedBy(12.dp)) {
        item { Text(model.commandTitle, style = MaterialTheme.typography.headlineSmall, fontWeight = FontWeight.Bold) }
        item { NativeCharts(data) }
        if (data.text("type") == "FeatureCollection") item { OutlinedButton(onClick = { geometry = data }) { Text("Lihat seluruh lapisan di peta") } }
        items(rows) { row ->
            val properties = row.optJSONObject("properties") ?: row
            ElevatedCard(Modifier.fillMaxWidth()) { Column(Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
                val title = listOf("title", "name", "number", "sender", "by", "user", "date").firstNotNullOfOrNull { key -> properties.text(key).takeIf { it.isNotBlank() } }
                if (title != null) Text(title, fontWeight = FontWeight.Bold)
                for (key in listOf("status_label", "stage_label", "priority_label", "body", "description", "message", "content", "note", "at", "due_date", "korwil", "assignee", "recipient")) if (properties.text(key).isNotBlank()) Text(properties.text(key), style = MaterialTheme.typography.bodyMedium)
                val pairs = properties.optJSONArray("rows")
                if (pairs != null) for (index in 0 until pairs.length()) {
                    pairs.optJSONArray(index)?.let { pair -> Text("${pair.optString(0)}: ${pair.optString(1)}", style = MaterialTheme.typography.bodySmall) }
                    pairs.optJSONObject(index)?.let { entry -> Text(entry.text("name", entry.text("code", "Baris ${index+1}")), fontWeight = FontWeight.Bold); NativeSummary(entry) }
                }
                if (row.optJSONObject("geometry") != null) OutlinedButton(onClick = { geometry = row.getJSONObject("geometry") }) { Text("Lihat pada peta") }
                val panorama = properties.text("photo360").ifBlank { properties.text("url") }
                if (panorama.startsWith("/") && panorama.contains("/foto-360/")) OutlinedButton(onClick = { model.openPanorama(panorama, properties.text("title")) }, enabled = !model.busy) { Text("Lihat foto 360°") }
                for (key in listOf("attachment", "photo", "voice_note", "file")) {
                    val path = properties.text(key)
                    if (path.startsWith('/')) TextButton(onClick = { model.openWorkflow(path) }) { Text(when(key) { "photo" -> "Lihat foto"; "voice_note" -> "Buka catatan suara"; else -> "Buka lampiran" }) }
                }
                properties.optJSONArray("photos")?.let { photos -> for (index in 0 until photos.length()) { val path = photos.optString(index); if (path.startsWith('/')) TextButton(onClick = { model.openWorkflow(path) }) { Text("Foto ${index+1}") } } }
                properties.items("attachments").forEach { file -> if (file.text("url").startsWith('/')) TextButton(onClick = { model.openWorkflow(file.text("url")) }) { Text(file.text("name", "Buka lampiran")) } }
                properties.items("native_details").forEach { detail -> TextButton(onClick = { model.openCommandRead(detail) }) { Text(detail.text("label")) } }
                properties.items("native_actions").forEach { form -> OutlinedButton(onClick = { model.openCommandForm(form) }) { Text(form.text("title")) } }
                val resourceKey = when (model.commandKind) { "tasks" -> "asetlahan.task"; "activities" -> "operasi.activity"; "residents" -> "operasi.resident"; "dailyReports" -> "operasi.dailyreport"; "tickets" -> "operasi.ticket"; "geotech" -> "operasi.geotechpoint"; else -> "" }
                val resource = model.resources.firstOrNull { it.key == resourceKey }
                if (resource != null && row.has("id")) TextButton(onClick = { if (!model.busy) { model.selected = resource; model.edit(row.get("id").toString()) } }) { Text("Buka detail") }
                NativeSummary(properties, hideChartedTrend = properties === data && NativeChartData.charts(data).any { it.title == "Tren dukungan" })
            } }
        }
        if (rows.isEmpty() || (rows.size == 1 && data.length() == 0)) item { Text("Belum ada data.") }
    }
    geometry?.let { geo -> NativeMapDialog(geo.toString(), geo.text("type", "Point"), { geometry = null }, { geometry = null }, readOnly=true) }
}

@Composable private fun NativeSummary(data: JSONObject, hideChartedTrend: Boolean = false) {
    val shown = setOf("title", "name", "number", "sender", "by", "user", "date", "status_label", "stage_label", "priority_label", "body", "description", "message", "content", "note", "at", "due_date", "korwil", "assignee", "recipient", "rows")
    val skip = shown + setOf("id", "client_id", "geometry", "coordinates", "native_actions", "native_details", "attachment", "photo", "voice", "voice_note", "file", "photos", "attachments", "type", "lat", "lng")
    val labels = mapOf("total" to "Total", "count" to "Jumlah", "pro_pct" to "Dukungan (%)", "rtrw_pct" to "Sesuai RTRW (%)", "released" to "Sudah dilepas", "pending" to "Belum dilepas", "score" to "Skor", "points" to "Poin", "progress" to "Progres (%)", "rank" to "Peringkat", "reviewed" to "Sudah ditinjau", "text" to "Hasil", "summary" to "Ringkasan", "answer" to "Jawaban", "ai" to "Analisis", "warnings" to "Catatan", "inbox" to "Kotak masuk", "activities" to "Kegiatan", "events" to "Riwayat", "revisions" to "Revisi", "excerpt" to "Ringkasan laporan", "sub" to "Keterangan")
    val lines = mutableListOf<Pair<String, String>>()
    fun visit(value: Any?, path: String, depth: Int) {
        if (depth > 5 || lines.size >= 300 || value == null || value == JSONObject.NULL) return
        when (value) {
            is JSONObject -> value.keys().asSequence().filter { (it !in skip || (depth > 0 && it in shown)) && !it.startsWith("can_") && !(depth == 0 && it == "trend" && hideChartedTrend) }.forEach { key -> visit(value.opt(key), listOf(path, labels[key] ?: key.replace('_', ' ').replaceFirstChar { it.titlecase() }).filter(String::isNotBlank).joinToString(" · "), depth + 1) }
            is JSONArray -> for (i in 0 until minOf(value.length(), 50)) visit(value.opt(i), "$path ${i+1}", depth + 1)
            else -> if (value.toString().isNotBlank()) lines.add(path to when (value) { true -> "Ya"; false -> "Tidak"; else -> value.toString() })
        }
    }
    visit(data, "", 0)
    for ((label, value) in lines) Text("$label: $value", style = MaterialTheme.typography.bodySmall)
}

@Composable fun CommandChatScreen(model: AppModel) {
    var message by remember { mutableStateOf("") }
    var channel by remember { mutableStateOf("") }
    var menu by remember { mutableStateOf(false) }
    val owner = LocalLifecycleOwner.current
    LaunchedEffect(channel, owner) { owner.lifecycle.repeatOnLifecycle(Lifecycle.State.STARTED) { while (true) { model.pollChat(channel); delay(5000) } } }
    Column(Modifier.fillMaxSize()) {
        Box(Modifier.padding(horizontal = 16.dp)) {
            TextButton(onClick = { menu = true }) { Text(model.commandConfig.items("korwils").firstOrNull { it.text("id") == channel }?.text("name") ?: "Kanal umum") }
            DropdownMenu(expanded = menu, onDismissRequest = { menu = false }) {
                DropdownMenuItem(text = { Text("Kanal umum") }, onClick = { channel = ""; menu = false })
                model.commandConfig.items("korwils").forEach { item -> DropdownMenuItem(text = { Text(item.text("name")) }, onClick = { channel = item.text("id"); menu = false }) }
            }
        }
        if (model.commandNetwork.isNotBlank()) Text(model.commandNetwork, Modifier.padding(12.dp), style = MaterialTheme.typography.labelMedium)
        LazyColumn(Modifier.weight(1f).fillMaxWidth(), contentPadding = PaddingValues(16.dp), verticalArrangement = Arrangement.spacedBy(10.dp)) {
            items(model.chatMessages, key = { it.text("id") }) { item -> Row(Modifier.fillMaxWidth(), horizontalArrangement = if (item.optBoolean("mine")) Arrangement.End else Arrangement.Start) { Card(Modifier.widthIn(max = 300.dp), colors = CardDefaults.cardColors(containerColor = if (item.optBoolean("mine")) MaterialTheme.colorScheme.secondaryContainer else MaterialTheme.colorScheme.surfaceVariant)) { Column(Modifier.padding(12.dp)) { Text(item.text("sender"), fontWeight = FontWeight.Bold, style = MaterialTheme.typography.labelMedium); Text(item.text("body")); Text(item.text("at"), style = MaterialTheme.typography.labelSmall) } } } }
        }
        if (model.commandConfig.optJSONObject("perms")?.optBoolean("kirimChat") == true) Row(Modifier.padding(12.dp), verticalAlignment = Alignment.CenterVertically) {
            OutlinedTextField(message, { message = it }, label = { Text("Tulis pesan") }, modifier = Modifier.weight(1f), maxLines = 4)
            TextButton(onClick = { model.sendChat(message, channel) { message = "" } }, enabled = !model.busy && message.isNotBlank()) { Text("Kirim") }
        }
    }
}
