@file:OptIn(androidx.compose.material3.ExperimentalMaterial3Api::class)
package id.web.ptijs.simlahan

import android.Manifest
import android.content.Context
import android.content.pm.PackageManager
import android.location.Location
import android.location.LocationListener
import android.location.LocationManager
import android.os.Looper
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.foundation.background
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.outlined.Undo
import androidx.compose.material.icons.outlined.Add
import androidx.compose.material.icons.outlined.Check
import androidx.compose.material.icons.outlined.Close
import androidx.compose.material.icons.outlined.Delete
import androidx.compose.material.icons.outlined.MoreVert
import androidx.compose.material.icons.outlined.MyLocation
import androidx.compose.material.icons.outlined.Straighten
import androidx.compose.ui.Alignment
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clipToBounds
import androidx.compose.ui.draw.clip
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.unit.dp
import androidx.compose.ui.viewinterop.AndroidView
import androidx.core.content.ContextCompat
import androidx.compose.ui.window.Dialog
import androidx.compose.ui.window.DialogProperties
import kotlinx.coroutines.launch
import kotlinx.coroutines.suspendCancellableCoroutine
import kotlinx.coroutines.withTimeoutOrNull
import org.json.JSONArray
import org.json.JSONObject
import org.osmdroid.config.Configuration
import org.osmdroid.events.MapEventsReceiver
import org.osmdroid.tileprovider.tilesource.TileSourceFactory
import org.osmdroid.util.GeoPoint
import org.osmdroid.views.MapView
import org.osmdroid.views.overlay.MapEventsOverlay
import org.osmdroid.views.overlay.Marker
import org.osmdroid.views.overlay.Polygon
import org.osmdroid.views.overlay.Polyline
import kotlin.coroutines.resume

internal suspend fun locate(context: Context): GeoPoint? {
    val manager = context.getSystemService(Context.LOCATION_SERVICE) as LocationManager
    if (ContextCompat.checkSelfPermission(context, Manifest.permission.ACCESS_FINE_LOCATION) != PackageManager.PERMISSION_GRANTED && ContextCompat.checkSelfPermission(context, Manifest.permission.ACCESS_COARSE_LOCATION) != PackageManager.PERMISSION_GRANTED) return null
    val last = manager.getProviders(true).mapNotNull { provider -> try { manager.getLastKnownLocation(provider) } catch (_: Exception) { null } }.maxByOrNull { it.time }
    if (last != null && System.currentTimeMillis() - last.time < 60000) return GeoPoint(last.latitude, last.longitude)
    return withTimeoutOrNull(20000) {
        suspendCancellableCoroutine { continuation ->
            val listener = object : LocationListener {
                override fun onLocationChanged(location: Location) {
                    manager.removeUpdates(this)
                    if (continuation.isActive) continuation.resume(GeoPoint(location.latitude, location.longitude))
                }
            }
            continuation.invokeOnCancellation { manager.removeUpdates(listener) }
            val precise = ContextCompat.checkSelfPermission(context, Manifest.permission.ACCESS_FINE_LOCATION) == PackageManager.PERMISSION_GRANTED
            val provider = if (precise && manager.isProviderEnabled(LocationManager.GPS_PROVIDER)) LocationManager.GPS_PROVIDER else LocationManager.NETWORK_PROVIDER
            try { manager.requestLocationUpdates(provider, 0L, 0f, listener, Looper.getMainLooper()) }
            catch (_: Exception) { if (continuation.isActive) continuation.resume(null) }
        }
    }
}

@Composable fun NativeMapDialog(initial: String, geometryType: String, save: (String) -> Unit, close: () -> Unit, readOnly: Boolean = false, canClear: Boolean = false) {
    val context = LocalContext.current
    val scope = rememberCoroutineScope()
    val points = remember { mutableStateListOf<GeoPoint>() }
    var feedback by remember { mutableStateOf("") }
    val initialGeometry = remember(initial) { try { JSONObject(initial) } catch (_: Exception) { JSONObject() } }
    val genericType = geometryType.uppercase() in setOf("", "GEOMETRY")
    var type by remember { mutableStateOf(if (genericType) initialGeometry.text("type", "Point").uppercase() else geometryType.uppercase()) }
    val area = type.contains("POLYGON")
    val line = type.contains("LINE")
    val polygonParts = remember { mutableStateListOf<JSONArray>() }
    var activePart by remember { mutableIntStateOf(0) }
    var activeRing by remember { mutableIntStateOf(0) }
    var typeMenu by remember { mutableStateOf(false) }
    var measuring by remember { mutableStateOf(false) }
    val measured = remember { mutableStateListOf<GeoPoint>() }
    var devicePosition by remember { mutableStateOf<GeoPoint?>(null) }
    fun ring(): JSONArray = NativeGeo.sequence(points.map { it.longitude to it.latitude }, area)
    fun currentParts(): List<JSONArray> {
        if (area) return NativeGeo.replaceRing(polygonParts, activePart, activeRing, ring())
        val copy = polygonParts.map { JSONArray(it.toString()) }.toMutableList()
        if (copy.isEmpty()) copy.add(ring()) else copy[activePart] = ring()
        return copy
    }
    fun savePart() {
        val saved = currentParts(); polygonParts.clear(); polygonParts.addAll(saved)
    }
    fun loadPart() {
        points.clear()
        val part = polygonParts[activePart]
        val coords = if (area) part.optJSONArray(activeRing) ?: JSONArray() else part
        for (i in 0 until coords.length()) coords.getJSONArray(i).let { points.add(GeoPoint(it.getDouble(1),it.getDouble(0))) }
        if (area && points.size > 1 && points.first() == points.last()) points.removeAt(points.lastIndex)
    }
    fun selectPart(index: Int) { savePart(); activePart = index; activeRing = 0; loadPart() }
    var mapRef by remember { mutableStateOf<MapView?>(null) }
    var initialCenter by remember { mutableStateOf<GeoPoint?>(null) }
    LaunchedEffect(Unit) {
        try {
            val json = JSONObject(initial)
            val coords = json.getJSONArray("coordinates")
            if (area || type == "MULTILINESTRING") {
                if (type in setOf("MULTIPOLYGON", "MULTILINESTRING")) for (i in 0 until coords.length()) polygonParts.add(coords.getJSONArray(i))
                else polygonParts.add(coords)
            }
            val sequence = if (area) (if (type == "MULTIPOLYGON") coords.getJSONArray(0) else coords).getJSONArray(0) else if (type == "MULTILINESTRING") coords.getJSONArray(0) else coords
            if (type == "POINT") points.add(GeoPoint(coords.getDouble(1), coords.getDouble(0)))
            else for (i in 0 until sequence.length()) sequence.getJSONArray(i).let { points.add(GeoPoint(it.getDouble(1), it.getDouble(0))) }
            if (area && points.size > 1 && points.first() == points.last()) points.removeAt(points.lastIndex)
        } catch (_: Exception) { /* An empty geometry starts with no selected position. */ }
    }
    fun location() { scope.launch { feedback = "Mencari lokasi…"; val point = locate(context); if (point != null) { devicePosition = point; if (!readOnly) { if (type == "POINT") points.clear(); points.add(point) }; mapRef?.controller?.animateTo(point); feedback = if (readOnly) "Lokasi perangkat ditemukan." else "Lokasi ditambahkan." } else feedback = "Lokasi belum tersedia. Aktifkan GPS atau pilih titik pada peta." } }
    val permission = rememberLauncherForActivityResult(ActivityResultContracts.RequestMultiplePermissions()) { results -> if (results.values.any { it }) location() else feedback = "Izin lokasi ditolak. Anda tetap dapat memilih titik pada peta." }
    val supported = type in setOf("POINT", "MULTIPOINT", "POLYGON", "MULTIPOLYGON", "LINESTRING", "MULTILINESTRING")
    val canSave = supported && points.size >= (if (area) 3 else if (line) 2 else 1) &&
        (!area || currentParts().all { rings -> rings.length() > 0 && (0 until rings.length()).all { rings.getJSONArray(it).length() >= 4 } }) &&
        (type != "MULTILINESTRING" || currentParts().all { it.length() >= 2 })
    fun useGeometry() {
        val coordinates = if (type == "POINT") JSONArray().put(points[0].longitude).put(points[0].latitude)
        else JSONArray().apply { points.forEach { put(JSONArray().put(it.longitude).put(it.latitude)) }; if (area && points.first() != points.last()) put(JSONArray().put(points[0].longitude).put(points[0].latitude)) }
        val json = JSONObject().put("type", when { type == "MULTIPOLYGON" -> "MultiPolygon"; type == "MULTILINESTRING" -> "MultiLineString"; type == "MULTIPOINT" -> "MultiPoint"; area -> "Polygon"; line -> "LineString"; else -> "Point" })
        if (area) { savePart(); json.put("coordinates", if (type == "MULTIPOLYGON") JSONArray(polygonParts.toList()) else polygonParts.first()) }
        else if (type == "MULTILINESTRING") { savePart(); json.put("coordinates", JSONArray(polygonParts.toList())) }
        else json.put("coordinates", coordinates)
        save(json.toString())
    }
    val askLocation = { permission.launch(arrayOf(Manifest.permission.ACCESS_FINE_LOCATION, Manifest.permission.ACCESS_COARSE_LOCATION)) }
    val title = if (readOnly) "Peta lahan" else if (area) "Gambar batas bidang" else if (line) "Gambar jalur" else "Pilih lokasi"
    val hint = if (readOnly) (if (measuring) "Ketuk peta untuk mengukur jarak." else "Geser dan perbesar peta.") else if (area || line) "Ketuk peta untuk menambahkan titik berurutan." else "Ketuk peta atau gunakan GPS."
    Dialog(onDismissRequest = close, properties = DialogProperties(usePlatformDefaultWidth = false, decorFitsSystemWindows = false)) {
        Surface(Modifier.fillMaxSize(), color = SlColor.bg) { Column(Modifier.fillMaxSize()) {
            TopAppBar(
                title = { Text(title, maxLines = 1, overflow = TextOverflow.Ellipsis) },
                navigationIcon = { IconButton(onClick = close) { Icon(Icons.Outlined.Close, if (readOnly) "Tutup" else "Batal") } },
                actions = {
                    val options = !readOnly && (genericType || area || type in setOf("MULTIPOLYGON", "MULTILINESTRING") || canClear || points.isNotEmpty())
                    if (options) Box {
                        IconButton(onClick = { typeMenu = true }) { Icon(Icons.Outlined.MoreVert, "Opsi peta") }
                        DropdownMenu(expanded = typeMenu, onDismissRequest = { typeMenu = false }) {
                            if (genericType) {
                                Text("Bentuk", Modifier.padding(horizontal = 16.dp, vertical = 8.dp), style = MaterialTheme.typography.labelLarge, color = SlColor.textMuted)
                                listOf("POINT" to "Titik", "MULTIPOINT" to "Beberapa titik", "POLYGON" to "Bidang", "MULTIPOLYGON" to "Beberapa bidang", "LINESTRING" to "Jalur", "MULTILINESTRING" to "Beberapa jalur").forEach { (kind, label) ->
                                    DropdownMenuItem(text = { Text(label) }, trailingIcon = { if (type == kind) Icon(Icons.Outlined.Check, null) },
                                        onClick = { type = kind; points.clear(); polygonParts.clear(); activePart = 0; activeRing = 0; typeMenu = false })
                                }
                                HorizontalDivider()
                            }
                            if (type in setOf("MULTIPOLYGON", "MULTILINESTRING")) {
                                polygonParts.indices.forEach { index -> DropdownMenuItem(text = { Text("Bagian ${index + 1}") }, trailingIcon = { if (activePart == index) Icon(Icons.Outlined.Check, null) }, onClick = { selectPart(index); typeMenu = false }) }
                                DropdownMenuItem(text = { Text("Tambah bagian") }, leadingIcon = { Icon(Icons.Outlined.Add, null) }, onClick = { savePart(); polygonParts.add(JSONArray()); activePart = polygonParts.lastIndex; activeRing = 0; points.clear(); typeMenu = false })
                                if (polygonParts.size > 1) DropdownMenuItem(text = { Text("Hapus bagian ${activePart + 1}") }, leadingIcon = { Icon(Icons.Outlined.Delete, null) },
                                    onClick = { polygonParts.removeAt(activePart); activePart = minOf(activePart, polygonParts.lastIndex); activeRing = 0; loadPart(); typeMenu = false })
                                HorizontalDivider()
                            }
                            if (area) {
                                for (index in 0 until maxOf(1, polygonParts.getOrNull(activePart)?.length() ?: 0)) DropdownMenuItem(
                                    text = { Text(if (index == 0) "Tepi luar" else "Lubang $index") }, trailingIcon = { if (activeRing == index) Icon(Icons.Outlined.Check, null) },
                                    onClick = { savePart(); activeRing = index; loadPart(); typeMenu = false })
                                DropdownMenuItem(text = { Text("Tambah lubang") }, leadingIcon = { Icon(Icons.Outlined.Add, null) }, enabled = points.size >= 3, onClick = {
                                    savePart(); val rings = JSONArray(polygonParts[activePart].toString()); rings.put(JSONArray())
                                    polygonParts[activePart] = rings; activeRing = rings.length() - 1; points.clear(); typeMenu = false
                                })
                                if (activeRing > 0) DropdownMenuItem(text = { Text("Hapus lubang $activeRing") }, leadingIcon = { Icon(Icons.Outlined.Delete, null) }, onClick = {
                                    val rings = JSONArray(polygonParts[activePart].toString()); rings.remove(activeRing)
                                    polygonParts[activePart] = rings; activeRing = 0; loadPart(); typeMenu = false
                                })
                                HorizontalDivider()
                            }
                            DropdownMenuItem(text = { Text("Hapus semua titik") }, enabled = points.isNotEmpty(), onClick = { points.clear(); typeMenu = false })
                            if (canClear) DropdownMenuItem(text = { Text("Kosongkan isian", color = MaterialTheme.colorScheme.error) }, onClick = { typeMenu = false; save("") })
                        }
                    }
                    if (!readOnly) TextButton(onClick = { useGeometry() }, enabled = canSave) { Text("Gunakan") }
                },
                colors = TopAppBarDefaults.topAppBarColors(containerColor = SlColor.bg),
            )
            UnofficialStrip()
            // Peta/permukaan GL bisa menggambar di luar kotaknya; potong agar strip penyangkalan di atasnya tetap terlihat.
            Box(Modifier.weight(1f).fillMaxWidth().clipToBounds()) {
                AndroidView(modifier = Modifier.fillMaxSize().clipToBounds(), factory = { ctx ->
                    Configuration.getInstance().userAgentValue = "${ctx.packageName}/${BuildConfig.VERSION_NAME}"
                    MapView(ctx).apply {
                        // Ubin 256 px digambar per dp seperti MKTileOverlay iOS (per pt), jadi label jalan sama besar dan level zoom sama.
                        setTilesScaledToDpi(true); setTileSource(TileSourceFactory.MAPNIK); setMultiTouchControls(true); setMaxZoomLevel(19.0)
                        controller.setZoom(14.0); controller.setCenter(points.firstOrNull() ?: GeoPoint(0.87, 104.15))
                        mapRef = this
                    }
                }, update = update@{ map ->
                    map.overlays.clear()
                    if (readOnly) {
                        val center = NativeGeometry.add(map,initialGeometry)
                        if (initialCenter == null && center != null) { initialCenter = center; map.controller.setCenter(center); NativeGeometry.fit(map) }
                        devicePosition?.let { point ->
                            val position = JSONObject().put("type", "Point").put("coordinates", JSONArray().put(point.longitude).put(point.latitude))
                            NativeGeometry.add(map, JSONObject().put("type", "Feature").put("properties", JSONObject().put("color", "#1d82f5").put("title", "Lokasi perangkat")).put("geometry", position))
                        }
                        if (measuring) {
                            if (measured.size >= 2) map.overlays.add(Polyline(map).apply { setPoints(measured.toList()); outlinePaint.color = android.graphics.Color.rgb(245,183,0); outlinePaint.strokeWidth = NativeGeometry.stroke(map) })
                            measured.forEach { point -> NativeGeometry.add(map, JSONObject().put("type", "Feature").put("properties", JSONObject().put("color", "#f5b700").put("title", "Titik pengukuran")).put("geometry", JSONObject().put("type", "Point").put("coordinates", JSONArray().put(point.longitude).put(point.latitude)))) }
                            map.overlays.add(MapEventsOverlay(object : MapEventsReceiver {
                                override fun singleTapConfirmedHelper(point: GeoPoint): Boolean { measured.add(point); return true }
                                override fun longPressHelper(point: GeoPoint) = singleTapConfirmedHelper(point)
                            }))
                        }
                        map.invalidate()
                        return@update
                    }
                    map.overlays.add(MapEventsOverlay(object : MapEventsReceiver {
                        override fun singleTapConfirmedHelper(point: GeoPoint): Boolean { if (type == "POINT") points.clear(); points.add(point); return true }
                        override fun longPressHelper(point: GeoPoint) = singleTapConfirmedHelper(point)
                    }))
                    if (type in setOf("MULTIPOLYGON", "MULTILINESTRING")) polygonParts.forEachIndexed { index,coords -> if (index!=activePart) NativeGeometry.add(map,JSONObject().put("type", if (area) "Polygon" else "LineString").put("coordinates",coords)) }
                    if (area) {
                        val rings = currentParts()[activePart]
                        if ((rings.optJSONArray(0)?.length() ?: 0) >= 4) {
                            val valid = JSONArray().put(rings.getJSONArray(0))
                            for (index in 1 until rings.length()) if (rings.getJSONArray(index).length() >= 4) valid.put(rings.getJSONArray(index))
                            NativeGeometry.add(map, JSONObject().put("type", "Polygon").put("coordinates", valid))
                        }
                    }
                    else if (line && points.size >= 2) map.overlays.add(Polyline(map).apply { setPoints(points.toList()); outlinePaint.color = android.graphics.Color.rgb(29, 130, 245); outlinePaint.strokeWidth = NativeGeometry.stroke(map) })
                    points.forEach { point -> map.overlays.add(Marker(map).apply { position = point; setAnchor(Marker.ANCHOR_CENTER, Marker.ANCHOR_BOTTOM) }) }
                    if (initialCenter == null && points.isNotEmpty()) { initialCenter = points.first(); map.controller.setCenter(points.first()); NativeGeometry.fit(map) }
                    map.invalidate()
                })
                Text("© OpenStreetMap contributors", Modifier.align(Alignment.TopEnd).padding(8.dp).background(SlColor.bg.copy(alpha = .8f), RoundedCornerShape(6.dp)).padding(horizontal = 6.dp, vertical = 2.dp),
                    style = MaterialTheme.typography.labelSmall, color = SlColor.textMuted)
                Surface(Modifier.align(Alignment.BottomCenter).fillMaxWidth().navigationBarsPadding().padding(12.dp), shape = RoundedCornerShape(24.dp),
                    color = MaterialTheme.colorScheme.surfaceContainer, shadowElevation = 6.dp, tonalElevation = 2.dp) {
                    Row(Modifier.padding(start = 20.dp, end = 8.dp, top = 8.dp, bottom = 8.dp), verticalAlignment = Alignment.CenterVertically) {
                        Column(Modifier.weight(1f).padding(vertical = 6.dp)) {
                            val status = when {
                                area && activeRing > 0 && !readOnly -> "Lubang $activeRing: gambar area yang dikecualikan."
                                area && !readOnly && points.size >= 3 -> "Perkiraan luas: ${slDecimal(NativeGeo.polygonArea(currentParts()))} m²"
                                readOnly && measuring -> "Perkiraan jarak: ${slDecimal(NativeGeo.distance(measured.map { it.longitude to it.latitude }))} m"
                                !readOnly && points.isNotEmpty() && type != "POINT" -> "${points.size} titik"
                                else -> null
                            }
                            Text(status ?: hint, style = MaterialTheme.typography.bodyMedium, color = SlColor.text)
                            if (feedback.isNotBlank()) Text(feedback, style = MaterialTheme.typography.bodySmall, color = SlColor.textMuted)
                            else if (status != null) Text(hint, style = MaterialTheme.typography.bodySmall, color = SlColor.textMuted)
                        }
                        if (readOnly) {
                            if (measuring && measured.isNotEmpty()) IconButton(onClick = { measured.removeAt(measured.lastIndex) }) { Icon(Icons.AutoMirrored.Outlined.Undo, "Urungkan titik ukur") }
                            IconToggleButton(checked = measuring, onCheckedChange = { measuring = it; measured.clear() }) { Icon(Icons.Outlined.Straighten, if (measuring) "Selesai mengukur" else "Ukur jarak") }
                        } else IconButton(onClick = { if (points.isNotEmpty()) points.removeAt(points.lastIndex) }, enabled = points.isNotEmpty()) { Icon(Icons.AutoMirrored.Outlined.Undo, "Urungkan titik") }
                        FilledTonalIconButton(onClick = askLocation) { Icon(Icons.Outlined.MyLocation, "GPS saya") }
                    }
                }
            }
        } }
    }
    DisposableEffect(Unit) { onDispose { mapRef?.onDetach() } }
}
