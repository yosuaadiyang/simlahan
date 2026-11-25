package id.web.ptijs.simlahan

import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.Info
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.Card
import androidx.compose.material3.CardDefaults
import androidx.compose.material3.Icon
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.platform.LocalUriHandler
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.text.font.FontWeight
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

private val NoticeInk = Color(0xFF3D2E00)
private val NoticeBackground = Color(0xFFFFF1C2)

@Composable private fun OfficialLinkList() {
    val uri = LocalUriHandler.current
    Text("Sumber resmi:", style = MaterialTheme.typography.labelMedium, modifier = Modifier.padding(top = 8.dp))
    OFFICIAL_LINKS.forEach { (label, url) ->
        TextButton(onClick = { runCatching { uri.openUri(url) } }, modifier = Modifier.testTag("unofficial.link")) { Text("$label ↗\n$url", style = MaterialTheme.typography.bodySmall) }
    }
}

@Composable fun UnofficialNotice(model: AppModel) {
    Card(Modifier.fillMaxWidth().testTag("unofficial.notice"), colors = CardDefaults.cardColors(containerColor = NoticeBackground, contentColor = NoticeInk)) {
        Column(Modifier.padding(16.dp)) {
            Text("Bukan aplikasi pemerintah", style = MaterialTheme.typography.titleSmall, fontWeight = FontWeight.Bold)
            Text(UNOFFICIAL_NOTICE, style = MaterialTheme.typography.bodySmall, modifier = Modifier.padding(top = 4.dp))
            OfficialLinkList()
            TextButton(onClick = { model.openWorkflow(OFFICIAL_SOURCES_PATH) }, enabled = !model.busy) { Text("Sumber informasi resmi") }
        }
    }
}

/** Strip tetap di bawah judul pada setiap layar, sebelum maupun sesudah masuk. */
@Composable fun UnofficialBar(onClick: () -> Unit) {
    Row(
        Modifier.fillMaxWidth().background(NoticeBackground)
            .clickable(onClickLabel = "Lihat penyangkalan dan sumber resmi", role = Role.Button, onClick = onClick)
            .padding(horizontal = 16.dp, vertical = 8.dp).testTag("unofficial.bar"),
        verticalAlignment = Alignment.CenterVertically,
    ) {
        Icon(Icons.Default.Info, null, Modifier.size(18.dp), tint = NoticeInk)
        Spacer(Modifier.width(8.dp))
        Text(UNOFFICIAL_BAR, color = NoticeInk, style = MaterialTheme.typography.labelLarge, fontWeight = FontWeight.SemiBold)
    }
}

/** Dialog penyangkalan: tampil otomatis saat aplikasi pertama dibuka dan setiap kali strip diketuk. */
@Composable fun OfficialSourcesDialog(model: AppModel, dismiss: () -> Unit) {
    AlertDialog(
        onDismissRequest = dismiss,
        modifier = Modifier.testTag("unofficial.dialog"),
        icon = { Icon(Icons.Default.Info, null) },
        title = { Text("Bukan aplikasi pemerintah") },
        text = { Column(Modifier.verticalScroll(rememberScrollState())) { Text(UNOFFICIAL_NOTICE); OfficialLinkList() } },
        confirmButton = { TextButton(onClick = dismiss, modifier = Modifier.testTag("unofficial.ack")) { Text("Saya mengerti") } },
        dismissButton = { TextButton(onClick = { dismiss(); model.openWorkflow(OFFICIAL_SOURCES_PATH) }, enabled = !model.busy) { Text("Semua sumber") } },
    )
}
