package id.web.ptijs.simlahan

import org.json.JSONArray
import org.junit.Assert.*
import org.junit.Test

class NativeGeoTest {
    @Test fun aRouteDoesNotGainAnExtraReturnLeg() {
        val points = listOf(104.15 to 0.87, 104.151 to 0.87, 104.151 to 0.871)
        assertEquals(3, NativeGeo.sequence(points, close = false).length())
        assertEquals(4, NativeGeo.sequence(points, close = true).length())
    }
    private fun parts() = JSONArray("""[[[[0,0],[1,0],[1,1],[0,0]],[[0.3,0.1],[0.4,0.1],[0.35,0.2],[0.3,0.1]]],[[[3,3],[4,3],[4,4],[3,3]]]]""").let { all -> (0 until all.length()).map { all.getJSONArray(it) } }
    @Test fun changingAnExteriorPreservesHolesOtherPartsAndOriginalDraft() {
        val original = parts(); val snapshot = original.map { it.toString() }
        val exterior = JSONArray("[[0,0],[2,0],[2,2],[0,0]]")
        val changed = NativeGeo.replaceRing(original, 0, 0, exterior)
        assertEquals(original[0].getJSONArray(1).toString(), changed[0].getJSONArray(1).toString())
        assertEquals(snapshot[1], changed[1].toString())
        assertEquals(snapshot, original.map { it.toString() })
        val hole = JSONArray("[[0.6,0.1],[0.7,0.1],[0.65,0.2],[0.6,0.1]]")
        val added = NativeGeo.replaceRing(changed, 0, 2, hole)
        assertEquals(3, added[0].length())
        assertEquals(exterior.toString(), added[0].getJSONArray(0).toString())
        assertEquals(2, changed[0].length())
    }
    @Test fun distanceUsesLongitudeLatitudeAndAreaExcludesHoles() {
        assertEquals(111.18, NativeGeo.distance(listOf(104.15 to 0.87, 104.151 to 0.87)), 1.0)
        val original = parts().take(1)
        val withoutHole = listOf(JSONArray().put(original[0].getJSONArray(0)))
        assertTrue(NativeGeo.polygonArea(original) < NativeGeo.polygonArea(withoutHole))
        assertTrue(NativeGeo.polygonArea(original) > 0)
    }
}
