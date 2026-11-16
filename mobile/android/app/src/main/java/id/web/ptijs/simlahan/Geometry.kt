package id.web.ptijs.simlahan

import org.json.JSONArray
import org.json.JSONObject
import org.osmdroid.util.GeoPoint
import org.osmdroid.views.MapView
import org.osmdroid.views.overlay.Marker
import org.osmdroid.views.overlay.Polygon
import org.osmdroid.views.overlay.Polyline
import kotlin.math.*

object NativeGeometry {
    private fun point(pair: JSONArray) = GeoPoint(pair.getDouble(1), pair.getDouble(0))
    private fun line(coords: JSONArray) = (0 until coords.length()).map { point(coords.getJSONArray(it)) }
    fun add(map: MapView, geometry: JSONObject, depth: Int = 0): GeoPoint? {
        if (depth > 32) return null
        var first: GeoPoint? = null
        fun child(value: JSONObject) { val p = add(map, value, depth + 1); if (first == null) first = p }
        try {
            val coords = geometry.optJSONArray("coordinates")
            when (geometry.text("type")) {
                "FeatureCollection" -> geometry.items("features").forEach(::child)
                "Feature" -> geometry.optJSONObject("geometry")?.let(::child)
                "GeometryCollection" -> geometry.items("geometries").forEach(::child)
                "Point" -> { val p = point(coords!!); map.overlays.add(Marker(map).apply { position = p; setAnchor(Marker.ANCHOR_CENTER, Marker.ANCHOR_BOTTOM) }); first = p }
                "LineString" -> { val points = line(coords!!); map.overlays.add(Polyline(map).apply { setPoints(points); outlinePaint.color = android.graphics.Color.rgb(12,68,59) }); first = points.firstOrNull() }
                "Polygon" -> {
                    val points = line(coords!!.getJSONArray(0))
                    map.overlays.add(Polygon(map).apply { setPoints(points); if (coords.length()>1) setHoles((1 until coords.length()).map { line(coords.getJSONArray(it)) }); fillPaint.color=0x55348758; outlinePaint.color=android.graphics.Color.rgb(12,68,59) })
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
        if (points.size < 3) return 0.0
        val radians = PI/180; val radius = 6371008.8
        var sum = 0.0
        for (index in points.indices) {
            val a = points[index]; val b = points[(index+1)%points.size]
            var difference = (b.longitude-a.longitude)*radians
            if (difference>PI) difference-=2*PI else if (difference < -PI) difference+=2*PI
            sum += difference*(2+sin(a.latitude*radians)+sin(b.latitude*radians))
        }
        return abs(sum)*radius*radius/2
    }
}
