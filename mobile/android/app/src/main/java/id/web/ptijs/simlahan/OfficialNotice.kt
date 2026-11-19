package id.web.ptijs.simlahan

import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.material3.Card
import androidx.compose.material3.CardDefaults
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.unit.dp

/** Wajib toko aplikasi: aplikasi ini bukan aplikasi pemerintah (Google Play "Klaim Menyesatkan"). */
const val UNOFFICIAL_NOTICE = "SimLahan dikelola oleh pihak swasta dan bukan aplikasi resmi pemerintah. SimLahan tidak mewakili, tidak berafiliasi dengan, dan tidak disahkan oleh instansi pemerintah mana pun. Informasi peraturan dan tata ruang di aplikasi ini hanya rujukan; periksa sumber resminya."
const val OFFICIAL_SOURCES_PATH = "/portal/sumber-informasi/"

@Composable fun UnofficialNotice(model: AppModel) {
    Card(Modifier.fillMaxWidth().testTag("unofficial.notice"), colors = CardDefaults.cardColors(containerColor = MaterialTheme.colorScheme.surfaceVariant)) {
        Column(Modifier.padding(16.dp)) {
            Text(UNOFFICIAL_NOTICE, style = MaterialTheme.typography.bodySmall)
            TextButton(onClick = { model.openWorkflow(OFFICIAL_SOURCES_PATH) }, enabled = !model.busy) { Text("Sumber informasi resmi") }
        }
    }
}
