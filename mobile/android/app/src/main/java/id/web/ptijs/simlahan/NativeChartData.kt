package id.web.ptijs.simlahan

import org.json.JSONObject

/** Angka desimal selalu berformat Indonesia (1.234,5), apa pun bahasa perangkat; sama dengan iOS slDecimal. */
val SlLocaleId: java.util.Locale = java.util.Locale.forLanguageTag("id-ID")
fun slDecimal(value: Double): String = "%,.1f".format(SlLocaleId, value).removeSuffix(",0")

data class NativeChartPoint(val label: String, val series: String, val value: Double, val color: String = "")
data class NativeChart(val title: String, val unit: String, val points: List<NativeChartPoint>, val full: Double? = null, val bars: Boolean = false) {
    companion object {
        /** Blok "chart" dari server; `full` = nilai penuh sumbu (100 untuk persen), `line` = garis, selain itu batang. */
        fun from(block: JSONObject) = NativeChart(block.text("title"), block.text("unit"),
            block.items("points").mapNotNull { point -> (point.opt("value") as? Number)?.toDouble()?.takeIf { it.isFinite() }?.let { NativeChartPoint(point.text("label"), point.text("series"), it, point.text("color")) } },
            (block.opt("full") as? Number)?.toDouble(), bars = !block.optBoolean("line"))
    }
}
