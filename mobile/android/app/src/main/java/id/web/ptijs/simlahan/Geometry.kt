package id.web.ptijs.simlahan

import org.json.JSONArray
import org.json.JSONObject
import org.osmdroid.util.BoundingBox
import org.osmdroid.util.GeoPoint
import org.osmdroid.views.MapView
import org.osmdroid.views.overlay.Marker
import org.osmdroid.views.overlay.Polygon
import org.osmdroid.views.overlay.Polyline
import android.graphics.Color
import android.graphics.drawable.GradientDrawable
import kotlin.math.*

object NativeGeometry {
    /**
     * Paskan peta sekali ke isi yang sudah digambar, sama dengan iOS NativeGeoCanvas:
     * bidang/garis dengan tepi 30 dan rentang minimum ±0,0045° (±500 m) agar jalan sekitar terlihat
     * dan zoom tidak melewati ubin OSM (maks. 19); satu titik saja dengan rentang 0,02 derajat.
     */
    fun fit(map: MapView) {
        val shapes = map.overlays.flatMap { overlay -> when (overlay) { is Polygon -> overlay.actualPoints; is Polyline -> overlay.actualPoints; else -> emptyList() } }
        val marker = map.overlays.filterIsInstance<Marker>().firstOrNull()?.position
        val padding = (30 * map.resources.displayMetrics.density).toInt()
        val apply = {
            if (shapes.isNotEmpty()) {
                val box = BoundingBox.fromGeoPointsSafe(shapes); val lat = box.centerLatitude; val lon = box.centerLongitude
                map.zoomToBoundingBox(BoundingBox(maxOf(box.latNorth, lat + MIN_HALF_SPAN), maxOf(box.lonEast, lon + MIN_HALF_SPAN), minOf(box.latSouth, lat - MIN_HALF_SPAN), minOf(box.lonWest, lon - MIN_HALF_SPAN)), false, padding)
            }
            else if (marker != null) map.zoomToBoundingBox(BoundingBox(marker.latitude + 0.01, marker.longitude + 0.01, marker.latitude - 0.01, marker.longitude - 0.01), false)
        }
        if (map.isLayoutOccurred) apply() else map.addOnFirstLayoutListener { _, _, _, _, _ -> apply() }
    }
    /** Setengah rentang minimum bingkai bidang, sama dengan iOS slMinHalfSpan. */
    const val MIN_HALF_SPAN = 0.0045
    /** Tebal garis bidang/garis: 2 dp, sama dengan iOS (lineWidth 2). */
    fun stroke(map: MapView) = 2f * map.resources.displayMetrics.density
    private fun point(pair: JSONArray) = GeoPoint(pair.getDouble(1), pair.getDouble(0))
    private fun line(coords: JSONArray) = (0 until coords.length()).map { point(coords.getJSONArray(it)) }
    fun add(map: MapView, geometry: JSONObject, depth: Int = 0, properties: JSONObject = JSONObject()): GeoPoint? {
        if (depth > 32) return null
        var first: GeoPoint? = null
        fun child(value: JSONObject, style: JSONObject = properties) { val p = add(map, value, depth + 1, style); if (first == null) first = p }
        val color = try { Color.parseColor(properties.text("color", "#1D82F5")) } catch (_: Exception) { Color.rgb(29,130,245) }
        val label = properties.text("title", properties.text("name", "Lokasi"))
        val description = properties.optJSONArray("rows")?.let { rows ->
            (0 until rows.length()).mapNotNull { index -> rows.optJSONArray(index)?.let { it.optString(0) + ": " + it.optString(1) } }.joinToString("\n")
        }.orEmpty()
        try {
            val coords = geometry.optJSONArray("coordinates")
            when (geometry.text("type")) {
                "FeatureCollection" -> geometry.items("features").forEach { child(it) }
                "Feature" -> geometry.optJSONObject("geometry")?.let { child(it, geometry.optJSONObject("properties") ?: JSONObject()) }
                "GeometryCollection" -> geometry.items("geometries").forEach { child(it) }
                "Point" -> { val p = point(coords!!); map.overlays.add(Marker(map).apply {
                    position = p; title = label
                    snippet = android.text.TextUtils.htmlEncode(description).replace("\n", "<br>")
                    if (properties.has("color")) {
                        val size = (20 * map.context.resources.displayMetrics.density).toInt()
                        icon = GradientDrawable().apply { shape = GradientDrawable.OVAL; setColor(color); setStroke(2, Color.WHITE); setSize(size, size) }
                        setAnchor(Marker.ANCHOR_CENTER, Marker.ANCHOR_CENTER)
                    } else setAnchor(Marker.ANCHOR_CENTER, Marker.ANCHOR_BOTTOM)
                }); first = p }
                "LineString" -> { val points = line(coords!!); map.overlays.add(Polyline(map).apply { setPoints(points); outlinePaint.color = color; outlinePaint.strokeWidth = stroke(map); title = label }); first = points.firstOrNull() }
                "Polygon" -> {
                    val points = line(coords!!.getJSONArray(0))
                    map.overlays.add(Polygon(map).apply { setPoints(points); if (coords.length()>1) setHoles((1 until coords.length()).map { line(coords.getJSONArray(it)) }); fillPaint.color=if(properties.optBoolean("outline")) Color.TRANSPARENT else (color and 0x00ffffff) or 0x33000000; outlinePaint.color=color; outlinePaint.strokeWidth=stroke(map); title=label })
                    first = points.firstOrNull()
                }
                "MultiPoint", "MultiLineString", "MultiPolygon" -> {
                    val kind = mapOf("MultiPoint" to "Point", "MultiLineString" to "LineString", "MultiPolygon" to "Polygon").getValue(geometry.getString("type"))
                    for (i in 0 until coords!!.length()) child(JSONObject().put("type", kind).put("coordinates", coords.getJSONArray(i)))
                }
            }
        } catch (_: Exception) { /* Keep other valid features visible. */ }
        return first
    }
    fun area(points: List<GeoPoint>): Double {
        return NativeGeo.area(points.map { it.longitude to it.latitude })
    }
}
