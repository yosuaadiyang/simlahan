package id.web.ptijs.simlahan

import org.json.JSONArray
import org.json.JSONObject
import kotlin.math.*

/** GeoJSON coordinates use longitude, latitude throughout these helpers. */
object NativeGeo {
    fun isGeometry(value: JSONObject?): Boolean = value?.optString("type") in setOf("Point", "MultiPoint", "LineString", "MultiLineString", "Polygon", "MultiPolygon", "GeometryCollection", "Feature", "FeatureCollection")
    fun sequence(points: List<Pair<Double, Double>>, close: Boolean): JSONArray {
        val result = JSONArray(points.map { JSONArray().put(it.first).put(it.second) })
        if (close && points.size >= 3 && points.first() != points.last()) result.put(JSONArray().put(points.first().first).put(points.first().second))
        return result
    }
    fun replaceRing(parts: List<JSONArray>, part: Int, ring: Int, coordinates: JSONArray): List<JSONArray> {
        val copy = parts.map { JSONArray(it.toString()) }.toMutableList()
        if (copy.isEmpty()) copy.add(JSONArray())
        require(part in copy.indices && ring in 0..copy[part].length())
        copy[part].put(ring, JSONArray(coordinates.toString()))
        return copy
    }
    fun distance(points: List<Pair<Double, Double>>): Double {
        var result = 0.0
        for (index in 1 until points.size) {
            val a = points[index - 1]; val b = points[index]
            val lat1 = Math.toRadians(a.second); val lat2 = Math.toRadians(b.second)
            val h = sin((lat2 - lat1) / 2).pow(2) + cos(lat1) * cos(lat2) * sin(Math.toRadians(b.first - a.first) / 2).pow(2)
            result += 2 * 6371008.8 * asin(sqrt(h.coerceIn(0.0, 1.0)))
        }
        return result
    }
    fun area(points: List<Pair<Double, Double>>): Double {
        if (points.size < 3) return 0.0
        var sum = 0.0
        for (index in points.indices) {
            val a = points[index]; val b = points[(index + 1) % points.size]
            var difference = Math.toRadians(b.first - a.first)
            if (difference > PI) difference -= 2 * PI else if (difference < -PI) difference += 2 * PI
            sum += difference * (2 + sin(Math.toRadians(a.second)) + sin(Math.toRadians(b.second)))
        }
        return abs(sum) * 6371008.8 * 6371008.8 / 2
    }
    fun polygonArea(parts: List<JSONArray>): Double = parts.sumOf { rings ->
        fun points(ring: JSONArray) = (0 until ring.length()).map { ring.getJSONArray(it).let { p -> p.getDouble(0) to p.getDouble(1) } }
        if (rings.length() == 0) 0.0 else
            (area(points(rings.getJSONArray(0))) - (1 until rings.length()).sumOf { area(points(rings.getJSONArray(it))) }).coerceAtLeast(0.0)
    }
}
