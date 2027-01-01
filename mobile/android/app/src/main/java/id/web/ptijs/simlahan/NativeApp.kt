@file:OptIn(ExperimentalMaterial3Api::class)
package id.web.ptijs.simlahan

import android.content.Context
import android.content.Intent
import androidx.activity.compose.BackHandler
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.animation.AnimatedContent
import androidx.compose.animation.AnimatedVisibility
import androidx.compose.animation.ContentTransform
import androidx.compose.animation.core.CubicBezierEasing
import androidx.compose.animation.core.tween
import androidx.compose.animation.expandHorizontally
import androidx.compose.animation.expandVertically
import androidx.compose.animation.fadeIn
import androidx.compose.animation.fadeOut
import androidx.compose.animation.scaleIn
import androidx.compose.animation.scaleOut
import androidx.compose.animation.shrinkHorizontally
import androidx.compose.animation.shrinkVertically
import androidx.compose.animation.slideInHorizontally
import androidx.compose.animation.slideInVertically
import androidx.compose.animation.slideOutHorizontally
import androidx.compose.animation.slideOutVertically
import androidx.compose.animation.togetherWith
import androidx.compose.foundation.layout.*
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.filled.ViewList
import androidx.compose.material.icons.automirrored.outlined.ViewList
import androidx.compose.material.icons.filled.AccountCircle
import androidx.compose.material.icons.filled.Folder
import androidx.compose.material.icons.filled.Home
import androidx.compose.material.icons.filled.Map
import androidx.compose.material.icons.filled.Place
import androidx.compose.material.icons.outlined.AccountCircle
import androidx.compose.material.icons.outlined.Folder
import androidx.compose.material.icons.outlined.Home
import androidx.compose.material.icons.outlined.Map
import androidx.compose.material.icons.outlined.Place
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.runtime.saveable.rememberSaveableStateHolder
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.platform.LocalConfiguration
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.unit.Density
import androidx.compose.ui.unit.dp
import androidx.core.content.FileProvider
import androidx.navigation3.runtime.NavEntry
import androidx.navigation3.ui.NavDisplay

/** Tab utama di bilah navigasi bawah (Material NavigationBar). Yang tampil dipilih AppModel.tabs menurut peran. */
data class SlTabItem(val route: String, val label: String, val icon: ImageVector, val selectedIcon: ImageVector)

val MainTabs = listOf(
    SlTabItem("home", "Beranda", Icons.Outlined.Home, Icons.Filled.Home),
    SlTabItem("data", "Data", Icons.Outlined.Folder, Icons.Filled.Folder),
    SlTabItem("command", "Lapangan", Icons.Outlined.Place, Icons.Filled.Place),
    SlTabItem("map", "Peta", Icons.Outlined.Map, Icons.Filled.Map),
    SlTabItem("services", "Layanan", Icons.AutoMirrored.Outlined.ViewList, Icons.AutoMirrored.Filled.ViewList),
    SlTabItem("account", "Akun", Icons.Outlined.AccountCircle, Icons.Filled.AccountCircle),
)

@Composable fun NativeApp(model: AppModel) {
    // Formulir dan chat memakai seluruh tinggi layar; layar lain tetap bersama bilah tab.
    val showTabs = model.session && model.current !is FormRoute && model.current !is ChatRoute
    // Material 3 adaptif: bilah navigasi bawah di jendela ringkas, rel navigasi di samping mulai lebar 600dp (tablet, lipat, lanskap).
    val rail = LocalConfiguration.current.screenWidthDp >= 600
    Scaffold(
        containerColor = SlColor.bg,
        contentWindowInsets = WindowInsets(0, 0, 0, 0),
        bottomBar = {
            AnimatedVisibility(showTabs && !rail, enter = expandVertically(expandFrom = Alignment.Top), exit = shrinkVertically(shrinkTowards = Alignment.Top)) {
                NavigationBar(Modifier.testTag("nav.bar")) {
                    model.tabs.forEach { item -> NavigationBarItem(model.tab == item.route, { model.selectTab(item.route) }, { TabIcon(model, item) }, label = { TabLabel(item.label) }) }
                }
            }
        },
    ) { padding ->
        Row(Modifier.fillMaxSize().padding(padding).consumeWindowInsets(padding)) {
            AnimatedVisibility(showTabs && rail, enter = expandHorizontally(expandFrom = Alignment.Start), exit = shrinkHorizontally(shrinkTowards = Alignment.Start)) {
                NavigationRail(Modifier.testTag("nav.rail"), containerColor = MaterialTheme.colorScheme.surfaceContainer) {
                    Spacer(Modifier.weight(1f))
                    model.tabs.forEach { item -> NavigationRailItem(model.tab == item.route, { model.selectTab(item.route) }, { TabIcon(model, item) }, Modifier.padding(vertical = 4.dp), label = { TabLabel(item.label) }) }
                    Spacer(Modifier.weight(1f))
                }
            }
            Box(Modifier.weight(1f).fillMaxHeight()) { Stacks(model) }
        }
    }
    Overlays(model)
    if (model.session && model.locked) LockScreen(model)
}

@Composable private fun TabIcon(model: AppModel, item: SlTabItem) {
    val selected = model.tab == item.route
    val waiting = if (item.route == "command") model.outboxCount else 0
    BadgedBox(badge = { if (waiting > 0) Badge(Modifier.semantics { contentDescription = "$waiting laporan belum terkirim" }) { Text("$waiting") } }) { Icon(if (selected) item.selectedIcon else item.icon, null) }
}

/** Label tab tidak ikut membesar tanpa batas: pada huruf terbesar nama tab akan terpotong. */
@Composable private fun TabLabel(text: String) {
    val density = LocalDensity.current
    CompositionLocalProvider(LocalDensity provides Density(density.density, density.fontScale.coerceAtMost(1.3f))) { Text(text, maxLines = 1) }
}

// ---------------------------------------------------------------- Tumpukan layar
private val Emphasized = CubicBezierEasing(.2f, 0f, 0f, 1f)
/** Material "shared axis": layar baru datang dari kanan, kembali ke kiri. */
private fun forward(): ContentTransform = (slideInHorizontally(tween(320, easing = Emphasized)) { it / 5 } + fadeIn(tween(200, 60))) togetherWith (slideOutHorizontally(tween(320, easing = Emphasized)) { -it / 8 } + fadeOut(tween(100)))
private fun backward(): ContentTransform = (slideInHorizontally(tween(300, easing = Emphasized)) { -it / 8 } + fadeIn(tween(180, 40))) togetherWith (slideOutHorizontally(tween(300, easing = Emphasized)) { it / 5 } + fadeOut(tween(100)))
/** Gerakan kembali: layar mengecil mengikuti jari dan memperlihatkan layar di bawahnya. */
private fun peek(): ContentTransform = fadeIn(tween(250)) togetherWith (scaleOut(tween(300), targetScale = .88f) + fadeOut(tween(300)))
/** Formulir naik dari bawah, seperti tugas yang harus diselesaikan atau ditutup. */
private val FormMotion = NavDisplay.transitionSpec { slideInVertically(tween(350, easing = Emphasized)) { it / 3 } + fadeIn(tween(200)) togetherWith fadeOut(tween(150)) } +
    NavDisplay.popTransitionSpec { fadeIn(tween(200)) togetherWith (slideOutVertically(tween(280, easing = Emphasized)) { it / 3 } + fadeOut(tween(180))) }

/** Tiap tab menyimpan tumpukan dan posisi gulirnya sendiri. */
@Composable private fun Stacks(model: AppModel) {
    val saved = rememberSaveableStateHolder()
    val place = if (model.session) model.tab else "masuk"
    AnimatedContent(place, transitionSpec = { (fadeIn(tween(210, delayMillis = 60)) + scaleIn(tween(210, delayMillis = 60), initialScale = .97f)) togetherWith fadeOut(tween(90)) }, label = "tab") { name ->
        saved.SaveableStateProvider(name) {
            val stack = if (name == "masuk") model.guest else model.stackOf(name)
            NavDisplay(stack, onBack = { model.goBack() }, transitionSpec = { forward() }, popTransitionSpec = { backward() }, predictivePopTransitionSpec = { peek() },
                entryProvider = { route -> NavEntry(route, contentKey = route.toString(), metadata = if (route is FormRoute) FormMotion else emptyMap()) { RouteScreen(model, it, name == place) } })
        }
    }
    // Yang dipasang terakhir didahulukan: akar tab kembali ke Beranda, formulir bertanya dulu, dan kiriman tidak terputus di tengah jalan.
    BackHandler(model.session && model.stack.size == 1 && model.tab != "home") { model.goBack() }
    BackHandler((model.current as? FormRoute)?.edited == true) { model.goBack() }
    BackHandler(model.busy) { }
}

@Composable private fun RouteScreen(model: AppModel, route: Route, shown: Boolean) {
    val active = shown && model.current === route
    LaunchedEffect(active, route.stale) { if (active) model.appear(route) }
    CompositionLocalProvider(LocalSlActive provides (active && model.sheet == null)) {
        when (route) {
            is LoginRoute -> LoginScreen(model)
            is HomeRoute -> HomeScreen(model, route)
            is DataRoute -> DataScreen(model, route)
            is ModuleRoute -> ModuleScreen(model, route)
            is RecordsRoute -> RecordsScreen(model, route)
            is RecordRoute -> RecordScreen(model, route)
            is PageRoute -> PageScreen(model, route)
            is FormRoute -> FormScreen(model, route)
            is CommandRoute -> CommandScreen(model, route)
            is ResultRoute -> ResultScreen(model, route)
            is ChatRoute -> CommandChatScreen(model)
            is AccountRoute -> AccountScreen(model, route)
        }
    }
}

// ---------------------------------------------------------------- Dialog di atas semua layar
@Composable private fun Overlays(model: AppModel) {
    val context = LocalContext.current
    val document = rememberLauncherForActivityResult(ActivityResultContracts.CreateDocument("application/octet-stream")) { uri ->
        val file = model.downloaded
        if (uri != null && file != null) model.task {
            try {
                kotlinx.coroutines.withContext(kotlinx.coroutines.Dispatchers.IO) {
                    val output = context.contentResolver.openOutputStream(uri) ?: error("Lokasi simpan belum tersedia.")
                    output.use { destination -> file.inputStream().use { source -> source.copyTo(destination) } }
                }
                model.notice = "Berkas disimpan."
            } catch (_: Exception) { model.error = "Berkas belum berhasil disimpan. Periksa ruang penyimpanan atau pilih lokasi lain." }
        }
        if (uri != null) model.downloaded = null
    }
    model.sheet?.let { FormSheet(model, it) }
    if (model.leaving != null) AlertDialog(
        onDismissRequest = { model.leaving = null },
        title = { Text("Tinggalkan formulir?") },
        text = { Text(if (model.leaving?.kind == FormRoute.Kind.COMMAND) "Isian yang belum dikirim akan hilang." else "Simpan draf bila ingin melanjutkan isian nanti. Draf tetap berada pada perangkat ini.") },
        confirmButton = { if (model.leaving?.kind == FormRoute.Kind.COMMAND) SlDialogButton("Lanjut mengisi", { model.leaving = null }) else SlDialogButton("Simpan draf", { model.leaveForm(keep = true) }) },
        dismissButton = { SlDialogButton("Buang", { model.leaveForm(keep = false) }, destructive = true) },
    )
    model.panoramaFile?.let { file -> NativePanoramaDialog(file, model.panoramaTitle,
        close = { model.panoramaFile = null }, original = { model.panoramaFile = null; model.downloaded = file }) }
    model.downloaded?.let { file -> SlDialog(onDismissRequest = { model.downloaded = null }, title = "Berkas siap", icon = "download", text = { Text("${file.name}\nBuka di aplikasi lain, simpan ke ponsel, atau bagikan.") },
        confirmButton = { SlDialogButton("Buka", { if (!context.send(file, Intent.ACTION_VIEW)) model.error = "Belum ada aplikasi untuk membuka berkas ini. Gunakan Simpan." else model.downloaded = null }) },
        dismissButton = {
            Row {
                SlDialogButton("Simpan", { document.launch(file.name) })
                SlDialogButton("Bagikan", { if (!context.send(file, Intent.ACTION_SEND)) model.error = "Aplikasi berbagi belum tersedia. Gunakan Simpan." else model.downloaded = null })
            }
        }) }
    if (model.showUnofficialDialog) OfficialSourcesDialog(model) { model.acknowledgeUnofficial() }
}

/** Serahkan berkas unduhan ke aplikasi lain; false bila tidak ada yang bisa menerimanya. */
private fun Context.send(file: java.io.File, action: String): Boolean = runCatching {
    val uri = FileProvider.getUriForFile(this, "$packageName.files", file)
    val mime = android.webkit.MimeTypeMap.getSingleton().getMimeTypeFromExtension(file.extension.lowercase()) ?: "application/octet-stream"
    val intent = Intent(action).addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION)
    if (action == Intent.ACTION_SEND) { intent.type = mime; intent.putExtra(Intent.EXTRA_STREAM, uri) } else intent.setDataAndType(uri, mime)
    startActivity(if (action == Intent.ACTION_SEND) Intent.createChooser(intent, "Bagikan berkas") else intent)
}.isSuccess

// ---------------------------------------------------------------- Kunci layar
/** Menutup isi aplikasi sampai pemilik ponsel membukanya dengan sidik jari, wajah, atau PIN. */
@Composable private fun LockScreen(model: AppModel) {
    val context = LocalContext.current
    val fallback = rememberLauncherForActivityResult(ActivityResultContracts.StartActivityForResult()) { if (it.resultCode == android.app.Activity.RESULT_OK) model.locked = false }
    val open = { context.confirmOwner(fallback::launch) { model.locked = false } }
    LaunchedEffect(Unit) { open() }
    BackHandler { (context as? android.app.Activity)?.moveTaskToBack(true) }
    Surface(Modifier.fillMaxSize().testTag("kunci"), color = SlColor.bg) {
        Column(Modifier.fillMaxSize().systemBarsPadding()) {
            UnofficialStrip()
            Column(Modifier.weight(1f).fillMaxWidth().padding(32.dp), verticalArrangement = Arrangement.Center, horizontalAlignment = Alignment.CenterHorizontally) {
                SlLogo(64.dp)
                Text("SimLahan terkunci", Modifier.padding(top = 20.dp), style = MaterialTheme.typography.headlineSmall, color = SlColor.text)
                Text("Buka dengan sidik jari, wajah, atau PIN ponsel Anda.", Modifier.padding(top = 8.dp, bottom = 24.dp), style = MaterialTheme.typography.bodyLarge, color = SlColor.textMuted, textAlign = androidx.compose.ui.text.style.TextAlign.Center)
                SlButton(onClick = { open() }, icon = "lock") { Text("Buka") }
                SlTextButton(onClick = { model.locked = false; model.logout() }, Modifier.padding(top = 8.dp)) { Text("Keluar dari akun") }
            }
        }
    }
}

/** Ponsel ini punya pengaman layar, jadi kunci aplikasi bisa dipakai. */
fun Context.hasScreenLock() = getSystemService(android.app.KeyguardManager::class.java)?.isDeviceSecure == true

/** Minta pemilik ponsel membuktikan diri; tanpa pengaman layar langsung dianggap lolos supaya pengguna tidak terkunci di luar. */
fun Context.confirmOwner(launch: (Intent) -> Unit, passed: () -> Unit) {
    if (!hasScreenLock()) return passed()
    if (android.os.Build.VERSION.SDK_INT >= 30) {
        val authenticators = android.hardware.biometrics.BiometricManager.Authenticators.BIOMETRIC_WEAK or android.hardware.biometrics.BiometricManager.Authenticators.DEVICE_CREDENTIAL
        android.hardware.biometrics.BiometricPrompt.Builder(this).setTitle("Buka SimLahan").setAllowedAuthenticators(authenticators).build()
            .authenticate(android.os.CancellationSignal(), mainExecutor, object : android.hardware.biometrics.BiometricPrompt.AuthenticationCallback() {
                override fun onAuthenticationSucceeded(result: android.hardware.biometrics.BiometricPrompt.AuthenticationResult?) = passed()
            })
    } else {
        @Suppress("DEPRECATION") val intent = getSystemService(android.app.KeyguardManager::class.java).createConfirmDeviceCredentialIntent("Buka SimLahan", null)
        if (intent == null) passed() else launch(intent)
    }
}
