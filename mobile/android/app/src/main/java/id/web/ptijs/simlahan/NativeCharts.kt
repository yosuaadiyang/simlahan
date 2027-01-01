package id.web.ptijs.simlahan

import androidx.compose.foundation.Canvas
import androidx.compose.foundation.gestures.detectHorizontalDragGestures
import androidx.compose.foundation.gestures.detectTapGestures
import androidx.compose.foundation.layout.*
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Modifier
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.Path
import androidx.compose.ui.input.pointer.pointerInput
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import org.json.JSONObject
import kotlin.math.roundToInt

/** Angka desimal selalu berformat Indonesia (1.234,5), apa pun bahasa perangkat; sama dengan iOS slDecimal. */
val SlLocaleId: java.util.Locale = java.util.Locale.forLanguageTag("id-ID")
fun slDecimal(value: Double): String = "%,.1f".format(SlLocaleId, value).removeSuffix(",0")

data class NativeChartPoint(val label: String, val series: String, val value: Double)
data class NativeChart(val title: String, val unit: String, val points: List<NativeChartPoint>, val full: Double? = null, val bars: Boolean = false) {
    companion object {
        /** Blok "chart" dari server; `full` = nilai penuh sumbu (100 untuk persen), `line` = garis, selain itu batang. */
        fun from(block: JSONObject) = NativeChart(block.text("title"), block.text("unit"),
            block.items("points").mapNotNull { point -> (point.opt("value") as? Number)?.toDouble()?.takeIf { it.isFinite() }?.let { NativeChartPoint(point.text("label"), point.text("series"), it) } },
            (block.opt("full") as? Number)?.toDouble(), bars = !block.optBoolean("line"))
    }
}
/** Label sumbu X: tanggal ISO menjadi dd-mm-yyyy; sama dengan iOS chartLabel. */
fun chartLabel(raw: String): String = summaryValue(raw)

/**
 * Grafik digambar sendiri dengan ukuran yang sama persis dengan iOS NativeChartView:
 * tinggi 170, 5 garis bantu, satu titik di tengah, label tanggal sekali bila hanya satu tanggal.
 */
@Composable fun NativeChartView(chart: NativeChart) {
    val labels=chart.points.map { it.label }.distinct()
    // Terbuka pada nilai terbaru; ketuk atau geser untuk melihat waktu lain.
    var selected by remember(chart) { mutableIntStateOf(labels.lastIndex) }
    val top=chart.full ?: maxOf(1.0,chart.points.maxOf { it.value })
    val colors=listOf(SlColor.success600,SlColor.primary,SlColor.danger600)
    val series=chart.points.map { it.series }.distinct()
    SlCard(Modifier.fillMaxWidth()) { Column(verticalArrangement=Arrangement.spacedBy(8.dp)) {
        Text(chart.title,style=SlTypography.titleMedium,color=SlColor.gray950)
        Text("0–${slDecimal(top)} ${chart.unit}",style=SlTypography.labelSmall,color=SlColor.textMuted)
        Canvas(Modifier.fillMaxWidth().height(170.dp).pointerInput(labels) { detectTapGestures { point -> selected=chartIndexAt(point.x,size.width.toFloat(),8.dp.toPx(),labels.size) } }
            .pointerInput(labels) { detectHorizontalDragGestures { change, _ -> change.consume(); selected=chartIndexAt(change.position.x,size.width.toFloat(),8.dp.toPx(),labels.size) } }) {
            val inset=8.dp.toPx(); val width=size.width-2*inset; val height=size.height-12.dp.toPx()
            repeat(5) { i -> val y=6.dp.toPx()+(height-6.dp.toPx())*i/4f; drawLine(SlColor.gray200,Offset(inset,y),Offset(inset+width,y),strokeWidth=1.dp.toPx()) }
            fun x(label: String)=chartX(labels.indexOf(label),labels.size,inset,width)
            fun y(value: Double)=6.dp.toPx()+(height-6.dp.toPx())*(1f-(value/top).toFloat().coerceIn(0f,1f))
            series.forEachIndexed { index,name ->
                val color=colors[index%colors.size]
                val points=chart.points.filter { it.series==name }
                if(chart.bars) points.forEach { p -> drawLine(color,Offset(x(p.label),y(0.0)),Offset(x(p.label),y(p.value)),strokeWidth=minOf(14.dp.toPx(),width/maxOf(1,labels.size)*.6f)) }
                else {
                    val path=Path(); points.forEachIndexed { i,p -> if(i==0) path.moveTo(x(p.label),y(p.value)) else path.lineTo(x(p.label),y(p.value)) }
                    drawPath(path,color,style=androidx.compose.ui.graphics.drawscope.Stroke(width=2.5.dp.toPx(),cap=androidx.compose.ui.graphics.StrokeCap.Round,join=androidx.compose.ui.graphics.StrokeJoin.Round))
                    points.forEach { p -> drawCircle(color,(if(p.label==labels[selected]) 5 else 3).dp.toPx(),Offset(x(p.label),y(p.value))) }
                }
            }
        }
        if(labels.size==1) Text(chartLabel(labels.first()),style=SlTypography.labelSmall,color=SlColor.textMuted,textAlign=TextAlign.Center,modifier=Modifier.fillMaxWidth())
        else Row(Modifier.fillMaxWidth(),horizontalArrangement=Arrangement.SpaceBetween) { Text(chartLabel(labels.first()),style=SlTypography.labelSmall,color=SlColor.textMuted); Text(chartLabel(labels.last()),style=SlTypography.labelSmall,color=SlColor.textMuted) }
        if(labels.size>1) Slider(selected.toFloat(),{selected=it.roundToInt()},valueRange=0f..labels.lastIndex.toFloat(),steps=maxOf(0,labels.size-2),colors=SliderDefaults.colors(thumbColor=SlColor.primaryFill,activeTrackColor=SlColor.primary,inactiveTrackColor=SlColor.gray200,activeTickColor=Color.White.copy(alpha=.6f),inactiveTickColor=SlColor.gray400))
        Text(chartLabel(labels[selected]),style=SlTypography.labelLarge,color=SlColor.gray950)
        chart.points.filter { it.label==labels[selected] }.forEach { p -> Row(verticalAlignment=androidx.compose.ui.Alignment.CenterVertically) {
            Canvas(Modifier.size(10.dp)) { drawCircle(colors[series.indexOf(p.series).coerceAtLeast(0)%colors.size]) }
            Text("${p.series}: ${slDecimal(p.value)} ${chart.unit}",style=SlTypography.bodySmall,color=SlColor.text,modifier=Modifier.padding(start=6.dp))
        } }
    } }
}

/** Posisi X titik ke-[index] dari [count]; satu titik berada di tengah. Sama dengan iOS chartX. */
fun chartX(index: Int, count: Int, inset: Float, width: Float): Float =
    if(count<=1) inset+width/2f else inset+index.toFloat()/(count-1)*width

/** Indeks tanggal terdekat dari ketukan di [x]. Sama dengan iOS chartIndex. */
fun chartIndexAt(x: Float, total: Float, inset: Float, count: Int): Int =
    if(count<=1) 0 else (((x-inset)/maxOf(1f,total-2*inset))*(count-1)).roundToInt().coerceIn(0,count-1)
