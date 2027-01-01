@file:OptIn(ExperimentalMaterial3Api::class, ExperimentalLayoutApi::class)
package id.web.ptijs.simlahan

import android.content.Intent
import androidx.compose.foundation.horizontalScroll
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.LazyListScope
import androidx.compose.foundation.lazy.LazyListState
import androidx.compose.foundation.lazy.LazyRow
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.lazy.itemsIndexed
import androidx.compose.foundation.lazy.rememberLazyListState
import androidx.compose.foundation.rememberScrollState
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.outlined.Sort
import androidx.compose.material.icons.outlined.Add
import androidx.compose.material.icons.outlined.ArrowDownward
import androidx.compose.material.icons.outlined.ArrowUpward
import androidx.compose.material.icons.outlined.Edit
import androidx.compose.material.icons.outlined.MoreVert
import androidx.compose.material3.*
import androidx.compose.material3.pulltorefresh.PullToRefreshBox
import androidx.compose.runtime.*
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import kotlinx.coroutines.delay
import kotlinx.coroutines.flow.distinctUntilChanged
import kotlinx.coroutines.flow.filter
import org.json.JSONObject

/** Isi layar yang dimuat dari server: kerangka, galat dengan tombol ulang, tarik untuk memuat ulang, lalu daftarnya. */
@Composable fun SlContent(model: AppModel, route: Route, padding: PaddingValues, list: LazyListState = rememberLazyListState(), bottom: Int = 24, refresh: () -> Unit = { model.refresh(route) }, content: LazyListScope.() -> Unit) {
    var pulled by remember { mutableStateOf(false) }
    LaunchedEffect(route.loading) { if (!route.loading) pulled = false }
    LaunchedEffect(route.scrollToTop) { if (route.scrollToTop > 0) list.animateScrollToItem(0) }
    val top = Modifier.fillMaxSize().padding(top = padding.calculateTopPadding())
    when {
        route.hasContent -> PullToRefreshBox(isRefreshing = pulled, onRefresh = { pulled = true; refresh() }, modifier = top) {
            // Di layar lebar isi berada di kolom yang nyaman dibaca.
            BoxWithConstraints(Modifier.fillMaxSize(), contentAlignment = Alignment.TopCenter) {
                val side = maxOf(16.dp, (maxWidth - 880.dp) / 2)
                LazyColumn(Modifier.fillMaxSize().testTag("isi"), state = list, contentPadding = PaddingValues(start = side, end = side, top = 4.dp, bottom = padding.calculateBottomPadding() + bottom.dp), content = content)
            }
        }
        route.failure.isNotBlank() -> Box(top, contentAlignment = Alignment.Center) {
            SlEmptyState("info", "Belum bisa dibuka", route.failure) { SlButton(onClick = refresh, kind = SlButtonKind.Accent, icon = "refresh") { Text("Coba lagi") } }
        }
        else -> SlSkeleton(top)
    }
}

private fun AppModel.back(route: Route): (() -> Unit)? = if (canPop(route)) ({ goBack() }) else null

// ---------------------------------------------------------------- Beranda
@Composable fun HomeScreen(model: AppModel, route: HomeRoute) {
    val scope = rememberBlockScope(model, remember(route.content) { route.content?.let { PageRoute("/portal/akun/", page = it) } })
    val user = model.catalog.optJSONObject("user") ?: JSONObject()
    val name = user.text("name").ifBlank { route.content?.optJSONObject("header")?.text("title").orEmpty() }
    SlScreen(model, if (name.isBlank()) "Beranda" else "Halo, ${name.split(' ').first()}", large = true, loading = route.loading && route.hasContent) { padding ->
        SlContent(model, route, padding) {
            if (model.outboxCount > 0) item("antrean") { OutboxNotice(model) }
            blocks(route.content?.items("blocks").orEmpty(), scope)
            if (model.recents.isNotEmpty()) item("terakhir") { Recents(model) }
        }
    }
    BlockDialogs(scope)
}

@Composable private fun OutboxNotice(model: AppModel) = SlCard(Modifier.fillMaxWidth().padding(vertical = 6.dp), color = MaterialTheme.colorScheme.tertiaryContainer) {
    Row(verticalAlignment = Alignment.CenterVertically) {
        SlIcon("clock", null, tint = MaterialTheme.colorScheme.onTertiaryContainer)
        Text("${model.outboxCount} laporan menunggu jaringan.", Modifier.weight(1f).padding(horizontal = 12.dp), style = MaterialTheme.typography.bodyMedium, color = MaterialTheme.colorScheme.onTertiaryContainer)
        SlTextButton(onClick = { model.sendOutbox() }, enabled = !model.busy, color = MaterialTheme.colorScheme.onTertiaryContainer) { Text("Kirim") }
    }
}

@Composable private fun Recents(model: AppModel) = Column(Modifier.padding(top = 12.dp)) {
    SlSectionTitle("Terakhir dibuka")
    LazyRow(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
        items(model.recents, key = { it.toString() }) { entry ->
            SlCard(Modifier.width(184.dp).height(104.dp), onClick = { model.follow(entry, entry.text("title")) }) {
                Text(entry.text("kind"), style = MaterialTheme.typography.labelMedium, color = SlColor.textMuted, maxLines = 1, overflow = TextOverflow.Ellipsis)
                Text(entry.text("title"), Modifier.padding(top = 4.dp), style = MaterialTheme.typography.bodyLarge, color = SlColor.text, maxLines = 2, overflow = TextOverflow.Ellipsis)
            }
        }
    }
}

// ---------------------------------------------------------------- Data & layanan
@Composable fun DataScreen(model: AppModel, route: Route) {
    var search by rememberSaveable { mutableStateOf("") }
    val officer = model.isOfficer
    val found = model.resources.filter { "${it.label} ${it.module}".contains(search.trim(), true) }
    // Panduan peran ada di tab Akun.
    val pages = model.catalog.items("workspaces").filter { it.text("path") != GUIDE_PATH && it.text("label").contains(search.trim(), true) }
    val groups = found.groupBy { it.module }
    SlScreen(model, if (officer) "Data" else "Layanan", large = true, loading = route.loading) { padding ->
        SlContent(model, route, padding) {
            if (officer) item("cari") { SlSearchField(search, { search = it }, placeholder = "Cari data atau dasbor", modifier = Modifier.padding(vertical = 8.dp)) }
            if (pages.isNotEmpty() && (search.isNotBlank() || !officer)) item("layanan") { Workspaces(model, pages, if (officer) "Dasbor & layanan" else null) }
            when {
                !officer -> Unit
                // Banyak modul: satu tingkat per modul. Sedikit, atau sedang mencari: langsung datanya.
                search.isBlank() && found.size > 12 -> {
                    item("modul.judul") { SlSectionTitle("Modul") }
                    itemsIndexed(groups.keys.toList(), key = { _, name -> "modul:$name" }) { index, name ->
                        SegmentRow(index, groups.size, name, "${groups.getValue(name).size} jenis data", moduleIcon(name)) { model.openModule(name) }
                    }
                }
                else -> groups.forEach { (module, entries) ->
                    item("modul:$module") { SlSectionTitle(module) }
                    itemsIndexed(entries, key = { _, entry -> entry.key }) { index, entry -> SegmentRow(index, entries.size, entry.label, null, null) { model.openRecords(entry) } }
                }
            }
            if (pages.isNotEmpty() && search.isBlank() && officer) item("dasbor") { Workspaces(model, pages, "Dasbor & layanan") }
            if (found.isEmpty() && pages.isEmpty() && !route.loading) item("kosong") {
                if (search.isNotBlank()) SlEmptyState("search", "Tidak ditemukan", "Tidak ada yang cocok dengan \u201c$search\u201d.")
                else SlEmptyState("grid", "Belum ada menu", "Belum ada menu untuk akun ini. Hubungi administrator untuk memeriksa hak akses.")
            }
        }
    }
}

@Composable private fun Workspaces(model: AppModel, pages: List<JSONObject>, title: String?) = Column {
    if (title != null) SlSectionTitle(title) else Spacer(Modifier.height(8.dp))
    pages.forEachIndexed { index, page -> SegmentRow(index, pages.size, page.text("label"), null, slBlockIcon(page.text("icon"))) { model.follow(page) } }
}

private fun moduleIcon(module: String) = when {
    module.contains("komando", true) -> "command"; module.contains("lahan", true) || module.contains("kawasan", true) -> "map"
    module.contains("okumen", true) || module.contains("surat", true) -> "clipboard"; module.contains("engguna", true) -> "users"; else -> "folder"
}

@Composable fun SlSectionTitle(text: String) = Text(text, Modifier.padding(start = 4.dp, top = 20.dp, bottom = 8.dp), style = MaterialTheme.typography.titleMedium, color = SlColor.text)

@Composable private fun SegmentRow(index: Int, count: Int, title: String, subtitle: String?, icon: String?, onClick: () -> Unit) =
    Surface(onClick = onClick, modifier = Modifier.fillMaxWidth().padding(vertical = 1.dp), shape = slSegmentShape(index, count), color = SlColor.surface, contentColor = SlColor.text) { SlRow(title, supporting = subtitle, icon = icon) }

@Composable fun ModuleScreen(model: AppModel, route: ModuleRoute) {
    val entries = model.resources.filter { it.module == route.module }
    SlScreen(model, route.module, large = true, onBack = model.back(route), loading = route.loading) { padding ->
        SlContent(model, route, padding) {
            itemsIndexed(entries, key = { _, entry -> entry.key }) { index, entry -> SegmentRow(index, entries.size, entry.label, null, null) { model.openRecords(entry) } }
            if (entries.isEmpty()) item("kosong") { SlEmptyState("folder", "Belum ada data", "Modul ini belum tersedia untuk akun Anda.") }
        }
    }
}

// ---------------------------------------------------------------- Daftar data
@Composable fun RecordsScreen(model: AppModel, route: RecordsRoute) {
    var query by rememberSaveable { mutableStateOf(route.query) }
    val list = rememberLazyListState()
    val data = route.data ?: JSONObject()
    val results = data.items("results")
    LaunchedEffect(query) { if (query != route.query) { delay(400); route.query = query; model.refresh(route); route.scrollToTop++ } }
    LaunchedEffect(list, results.size) {
        snapshotFlow { list.layoutInfo.visibleItemsInfo.lastOrNull()?.index ?: 0 }.distinctUntilChanged()
            .filter { it >= list.layoutInfo.totalItemsCount - 6 && results.isNotEmpty() }.collect { model.loadMore(route) }
    }
    val canAdd = data.optBoolean("can_add")
    val expanded by remember { derivedStateOf { list.firstVisibleItemIndex == 0 } }
    val scope = rememberBlockScope(model, null)
    val copy = rememberCopy(model)
    SlScreen(model, route.label, large = true, onBack = model.back(route), loading = route.loading && route.hasContent, actions = { SortMenu(model, route, data.items("sorts")) },
        floatingActionButton = {
            if (canAdd) ExtendedFloatingActionButton(onClick = { if (!model.busy) model.newRecord(route.resource) }, expanded = expanded, icon = { Icon(Icons.Outlined.Add, "Tambah data") }, text = { Text("Tambah") })
        }) { padding ->
        SlContent(model, route, padding, list, if (canAdd) 96 else 24) {
            item("cari") { SlSearchField(query, { query = it }, placeholder = "Cari ${route.label.lowercase()}", modifier = Modifier.padding(vertical = 8.dp)) }
            val filters = data.items("filters")
            if (filters.isNotEmpty()) item("saringan") { RecordFilters(model, route, filters) }
            item("jumlah") {
                val count = data.optInt("count")
                Text(if (count == 0) "" else "%,d data".format(SlLocaleId, count), Modifier.padding(start = 4.dp, top = 8.dp, bottom = 8.dp), style = MaterialTheme.typography.labelLarge, color = SlColor.textMuted)
            }
            itemsIndexed(results, key = { _, record -> record.getString("id") }) { index, record ->
                val id = record.getString("id"); val title = record.text("title")
                BlockRow(record.optJSONObject("item") ?: fallbackItem(record), scope, index, results.size, onClick = { model.openRecord(route.resource, id, title) }, menu = listOf(
                    "Buka" to { model.openRecord(route.resource, id, title) },
                    "Salin nama" to { copy(title) },
                ))
            }
            if (results.isEmpty() && !route.loading) item("kosong") {
                if (query.isBlank() && route.filters.isEmpty()) SlEmptyState("folder", "Belum ada data", if (canAdd) "Ketuk Tambah untuk membuat data pertama." else "Data akan tampil di sini setelah tersedia.")
                else SlEmptyState("search", "Tidak ditemukan", "Ubah kata kunci atau saringannya.") {
                    SlButton(onClick = { query = ""; route.query = ""; route.filters.clear(); model.refresh(route) }, kind = SlButtonKind.Accent) { Text("Hapus semua saringan") }
                }
            }
            if (route.loadingMore) item("memuat") { Box(Modifier.fillMaxWidth().padding(16.dp), contentAlignment = Alignment.Center) { CircularProgressIndicator(Modifier.size(28.dp), strokeWidth = 3.dp) } }
        }
    }
}

/** Jawaban server lama (tanpa `item`): nilai kolom digabung sebagai keterangan. */
private fun fallbackItem(record: JSONObject): JSONObject {
    val values = record.optJSONArray("values")
    val text = values?.let { array -> (0 until array.length()).map { array.opt(it) }.map { if (it is JSONObject && NativeGeo.isGeometry(it)) "Lokasi/batas bidang" else it.toString() }.filter { it.isNotBlank() && it != "null" }.joinToString(" · ") }.orEmpty()
    return JSONObject().put("title", record.text("title")).put("subtitle", text)
}

@Composable private fun RecordFilters(model: AppModel, route: RecordsRoute, filters: List<JSONObject>) {
    var open by remember { mutableStateOf<JSONObject?>(null) }
    Row(Modifier.fillMaxWidth().horizontalScroll(rememberScrollState()), horizontalArrangement = Arrangement.spacedBy(8.dp)) {
        // Saringan yang sedang dipakai selalu di depan supaya terlihat tanpa menggeser.
        filters.sortedByDescending { it.optBoolean("active") }.forEach { filter ->
            val active = filter.optBoolean("active")
            val chosen = filter.items("choices").firstOrNull { it.optBoolean("selected") }
            FilterChip(active, { open = filter }, { Text(if (active && chosen != null) chosen.text("label") else filter.text("label"), Modifier.widthIn(max = 220.dp), maxLines = 1, overflow = TextOverflow.Ellipsis) },
                trailingIcon = { SlIcon("chevron_down", null, size = FilterChipDefaults.IconSize) })
        }
    }
    open?.let { filter ->
        val choices = filter.items("choices")
        val selected = choices.indexOfFirst { it.optBoolean("selected") }.coerceAtLeast(0)
        OptionSheet(filter.text("label"), choices.mapIndexed { index, choice -> index.toString() to choice.text("label") }, listOf(selected.toString()), close = { open = null }) { picked ->
            val names = filter.optJSONArray("params")?.let { array -> (0 until array.length()).map { array.optString(it) } }.orEmpty() + choices.flatMap { it.optJSONObject("params")?.keys()?.asSequence()?.toList().orEmpty() }
            names.forEach { route.filters.remove(it) }
            choices.getOrNull(picked.first().toInt())?.optJSONObject("params")?.let { params -> params.keys().forEach { route.filters[it] = params.text(it) } }
            model.refresh(route); route.scrollToTop++
        }
    }
}

@Composable private fun SortMenu(model: AppModel, route: RecordsRoute, sorts: List<JSONObject>) {
    if (sorts.isEmpty()) return
    var open by remember { mutableStateOf(false) }
    Box {
        IconButton(onClick = { open = true }) { Icon(Icons.AutoMirrored.Outlined.Sort, "Urutkan") }
        DropdownMenu(expanded = open, onDismissRequest = { open = false }) {
            Text("Urutkan menurut", Modifier.padding(horizontal = 16.dp, vertical = 8.dp), style = MaterialTheme.typography.labelLarge, color = SlColor.textMuted)
            sorts.forEach { sort ->
                val value = sort.text("value")
                val direction = when (route.sort) { value -> "asc"; "-$value" -> "desc"; else -> if (route.sort.isBlank()) sort.text("selected") else "" }
                DropdownMenuItem(text = { Text(sort.text("label")) }, trailingIcon = { if (direction == "asc") Icon(Icons.Outlined.ArrowUpward, "Menaik") else if (direction == "desc") Icon(Icons.Outlined.ArrowDownward, "Menurun") },
                    onClick = { open = false; route.sort = if (direction == "asc") "-$value" else value; model.refresh(route); route.scrollToTop++ })
            }
        }
    }
}

// ---------------------------------------------------------------- Rincian data
@Composable fun RecordScreen(model: AppModel, route: RecordRoute) {
    val data = route.data ?: JSONObject()
    val scope = rememberBlockScope(model, null)
    var menu by remember { mutableStateOf(false) }
    var deleting by remember { mutableStateOf(false) }
    val context = LocalContext.current
    val editable = data.optBoolean("can_save")
    val hasProcess = data.text("process").isNotBlank()
    SlScreen(model, route.title, large = true, onBack = model.back(route), loading = route.loading && route.hasContent || route.process?.loading == true, actions = {
        if (editable) IconButton(onClick = { model.editRecord(route) }, enabled = !model.busy) { Icon(Icons.Outlined.Edit, "Ubah data") }
        if (route.hasContent) Box {
            IconButton(onClick = { menu = true }) { Icon(Icons.Outlined.MoreVert, "Pilihan lain") }
            DropdownMenu(expanded = menu, onDismissRequest = { menu = false }) {
                DropdownMenuItem(text = { Text("Bagikan ringkasan") }, leadingIcon = { SlIcon("send", null) }, onClick = {
                    menu = false
                    runCatching { context.startActivity(Intent.createChooser(Intent(Intent.ACTION_SEND).setType("text/plain").putExtra(Intent.EXTRA_TEXT, recordSummary(route.title, data)), "Bagikan ringkasan")) }
                })
                if (data.optBoolean("can_delete")) DropdownMenuItem(text = { Text("Hapus data", color = MaterialTheme.colorScheme.error) }, leadingIcon = { SlIcon("trash", null, tint = MaterialTheme.colorScheme.error) }, enabled = !model.busy,
                    onClick = { menu = false; deleting = true })
            }
        }
    }) { padding ->
        val process = route.process?.takeIf { route.showProcess }
        LaunchedEffect(process, process?.stale) { process?.let(model::appear) }
        SlContent(model, route, padding, refresh = { model.refresh(route); process?.let(model::refresh) }) {
            data.optJSONObject("badge")?.let { badge -> item("status") { Row(Modifier.padding(vertical = 6.dp, horizontal = 4.dp)) { SlBadge(badge) } } }
            if (hasProcess) item("bagian") {
                SingleChoiceSegmentedButtonRow(Modifier.fillMaxWidth().padding(vertical = 8.dp)) {
                    SegmentedButton(!route.showProcess, { route.showProcess = false }, SegmentedButtonDefaults.itemShape(0, 2)) { Text("Rincian") }
                    SegmentedButton(route.showProcess, { model.openProcess(route) }, SegmentedButtonDefaults.itemShape(1, 2)) { Text("Proses & lampiran") }
                }
            }
            if (process != null) processItems(model, process) else {
                val details = data.items("details")
                if (details.isNotEmpty()) blocks(details, scope) else item("baca") { ReadonlyGroup(data.items("readonly")) }
                recordActions(model, route, data)
            }
        }
    }
    BlockDialogs(scope)
    if (deleting) SlDialog(onDismissRequest = { deleting = false }, title = "Hapus data ini?", icon = "trash",
        text = { Text("Data yang sudah dihapus tidak bisa dikembalikan dari aplikasi. Server menolak bila data masih dipakai di tempat lain.") },
        confirmButton = { SlDialogButton("Hapus", { deleting = false; model.delete(route) }, destructive = true) }, dismissButton = { SlDialogButton("Batal", { deleting = false }) })
}

private fun LazyListScope.processItems(model: AppModel, process: PageRoute) {
    if (process.hasContent) item("proses") { val scope = rememberBlockScope(model, process); BlockColumn(process.blocks, scope); BlockDialogs(scope) }
    else if (process.failure.isNotBlank()) item("galat") { SlEmptyState("info", "Belum bisa dibuka", process.failure) { SlButton(onClick = { model.refresh(process) }, kind = SlButtonKind.Accent) { Text("Coba lagi") } } }
    else item("memuat") { SlSkeleton(rows = 4) }
}

private fun LazyListScope.recordActions(model: AppModel, route: RecordRoute, data: JSONObject) {
    val actions = data.items("actions"); val downloads = data.items("downloads")
    if (actions.isEmpty() && downloads.isEmpty()) return
    item("tindakan") {
        Column { SlSectionTitle("Tindakan"); SlGroup {
            actions.forEach { action -> SlRow(action.text("label"), icon = "check", enabled = !model.busy, onClick = { model.openAction(route, action.getString("name")) }) }
            downloads.forEach { file -> SlRow(file.text("label"), icon = "download", enabled = !model.busy, onClick = { model.openDownload(file, route.title) }) }
        } }
    }
}

@Composable private fun ReadonlyGroup(rows: List<JSONObject>) = SlGroup { rows.forEach { row -> SlRow((if (NativeGeo.isGeometry(row.optJSONObject("value"))) "Lokasi/batas bidang" else row.text("value")).ifBlank { "–" }, overline = row.text("label")) } }

/** Teks untuk dibagikan: judul dan fakta-fakta pada rincian. */
fun recordSummary(title: String, data: JSONObject): String {
    val lines = mutableListOf(title)
    fun visit(blocks: List<JSONObject>) { blocks.forEach { block -> if (block.text("type") == "facts") block.items("items").forEach { lines += "${it.text("label")}: ${it.text("value")}" } else visit(block.items("blocks")) } }
    visit(data.items("details"))
    return lines.joinToString("\n")
}

// ---------------------------------------------------------------- Halaman layanan
@Composable fun PageScreen(model: AppModel, route: PageRoute) {
    route.kawasan?.let { return KawasanScreen(model, route, it) }
    val scope = rememberBlockScope(model, route)
    val page = route.page ?: JSONObject()
    SlScreen(model, route.title.ifBlank { "SimLahan" }, large = true, onBack = model.back(route), loading = route.loading && route.hasContent, actions = {
        page.optJSONObject("map")?.let { map -> IconButton(onClick = { scope.mapOpen = true }) { SlIcon("map", if (map.has("left")) "Buka pembanding citra" else "Buka peta & lapisan") } }
    }) { padding ->
        SlContent(model, route, padding) {
            page.optJSONObject("header")?.optJSONObject("badge")?.let { badge -> item("status") { Row(Modifier.padding(vertical = 6.dp, horizontal = 4.dp)) { SlBadge(badge) } } }
            val blocks = route.blocks
            if (blocks.isNotEmpty()) blocks(blocks, scope) else item("lama") { PlainPage(page, scope) }
        }
    }
    BlockDialogs(scope)
}

/** Server lama tanpa blok: paragraf, formulir, dan tautan apa adanya. */
@Composable private fun PlainPage(page: JSONObject, scope: BlockScope) = Column(verticalArrangement = Arrangement.spacedBy(12.dp)) {
    page.optJSONArray("paragraphs")?.let { texts -> for (index in 0 until texts.length()) Text(texts.optString(index), style = MaterialTheme.typography.bodyLarge, color = SlColor.text) }
    if (page.text("detail").isNotBlank()) Text(page.text("detail"), style = MaterialTheme.typography.bodyLarge, color = SlColor.text)
    page.items("forms").forEachIndexed { index, form -> if (!form.optBoolean("extra")) SlButton(onClick = { scope.open(JSONObject().put("form", index)) }, Modifier.fillMaxWidth()) { Text(form.text("title", "Lanjutkan")) } }
    val links = page.items("links") + page.items("external_links")
    if (links.isNotEmpty()) SlGroup { links.forEach { link -> SlRow(link.text("label"), onClick = { scope.open(link) }) } }
}
