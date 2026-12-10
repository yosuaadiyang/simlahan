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
import androidx.compose.foundation.border
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Modifier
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

private suspend fun locate(context: Context): GeoPoint? {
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
    var partMenu by remember { mutableStateOf(false) }
    var activeRing by remember { mutableIntStateOf(0) }
    var ringMenu by remember { mutableStateOf(false) }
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
    Dialog(onDismissRequest = close, properties = DialogProperties(usePlatformDefaultWidth = false)) {
        Surface(Modifier.fillMaxSize(), color = SlColor.bg) { Column(Modifier.fillMaxSize()) {
            SlTopBar(if (readOnly) "Peta lahan" else if (area) "Gambar batas bidang" else if (line) "Gambar jalur" else "Pilih lokasi",
                if (readOnly) "Geser dan perbesar peta" else if (area || line) "Ketuk peta untuk menambahkan titik berurutan." else "Ketuk peta atau gunakan GPS.", onBack = close)
            UnofficialStrip()
            Column(Modifier.weight(1f).navigationBarsPadding().padding(start = 16.dp, end = 16.dp, top = 8.dp, bottom = 12.dp)) {
                if (genericType && !readOnly) Box {
                    SlTextButton(onClick = { typeMenu = true }, icon = "layers") { Text("Bentuk: " + type) }
                    DropdownMenu(expanded = typeMenu, onDismissRequest = { typeMenu = false }, containerColor = SlColor.surface) {
                        listOf("POINT" to "Titik", "MULTIPOINT" to "Beberapa titik", "POLYGON" to "Bidang", "MULTIPOLYGON" to "Beberapa bidang", "LINESTRING" to "Jalur", "MULTILINESTRING" to "Beberapa jalur").forEach { (kind, label) ->
                            DropdownMenuItem(text = { Text(label) }, onClick = { type = kind; points.clear(); polygonParts.clear(); activePart = 0; activeRing = 0; typeMenu = false })
                        }
                    }
                }
                if (readOnly) Row {
                    SlTextButton(onClick = { measuring = !measuring; measured.clear() }, icon = if (measuring) "check" else "pen") { Text(if (measuring) "Selesai mengukur" else "Ukur jarak") }
                    SlTextButton(onClick = { permission.launch(arrayOf(Manifest.permission.ACCESS_FINE_LOCATION, Manifest.permission.ACCESS_COARSE_LOCATION)) }, icon = "locate") { Text("GPS saya") }
                    if (measuring) {
                        SlTextButton(onClick = { if (measured.isNotEmpty()) measured.removeAt(measured.lastIndex) }) { Text("Urungkan") }
                        SlTextButton(onClick = { measured.clear() }) { Text("Ukur ulang") }
                    }
                }
                if (type in setOf("MULTIPOLYGON", "MULTILINESTRING") && !readOnly) Row {
                    Box { SlTextButton(onClick={partMenu=true}) { Text("Bagian ${activePart+1} / ${maxOf(1,polygonParts.size)}") }; DropdownMenu(expanded=partMenu,onDismissRequest={partMenu=false}) { polygonParts.indices.forEach { index -> DropdownMenuItem(text={Text("Bagian ${index+1}")},onClick={selectPart(index);partMenu=false}) } } }
                    SlTextButton(onClick={savePart();polygonParts.add(JSONArray());activePart=polygonParts.lastIndex;activeRing=0;points.clear()}) {Text("Tambah bagian")}
                    if (polygonParts.size>1) SlTextButton(onClick={polygonParts.removeAt(activePart);activePart=minOf(activePart,polygonParts.lastIndex);activeRing=0;loadPart()}) {Text("Hapus bagian")}

                }
                if (area && !readOnly) Row {
                    Box {
                        SlTextButton(onClick = { ringMenu = true }) { Text(if (activeRing == 0) "Tepi luar" else "Lubang " + activeRing) }
                        DropdownMenu(expanded = ringMenu, onDismissRequest = { ringMenu = false }) {
                            for (index in 0 until maxOf(1, polygonParts.getOrNull(activePart)?.length() ?: 0)) DropdownMenuItem(
                                text = { Text(if (index == 0) "Tepi luar" else "Lubang " + index) },
                                onClick = { savePart(); activeRing = index; loadPart(); ringMenu = false })
                        }
                    }
                    SlTextButton(enabled = points.size >= 3, onClick = {
                        savePart(); val rings = JSONArray(polygonParts[activePart].toString()); rings.put(JSONArray())
                        polygonParts[activePart] = rings; activeRing = rings.length() - 1; points.clear()
                    }) { Text("Tambah lubang") }
                    if (activeRing > 0) SlTextButton(onClick = {
                        val rings = JSONArray(polygonParts[activePart].toString()); rings.remove(activeRing)
                        polygonParts[activePart] = rings; activeRing = 0; loadPart()
                    }) { Text("Hapus lubang") }
                }
                if (area && activeRing > 0 && !readOnly) Text("Gambar area yang dikecualikan di dalam batas bidang.", style = SlTypography.bodySmall)
                AndroidView(modifier = Modifier.weight(1f).fillMaxWidth().padding(vertical = 10.dp).clip(RoundedCornerShape(SlSize.radiusLg.dp)).border(1.dp, SlColor.border, RoundedCornerShape(SlSize.radiusLg.dp)), factory = { ctx ->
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
                Text("© OpenStreetMap contributors", style = SlTypography.labelSmall, color = SlColor.textMuted)
                if (feedback.isNotBlank()) Text(feedback, style = SlTypography.bodySmall, color = SlColor.gray700)
                if (area && !readOnly && points.size>=3) Text("Perkiraan luas bidang: ${slDecimal(NativeGeo.polygonArea(currentParts()))} m²",style=SlTypography.labelMedium)
                if (readOnly && measuring) Text("Ketuk peta. Perkiraan jarak: ${slDecimal(NativeGeo.distance(measured.map { it.longitude to it.latitude }))} m", style = SlTypography.labelMedium)
                if (!readOnly) Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    SlOutlineButton(onClick = { permission.launch(arrayOf(Manifest.permission.ACCESS_FINE_LOCATION, Manifest.permission.ACCESS_COARSE_LOCATION)) }, icon = "locate") { Text("GPS saya") }
                    SlOutlineButton(onClick = { if (points.isNotEmpty()) points.removeAt(points.lastIndex) }, icon = "back") { Text("Urungkan titik") }
                }
                Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween) {
                    SlTextButton(onClick = close) { Text(if (readOnly) "Tutup" else "Batal") }
                    if (!readOnly && canClear) SlTextButton(onClick = { save("") }, color = SlColor.danger600) { Text("Kosongkan") }
                    if (!readOnly) SlButton(onClick = {
                        val coordinates = if (type == "POINT") JSONArray().put(points[0].longitude).put(points[0].latitude)
                        else JSONArray().apply { points.forEach { put(JSONArray().put(it.longitude).put(it.latitude)) }; if (area && points.first() != points.last()) put(JSONArray().put(points[0].longitude).put(points[0].latitude)) }
                        val json = JSONObject().put("type", when { type == "MULTIPOLYGON" -> "MultiPolygon"; type == "MULTILINESTRING" -> "MultiLineString"; type == "MULTIPOINT" -> "MultiPoint"; area -> "Polygon"; line -> "LineString"; else -> "Point" })
                        if (area) { savePart(); json.put("coordinates",if(type=="MULTIPOLYGON") JSONArray(polygonParts.toList()) else polygonParts.first()) }
                        else if (type == "MULTILINESTRING") { savePart(); json.put("coordinates", JSONArray(polygonParts.toList())) }
                        else json.put("coordinates", coordinates)
                        save(json.toString())
                    }, enabled = canSave, icon = "check") { Text("Gunakan lokasi") }
                }
            }
        } }
    }
    DisposableEffect(Unit) { onDispose { mapRef?.onDetach() } }
}
