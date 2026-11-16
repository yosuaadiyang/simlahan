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
import androidx.compose.foundation.layout.*
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Modifier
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

@Composable fun NativeMapDialog(initial: String, geometryType: String, save: (String) -> Unit, close: () -> Unit, readOnly: Boolean = false) {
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
    fun ring(): JSONArray = JSONArray().apply { points.forEach { put(JSONArray().put(it.longitude).put(it.latitude)) }; if (points.isNotEmpty() && points.first()!=points.last()) put(JSONArray().put(points.first().longitude).put(points.first().latitude)) }
    fun savePart() {
        val part = if (area) (polygonParts.getOrNull(activePart)?.let { JSONArray(it.toString()) } ?: JSONArray()).apply { put(0,ring()) } else ring()
        if (polygonParts.isEmpty()) polygonParts.add(part) else polygonParts[activePart] = part
    }
    fun loadPart() {
        points.clear()
        val part = polygonParts[activePart]
        val coords = if (area) part.optJSONArray(0) ?: JSONArray() else part
        for (i in 0 until coords.length()) coords.getJSONArray(i).let { points.add(GeoPoint(it.getDouble(1),it.getDouble(0))) }
        if (area && points.size > 1 && points.first() == points.last()) points.removeAt(points.lastIndex)
    }
    fun selectPart(index: Int) { savePart(); activePart = index; loadPart() }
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
    fun location() { scope.launch { feedback = "Mencari lokasi…"; val point = locate(context); if (point != null) { if (type == "POINT") points.clear(); points.add(point); mapRef?.controller?.animateTo(point); feedback = "Lokasi ditambahkan." } else feedback = "Lokasi belum tersedia. Aktifkan GPS atau pilih titik pada peta." } }
    val permission = rememberLauncherForActivityResult(ActivityResultContracts.RequestMultiplePermissions()) { results -> if (results.values.any { it }) location() else feedback = "Izin lokasi ditolak. Anda tetap dapat memilih titik pada peta." }
    Dialog(onDismissRequest = close, properties = DialogProperties(usePlatformDefaultWidth = false)) {
        Surface(Modifier.fillMaxSize(), color = MaterialTheme.colorScheme.background) {
            Column(Modifier.safeDrawingPadding().padding(16.dp)) {
                Text(if (readOnly) "Peta lahan" else if (area) "Gambar batas bidang" else if (line) "Gambar jalur" else "Pilih lokasi", style = MaterialTheme.typography.titleLarge)
                if (!readOnly) Text(if (area || line) "Ketuk peta untuk menambahkan titik berurutan." else "Ketuk peta atau gunakan GPS.")
                if (genericType && !readOnly) Row { listOf("POINT" to "Titik", "POLYGON" to "Bidang", "LINESTRING" to "Jalur").forEach { (kind,label) -> TextButton(onClick = { type = kind; points.clear(); polygonParts.clear(); activePart = 0 }) { Text(label) } } }
                if (type in setOf("MULTIPOLYGON", "MULTILINESTRING") && !readOnly) Row {
                    Box { TextButton(onClick={partMenu=true}) { Text("Bagian ${activePart+1} / ${maxOf(1,polygonParts.size)}") }; DropdownMenu(expanded=partMenu,onDismissRequest={partMenu=false}) { polygonParts.indices.forEach { index -> DropdownMenuItem(text={Text("Bagian ${index+1}")},onClick={selectPart(index);partMenu=false}) } } }
                    TextButton(onClick={savePart();polygonParts.add(JSONArray());activePart=polygonParts.lastIndex;points.clear()}) {Text("Tambah bagian")}
                    if (polygonParts.size>1) TextButton(onClick={polygonParts.removeAt(activePart);activePart=minOf(activePart,polygonParts.lastIndex);loadPart()}) {Text("Hapus bagian")}

                }
                AndroidView(modifier = Modifier.weight(1f).fillMaxWidth().padding(vertical = 12.dp), factory = { ctx ->
                    Configuration.getInstance().userAgentValue = "${ctx.packageName}/${BuildConfig.VERSION_NAME}"
                    MapView(ctx).apply {
                        setTileSource(TileSourceFactory.MAPNIK); setMultiTouchControls(true)
                        controller.setZoom(14.0); controller.setCenter(points.firstOrNull() ?: GeoPoint(0.87, 104.15))
                        mapRef = this
                    }
                }, update = update@{ map ->
                    map.overlays.clear()
                    if (readOnly) {
                        val center = NativeGeometry.add(map,initialGeometry)
                        if (initialCenter == null && center != null) { initialCenter = center; map.controller.setCenter(center) }
                        map.invalidate()
                        return@update
                    }
                    map.overlays.add(MapEventsOverlay(object : MapEventsReceiver {
                        override fun singleTapConfirmedHelper(point: GeoPoint): Boolean { if (type == "POINT") points.clear(); points.add(point); return true }
                        override fun longPressHelper(point: GeoPoint) = singleTapConfirmedHelper(point)
                    }))
                    if (type in setOf("MULTIPOLYGON", "MULTILINESTRING")) polygonParts.forEachIndexed { index,coords -> if (index!=activePart) NativeGeometry.add(map,JSONObject().put("type", if (area) "Polygon" else "LineString").put("coordinates",coords)) }
                    if (area && points.size >= 3) map.overlays.add(Polygon(map).apply { setPoints(points.toList()); polygonParts.getOrNull(activePart)?.let { rings -> if (rings.length() > 1) setHoles((1 until rings.length()).map { index -> val hole = rings.getJSONArray(index); (0 until hole.length()).map { j -> val pair = hole.getJSONArray(j); GeoPoint(pair.getDouble(1), pair.getDouble(0)) } }) }; fillPaint.color = 0x55348758; outlinePaint.color = android.graphics.Color.rgb(12, 68, 59) })
                    else if (line && points.size >= 2) map.overlays.add(Polyline(map).apply { setPoints(points.toList()); outlinePaint.color = android.graphics.Color.rgb(12, 68, 59) })
                    points.forEach { point -> map.overlays.add(Marker(map).apply { position = point; setAnchor(Marker.ANCHOR_CENTER, Marker.ANCHOR_BOTTOM) }) }
                    map.invalidate()
                })
                Text("© OpenStreetMap contributors", style = MaterialTheme.typography.labelSmall)
                Text(feedback, style = MaterialTheme.typography.bodySmall)
                if (area && !readOnly && points.size>=3) Text("Perkiraan luas gambar: %,.1f m²".format(NativeGeometry.area(points)),style=MaterialTheme.typography.labelMedium)
                if (!readOnly) Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    OutlinedButton(onClick = { permission.launch(arrayOf(Manifest.permission.ACCESS_FINE_LOCATION, Manifest.permission.ACCESS_COARSE_LOCATION)) }) { Text("GPS saya") }
                    OutlinedButton(onClick = { if (points.isNotEmpty()) points.removeAt(points.lastIndex) }) { Text("Urungkan titik") }
                }
                Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween) {
                    TextButton(onClick = close) { Text(if (readOnly) "Tutup" else "Batal") }
                    if (!readOnly) Button(onClick = {
                        val coordinates = if (type == "POINT") JSONArray().put(points[0].longitude).put(points[0].latitude)
                        else JSONArray().apply { points.forEach { put(JSONArray().put(it.longitude).put(it.latitude)) }; if (area && points.first() != points.last()) put(JSONArray().put(points[0].longitude).put(points[0].latitude)) }
                        val json = JSONObject().put("type", when { type == "MULTIPOLYGON" -> "MultiPolygon"; type == "MULTILINESTRING" -> "MultiLineString"; type == "MULTIPOINT" -> "MultiPoint"; area -> "Polygon"; line -> "LineString"; else -> "Point" })
                        if (area) { savePart(); json.put("coordinates",if(type=="MULTIPOLYGON") JSONArray(polygonParts.toList()) else polygonParts.first()) }
                        else if (type == "MULTILINESTRING") { savePart(); json.put("coordinates", JSONArray(polygonParts.toList())) }
                        else json.put("coordinates", coordinates)
                        save(json.toString())
                    }, enabled = type in setOf("POINT","MULTIPOINT","POLYGON","MULTIPOLYGON","LINESTRING","MULTILINESTRING") && points.size >= (if (area) 3 else if (line) 2 else 1) && (type !in setOf("MULTIPOLYGON", "MULTILINESTRING") || polygonParts.indices.all { it == activePart || (if (area) polygonParts[it].optJSONArray(0)?.length() ?: 0 else polygonParts[it].length()) >= (if (area) 4 else 2) })) { Text("Gunakan lokasi") }
                }
            }
        }
    }
    DisposableEffect(Unit) { onDispose { mapRef?.onDetach() } }
}
