@file:OptIn(androidx.compose.material3.ExperimentalMaterial3Api::class, androidx.compose.foundation.layout.ExperimentalLayoutApi::class)
package id.web.ptijs.simlahan

import android.Manifest
import androidx.activity.compose.BackHandler
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.LazyListScope
import androidx.compose.foundation.lazy.LazyRow
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.lazy.rememberLazyListState
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.outlined.ArrowDropDown
import androidx.compose.material.icons.outlined.Check
import androidx.compose.material.icons.outlined.Close
import androidx.compose.material.icons.outlined.Directions
import androidx.compose.material.icons.outlined.Layers
import androidx.compose.material.icons.outlined.LibraryAddCheck
import androidx.compose.material.icons.outlined.MyLocation
import androidx.compose.material.icons.outlined.ZoomOutMap
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.layout.onSizeChanged
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.platform.LocalUriHandler
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.semantics.clearAndSetSemantics
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.heading
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.Dp
import androidx.compose.ui.unit.dp
import kotlinx.coroutines.launch
import org.json.JSONObject
import org.osmdroid.util.GeoPoint
import java.net.URLEncoder

/**
 * Peta kawasan: citra satelit dengan semua lot, saringan warna, dan panel rincian.
 * Di ponsel panelnya lembar bawah yang bisa ditarik; mulai lebar 700 dp, atau pada ponsel kecil yang direbahkan, panelnya di samping peta.
 * Padanan iOS: KawasanView.swift.
 */
@Composable fun KawasanScreen(model: AppModel, route: PageRoute, data: KawasanData) {
    val view = route.view
    val mode = data.mode(view.mode)
    val shown = remember(data, view.query, view.mode, view.keys, view.zone) { data.filter(view.query, mode, view.keys, view.zone) }
    var layersOpen by remember { mutableStateOf(false) }
    var device by remember { mutableStateOf<GeoPoint?>(null) }
    var overlays by remember(data) { mutableStateOf(emptyList<JSONObject>()) }
    LaunchedEffect(data, view.layers) {
        overlays = data.layers.filter { it.url in view.layers }.mapNotNull { layer ->
            try { model.api.call("workflow/?path=" + URLEncoder.encode(layer.url, "UTF-8"), authenticated = model.api.hasSession).optJSONObject("data") }
            catch (error: Exception) { model.error = "Lapisan ${layer.name} belum dapat dimuat. ${error.message.orEmpty()}".trim(); null }
        }
    }
    // Tombol kembali menutup pilihan lebih dulu, baru meninggalkan peta.
    BackHandler(!model.busy && (view.picking || view.selected != null)) { if (view.picking) view.stopPicking() else view.select(null) }
    SlScreen(model, data.title, onBack = if (model.canPop(route)) ({ model.goBack() }) else null, titleContent = { KawasanSearch(view) }, actions = {
        IconButton(onClick = { layersOpen = true }) { Icon(Icons.Outlined.Layers, "Peta dasar dan lapisan") }
    }) { padding ->
        BoxWithConstraints(Modifier.fillMaxSize().padding(top = padding.calculateTopPadding())) {
            val bottom = padding.calculateBottomPadding()
            val side = minOf(360.dp, maxWidth * .48f)
            // `covered` = tepi bawah peta yang tertutup sudut membulat lembar; tombol dan atribusi tetap di atasnya.
            val map: @Composable (Modifier, Dp) -> Unit = { modifier, covered ->
                BoxWithConstraints(modifier) {
                    val low = maxHeight < 220.dp
                    KawasanMapView(data, shown, view, overlays, device, Modifier.fillMaxSize())
                    KawasanFilters(data, view, mode, Modifier.align(Alignment.TopStart))
                    KawasanMapButtons(model, view, low, { device = it }, Modifier.align(Alignment.BottomEnd).padding(bottom = covered))
                    val attribution = data.basemaps.getOrNull(view.basemap)?.let { android.text.Html.fromHtml(it.text("attribution"), 0).toString() }.orEmpty()
                    if (attribution.isNotBlank()) Text(attribution, Modifier.align(Alignment.BottomStart).padding(bottom = covered).padding(8.dp).background(SlColor.bg.copy(alpha = .8f), RoundedCornerShape(6.dp)).padding(horizontal = 6.dp, vertical = 2.dp),
                        style = MaterialTheme.typography.labelSmall, color = SlColor.textMuted, maxLines = 1)
                }
            }
            if (kawasanIsWide(maxWidth, maxHeight)) Row(Modifier.fillMaxSize()) {
                Surface(Modifier.width(side).fillMaxHeight().testTag("kawasan.panel"), color = MaterialTheme.colorScheme.surfaceContainerLow) {
                    KawasanPanel(model, data, view, shown, remember { KawasanPeek() }, SHEET_GAP, PaddingValues(top = 12.dp, bottom = bottom + 16.dp))
                }
                map(Modifier.weight(1f).fillMaxHeight(), bottom)
            } else KawasanSheet(view, bottom, maxHeight, map) { peek, gap -> KawasanPanel(model, data, view, shown, peek, gap, PaddingValues(bottom = bottom + 16.dp)) }
        }
    }
    if (layersOpen) KawasanLayerSheet(data, view) { layersOpen = false }
}

fun kawasanIsWide(width: Dp, height: Dp) = width >= 700.dp || width > height && width >= 560.dp

private val SHEET_CORNER = 28.dp
private val SHEET_HANDLE = 24.dp
private val SHEET_GAP = 16.dp

/**
 * Tinggi bagian atas panel, diukur dari isinya, supaya lembar ringkas tidak pernah memotong baris
 * pada layar kecil, nama panjang, atau huruf besar. Angka awal hanya dipakai sebelum ukuran pertama.
 */
class KawasanPeek {
    var head by mutableStateOf(56.dp)
    var actions by mutableStateOf(60.dp)

    private fun whole(bottom: Dp) = SHEET_HANDLE + head + SHEET_GAP + actions + 8.dp + bottom
    /** Baris tindakan ikut terlihat selama petanya masih kebagian sepertiga layar. */
    fun showsActions(bottom: Dp, available: Dp) = whole(bottom) <= available * .66f
    fun height(hasActions: Boolean, bottom: Dp, available: Dp): Dp =
        if (hasActions && showsActions(bottom, available)) whole(bottom) else minOf(SHEET_HANDLE + head + 8.dp + bottom, available * .8f)
    /** Jarak tombol utama ke baris tindakan; baris yang tidak muat turun melewati bilah navigasi supaya tidak mengintip di baliknya. */
    fun gap(bottom: Dp, available: Dp) = if (showsActions(bottom, available)) SHEET_GAP else maxOf(SHEET_GAP, bottom + 8.dp)
}

/** Laporkan tinggi elemen ini dalam dp. */
@Composable private fun Modifier.measured(changed: (Dp) -> Unit): Modifier {
    val density = LocalDensity.current
    return onSizeChanged { changed(with(density) { it.height.toDp() }) }
}

/** Lembar bawah tetap: terlihat ringkas di atas peta, ditarik ke atas untuk daftar atau rincian lengkap. */
@Composable private fun KawasanSheet(view: KawasanViewState, bottom: Dp, height: Dp, map: @Composable (Modifier, Dp) -> Unit, panel: @Composable (KawasanPeek, Dp) -> Unit) {
    val measure = remember { KawasanPeek() }
    val peek = measure.height(view.selected != null && !view.picking, bottom, height)
    val sheet = rememberStandardBottomSheetState(initialValue = SheetValue.PartiallyExpanded, skipHiddenState = true)
    // Memilih lot dari daftar menurunkan lembar supaya lotnya terlihat di peta.
    LaunchedEffect(view.cameraRequest, view.picking) { if (sheet.currentValue == SheetValue.Expanded) sheet.partialExpand() }
    BottomSheetScaffold(
        sheetContent = { Box(Modifier.fillMaxWidth().fillMaxHeight(.86f).testTag("kawasan.panel")) { panel(measure, measure.gap(bottom, height)) } },
        scaffoldState = rememberBottomSheetScaffoldState(bottomSheetState = sheet),
        sheetPeekHeight = peek,
        sheetDragHandle = {
            Box(Modifier.size(64.dp, SHEET_HANDLE).semantics { contentDescription = "Geser untuk memperbesar atau memperkecil panel" }, contentAlignment = Alignment.Center) {
                Box(Modifier.size(32.dp, 4.dp).background(MaterialTheme.colorScheme.onSurfaceVariant.copy(alpha = .5f), CircleShape))
            }
        },
        sheetContainerColor = MaterialTheme.colorScheme.surfaceContainerLow,
        containerColor = SlColor.bg,
        // Peta berhenti di tepi lembar ringkas, jadi lot yang dituju tidak pernah tertutup lembar.
    ) { map(Modifier.fillMaxSize().padding(bottom = peek - SHEET_CORNER), SHEET_CORNER) }
}

@Composable private fun KawasanSearch(view: KawasanViewState) {
    SlSearchField(view.query, { view.query = it }, "Cari lot atau zona", Modifier.widthIn(max = 480.dp).padding(end = 4.dp))
}

/** Titik warna lot; warnanya selalu disertai label di sebelahnya. */
@Composable private fun KawasanDot(hex: String, size: Dp = 12.dp) = Box(Modifier.size(size).clip(CircleShape).background(Color(kawasanColor(hex))))

// ---------------------------------------------------------------- Saringan di atas peta
@Composable private fun KawasanFilters(data: KawasanData, view: KawasanViewState, mode: KawasanMode?, modifier: Modifier) {
    val colors = FilterChipDefaults.elevatedFilterChipColors(containerColor = MaterialTheme.colorScheme.surfaceContainerLow)
    val raised = FilterChipDefaults.elevatedFilterChipElevation(elevation = 3.dp)
    LazyRow(modifier.fillMaxWidth().testTag("kawasan.filters"), contentPadding = PaddingValues(horizontal = 12.dp, vertical = 4.dp), horizontalArrangement = Arrangement.spacedBy(8.dp)) {
        if (data.modes.size > 1) item("cara") {
            KawasanMenu(mode?.label.orEmpty(), selected = false, data.modes.map { KawasanOption(it.key, it.label) }, view.mode, "Warnai menurut") { key -> view.mode = key; view.keys = emptySet() }
        }
        if (data.zones.isNotEmpty()) item("zona") {
            val name = data.zones.firstOrNull { it.key == view.zone }?.label
            KawasanMenu(name ?: "Semua zona", selected = name != null, listOf(KawasanOption("", "Semua zona")) + data.zones, view.zone, "Zona") { view.zone = it }
        }
        items(mode?.items.orEmpty(), key = { it.key }) { item ->
            val on = item.key in view.keys
            ElevatedFilterChip(selected = on, onClick = { view.toggleKey(item.key) }, label = { Text("${item.label} (${item.count})") }, colors = colors, elevation = raised,
                leadingIcon = { if (on) Icon(Icons.Outlined.Check, null, Modifier.size(FilterChipDefaults.IconSize)) else KawasanDot(item.color) })
        }
    }
}

@Composable private fun KawasanMenu(label: String, selected: Boolean, options: List<KawasanOption>, current: String, title: String, pick: (String) -> Unit) {
    var open by remember { mutableStateOf(false) }
    Box {
        ElevatedFilterChip(selected = selected, onClick = { open = true }, label = { Text(label, Modifier.widthIn(max = 180.dp), maxLines = 1, overflow = TextOverflow.Ellipsis) },
            colors = FilterChipDefaults.elevatedFilterChipColors(containerColor = MaterialTheme.colorScheme.surfaceContainerLow),
            elevation = FilterChipDefaults.elevatedFilterChipElevation(elevation = 3.dp),
            trailingIcon = { Icon(Icons.Outlined.ArrowDropDown, title, Modifier.size(FilterChipDefaults.IconSize)) })
        DropdownMenu(expanded = open, onDismissRequest = { open = false }) {
            Text(title, Modifier.padding(horizontal = 16.dp, vertical = 8.dp), style = MaterialTheme.typography.labelLarge, color = SlColor.textMuted)
            options.forEach { option ->
                DropdownMenuItem(text = { Text(option.label) }, trailingIcon = { if (option.key == current) Icon(Icons.Outlined.Check, "Dipilih") }, onClick = { open = false; pick(option.key) })
            }
        }
    }
}

@Composable private fun KawasanMapButtons(model: AppModel, view: KawasanViewState, sideBySide: Boolean, located: (GeoPoint) -> Unit, modifier: Modifier) {
    val context = LocalContext.current
    val scope = rememberCoroutineScope()
    var searching by remember { mutableStateOf(false) }
    fun find() { scope.launch {
        searching = true
        val point = locate(context); searching = false
        if (point == null) model.error = "Lokasi belum ditemukan. Aktifkan GPS lalu coba kembali." else { located(point); view.goTo(point) }
    } }
    val permission = rememberLauncherForActivityResult(ActivityResultContracts.RequestMultiplePermissions()) { results ->
        if (results.values.any { it }) find() else model.error = "Izin lokasi ditolak. Peta tetap bisa dipakai tanpa lokasi Anda."
    }
    // Peta yang rendah tidak cukup untuk dua tombol bertumpuk di bawah deretan saringan.
    FlowRow(modifier.padding(12.dp), maxItemsInEachRow = if (sideBySide) 2 else 1, horizontalArrangement = Arrangement.spacedBy(8.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
        SmallFloatingActionButton(onClick = { view.showAll() }, Modifier.size(48.dp), containerColor = MaterialTheme.colorScheme.surfaceContainerLow, contentColor = SlColor.primary) { Icon(Icons.Outlined.ZoomOutMap, "Tampilkan semua lot") }
        SmallFloatingActionButton(onClick = { if (!searching) permission.launch(arrayOf(Manifest.permission.ACCESS_FINE_LOCATION, Manifest.permission.ACCESS_COARSE_LOCATION)) },
            Modifier.size(48.dp), containerColor = MaterialTheme.colorScheme.surfaceContainerLow, contentColor = SlColor.primary) {
            if (searching) CircularProgressIndicator(Modifier.size(22.dp), strokeWidth = 2.dp) else Icon(Icons.Outlined.MyLocation, "Lokasi saya")
        }
    }
}

@Composable private fun KawasanLayerSheet(data: KawasanData, view: KawasanViewState, close: () -> Unit) {
    val transparent = ListItemDefaults.colors(containerColor = Color.Transparent)
    ModalBottomSheet(onDismissRequest = close, containerColor = MaterialTheme.colorScheme.surfaceContainerLow) {
        Text("Peta dasar dan lapisan", Modifier.padding(horizontal = 24.dp).semantics { heading() }, style = MaterialTheme.typography.titleLarge, color = SlColor.text)
        Column(Modifier.fillMaxWidth().verticalScroll(rememberScrollState()).padding(bottom = 24.dp)) {
            SlSectionLabel("Peta dasar", Modifier.padding(start = 8.dp, top = 8.dp))
            data.basemaps.forEachIndexed { index, item ->
                ListItem(headlineContent = { Text(item.text("name")) }, leadingContent = { RadioButton(selected = view.basemap == index, onClick = null) }, colors = transparent,
                    modifier = Modifier.clickable(role = Role.RadioButton) { view.basemap = index })
            }
            SlSectionLabel("Lapisan", Modifier.padding(start = 8.dp, top = 8.dp))
            data.outlines.forEach { item ->
                ListItem(headlineContent = { Text(item.label) }, trailingContent = { Switch(checked = item.visible != (item.key in view.hiddenOutlines), onCheckedChange = null) }, colors = transparent,
                    modifier = Modifier.clickable(role = Role.Switch) { view.hiddenOutlines = view.hiddenOutlines.toggle(item.key) })
            }
            data.layers.forEach { item ->
                ListItem(headlineContent = { Text(item.name) }, trailingContent = { Switch(checked = item.url in view.layers, onCheckedChange = null) }, colors = transparent,
                    modifier = Modifier.clickable(role = Role.Switch) { view.layers = view.layers.toggle(item.url) })
            }
        }
    }
}

private fun Set<String>.toggle(key: String) = if (key in this) this - key else this + key

// ---------------------------------------------------------------- Panel: daftar, rincian, atau pilihan
@Composable private fun KawasanPanel(model: AppModel, data: KawasanData, view: KawasanViewState, shown: List<KawasanLot>, peek: KawasanPeek, gap: Dp, padding: PaddingValues) {
    val lot = data.lot(view.selected)
    val scroll = rememberLazyListState()
    // Isi yang berganti selalu mulai dari kepalanya, karena itu yang terlihat pada lembar ringkas.
    LaunchedEffect(view.selected, view.picking) { scroll.scrollToItem(0) }
    LazyColumn(Modifier.fillMaxSize(), scroll, contentPadding = padding) {
        when {
            view.picking -> selection(model, data, view, peek)
            lot != null -> item("rincian:" + lot.code) { KawasanDetail(model, view, lot, peek, gap) }
            else -> list(data, view, shown, peek)
        }
    }
}

private fun LazyListScope.list(data: KawasanData, view: KawasanViewState, shown: List<KawasanLot>, peek: KawasanPeek) {
    val filtered = shown.size != data.lots.size
    item("kepala") {
        Row(Modifier.fillMaxWidth().measured { peek.head = it }.padding(start = 20.dp, end = 12.dp, bottom = 8.dp), verticalAlignment = Alignment.CenterVertically) {
            Column(Modifier.weight(1f)) {
                Text(data.title, Modifier.semantics { heading() }, style = MaterialTheme.typography.titleLarge, color = SlColor.text)
                Text(KawasanFormat.summary(shown) + if (filtered) " sesuai saringan" else "", style = MaterialTheme.typography.bodyMedium, color = SlColor.textMuted)
            }
            if (filtered) TextButton(onClick = { view.resetFilter() }) { Text("Hapus saringan") }
            else SlTextButton(onClick = { view.startPicking() }) { Text("Pilih beberapa") }
        }
    }
    items(shown, key = { it.code }) { lot ->
        ListItem(
            headlineContent = { Text(lot.code, fontWeight = FontWeight.SemiBold) },
            supportingContent = { Text(listOf(lot.name, lot.badge).filter { it.isNotBlank() }.joinToString("\n")) },
            leadingContent = { KawasanDot(data.color(lot, data.mode(view.mode)), 16.dp) },
            trailingContent = { Text(lot.area, style = MaterialTheme.typography.labelLarge, color = SlColor.text) },
            colors = ListItemDefaults.colors(containerColor = Color.Transparent, supportingColor = SlColor.textMuted),
            modifier = Modifier.clickable(role = Role.Button) { view.select(lot.code, move = true) },
        )
    }
    if (shown.isEmpty()) item("kosong") { SlEmptyState("search", "Tidak ada lot yang cocok", "Ubah kata kunci atau hapus saringannya.") }
}

@Composable private fun KawasanDetail(model: AppModel, view: KawasanViewState, lot: KawasanLot, peek: KawasanPeek, gap: Dp) {
    Column(Modifier.fillMaxWidth().padding(horizontal = 20.dp), verticalArrangement = Arrangement.spacedBy(16.dp)) {
        Column {
            KawasanDetailHead(model, view, lot, Modifier.measured { peek.head = it })
            Spacer(Modifier.height(gap))
            KawasanActions(model, view, lot, Modifier.measured { peek.actions = it })
        }
        KawasanDetailBody(lot)
    }
}

/** Status, kode, luas, dan tombol utama lot. */
@Composable private fun KawasanDetailHead(model: AppModel, view: KawasanViewState, lot: KawasanLot, modifier: Modifier) {
    Column(modifier.fillMaxWidth(), verticalArrangement = Arrangement.spacedBy(16.dp)) {
        Column {
            Row(verticalAlignment = Alignment.CenterVertically) {
                KawasanDot(lot.badgeColor)
                Text(lot.badge, Modifier.weight(1f).padding(start = 8.dp), style = MaterialTheme.typography.labelLarge, color = SlColor.text, maxLines = 1, overflow = TextOverflow.Ellipsis)
                IconButton(onClick = { view.select(null) }) { Icon(Icons.Outlined.Close, "Tutup rincian") }
            }
            // Luas pindah ke bawah kode bila tidak muat sebaris.
            FlowRow(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween, itemVerticalAlignment = Alignment.Bottom) {
                Text(lot.code, Modifier.semantics { heading() }, style = MaterialTheme.typography.headlineSmall, color = SlColor.text)
                Text(lot.area, style = MaterialTheme.typography.titleLarge, color = SlColor.text)
            }
            if (lot.name.isNotBlank()) Text(lot.name, style = MaterialTheme.typography.bodyMedium, color = SlColor.textMuted, maxLines = 1, overflow = TextOverflow.Ellipsis)
        }
        val main = when {
            lot.manage.isNotBlank() -> "Kelola lot" to lot.manage
            lot.request.isNotBlank() -> "Ajukan LoI" to lot.request
            lot.contact.isNotBlank() -> "Hubungi pengelola" to lot.contact
            else -> null
        }
        if (main != null) SlButton(onClick = { model.openPage(main.second) }, enabled = !model.busy, modifier = Modifier.fillMaxWidth().heightIn(min = 48.dp)) { Text(main.first) }
    }
}

/** Empat tindakan sebaris; huruf yang sangat besar memakai dua per baris supaya labelnya utuh. */
@Composable private fun KawasanActions(model: AppModel, view: KawasanViewState, lot: KawasanLot, modifier: Modifier) {
    val uri = LocalUriHandler.current
    FlowRow(modifier.fillMaxWidth(), maxItemsInEachRow = if (LocalDensity.current.fontScale > 1.5f) 2 else 4) {
        if (lot.latitude != null) KawasanAction("Arah", Icons.Outlined.Directions) { runCatching { uri.openUri("https://www.google.com/maps/dir/?api=1&destination=${lot.latitude},${lot.longitude}") }.onFailure { model.error = "Aplikasi peta tidak tersedia." } }
        if (lot.detail.isNotBlank()) KawasanAction("Rincian", slIcon("info")) { model.openPage(lot.detail) }
        if (lot.kml.isNotBlank()) KawasanAction("Unduh KML", slIcon("download")) { model.openFile(lot.kml) }
        KawasanAction("Tambah lot", Icons.Outlined.LibraryAddCheck) { view.startPicking() }
    }
}

@Composable private fun KawasanDetailBody(lot: KawasanLot) {
    if (lot.capacity.isNotEmpty()) SlGroup(title = "Kapasitas bangunan") {
        Column(Modifier.padding(horizontal = 16.dp, vertical = 10.dp), verticalArrangement = Arrangement.spacedBy(12.dp)) {
            lot.capacity.forEach { item ->
                Column {
                    Row { Text(item.label, Modifier.weight(1f), style = MaterialTheme.typography.bodyMedium, color = SlColor.textMuted); Text(item.value, style = MaterialTheme.typography.titleSmall, color = SlColor.text) }
                    if (item.percent != null) LinearProgressIndicator(progress = { (item.percent / 100).toFloat() }, modifier = Modifier.fillMaxWidth().padding(top = 6.dp).height(6.dp).clearAndSetSemantics { }, drawStopIndicator = {})
                }
            }
        }
    }
    if (lot.estimate.isNotBlank()) SlGroup(footer = "Luas lot dikali tarif ${KawasanFormat.rupiah(lot.rate)} per m². Angka indikatif, bukan tagihan.") { SlRow(lot.estimate, overline = "Perkiraan IPL per tahun") }
    if (lot.rows.isNotEmpty()) SlGroup(title = "Data lot") { lot.rows.forEach { (label, value) -> SlRow(value, overline = label) } }
}

@Composable private fun RowScope.KawasanAction(label: String, icon: ImageVector, onClick: () -> Unit) {
    Column(Modifier.weight(1f).clip(RoundedCornerShape(12.dp)).clickable(role = Role.Button, onClick = onClick).padding(horizontal = 4.dp, vertical = 8.dp), horizontalAlignment = Alignment.CenterHorizontally) {
        Icon(icon, null, tint = SlColor.primary)
        Text(label, Modifier.padding(top = 4.dp), style = MaterialTheme.typography.labelMedium, color = SlColor.text, textAlign = TextAlign.Center)
    }
}

private fun LazyListScope.selection(model: AppModel, data: KawasanData, view: KawasanViewState, peek: KawasanPeek) {
    val chosen = KawasanSelection(data, view.picked)
    item("pilihan") {
        Column(Modifier.fillMaxWidth().measured { peek.head = it }.padding(start = 20.dp, end = 20.dp, bottom = 8.dp)) {
            Row(verticalAlignment = Alignment.CenterVertically) {
                Column(Modifier.weight(1f)) {
                    Text(if (chosen.lots.isEmpty()) "Pilih beberapa lot" else chosen.summary, Modifier.semantics { heading() }, style = MaterialTheme.typography.titleLarge, color = SlColor.text)
                    Text(when {
                        chosen.lots.isEmpty() -> "Ketuk lot di peta untuk menambahkannya."
                        chosen.estimate.isNotBlank() -> "Perkiraan IPL ${chosen.estimate} per tahun"
                        else -> "Ketuk lagi untuk melepas."
                    }, style = MaterialTheme.typography.bodyMedium, color = SlColor.textMuted)
                }
                IconButton(onClick = { view.stopPicking() }) { Icon(Icons.Outlined.Close, "Selesai memilih") }
            }
            Row(Modifier.fillMaxWidth().padding(top = 16.dp), horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                if (data.multiRequest.isNotBlank()) SlButton(onClick = { model.openPage(chosen.requestPath) }, enabled = !model.busy && chosen.requestPath.isNotBlank(), modifier = Modifier.weight(1f).heightIn(min = 48.dp)) {
                    Text(if (chosen.requestCount > 0) "Ajukan LoI ${chosen.requestCount} lot" else "Ajukan LoI")
                }
                SlOutlineButton(onClick = { model.openFile(chosen.kmlPath) }, enabled = !model.busy && chosen.kmlPath.isNotBlank(), icon = "download", modifier = Modifier.weight(1f).heightIn(min = 48.dp)) { Text("Unduh KML") }
            }
            if (chosen.tooMany) SlFieldError("Satu LoI memuat paling banyak ${data.multiMax} lot. Lepaskan beberapa lot.")
            else if (chosen.refused.isNotEmpty()) SlHelp("Tidak ikut diajukan karena sedang tidak menerima LoI: ${chosen.refused.joinToString(", ")}.")
        }
    }
    items(chosen.lots, key = { "pilih:" + it.code }) { lot ->
        ListItem(headlineContent = { Text(lot.code) }, supportingContent = { Text("${lot.area}, ${lot.badge}") }, leadingContent = { KawasanDot(lot.badgeColor, 16.dp) },
            trailingContent = { IconButton(onClick = { view.togglePicked(lot.code) }) { Icon(Icons.Outlined.Close, "Lepaskan ${lot.code}") } },
            colors = ListItemDefaults.colors(containerColor = Color.Transparent, supportingColor = SlColor.textMuted))
    }
}
