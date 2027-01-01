package id.web.ptijs.simlahan

import android.Manifest
import android.media.MediaRecorder
import android.os.Build
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.foundation.selection.toggleable
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.semantics.Role
import androidx.lifecycle.Lifecycle
import androidx.lifecycle.LifecycleEventObserver
import androidx.lifecycle.compose.LocalLifecycleOwner
import java.io.File
import java.util.UUID

@Composable fun VoiceRecorderButton(name: String, form: FormRoute, model: AppModel, enabled: Boolean) {
    val context = LocalContext.current
    val lifecycle = LocalLifecycleOwner.current
    var recorder by remember { mutableStateOf<MediaRecorder?>(null) }
    var output by remember { mutableStateOf<File?>(null) }
    fun stop(save: Boolean) {
        val active = recorder ?: return
        var ok = false
        try { active.stop(); ok = true } catch (_: Exception) { model.error = "Rekaman terlalu singkat. Coba kembali." }
        finally { active.release(); recorder = null }
        if (save && ok) output?.let { form.attachments[name] = it } else output?.delete()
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
    val recording = recorder != null
    AssistChip(onClick = { if (recording) stop(true) else permission.launch(Manifest.permission.RECORD_AUDIO) }, enabled = enabled,
        label = { Text(if (recording) "Selesai rekam · maks. 3 menit" else "Rekam suara") },
        leadingIcon = { SlIcon(if (recording) "check" else "mic", null, size = AssistChipDefaults.IconSize) },
        colors = if (recording) AssistChipDefaults.assistChipColors(containerColor = MaterialTheme.colorScheme.errorContainer, labelColor = MaterialTheme.colorScheme.onErrorContainer, leadingIconContentColor = MaterialTheme.colorScheme.onErrorContainer) else AssistChipDefaults.assistChipColors())
    DisposableEffect(lifecycle) {
        val observer = LifecycleEventObserver { _, event -> if (event == Lifecycle.Event.ON_STOP) stop(true) }
        lifecycle.lifecycle.addObserver(observer)
        onDispose { lifecycle.lifecycle.removeObserver(observer); stop(false) }
    }
}

/** Sakelar berbagi posisi; prosesnya milik AppModel supaya tidak berhenti saat berpindah layar. */
@Composable fun LiveLocationControl(model: AppModel) {
    var denied by remember { mutableStateOf(false) }
    val permission = rememberLauncherForActivityResult(ActivityResultContracts.RequestMultiplePermissions()) { results -> denied = results.values.none { it }; if (!denied) model.startSharing() }
    val note = when { denied -> "Izin lokasi ditolak. Aktifkan di pengaturan ponsel."; model.sharingNote.isNotBlank() -> model.sharingNote; else -> "Koordinator melihat posisi Anda di peta selama aplikasi terbuka." }
    ListItem(
        headlineContent = { Text("Bagikan posisi") },
        supportingContent = { Text(note, color = if (model.sharing) SlColor.success700 else SlColor.textMuted) },
        leadingContent = { SlIconBadge("locate", if (model.sharing) SlColor.success600 else SlColor.primarySoft, if (model.sharing) Color.White else SlColor.brand800) },
        trailingContent = { Switch(checked = model.sharing, onCheckedChange = null) },
        modifier = Modifier.toggleable(model.sharing, role = Role.Switch) {
            if (!it) model.stopSharing() else permission.launch(arrayOf(Manifest.permission.ACCESS_FINE_LOCATION, Manifest.permission.ACCESS_COARSE_LOCATION))
        },
        colors = ListItemDefaults.colors(containerColor = Color.Transparent),
    )
}
