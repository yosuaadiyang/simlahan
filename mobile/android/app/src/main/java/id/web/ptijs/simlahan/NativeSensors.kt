package id.web.ptijs.simlahan

import android.Manifest
import android.content.Context
import android.content.pm.PackageManager
import android.location.Location
import android.location.LocationListener
import android.location.LocationManager
import android.media.MediaRecorder
import android.os.Build
import android.os.Looper
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.foundation.layout.*
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.unit.dp
import androidx.core.content.ContextCompat
import androidx.lifecycle.Lifecycle
import androidx.lifecycle.LifecycleEventObserver
import androidx.lifecycle.compose.LocalLifecycleOwner
import java.io.File
import java.util.UUID

@Composable fun VoiceRecorderButton(name: String, model: AppModel, enabled: Boolean) {
    val context = LocalContext.current
    val lifecycle = LocalLifecycleOwner.current
    var recorder by remember { mutableStateOf<MediaRecorder?>(null) }
    var output by remember { mutableStateOf<File?>(null) }
    fun stop(save: Boolean) {
        val active = recorder ?: return
        var ok = false
        try { active.stop(); ok = true } catch (_: Exception) { model.error = "Rekaman terlalu singkat. Coba kembali." }
        finally { active.release(); recorder = null }
        if (save && ok) output?.let { model.attachments[name] = it } else output?.delete()
    }
    fun start() {
        val file = File(File(context.cacheDir, "attachments").apply { mkdirs() }, "${UUID.randomUUID()}.m4a")
        val audio = if (Build.VERSION.SDK_INT >= 31) MediaRecorder(context) else @Suppress("DEPRECATION") MediaRecorder()
        try {
            audio.setAudioSource(MediaRecorder.AudioSource.MIC); audio.setOutputFormat(MediaRecorder.OutputFormat.MPEG_4)
            audio.setAudioEncoder(MediaRecorder.AudioEncoder.AAC); audio.setAudioEncodingBitRate(64000); audio.setAudioSamplingRate(44100)
            audio.setOutputFile(file.absolutePath); audio.setMaxDuration(180000); audio.setMaxFileSize(10L*1024*1024)
            audio.setOnInfoListener { _, what, _ -> if (what == MediaRecorder.MEDIA_RECORDER_INFO_MAX_DURATION_REACHED || what == MediaRecorder.MEDIA_RECORDER_INFO_MAX_FILESIZE_REACHED) stop(true) }
            audio.prepare(); audio.start(); output = file; recorder = audio
        } catch (_: Exception) { audio.release(); file.delete(); model.error = "Mikrofon belum dapat dipakai. Periksa izin atau gunakan berkas suara yang sudah ada." }
    }
    val permission = rememberLauncherForActivityResult(ActivityResultContracts.RequestPermission()) { allowed -> if (allowed) start() else model.error = "Izin mikrofon ditolak. Anda tetap dapat memilih berkas suara." }
    OutlinedButton(onClick = { if (recorder != null) stop(true) else permission.launch(Manifest.permission.RECORD_AUDIO) }, enabled = enabled) { Text(if (recorder != null) "Selesai rekam" else "Rekam suara") }
    if (recorder != null) Text("Sedang merekam · maksimal 3 menit", style = MaterialTheme.typography.labelSmall)
    DisposableEffect(lifecycle) {
        val observer = LifecycleEventObserver { _, event -> if (event == Lifecycle.Event.ON_STOP) stop(true) }
        lifecycle.lifecycle.addObserver(observer)
        onDispose { lifecycle.lifecycle.removeObserver(observer); stop(false) }
    }
}

@Composable fun LiveLocationControl(model: AppModel) {
    val context = LocalContext.current
    val lifecycle = LocalLifecycleOwner.current
    val manager = remember { context.getSystemService(Context.LOCATION_SERVICE) as LocationManager }
    var sharing by remember { mutableStateOf(false) }
    var message by remember { mutableStateOf("") }
    var lastSent by remember { mutableLongStateOf(0) }
    val listener = remember { object : LocationListener {
        override fun onLocationChanged(location: Location) {
            if (System.currentTimeMillis()-lastSent < 15000) return
            lastSent = System.currentTimeMillis()
            model.sharePosition(location.latitude, location.longitude, location.accuracy.toDouble())
            message = "Posisi sedang dibagikan."
        }
    } }
    fun stop() { manager.removeUpdates(listener); sharing = false; message = "Berbagi posisi dihentikan."; model.stopSharing() }
    fun start() {
        try {
            val precise = ContextCompat.checkSelfPermission(context, Manifest.permission.ACCESS_FINE_LOCATION) == PackageManager.PERMISSION_GRANTED
            val provider = if (precise && manager.isProviderEnabled(LocationManager.GPS_PROVIDER)) LocationManager.GPS_PROVIDER else LocationManager.NETWORK_PROVIDER
            manager.requestLocationUpdates(provider, 15000L, 5f, listener, Looper.getMainLooper()); sharing = true; message = "Menunggu lokasi perangkat…"
        } catch (_: Exception) { sharing = false; message = "Lokasi belum tersedia. Periksa GPS dan izin lokasi." }
    }
    val permission = rememberLauncherForActivityResult(ActivityResultContracts.RequestMultiplePermissions()) { results -> if (results.values.any { it }) start() else message = "Izin lokasi ditolak." }
    Card(Modifier.fillMaxWidth()) { Column(Modifier.padding(16.dp)) {
        Row { Text("Bagikan posisi Live", Modifier.weight(1f)); Switch(checked = sharing, onCheckedChange = { if (!it) stop() else permission.launch(arrayOf(Manifest.permission.ACCESS_FINE_LOCATION, Manifest.permission.ACCESS_COARSE_LOCATION)) }) }
        Text("Aktif selama layar pusat komando ini terbuka. Berhenti ketika aplikasi ditutup atau layar ditinggalkan.", style = MaterialTheme.typography.bodySmall)
        if (message.isNotBlank()) Text(message, style = MaterialTheme.typography.labelSmall)
    } }
    DisposableEffect(lifecycle) {
        val observer = LifecycleEventObserver { _, event -> if (event == Lifecycle.Event.ON_STOP && sharing) stop() }
        lifecycle.lifecycle.addObserver(observer)
        onDispose { lifecycle.lifecycle.removeObserver(observer); if (sharing) stop() }
    }
}
