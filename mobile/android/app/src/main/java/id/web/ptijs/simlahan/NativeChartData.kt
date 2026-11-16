package id.web.ptijs.simlahan

import org.json.JSONObject

data class NativeChartPoint(val label: String, val series: String, val value: Double)
data class NativeChart(val title: String, val unit: String, val points: List<NativeChartPoint>, val percent: Boolean = false, val bars: Boolean = false)
object NativeChartData {
    fun charts(data: JSONObject): List<NativeChart> {
        val charts=mutableListOf<NativeChart>()
        fun add(title: String,unit: String,rows: List<JSONObject>,keys: List<Pair<String,String>>,label: String="date",percent: Boolean=false) {
            val points=rows.flatMap { row -> keys.mapNotNull { (key,name) ->
                val number=row.opt(key) as? Number
                number?.toDouble()?.takeIf { it.isFinite() }?.let { NativeChartPoint(row.text(label),name,it) }
            } }
            if(points.isNotEmpty()) charts.add(NativeChart(title,unit,points,percent,bars=title!="Tren dukungan"))
        }
        add("Tren dukungan","%",data.items("trend"),listOf("pro_pct" to "Mendukung","neutral_pct" to "Netral","contra_pct" to "Menolak"),percent=true)
        val detail=data.optJSONObject("detail") ?: JSONObject()
        val daily=detail.items("daily"); val rows=if(daily.size<=62) daily else detail.items("weekly")
        val label=if(daily.size<=62) "date" else "week"
        add("Kegiatan", "kegiatan",rows,listOf("activities" to "Kegiatan"),label)
        add("Poin usaha", "poin",rows,listOf("points" to "Poin"),label)
        add("Profil kinerja", "%",detail.items("radar"),listOf("value" to "Nilai"),"label",true)
        return charts
    }
}
