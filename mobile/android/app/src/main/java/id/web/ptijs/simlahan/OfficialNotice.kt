package id.web.ptijs.simlahan

import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.draw.drawBehind
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.geometry.Size
import androidx.compose.ui.platform.LocalUriHandler
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.text.SpanStyle
import androidx.compose.ui.text.buildAnnotatedString
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.withStyle
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp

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

/** Garis kiri navy 4dp seperti .official-disclaimer di portal. */
private fun Modifier.disclaimerEdge() = drawBehind { drawRect(SlColor.chrome, size = Size(4.dp.toPx(), size.height)) }

@Composable private fun OfficialLinkList() {
    val uri = LocalUriHandler.current
    Text("Sumber resmi", style = SlTypography.labelMedium, color = SlColor.gray800, modifier = Modifier.padding(top = 10.dp, bottom = 2.dp))
    OFFICIAL_LINKS.forEach { (label, url) ->
        SlTextButton(onClick = { runCatching { uri.openUri(url) } }, modifier = Modifier.fillMaxWidth().testTag("unofficial.link")) {
            Column(Modifier.fillMaxWidth()) {
                Text("$label ↗", style = SlTypography.bodyMedium, fontWeight = FontWeight.W600, color = SlColor.link)
                Text(url, style = SlTypography.bodySmall, color = SlColor.textMuted)
            }
        }
    }
}

@Composable fun UnofficialNotice(model: AppModel) {
    val shape = RoundedCornerShape(SlSize.radiusSm.dp)
    Column(
        Modifier.fillMaxWidth().testTag("unofficial.notice").clip(shape).background(SlColor.surface).border(1.dp, SlColor.border, shape)
            .disclaimerEdge().padding(start = 18.dp, end = 14.dp, top = 14.dp, bottom = 8.dp),
    ) {
        Text("Bukan aplikasi pemerintah", style = SlTypography.titleSmall, color = SlColor.gray950)
        Text(UNOFFICIAL_NOTICE, style = SlTypography.bodySmall, color = SlColor.gray700, modifier = Modifier.padding(top = 4.dp))
        OfficialLinkList()
        SlTextButton(onClick = { model.openWorkflow(OFFICIAL_SOURCES_PATH) }, enabled = !model.busy, icon = "external") { Text("Sumber informasi resmi") }
    }
}

/** Strip tetap di bawah bilah atas pada setiap layar, sebelum maupun sesudah masuk (.official-disclaimer). */
@Composable fun UnofficialBar(onClick: () -> Unit) {
    val text = buildAnnotatedString {
        val split = UNOFFICIAL_BAR.indexOf("·")
        withStyle(SpanStyle(color = SlColor.gray700)) { append(UNOFFICIAL_BAR.substring(0, split + 1)) }
        withStyle(SpanStyle(color = SlColor.link, fontWeight = FontWeight.W600)) { append(UNOFFICIAL_BAR.substring(split + 1)) }
    }
    Row(
        Modifier.fillMaxWidth().background(SlColor.surface)
            .drawBehind { drawRect(SlColor.border, topLeft = Offset(0f, size.height - 1.dp.toPx()), size = Size(size.width, 1.dp.toPx())) }
            .disclaimerEdge()
            .clickable(onClickLabel = "Lihat penyangkalan dan sumber resmi", role = Role.Button, onClick = onClick)
            .padding(start = 16.dp, end = 12.dp, top = 8.dp, bottom = 9.dp).testTag("unofficial.bar"),
        verticalAlignment = Alignment.CenterVertically,
    ) {
        SlIcon("info", null, tint = SlColor.chrome, size = 16.dp)
        Spacer(Modifier.width(8.dp))
        Text(text, fontFamily = SlFont, fontSize = 13.sp, lineHeight = 18.sp)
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
    SlDialog(
        onDismissRequest = dismiss,
        modifier = Modifier.testTag("unofficial.dialog"),
        icon = "info",
        title = "Bukan aplikasi pemerintah",
        text = { Column(Modifier.verticalScroll(rememberScrollState())) { Text(UNOFFICIAL_NOTICE); OfficialLinkList() } },
        confirmButton = { SlButton(onClick = dismiss, modifier = Modifier.testTag("unofficial.ack")) { Text("Saya mengerti") } },
        dismissButton = model?.let { m -> { SlTextButton(onClick = { dismiss(); m.openWorkflow(OFFICIAL_SOURCES_PATH) }, enabled = !m.busy) { Text("Semua sumber") } } },
    )
}
