package id.web.ptijs.simlahan

import org.json.JSONObject
import org.junit.Assert.*
import org.junit.Test

class NativeChartDataTest {
    @Test fun onlyNumericMeasuredPointsArePlotted() {
        val chart = NativeChart.from(JSONObject("""{"type":"chart","title":"Tren dukungan","unit":"%","line":true,"full":100,"points":[
            {"label":"2030-01-01","series":"Mendukung","value":20.5},{"label":"2030-01-01","series":"Netral","value":30},
            {"label":"2030-01-08","series":"Mendukung","value":null},{"label":"2030-01-08","series":"Netral","value":"kosong"}]}"""))
        assertEquals(listOf(20.5, 30.0), chart.points.map { it.value })
        assertEquals(100.0, chart.full!!, 0.0); assertFalse(chart.bars)
    }
    @Test fun countsUseBarsWithoutAFixedMaximum() {
        val chart = NativeChart.from(JSONObject("""{"type":"chart","title":"Kegiatan","unit":"","points":[{"label":"Minggu 1","series":"","value":12}]}"""))
        assertNull(chart.full); assertTrue(chart.bars)
    }
}
