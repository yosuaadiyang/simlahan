package id.web.ptijs.simlahan

import org.json.JSONObject
import org.junit.Assert.*
import org.junit.Test

class NativeChartDataTest {
    @Test fun onlyNumericMeasuredSeriesArePlotted() {
        val data=JSONObject("""{"trend":[{"date":"2030-01-01","pro_pct":20.5,"neutral_pct":30,"contra_pct":49.5,"total":1000},{"date":"2030-01-08","pro_pct":null,"neutral_pct":"missing","contra_pct":true}]}""")
        val chart=NativeChartData.charts(data).single()
        assertEquals(listOf(20.5,30.0,49.5),chart.points.map { it.value })
        assertTrue(chart.percent); assertEquals(3,chart.points.size)
    }
    @Test fun longPerformancePeriodsUseWeeklyTotals() {
        val daily=org.json.JSONArray(); repeat(63) { daily.put(JSONObject().put("date","day-$it").put("activities",1)) }
        val data=JSONObject().put("detail",JSONObject().put("daily",daily).put("weekly",org.json.JSONArray("""[{"week":"2030-W01","activities":12,"points":17.5}]""")))
        val charts=NativeChartData.charts(data)
        assertEquals(2,charts.size); assertEquals("2030-W01",charts.first().points.single().label)
        assertEquals(17.5,charts.last().points.single().value,0.0)
    }
}
