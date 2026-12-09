@file:OptIn(androidx.compose.material3.ExperimentalMaterial3Api::class, androidx.compose.foundation.layout.ExperimentalLayoutApi::class)
package id.web.ptijs.simlahan

import android.app.DatePickerDialog
import android.content.Context
import android.content.Intent
import android.net.Uri
import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.BackHandler
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.compose.setContent
import androidx.activity.SystemBarStyle
import androidx.activity.enableEdgeToEdge
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Modifier
import androidx.compose.ui.Alignment
import androidx.compose.ui.draw.clip
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.text.input.PasswordVisualTransformation
import androidx.compose.ui.text.input.VisualTransformation
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.em
import androidx.compose.ui.unit.sp
import androidx.core.content.FileProvider
import androidx.lifecycle.viewmodel.compose.viewModel
import kotlinx.coroutines.flow.first
import kotlinx.coroutines.delay
import kotlinx.coroutines.launch
import org.json.JSONArray
import org.json.JSONObject
import java.io.File
import java.util.Calendar
import java.util.UUID

class MainActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        // Bilah status di atas bilah navy memakai ikon terang; bilah navigasi di atas tab putih memakai ikon gelap.
        enableEdgeToEdge(
            statusBarStyle = SystemBarStyle.dark(android.graphics.Color.TRANSPARENT),
            navigationBarStyle = SystemBarStyle.light(android.graphics.Color.WHITE, android.graphics.Color.WHITE),
        )
        setContent { SlTheme { NativeApp(viewModel()) } }
    }
}

/** Keterangan di bawah judul bilah atas; sama dengan iOS. */
fun screenSubtitle(model: AppModel): String = when (model.screen) {
    "home" -> "Beranda"
    "modules" -> "Data"
    "field" -> "Lapangan"
    "records", "form" -> model.selected?.label.orEmpty()
    "account" -> "Akun & koneksi"
    "workflow" -> model.workflowPage.text("title", "Layanan")
    "workflow_form" -> model.workflowForm.text("title", "Isian")
    "command" -> "Pusat komando lapangan"
    "command_result" -> model.commandTitle
    "command_chat" -> "Chat tim"
    else -> "Lahan terkelola, kerja terarah"
}

val MainTabs = listOf(SlTab("home", "Beranda", "home"), SlTab("modules", "Data", "grid"), SlTab("field", "Lapangan", "pin"), SlTab("account", "Akun", "user"))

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
    var leaving by remember { mutableStateOf(false) }
    fun back() {
        if (model.busy) return
        if (model.screen in listOf("workflow", "workflow_form")) model.workflowBack()
        else if (model.screen == "form") leaving = true
        else if (model.screen in listOf("command_result", "command_chat")) model.screen = "command"
        else if (model.screen == "records") model.screen = "home"
        else model.screen = if (model.api.hasSession) "home" else "login"
    }
    BackHandler(model.busy || (model.screen != "home" && model.screen != "login")) { back() }
    Scaffold(
        containerColor = SlColor.bg,
        contentWindowInsets = WindowInsets(0, 0, 0, 0),
        topBar = {
            SlTopBar("SimLahan", screenSubtitle(model), onBack = if (model.screen !in listOf("home", "login")) ({ back() }) else null) {
                SlChromeButton(onClick = { model.screen = "account" }, icon = "user", contentDescription = "Akun dan pengaturan server", enabled = !model.busy)
            }
        },
        bottomBar = {
            if (model.api.hasSession && model.screen != "form") SlTabBar(MainTabs, model.screen, enabled = !model.busy) { model.screen = it }
            else Spacer(Modifier.navigationBarsPadding())
        },
        floatingActionButton = {
            if (model.screen == "records" && model.records.optBoolean("can_add")) FloatingActionButton(
                onClick = { model.edit(null) }, containerColor = SlColor.primaryFill, contentColor = SlColor.primaryFg,
                shape = RoundedCornerShape(SlSize.radiusLg.dp), elevation = FloatingActionButtonDefaults.elevation(2.dp, 2.dp, 2.dp, 2.dp),
            ) { SlIcon("plus", "Tambah data", size = 24.dp, stroke = 2.1f) }
        },
    ) { padding ->
        Column(Modifier.padding(padding).fillMaxSize()) {
            UnofficialBar { model.showUnofficialDialog = true }
            if (model.busy) SlProgress()
            if (model.error.isNotBlank()) Banner(model.error, true) { model.error = "" }
            if (model.notice.isNotBlank()) Banner(model.notice, false) { model.notice = "" }
            Box(Modifier.weight(1f).fillMaxWidth()) {
                when (model.screen) {
                    "login" -> LoginScreen(model)
                    "home", "modules", "field" -> ModulesScreen(model)
                    "records" -> RecordsScreen(model)
                    "form" -> FormScreen(model)
                    "account" -> AccountScreen(model)
                    "workflow" -> WorkflowScreen(model)
                    "workflow_form" -> WorkflowFormScreen(model)
                    "command" -> CommandScreen(model)
                    "command_result" -> CommandResultScreen(model)
                    "command_chat" -> CommandChatScreen(model)
                }
            }
        }
    }
    if (model.showUnofficialDialog) OfficialSourcesDialog(model) { model.acknowledgeUnofficial() }
    if (leaving) SlDialog(onDismissRequest = { leaving = false }, title = "Tinggalkan formulir?", text = { Text("Simpan draf bila ingin melanjutkan isian nanti. Draf tetap berada pada perangkat ini.") },
        confirmButton = { SlButton(onClick = { model.saveDraft(back = true); leaving = false }) { Text("Simpan draf & kembali") } },
        dismissButton = { SlTextButton(onClick = { leaving = false; model.returnFromForm() }) { Text("Kembali tanpa draf") } })
    model.panoramaFile?.let { file -> NativePanoramaDialog(file, model.panoramaTitle,
        close = { model.panoramaFile = null }, original = { model.panoramaFile = null; model.downloaded = file }) }
    model.downloaded?.let { file -> SlDialog(onDismissRequest = { model.downloaded = null }, title = "Berkas siap", icon = "download", text = { Text("Pilih tempat menyimpan atau bagikan berkas.") },
        confirmButton = { SlButton(onClick = { document.launch(file.name) }) { Text("Simpan ke perangkat") } },
        dismissButton = { SlTextButton(onClick = {
            val uri = FileProvider.getUriForFile(context, "${context.packageName}.files", file)
            val mime = android.webkit.MimeTypeMap.getSingleton().getMimeTypeFromExtension(file.extension) ?: "application/octet-stream"
            try { context.startActivity(Intent.createChooser(Intent(Intent.ACTION_SEND).apply { type = mime; putExtra(Intent.EXTRA_STREAM, uri); addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION) }, "Bagikan dokumen")); model.downloaded = null }
            catch (_: Exception) { model.error = "Aplikasi berbagi belum tersedia. Gunakan Simpan ke perangkat." }
        }) { Text("Bagikan") } }) }
}

@Composable fun Banner(text: String, failure: Boolean, dismiss: () -> Unit) {
    SlMessage(text, failure, Modifier.padding(start = 16.dp, end = 16.dp, top = 10.dp), dismiss)
}

/** Halaman masuk seperti /komando/masuk/: latar navy bergambar persil, kartu putih bergaris tepi peta. */
@Composable fun LoginScreen(model: AppModel) {
    var username by remember { mutableStateOf("") }
    var password by remember { mutableStateOf("") }
    var code by remember { mutableStateOf("") }
    var reveal by remember { mutableStateOf(false) }
    LaunchedEffect(model.otpToken) { if (model.otpToken.isNotBlank()) password = "" }
    val canSubmit = !model.busy && (model.otpToken.isNotBlank() && code.isNotBlank() || username.isNotBlank() && password.isNotBlank())
    LazyColumn(Modifier.fillMaxSize().background(SlColor.chrome).slParcelsLogin(), contentPadding = PaddingValues(horizontal = 16.dp, vertical = 20.dp), verticalArrangement = Arrangement.spacedBy(16.dp)) {
        item {
            val shape = RoundedCornerShape(SlSize.radiusLg.dp)
            Column(Modifier.fillMaxWidth().clip(shape).background(SlColor.surface).border(1.dp, SlColor.border, shape)) {
                SlNeatline(colors = SlNeatlineOnLightColors, height = 4.dp)
                Column(Modifier.padding(start = 24.dp, end = 24.dp, top = 28.dp, bottom = 28.dp)) {
                    Row(verticalAlignment = Alignment.CenterVertically) {
                        SlLogo(56.dp)
                        Spacer(Modifier.width(14.dp))
                        Column {
                            Text("SimLahan", fontFamily = SlFont, fontWeight = FontWeight.W700, fontSize = 13.sp, color = SlColor.primaryStrong)
                            Text("Selamat datang", fontFamily = SlFont, fontWeight = SlW750, fontSize = 22.sp, lineHeight = 27.sp, letterSpacing = (-0.02).em, color = SlColor.gray950)
                            Text("Masuk untuk mengelola lahan dan pekerjaan sesuai peran Anda.", fontFamily = SlFont, fontSize = 13.sp, lineHeight = 18.sp, color = SlColor.textMuted, modifier = Modifier.padding(top = 2.dp))
                        }
                    }
                    Row(Modifier.padding(top = 16.dp), verticalAlignment = Alignment.CenterVertically) {
                        SlIcon("server", null, tint = SlColor.textMuted, size = 16.dp)
                        Spacer(Modifier.width(6.dp))
                        Text(model.api.server, style = SlTypography.labelSmall, color = SlColor.textMuted)
                    }
                    Spacer(Modifier.height(8.dp))
                    if (model.otpToken.isBlank()) {
                        SlTextField(username, { username = it }, label = "Nama pengguna / surel", modifier = Modifier.padding(top = 6.dp))
                        SlTextField(password, { password = it }, label = "Kata sandi", modifier = Modifier.padding(top = 14.dp),
                            visualTransformation = if (reveal) VisualTransformation.None else PasswordVisualTransformation(),
                            keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Password),
                            trailing = { Text(if (reveal) "Sembunyikan" else "Lihat", Modifier.clickable(role = Role.Button) { reveal = !reveal }.padding(horizontal = 4.dp), fontFamily = SlFont, fontWeight = FontWeight.W600, fontSize = 13.sp, color = SlColor.link) })
                    } else SlTextField(code, { code = it }, label = "Kode OTP dari surel", modifier = Modifier.padding(top = 6.dp), keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Number))
                    SlButton(onClick = { model.login(username, password, code) }, enabled = canSubmit, modifier = Modifier.fillMaxWidth().padding(top = 20.dp).heightIn(min = 46.dp)) {
                        Text(if (model.otpToken.isBlank()) "Masuk" else "Verifikasi & masuk", fontSize = 16.sp)
                    }
                    if (model.otpToken.isNotBlank()) {
                        Text("Kode kedaluwarsa atau ingin memakai akun lain? Ulangi login untuk meminta kode baru.", style = SlTypography.bodySmall, color = SlColor.textMuted, modifier = Modifier.padding(top = 14.dp))
                        SlTextButton(onClick = { model.otpToken = ""; code = ""; password = ""; model.error = ""; model.notice = "" }, enabled = !model.busy) { Text("Ulangi login") }
                    }
                }
            }
        }
        item { UnofficialNotice(model) }
        item { SlButton(onClick = { model.screen = "account" }, kind = SlButtonKind.OnDark, icon = "server", modifier = Modifier.fillMaxWidth()) { Text("Pengaturan koneksi") } }
        item { SlButton(onClick = { model.openWorkflow("/portal/") }, kind = SlButtonKind.Accent, icon = "globe", modifier = Modifier.fillMaxWidth()) { Text("Lihat lahan & layanan publik") } }
        item {
            FlowRow(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.Center) {
                listOf("Daftar akun pemohon" to "/portal/daftar/", "Daftar akun investor" to "/portal/investasi/daftar/", "Lupa kata sandi portal" to "/portal/lupa-sandi/", "Kebijakan privasi" to "/portal/privasi/").forEach { (label, path) ->
                    SlTextButton(onClick = { model.openWorkflow(path) }, color = Color.White) { Text(label) }
                }
            }
        }
    }
}

@Composable fun ModulesScreen(model: AppModel) {
    var search by remember { mutableStateOf("") }
    val user = model.catalog.optJSONObject("user") ?: JSONObject()
    val available = model.resources.filter { (model.screen != "field" || it.module in listOf("Pusat komando", "Aset lahan")) && (search.isBlank() || "${it.label} ${it.module}".contains(search, true)) }
    val roles = user.optJSONArray("roles")?.let { array -> (0 until array.length()).map { array.optString(it) } }.orEmpty().filter { it.isNotBlank() }
    LazyColumn(contentPadding = PaddingValues(16.dp), verticalArrangement = Arrangement.spacedBy(10.dp)) {
        item {
            SlHero(
                if (model.screen == "field") "Kerja lapangan" else "Halo, ${user.text("name", "Pengguna")}",
                if (model.screen == "field") "Catat temuan, kegiatan, dan kondisi lahan." else "Pilih ruang kerja untuk mulai.",
                roles,
            )
        }
        item { SlTextField(search, { search = it }, label = null, placeholder = "Cari menu atau modul", leadingIcon = "search", modifier = Modifier.padding(top = 4.dp)) }
        if (model.catalog.optBoolean("has_command")) item { SlButton(onClick = { model.openCommand() }, icon = "command", modifier = Modifier.fillMaxWidth()) { Text("Pusat komando lapangan") } }
        if (model.screen != "field" && model.catalog.items("workspaces").isNotEmpty()) item { SlSectionLabel("Layanan & panduan") }
        if (model.screen != "field") items(model.catalog.items("workspaces")) { workspace -> SlListRow(workspace.text("label"), onClick = { model.openWorkflow(workspace.getString("path")) }, icon = "layers") }
        if (available.isEmpty() && !model.busy) item {
            SlCard(Modifier.fillMaxWidth()) {
                Text("Belum ada menu yang tersedia untuk akun ini. Hubungi administrator untuk memeriksa hak akses.", style = SlTypography.bodyMedium, color = SlColor.textMuted)
                SlTextButton(onClick = { model.loadCatalog() }, icon = "refresh") { Text("Muat ulang menu") }
            }
        }
        for ((module, entries) in available.groupBy { it.module }) {
            item { SlSectionLabel(module) }
            items(entries, key = { it.key }) { entry -> SlListRow(entry.label, onClick = { model.open(entry) }, icon = if (module == "Pusat komando") "command" else "folder", subtitle = module) }
        }
        item { Spacer(Modifier.height(16.dp)) }
    }
}

@Composable fun RecordsScreen(model: AppModel) {
    var query by remember(model.selected?.key) { mutableStateOf(model.query) }
    LaunchedEffect(query) { delay(450); snapshotFlow { model.busy }.first { !it }; if (query != model.query) model.search(query) }
    // Ruang bawah untuk tombol + (56 dp + tepi 16 dp) agar tidak menutupi tombol halaman; sama dengan iOS.
    val bottom = if (model.records.optBoolean("can_add")) 88.dp else 16.dp
    LazyColumn(contentPadding = PaddingValues(start = 16.dp, top = 16.dp, end = 16.dp, bottom = bottom), verticalArrangement = Arrangement.spacedBy(10.dp)) {
        item { SlScreenTitle(model.selected?.label.orEmpty(), model.selected?.module) }
        item { SlTextField(query, { query = it }, enabled = !model.busy, label = null, placeholder = "Cari data", leadingIcon = "search", modifier = Modifier.padding(top = 4.dp)) }
        item {
            Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween, verticalAlignment = Alignment.CenterVertically) {
                Text("${model.records.optInt("count")} data", style = SlTypography.labelMedium, color = SlColor.textMuted)
                SlTextButton(onClick = { model.search(query, model.page) }, enabled = !model.busy, icon = "refresh") { Text("Segarkan") }
            }
        }
        items(model.records.items("results"), key = { it.getString("id") }) { record ->
            val values = record.optJSONArray("values")
            val summary = values?.let { array -> (0 until array.length()).map { i -> array.opt(i).let { value -> if (value is JSONObject && NativeGeo.isGeometry(value)) "Lokasi/batas bidang" else value.toString() } }.filter { it.isNotBlank() }.joinToString(" · ") }.orEmpty()
            SlListRow(record.text("title"), onClick = { model.edit(record.getString("id")) }, subtitle = summary)
        }
        if (model.records.items("results").isEmpty() && !model.busy) item { SlCard(Modifier.fillMaxWidth()) { Text("Data belum tersedia. Gunakan pencarian lain atau tambahkan data jika Anda memiliki izin.", style = SlTypography.bodyMedium, color = SlColor.textMuted) } }
        item {
            // Sisakan ruang kanan untuk tombol + (56 dp + tepi 16 dp) agar "Berikutnya" tidak tertutup di posisi gulir mana pun.
            Row(Modifier.fillMaxWidth().padding(end = if (model.records.optBoolean("can_add")) 72.dp else 0.dp), horizontalArrangement = Arrangement.SpaceBetween, verticalAlignment = Alignment.CenterVertically) {
                SlOutlineButton(onClick = { model.search(query, model.page - 1) }, enabled = model.page > 1 && !model.busy) { Text("Sebelumnya") }
                Text("Hal. ${model.page}", style = SlTypography.labelMedium, color = SlColor.textMuted)
                SlOutlineButton(onClick = { model.search(query, model.page + 1) }, enabled = model.records.optBoolean("has_next") && !model.busy) { Text("Berikutnya") }
            }
        }
        item { Spacer(Modifier.height(72.dp)) }
    }
}

@Composable fun FormScreen(model: AppModel) {
    var deleteDialog by remember { mutableStateOf(false) }
    var readonlyGeometry by remember { mutableStateOf<JSONObject?>(null) }
    val writable = model.schema.optBoolean("can_save")
    val readonly = model.schema.items("readonly")
    LazyColumn(contentPadding = PaddingValues(16.dp), verticalArrangement = Arrangement.spacedBy(14.dp)) {
        item { SlScreenTitle(model.schema.text("title")) }
        if (readonly.isNotEmpty()) item {
            SlCard(Modifier.fillMaxWidth()) {
                readonly.forEachIndexed { index, row ->
                    if (index > 0) HorizontalDivider(Modifier.padding(vertical = 10.dp), thickness = 1.dp, color = SlColor.border)
                    val geometry = row.optJSONObject("value")
                    if (NativeGeo.isGeometry(geometry)) {
                        Text(row.text("label"), style = SlTypography.labelMedium, color = SlColor.textMuted)
                        SlOutlineButton(onClick = { readonlyGeometry = geometry }, icon = "map", modifier = Modifier.padding(top = 6.dp)) { Text("Lihat di peta") }
                    } else SlKeyValue(row.text("label"), row.text("value"))
                }
            }
        }
        items(model.fields.filter { it.text("type") != "hidden" }, key = { it.getString("name") }) { field -> NativeField(field, model, writable && !field.optBoolean("disabled")) }
        items(model.inlines) { section -> if (writable && section.optBoolean("can_add")) SlOutlineButton(onClick = { model.addInline(section) }, icon = "plus", modifier = Modifier.fillMaxWidth()) { Text("Tambah ${section.text("label")}") } }
        items(model.schema.items("actions")) { action -> SlOutlineButton(onClick = { model.openAction(action.getString("name")) }, enabled = !model.busy, modifier = Modifier.fillMaxWidth()) { Text(action.text("label")) } }
        items(model.schema.items("workflows")) { workflow -> SlOutlineButton(onClick = { model.openWorkflow(workflow.getString("path")) }, enabled = !model.busy, modifier = Modifier.fillMaxWidth()) { Text(workflow.text("label")) } }
        items(model.schema.items("downloads")) { file -> SlOutlineButton(onClick = { model.openDownload(file) }, enabled = !model.busy, icon = "download", modifier = Modifier.fillMaxWidth()) { Text(file.text("label")) } }
        if ((model.schema.optJSONArray("errors")?.length() ?: 0) > 0) item { SlMessage(model.schema.optJSONArray("errors")?.let { e -> (0 until e.length()).joinToString("\n") { e.optString(it) } }.orEmpty(), true) }
        if (writable) {
            item { SlButton(onClick = { model.save() }, enabled = !model.busy, icon = "check", modifier = Modifier.fillMaxWidth().heightIn(min = 48.dp)) { Text(if (model.actionName == null) "Simpan" else "Jalankan tindakan") } }
            item { SlOutlineButton(onClick = { model.saveDraft() }, enabled = !model.busy, icon = "save", modifier = Modifier.fillMaxWidth()) { Text("Simpan draf di perangkat") } }
        }
        if (model.schema.optBoolean("can_delete")) item { SlButton(onClick = { deleteDialog = true }, kind = SlButtonKind.Danger, icon = "trash", modifier = Modifier.fillMaxWidth()) { Text("Hapus data") } }
        item { Spacer(Modifier.height(24.dp)) }
    }
    readonlyGeometry?.let { geometry -> NativeMapDialog(geometry.toString(), geometry.text("type"), { readonlyGeometry = null }, { readonlyGeometry = null }, readOnly = true) }
    if (deleteDialog) SlDialog(onDismissRequest = { deleteDialog = false }, title = "Hapus data ini?", icon = "trash", text = { Text("Data terkait akan diperiksa oleh server. Penghapusan yang berhasil tidak dapat dibatalkan dari aplikasi.") },
        confirmButton = { SlButton(onClick = { deleteDialog = false; model.delete() }, enabled = !model.busy, kind = SlButtonKind.DangerFill) { Text("Hapus") } },
        dismissButton = { SlTextButton(onClick = { deleteDialog = false }) { Text("Batal") } })
}

@Composable fun NativeField(field: JSONObject, model: AppModel, writable: Boolean) {
    val enabled = writable && !model.busy
    val name = field.getString("name"); val type = field.text("type"); val value = model.values[name].orEmpty()
    val label = field.text("label") + if (field.optBoolean("required")) " *" else ""
    val errors = field.optJSONArray("errors")?.let { (0 until it.length()).joinToString("\n") { i -> it.optString(i) } }.orEmpty()
    val context = LocalContext.current
    var choiceOpen by remember(name) { mutableStateOf(false) }
    var choices by remember(name) { mutableStateOf(field.items("choices")) }
    var lookup by remember(name) { mutableStateOf("") }
    var mapOpen by remember(name) { mutableStateOf(false) }
    Column(Modifier.fillMaxWidth()) {
        when (type) {
            "signature" -> SignatureField(label,value,enabled){model.values[name]=it}
            "boolean" -> Row(Modifier.fillMaxWidth(), verticalAlignment = Alignment.CenterVertically) {
                Text(label, Modifier.weight(1f), style = SlTypography.bodyMedium, fontWeight = FontWeight.W600, color = SlColor.gray800)
                Switch(checked = value.equals("true", true) || value == "on", onCheckedChange = { model.values[name] = it.toString() }, enabled = enabled,
                    colors = SwitchDefaults.colors(checkedTrackColor = SlColor.primary, checkedThumbColor = Color.White, uncheckedTrackColor = SlColor.gray200, uncheckedBorderColor = SlColor.borderStrong, uncheckedThumbColor = Color.White))
            }
            "choice", "multiple" -> {
                val selected = if (type == "multiple") try { JSONArray(value).let { a -> (0 until a.length()).map { a.optString(it) } } } catch (_: Exception) { emptyList() } else listOf(value)
                val text = choices.filter { it.text("value") in selected }.joinToString(", ") { it.text("label") }
                SlSelectBox(label, text.ifBlank { if (value.isNotBlank() && type == "choice") value else "" }, "Pilih…", onClick = { if (enabled) choiceOpen = true }, enabled = enabled)
                if (choiceOpen) SlDialog(onDismissRequest = { choiceOpen = false }, title = field.text("label"), text = {
                    Column {
                        SlTextField(lookup, { lookup = it }, label = null, placeholder = "Cari pilihan", leadingIcon = "search")
                        LaunchedEffect(lookup) {
                            delay(350)
                            if (field.text("lookup").isNotBlank() || (lookup.isNotBlank() && !name.contains('-') && model.screen != "workflow_form")) try {
                                val route = field.text("lookup").takeIf { it.isNotBlank() }?.let { it + "&q=" } ?: (model.formPath + "choices/$name/?q=")
                                val results = model.api.call(route + java.net.URLEncoder.encode(lookup, "UTF-8"))
                                choices = (field.items("choices") + results.items("results")).distinctBy { it.text("value") }
                            } catch (_: Exception) { /* Static choices are searched locally. */ }
                        }
                        LazyColumn(Modifier.heightIn(max = 380.dp).padding(top = 8.dp)) {
                            if (!field.optBoolean("required")) item { SlTextButton(onClick = { model.values[name] = if (type == "multiple") "[]" else ""; if (type == "choice") choiceOpen = false }) { Text("Kosongkan pilihan") } }
                            items(choices.filter { it.text("label").contains(lookup, true) }) { option ->
                                val chosen = option.text("value") in selected
                                Row(Modifier.fillMaxWidth().clip(RoundedCornerShape(SlSize.radiusSm.dp)).background(if (chosen) SlColor.primarySoft else Color.Transparent).clickable {
                                    val v = option.text("value")
                                    model.values[name] = if (type == "multiple") JSONArray(if (v in selected) selected - v else selected + v).toString() else v
                                    if (type == "choice") choiceOpen = false
                                }.padding(horizontal = 10.dp, vertical = 10.dp), verticalAlignment = Alignment.CenterVertically) {
                                    if (type == "multiple") Checkbox(checked = chosen, onCheckedChange = null, colors = CheckboxDefaults.colors(checkedColor = SlColor.primary, uncheckedColor = SlColor.borderStrong))
                                    Text(option.text("label"), Modifier.weight(1f).padding(start = if (type == "multiple") 8.dp else 0.dp), style = SlTypography.bodyMedium, color = SlColor.text)
                                    if (chosen && type == "choice") SlIcon("check", null, tint = SlColor.brand700, size = 18.dp)
                                }
                            }
                        }
                    }
                }, confirmButton = { SlButton(onClick = { choiceOpen = false }) { Text("Selesai") } })
            }
            "objects" -> ObjectListField(field, model, enabled)
            "file" -> {
                AttachmentField(label, name, model, enabled, field.optBoolean("multiple_upload"), field.optInt("maximum_files", 5))
                field.optJSONObject("download")?.let { download ->
                    SlTextButton(onClick = { model.openDownload(download) }, icon = "download") { Text("Buka lampiran tersimpan") }
                }
                if (field.text("accept").contains("audio") || name.contains("voice") || name.contains("suara")) VoiceRecorderButton(name, model, enabled)
            }
            "geometry" -> {
                SlSelectBox(label, if (value.isNotBlank()) "Lokasi/batas bidang sudah diisi" else "", if (enabled) "Pilih di peta" else "Lihat peta", icon = "map", onClick = { mapOpen = true })
                if (mapOpen) NativeMapDialog(value, field.text("geometry_type", "POINT"), { if(enabled) model.values[name] = it; mapOpen = false }, { mapOpen = false },readOnly=!enabled, canClear = !field.optBoolean("required"))
            }
            else -> {
                if (type == "date" || type == "datetime") {
                    // Tampil dd-mm-yyyy (HH:mm), disimpan ISO; sama dengan iOS dateLabel.
                    SlSelectBox(label, if (value.isBlank()) "" else summaryValue(value), if (type == "date") "Pilih tanggal" else "Pilih tanggal dan waktu", icon = "calendar", enabled = enabled, onClick = {
                        val cal = Calendar.getInstance()
                        try { if (value.isNotBlank()) cal.timeInMillis = java.time.LocalDate.parse(value.take(10)).atStartOfDay(java.time.ZoneId.systemDefault()).toInstant().toEpochMilli() } catch (_: Exception) { }
                        DatePickerDialog(context, { _, year, month, day ->
                            val date = "%04d-%02d-%02d".format(year, month + 1, day)
                            if (type == "date") model.values[name] = date
                            else android.app.TimePickerDialog(context, { _, hour, minute ->
                                model.values[name] = java.time.LocalDateTime.of(year, month + 1, day, hour, minute).atZone(java.time.ZoneId.systemDefault()).toOffsetDateTime().toString()
                            }, cal.get(Calendar.HOUR_OF_DAY), cal.get(Calendar.MINUTE), true).show()
                        }, cal.get(Calendar.YEAR), cal.get(Calendar.MONTH), cal.get(Calendar.DAY_OF_MONTH)).show()
                    })
                    if (value.isBlank() && enabled) SlTextButton(onClick = {
                        model.values[name] = if (type == "date") java.time.LocalDate.now().toString()
                        else java.time.OffsetDateTime.now().withSecond(0).withNano(0).toString()
                    }) { Text("Isi tanggal hari ini") }
                    if (!field.optBoolean("required") && value.isNotBlank() && enabled) SlTextButton(onClick = { model.values[name] = "" }) { Text("Kosongkan tanggal") }
                } else SlTextField(value, { model.values[name] = it }, label = label, enabled = enabled,
                    minLines = if (type == "multiline") 4 else 1, singleLine = type != "multiline",
                    isError = errors.isNotBlank(), visualTransformation = if (type == "password") PasswordVisualTransformation() else VisualTransformation.None,
                    keyboardOptions = KeyboardOptions(keyboardType = when(type) { "number" -> KeyboardType.Decimal; "password" -> KeyboardType.Password; else -> KeyboardType.Text }))
            }
        }
        if (field.text("help").isNotBlank()) SlHelp(field.text("help"))
        if (errors.isNotBlank()) SlFieldError(errors)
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
        while (true) { val read = source.read(buffer); if (read < 0) break; count += read; require(count <= 25L*1024*1024) { "Berkas maksimal 25 MB." }; output.write(buffer, 0, read) }
    } }
    } catch (error: Exception) { file.delete(); throw error }
    return file
}

@Composable fun AttachmentField(label: String, name: String, model: AppModel, enabled: Boolean, multiple: Boolean = false, maximum: Int = 5) {
    val context = LocalContext.current
    var photo by remember { mutableStateOf<File?>(null) }
    val chosen = model.attachments.filterKeys { it == name || it.startsWith(name + "\u001f") }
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
    Text(label, style = SlTypography.labelMedium, fontSize = 14.sp, color = SlColor.gray800, modifier = Modifier.padding(bottom = 6.dp))
    Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
        SlOutlineButton(onClick = { pick.launch("*/*") }, enabled = enabled && (!multiple || chosen.size < maximum), icon = "paperclip") { Text("Pilih berkas") }
        SlOutlineButton(onClick = {
            photo = File(File(context.cacheDir, "attachments").apply { mkdirs() }, "${UUID.randomUUID()}.jpg")
            try { camera.launch(FileProvider.getUriForFile(context, "${context.packageName}.files", photo!!)) } catch (_: Exception) { model.error = "Kamera tidak tersedia. Gunakan pilihan berkas." }
        }, enabled = enabled && (!multiple || chosen.size < maximum), icon = "camera") { Text("Kamera") }
    }
    chosen.forEach { (key, file) ->
        Row(Modifier.fillMaxWidth().padding(top = 8.dp).clip(RoundedCornerShape(SlSize.radiusSm.dp)).background(SlColor.surfaceMuted).padding(start = 12.dp), verticalAlignment = Alignment.CenterVertically) {
            SlIcon("paperclip", null, tint = SlColor.textMuted, size = 16.dp)
            Text("${file.extension.uppercase()} · ${file.length()/1024} KB", Modifier.weight(1f).padding(start = 8.dp), style = SlTypography.bodySmall, color = SlColor.text)
            if (enabled) SlTextButton(onClick = { model.attachments.remove(key) }, color = SlColor.danger600) { Text("Lepaskan") }
        }
    }
}

@Composable fun AccountScreen(model: AppModel) {
    var confirmLogout by remember { mutableStateOf(false) }
    var confirmDelete by remember { mutableStateOf(false) }
    var deletePassword by remember { mutableStateOf("") }; var deleteReason by remember { mutableStateOf("") }
    var server by remember { mutableStateOf(model.api.server) }
    var old by remember { mutableStateOf("") }; var new by remember { mutableStateOf("") }; var confirm by remember { mutableStateOf("") }
    LazyColumn(contentPadding = PaddingValues(16.dp), verticalArrangement = Arrangement.spacedBy(14.dp)) {
        item { UnofficialNotice(model) }
        item {
            SlCard(Modifier.fillMaxWidth()) {
                Text("Koneksi sistem", style = SlTypography.titleMedium, color = SlColor.gray950)
                Text("Gunakan alamat HTTPS dari administrator sistem.", style = SlTypography.bodySmall, color = SlColor.textMuted, modifier = Modifier.padding(top = 2.dp, bottom = 10.dp))
                SlTextField(server, { server = it }, label = "Alamat server", keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Uri))
                SlButton(onClick = { model.changeServer(server) }, enabled = !model.busy, icon = "check", modifier = Modifier.padding(top = 12.dp)) { Text("Simpan alamat") }
            }
        }
        if (model.api.hasSession) {
            item {
                SlCard(Modifier.fillMaxWidth()) {
                    Row(verticalAlignment = Alignment.CenterVertically) {
                        val name = model.catalog.optJSONObject("user")?.text("name").orEmpty()
                        Box(Modifier.size(40.dp).clip(RoundedCornerShape(999.dp)).background(SlColor.accent500), contentAlignment = Alignment.Center) {
                            Text(name.split(' ').filter { it.isNotBlank() }.take(2).joinToString("") { it.take(1).uppercase() }, fontFamily = SlFont, fontWeight = FontWeight.W700, fontSize = 14.sp, color = SlColor.chrome)
                        }
                        Spacer(Modifier.width(12.dp))
                        Text(name, style = SlTypography.titleMedium, color = SlColor.gray950)
                    }
                    HorizontalDivider(Modifier.padding(vertical = 14.dp), thickness = 1.dp, color = SlColor.border)
                    Text("Ubah kata sandi", style = SlTypography.titleSmall, color = SlColor.gray950)
                    SlTextField(old, { old = it }, label = "Kata sandi lama", visualTransformation = PasswordVisualTransformation(), modifier = Modifier.padding(top = 10.dp))
                    SlTextField(new, { new = it }, label = "Kata sandi baru", visualTransformation = PasswordVisualTransformation(), modifier = Modifier.padding(top = 12.dp))
                    SlTextField(confirm, { confirm = it }, label = "Ulangi kata sandi baru", visualTransformation = PasswordVisualTransformation(), modifier = Modifier.padding(top = 12.dp))
                    SlOutlineButton(onClick = { model.password(old, new); old = ""; new = ""; confirm = "" }, enabled = !model.busy && old.isNotBlank() && new.isNotBlank() && new == confirm, icon = "lock", modifier = Modifier.padding(top = 12.dp)) { Text("Perbarui kata sandi") }
                }
            }
            item { SlOutlineButton(onClick = { confirmLogout = true }, enabled = !model.busy, icon = "logout", modifier = Modifier.fillMaxWidth()) { Text("Keluar & hapus sesi perangkat") } }
            item { SlButton(onClick = { deletePassword = ""; deleteReason = ""; confirmDelete = true }, enabled = !model.busy, kind = SlButtonKind.Danger, icon = "trash", modifier = Modifier.fillMaxWidth()) { Text("Hapus akun") } }
        }
        item { SlTextButton(onClick = { model.openWorkflow("/portal/privasi/") }, enabled = !model.busy, icon = "external") { Text("Kebijakan privasi") } }
        item { Text("SimLahan ${BuildConfig.VERSION_NAME}", style = SlTypography.labelSmall, color = SlColor.textMuted) }
    }
    if (confirmDelete) SlDialog(
        onDismissRequest = { confirmDelete = false },
        title = "Hapus akun?",
        icon = "trash",
        text = { Column(verticalArrangement = Arrangement.spacedBy(10.dp)) {
            Text("Akun langsung dikunci dan tidak bisa dipakai masuk lagi. Petugas lalu menghapus akun beserta data pribadinya; arsip yang wajib disimpan menurut peraturan tetap disimpan. Data lokal di perangkat ini ikut dihapus.")
            SlTextField(deletePassword, { deletePassword = it }, label = "Kata sandi", visualTransformation = PasswordVisualTransformation())
            SlTextField(deleteReason, { deleteReason = it }, label = "Alasan (opsional)")
        } },
        confirmButton = { SlButton(onClick = { confirmDelete = false; model.deleteAccount(deletePassword, deleteReason); deletePassword = "" }, enabled = deletePassword.isNotBlank(), kind = SlButtonKind.DangerFill) { Text("Kunci & hapus akun") } },
        dismissButton = { SlTextButton(onClick = { confirmDelete = false; deletePassword = "" }) { Text("Batal") } })
    if (confirmLogout) SlDialog(onDismissRequest = { confirmLogout = false }, title = "Keluar dari akun?", icon = "logout", text = { Text("Sesi, draf, dan ${model.outboxCount} laporan yang belum terkirim pada akun ini akan dihapus dari perangkat.") },
        confirmButton = { SlButton(onClick = { confirmLogout = false; model.logout() }) { Text("Keluar & hapus data lokal") } },
        dismissButton = { SlTextButton(onClick = { confirmLogout = false }) { Text("Batal") } })
}
