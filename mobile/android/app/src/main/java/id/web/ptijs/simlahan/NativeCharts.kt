package id.web.ptijs.simlahan

import androidx.compose.foundation.Canvas
import androidx.compose.foundation.gestures.detectHorizontalDragGestures
import androidx.compose.foundation.gestures.detectTapGestures
import androidx.compose.foundation.layout.*
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.geometry.CornerRadius
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.geometry.Size
import androidx.compose.ui.graphics.Path
import androidx.compose.ui.graphics.PathEffect
import androidx.compose.ui.graphics.StrokeCap
import androidx.compose.ui.graphics.StrokeJoin
import androidx.compose.ui.graphics.drawscope.Stroke
import androidx.compose.ui.hapticfeedback.HapticFeedbackType
import androidx.compose.ui.input.pointer.pointerInput
import androidx.compose.ui.platform.LocalHapticFeedback
import androidx.compose.ui.semantics.*
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import kotlin.math.roundToInt

/** Label sumbu X: tanggal ISO menjadi dd-mm-yyyy; sama dengan iOS chartLabel. */
fun chartLabel(raw: String): String = summaryValue(raw)

/**
 * Grafik digambar sendiri dengan ukuran yang sama persis dengan iOS NativeChartView:
 * tinggi 170, 5 garis bantu, satu titik di tengah, label tanggal sekali bila hanya satu tanggal.
 * Terbuka pada nilai terbaru; ketuk atau geser mendatar untuk membaca waktu lain.
 */
@Composable fun NativeChartView(chart: NativeChart) {
    val labels = chart.points.map { it.label }.distinct()
    val series = chart.points.map { it.series }.distinct()
    var selected by remember(chart) { mutableIntStateOf(labels.lastIndex) }
    val haptics = LocalHapticFeedback.current
    fun choose(index: Int) { if (index in labels.indices && index != selected) { selected = index; haptics.performHapticFeedback(HapticFeedbackType.SegmentTick) } }
    val top = chart.full ?: maxOf(1.0, chart.points.maxOf { it.value })
    // Warna seri dari server, sama dengan batang dan peta; tanpa itu biru merek.
    val colors = series.map { name -> parseColor(chart.points.first { it.series == name }.color) ?: SlColor.primary }
    val shown = chart.points.filter { it.label == labels[selected] }
    val guide = MaterialTheme.colorScheme.onSurfaceVariant
    fun text(point: NativeChartPoint) = listOf(point.series, slDecimal(point.value) + when (chart.unit) { "" -> ""; "%" -> "%"; else -> " " + chart.unit }).filter { it.isNotBlank() }.joinToString(" ")
    SlCard(Modifier.fillMaxWidth()) { Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
        if (chart.title.isNotBlank()) Text(chart.title, style = SlTypography.titleMedium, color = SlColor.text)
        FlowRow(horizontalArrangement = Arrangement.spacedBy(12.dp), verticalArrangement = Arrangement.spacedBy(4.dp), itemVerticalAlignment = Alignment.CenterVertically) {
            Text(chartLabel(labels[selected]), style = SlTypography.labelLarge, color = SlColor.text)
            shown.forEach { point -> Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                Canvas(Modifier.size(8.dp)) { drawCircle(colors[series.indexOf(point.series)]) }
                Text(text(point), style = SlTypography.bodyMedium, color = SlColor.textMuted)
            } }
        }
        Canvas(Modifier.fillMaxWidth().height(170.dp)
            .semantics {
                contentDescription = chart.title.ifBlank { "Grafik" }
                stateDescription = chartLabel(labels[selected]) + ": " + shown.joinToString { text(it) }
                progressBarRangeInfo = ProgressBarRangeInfo(selected.toFloat(), 0f..maxOf(0, labels.lastIndex).toFloat(), maxOf(0, labels.size - 2))
                setProgress { choose(it.roundToInt()); true }
            }
            .pointerInput(chart) { detectTapGestures { choose(chartIndexAt(it.x, size.width.toFloat(), 8.dp.toPx(), labels.size)) } }
            .pointerInput(chart) { detectHorizontalDragGestures { change, _ -> change.consume(); choose(chartIndexAt(change.position.x, size.width.toFloat(), 8.dp.toPx(), labels.size)) } }) {
            val inset = 8.dp.toPx(); val width = size.width - 2 * inset; val height = size.height - 12.dp.toPx(); val pad = 6.dp.toPx()
            repeat(5) { i -> val y = pad + (height - pad) * i / 4f; drawLine(SlColor.gray200, Offset(inset, y), Offset(inset + width, y), strokeWidth = 1.dp.toPx()) }
            fun x(label: String) = chartX(labels.indexOf(label), labels.size, inset, width)
            fun y(value: Double) = pad + (height - pad) * (1f - (value / top).toFloat().coerceIn(0f, 1f))
            if (!chart.bars) x(labels[selected]).let { drawLine(guide.copy(alpha = .5f), Offset(it, pad), Offset(it, height), strokeWidth = 1.dp.toPx(), pathEffect = PathEffect.dashPathEffect(floatArrayOf(3.dp.toPx(), 3.dp.toPx()))) }
            series.forEachIndexed { index, name ->
                val color = colors[index]
                val points = chart.points.filter { it.series == name }
                if (chart.bars) {
                    val bar = minOf(18.dp.toPx(), width / maxOf(1, labels.size) * .6f)
                    points.forEach { p ->
                        val high = minOf(y(p.value), y(0.0) - 1)
                        drawRoundRect(color.copy(alpha = if (p.label == labels[selected]) 1f else .45f), Offset(x(p.label) - bar / 2, high), Size(bar, y(0.0) - high), CornerRadius(minOf(4.dp.toPx(), bar / 2)))
                    }
                } else {
                    val path = Path(); points.forEachIndexed { i, p -> if (i == 0) path.moveTo(x(p.label), y(p.value)) else path.lineTo(x(p.label), y(p.value)) }
                    drawPath(path, color, style = Stroke(width = 2.5.dp.toPx(), cap = StrokeCap.Round, join = StrokeJoin.Round))
                    points.forEach { p -> drawCircle(color, (if (p.label == labels[selected]) 5 else 3).dp.toPx(), Offset(x(p.label), y(p.value))) }
                }
            }
        }
        if (labels.size == 1) Text(chartLabel(labels.first()), style = SlTypography.labelSmall, color = SlColor.textMuted, textAlign = TextAlign.Center, modifier = Modifier.fillMaxWidth())
        else Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween) { listOf(labels.first(), labels.last()).forEach { Text(chartLabel(it), style = SlTypography.labelSmall, color = SlColor.textMuted) } }
    } }
}

/** Posisi X titik ke-[index] dari [count]; satu titik berada di tengah. Sama dengan iOS chartX. */
fun chartX(index: Int, count: Int, inset: Float, width: Float): Float =
    if(count<=1) inset+width/2f else inset+index.toFloat()/(count-1)*width

/** Indeks tanggal terdekat dari ketukan di [x]. Sama dengan iOS chartIndex. */
fun chartIndexAt(x: Float, total: Float, inset: Float, count: Int): Int =
    if(count<=1) 0 else (((x-inset)/maxOf(1f,total-2*inset))*(count-1)).roundToInt().coerceIn(0,count-1)
