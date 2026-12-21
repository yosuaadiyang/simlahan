package id.web.ptijs.simlahan

import android.content.Context
import android.graphics.Bitmap
import android.graphics.BitmapFactory
import android.opengl.GLES20
import android.opengl.GLSurfaceView
import android.opengl.GLUtils
import android.view.MotionEvent
import android.view.ScaleGestureDetector
import androidx.compose.foundation.layout.*
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.outlined.RotateLeft
import androidx.compose.material.icons.automirrored.outlined.RotateRight
import androidx.compose.material.icons.outlined.CenterFocusStrong
import androidx.compose.material.icons.outlined.ZoomIn
import androidx.compose.material.icons.outlined.ZoomOut
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clipToBounds
import androidx.compose.ui.unit.dp
import androidx.compose.ui.viewinterop.AndroidView
import androidx.compose.ui.window.Dialog
import androidx.compose.ui.window.DialogProperties
import androidx.lifecycle.Lifecycle
import androidx.lifecycle.LifecycleEventObserver
import androidx.lifecycle.compose.LocalLifecycleOwner
import java.io.File
import java.nio.ByteBuffer
import java.nio.ByteOrder
import javax.microedition.khronos.egl.EGLConfig
import javax.microedition.khronos.opengles.GL10
import kotlin.math.tan

/** Decode a bounded texture before allocating the image's full pixel buffer. */
internal fun panoramaBitmap(file: File, maximum: Int): Bitmap {
    require(maximum > 0)
    val bounds = BitmapFactory.Options().apply { inJustDecodeBounds = true }
    BitmapFactory.decodeFile(file.path, bounds)
    require(bounds.outWidth > 0 && bounds.outHeight > 0) { "Berkas foto tidak dapat dibaca." }
    var sample = 1
    while ((bounds.outWidth.toLong() + sample - 1) / sample > maximum ||
        (bounds.outHeight.toLong() + sample - 1) / sample > maximum) sample *= 2
    return requireNotNull(BitmapFactory.decodeFile(file.path, BitmapFactory.Options().apply { inSampleSize = sample })) {
        "Foto belum dapat dibuka. Unduh ulang berkas."
    }
}

private class PanoramaRenderer(private val file: File, private val failure: (String) -> Unit) : GLSurfaceView.Renderer {
    @Volatile var yaw = 0f
    @Volatile var pitch = 0f
    @Volatile var fov = 65f
    private var aspect = 1f
    private var program = 0
    private var texture = 0
    private val vertices = ByteBuffer.allocateDirect(32).order(ByteOrder.nativeOrder()).asFloatBuffer()
        .apply { put(floatArrayOf(-1f, -1f, 1f, -1f, -1f, 1f, 1f, 1f)); position(0) }
    private fun shader(kind: Int, source: String): Int {
        val id = GLES20.glCreateShader(kind)
        GLES20.glShaderSource(id, source); GLES20.glCompileShader(id)
        val status = IntArray(1); GLES20.glGetShaderiv(id, GLES20.GL_COMPILE_STATUS, status, 0)
        check(status[0] != 0) { GLES20.glGetShaderInfoLog(id) }
        return id
    }
    override fun onSurfaceCreated(gl: GL10?, config: EGLConfig?) {
        program = 0
        try {
            val vertex = shader(GLES20.GL_VERTEX_SHADER, """
                attribute vec2 position; varying mediump vec2 point;
                void main() { point = position; gl_Position = vec4(position, 0.0, 1.0); }
            """.trimIndent())
            val fragment = shader(GLES20.GL_FRAGMENT_SHADER, """
                #ifdef GL_FRAGMENT_PRECISION_HIGH
                precision highp float;
                #else
                precision mediump float;
                #endif
                varying mediump vec2 point;
                uniform sampler2D image;
                uniform vec4 camera;
                void main() {
                    vec3 ray = normalize(vec3(point.x * camera.w * camera.z, point.y * camera.z, -1.0));
                    float cp = cos(camera.y), sp = sin(camera.y);
                    vec3 p = vec3(ray.x, cp * ray.y - sp * ray.z, sp * ray.y + cp * ray.z);
                    float cy = cos(camera.x), sy = sin(camera.x);
                    vec3 d = vec3(cy * p.x - sy * p.z, p.y, sy * p.x + cy * p.z);
                    vec2 uv = vec2(atan(d.x, -d.z) / 6.28318530718 + 0.5, acos(clamp(d.y, -1.0, 1.0)) / 3.14159265359);
                    gl_FragColor = texture2D(image, uv);
                }
            """.trimIndent())
            val linked = GLES20.glCreateProgram()
            GLES20.glAttachShader(linked, vertex); GLES20.glAttachShader(linked, fragment); GLES20.glLinkProgram(linked)
            GLES20.glDeleteShader(vertex); GLES20.glDeleteShader(fragment)
            val status = IntArray(1); GLES20.glGetProgramiv(linked, GLES20.GL_LINK_STATUS, status, 0)
            check(status[0] != 0) { GLES20.glGetProgramInfoLog(linked) }
            val maximum = IntArray(1); GLES20.glGetIntegerv(GLES20.GL_MAX_TEXTURE_SIZE, maximum, 0)
            val bitmap = panoramaBitmap(file, minOf(4096, maximum[0]))
            try {
                val ids = IntArray(1); GLES20.glGenTextures(1, ids, 0); texture = ids[0]
                GLES20.glBindTexture(GLES20.GL_TEXTURE_2D, texture)
                GLES20.glTexParameteri(GLES20.GL_TEXTURE_2D, GLES20.GL_TEXTURE_MIN_FILTER, GLES20.GL_LINEAR)
                GLES20.glTexParameteri(GLES20.GL_TEXTURE_2D, GLES20.GL_TEXTURE_MAG_FILTER, GLES20.GL_LINEAR)
                GLES20.glTexParameteri(GLES20.GL_TEXTURE_2D, GLES20.GL_TEXTURE_WRAP_S, GLES20.GL_CLAMP_TO_EDGE)
                GLES20.glTexParameteri(GLES20.GL_TEXTURE_2D, GLES20.GL_TEXTURE_WRAP_T, GLES20.GL_CLAMP_TO_EDGE)
                GLUtils.texImage2D(GLES20.GL_TEXTURE_2D, 0, bitmap, 0)
                check(GLES20.glGetError() == GLES20.GL_NO_ERROR)
            } finally { bitmap.recycle() }
            program = linked
        } catch (_: Exception) { failure("Foto 360° belum dapat ditampilkan. Unduh ulang atau buka berkas aslinya.") }
    }
    override fun onSurfaceChanged(gl: GL10?, width: Int, height: Int) {
        GLES20.glViewport(0, 0, width, height); aspect = width.toFloat() / maxOf(1, height)
    }
    override fun onDrawFrame(gl: GL10?) {
        GLES20.glClearColor(0f, 0f, 0f, 1f); GLES20.glClear(GLES20.GL_COLOR_BUFFER_BIT)
        if (program == 0) return
        GLES20.glUseProgram(program)
        val position = GLES20.glGetAttribLocation(program, "position")
        GLES20.glEnableVertexAttribArray(position)
        GLES20.glVertexAttribPointer(position, 2, GLES20.GL_FLOAT, false, 0, vertices)
        GLES20.glUniform4f(GLES20.glGetUniformLocation(program, "camera"),
            Math.toRadians(yaw.toDouble()).toFloat(), Math.toRadians(pitch.toDouble()).toFloat(),
            tan(Math.toRadians(fov.toDouble() / 2)).toFloat(), aspect)
        GLES20.glActiveTexture(GLES20.GL_TEXTURE0); GLES20.glBindTexture(GLES20.GL_TEXTURE_2D, texture)
        GLES20.glUniform1i(GLES20.glGetUniformLocation(program, "image"), 0)
        GLES20.glDrawArrays(GLES20.GL_TRIANGLE_STRIP, 0, 4)
    }
}

private class PanoramaSurface(context: Context, file: File, error: (String) -> Unit) : GLSurfaceView(context) {
    private val panorama = PanoramaRenderer(file) { message -> post { error(message) } }
    private var x = 0f
    private var y = 0f
    private var dragging = false
    private val scaling = ScaleGestureDetector(context, object : ScaleGestureDetector.SimpleOnScaleGestureListener() {
        override fun onScale(detector: ScaleGestureDetector): Boolean {
            panorama.fov = (panorama.fov / detector.scaleFactor).coerceIn(25f, 100f); requestRender(); return true
        }
    })
    init { setEGLContextClientVersion(2); setRenderer(panorama); renderMode = RENDERMODE_WHEN_DIRTY }
    fun rotate(angle: Float) { panorama.yaw += angle; requestRender() }
    fun zoom(factor: Float) { panorama.fov = (panorama.fov * factor).coerceIn(25f, 100f); requestRender() }
    fun reset() { panorama.yaw = 0f; panorama.pitch = 0f; panorama.fov = 65f; requestRender() }
    override fun performClick(): Boolean { super.performClick(); return true }
    override fun onTouchEvent(event: MotionEvent): Boolean {
        scaling.onTouchEvent(event)
        when (event.actionMasked) {
            MotionEvent.ACTION_DOWN -> { x = event.x; y = event.y; dragging = true }
            MotionEvent.ACTION_POINTER_DOWN, MotionEvent.ACTION_CANCEL, MotionEvent.ACTION_UP -> dragging = false
            MotionEvent.ACTION_MOVE -> if (dragging && event.pointerCount == 1 && !scaling.isInProgress) {
                panorama.yaw -= (event.x - x) * 0.15f
                panorama.pitch = (panorama.pitch + (event.y - y) * 0.15f).coerceIn(-85f, 85f)
                x = event.x; y = event.y; requestRender()
            }
        }
        if (event.actionMasked == MotionEvent.ACTION_UP) performClick()
        return true
    }
}

@Composable fun NativePanoramaDialog(file: File, title: String, close: () -> Unit, original: () -> Unit) {
    val owner = LocalLifecycleOwner.current
    var surface by remember(file) { mutableStateOf<PanoramaSurface?>(null) }
    var error by remember(file) { mutableStateOf("") }
    Dialog(onDismissRequest = close, properties = DialogProperties(usePlatformDefaultWidth = false, decorFitsSystemWindows = false)) {
        SlFullScreen(title.ifBlank { "Foto 360°" }, "Geser untuk melihat sekeliling. Cubit untuk memperbesar.", close, padded = false, actions = {
            IconButton(onClick = original) { SlIcon("download", "Berkas asli") }
        }) {
            // Peta/permukaan GL bisa menggambar di luar kotaknya; potong agar strip penyangkalan di atasnya tetap terlihat.
            Box(Modifier.weight(1f).fillMaxWidth().clipToBounds()) {
                AndroidView(factory = { context -> PanoramaSurface(context, file) { error = it }.also { surface = it } }, modifier = Modifier.fillMaxSize())
                if (error.isNotBlank()) SlMessage(error, failure = true, modifier = Modifier.align(Alignment.TopCenter).padding(12.dp))
                Surface(Modifier.align(Alignment.BottomCenter).padding(bottom = 20.dp), shape = CircleShape, color = MaterialTheme.colorScheme.surfaceContainer.copy(alpha = .92f), shadowElevation = 6.dp) {
                    Row(Modifier.padding(horizontal = 8.dp, vertical = 4.dp), verticalAlignment = Alignment.CenterVertically) {
                        IconButton(onClick = { surface?.rotate(-20f) }) { Icon(Icons.AutoMirrored.Outlined.RotateLeft, "Putar ke kiri") }
                        IconButton(onClick = { surface?.zoom(1.25f) }) { Icon(Icons.Outlined.ZoomOut, "Perkecil") }
                        IconButton(onClick = { surface?.reset() }) { Icon(Icons.Outlined.CenterFocusStrong, "Atur ulang") }
                        IconButton(onClick = { surface?.zoom(0.8f) }) { Icon(Icons.Outlined.ZoomIn, "Perbesar") }
                        IconButton(onClick = { surface?.rotate(20f) }) { Icon(Icons.AutoMirrored.Outlined.RotateRight, "Putar ke kanan") }
                    }
                }
            }
        }
    }
    DisposableEffect(file, owner) {
        val observer = LifecycleEventObserver { _, event ->
            when (event) {
                Lifecycle.Event.ON_RESUME -> surface?.onResume()
                Lifecycle.Event.ON_PAUSE -> surface?.onPause()
                else -> Unit
            }
        }
        owner.lifecycle.addObserver(observer)
        onDispose { owner.lifecycle.removeObserver(observer); surface?.onPause() }
    }
}
