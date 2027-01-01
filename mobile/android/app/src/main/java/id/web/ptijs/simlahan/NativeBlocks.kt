@file:OptIn(ExperimentalMaterial3Api::class, ExperimentalLayoutApi::class)
package id.web.ptijs.simlahan

import androidx.compose.animation.animateContentSize
import androidx.compose.foundation.Canvas
import androidx.compose.foundation.Image
import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.combinedClickable
import androidx.compose.foundation.gestures.detectTransformGestures
import androidx.compose.foundation.horizontalScroll
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.LazyListScope
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.draw.rotate
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.ImageBitmap
import androidx.compose.ui.graphics.Path
import androidx.compose.ui.graphics.asImageBitmap
import androidx.compose.ui.graphics.drawscope.Stroke
import androidx.compose.ui.graphics.graphicsLayer
import androidx.compose.ui.hapticfeedback.HapticFeedbackType
import androidx.compose.ui.input.pointer.pointerInput
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.platform.LocalHapticFeedback
import androidx.compose.ui.platform.LocalUriHandler
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.heading
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.semantics.stateDescription
import androidx.compose.ui.text.LinkAnnotation
import androidx.compose.ui.text.SpanStyle
import androidx.compose.ui.text.TextLinkStyles
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.buildAnnotatedString
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.text.withLink
import androidx.compose.ui.text.withStyle
import androidx.compose.ui.unit.dp
import androidx.compose.ui.window.Dialog
import androidx.compose.ui.window.DialogProperties
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext
import org.json.JSONArray
import org.json.JSONObject

/*
 * Halaman layanan, rincian data, dan Beranda datang dari server sebagai blok bermakna (daftar, angka, fakta, langkah, …),
 * lalu digambar di sini sebagai komponen Material. Kontraknya mobile/contracts/page-blocks.json; padanan iOS: BlockViews.swift.
 */

/** Yang dibutuhkan blok untuk bereaksi: membuka tautan, formulir, dan halaman asalnya. */
class BlockScope(val model: AppModel, val page: PageRoute?, private val browse: (String) -> Unit) {
    /** Tindakan yang menunggu "Ya" dari pengguna. */
    var asking by mutableStateOf<JSONObject?>(null)
    var mapOpen by mutableStateOf(false)
    fun opens(link: JSONObject) = link.text("url").isNotBlank() || link.text("path").isNotBlank() || link.optJSONObject("open") != null || link.has("form") ||
        link.text("read").isNotBlank() || link.optJSONObject("command") != null || link.text("panorama").isNotBlank()
    fun open(link: JSONObject) {
        if (link.text("confirm").isNotBlank()) { asking = link; return }
        run(link)
    }
    fun run(link: JSONObject) {
        asking = null
        when {
            link.has("form") -> page?.form(link.optInt("form"))?.let { model.openForm(it, page) }
            link.text("url").isNotBlank() -> browse(link.text("url"))
            link.optJSONObject("command") != null -> model.openCommandForm(link.getJSONObject("command"))
            link.text("read").isNotBlank() -> model.openRead(link.text("read"), link.text("title").ifBlank { link.text("label") })
            link.text("panorama").isNotBlank() -> model.openPanorama(link.text("panorama"), link.text("title"))
            else -> model.follow(link)
        }
    }
    fun turn(path: String) { page?.let { model.turnTo(it, path) } }
}

@Composable fun rememberBlockScope(model: AppModel, page: PageRoute?): BlockScope {
    val uri = LocalUriHandler.current
    return remember(model, page, uri) { BlockScope(model, page) { address -> runCatching { uri.openUri(address) }.onFailure { model.error = "Tidak ada aplikasi untuk membuka tautan ini." } } }
}

/** Dialog yang menyertai blok: konfirmasi tindakan dan peta berlapis. */
@Composable fun BlockDialogs(scope: BlockScope) {
    scope.asking?.let { action ->
        SlDialog(onDismissRequest = { scope.asking = null }, title = action.text("label") + "?", text = { Text(action.text("confirm")) },
            confirmButton = { SlDialogButton(action.text("label"), { scope.run(action) }, destructive = action.text("style") == "danger") },
            dismissButton = { SlDialogButton("Batal", { scope.asking = null }) })
    }
    val map = scope.page?.page?.optJSONObject("map")
    if (scope.mapOpen && map != null) NativeMapWorkspace(map, scope.model) { scope.mapOpen = false }
}

// ---------------------------------------------------------------- Warna & ikon makna
data class SlTone(val container: Color, val ink: Color)
@Composable fun slTone(tone: String): SlTone = with(MaterialTheme.colorScheme) {
    when (tone) {
        "success" -> SlTone(if (SlColor.dark) Color(0xFF0F4A2E) else Color(0xFFD3F1DF), if (SlColor.dark) Color(0xFF9CE6BC) else Color(0xFF0F5132))
        "warning" -> SlTone(tertiaryContainer, onTertiaryContainer)
        "danger" -> SlTone(errorContainer, onErrorContainer)
        "info" -> SlTone(primaryContainer, onPrimaryContainer)
        else -> SlTone(surfaceContainerHighest, onSurfaceVariant)
    }
}
/** Ikon server (lot, surat, …) ke nama ikon bersama. */
fun slBlockIcon(name: String): String = when (name) {
    "lot" -> "map"; "surat" -> "mail"; "berkas" -> "clipboard"; "lacak" -> "search"; "grafik" -> "trend"; "papan" -> "grid"
    "orang" -> "users"; "gedung" -> "globe"; "kalkulator" -> "task"; "centang" -> "task"; "buku" -> "info"
    "jam" -> "clock"; "foto" -> "panorama"; "pesan" -> "chat"; "sos" -> "sos"
    else -> "layers"
}
internal fun parseColor(value: String): Color? = runCatching { Color(android.graphics.Color.parseColor(value)) }.getOrNull()

@Composable fun SlBadge(badge: JSONObject, modifier: Modifier = Modifier) {
    val tone = slTone(badge.text("tone"))
    Surface(modifier, shape = RoundedCornerShape(8.dp), color = tone.container, contentColor = tone.ink) {
        Text(badge.text("text"), Modifier.padding(horizontal = 8.dp, vertical = 3.dp), style = MaterialTheme.typography.labelMedium, maxLines = 2, overflow = TextOverflow.Ellipsis)
    }
}

// ---------------------------------------------------------------- Susunan halaman
/** Jenis blok yang punya tampilan native; tes membandingkannya dengan kontrak server. */
val NativeBlockTypes = setOf("section", "heading", "text", "notice", "facts", "stats", "bars", "list", "links", "bullets", "steps", "progress", "chips", "thread", "map", "image", "actions",
    "filter", "form", "tabs", "pager", "simulator", "chart", "disclosure", "shortcuts")

/** Blok-blok satu halaman sebagai butir daftar malas, supaya daftar panjang tetap mulus digulir. */
fun LazyListScope.blocks(blocks: List<JSONObject>, scope: BlockScope, prefix: String = "b") {
    blocks.forEachIndexed { index, block ->
        val key = "$prefix.$index"
        when (block.text("type")) {
            "section" -> {
                if (block.text("title").isNotBlank()) item("$key.judul", "judul") { SectionHeader(block, scope) } else item("$key.jarak") { Spacer(Modifier.height(12.dp)) }
                blocks(block.items("blocks"), scope, key)
            }
            "list" -> {
                val items = block.items("items")
                if (items.isEmpty() || block.optInt("limit") > 0) item(key, "list") { BlockView(block, scope) }
                else {
                    item("$key.jarak") { Spacer(Modifier.height(4.dp)) }
                    items(items.size, { "$key.$it" }, { "baris" }) { row -> BlockRow(items[row], scope, row, items.size) }
                    item("$key.akhir") { Spacer(Modifier.height(8.dp)) }
                }
            }
            else -> item(key, block.text("type")) { BlockView(block, scope) }
        }
    }
}

/** Blok di luar daftar malas (bagian yang bisa dilipat). */
@Composable fun BlockColumn(blocks: List<JSONObject>, scope: BlockScope): Unit = Column(Modifier.fillMaxWidth()) {
    blocks.forEach { block ->
        if (block.text("type") == "section") { if (block.text("title").isNotBlank()) SectionHeader(block, scope); BlockColumn(block.items("blocks"), scope) } else BlockView(block, scope)
    }
}

@Composable private fun SectionHeader(block: JSONObject, scope: BlockScope) {
    val more = block.optJSONObject("more") ?: block.optJSONObject("link")
    Row(Modifier.fillMaxWidth().padding(start = 4.dp, top = 20.dp, bottom = 4.dp).heightIn(min = 32.dp), verticalAlignment = Alignment.CenterVertically) {
        Text(block.text("title"), Modifier.weight(1f).semantics { heading() }, style = MaterialTheme.typography.titleMedium, fontWeight = FontWeight.SemiBold, color = SlColor.text)
        block.optJSONObject("badge")?.let { SlBadge(it, Modifier.padding(start = 8.dp)) }
        if (more != null) SlTextButton(onClick = { scope.open(more) }, enabled = !scope.model.busy) { Text(more.text("label").ifBlank { "Semua" }, maxLines = 1) }
    }
}

@Composable fun BlockView(block: JSONObject, scope: BlockScope) {
    val items = block.items("items")
    Box(Modifier.fillMaxWidth().padding(vertical = 6.dp)) {
        when (block.text("type")) {
            "heading" -> Row(Modifier.padding(start = 4.dp, top = 8.dp), verticalAlignment = Alignment.CenterVertically) {
                Text(block.text("text"), Modifier.weight(1f).semantics { heading() }, style = if (block.optInt("level", 2) <= 2) MaterialTheme.typography.titleMedium else MaterialTheme.typography.titleSmall, color = SlColor.text)
                block.optJSONObject("badge")?.let { SlBadge(it) }
                (block.optJSONObject("more") ?: block.optJSONObject("link"))?.let { link -> SlTextButton(onClick = { scope.open(link) }) { Text(link.text("label").ifBlank { "Buka" }) } }
            }
            "text" -> LinkedText(block, scope, if (block.text("style") == "muted") MaterialTheme.typography.bodyMedium else MaterialTheme.typography.bodyLarge,
                if (block.text("style") == "muted") SlColor.textMuted else SlColor.text, Modifier.padding(horizontal = 4.dp))
            "notice" -> NoticeView(block, scope)
            "facts" -> SlCard(Modifier.fillMaxWidth(), contentPadding = PaddingValues(vertical = 4.dp)) { items.forEach { FactRow(it, scope) } }
            "stats" -> StatsView(items, scope)
            "bars" -> SlCard(Modifier.fillMaxWidth()) { Column(verticalArrangement = Arrangement.spacedBy(14.dp)) { items.forEach { BarRow(it) } } }
            "list" -> ListView(block, items, scope)
            "links" -> SlGroup { items.forEach { link -> LinkRow(link, scope) } }
            "bullets" -> BulletsView(items, block.optBoolean("ordered"), scope)
            "steps" -> StepsView(items, block.text("variant"))
            "progress" -> Row(verticalAlignment = Alignment.CenterVertically) {
                val percent = block.optDouble("percent", 0.0).coerceIn(0.0, 100.0)
                LinearProgressIndicator(progress = { (percent / 100).toFloat() }, Modifier.weight(1f).height(8.dp))
                Text("${percent.toInt()}%", Modifier.padding(start = 12.dp), style = MaterialTheme.typography.labelLarge, color = SlColor.textMuted)
            }
            "chips" -> ChipsView(items, scope)
            "thread" -> ThreadView(items, scope)
            "map" -> MapCard(block, scope)
            "image" -> RemoteImage(scope.model, block.text("path"), block.text("label"), Modifier.fillMaxWidth().aspectRatio(16f / 9f), zoom = true)
            "actions" -> ActionsView(items, scope)
            "filter" -> FilterBar(block, scope)
            "form" -> FormButton(block, scope)
            "tabs" -> TabsView(items, scope)
            "pager" -> PagerView(block, scope)
            "simulator" -> SimulatorView(block)
            "chart" -> NativeChart.from(block).takeIf { it.points.isNotEmpty() }?.let { NativeChartView(it) }
            "disclosure" -> DisclosureView(block, scope)
            "shortcuts" -> ShortcutsView(items, scope)
        }
    }
}

// ---------------------------------------------------------------- Teks
@Composable private fun LinkedText(block: JSONObject, scope: BlockScope, style: TextStyle, color: Color, modifier: Modifier = Modifier) {
    val text = block.text("text"); val links = block.items("links")
    val look = TextLinkStyles(SpanStyle(color = SlColor.link, fontWeight = FontWeight.Medium))
    val marked = remember(text, links.size, SlColor.dark) {
        buildAnnotatedString {
            var from = 0
            links.forEach { link ->
                val at = text.indexOf(link.text("label"), from)
                if (link.text("label").isBlank() || at < 0) return@forEach
                append(text.substring(from, at))
                withLink(LinkAnnotation.Clickable(link.text("label"), look) { scope.open(link) }) { append(link.text("label")) }
                from = at + link.text("label").length
            }
            append(text.substring(from))
        }
    }
    Text(marked, modifier, style = style, color = color)
}

@Composable private fun NoticeView(block: JSONObject, scope: BlockScope) {
    val tone = slTone(block.text("tone").ifBlank { "info" })
    Surface(Modifier.fillMaxWidth(), shape = RoundedCornerShape(16.dp), color = tone.container, contentColor = tone.ink) {
        Row(Modifier.padding(16.dp)) {
            SlIcon(if (block.text("tone") == "success") "check" else "info", null, size = 20.dp)
            Column(Modifier.padding(start = 12.dp).weight(1f)) {
                if (block.text("title").isNotBlank()) Text(block.text("title"), style = MaterialTheme.typography.titleSmall)
                if (block.text("text").isNotBlank()) Text(block.text("text"), style = MaterialTheme.typography.bodyMedium)
                block.items("links").forEach { link ->
                    TextButton(onClick = { scope.open(link) }, colors = ButtonDefaults.textButtonColors(contentColor = tone.ink), contentPadding = PaddingValues(horizontal = 0.dp)) { Text(link.text("label")) }
                }
            }
        }
    }
}

// ---------------------------------------------------------------- Fakta & angka
/** Label dan nilai: sebaris bila pendek, bertumpuk bila panjang. Tekan lama untuk menyalin. */
@Composable fun FactRow(fact: JSONObject, scope: BlockScope) {
    val value = fact.text("value"); val label = fact.text("label")
    val link = scope.opens(fact)
    val copy = rememberCopy(scope.model)
    val ink = when (fact.text("tone")) { "danger" -> MaterialTheme.colorScheme.error; "success" -> SlColor.success600; "warning" -> SlColor.warning700; else -> if (link) SlColor.link else SlColor.text }
    val modifier = Modifier.fillMaxWidth()
        .combinedClickable(onClickLabel = if (link) "Buka $value" else null, onLongClickLabel = "Salin", onLongClick = { copy(value) }, onClick = { if (link) scope.open(fact) })
        .heightIn(min = 48.dp).padding(horizontal = 16.dp, vertical = 10.dp)
    if (label.isBlank()) Box(modifier, contentAlignment = Alignment.CenterStart) { Text(value, style = MaterialTheme.typography.bodyLarge, color = ink) }
    else if (label.length <= 24 && value.length <= 22 && '\n' !in value) Row(modifier, verticalAlignment = Alignment.CenterVertically) {
        Text(label, Modifier.weight(1f).padding(end = 12.dp), style = MaterialTheme.typography.bodyMedium, color = SlColor.textMuted)
        Text(value, style = MaterialTheme.typography.bodyLarge, color = ink)
    } else Column(modifier, verticalArrangement = Arrangement.Center) {
        Text(label, style = MaterialTheme.typography.bodySmall, color = SlColor.textMuted)
        Text(value, Modifier.padding(top = 2.dp), style = MaterialTheme.typography.bodyLarge, color = ink)
    }
}

@Composable fun rememberCopy(model: AppModel): (String) -> Unit {
    val clipboard = androidx.compose.ui.platform.LocalClipboard.current
    val work = rememberCoroutineScope()
    val haptic = LocalHapticFeedback.current
    return { text ->
        haptic.performHapticFeedback(HapticFeedbackType.LongPress)
        work.launchCopy(clipboard, text); if (android.os.Build.VERSION.SDK_INT < 33) model.notice = "Disalin."
    }
}
private fun kotlinx.coroutines.CoroutineScope.launchCopy(clipboard: androidx.compose.ui.platform.Clipboard, text: String) {
    launch { clipboard.setClipEntry(androidx.compose.ui.platform.ClipEntry(android.content.ClipData.newPlainText("SimLahan", text))) }
}

@Composable private fun StatsView(items: List<JSONObject>, scope: BlockScope) {
    BoxWithConstraints(Modifier.fillMaxWidth()) {
        val columns = when { maxWidth >= 840.dp -> 4; maxWidth >= 560.dp -> 3; else -> 2 }.coerceAtMost(maxOf(items.size, 1))
        Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
            items.chunked(columns).forEach { row ->
                Row(Modifier.height(IntrinsicSize.Min), horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    row.forEach { item ->
                        SlCard(Modifier.weight(1f).fillMaxHeight(), onClick = if (scope.opens(item)) ({ scope.open(item) }) else null) {
                            Text(item.text("value"), style = if (item.text("value").length > 12) MaterialTheme.typography.titleMedium else MaterialTheme.typography.headlineSmall, color = if (scope.opens(item)) SlColor.link else SlColor.text)
                            Text(item.text("label"), Modifier.padding(top = 2.dp), style = MaterialTheme.typography.bodyMedium, color = SlColor.textMuted)
                            if (item.text("note").isNotBlank()) Text(item.text("note"), style = MaterialTheme.typography.bodySmall, color = SlColor.textMuted)
                        }
                    }
                    if (row.size < columns && items.size > columns) Spacer(Modifier.weight((columns - row.size).toFloat()))
                }
            }
        }
    }
}

@Composable private fun BarRow(item: JSONObject) {
    val color = parseColor(item.text("color")) ?: SlColor.primary
    Column(Modifier.fillMaxWidth().semantics(mergeDescendants = true) { }) {
        Row { Text(item.text("label"), Modifier.weight(1f), style = MaterialTheme.typography.bodyMedium, color = SlColor.text); Text(item.text("value"), Modifier.padding(start = 12.dp), style = MaterialTheme.typography.labelLarge, color = SlColor.text) }
        Box(Modifier.padding(top = 6.dp).fillMaxWidth().height(8.dp).clip(CircleShape).background(MaterialTheme.colorScheme.surfaceContainerHighest)) {
            Box(Modifier.fillMaxWidth((item.optDouble("percent", 0.0) / 100).coerceIn(0.0, 1.0).toFloat()).fillMaxHeight().clip(CircleShape).background(color))
        }
    }
}

// ---------------------------------------------------------------- Daftar
@Composable private fun ListView(block: JSONObject, items: List<JSONObject>, scope: BlockScope) {
    val limit = block.optInt("limit").takeIf { it in 1 until items.size } ?: items.size
    var all by rememberSaveable { mutableStateOf(false) }
    if (items.isEmpty()) {
        SlCard(Modifier.fillMaxWidth()) { Text(block.text("empty", "Belum ada data."), style = MaterialTheme.typography.bodyMedium, color = SlColor.textMuted) }
        return
    }
    val shown = if (all) items else items.take(limit)
    Column(Modifier.animateContentSize()) {
        shown.forEachIndexed { index, item -> BlockRow(item, scope, index, shown.size) }
        if (limit < items.size) SlTextButton(onClick = { all = !all }, Modifier.align(Alignment.CenterHorizontally)) { Text(if (all) "Tampilkan lebih sedikit" else "Tampilkan semua (${items.size})") }
    }
}

/** Satu baris daftar: kode, judul, status, fakta ringkas, dan tindakannya. */
@Composable fun BlockRow(item: JSONObject, scope: BlockScope, index: Int, count: Int, menu: List<Pair<String, () -> Unit>> = emptyList(), onClick: (() -> Unit)? = null) {
    val open = onClick ?: if (scope.opens(item)) ({ scope.open(item) }) else null
    var held by remember { mutableStateOf(false) }
    val haptic = LocalHapticFeedback.current
    Surface(Modifier.fillMaxWidth().padding(vertical = 1.dp), shape = slSegmentShape(index, count), color = SlColor.surface, contentColor = SlColor.text) {
        Box {
            val touch = if (open == null && menu.isEmpty()) Modifier else Modifier.combinedClickable(enabled = !scope.model.busy, role = Role.Button, onLongClickLabel = if (menu.isEmpty()) null else "Pilihan lain",
                onLongClick = if (menu.isEmpty()) null else ({ haptic.performHapticFeedback(HapticFeedbackType.LongPress); held = true }), onClick = { open?.invoke() })
            Row(Modifier.fillMaxWidth().then(touch).heightIn(min = 56.dp).padding(horizontal = 16.dp, vertical = 12.dp)) {
                when {
                    item.text("image").isNotBlank() -> RemoteImage(scope.model, item.text("image"), item.text("title"), Modifier.padding(end = 14.dp).size(56.dp), zoom = false)
                    item.text("icon").isNotBlank() -> Box(Modifier.padding(end = 14.dp)) { SlIconBadge(slBlockIcon(item.text("icon"))) }
                    item.text("color").isNotBlank() -> Box(Modifier.padding(end = 12.dp, top = 6.dp).size(12.dp).clip(CircleShape).background(parseColor(item.text("color")) ?: SlColor.primary))
                }
                Column(Modifier.weight(1f)) {
                    Row(verticalAlignment = Alignment.Top) {
                        Column(Modifier.weight(1f)) {
                            if (item.text("overline").isNotBlank()) Text(item.text("overline"), style = MaterialTheme.typography.labelMedium, color = SlColor.textMuted)
                            Text(item.text("title").ifBlank { item.text("overline").ifBlank { "Tanpa nama" } }, style = MaterialTheme.typography.bodyLarge, fontWeight = FontWeight.Medium, color = SlColor.text)
                        }
                        item.optJSONObject("badge")?.let { SlBadge(it, Modifier.padding(start = 8.dp).widthIn(max = 150.dp)) }
                        if (item.text("url").isNotBlank()) SlIcon("external", "Buka di peramban", Modifier.padding(start = 8.dp), SlColor.textMuted, 18.dp)
                    }
                    // Baris yang bisa dibuka cukup cuplikannya; isi lengkapnya ada di layar berikutnya.
                    if (item.text("subtitle").isNotBlank()) Text(item.text("subtitle"), Modifier.padding(top = 2.dp), maxLines = if (open == null) Int.MAX_VALUE else 2, overflow = TextOverflow.Ellipsis, style = MaterialTheme.typography.bodyMedium, color = SlColor.textMuted)
                    val facts = item.items("facts")
                    if (facts.isNotEmpty()) FactLine(facts)
                    if (item.has("percent")) LinearProgressIndicator(progress = { (item.optDouble("percent") / 100).coerceIn(0.0, 1.0).toFloat() }, Modifier.fillMaxWidth().padding(top = 8.dp).height(6.dp))
                    val chips = item.items("chips")
                    if (chips.isNotEmpty()) Box(Modifier.padding(top = 8.dp)) { ChipsView(chips, scope) }
                    val actions = item.items("actions")
                    if (actions.isNotEmpty()) FlowRow(Modifier.padding(top = 8.dp), horizontalArrangement = Arrangement.spacedBy(8.dp), verticalArrangement = Arrangement.spacedBy(4.dp)) {
                        actions.forEachIndexed { at, action -> ActionButton(action, scope, if (at == 0 && action.text("style") == "primary") SlButtonKind.Accent else SlButtonKind.Outline) }
                    }
                }
            }
            DropdownMenu(expanded = held, onDismissRequest = { held = false }) { menu.forEach { (label, run) -> DropdownMenuItem(text = { Text(label) }, onClick = { held = false; run() }) } }
        }
    }
}

/** Fakta ringkas dalam satu alinea: "Jenis Hukum · Prioritas Tinggi". */
@Composable private fun FactLine(facts: List<JSONObject>) {
    val muted = SlColor.textMuted; val text = SlColor.text
    Text(buildAnnotatedString {
        facts.forEachIndexed { index, fact ->
            if (index > 0) withStyle(SpanStyle(color = muted)) { append("  ·  ") }
            if (fact.text("label").isNotBlank()) withStyle(SpanStyle(color = muted)) { append(fact.text("label") + " ") }
            withStyle(SpanStyle(color = text, fontWeight = FontWeight.Medium)) { append(fact.text("value")) }
        }
    }, Modifier.padding(top = 4.dp), style = MaterialTheme.typography.bodySmall)
}

@Composable private fun LinkRow(link: JSONObject, scope: BlockScope) {
    val icon = when { link.text("url").isNotBlank() -> "external"; link.optBoolean("download") -> "download"; else -> "chevron_right" }
    SlRow(link.text("label"), onClick = { scope.open(link) }, enabled = !scope.model.busy, trailing = { SlIcon(icon, null, tint = SlColor.textMuted, size = 20.dp) })
}

@Composable private fun BulletsView(items: List<JSONObject>, ordered: Boolean, scope: BlockScope) = Column(Modifier.padding(horizontal = 4.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
    items.forEachIndexed { index, item ->
        Row {
            if (ordered) Text("${index + 1}.", Modifier.width(28.dp), style = MaterialTheme.typography.bodyLarge, color = SlColor.textMuted)
            else Box(Modifier.padding(top = 9.dp, end = 14.dp).size(6.dp).clip(CircleShape).background(SlColor.primary))
            Column {
                if (item.text("title").isNotBlank()) Text(item.text("title"), style = MaterialTheme.typography.bodyLarge, fontWeight = FontWeight.Medium, color = SlColor.text)
                if (item.text("text").isNotBlank()) LinkedText(item, scope, if (item.text("title").isBlank()) MaterialTheme.typography.bodyLarge else MaterialTheme.typography.bodyMedium, if (item.text("title").isBlank()) SlColor.text else SlColor.textMuted)
            }
        }
    }
}

// ---------------------------------------------------------------- Langkah & riwayat
@Composable private fun StepsView(items: List<JSONObject>, variant: String) = SlCard(Modifier.fillMaxWidth()) {
    items.forEachIndexed { index, item ->
        val state = item.text("state"); val done = state == "done"; val current = state == "current"
        val timeline = variant == "timeline"
        val color = parseColor(item.text("color")) ?: if (done || current || timeline) SlColor.primary else MaterialTheme.colorScheme.outlineVariant
        Row(Modifier.fillMaxWidth().height(IntrinsicSize.Min).semantics(mergeDescendants = true) { stateDescription = if (done) "Selesai" else if (current) "Sedang berjalan" else "" }) {
            Column(Modifier.width(28.dp).fillMaxHeight(), horizontalAlignment = Alignment.CenterHorizontally) {
                if (timeline) Box(Modifier.padding(top = 6.dp).size(10.dp).clip(CircleShape).background(color))
                else Box(Modifier.size(24.dp).clip(CircleShape).background(if (done || current) color else MaterialTheme.colorScheme.surfaceContainerHighest), contentAlignment = Alignment.Center) {
                    if (done) SlIcon("check", null, tint = SlColor.primaryFg, size = 16.dp)
                    else Text("${index + 1}", style = MaterialTheme.typography.labelMedium, color = if (current) SlColor.primaryFg else SlColor.textMuted)
                }
                if (index < items.lastIndex) Box(Modifier.padding(vertical = 4.dp).width(2.dp).weight(1f).background(if (done || timeline) color.copy(alpha = .4f) else MaterialTheme.colorScheme.outlineVariant))
            }
            Column(Modifier.padding(start = 12.dp, bottom = if (index < items.lastIndex) 18.dp else 0.dp).weight(1f)) {
                Text(item.text("title"), style = MaterialTheme.typography.bodyLarge, fontWeight = if (current) FontWeight.SemiBold else FontWeight.Medium, color = if (done || current || timeline || variant == "numbered" && state.isBlank()) SlColor.text else SlColor.textMuted)
                if (item.text("text").isNotBlank()) Text(item.text("text"), style = MaterialTheme.typography.bodyMedium, color = SlColor.textMuted)
            }
        }
    }
}

@Composable private fun ChipsView(items: List<JSONObject>, scope: BlockScope) = FlowRow(horizontalArrangement = Arrangement.spacedBy(6.dp), verticalArrangement = Arrangement.spacedBy(6.dp)) {
    items.forEach { chip ->
        val dot = parseColor(chip.text("color"))
        if (scope.opens(chip)) AssistChip(onClick = { scope.open(chip) }, label = { Text(chip.text("text")) })
        else if (dot != null) Surface(shape = RoundedCornerShape(8.dp), color = MaterialTheme.colorScheme.surfaceContainerHighest, contentColor = SlColor.text) {
            Row(Modifier.padding(horizontal = 8.dp, vertical = 3.dp), verticalAlignment = Alignment.CenterVertically) {
                Box(Modifier.size(8.dp).clip(CircleShape).background(dot)); Text(chip.text("text"), Modifier.padding(start = 6.dp), style = MaterialTheme.typography.labelMedium)
            }
        } else SlBadge(chip)
    }
}

// ---------------------------------------------------------------- Percakapan
@Composable private fun ThreadView(items: List<JSONObject>, scope: BlockScope) = Column(verticalArrangement = Arrangement.spacedBy(10.dp)) {
    if (items.isEmpty()) Text("Belum ada pesan.", Modifier.padding(horizontal = 4.dp), style = MaterialTheme.typography.bodyMedium, color = SlColor.textMuted)
    items.forEach { entry ->
        ChatBubble(entry.text("author"), entry.text("text"), entry.text("time"), entry.optBoolean("mine")) {
            val attachment = entry.optJSONObject("attachment") ?: if (entry.text("path").isNotBlank()) JSONObject().put("path", entry.text("path")).put("download", true).put("label", entry.text("attachment", "Buka lampiran")) else null
            if (attachment != null) AssistChip(onClick = { scope.open(attachment) }, label = { Text(attachment.text("label", "Buka lampiran")) }, leadingIcon = { SlIcon("paperclip", null, size = AssistChipDefaults.IconSize) })
        }
    }
}

@Composable fun ChatBubble(author: String, text: String, time: String, mine: Boolean, extra: @Composable () -> Unit = {}) {
    Column(Modifier.fillMaxWidth(), horizontalAlignment = if (mine) Alignment.End else Alignment.Start) {
        if (!mine && author.isNotBlank()) Text(author, Modifier.padding(start = 12.dp, bottom = 2.dp), style = MaterialTheme.typography.labelMedium, color = SlColor.textMuted)
        Surface(Modifier.widthIn(max = 320.dp), color = if (mine) MaterialTheme.colorScheme.primary else MaterialTheme.colorScheme.surfaceContainerHigh,
            contentColor = if (mine) MaterialTheme.colorScheme.onPrimary else SlColor.text,
            shape = RoundedCornerShape(topStart = 20.dp, topEnd = 20.dp, bottomStart = if (mine) 20.dp else 4.dp, bottomEnd = if (mine) 4.dp else 20.dp)) {
            Text(text, Modifier.padding(horizontal = 14.dp, vertical = 10.dp), style = MaterialTheme.typography.bodyLarge)
        }
        extra()
        if (time.isNotBlank()) Text(time, Modifier.padding(horizontal = 12.dp, vertical = 2.dp), style = MaterialTheme.typography.labelSmall, color = SlColor.textMuted)
    }
}

// ---------------------------------------------------------------- Peta & gambar
/** Kartu peta: garis besar bidang digambar langsung; ketuk untuk membuka peta penuh. */
@Composable private fun MapCard(block: JSONObject, scope: BlockScope) {
    val model = scope.model
    val layered = block.optBoolean("layers")
    val source = block.text("source")
    var shape by remember(block) { mutableStateOf(block.optJSONObject("geometry")) }
    var failed by remember(block) { mutableStateOf(false) }
    var open by remember { mutableStateOf(false) }
    LaunchedEffect(source) {
        if (source.isNotBlank() && shape == null) try { shape = model.api.call("workflow/?path=${encoded(source)}", authenticated = model.api.hasSession).optJSONObject("data"); failed = shape == null }
        catch (e: kotlinx.coroutines.CancellationException) { throw e } catch (_: Exception) { failed = true }
    }
    val outline = remember(shape) { shape?.let(::outlines).orEmpty() }
    SlCard(Modifier.fillMaxWidth().testTag("blok.peta"), onClick = { if (layered) scope.mapOpen = true else if (shape != null) open = true }, contentPadding = PaddingValues(0.dp)) {
        Box(Modifier.fillMaxWidth().height(if (layered) 96.dp else 168.dp).background(if (SlColor.dark) Color(0xFF17251F) else Color(0xFFE3EFE6)), contentAlignment = Alignment.Center) {
            if (outline.isNotEmpty()) Sketch(outline, slTone(block.text("tone").ifBlank { "info" }).ink)
            else SlIcon("map", null, tint = SlColor.textMuted, size = 40.dp)
        }
        Row(Modifier.fillMaxWidth().padding(horizontal = 16.dp, vertical = 12.dp), verticalAlignment = Alignment.CenterVertically) {
            Text(block.text("label").ifBlank { "Peta" }, Modifier.weight(1f), style = MaterialTheme.typography.bodyLarge, color = SlColor.text)
            Text(if (failed) "Belum dapat dimuat" else if (!layered && shape == null) "Memuat…" else "Buka peta", style = MaterialTheme.typography.labelLarge, color = if (failed) SlColor.textMuted else SlColor.link)
        }
    }
    if (open) shape?.let { geometry -> NativeMapDialog(geometry.toString(), geometry.text("type", "Point"), { open = false }, { open = false }, readOnly = true) }
}

/** Garis luar semua bidang dalam GeoJSON (bujur, lintang); titik menjadi satu koordinat. */
fun outlines(geometry: JSONObject, depth: Int = 0): List<List<Pair<Double, Double>>> {
    if (depth > 8) return emptyList()
    fun lines(value: JSONArray, level: Int): List<List<Pair<Double, Double>>> = when {
        level > 6 || value.length() == 0 -> emptyList()
        value.opt(0) is Number -> listOf(listOf(value.optDouble(0) to value.optDouble(1)))
        value.optJSONArray(0)?.opt(0) is Number -> listOf((0 until value.length()).mapNotNull { value.optJSONArray(it)?.let { pair -> pair.optDouble(0) to pair.optDouble(1) } })
        else -> (0 until value.length()).flatMap { value.optJSONArray(it)?.let { part -> lines(part, level + 1) }.orEmpty() }
    }
    return geometry.items("features").flatMap { outlines(it, depth + 1) } + geometry.items("geometries").flatMap { outlines(it, depth + 1) } +
        geometry.optJSONObject("geometry")?.let { outlines(it, depth + 1) }.orEmpty() + geometry.optJSONArray("coordinates")?.let { lines(it, 0) }.orEmpty()
}

@Composable private fun Sketch(shapes: List<List<Pair<Double, Double>>>, color: Color) {
    val grid = SlColor.textMuted.copy(alpha = .15f)
    Canvas(Modifier.fillMaxSize()) {
        for (step in 1..6) { val x = size.width * step / 7; drawLine(grid, Offset(x, 0f), Offset(x, size.height)) }
        for (step in 1..3) { val y = size.height * step / 4; drawLine(grid, Offset(0f, y), Offset(size.width, y)) }
        val all = shapes.flatten()
        val west = all.minOf { it.first }; val east = all.maxOf { it.first }; val south = all.minOf { it.second }; val north = all.maxOf { it.second }
        val span = maxOf(east - west, north - south, 1e-9)
        val room = minOf(size.width, size.height) * .7f
        val scale = (minOf(size.width * .85 / maxOf(east - west, 1e-9), size.height * .7 / maxOf(north - south, 1e-9))).coerceAtMost(room / span * 2)
        fun place(point: Pair<Double, Double>) = Offset((size.width / 2 + (point.first - (west + east) / 2) * scale).toFloat(), (size.height / 2 - (point.second - (south + north) / 2) * scale).toFloat())
        shapes.take(400).forEach { shape ->
            if (shape.size == 1) { drawCircle(color.copy(alpha = .25f), 12.dp.toPx(), place(shape[0])); drawCircle(color, 6.dp.toPx(), place(shape[0])) }
            else {
                val path = Path().apply { shape.forEachIndexed { index, point -> place(point).let { if (index == 0) moveTo(it.x, it.y) else lineTo(it.x, it.y) } } }
                if (shape.first() == shape.last()) drawPath(path, color.copy(alpha = .22f))
                drawPath(path, color, style = Stroke(1.5.dp.toPx()))
            }
        }
    }
}

/** Gambar dari server; ketuk untuk memperbesar dengan cubitan. */
@Composable fun RemoteImage(model: AppModel, path: String, label: String, modifier: Modifier, zoom: Boolean) {
    var picture by remember(path) { mutableStateOf<ImageBitmap?>(null) }
    var failed by remember(path) { mutableStateOf(false) }
    var open by remember { mutableStateOf(false) }
    LaunchedEffect(path) {
        val file = model.image(path)
        picture = withContext(Dispatchers.IO) {
            runCatching {
                val bounds = android.graphics.BitmapFactory.Options().apply { inJustDecodeBounds = true }
                android.graphics.BitmapFactory.decodeFile(file!!.path, bounds)
                val sample = generateSequence(1) { it * 2 }.first { maxOf(bounds.outWidth, bounds.outHeight) / it <= 2048 }
                android.graphics.BitmapFactory.decodeFile(file.path, android.graphics.BitmapFactory.Options().apply { inSampleSize = sample })!!.asImageBitmap()
            }.getOrNull()
        }
        failed = picture == null
    }
    Box(modifier.clip(RoundedCornerShape(12.dp)).background(MaterialTheme.colorScheme.surfaceContainerHighest)
        .then(if (zoom && picture != null) Modifier.clickable(onClickLabel = "Perbesar gambar") { open = true } else Modifier), contentAlignment = Alignment.Center) {
        picture?.let { Image(it, label.ifBlank { "Gambar" }, Modifier.fillMaxSize(), contentScale = ContentScale.Crop) }
            ?: if (failed) SlIcon("image", "Gambar belum dapat dimuat", tint = SlColor.textMuted) else Unit
    }
    if (open) picture?.let { image ->
        Dialog(onDismissRequest = { open = false }, properties = DialogProperties(usePlatformDefaultWidth = false, decorFitsSystemWindows = false)) {
            SlFullScreen(label.ifBlank { "Gambar" }, close = { open = false }, padded = false) {
                var scale by remember { mutableFloatStateOf(1f) }; var shift by remember { mutableStateOf(Offset.Zero) }
                Box(Modifier.fillMaxSize().background(Color.Black).pointerInput(Unit) { detectTransformGestures { _, pan, change, _ -> scale = (scale * change).coerceIn(1f, 6f); shift = if (scale == 1f) Offset.Zero else shift + pan } }, contentAlignment = Alignment.Center) {
                    Image(image, label, Modifier.fillMaxSize().graphicsLayer { scaleX = scale; scaleY = scale; translationX = shift.x; translationY = shift.y }, contentScale = ContentScale.Fit)
                }
            }
        }
    }
}

// ---------------------------------------------------------------- Tindakan
@Composable private fun ActionButton(action: JSONObject, scope: BlockScope, kind: SlButtonKind, modifier: Modifier = Modifier) {
    val look = if (action.text("style") == "danger") SlButtonKind.Danger else kind
    val icon = if (action.optBoolean("download")) "download" else if (action.text("url").isNotBlank()) "external" else null
    SlButton(onClick = { scope.open(action) }, modifier, enabled = !scope.model.busy, kind = look, icon = icon) { Text(action.text("label")) }
}

@Composable private fun ActionsView(items: List<JSONObject>, scope: BlockScope) = BoxWithConstraints(Modifier.fillMaxWidth()) {
    val wide = maxWidth >= 560.dp
    val kind = { action: JSONObject -> if (action.text("style") == "primary") SlButtonKind.Primary else SlButtonKind.Accent }
    if (wide || items.all { it.text("label").length <= 12 }) FlowRow(horizontalArrangement = Arrangement.spacedBy(8.dp), verticalArrangement = Arrangement.spacedBy(4.dp)) { items.forEach { ActionButton(it, scope, kind(it)) } }
    else Column(verticalArrangement = Arrangement.spacedBy(8.dp)) { items.forEach { ActionButton(it, scope, kind(it), Modifier.fillMaxWidth().heightIn(min = 48.dp)) } }
}

@Composable private fun FormButton(block: JSONObject, scope: BlockScope) = Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
    if (block.text("intro").isNotBlank()) Text(block.text("intro"), Modifier.padding(horizontal = 4.dp), style = MaterialTheme.typography.bodyMedium, color = SlColor.textMuted)
    SlButton(onClick = { scope.open(block) }, Modifier.fillMaxWidth().heightIn(min = 48.dp), enabled = !scope.model.busy, kind = if (block.text("style") == "danger") SlButtonKind.Danger else SlButtonKind.Primary) { Text(block.text("label", "Lanjutkan")) }
    block.items("others").forEach { other -> SlOutlineButton(onClick = { scope.open(other) }, Modifier.fillMaxWidth().heightIn(min = 48.dp), enabled = !scope.model.busy) { Text(other.text("label")) } }
    if (block.text("note").isNotBlank()) Text(block.text("note"), Modifier.padding(horizontal = 4.dp), style = MaterialTheme.typography.bodySmall, color = SlColor.textMuted)
}

@Composable private fun TabsView(items: List<JSONObject>, scope: BlockScope) {
    val selected = items.indexOfFirst { it.optBoolean("active") }.coerceAtLeast(0)
    Row(Modifier.fillMaxWidth().horizontalScroll(rememberScrollState()), horizontalArrangement = Arrangement.spacedBy(8.dp)) {
        items.forEachIndexed { index, item ->
            FilterChip(selected = index == selected, onClick = { if (index != selected) { if (item.optJSONObject("open") != null) scope.open(item) else scope.turn(item.text("path")) } },
                label = { Text(item.text("label") + item.text("count").let { if (it.isBlank()) "" else " ($it)" }) }, modifier = Modifier.semantics { if (index == selected) stateDescription = "Tab aktif" })
        }
    }
}

@Composable private fun PagerView(block: JSONObject, scope: BlockScope) = Row(Modifier.fillMaxWidth(), verticalAlignment = Alignment.CenterVertically) {
    IconButton(onClick = { scope.turn(block.text("previous")) }, enabled = block.text("previous").isNotBlank()) { SlIcon("chevron_right", "Halaman sebelumnya", Modifier.rotate(180f)) }
    Text(block.text("label"), Modifier.weight(1f), style = MaterialTheme.typography.labelLarge, color = SlColor.textMuted, textAlign = androidx.compose.ui.text.style.TextAlign.Center)
    IconButton(onClick = { scope.turn(block.text("next")) }, enabled = block.text("next").isNotBlank()) { SlIcon("chevron_right", "Halaman berikutnya") }
}

@Composable private fun DisclosureView(block: JSONObject, scope: BlockScope) {
    var open by rememberSaveable { mutableStateOf(block.optBoolean("open")) }
    Surface(Modifier.fillMaxWidth(), shape = RoundedCornerShape(20.dp), color = SlColor.surface, contentColor = SlColor.text) {
        Column(Modifier.animateContentSize()) {
            Row(Modifier.fillMaxWidth().clickable(role = Role.Button, onClickLabel = if (open) "Tutup" else "Buka") { open = !open }.heightIn(min = 56.dp).padding(horizontal = 16.dp, vertical = 8.dp)
                .semantics { stateDescription = if (open) "Terbuka" else "Tertutup" }, verticalAlignment = Alignment.CenterVertically) {
                Text(block.text("title"), Modifier.weight(1f), style = MaterialTheme.typography.titleSmall)
                SlIcon("chevron_down", null, Modifier.rotate(if (open) 180f else 0f), SlColor.textMuted)
            }
            if (open) Column(Modifier.padding(start = 12.dp, end = 12.dp, bottom = 12.dp)) { BlockColumn(block.items("blocks"), scope) }
        }
    }
}

@Composable private fun ShortcutsView(items: List<JSONObject>, scope: BlockScope) = BoxWithConstraints(Modifier.fillMaxWidth()) {
    val columns = (maxWidth / 92.dp).toInt().coerceIn(3, 8)
    Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
        items.chunked(columns).forEach { row ->
            Row(horizontalArrangement = Arrangement.spacedBy(4.dp)) {
                row.forEach { item ->
                    Column(Modifier.weight(1f).clip(RoundedCornerShape(16.dp)).clickable(role = Role.Button) { scope.open(item) }.padding(vertical = 8.dp, horizontal = 2.dp), horizontalAlignment = Alignment.CenterHorizontally) {
                        SlIconBadge(slBlockIcon(item.text("icon")), size = 52.dp)
                        Text(item.text("label"), Modifier.padding(top = 6.dp), style = MaterialTheme.typography.labelMedium, color = SlColor.text, maxLines = 2, overflow = TextOverflow.Ellipsis, textAlign = androidx.compose.ui.text.style.TextAlign.Center)
                    }
                }
                if (row.size < columns) Spacer(Modifier.weight((columns - row.size).toFloat()))
            }
        }
    }
}

// ---------------------------------------------------------------- Simulasi biaya
/** Hitungan yang sama dengan simulasi di portal: luas x tarif x lama. */
class CostSimulator(private val block: JSONObject) {
    fun years(scheme: String): IntRange = if (scheme == "sewa") maxOf(block.optDouble("lease_min", 1.0).toInt(), 1).let { it..maxOf(block.optDouble("lease_max", 1.0).toInt(), it) }
        else maxOf(block.optDouble("uwt_term", 30.0).toInt(), 1).let { it..it }
    fun total(scheme: String, years: Int): java.math.BigDecimal = number("area") * number(if (scheme == "sewa") "lease_rate" else "uwt_rate") * java.math.BigDecimal(years)
    fun note(scheme: String): String {
        val range = years(scheme)
        return if (scheme == "sewa") "Masa sewa ${range.first}${if (range.last > range.first) "–${range.last}" else ""} tahun. Perkiraan, belum termasuk pajak."
        else "UWT untuk ${range.first} tahun${if (number("admin_fee").signum() > 0) " + biaya administrasi ${rupiah(number("admin_fee"))}" else ""}. Perkiraan."
    }
    private fun number(name: String) = java.math.BigDecimal(block.opt(name)?.toString() ?: "0")
    companion object { fun rupiah(value: java.math.BigDecimal) = "Rp " + "%,d".format(SlLocaleId, value.setScale(0, java.math.RoundingMode.HALF_UP).toBigInteger()) }
}

@Composable private fun SimulatorView(block: JSONObject) {
    val schemes = block.items("schemes")
    val simulator = remember(block) { CostSimulator(block) }
    var scheme by rememberSaveable { mutableStateOf(schemes.firstOrNull()?.text("value").orEmpty()) }
    val range = simulator.years(scheme)
    var years by rememberSaveable(scheme) { mutableIntStateOf(range.first) }
    SlCard(Modifier.fillMaxWidth()) {
        if (schemes.size > 1) SingleChoiceSegmentedButtonRow(Modifier.fillMaxWidth().padding(bottom = 12.dp)) {
            schemes.forEachIndexed { index, item -> SegmentedButton(selected = scheme == item.text("value"), onClick = { scheme = item.text("value") }, shape = SegmentedButtonDefaults.itemShape(index, schemes.size)) { Text(item.text("label"), maxLines = 1) } }
        }
        Text(CostSimulator.rupiah(simulator.total(scheme, years)), style = MaterialTheme.typography.headlineMedium, color = SlColor.text)
        Text("${CostSimulator.rupiah(simulator.total(scheme, 1))} per tahun", style = MaterialTheme.typography.bodyMedium, color = SlColor.textMuted)
        Text("Lama: $years tahun", Modifier.padding(top = 12.dp), style = MaterialTheme.typography.labelLarge, color = SlColor.text)
        if (range.last > range.first) Slider(years.toFloat(), { years = Math.round(it) }, Modifier.semantics { contentDescription = "Lama dalam tahun" }, valueRange = range.first.toFloat()..range.last.toFloat(), steps = range.last - range.first - 1)
        Text(simulator.note(scheme), Modifier.padding(top = 4.dp), style = MaterialTheme.typography.bodySmall, color = SlColor.textMuted)
    }
}

// ---------------------------------------------------------------- Saringan halaman
/** Formulir pencarian halaman sebagai kolom cari dan deretan chip; hasilnya berganti di tempat. */
@Composable private fun FilterBar(block: JSONObject, scope: BlockScope) {
    val form = scope.page?.form(block.optInt("form")) ?: return
    FormFilters(scope.model, form, block.items("others"), scope::open) { scope.turn(it) }
}

/** Isian formulir pencarian (GET) sebagai kolom cari dan chip; `turn` menerima alamat dengan isian yang baru. */
@Composable fun FormFilters(model: AppModel, form: JSONObject, others: List<JSONObject> = emptyList(), open: (JSONObject) -> Unit = {}, turn: (String) -> Unit) {
    val fields = form.items("fields").filter { it.text("type") != "hidden" && !it.optBoolean("disabled") }
    val values = remember(form) { mutableStateMapOf<String, String>().apply { form.items("fields").forEach { put(it.getString("name"), it.text("value")) } } }
    fun apply(name: String, value: String) { values[name] = value; turn(model.searchAddress(form, values.toMap())) }
    val search = fields.firstOrNull { it.text("type") in setOf("text", "search", "") && it.items("choices").isEmpty() }
    Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
        if (search != null) {
            val name = search.getString("name")
            SlSearchField(values[name].orEmpty(), { text -> values[name] = text; if (text.isEmpty() && search.text("value").isNotEmpty()) apply(name, "") },
                placeholder = search.text("label").ifBlank { "Cari" }, onSearch = { apply(name, values[name].orEmpty()) })
        }
        val rest = fields.filter { it !== search }
        if (rest.isNotEmpty() || others.isNotEmpty()) Row(Modifier.fillMaxWidth().horizontalScroll(rememberScrollState()), horizontalArrangement = Arrangement.spacedBy(8.dp)) {
            rest.forEach { field -> FilterFieldChip(field, values[field.getString("name")].orEmpty()) { apply(field.getString("name"), it) } }
            others.forEach { other -> AssistChip(onClick = { open(other) }, label = { Text(other.text("label")) }) }
        }
    }
}

@Composable private fun FilterFieldChip(field: JSONObject, value: String, change: (String) -> Unit) {
    var open by remember { mutableStateOf(false) }
    val label = field.text("label"); val type = field.text("type")
    val choices = field.items("choices")
    if (type == "boolean") {
        val on = value == "on" || value.equals("true", true)
        FilterChip(on, { change(if (on) "false" else "true") }, { Text(label) }, leadingIcon = if (on) ({ SlIcon("check", null, size = FilterChipDefaults.IconSize) }) else null)
        return
    }
    val picked = if (type == "multiple") runCatching { JSONArray(value).let { a -> (0 until a.length()).map { a.optString(it) } } }.getOrDefault(emptyList()) else listOf(value).filter { it.isNotBlank() }
    val names = choices.filter { it.text("value") in picked }.joinToString(", ") { it.text("label") }.ifBlank { if (choices.isEmpty()) summaryValue(value) else "" }
    FilterChip(picked.isNotEmpty(), { open = true }, { Text(if (picked.isEmpty()) label else "$label: $names", Modifier.widthIn(max = 240.dp), maxLines = 1, overflow = TextOverflow.Ellipsis) },
        trailingIcon = { SlIcon("chevron_down", null, size = FilterChipDefaults.IconSize) })
    if (!open) return
    if (choices.isNotEmpty()) OptionSheet(label, choices.map { it.text("value") to it.text("label") }, picked, multiple = type == "multiple", close = { open = false }) { chosen ->
        change(if (type == "multiple") JSONArray(chosen).toString() else chosen.firstOrNull().orEmpty())
    } else {
        var text by remember { mutableStateOf(value) }
        if (type == "date") {
            val state = rememberDatePickerState(initialSelectedDateMillis = runCatching { java.time.LocalDate.parse(value.take(10)).atStartOfDay(java.time.ZoneOffset.UTC).toInstant().toEpochMilli() }.getOrNull())
            DatePickerDialog(onDismissRequest = { open = false },
                confirmButton = { TextButton(onClick = { open = false; change(state.selectedDateMillis?.let { java.time.Instant.ofEpochMilli(it).atZone(java.time.ZoneOffset.UTC).toLocalDate().toString() }.orEmpty()) }) { Text("Pilih") } },
                dismissButton = { TextButton(onClick = { open = false; if (value.isNotBlank()) change("") }) { Text(if (value.isBlank()) "Batal" else "Hapus") } }) { DatePicker(state) }
        } else SlDialog(onDismissRequest = { open = false }, title = label, text = {
            SlTextField(text, { text = it }, label = null, keyboardOptions = androidx.compose.foundation.text.KeyboardOptions(keyboardType = if (type == "number") androidx.compose.ui.text.input.KeyboardType.Decimal else androidx.compose.ui.text.input.KeyboardType.Text))
        }, confirmButton = { SlDialogButton("Terapkan", { open = false; change(text) }) }, dismissButton = { SlDialogButton(if (value.isBlank()) "Batal" else "Hapus", { open = false; if (value.isNotBlank()) change("") }) })
    }
}

/** Lembar bawah berisi pilihan; dengan kotak cari bila pilihannya banyak. */
@Composable fun OptionSheet(title: String, options: List<Pair<String, String>>, selected: List<String>, multiple: Boolean = false, close: () -> Unit, pick: (List<String>) -> Unit) {
    var lookup by remember { mutableStateOf("") }
    var chosen by remember { mutableStateOf(selected) }
    ModalBottomSheet(onDismissRequest = close, sheetState = rememberModalBottomSheetState(skipPartiallyExpanded = options.size > 8), containerColor = MaterialTheme.colorScheme.surfaceContainerLow) {
        Row(Modifier.fillMaxWidth().padding(start = 24.dp, end = 12.dp, bottom = 8.dp), verticalAlignment = Alignment.CenterVertically) {
            Text(title, Modifier.weight(1f).semantics { heading() }, style = MaterialTheme.typography.titleLarge, color = SlColor.text)
            if (multiple) TextButton(onClick = { close(); pick(chosen) }) { Text("Terapkan") }
        }
        if (options.size > 8) SlSearchField(lookup, { lookup = it }, placeholder = "Cari pilihan", modifier = Modifier.padding(horizontal = 16.dp, vertical = 8.dp))
        androidx.compose.foundation.lazy.LazyColumn(Modifier.fillMaxWidth(), contentPadding = PaddingValues(bottom = 24.dp)) {
            val shown = options.filter { it.second.contains(lookup, true) }
            items(shown.size, { shown[it].first + it }) { index ->
                val (value, label) = shown[index]; val on = value in chosen || chosen.isEmpty() && value.isBlank()
                ListItem(headlineContent = { Text(label) }, leadingContent = { if (multiple) Checkbox(on, null) else RadioButton(on, null) },
                    modifier = Modifier.clickable(role = if (multiple) Role.Checkbox else Role.RadioButton) { if (multiple) chosen = if (on) chosen - value else chosen + value else { close(); pick(listOf(value)) } },
                    colors = ListItemDefaults.colors(containerColor = Color.Transparent))
            }
            if (shown.isEmpty()) item { Text("Tidak ada pilihan yang cocok.", Modifier.padding(24.dp), color = SlColor.textMuted) }
        }
    }
}
