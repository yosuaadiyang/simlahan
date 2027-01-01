@file:OptIn(ExperimentalMaterial3Api::class)
package id.web.ptijs.simlahan

import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.lazy.rememberLazyListState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.outlined.Add
import androidx.compose.material.icons.outlined.MoreVert
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.text.input.KeyboardCapitalization
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.lifecycle.Lifecycle
import androidx.lifecycle.compose.LocalLifecycleOwner
import androidx.lifecycle.repeatOnLifecycle
import kotlinx.coroutines.delay
import org.json.JSONArray
import org.json.JSONObject

/*
 * Lapangan (pusat komando): yang harus dikerjakan hari ini di atas, lalu pekerjaan per pokok. Daftar membawa tombol tambah dan
 * ekspornya sendiri, jadi tidak ada pilihan ganda. Padanan iOS: CommandView.swift.
 */
@Composable fun CommandScreen(model: AppModel, route: CommandRoute) {
    var deleting by remember { mutableStateOf<JSONObject?>(null) }
    val config = model.commandConfig
    val perms = config.optJSONObject("perms") ?: JSONObject()
    val menu = config.optJSONObject("menu") ?: JSONObject()
    SlScreen(model, "Lapangan", large = true, loading = route.loading && route.hasContent, actions = {
        if (menu.optJSONObject("map") != null) IconButton(onClick = { model.commandMap = true }) { SlIcon("map", "Peta lapangan") }
        if (perms.optBoolean("chat")) IconButton(onClick = { model.openChat() }) { SlIcon("chat", "Chat tim") }
    }) { padding ->
        SlContent(model, route, padding) {
            if (perms.optBoolean("sos")) item("sos") { SosCard(model) }
            menu.optJSONObject("today")?.let { today -> item("hari") { TodayCard(model, today, perms.optBoolean("live")) } }
            if (menu.text("report").isNotBlank()) item("lapor") {
                SlButton(onClick = { model.openCommandForm(menu.text("report")) }, Modifier.fillMaxWidth().padding(vertical = 6.dp).heightIn(min = 52.dp), enabled = !model.busy, icon = "plus") { Text("Lapor kegiatan") }
            }
            if (model.outboxCount > 0) item("antrean") { Outbox(model) { deleting = it } }
            menu.items("groups").forEach { group ->
                val entries = group.items("items")
                item("kelompok:${group.text("title")}") { SlSectionTitle(group.text("title")) }
                items(entries.size, { "${group.text("title")}:${entries[it].text("label")}" }) { index -> MenuRow(entries[index], index, entries.size, !model.busy) { model.openMenu(entries[index]) } }
            }
        }
    }
    if (model.commandMap) menu.optJSONObject("map")?.let { map -> NativeMapWorkspace(map, model) { model.commandMap = false } }
    deleting?.let { entry -> SlDialog(onDismissRequest = { deleting = null }, title = "Hapus laporan belum terkirim?", icon = "trash", text = { Text(entry.text("title") + " beserta lampiran lokalnya akan dihapus dari antrean perangkat.") },
        confirmButton = { SlDialogButton("Hapus", { model.discardOutbox(entry.text("id")); deleting = null }, destructive = true) },
        dismissButton = { SlDialogButton("Batal", { deleting = null }) }) }
}

@Composable private fun SosCard(model: AppModel) = SlCard(Modifier.fillMaxWidth().padding(vertical = 6.dp).testTag("sos"), onClick = { if (!model.busy) model.openCommandForm("Kirim SOS") }, color = MaterialTheme.colorScheme.errorContainer) {
    Row(verticalAlignment = Alignment.CenterVertically) {
        SlIconBadge("sos", MaterialTheme.colorScheme.error, MaterialTheme.colorScheme.onError, 48.dp)
        Column(Modifier.weight(1f).padding(horizontal = 14.dp)) {
            Text("Kirim SOS", style = MaterialTheme.typography.titleMedium, color = MaterialTheme.colorScheme.onErrorContainer)
            Text("Tanda darurat dan lokasi Anda ke koordinator", style = MaterialTheme.typography.bodyMedium, color = MaterialTheme.colorScheme.onErrorContainer)
        }
        SlIcon("chevron_right", null, tint = MaterialTheme.colorScheme.onErrorContainer)
    }
}

/** Absensi hari ini dengan langkah berikutnya, dan sakelar berbagi posisi. */
@Composable private fun TodayCard(model: AppModel, today: JSONObject, live: Boolean) = SlCard(Modifier.fillMaxWidth().padding(vertical = 6.dp), contentPadding = PaddingValues(vertical = 4.dp)) {
    Row(Modifier.padding(start = 16.dp, end = 12.dp, top = 8.dp, bottom = 8.dp), verticalAlignment = Alignment.CenterVertically) {
        SlIconBadge("clock")
        Column(Modifier.weight(1f).padding(horizontal = 16.dp)) {
            Text("Absensi hari ini", style = MaterialTheme.typography.bodyMedium, color = SlColor.textMuted)
            Text(today.text("text"), style = MaterialTheme.typography.bodyLarge, color = SlColor.text)
        }
        val next = today.text("form")
        if (next.isNotBlank()) SlButton(onClick = { model.openCommandForm(next) }, enabled = !model.busy, kind = SlButtonKind.Accent) { Text(next) }
    }
    if (live) { HorizontalDivider(Modifier.padding(horizontal = 16.dp), color = MaterialTheme.colorScheme.outlineVariant); LiveLocationControl(model) }
}

@Composable private fun Outbox(model: AppModel, delete: (JSONObject) -> Unit) = Box(Modifier.padding(vertical = 12.dp)) {
    SlGroup(title = "Menunggu jaringan", footer = "Tersimpan di ponsel ini dan dikirim otomatis saat jaringan kembali.") {
        model.outboxItems().forEach { entry ->
            SlRow(entry.text("title"), supporting = entry.optJSONObject("data")?.text("judul"), icon = "clock",
                iconContainer = MaterialTheme.colorScheme.tertiaryContainer, iconContent = MaterialTheme.colorScheme.onTertiaryContainer,
                trailing = {
                    Row {
                        IconButton(onClick = { model.sendOutbox(entry.text("id")) }, enabled = !model.busy) { SlIcon("send", "Kirim laporan ini") }
                        IconButton(onClick = { delete(entry) }, enabled = !model.busy) { SlIcon("trash", "Hapus laporan ini", tint = MaterialTheme.colorScheme.error) }
                    }
                })
        }
        if (model.outboxCount > 1) SlButton(onClick = { model.sendOutbox() }, enabled = !model.busy, kind = SlButtonKind.Accent, icon = "send", modifier = Modifier.fillMaxWidth().padding(horizontal = 16.dp, vertical = 8.dp)) { Text("Kirim semua (${model.outboxCount})") }
    }
}

@Composable private fun MenuRow(entry: JSONObject, index: Int, count: Int, enabled: Boolean, open: () -> Unit) =
    Surface(Modifier.fillMaxWidth().padding(vertical = 1.dp), shape = slSegmentShape(index, count), color = SlColor.surface) {
        SlRow(entry.text("label"), onClick = open, enabled = enabled, icon = slBlockIcon(entry.text("icon")), trailing = {
            Row(verticalAlignment = Alignment.CenterVertically) {
                if (entry.optInt("count") > 0) Badge(containerColor = MaterialTheme.colorScheme.primary, contentColor = MaterialTheme.colorScheme.onPrimary) { Text(entry.text("count")) }
                SlIcon("chevron_right", null, Modifier.padding(start = 8.dp), SlColor.textMuted, 20.dp)
            }
        })
    }

// ---------------------------------------------------------------- Hasil
/** Daftar, grafik, dan rincian pusat komando, dengan pencarian di tempat, saringan, dan tombol tambah. */
@Composable fun ResultScreen(model: AppModel, route: ResultRoute) {
    val scope = rememberBlockScope(model, null)
    var query by rememberSaveable { mutableStateOf("") }
    var choosing by remember { mutableStateOf(false) }
    var menu by remember { mutableStateOf(false) }
    val rows = remember(route.data) { countRows(route.blocks) }
    val shown = remember(route.data, query) { filterBlocks(route.blocks, query) }
    SlScreen(model, route.title, large = true, onBack = if (model.canPop(route)) ({ model.goBack() }) else null, loading = route.loading && route.hasContent, actions = {
        if (route.more.isNotEmpty()) Box {
            IconButton(onClick = { menu = true }) { Icon(Icons.Outlined.MoreVert, "Pilihan lain") }
            DropdownMenu(expanded = menu, onDismissRequest = { menu = false }) {
                route.more.forEach { entry -> DropdownMenuItem(text = { Text(entry.text("label")) }, enabled = !model.busy, onClick = { menu = false; model.openCommandRead(entry) }) }
            }
        }
    }, floatingActionButton = {
        if (route.add.isNotEmpty()) ExtendedFloatingActionButton(onClick = { if (route.add.size == 1) model.openCommandForm(route.add.single()) else choosing = true },
            icon = { Icon(Icons.Outlined.Add, null) }, text = { Text(route.addLabel) })
    }) { padding ->
        SlContent(model, route, padding, bottom = if (route.add.isEmpty()) 24 else 96) {
            route.form?.let { form -> item("saringan") { Box(Modifier.padding(vertical = 6.dp)) { FormFilters(model, form) { address -> model.turnTo(route, address) } } } }
            if (rows > 12) item("cari") { SlSearchField(query, { query = it }, placeholder = "Cari di daftar ini", modifier = Modifier.padding(vertical = 6.dp)) }
            if (query.isNotBlank() && countRows(shown) == 0) item("kosong") { SlEmptyState("search", "Tidak ditemukan", "Tidak ada yang cocok dengan \u201c$query\u201d.") }
            else blocks(shown, scope)
        }
    }
    if (choosing) OptionSheet(route.addLabel, route.add.map { it.text("title") to it.text("title") }, emptyList(), close = { choosing = false }) { chosen -> route.add.firstOrNull { it.text("title") == chosen.firstOrNull() }?.let(model::openCommandForm) }
    BlockDialogs(scope)
}
fun countRows(blocks: List<JSONObject>): Int = blocks.sumOf { block -> if (block.text("type") == "list") block.items("items").size else countRows(block.items("blocks")) }
/** Hanya baris yang cocok; bagian yang jadi kosong dan blok lain (angka, grafik) disembunyikan selama mencari. */
fun filterBlocks(blocks: List<JSONObject>, query: String): List<JSONObject> {
    val word = query.trim()
    if (word.isEmpty()) return blocks
    return blocks.mapNotNull { block ->
        when (block.text("type")) {
            "list" -> block.items("items").filter { item -> listOf("title", "subtitle", "overline").any { item.text(it).contains(word, true) } || item.items("facts").any { it.text("value").contains(word, true) } }
                .takeIf { it.isNotEmpty() }?.let { JSONObject().put("type", "list").put("items", JSONArray(it)) }
            "section", "disclosure" -> filterBlocks(block.items("blocks"), word).takeIf { it.isNotEmpty() }?.let { JSONObject().put("type", "section").put("title", block.text("title")).put("blocks", JSONArray(it)) }
            else -> null
        }
    }
}

// ---------------------------------------------------------------- Chat
@Composable fun CommandChatScreen(model: AppModel) {
    var message by rememberSaveable { mutableStateOf("") }
    var channel by rememberSaveable { mutableStateOf("") }
    var menu by remember { mutableStateOf(false) }
    val owner = LocalLifecycleOwner.current
    val list = rememberLazyListState()
    LaunchedEffect(channel, owner) { owner.lifecycle.repeatOnLifecycle(Lifecycle.State.STARTED) { while (true) { model.pollChat(channel); delay(5000) } } }
    // Ikuti pesan terbaru hanya bila pengguna sedang di bawah, supaya tidak tersentak saat membaca pesan lama.
    LaunchedEffect(model.chatMessages.lastOrNull()?.text("id")) {
        val last = list.layoutInfo.visibleItemsInfo.lastOrNull()?.index ?: 0
        if (model.chatMessages.isNotEmpty() && (last == 0 || last >= list.layoutInfo.totalItemsCount - 3)) list.animateScrollToItem(model.chatMessages.lastIndex)
    }
    val channels = listOf(JSONObject().put("id", "").put("name", "Kanal umum")) + model.commandConfig.items("korwils")
    val channelName = channels.firstOrNull { it.text("id") == channel }?.text("name") ?: "Kanal umum"
    val canSend = model.commandConfig.optJSONObject("perms")?.optBoolean("kirimChat") == true
    SlScreen(model, "Chat tim", onBack = { model.goBack() }, titleContent = {
        Box {
            Row(Modifier.clip(RoundedCornerShape(12.dp)).clickable(role = Role.DropdownList, onClickLabel = "Ganti kanal") { menu = true }.heightIn(min = 48.dp).padding(end = 4.dp), verticalAlignment = Alignment.CenterVertically) {
                Column {
                    Text("Chat tim", maxLines = 1)
                    Text(channelName, style = MaterialTheme.typography.bodySmall, color = SlColor.textMuted, maxLines = 1, overflow = TextOverflow.Ellipsis)
                }
                SlIcon("chevron_down", null, size = 20.dp, modifier = Modifier.padding(start = 4.dp))
            }
            DropdownMenu(expanded = menu, onDismissRequest = { menu = false }) {
                channels.forEach { entry -> DropdownMenuItem(text = { Text(entry.text("name")) }, onClick = { if (channel != entry.text("id")) { channel = entry.text("id"); model.chatMessages = emptyList() }; menu = false }, trailingIcon = { if (channel == entry.text("id")) SlIcon("check", null) }) }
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
                items(model.chatMessages, key = { it.text("id") }) { entry -> ChatBubble(entry.text("sender"), entry.text("body"), summaryValue(entry.text("at")), entry.optBoolean("mine")) }
            }
        }
    }
}

// ---------------------------------------------------------------- Nilai
private val ISO_DATE = Regex("""^\d{4}-\d{2}-\d{2}$""")
private val ISO_DATE_TIME = Regex("""^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}.*""")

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
