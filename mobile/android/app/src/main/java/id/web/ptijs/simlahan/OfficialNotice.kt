package id.web.ptijs.simlahan

import androidx.compose.ui.draw.clip
import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.outlined.OpenInNew
import androidx.compose.material.icons.outlined.Info
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalUriHandler
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.text.SpanStyle
import androidx.compose.ui.text.buildAnnotatedString
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.withStyle
import androidx.compose.ui.unit.dp

/** Wajib toko aplikasi: aplikasi ini bukan aplikasi pemerintah (Google Play "Klaim Menyesatkan"). */
const val UNOFFICIAL_NOTICE = "SimLahan dikelola oleh pihak swasta dan bukan aplikasi resmi pemerintah. SimLahan tidak mewakili, tidak berafiliasi dengan, dan tidak disahkan oleh instansi pemerintah mana pun. Informasi peraturan dan tata ruang di aplikasi ini hanya rujukan; periksa sumber resminya."
/** Teks strip yang tampil tetap di bawah judul pada semua layar. */
const val UNOFFICIAL_BAR = "Bukan aplikasi resmi pemerintah · Sumber resmi ↗"
const val OFFICIAL_SOURCES_PATH = "/portal/sumber-informasi/"

/** Sumber asli informasi pemerintah, tampil langsung tanpa bergantung server. */
val OFFICIAL_LINKS = listOf(
    "Peraturan perundang-undangan (JDIH BPK RI)" to "https://peraturan.bpk.go.id/",
    "Pertanahan (Kementerian ATR/BPN)" to "https://www.atrbpn.go.id/",
    "Tata ruang (GISTARU, Kementerian ATR/BPN)" to "https://gistaru.atrbpn.go.id/",
    "Perizinan berusaha dan NIB (OSS)" to "https://oss.go.id/",
)

@Composable private fun OfficialLinkList() {
    val uri = LocalUriHandler.current
    Text("Sumber resmi", style = MaterialTheme.typography.titleSmall, color = SlColor.text, modifier = Modifier.padding(top = 12.dp, bottom = 2.dp))
    OFFICIAL_LINKS.forEach { (label, url) ->
        Row(Modifier.fillMaxWidth().clip(RoundedCornerShape(8.dp)).clickable(role = Role.Button) { runCatching { uri.openUri(url) } }
            .padding(vertical = 8.dp).testTag("unofficial.link"), verticalAlignment = Alignment.CenterVertically) {
            Column(Modifier.weight(1f)) {
                Text(label, style = MaterialTheme.typography.bodyMedium, fontWeight = FontWeight.Medium, color = SlColor.link)
                Text(url, style = MaterialTheme.typography.bodySmall, color = SlColor.textMuted)
            }
            Icon(Icons.AutoMirrored.Outlined.OpenInNew, null, Modifier.padding(start = 8.dp).size(18.dp), tint = SlColor.textMuted)
        }
    }
}

/** Kartu penyangkalan dengan tautan sumber resmi (layar masuk dan Akun). */
@Composable fun UnofficialNotice(model: AppModel) {
    Surface(Modifier.fillMaxWidth().testTag("unofficial.notice"), shape = RoundedCornerShape(20.dp), color = MaterialTheme.colorScheme.secondaryContainer.copy(alpha = .55f), contentColor = SlColor.text) {
        Column(Modifier.padding(start = 16.dp, end = 16.dp, top = 16.dp, bottom = 8.dp)) {
            Row(verticalAlignment = Alignment.CenterVertically) {
                Icon(Icons.Outlined.Info, null, Modifier.size(20.dp), tint = SlColor.primary)
                Spacer(Modifier.width(10.dp))
                Text("Bukan aplikasi pemerintah", style = MaterialTheme.typography.titleMedium, color = SlColor.text)
            }
            Text(UNOFFICIAL_NOTICE, style = MaterialTheme.typography.bodyMedium, color = SlColor.textMuted, modifier = Modifier.padding(top = 8.dp))
            OfficialLinkList()
            SlTextButton(onClick = { model.openPage(OFFICIAL_SOURCES_PATH, "Sumber informasi resmi") }, enabled = !model.busy, icon = "external", modifier = Modifier.offset(x = (-12).dp)) { Text("Sumber informasi resmi") }
        }
    }
}

/** Strip tetap tepat di bawah bilah aplikasi pada setiap layar, sebelum maupun sesudah masuk. */
@Composable fun UnofficialBar(onClick: () -> Unit) {
    val link = SlColor.primary
    val text = buildAnnotatedString {
        val split = UNOFFICIAL_BAR.indexOf("·")
        withStyle(SpanStyle(color = SlColor.textMuted)) { append(UNOFFICIAL_BAR.substring(0, split + 1)) }
        withStyle(SpanStyle(color = link, fontWeight = FontWeight.Medium)) { append(UNOFFICIAL_BAR.substring(split + 1)) }
    }
    Row(
        Modifier.fillMaxWidth().background(MaterialTheme.colorScheme.surfaceContainerLow)
            .clickable(onClickLabel = "Lihat penyangkalan dan sumber resmi", role = Role.Button, onClick = onClick)
            .heightIn(min = 48.dp).padding(horizontal = 16.dp, vertical = 8.dp).testTag("unofficial.bar"),
        verticalAlignment = Alignment.CenterVertically,
    ) {
        Icon(Icons.Outlined.Info, null, Modifier.size(16.dp), tint = SlColor.textMuted)
        Spacer(Modifier.width(8.dp))
        Text(text, style = MaterialTheme.typography.bodySmall)
    }
}

/** Strip untuk layar penuh (peta, panorama, isian): dialognya ditampilkan di layar itu sendiri. */
@Composable fun UnofficialStrip() {
    var open by remember { mutableStateOf(false) }
    UnofficialBar { open = true }
    if (open) OfficialSourcesDialog(null) { open = false }
}

/** Dialog penyangkalan: tampil otomatis saat aplikasi pertama dibuka dan setiap kali strip diketuk. */
@Composable fun OfficialSourcesDialog(model: AppModel?, dismiss: () -> Unit) {
    AlertDialog(
        onDismissRequest = dismiss,
        modifier = Modifier.testTag("unofficial.dialog"),
        icon = { Icon(Icons.Outlined.Info, null) },
        title = { Text("Bukan aplikasi pemerintah") },
        text = { Column(Modifier.verticalScroll(rememberScrollState())) { Text(UNOFFICIAL_NOTICE); OfficialLinkList() } },
        confirmButton = { SlDialogButton("Saya mengerti", dismiss, Modifier.testTag("unofficial.ack")) },
        dismissButton = model?.let { m -> { TextButton(onClick = { dismiss(); m.openPage(OFFICIAL_SOURCES_PATH, "Sumber informasi resmi") }, enabled = !m.busy) { Text("Semua sumber") } } },
    )
}
