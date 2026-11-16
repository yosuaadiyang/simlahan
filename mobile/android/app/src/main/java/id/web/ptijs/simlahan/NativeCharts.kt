package id.web.ptijs.simlahan

import androidx.compose.foundation.Canvas
import androidx.compose.foundation.gestures.detectTapGestures
import androidx.compose.foundation.layout.*
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Modifier
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.Path
import androidx.compose.ui.input.pointer.pointerInput
import androidx.compose.ui.unit.dp
import org.json.JSONObject
import kotlin.math.roundToInt

@Composable fun NativeCharts(data: JSONObject) {
    for(chart in NativeChartData.charts(data)) NativeChartView(chart)
}
@Composable fun NativeChartView(chart: NativeChart) {
    val labels=chart.points.map { it.label }.distinct()
    var selected by remember(chart) { mutableIntStateOf(0) }
    val top=if(chart.percent) 100.0 else maxOf(1.0,chart.points.maxOf { it.value })
    val colors=listOf(Color(0xFF168349),Color(0xFF1468C2),Color(0xFFCD3131))
    ElevatedCard(Modifier.fillMaxWidth()) { Column(Modifier.padding(16.dp),verticalArrangement=Arrangement.spacedBy(8.dp)) {
        Text(chart.title,style=MaterialTheme.typography.titleMedium)
        Text("0–${"%.1f".format(top)} ${chart.unit}",style=MaterialTheme.typography.labelSmall)
        Canvas(Modifier.fillMaxWidth().height(170.dp).pointerInput(labels) { detectTapGestures { point -> selected=((point.x/size.width)*(labels.size-1)).roundToInt().coerceIn(labels.indices) } }) {
            val left=8f; val width=size.width-16f; val height=size.height-12f
            repeat(5) { i -> val y=height*i/4f; drawLine(Color.Gray.copy(alpha=.2f),Offset(left,y),Offset(left+width,y)) }
            fun x(label: String)=left + labels.indexOf(label).toFloat()/maxOf(1,labels.size-1)*width
            fun y(value: Double)=height-(value/top*height).toFloat()
            chart.points.map { it.series }.distinct().forEachIndexed { index,series ->
                val points=chart.points.filter { it.series==series }
                val path=Path(); points.forEachIndexed { i,p -> if(i==0) path.moveTo(x(p.label),y(p.value)) else path.lineTo(x(p.label),y(p.value)) }
                if(chart.bars) points.forEach { p -> drawLine(colors[index%colors.size],Offset(x(p.label),height),Offset(x(p.label),y(p.value)),strokeWidth=minOf(14f,width/maxOf(1,labels.size)*.6f)) }
                else {
                    drawPath(path,colors[index%colors.size],style=androidx.compose.ui.graphics.drawscope.Stroke(width=3f))
                    points.forEach { p -> drawCircle(colors[index%colors.size],if(p.label==labels[selected]) 6f else 3f,Offset(x(p.label),y(p.value))) }
                }
            }
        }
        Row(Modifier.fillMaxWidth(),horizontalArrangement=Arrangement.SpaceBetween) { Text(labels.first(),style=MaterialTheme.typography.labelSmall); Text(labels.last(),style=MaterialTheme.typography.labelSmall) }
        if(labels.size>1) Slider(selected.toFloat(),{selected=it.roundToInt()},valueRange=0f..labels.lastIndex.toFloat(),steps=maxOf(0,labels.size-2))
        Text(labels[selected],style=MaterialTheme.typography.labelLarge)
        chart.points.filter { it.label==labels[selected] }.forEach { p -> Text("${p.series}: ${"%.1f".format(p.value)} ${chart.unit}",style=MaterialTheme.typography.bodySmall) }
    } }
}
