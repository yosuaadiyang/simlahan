@file:OptIn(androidx.compose.material3.ExperimentalMaterial3Api::class, androidx.compose.foundation.layout.ExperimentalLayoutApi::class)
package id.web.ptijs.simlahan

import android.content.Context
import android.content.Intent
import android.net.Uri
import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.BackHandler
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.compose.setContent
import androidx.activity.enableEdgeToEdge
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.animation.AnimatedContent
import androidx.compose.animation.AnimatedVisibility
import androidx.compose.animation.core.tween
import androidx.compose.animation.expandHorizontally
import androidx.compose.animation.expandVertically
import androidx.compose.animation.fadeIn
import androidx.compose.animation.fadeOut
import androidx.compose.animation.scaleIn
import androidx.compose.animation.shrinkHorizontally
import androidx.compose.animation.shrinkVertically
import androidx.compose.animation.togetherWith
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.itemsIndexed
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.lazy.rememberLazyListState
import androidx.compose.foundation.selection.toggleable
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.KeyboardActions
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.outlined.InsertDriveFile
import androidx.compose.material.icons.filled.AccountCircle
import androidx.compose.material.icons.filled.Folder
import androidx.compose.material.icons.filled.Home
import androidx.compose.material.icons.filled.Place
import androidx.compose.material.icons.outlined.AccountCircle
import androidx.compose.material.icons.outlined.Add
import androidx.compose.material.icons.outlined.AttachFile
import androidx.compose.material.icons.outlined.Close
import androidx.compose.material.icons.outlined.Dns
import androidx.compose.material.icons.outlined.Folder
import androidx.compose.material.icons.outlined.Home
import androidx.compose.material.icons.outlined.Image
import androidx.compose.material.icons.outlined.MoreVert
import androidx.compose.material.icons.outlined.PhotoCamera
import androidx.compose.material.icons.outlined.Place
import androidx.compose.material.icons.outlined.Visibility
import androidx.compose.material.icons.outlined.VisibilityOff
import androidx.compose.material3.*
import androidx.compose.material3.pulltorefresh.PullToRefreshBox
import androidx.compose.runtime.*
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.autofill.ContentType
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.platform.LocalConfiguration
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.platform.LocalFocusManager
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.semantics.contentType
import androidx.compose.ui.semantics.heading
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.input.ImeAction
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.text.input.PasswordVisualTransformation
import androidx.compose.ui.text.input.VisualTransformation
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.core.content.FileProvider
import androidx.lifecycle.viewmodel.compose.viewModel
import kotlinx.coroutines.delay
import kotlinx.coroutines.flow.distinctUntilChanged
import kotlinx.coroutines.flow.filter
import kotlinx.coroutines.flow.first
import org.json.JSONArray
import org.json.JSONObject
import java.io.File
import java.time.Instant
import java.time.LocalDate
import java.time.LocalDateTime
import java.time.OffsetDateTime
import java.time.ZoneId
import java.time.ZoneOffset
import java.util.UUID

class MainActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        // Bilah status dan navigasi transparan; warna ikonnya mengikuti tema terang/gelap sistem.
        enableEdgeToEdge()
        setContent { SlTheme { NativeApp(viewModel()) } }
    }
}

/** Tab utama di bilah navigasi bawah (Material NavigationBar). */
data class SlTabItem(val route: String, val label: String, val icon: ImageVector, val selectedIcon: ImageVector)

val MainTabs = listOf(
    SlTabItem("home", "Beranda", Icons.Outlined.Home, Icons.Filled.Home),
    SlTabItem("modules", "Data", Icons.Outlined.Folder, Icons.Filled.Folder),
    SlTabItem("field", "Lapangan", Icons.Outlined.Place, Icons.Filled.Place),
    SlTabItem("account", "Akun", Icons.Outlined.AccountCircle, Icons.Filled.AccountCircle),
)

/** Layar yang memakai seluruh tinggi layar tanpa bilah tab (isian dan chat). */
private val FullHeightScreens = setOf("login", "form", "workflow_form", "command_chat", "kawasan")

@Composable fun NativeApp(model: AppModel) {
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
        model.downloaded = null
    }
    BackHandler(model.busy || (model.screen != "home" && model.screen != "login")) { model.goBack() }
    val showTabs = model.api.hasSession && model.screen !in FullHeightScreens
    // Material 3 adaptif: bilah navigasi bawah di jendela ringkas, rel navigasi di samping mulai lebar 600dp (tablet, lipat, lanskap).
    val rail = LocalConfiguration.current.screenWidthDp >= 600
    Scaffold(
        containerColor = SlColor.bg,
        contentWindowInsets = WindowInsets(0, 0, 0, 0),
        bottomBar = {
            AnimatedVisibility(showTabs && !rail, enter = expandVertically(expandFrom = Alignment.Top), exit = shrinkVertically(shrinkTowards = Alignment.Top)) {
                NavigationBar(Modifier.testTag("nav.bar")) {
                    MainTabs.forEach { item ->
                        val selected = model.tab == item.route
                        NavigationBarItem(
                            selected = selected,
                            onClick = { if (!model.busy) model.screen = item.route },
                            icon = { Icon(if (selected) item.selectedIcon else item.icon, null) },
                            label = { Text(item.label) },
                        )
                    }
                }
            }
        },
    ) { padding ->
        Row(Modifier.fillMaxSize().padding(padding).consumeWindowInsets(padding)) {
            AnimatedVisibility(showTabs && rail, enter = expandHorizontally(expandFrom = Alignment.Start), exit = shrinkHorizontally(shrinkTowards = Alignment.Start)) {
                NavigationRail(Modifier.testTag("nav.rail"), containerColor = MaterialTheme.colorScheme.surfaceContainer) {
                    Spacer(Modifier.weight(1f))
                    MainTabs.forEach { item ->
                        val selected = model.tab == item.route
                        NavigationRailItem(
                            selected = selected,
                            onClick = { if (!model.busy) model.screen = item.route },
                            icon = { Icon(if (selected) item.selectedIcon else item.icon, null) },
                            label = { Text(item.label) },
                            modifier = Modifier.padding(vertical = 4.dp),
                        )
                    }
                    Spacer(Modifier.weight(1f))
                }
            }
            Box(Modifier.weight(1f).fillMaxHeight()) {
                AnimatedContent(
                    targetState = model.screen,
                    transitionSpec = {
                        (fadeIn(tween(210, delayMillis = 60)) + scaleIn(tween(210, delayMillis = 60), initialScale = .96f)) togetherWith fadeOut(tween(90))
                    },
                    label = "layar",
                ) { screen ->
                    when (screen) {
                        "login" -> LoginScreen(model)
                        "home", "modules", "field" -> ModulesScreen(model, screen)
                        "records" -> RecordsScreen(model)
                        "form" -> FormScreen(model)
                        "account" -> AccountScreen(model)
                        "workflow" -> WorkflowScreen(model)
                        "workflow_form" -> if (model.hasSteps) WorkflowStepsScreen(model) else WorkflowFormScreen(model)
                        "kawasan" -> model.kawasan?.let { KawasanScreen(model, it) }
                        "command" -> CommandScreen(model)
                        "command_result" -> CommandResultScreen(model)
                        "command_chat" -> CommandChatScreen(model)
                    }
                }
            }
        }
    }
    if (model.showUnofficialDialog) OfficialSourcesDialog(model) { model.acknowledgeUnofficial() }
    if (model.confirmLeave) AlertDialog(
        onDismissRequest = { model.confirmLeave = false },
        title = { Text("Tinggalkan formulir?") },
        text = { Text("Simpan draf bila ingin melanjutkan isian nanti. Draf tetap berada pada perangkat ini.") },
        confirmButton = { SlDialogButton("Simpan draf", { model.leaveForm(keep = true) }) },
        dismissButton = { SlDialogButton("Buang", { model.leaveForm(keep = false) }, destructive = true) },
    )
    model.panoramaFile?.let { file -> NativePanoramaDialog(file, model.panoramaTitle,
        close = { model.panoramaFile = null }, original = { model.panoramaFile = null; model.downloaded = file }) }
    model.downloaded?.let { file -> SlDialog(onDismissRequest = { model.downloaded = null }, title = "Berkas siap", icon = "download", text = { Text("Simpan berkas ke perangkat atau bagikan ke aplikasi lain.") },
        confirmButton = { SlDialogButton("Simpan", { document.launch(file.name) }) },
        dismissButton = { SlDialogButton("Bagikan", {
            val uri = FileProvider.getUriForFile(context, "${context.packageName}.files", file)
            val mime = android.webkit.MimeTypeMap.getSingleton().getMimeTypeFromExtension(file.extension) ?: "application/octet-stream"
            try { context.startActivity(Intent.createChooser(Intent(Intent.ACTION_SEND).apply { type = mime; putExtra(Intent.EXTRA_STREAM, uri); addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION) }, "Bagikan dokumen")); model.downloaded = null }
            catch (_: Exception) { model.error = "Aplikasi berbagi belum tersedia. Gunakan Simpan." }
        }) }) }
}

/** Menyimpan status "sedang tarik-untuk-memuat-ulang" sampai proses model selesai. */
@Composable private fun rememberRefreshing(model: AppModel): MutableState<Boolean> {
    val refreshing = remember { mutableStateOf(false) }
    LaunchedEffect(model.busy) { if (!model.busy) refreshing.value = false }
    return refreshing
}

// ---------------------------------------------------------------- Masuk
@Composable fun LoginScreen(model: AppModel) {
    var username by rememberSaveable { mutableStateOf("") }
    var password by remember { mutableStateOf("") }
    var code by remember { mutableStateOf("") }
    var reveal by remember { mutableStateOf(false) }
    val focus = LocalFocusManager.current
    LaunchedEffect(model.otpToken) { if (model.otpToken.isNotBlank()) password = "" }
    val canSubmit = !model.busy && (model.otpToken.isNotBlank() && code.isNotBlank() || model.otpToken.isBlank() && username.isNotBlank() && password.isNotBlank())
    fun submit() { if (canSubmit) { focus.clearFocus(); model.login(username, password, code) } }
    SlScreen(model, "Masuk", showTopBar = false) { padding ->
        LazyColumn(
            Modifier.fillMaxSize(),
            contentPadding = PaddingValues(start = 24.dp, end = 24.dp, top = padding.calculateTopPadding() + 20.dp, bottom = padding.calculateBottomPadding() + 24.dp),
            verticalArrangement = Arrangement.spacedBy(16.dp),
        ) {
            item {
                Row(verticalAlignment = Alignment.CenterVertically) {
                    SlLogo(52.dp)
                    Spacer(Modifier.width(14.dp))
                    Column {
                        Text("Selamat datang", style = MaterialTheme.typography.headlineSmall, color = SlColor.text, modifier = Modifier.semantics { heading() })
                        Text("Masuk untuk mengelola lahan dan pekerjaan sesuai peran Anda.", style = MaterialTheme.typography.bodyMedium, color = SlColor.textMuted)
                    }
                }
            }
            item {
                Column(verticalArrangement = Arrangement.spacedBy(12.dp)) {
                    if (model.otpToken.isBlank()) {
                        SlTextField(username, { username = it }, label = "Nama pengguna / surel",
                            modifier = Modifier.semantics { contentType = ContentType.Username + ContentType.EmailAddress },
                            keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Email, imeAction = ImeAction.Next),
                            keyboardActions = KeyboardActions(onNext = { focus.moveFocus(androidx.compose.ui.focus.FocusDirection.Down) }))
                        SlTextField(password, { password = it }, label = "Kata sandi",
                            modifier = Modifier.semantics { contentType = ContentType.Password },
                            visualTransformation = if (reveal) VisualTransformation.None else PasswordVisualTransformation(),
                            keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Password, imeAction = ImeAction.Go),
                            keyboardActions = KeyboardActions(onGo = { submit() }),
                            trailing = {
                                IconButton(onClick = { reveal = !reveal }) {
                                    Icon(if (reveal) Icons.Outlined.VisibilityOff else Icons.Outlined.Visibility, if (reveal) "Sembunyikan kata sandi" else "Tampilkan kata sandi")
                                }
                            })
                    } else SlTextField(code, { code = it }, label = "Kode OTP dari surel",
                        modifier = Modifier.semantics { contentType = ContentType.SmsOtpCode },
                        keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.NumberPassword, imeAction = ImeAction.Go),
                        keyboardActions = KeyboardActions(onGo = { submit() }),
                        supporting = "Kode dikirim ke surel akun Anda.")
                    Button(onClick = { submit() }, enabled = canSubmit, modifier = Modifier.fillMaxWidth().padding(top = 4.dp).heightIn(min = 52.dp)) {
                        Text(if (model.otpToken.isBlank()) "Masuk" else "Verifikasi & masuk", style = MaterialTheme.typography.titleMedium)
                    }
                    if (model.otpToken.isNotBlank()) {
                        Text("Kode kedaluwarsa atau ingin memakai akun lain? Ulangi login untuk meminta kode baru.", style = MaterialTheme.typography.bodySmall, color = SlColor.textMuted)
                        SlTextButton(onClick = { model.otpToken = ""; code = ""; password = ""; model.error = ""; model.notice = "" }, enabled = !model.busy) { Text("Ulangi login") }
                    }
                    Row(Modifier.fillMaxWidth().clickable(role = Role.Button, onClickLabel = "Ubah server") { model.screen = "account" }.heightIn(min = 48.dp).padding(vertical = 6.dp),
                        verticalAlignment = Alignment.CenterVertically) {
                        Icon(Icons.Outlined.Dns, null, Modifier.size(16.dp), tint = SlColor.textMuted)
                        Spacer(Modifier.width(8.dp))
                        Text(model.api.server, style = MaterialTheme.typography.bodySmall, color = SlColor.textMuted, maxLines = 1, overflow = TextOverflow.Ellipsis)
                    }
                }
            }
            item { UnofficialNotice(model) }
            item {
                Column(verticalArrangement = Arrangement.spacedBy(10.dp)) {
                    SlButton(onClick = { model.openWorkflow(KAWASAN_PATH) }, kind = SlButtonKind.Accent, icon = "map", modifier = Modifier.fillMaxWidth(), enabled = !model.busy) { Text("Buka peta kawasan") }
                    SlOutlineButton(onClick = { model.openWorkflow("/portal/") }, icon = "globe", modifier = Modifier.fillMaxWidth(), enabled = !model.busy) { Text("Lihat lahan & layanan publik") }
                    SlOutlineButton(onClick = { model.screen = "account" }, icon = "server", modifier = Modifier.fillMaxWidth()) { Text("Pengaturan koneksi") }
                }
            }
            item {
                SlGroup(title = "Portal") {
                    listOf(
                        Triple("Daftar akun pemohon", "/portal/daftar/", "user"),
                        Triple("Daftar akun investor", "/portal/investasi/daftar/", "trend"),
                        Triple("Lupa kata sandi portal", "/portal/lupa-sandi/", "lock"),
                        Triple("Kebijakan privasi", "/portal/privasi/", "shield"),
                    ).forEach { (label, path, icon) -> SlRow(label, onClick = { model.openWorkflow(path) }, icon = icon, enabled = !model.busy) }
                }
            }
        }
    }
}

// ---------------------------------------------------------------- Beranda, Data, Lapangan
@Composable fun ModulesScreen(model: AppModel, screen: String = model.screen) {
    var search by rememberSaveable(screen) { mutableStateOf("") }
    var refreshing by rememberRefreshing(model)
    val field = screen == "field"
    val user = model.catalog.optJSONObject("user") ?: JSONObject()
    val name = user.text("name")
    val available = model.resources.filter { (!field || it.module in listOf("Pusat komando", "Aset lahan")) && (search.isBlank() || "${it.label} ${it.module}".contains(search, true)) }
    val roles = user.optJSONArray("roles")?.let { array -> (0 until array.length()).map { array.optString(it) } }.orEmpty().filter { it.isNotBlank() }
    val title = when (screen) { "field" -> "Lapangan"; "modules" -> "Data"; else -> "Beranda" }
    SlScreen(model, title, large = true, actions = {
        if (screen == "home" && model.api.hasSession) IconButton(onClick = { model.screen = "account" }, enabled = !model.busy) { SlAvatar(name, 32.dp) }
    }) { padding ->
        PullToRefreshBox(isRefreshing = refreshing && model.busy, onRefresh = { refreshing = true; model.refreshCatalog() },
            modifier = Modifier.fillMaxSize().padding(top = padding.calculateTopPadding())) {
            LazyColumn(Modifier.fillMaxSize(), contentPadding = PaddingValues(start = 16.dp, end = 16.dp, top = 8.dp, bottom = padding.calculateBottomPadding() + 24.dp),
                verticalArrangement = Arrangement.spacedBy(20.dp)) {
                if (screen == "home" && model.api.hasSession) item("profil") {
                    SlCard(Modifier.fillMaxWidth()) {
                        Row(verticalAlignment = Alignment.CenterVertically) {
                            SlAvatar(name)
                            Spacer(Modifier.width(14.dp))
                            Column(Modifier.weight(1f)) {
                                Text(if (name.isBlank()) "Halo" else "Halo, $name", style = MaterialTheme.typography.titleLarge, color = SlColor.text, maxLines = 2, overflow = TextOverflow.Ellipsis)
                                Text("Pilih ruang kerja untuk mulai.", style = MaterialTheme.typography.bodyMedium, color = SlColor.textMuted)
                            }
                        }
                        if (roles.isNotEmpty()) FlowRow(Modifier.padding(top = 12.dp), horizontalArrangement = Arrangement.spacedBy(6.dp), verticalArrangement = Arrangement.spacedBy(6.dp)) {
                            roles.forEach { SlPill(it) }
                        }
                    }
                }
                if (field) item("pengantar") {
                    Text("Catat temuan, kegiatan, dan kondisi lahan.", style = MaterialTheme.typography.bodyLarge, color = SlColor.textMuted, modifier = Modifier.padding(horizontal = 4.dp))
                }
                item("cari") { SlSearchField(search, { search = it }, placeholder = if (field) "Cari menu lapangan" else "Cari menu atau modul") }
                if (model.catalog.optBoolean("has_command")) item("komando") {
                    SlCard(Modifier.fillMaxWidth(), onClick = { model.openCommand() }, enabled = !model.busy, color = MaterialTheme.colorScheme.primaryContainer, contentPadding = PaddingValues(0.dp)) {
                        SlRow("Pusat komando lapangan", supporting = "Laporan, peta, tugas, dan chat tim", icon = "command",
                            iconContainer = MaterialTheme.colorScheme.primary, iconContent = MaterialTheme.colorScheme.onPrimary,
                            headlineColor = MaterialTheme.colorScheme.onPrimaryContainer)
                    }
                }
                val workspaces = model.catalog.items("workspaces")
                if (!field && workspaces.isNotEmpty() && search.isBlank()) item("layanan") {
                    SlGroup(title = "Layanan & panduan") {
                        workspaces.forEach { workspace -> SlRow(workspace.text("label"), onClick = { model.openWorkflow(workspace.getString("path")) }, icon = if (workspace.text("path").endsWith("/kawasan/peta/")) "map" else "layers", enabled = !model.busy) }
                    }
                }
                for ((module, entries) in available.groupBy { it.module }) item("modul:$module") {
                    SlGroup(title = module) {
                        entries.forEach { entry -> SlRow(entry.label, onClick = { model.open(entry) }, icon = if (module == "Pusat komando") "command" else "folder", enabled = !model.busy) }
                    }
                }
                if (available.isEmpty() && !model.busy) item("kosong") {
                    if (search.isNotBlank()) SlEmptyState("search", "Tidak ditemukan", "Tidak ada menu yang cocok dengan \u201c$search\u201d.")
                    else SlEmptyState("grid", "Belum ada menu", "Belum ada menu yang tersedia untuk akun ini. Hubungi administrator untuk memeriksa hak akses.") {
                        SlButton(onClick = { model.loadCatalog() }, kind = SlButtonKind.Accent, icon = "refresh") { Text("Muat ulang menu") }
                    }
                }
            }
        }
    }
}

// ---------------------------------------------------------------- Daftar data
@Composable fun RecordsScreen(model: AppModel) {
    var query by remember(model.selected?.key) { mutableStateOf(model.query) }
    var refreshing by rememberRefreshing(model)
    val list = rememberLazyListState()
    LaunchedEffect(query) { delay(450); snapshotFlow { model.busy }.first { !it }; if (query != model.query) model.search(query) }
    val results = model.records.items("results")
    LaunchedEffect(list, results.size) {
        snapshotFlow { list.layoutInfo.visibleItemsInfo.lastOrNull()?.index ?: 0 }
            .distinctUntilChanged()
            .filter { it >= list.layoutInfo.totalItemsCount - 4 && results.isNotEmpty() }
            .collect { model.loadMore() }
    }
    val canAdd = model.records.optBoolean("can_add")
    val expanded by remember { derivedStateOf { list.firstVisibleItemIndex == 0 } }
    SlScreen(model, model.selected?.label.orEmpty(), large = true, onBack = { model.goBack() },
        floatingActionButton = {
            if (canAdd) ExtendedFloatingActionButton(onClick = { if (!model.busy) model.edit(null) }, expanded = expanded,
                icon = { Icon(Icons.Outlined.Add, null) }, text = { Text("Tambah") })
        }) { padding ->
        PullToRefreshBox(isRefreshing = refreshing && model.busy, onRefresh = { refreshing = true; model.search(query, 1) },
            modifier = Modifier.fillMaxSize().padding(top = padding.calculateTopPadding())) {
            LazyColumn(Modifier.fillMaxSize(), state = list,
                contentPadding = PaddingValues(start = 16.dp, end = 16.dp, top = 8.dp, bottom = padding.calculateBottomPadding() + if (canAdd) 96.dp else 24.dp),
                verticalArrangement = Arrangement.spacedBy(2.dp)) {
                item("cari") { SlSearchField(query, { query = it }, placeholder = "Cari data", modifier = Modifier.padding(bottom = 12.dp)) }
                item("jumlah") {
                    val count = model.records.optInt("count")
                    Text(if (model.records.has("count")) "$count data" + (model.selected?.module?.let { " · $it" } ?: "") else model.selected?.module.orEmpty(),
                        style = MaterialTheme.typography.labelLarge, color = SlColor.textMuted, modifier = Modifier.padding(start = 4.dp, bottom = 8.dp))
                }
                itemsIndexed(results, key = { _, record -> record.getString("id") }) { index, record ->
                    val values = record.optJSONArray("values")
                    val summary = values?.let { array -> (0 until array.length()).map { i -> array.opt(i).let { value -> if (value is JSONObject && NativeGeo.isGeometry(value)) "Lokasi/batas bidang" else value.toString() } }.filter { it.isNotBlank() && it != "null" }.joinToString(" · ") }.orEmpty()
                    Surface(onClick = { if (!model.busy) model.edit(record.getString("id")) }, modifier = Modifier.fillMaxWidth().animateItem(),
                        shape = slSegmentShape(index, results.size), color = SlColor.surface, contentColor = SlColor.text) {
                        ListItem(
                            headlineContent = { Text(record.text("title"), maxLines = 2, overflow = TextOverflow.Ellipsis) },
                            supportingContent = summary.takeIf { it.isNotBlank() }?.let { { Text(it, maxLines = 2, overflow = TextOverflow.Ellipsis) } },
                            colors = ListItemDefaults.colors(containerColor = androidx.compose.ui.graphics.Color.Transparent, supportingColor = SlColor.textMuted),
                        )
                    }
                }
                if (results.isEmpty() && !model.busy && model.records.has("results")) item("kosong") {
                    SlEmptyState("folder", if (query.isBlank()) "Belum ada data" else "Tidak ditemukan",
                        if (query.isBlank()) "Data belum tersedia. Tambahkan data jika Anda memiliki izin." else "Coba kata kunci lain.")
                }
                if (model.loadingMore) item("memuat") {
                    Box(Modifier.fillMaxWidth().padding(16.dp), contentAlignment = Alignment.Center) { CircularProgressIndicator(Modifier.size(28.dp), strokeWidth = 3.dp) }
                } else if (model.records.optBoolean("has_next") && results.isNotEmpty()) item("lagi") {
                    Box(Modifier.fillMaxWidth().padding(top = 8.dp), contentAlignment = Alignment.Center) {
                        SlTextButton(onClick = { model.loadMore() }, enabled = !model.busy) { Text("Muat lebih banyak") }
                    }
                }
            }
        }
    }
}

// ---------------------------------------------------------------- Formulir
@Composable fun FormScreen(model: AppModel) {
    var deleteDialog by remember { mutableStateOf(false) }
    var menu by remember { mutableStateOf(false) }
    var readonlyGeometry by remember { mutableStateOf<JSONObject?>(null) }
    val writable = model.schema.optBoolean("can_save")
    val deletable = model.schema.optBoolean("can_delete")
    val readonly = model.schema.items("readonly")
    val extras = model.schema.items("actions").map { it to "action" } + model.schema.items("workflows").map { it to "workflow" } + model.schema.items("downloads").map { it to "download" }
    SlScreen(model, model.selected?.label ?: "Data", onBack = { model.goBack() }, closeIcon = writable, actions = {
        if (writable) TextButton(onClick = { model.save() }, enabled = !model.busy) { Text(if (model.actionName == null) "Simpan" else "Jalankan", style = MaterialTheme.typography.labelLarge) }
        if (writable || deletable) Box {
            IconButton(onClick = { menu = true }) { Icon(Icons.Outlined.MoreVert, "Opsi lainnya") }
            DropdownMenu(expanded = menu, onDismissRequest = { menu = false }) {
                if (writable) DropdownMenuItem(text = { Text("Simpan draf di perangkat") }, leadingIcon = { SlIcon("save", null) }, enabled = !model.busy,
                    onClick = { menu = false; model.saveDraft() })
                if (deletable) DropdownMenuItem(text = { Text("Hapus data", color = MaterialTheme.colorScheme.error) },
                    leadingIcon = { SlIcon("trash", null, tint = MaterialTheme.colorScheme.error) }, enabled = !model.busy,
                    onClick = { menu = false; deleteDialog = true })
            }
        }
    }) { padding ->
        LazyColumn(Modifier.fillMaxSize(), contentPadding = PaddingValues(start = 16.dp, end = 16.dp, top = padding.calculateTopPadding() + 8.dp, bottom = padding.calculateBottomPadding() + 32.dp),
            verticalArrangement = Arrangement.spacedBy(16.dp)) {
            item("judul") { SlScreenTitle(model.schema.text("title"), if (model.recordId == null && writable && model.actionName == null) "Data baru" else null) }
            if (readonly.isNotEmpty()) item("baca") {
                SlGroup {
                    readonly.forEach { row ->
                        val geometry = row.optJSONObject("value")
                        if (NativeGeo.isGeometry(geometry)) SlRow(row.text("label"), supporting = "Lokasi/batas bidang", icon = "map",
                            trailing = { SlTextButton(onClick = { readonlyGeometry = geometry }) { Text("Lihat di peta") } })
                        else SlRow(row.text("value").ifBlank { "–" }, overline = row.text("label"))
                    }
                }
            }
            items(model.fields.filter { it.text("type") != "hidden" }, key = { "field:" + it.getString("name") }) { field -> NativeField(field, model, writable && !field.optBoolean("disabled")) }
            val addable = model.inlines.filter { writable && it.optBoolean("can_add") }
            if (addable.isNotEmpty()) item("tambah") {
                Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
                    addable.forEach { section -> SlOutlineButton(onClick = { model.addInline(section) }, icon = "plus", modifier = Modifier.fillMaxWidth()) { Text("Tambah ${section.text("label")}") } }
                }
            }
            if (extras.isNotEmpty()) item("tindakan") {
                SlGroup(title = "Tindakan & dokumen") {
                    extras.forEach { (entry, kind) ->
                        SlRow(entry.text("label"), enabled = !model.busy, icon = when (kind) { "download" -> "download"; "workflow" -> "layers"; else -> "check" }, onClick = {
                            when (kind) { "action" -> model.openAction(entry.getString("name")); "workflow" -> model.openWorkflow(entry.getString("path")); else -> model.openDownload(entry) }
                        })
                    }
                }
            }
            val errors = model.schema.optJSONArray("errors")
            if ((errors?.length() ?: 0) > 0) item("galat") { SlMessage((0 until errors!!.length()).joinToString("\n") { errors.optString(it) }, true) }
        }
    }
    readonlyGeometry?.let { geometry -> NativeMapDialog(geometry.toString(), geometry.text("type"), { readonlyGeometry = null }, { readonlyGeometry = null }, readOnly = true) }
    if (deleteDialog) SlDialog(onDismissRequest = { deleteDialog = false }, title = "Hapus data ini?", icon = "trash",
        text = { Text("Data terkait akan diperiksa oleh server. Penghapusan yang berhasil tidak dapat dibatalkan dari aplikasi.") },
        confirmButton = { SlDialogButton("Hapus", { deleteDialog = false; model.delete() }, enabled = !model.busy, destructive = true) },
        dismissButton = { SlDialogButton("Batal", { deleteDialog = false }) })
}

private fun parseDate(value: String): LocalDate? = try { LocalDate.parse(value.take(10)) } catch (_: Exception) { null }

@Composable fun NativeField(field: JSONObject, model: AppModel, writable: Boolean) {
    val enabled = writable && !model.busy
    val name = field.getString("name"); val type = field.text("type"); val value = model.values[name].orEmpty()
    val label = field.text("label") + if (field.optBoolean("required")) " *" else ""
    val errors = field.optJSONArray("errors")?.let { (0 until it.length()).joinToString("\n") { i -> it.optString(i) } }.orEmpty()
    val help = field.text("help")
    var choiceOpen by remember(name) { mutableStateOf(false) }
    var mapOpen by remember(name) { mutableStateOf(false) }
    var dateOpen by remember(name) { mutableStateOf(false) }
    var timeFor by remember(name) { mutableStateOf<LocalDate?>(null) }
    val supportingShown = type in setOf("text", "multiline", "number", "password", "email", "url", "") || type !in setOf("signature", "boolean", "choice", "multiple", "objects", "file", "geometry", "date", "datetime")
    Column(Modifier.fillMaxWidth()) {
        when (type) {
            "signature" -> SignatureField(label, value, enabled) { model.values[name] = it }
            "boolean" -> {
                val checked = value.equals("true", true) || value == "on"
                Surface(shape = RoundedCornerShape(16.dp), color = SlColor.surface, contentColor = SlColor.text, modifier = Modifier.fillMaxWidth()) {
                    ListItem(
                        headlineContent = { Text(slLabelText(label)) },
                        supportingContent = help.takeIf { it.isNotBlank() }?.let { { Text(it) } },
                        trailingContent = { Switch(checked = checked, onCheckedChange = null, enabled = enabled) },
                        modifier = Modifier.toggleable(checked, enabled = enabled, role = Role.Switch) { model.values[name] = it.toString() },
                        colors = ListItemDefaults.colors(containerColor = androidx.compose.ui.graphics.Color.Transparent, supportingColor = SlColor.textMuted),
                    )
                }
            }
            "choice", "multiple" -> {
                val selected = if (type == "multiple") try { JSONArray(value).let { a -> (0 until a.length()).map { a.optString(it) } } } catch (_: Exception) { emptyList() } else listOf(value)
                val known = remember(name) { mutableStateOf(field.items("choices")) }
                val labels = known.value.filter { it.text("value") in selected }.map { it.text("label") }
                val text = labels.joinToString(if (labels.any { "," in it }) "\n" else ", ")
                SlSelectBox(label, text.ifBlank { if (value.isNotBlank() && type == "choice") value else "" }, "Pilih", onClick = { choiceOpen = true }, enabled = enabled, isError = errors.isNotBlank())
                if (choiceOpen) ChoiceSheet(field, model, type == "multiple", selected, known, close = { choiceOpen = false })
            }
            "objects" -> ObjectListField(field, model, enabled)
            "file" -> {
                AttachmentField(label, name, model, enabled, field.optBoolean("multiple_upload"), field.optInt("maximum_files", 5),
                    saved = field.optJSONObject("download"), voice = field.text("accept").contains("audio") || name.contains("voice") || name.contains("suara"))
            }
            "geometry" -> {
                SlSelectBox(label, if (value.isNotBlank()) "Lokasi/batas bidang sudah diisi" else "", if (enabled) "Pilih di peta" else "Lihat peta", icon = "map", onClick = { mapOpen = true }, isError = errors.isNotBlank())
                if (mapOpen) NativeMapDialog(value, field.text("geometry_type", "POINT"), { if (enabled) model.values[name] = it; mapOpen = false }, { mapOpen = false }, readOnly = !enabled, canClear = !field.optBoolean("required"))
            }
            "date", "datetime" -> {
                // Tampil dd-mm-yyyy (HH:mm), disimpan ISO; sama dengan iOS.
                SlSelectBox(label, if (value.isBlank()) "" else summaryValue(value), if (type == "date") "Pilih tanggal" else "Pilih tanggal dan waktu", icon = "calendar",
                    enabled = enabled, onClick = { dateOpen = true }, isError = errors.isNotBlank())
                if (!field.optBoolean("required") && value.isNotBlank() && enabled) SlTextButton(onClick = { model.values[name] = "" }) { Text("Kosongkan tanggal") }
                if (dateOpen) {
                    val state = rememberDatePickerState(initialSelectedDateMillis = (parseDate(value) ?: LocalDate.now()).atStartOfDay(ZoneOffset.UTC).toInstant().toEpochMilli())
                    DatePickerDialog(onDismissRequest = { dateOpen = false },
                        confirmButton = { TextButton(onClick = {
                            val date = state.selectedDateMillis?.let { Instant.ofEpochMilli(it).atZone(ZoneOffset.UTC).toLocalDate() }
                            dateOpen = false
                            if (date != null) { if (type == "date") model.values[name] = date.toString() else timeFor = date }
                        }, enabled = state.selectedDateMillis != null) { Text(if (type == "date") "Pilih" else "Lanjut") } },
                        dismissButton = { TextButton(onClick = { dateOpen = false }) { Text("Batal") } }) { DatePicker(state) }
                }
                timeFor?.let { date ->
                    val current = try { OffsetDateTime.parse(value).atZoneSameInstant(ZoneId.systemDefault()).toLocalTime() } catch (_: Exception) { java.time.LocalTime.now() }
                    val state = rememberTimePickerState(current.hour, current.minute, is24Hour = true)
                    AlertDialog(onDismissRequest = { timeFor = null }, title = { Text("Pilih waktu") }, text = { TimePicker(state) },
                        confirmButton = { TextButton(onClick = {
                            model.values[name] = LocalDateTime.of(date, java.time.LocalTime.of(state.hour, state.minute)).atZone(ZoneId.systemDefault()).toOffsetDateTime().toString()
                            timeFor = null
                        }) { Text("Pilih") } },
                        dismissButton = { TextButton(onClick = { timeFor = null }) { Text("Batal") } })
                }
            }
            else -> SlTextField(value, { model.values[name] = it }, label = label, enabled = enabled,
                minLines = if (type == "multiline") 4 else 1, singleLine = type != "multiline",
                isError = errors.isNotBlank(), supporting = errors.ifBlank { help },
                visualTransformation = if (type == "password") PasswordVisualTransformation() else VisualTransformation.None,
                keyboardOptions = KeyboardOptions(
                    keyboardType = when (type) { "number" -> KeyboardType.Decimal; "password" -> KeyboardType.Password; "email" -> KeyboardType.Email; "url" -> KeyboardType.Uri; "tel" -> KeyboardType.Phone; else -> KeyboardType.Text },
                    capitalization = if (type == "multiline" || type == "text" || type == "") androidx.compose.ui.text.input.KeyboardCapitalization.Sentences else androidx.compose.ui.text.input.KeyboardCapitalization.None,
                ))
        }
        if (!supportingShown && type != "boolean" && help.isNotBlank()) SlHelp(help)
        if (!supportingShown && errors.isNotBlank()) SlFieldError(errors)
    }
}

/** Pemilih pilihan sebagai lembar bawah (bottom sheet) dengan pencarian; pilihan server dicari saat mengetik. */
@Composable private fun ChoiceSheet(field: JSONObject, model: AppModel, multiple: Boolean, selected: List<String>, known: MutableState<List<JSONObject>>, close: () -> Unit) {
    val name = field.getString("name")
    var lookup by remember { mutableStateOf("") }
    val sheet = rememberModalBottomSheetState(skipPartiallyExpanded = field.items("choices").size > 8 || field.text("lookup").isNotBlank())
    LaunchedEffect(lookup) {
        delay(350)
        if (field.text("lookup").isNotBlank() || (lookup.isNotBlank() && !name.contains('-') && !name.startsWith("@") && model.screen != "workflow_form")) try {
            val route = field.text("lookup").takeIf { it.isNotBlank() }?.let { it + "&q=" } ?: (model.formPath + "choices/$name/?q=")
            val results = model.api.call(route + java.net.URLEncoder.encode(lookup, "UTF-8"))
            known.value = (field.items("choices") + results.items("results")).distinctBy { it.text("value") }
        } catch (_: Exception) { /* Pilihan statis dicari di perangkat. */ }
    }
    ModalBottomSheet(onDismissRequest = close, sheetState = sheet, containerColor = MaterialTheme.colorScheme.surfaceContainerLow) {
        Row(Modifier.fillMaxWidth().padding(start = 24.dp, end = 12.dp), verticalAlignment = Alignment.CenterVertically) {
            Text(field.text("label"), Modifier.weight(1f).semantics { heading() }, style = MaterialTheme.typography.titleLarge, color = SlColor.text)
            if (multiple) TextButton(onClick = close) { Text("Selesai") }
        }
        SlSearchField(lookup, { lookup = it }, placeholder = "Cari pilihan", modifier = Modifier.padding(horizontal = 16.dp, vertical = 12.dp))
        val options = known.value.filter { it.text("label").contains(lookup, true) }
        LazyColumn(Modifier.fillMaxWidth(), contentPadding = PaddingValues(bottom = 24.dp)) {
            if (!field.optBoolean("required") && selected.any { it.isNotBlank() }) item {
                ListItem(headlineContent = { Text("Kosongkan pilihan", color = SlColor.primary) },
                    leadingContent = { Icon(Icons.Outlined.Close, null, tint = SlColor.primary) },
                    modifier = Modifier.clickable(role = Role.Button) { model.values[name] = if (multiple) "[]" else ""; if (!multiple) close() },
                    colors = ListItemDefaults.colors(containerColor = androidx.compose.ui.graphics.Color.Transparent))
            }
            items(options, key = { it.text("value") }) { option ->
                val v = option.text("value")
                val chosen = v in selected
                ListItem(
                    headlineContent = { Text(option.text("label")) },
                    leadingContent = { if (multiple) Checkbox(checked = chosen, onCheckedChange = null) else RadioButton(selected = chosen, onClick = null) },
                    modifier = Modifier.clickable(role = if (multiple) Role.Checkbox else Role.RadioButton) {
                        model.values[name] = if (multiple) JSONArray(if (chosen) selected - v else selected.filter { it.isNotBlank() } + v).toString() else v
                        if (!multiple) close()
                    },
                    colors = ListItemDefaults.colors(containerColor = androidx.compose.ui.graphics.Color.Transparent),
                )
            }
            if (options.isEmpty()) item { Text("Tidak ada pilihan yang cocok.", Modifier.padding(24.dp), style = MaterialTheme.typography.bodyMedium, color = SlColor.textMuted) }
        }
    }
}

private fun importAttachment(context: Context, uri: Uri): File {
    val dir = File(context.cacheDir, "attachments").apply { mkdirs() }
    val mime = context.contentResolver.getType(uri).orEmpty()
    val displayName = try {
        context.contentResolver.query(uri, arrayOf(android.provider.OpenableColumns.DISPLAY_NAME), null, null, null)?.use { cursor ->
            if (cursor.moveToFirst()) cursor.getString(0) else null
        }
    } catch (_: Exception) { null }
    val originalExtension = displayName?.substringAfterLast('.', "")?.lowercase(java.util.Locale.ROOT)?.takeIf { it.matches(Regex("[a-z0-9]{1,8}")) }
    val extension = originalExtension ?: android.webkit.MimeTypeMap.getSingleton().getExtensionFromMimeType(mime) ?: "bin"
    val file = File(dir, "${UUID.randomUUID()}.$extension")
    try {
        context.contentResolver.openInputStream(uri)!!.use { source -> file.outputStream().use { output ->
            var count = 0L; val buffer = ByteArray(65536)
            while (true) { val read = source.read(buffer); if (read < 0) break; count += read; require(count <= 25L * 1024 * 1024) { "Berkas maksimal 25 MB." }; output.write(buffer, 0, read) }
        } }
    } catch (error: Exception) { file.delete(); throw error }
    return file
}

private fun fileSize(bytes: Long): String = if (bytes >= 1024 * 1024) "%.1f MB".format(java.util.Locale("id", "ID"), bytes / 1048576.0) else "${(bytes / 1024).coerceAtLeast(1)} KB"

@Composable fun AttachmentField(label: String, name: String, model: AppModel, enabled: Boolean, multiple: Boolean = false, maximum: Int = 5, saved: JSONObject? = null, voice: Boolean = false) {
    val context = LocalContext.current
    var photo by remember { mutableStateOf<File?>(null) }
    val chosen = model.attachments.filterKeys { it == name || it.startsWith(name + "\u001f") }
    val room = !multiple || chosen.size < maximum
    fun add(file: File) {
        if (!multiple) { model.attachments[name] = file; return }
        if (chosen.size >= maximum) { model.error = "Maksimal $maximum berkas."; return }
        val key = (0 until maximum).map { if (it == 0) name else "$name\u001f$it" }.first { it !in model.attachments }
        model.attachments[key] = file
    }
    val pick = rememberLauncherForActivityResult(ActivityResultContracts.GetMultipleContents()) { uris ->
        model.task {
            try {
                for (uri in uris.take(if (multiple) maximum - chosen.size else 1)) {
                    val file = kotlinx.coroutines.withContext(kotlinx.coroutines.Dispatchers.IO) { importAttachment(context, uri) }
                    add(file)
                }
            } catch (error: Exception) { model.error = if (error is IllegalArgumentException) error.message.orEmpty() else "Berkas belum dapat disalin. Periksa akses berkas, jaringan penyedia berkas, dan ruang penyimpanan." }
        }
    }
    val camera = rememberLauncherForActivityResult(ActivityResultContracts.TakePicture()) { ok -> if (ok) photo?.let(::add) }
    OutlinedCard(Modifier.fillMaxWidth(), shape = RoundedCornerShape(12.dp), colors = CardDefaults.outlinedCardColors(containerColor = androidx.compose.ui.graphics.Color.Transparent)) {
        Column(Modifier.padding(start = 16.dp, end = 8.dp, top = 12.dp, bottom = 8.dp)) {
            Row(verticalAlignment = Alignment.CenterVertically) {
                Text(slLabelText(label), Modifier.weight(1f), style = MaterialTheme.typography.bodyLarge, color = SlColor.text)
                if (multiple) Text("${chosen.size}/$maximum", Modifier.padding(end = 8.dp), style = MaterialTheme.typography.labelMedium, color = SlColor.textMuted)
            }
            if (chosen.isEmpty() && saved == null) Text(if (enabled) "Belum ada lampiran." else "Tidak ada lampiran.", style = MaterialTheme.typography.bodySmall, color = SlColor.textMuted, modifier = Modifier.padding(top = 2.dp))
            chosen.forEach { (key, file) ->
                val image = file.extension.lowercase() in setOf("jpg", "jpeg", "png", "heic", "webp")
                Row(Modifier.fillMaxWidth().padding(top = 6.dp), verticalAlignment = Alignment.CenterVertically) {
                    Icon(if (image) Icons.Outlined.Image else Icons.AutoMirrored.Outlined.InsertDriveFile, null, Modifier.size(20.dp), tint = SlColor.textMuted)
                    Text("${file.extension.uppercase()} · ${fileSize(file.length())}", Modifier.weight(1f).padding(start = 12.dp), style = MaterialTheme.typography.bodyMedium, color = SlColor.text)
                    if (enabled) IconButton(onClick = { model.attachments.remove(key) }) { Icon(Icons.Outlined.Close, "Lepaskan lampiran") }
                }
            }
            saved?.let { download -> SlTextButton(onClick = { model.openDownload(download) }, icon = "download", modifier = Modifier.offset(x = (-12).dp)) { Text("Buka lampiran tersimpan") } }
            if (enabled) FlowRow(Modifier.padding(top = 8.dp, bottom = 4.dp), horizontalArrangement = Arrangement.spacedBy(8.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
                AssistChip(onClick = { pick.launch("*/*") }, enabled = room, label = { Text("Pilih berkas") }, leadingIcon = { Icon(Icons.Outlined.AttachFile, null, Modifier.size(AssistChipDefaults.IconSize)) })
                AssistChip(onClick = {
                    photo = File(File(context.cacheDir, "attachments").apply { mkdirs() }, "${UUID.randomUUID()}.jpg")
                    try { camera.launch(FileProvider.getUriForFile(context, "${context.packageName}.files", photo!!)) } catch (_: Exception) { model.error = "Kamera tidak tersedia. Gunakan pilihan berkas." }
                }, enabled = room, label = { Text("Kamera") }, leadingIcon = { Icon(Icons.Outlined.PhotoCamera, null, Modifier.size(AssistChipDefaults.IconSize)) })
                if (voice) VoiceRecorderButton(name, model, enabled)
            }
        }
    }
}

// ---------------------------------------------------------------- Akun
@Composable fun AccountScreen(model: AppModel) {
    var confirmLogout by remember { mutableStateOf(false) }
    var confirmDelete by remember { mutableStateOf(false) }
    var deletePassword by remember { mutableStateOf("") }; var deleteReason by remember { mutableStateOf("") }
    var server by remember { mutableStateOf(model.api.server) }
    var old by remember { mutableStateOf("") }; var new by remember { mutableStateOf("") }; var confirm by remember { mutableStateOf("") }
    val session = model.api.hasSession
    val user = model.catalog.optJSONObject("user") ?: JSONObject()
    SlScreen(model, "Akun", large = true, onBack = if (session) null else ({ model.goBack() })) { padding ->
        LazyColumn(Modifier.fillMaxSize(), contentPadding = PaddingValues(start = 16.dp, end = 16.dp, top = padding.calculateTopPadding() + 8.dp, bottom = padding.calculateBottomPadding() + 32.dp),
            verticalArrangement = Arrangement.spacedBy(24.dp)) {
            item("pemberitahuan") { UnofficialNotice(model) }
            if (session) item("profil") {
                Column(Modifier.fillMaxWidth(), horizontalAlignment = Alignment.CenterHorizontally) {
                    SlAvatar(user.text("name"), 72.dp)
                    Text(user.text("name"), Modifier.padding(top = 12.dp), style = MaterialTheme.typography.titleLarge, color = SlColor.text)
                    val roles = user.optJSONArray("roles")?.let { a -> (0 until a.length()).map { a.optString(it) } }.orEmpty().filter { it.isNotBlank() }
                    if (roles.isNotEmpty()) Text(roles.joinToString(" · "), Modifier.padding(top = 2.dp), style = MaterialTheme.typography.bodyMedium, color = SlColor.textMuted)
                }
            }
            item("koneksi") {
                SlGroup(title = "Koneksi", footer = "Gunakan alamat HTTPS dari administrator sistem.") {
                    Column(Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(12.dp)) {
                        SlTextField(server, { server = it }, label = "Alamat server", leadingIcon = "server", keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Uri, imeAction = ImeAction.Done))
                        SlButton(onClick = { model.changeServer(server) }, enabled = !model.busy && server.isNotBlank() && server != model.api.server, kind = SlButtonKind.Accent) { Text("Simpan alamat") }
                    }
                }
            }
            if (session) item("sandi") {
                SlGroup(title = "Keamanan") {
                    Column(Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(12.dp)) {
                        SlTextField(old, { old = it }, label = "Kata sandi lama", visualTransformation = PasswordVisualTransformation(), keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Password))
                        SlTextField(new, { new = it }, label = "Kata sandi baru", visualTransformation = PasswordVisualTransformation(), keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Password))
                        SlTextField(confirm, { confirm = it }, label = "Ulangi kata sandi baru", visualTransformation = PasswordVisualTransformation(), keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Password),
                            isError = confirm.isNotEmpty() && confirm != new, supporting = if (confirm.isNotEmpty() && confirm != new) "Kata sandi belum sama." else null)
                        SlButton(onClick = { model.password(old, new); old = ""; new = ""; confirm = "" }, enabled = !model.busy && old.isNotBlank() && new.isNotBlank() && new == confirm, kind = SlButtonKind.Accent) { Text("Perbarui kata sandi") }
                    }
                }
            }
            if (session) item("sesi") {
                SlGroup {
                    SlRow("Keluar", supporting = "Hapus sesi dan data lokal pada perangkat ini", icon = "logout", enabled = !model.busy, onClick = { confirmLogout = true })
                    SlRow("Hapus akun", supporting = "Kunci akun dan minta penghapusan data pribadi", icon = "trash", enabled = !model.busy,
                        iconContainer = MaterialTheme.colorScheme.errorContainer, iconContent = MaterialTheme.colorScheme.onErrorContainer, headlineColor = MaterialTheme.colorScheme.error,
                        onClick = { deletePassword = ""; deleteReason = ""; confirmDelete = true })
                }
            }
            item("tentang") {
                SlGroup(title = "Tentang") {
                    SlRow("Kebijakan privasi", icon = "shield", enabled = !model.busy, onClick = { model.openWorkflow("/portal/privasi/") })
                    SlRow("Versi aplikasi", supporting = "SimLahan ${BuildConfig.VERSION_NAME}", icon = "info")
                }
            }
        }
    }
    if (confirmDelete) SlDialog(
        onDismissRequest = { confirmDelete = false },
        title = "Hapus akun?",
        icon = "trash",
        text = { Column(verticalArrangement = Arrangement.spacedBy(12.dp)) {
            Text("Akun langsung dikunci dan tidak bisa dipakai masuk lagi. Petugas lalu menghapus akun beserta data pribadinya; arsip yang wajib disimpan menurut peraturan tetap disimpan. Data lokal di perangkat ini ikut dihapus.")
            SlTextField(deletePassword, { deletePassword = it }, label = "Kata sandi", visualTransformation = PasswordVisualTransformation(), keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Password))
            SlTextField(deleteReason, { deleteReason = it }, label = "Alasan (opsional)")
        } },
        confirmButton = { SlDialogButton("Kunci & hapus", { confirmDelete = false; model.deleteAccount(deletePassword, deleteReason); deletePassword = "" }, enabled = deletePassword.isNotBlank(), destructive = true) },
        dismissButton = { SlDialogButton("Batal", { confirmDelete = false; deletePassword = "" }) })
    if (confirmLogout) SlDialog(onDismissRequest = { confirmLogout = false }, title = "Keluar dari akun?", icon = "logout",
        text = { Text("Sesi, draf, dan ${model.outboxCount} laporan yang belum terkirim pada akun ini akan dihapus dari perangkat.") },
        confirmButton = { SlDialogButton("Keluar", { confirmLogout = false; model.logout() }, destructive = true) },
        dismissButton = { SlDialogButton("Batal", { confirmLogout = false }) })
}
