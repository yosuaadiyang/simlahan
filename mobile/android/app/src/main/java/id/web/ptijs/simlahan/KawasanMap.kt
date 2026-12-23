package id.web.ptijs.simlahan

import android.graphics.Canvas
import android.graphics.Color
import android.graphics.DashPathEffect
import android.graphics.Paint
import android.graphics.Path
import android.graphics.Point
import android.graphics.Typeface
import android.view.MotionEvent
import androidx.compose.runtime.*
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clipToBounds
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.viewinterop.AndroidView
import org.json.JSONObject
import org.osmdroid.config.Configuration
import org.osmdroid.tileprovider.MapTileProviderBasic
import org.osmdroid.tileprovider.tilesource.OnlineTileSourceBase
import org.osmdroid.util.BoundingBox
import org.osmdroid.util.GeoPoint
import org.osmdroid.util.MapTileIndex
import org.osmdroid.views.MapView
import org.osmdroid.views.Projection
import org.osmdroid.views.overlay.Overlay
import org.osmdroid.views.overlay.TilesOverlay
import kotlin.math.hypot

const val KAWASAN_PATH = "/portal/kawasan/peta/"
private const val HIGHLIGHT = 0xFFF5B700.toInt()

fun kawasanColor(hex: String): Int = try { Color.parseColor(hex) } catch (_: Exception) { Color.rgb(140, 154, 168) }

/** Pilihan tampilan peta kawasan; bertahan selama pengguna membuka rincian, formulir, lalu kembali. */
class KawasanViewState(val base: String) {
    var query by mutableStateOf("")
    var mode by mutableStateOf("")
    var keys by mutableStateOf(emptySet<String>())
    var zone by mutableStateOf("")
    var selected by mutableStateOf<String?>(null); private set
    var picking by mutableStateOf(false); private set
    var picked by mutableStateOf(emptyList<String>()); private set
    var basemap by mutableIntStateOf(0)
    var hiddenOutlines by mutableStateOf(emptySet<String>())
    var layers by mutableStateOf(emptySet<String>())
    /** Permintaan memindahkan kamera; naik setiap kali supaya lot yang sama bisa dituju lagi. */
    var cameraRequest by mutableIntStateOf(0); private set
    var center: GeoPoint? = null
    var zoom = 0.0

    private var opened = false

    fun open(data: KawasanData, focus: String) {
        if (!opened) { opened = true; layers = data.layers.filter { it.visible }.map { it.url }.toSet() }
        if (data.mode(mode)?.key != mode) { mode = data.modes.firstOrNull()?.key.orEmpty(); keys = emptySet() }
        if (data.zones.none { it.key == zone }) zone = ""
        picked = picked.filter { data.lot(it) != null }
        selected = data.lot(focus)?.code
        if (selected != null || center == null) cameraRequest++
    }
    /** Pilih satu lot. `move` = kamera ikut menuju lot (dari daftar), bukan ketukan di peta. */
    fun select(code: String?, move: Boolean = false) { selected = code; if (move && code != null) cameraRequest++ }
    fun toggleKey(key: String) { keys = if (key in keys) keys - key else keys + key }
    fun startPicking() { picking = true; picked = listOfNotNull(selected); selected = null }
    fun stopPicking() { picking = false; picked = emptyList() }
    fun togglePicked(code: String) { picked = if (code in picked) picked - code else picked + code }
    fun goTo(point: GeoPoint) { selected = null; center = point; zoom = 16.0; cameraRequest++ }
    fun showAll() { selected = null; center = null; cameraRequest++ }
    fun resetFilter() { query = ""; keys = emptySet(); zone = "" }
}

/** Semua lot dalam satu lapisan: isi berwarna, kode lot, sorotan pilihan, garis zona, dan ketukan. */
class KawasanOverlay(private val density: Float) : Overlay() {
    class Item(val lot: KawasanLot, val shape: KawasanShape, val color: Int)
    class Line(val shape: KawasanShape, val color: Int)

    var items = emptyList<Item>()
    var lines = emptyList<Line>()
    var selected: String? = null
    var picked = emptySet<String>()
    var device: GeoPoint? = null
    var onTap: (String?) -> Unit = {}

    private val path = Path()
    private val point = Point()
    private val fill = Paint(Paint.ANTI_ALIAS_FLAG).apply { style = Paint.Style.FILL }
    private val stroke = Paint(Paint.ANTI_ALIAS_FLAG).apply { style = Paint.Style.STROKE; strokeJoin = Paint.Join.ROUND }
    private val text = Paint(Paint.ANTI_ALIAS_FLAG).apply { textAlign = Paint.Align.CENTER; textSize = 12 * density; typeface = Typeface.DEFAULT_BOLD }
    private val dash = DashPathEffect(floatArrayOf(8 * density, 5 * density), 0f)

    override fun draw(canvas: Canvas, projection: Projection) {
        val box = projection.boundingBox
        for (line in lines) if (visible(line.shape, box)) {
            trace(line.shape, projection)
            outline(canvas, line.color, 2f, dash)
        }
        val shown = items.filter { visible(it.shape, box) }
        for (item in shown) if (!isTiny(item.shape, projection)) {
            trace(item.shape, projection)
            val picked = item.lot.code in picked
            fill.color = item.color; fill.alpha = if (picked) 200 else 120
            canvas.drawPath(path, fill)
            outline(canvas, item.color, 2f)
        }
        // Pilihan digambar terakhir supaya tidak tertutup lot tetangganya.
        for (item in shown) if ((item.lot.code == selected || item.lot.code in picked) && !isTiny(item.shape, projection)) {
            trace(item.shape, projection)
            outline(canvas, Color.WHITE, 6f); outline(canvas, HIGHLIGHT, 3.5f)
        }
        for (item in shown) label(canvas, item, projection)
        device?.let { position ->
            projection.toPixels(position, point)
            fill.color = Color.WHITE; canvas.drawCircle(point.x.toFloat(), point.y.toFloat(), 9 * density, fill)
            fill.color = Color.rgb(21, 112, 220); canvas.drawCircle(point.x.toFloat(), point.y.toFloat(), 6 * density, fill)
        }
    }

    private fun visible(shape: KawasanShape, box: BoundingBox) = !shape.isEmpty &&
        shape.west <= box.lonEast && shape.east >= box.lonWest && shape.south <= box.latNorth && shape.north >= box.latSouth

    private fun extent(shape: KawasanShape, projection: Projection): Pair<Int, Int> {
        projection.toPixels(GeoPoint(shape.north, shape.west), point)
        val left = point.x; val top = point.y
        projection.toPixels(GeoPoint(shape.south, shape.east), point)
        return point.x - left to point.y - top
    }
    /** Bidang yang terlalu kecil di layar diganti titik supaya tetap terlihat. */
    private fun isTiny(shape: KawasanShape, projection: Projection) = extent(shape, projection).let { maxOf(it.first, it.second) < 12 * density }

    private fun trace(shape: KawasanShape, projection: Projection) {
        path.rewind(); path.fillType = Path.FillType.EVEN_ODD
        for (rings in shape.polygons) for (ring in rings) {
            for (i in ring.indices step 2) {
                projection.toPixels(GeoPoint(ring[i + 1], ring[i]), point)
                if (i == 0) path.moveTo(point.x.toFloat(), point.y.toFloat()) else path.lineTo(point.x.toFloat(), point.y.toFloat())
            }
            if (shape.closed) path.close()
        }
    }

    private fun outline(canvas: Canvas, color: Int, width: Float, effect: DashPathEffect? = null) {
        stroke.color = color; stroke.strokeWidth = width * density; stroke.pathEffect = effect
        canvas.drawPath(path, stroke)
    }

    /** Kode lot bila muat di dalam bidangnya, atau titik untuk bidang yang terlalu kecil. */
    private fun label(canvas: Canvas, item: Item, projection: Projection) {
        val latitude = item.lot.latitude ?: return
        val longitude = item.lot.longitude ?: return
        val (width, height) = extent(item.shape, projection)
        projection.toPixels(GeoPoint(latitude, longitude), point)
        val x = point.x.toFloat(); val y = point.y.toFloat()
        if (maxOf(width, height) < 12 * density) {
            val chosen = item.lot.code == selected || item.lot.code in picked
            fill.color = if (chosen) HIGHLIGHT else Color.WHITE; canvas.drawCircle(x, y, (if (chosen) 8 else 6) * density, fill)
            fill.color = item.color; canvas.drawCircle(x, y, 4.5f * density, fill)
        } else if (text.measureText(item.lot.code) < width * .92f && height > 16 * density) {
            val baseline = y + 4 * density
            text.style = Paint.Style.STROKE; text.strokeWidth = 3 * density; text.color = Color.argb(200, 15, 43, 70)
            canvas.drawText(item.lot.code, x, baseline, text)
            text.style = Paint.Style.FILL; text.color = Color.WHITE
            canvas.drawText(item.lot.code, x, baseline, text)
        }
    }

    override fun onSingleTapConfirmed(event: MotionEvent, map: MapView): Boolean {
        val position = map.projection.fromPixels(event.x.toInt(), event.y.toInt())
        onTap(hit(position.longitude, position.latitude) ?: nearest(event, map))
        return true
    }

    /** Lot di titik ini; bila bertumpuk, yang paling kecil. */
    fun hit(longitude: Double, latitude: Double): String? =
        items.filter { it.shape.contains(longitude, latitude) }.minByOrNull { it.lot.areaM2 }?.lot?.code

    /** Jari lebih besar daripada lot saat peta diperkecil: ambil titik tengah lot terdekat dalam 24 dp. */
    private fun nearest(event: MotionEvent, map: MapView): String? = items.mapNotNull { item ->
        val latitude = item.lot.latitude ?: return@mapNotNull null
        map.projection.toPixels(GeoPoint(latitude, item.lot.longitude ?: return@mapNotNull null), point)
        item.lot.code to hypot(point.x - event.x, point.y - event.y)
    }.minByOrNull { it.second }?.takeIf { it.second <= 24 * density }?.first
}

/** Peta osmdroid dengan lot kawasan, garis zona, dan lapisan petugas. */
@Composable fun KawasanMapView(data: KawasanData, shown: List<KawasanLot>, view: KawasanViewState, layers: List<JSONObject>, device: GeoPoint?, modifier: Modifier = Modifier) {
    val context = LocalContext.current
    val density = context.resources.displayMetrics.density
    val overlay = remember { KawasanOverlay(density) }
    val map = remember {
        Configuration.getInstance().userAgentValue = "${context.packageName}/${BuildConfig.VERSION_NAME}"
        MapView(context).apply {
            setTilesScaledToDpi(true); setMultiTouchControls(true); setMinZoomLevel(4.0); setMaxZoomLevel(19.0)
            zoomController.setVisibility(org.osmdroid.views.CustomZoomButtonsController.Visibility.NEVER)
            setBackgroundColor(Color.rgb(224, 231, 238)); overlayManager.tilesOverlay.isEnabled = false
            contentDescription = "Peta lot kawasan"
            controller.setZoom(12.0); controller.setCenter(GeoPoint(.87, 104.15))
        }
    }
    val spec = data.basemaps.getOrNull(view.basemap)
    DisposableEffect(spec?.toString()) {
        val provider = spec?.takeIf { NativeTiles.url(it, 0, 0, 0) != null }?.let { item ->
            MapTileProviderBasic(context, object : OnlineTileSourceBase("SimLahan-" + NativeTiles.key(item), 0, item.optInt("maxZoom", 19).coerceIn(2, 22), 256, ".png", arrayOf("")) {
                override fun getTileURLString(tile: Long) = NativeTiles.url(item, MapTileIndex.getZoom(tile), MapTileIndex.getX(tile), MapTileIndex.getY(tile)).orEmpty()
            }).apply { tileRequestCompleteHandlers.add(map.tileRequestCompleteHandler) }
        }
        val tiles = provider?.let { TilesOverlay(it, context).apply { loadingBackgroundColor = Color.TRANSPARENT; loadingLineColor = Color.TRANSPARENT } }
        if (tiles != null) map.overlays.add(0, tiles)
        map.invalidate()
        onDispose { tiles?.let { map.overlays.remove(it) }; provider?.detach() }
    }
    LaunchedEffect(layers) {
        map.overlays.removeAll { it !is TilesOverlay }
        layers.forEach { NativeGeometry.add(map, it) }
        map.overlays.add(overlay); map.invalidate()
    }
    LaunchedEffect(view.cameraRequest) { frame(map, data, view) }
    val shapes = remember(data) { data.lots.associate { it.code to KawasanShape(it.geometry) } }
    val mode = data.mode(view.mode)
    val items = remember(shown, mode) { shown.map { lot -> KawasanOverlay.Item(lot, shapes.getValue(lot.code), kawasanColor(data.color(lot, mode))) } }
    val lines = remember(data, view.hiddenOutlines) {
        data.outlines.filter { it.visible != (it.key in view.hiddenOutlines) }.flatMap { outline ->
            outline.features.items("features").map { KawasanOverlay.Line(KawasanShape(it.optJSONObject("geometry")), kawasanColor(it.optJSONObject("properties")?.text("color").orEmpty())) }
        }
    }
    DisposableEffect(map) {
        map.onResume()
        onDispose {
            view.center = GeoPoint(map.mapCenter.latitude, map.mapCenter.longitude); view.zoom = map.zoomLevelDouble
            map.onPause(); map.onDetach()
        }
    }
    AndroidView(factory = { map }, modifier = modifier.clipToBounds(), update = {
        overlay.items = items; overlay.lines = lines
        overlay.selected = view.selected; overlay.picked = view.picked.toSet(); overlay.device = device
        overlay.onTap = { code -> if (!view.picking) { view.select(code); keepVisible(map, data, view) } else if (code != null) view.togglePicked(code) }
        it.invalidate()
    })
}

/** Lembar rincian meninggi setelah lot diketuk; geser peta hanya bila titik lotnya jadi tertutup atau di luar layar. */
private fun keepVisible(map: MapView, data: KawasanData, view: KawasanViewState) {
    val lot = data.lot(view.selected) ?: return
    val center = GeoPoint(lot.latitude ?: return, lot.longitude ?: return)
    map.postDelayed({
        if (view.selected != lot.code || !map.isAttachedToWindow) return@postDelayed
        val point = map.projection.toPixels(center, null); val margin = (24 * map.resources.displayMetrics.density).toInt()
        // Tepi atas ditempati deretan saringan, tepi bawah sudut lembar.
        if (point.x !in margin..map.width - margin || point.y !in 2 * margin..map.height - 2 * margin) map.controller.animateTo(center)
    }, 400)
}

/** Arahkan kamera: ke lot yang dipilih, ke posisi terakhir, atau ke semua lot. */
private fun frame(map: MapView, data: KawasanData, view: KawasanViewState) {
    val saved = view.center
    if (view.selected == null && saved != null) { map.controller.setZoom(view.zoom); map.controller.setCenter(saved); return }
    val shapes = (data.lot(view.selected)?.let(::listOf) ?: data.lots).map { KawasanShape(it.geometry) }.filterNot { it.isEmpty }
    if (shapes.isEmpty()) return
    val north = shapes.maxOf { it.north }; val south = shapes.minOf { it.south }
    val east = shapes.maxOf { it.east }; val west = shapes.minOf { it.west }
    val latitude = (north + south) / 2; val longitude = (east + west) / 2
    val half = NativeGeometry.MIN_HALF_SPAN
    val box = BoundingBox(maxOf(north, latitude + half), maxOf(east, longitude + half), minOf(south, latitude - half), minOf(west, longitude - half))
    val padding = (40 * map.resources.displayMetrics.density).toInt()
    fun show(animated: Boolean) {
        val height = map.height
        map.zoomToBoundingBox(box, animated, padding)
        // Tinggi peta menyesuaikan lembar rincian setelah isinya diukur; hitung ulang bila berubah.
        map.postDelayed({ if (map.isAttachedToWindow && map.height != height) map.zoomToBoundingBox(box, animated, padding) }, 100)
    }
    if (map.isLayoutOccurred) show(animated = true)
    else map.addOnFirstLayoutListener { _, _, _, _, _ -> show(animated = false) }
}
