package id.web.ptijs.simlahan

import android.content.Intent
import android.os.Bundle
import androidx.activity.compose.setContent
import androidx.activity.enableEdgeToEdge
import androidx.activity.ComponentActivity
import androidx.lifecycle.viewmodel.compose.viewModel

class MainActivity : ComponentActivity() {
    private var model: AppModel? = null

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        // Bilah status dan navigasi transparan; warna ikonnya mengikuti tema terang/gelap sistem.
        enableEdgeToEdge()
        setContent { SlTheme { NativeApp(viewModel<AppModel>().also { if (model == null) { model = it; if (savedInstanceState == null) shortcut(intent) } }) } }
    }
    override fun onNewIntent(intent: Intent) { super.onNewIntent(intent); setIntent(intent); shortcut(intent) }
    override fun onStop() { super.onStop(); if (!isChangingConfigurations) model?.enterBackground() }
    override fun onStart() { super.onStart(); model?.enterForeground() }
    /** Pintasan dari tekan lama ikon aplikasi (res/xml/shortcuts.xml). */
    private fun shortcut(intent: Intent?) { intent?.getStringExtra("layar")?.let { model?.openShortcut(it) } }
}
