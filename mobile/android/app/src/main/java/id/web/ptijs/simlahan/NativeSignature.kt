package id.web.ptijs.simlahan

import android.graphics.Bitmap
import android.graphics.Canvas as AndroidCanvas
import android.graphics.Paint
import android.graphics.Path as AndroidPath
import android.util.Base64
import androidx.compose.foundation.Canvas
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.gestures.detectDragGestures
import androidx.compose.foundation.layout.*
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.Path
import androidx.compose.ui.graphics.StrokeCap
import androidx.compose.ui.graphics.StrokeJoin
import androidx.compose.ui.graphics.drawscope.Stroke
import androidx.compose.ui.input.pointer.pointerInput
import androidx.compose.ui.layout.onSizeChanged
import androidx.compose.ui.unit.IntSize
import androidx.compose.ui.unit.dp
import java.io.ByteArrayOutputStream

@Composable fun SignatureField(label: String, value: String, enabled: Boolean, change: (String) -> Unit) {
    var open by remember { mutableStateOf(false) }
    SlOutlineButton(onClick = { open = true }, enabled = enabled, modifier = Modifier.fillMaxWidth(), icon = "pen") { Text(if (value.isBlank()) "$label — gambar di sini" else "$label sudah diisi — gambar ulang") }
    if (open) {
        val strokes = remember { mutableStateListOf<List<Offset>>() }
        var size by remember { mutableStateOf(IntSize(600,200)) }
        SlDialog(onDismissRequest = { open = false }, title = "Gambar tanda tangan", icon = "pen", text = {
            Column {
                Text("Gambar dengan jari pada kotak di bawah.")
                Spacer(Modifier.height(10.dp))
                Canvas(Modifier.fillMaxWidth().aspectRatio(3f).clip(RoundedCornerShape(6.dp)).background(Color.White).border(1.dp, SlColor.borderStrong, RoundedCornerShape(6.dp)).onSizeChanged { size = it }.pointerInput(Unit) {
                    detectDragGestures(onDragStart = { strokes.add(listOf(it)) }, onDrag = { event, _ -> event.consume(); if (strokes.isNotEmpty()) strokes[strokes.lastIndex] = strokes.last() + event.position })
                }) { strokes.forEach { points -> if (points.size>1) { val path = Path().apply { moveTo(points[0].x,points[0].y); points.drop(1).forEach { lineTo(it.x,it.y) } }; drawPath(path,SlColor.gray950,style=Stroke(3f, cap = StrokeCap.Round, join = StrokeJoin.Round)) } } }
                SlTextButton(onClick = { strokes.clear() }, icon = "refresh") { Text("Bersihkan") }
            }
        }, confirmButton = { SlButton(onClick = {
            val bitmap = Bitmap.createBitmap(600,200,Bitmap.Config.ARGB_8888)
            val canvas = AndroidCanvas(bitmap)
            canvas.scale(600f/size.width.coerceAtLeast(1),200f/size.height.coerceAtLeast(1))
            val ink = Paint(Paint.ANTI_ALIAS_FLAG).apply { color=android.graphics.Color.BLACK;style=Paint.Style.STROKE;strokeWidth=3f;strokeCap=Paint.Cap.ROUND;strokeJoin=Paint.Join.ROUND }
            strokes.forEach { points -> if(points.size>1) { val path=AndroidPath().apply{moveTo(points[0].x,points[0].y);points.drop(1).forEach{lineTo(it.x,it.y)}};canvas.drawPath(path,ink) } }
            val bytes=ByteArrayOutputStream().also{bitmap.compress(Bitmap.CompressFormat.PNG,100,it)}.toByteArray()
            bitmap.recycle();change("data:image/png;base64,"+Base64.encodeToString(bytes,Base64.NO_WRAP));open=false
        }, enabled=strokes.any{it.size>1}) { Text("Gunakan tanda tangan") } }, dismissButton={SlTextButton(onClick={open=false}){Text("Batal")}})
    }
}
