package id.web.ptijs.simlahan

import org.json.JSONArray
import org.json.JSONObject

object NativePayload {
    fun visible(field: JSONObject, values: Map<String, String>): Boolean {
        val rule = field.optJSONObject("visible_when") ?: return true
        return (rule.optJSONArray("values") ?: JSONArray()).let { allowed -> (0 until allowed.length()).any { allowed.optString(it) == values[rule.getString("field")] } }
    }
    private fun normalizeLocation(value: Any?): Any? {
        if (value is JSONArray) return JSONArray((0 until value.length()).map { normalizeLocation(value.opt(it)) })
        if (value !is JSONObject) return value
        val copy = value.copyObject()
        val location = copy.opt("_location")
        val geometry = if (location is JSONObject) location else if (location is String) try { JSONObject(location) } catch (_: Exception) { null } else null
        geometry?.optJSONArray("coordinates")?.let { coords -> if (coords.length() >= 2) { copy.put("lng", coords.opt(0)); copy.put("lat", coords.opt(1)) } }
        copy.remove("_location")
        copy.keys().asSequence().toList().forEach { key -> copy.put(key, normalizeLocation(copy.opt(key))) }
        return copy
    }
    private fun bounds(raw: String): JSONArray {
        val geo = try { JSONObject(raw) } catch (_: Exception) { return JSONArray() }
        val pairs = mutableListOf<Pair<Double, Double>>()
        fun scan(value: JSONArray, depth: Int) {
            if (depth > 8) return
            if (value.length() >= 2 && value.opt(0) is Number && value.opt(1) is Number) pairs.add(value.getDouble(0) to value.getDouble(1))
            else for (index in 0 until value.length()) value.optJSONArray(index)?.let { scan(it, depth + 1) }
        }
        geo.optJSONArray("coordinates")?.let { scan(it, 0) }
        // operasi.satellite.parse_bbox accepts south, west, north, east.
        return if (pairs.isEmpty()) JSONArray() else JSONArray(listOf(pairs.minOf { it.second }, pairs.minOf { it.first }, pairs.maxOf { it.second }, pairs.maxOf { it.first }))
    }
    fun build(fields: List<JSONObject>, values: Map<String, String>, normalizeGeometry: Boolean = true): JSONObject {
        val json = JSONObject()
        for (field in fields.filter { visible(it, values) }) {
            val name = field.getString("name"); val raw = values[name].orEmpty()
            when {
                field.text("type") == "file" -> Unit
                field.text("encoding") == "bbox" -> json.put(name, bounds(raw))
                field.text("encoding") == "csv" -> {
                    val array = try { JSONArray(raw) } catch (_: Exception) { JSONArray() }
                    json.put(name, (0 until array.length()).joinToString(",") { array.optString(it) })
                }
                field.text("encoding") == "stance_map" -> {
                    val array = try { JSONArray(raw) } catch (_: Exception) { JSONArray() }
                    val mapped = JSONObject()
                    array.objects().forEach { row -> if (row.text("warga").isNotBlank() && row.text("sikap").isNotBlank()) mapped.put(row.text("warga"), row.text("sikap")) }
                    json.put(name, mapped.toString())
                }
                field.text("encoding") == "json" -> json.put(name, normalizeLocation(try { JSONArray(raw) } catch (_: Exception) { JSONArray() }).toString())
                field.text("type") == "boolean" -> json.put(name, raw.equals("true", true) || raw == "on")
                field.text("type") == "multiple" -> json.put(name, try { JSONArray(raw) } catch (_: Exception) { JSONArray() })
                field.text("type") == "number" -> json.put(name, if (raw.contains(',') && !raw.contains('.')) raw.replace(',', '.') else raw)
                else -> json.put(name, raw)
            }
        }
        return if (normalizeGeometry) normalizeLocation(json) as JSONObject else json
    }
}
