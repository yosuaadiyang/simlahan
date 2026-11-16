@file:OptIn(androidx.compose.material3.ExperimentalMaterial3Api::class)
package id.web.ptijs.simlahan

import android.app.DatePickerDialog
import android.content.Context
import android.content.Intent
import android.net.Uri
import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.SystemBarStyle
import androidx.activity.compose.BackHandler
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.compose.setContent
import androidx.activity.enableEdgeToEdge
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.filled.ArrowBack
import androidx.compose.material.icons.filled.*
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Modifier
import androidx.compose.ui.Alignment
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.text.input.PasswordVisualTransformation
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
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

private val Forest = Color(0xFF0C443B)
private val Lime = Color(0xFFD9EF9B)
private val Paper = Color(0xFFF6F8F4)

class MainActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState); enableSimLahanEdgeToEdge()
        setContent { SimLahanTheme { NativeApp(viewModel()) } }
    }
}

fun ComponentActivity.enableSimLahanEdgeToEdge() {
    // The toolbar behind the transparent status bar is always forest green.
    enableEdgeToEdge(statusBarStyle = SystemBarStyle.dark(android.graphics.Color.TRANSPARENT))
}

@Composable fun SimLahanTheme(content: @Composable () -> Unit) {
    MaterialTheme(colorScheme = lightColorScheme(primary = Forest, secondary = Color(0xFF547A43), tertiary = Color(0xFFB6C86A), background = Paper, surface = Color.White),content=content)
}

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
        topBar = {
            TopAppBar(title = { Column { Text("SimLahan", fontWeight = FontWeight.Bold); Text(when(model.screen) { "records", "form" -> model.selected?.label.orEmpty(); "account" -> "Akun & koneksi"; else -> "Lahan terkelola, kerja terarah" }, style = MaterialTheme.typography.labelSmall, maxLines = 1, overflow = TextOverflow.Ellipsis) } },
                navigationIcon = { if (model.screen !in listOf("home", "login")) IconButton(onClick = { back() }) { Icon(Icons.AutoMirrored.Filled.ArrowBack, "Kembali") } },
                actions = { IconButton(onClick = { model.screen = "account" }, enabled = !model.busy) { Icon(Icons.Default.AccountCircle, "Akun dan pengaturan server") } },
                colors = TopAppBarDefaults.topAppBarColors(containerColor = Forest, titleContentColor = Color.White, actionIconContentColor = Color.White, navigationIconContentColor = Color.White))
        },
        bottomBar = {
            if (model.api.hasSession && model.screen != "form") NavigationBar {
                listOf(Triple("home", "Beranda", Icons.Default.Home), Triple("modules", "Data", Icons.Default.Apps), Triple("field", "Lapangan", Icons.Default.Place), Triple("account", "Akun", Icons.Default.Person)).forEach { (route, title, icon) ->
                    NavigationBarItem(enabled = !model.busy, selected = model.screen == route, onClick = { model.screen = route }, icon = { Icon(icon, title) }, label = { Text(title) })
                }
            }
        },
        floatingActionButton = { if (model.screen == "records" && model.records.optBoolean("can_add")) FloatingActionButton(onClick = { model.edit(null) }, containerColor = Forest, contentColor = Color.White) { Icon(Icons.Default.Add, "Tambah data") } }
    ) { padding ->
        Column(Modifier.padding(padding).fillMaxSize()) {
            if (model.busy) LinearProgressIndicator(Modifier.fillMaxWidth())
            if (model.error.isNotBlank()) Banner(model.error, true) { model.error = "" }
            if (model.notice.isNotBlank()) Banner(model.notice, false) { model.notice = "" }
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
    if (leaving) AlertDialog(onDismissRequest = { leaving = false }, title = { Text("Tinggalkan formulir?") }, text = { Text("Simpan draf bila ingin melanjutkan isian nanti. Draf tetap berada pada perangkat ini.") }, confirmButton = { TextButton(onClick = { model.saveDraft(back = true); leaving = false }) { Text("Simpan draf & kembali") } }, dismissButton = { TextButton(onClick = { leaving = false; model.returnFromForm() }) { Text("Kembali tanpa draf") } })
    model.panoramaFile?.let { file -> NativePanoramaDialog(file, model.panoramaTitle,
        close = { model.panoramaFile = null }, original = { model.panoramaFile = null; model.downloaded = file }) }
    model.downloaded?.let { file -> AlertDialog(onDismissRequest = { model.downloaded = null }, title = { Text("Berkas siap") }, text = { Text("Pilih tempat menyimpan atau bagikan berkas.") },
        confirmButton = { TextButton(onClick = { document.launch(file.name) }) { Text("Simpan ke perangkat") } },
        dismissButton = { TextButton(onClick = {
            val uri = FileProvider.getUriForFile(context, "${context.packageName}.files", file)
            val mime = android.webkit.MimeTypeMap.getSingleton().getMimeTypeFromExtension(file.extension) ?: "application/octet-stream"
            try { context.startActivity(Intent.createChooser(Intent(Intent.ACTION_SEND).apply { type = mime; putExtra(Intent.EXTRA_STREAM, uri); addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION) }, "Bagikan dokumen")); model.downloaded = null }
            catch (_: Exception) { model.error = "Aplikasi berbagi belum tersedia. Gunakan Simpan ke perangkat." }
        }) { Text("Bagikan") } }) }
}

@Composable fun Banner(text: String, failure: Boolean, dismiss: () -> Unit) {
    Row(Modifier.fillMaxWidth().background(if (failure) MaterialTheme.colorScheme.errorContainer else Lime).padding(12.dp), verticalAlignment = Alignment.CenterVertically) {
        Text(text, Modifier.weight(1f), style = MaterialTheme.typography.bodyMedium)
        IconButton(onClick = dismiss) { Icon(Icons.Default.Close, "Tutup pesan") }
    }
}

@Composable fun LoginScreen(model: AppModel) {
    var username by remember { mutableStateOf("") }
    var password by remember { mutableStateOf("") }
    var code by remember { mutableStateOf("") }
    LaunchedEffect(model.otpToken) { if (model.otpToken.isNotBlank()) password = "" }
    LazyColumn(Modifier.fillMaxSize(), contentPadding = PaddingValues(24.dp), verticalArrangement = Arrangement.spacedBy(18.dp)) {
        item { Spacer(Modifier.height(20.dp)); Icon(Icons.Default.Landscape, null, Modifier.size(64.dp), tint = Forest); Text("Selamat datang", style = MaterialTheme.typography.headlineLarge, fontWeight = FontWeight.Bold); Text("Masuk untuk mengelola lahan dan pekerjaan sesuai peran Anda.", color = MaterialTheme.colorScheme.onSurfaceVariant) }
        item { Text(model.api.server, style = MaterialTheme.typography.labelMedium) }
        if (model.otpToken.isBlank()) {
            item { OutlinedTextField(username, { username = it }, label = { Text("Nama pengguna / surel") }, singleLine = true, modifier = Modifier.fillMaxWidth()) }
            item { OutlinedTextField(password, { password = it }, label = { Text("Kata sandi") }, visualTransformation = PasswordVisualTransformation(), singleLine = true, keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Password), modifier = Modifier.fillMaxWidth()) }
        } else item { OutlinedTextField(code, { code = it }, label = { Text("Kode OTP dari surel") }, keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Number), singleLine = true, modifier = Modifier.fillMaxWidth()) }
        item { Button(onClick = { model.login(username, password, code) }, enabled = !model.busy && (model.otpToken.isNotBlank() && code.isNotBlank() || username.isNotBlank() && password.isNotBlank()), modifier = Modifier.fillMaxWidth().heightIn(min = 52.dp)) { Text(if (model.otpToken.isBlank()) "Masuk" else "Verifikasi & masuk") } }
        if (model.otpToken.isNotBlank()) item {
            Text("Kode kedaluwarsa atau ingin memakai akun lain? Ulangi login untuk meminta kode baru.")
            TextButton(onClick = { model.otpToken = ""; code = ""; password = ""; model.error = ""; model.notice = "" }, enabled = !model.busy) { Text("Ulangi login") }
        }
        item { OutlinedButton(onClick = { model.screen = "account" }, modifier = Modifier.fillMaxWidth()) { Text("Pengaturan koneksi") } }
        item { OutlinedButton(onClick = { model.openWorkflow("/portal/") }, modifier = Modifier.fillMaxWidth()) { Text("Lihat lahan & layanan publik") } }
        item { TextButton(onClick = { model.openWorkflow("/portal/daftar/") }) { Text("Daftar akun pemohon") }; TextButton(onClick = { model.openWorkflow("/portal/investasi/daftar/") }) { Text("Daftar akun investor") }; TextButton(onClick = { model.openWorkflow("/portal/lupa-sandi/") }) { Text("Lupa kata sandi portal") }; TextButton(onClick = { model.openWorkflow("/portal/privasi/") }) { Text("Kebijakan privasi") } }
    }
}

@Composable fun ModulesScreen(model: AppModel) {
    var search by remember { mutableStateOf("") }
    val user = model.catalog.optJSONObject("user") ?: JSONObject()
    val available = model.resources.filter { (model.screen != "field" || it.module in listOf("Pusat komando", "Aset lahan")) && (search.isBlank() || "${it.label} ${it.module}".contains(search, true)) }
    LazyColumn(contentPadding = PaddingValues(20.dp), verticalArrangement = Arrangement.spacedBy(12.dp)) {
        item { Card(colors = CardDefaults.cardColors(containerColor = Forest)) { Column(Modifier.padding(22.dp)) {
            Text(if (model.screen == "field") "Kerja lapangan" else "Halo, ${user.text("name", "Pengguna")}", style = MaterialTheme.typography.headlineSmall, color = Color.White, fontWeight = FontWeight.Bold)
            Text(if (model.screen == "field") "Catat temuan, kegiatan, dan kondisi lahan." else "Pilih ruang kerja untuk mulai.", color = Lime, modifier = Modifier.padding(top = 8.dp))
            Text(user.optJSONArray("roles")?.let { (0 until it.length()).joinToString(" · ") { i -> it.optString(i) } }.orEmpty(), color = Color.White, style = MaterialTheme.typography.labelSmall, modifier = Modifier.padding(top = 12.dp))
        } } }
        item { OutlinedTextField(search, { search = it }, label = { Text("Cari menu atau modul") }, leadingIcon = { Icon(Icons.Default.Search, null) }, modifier = Modifier.fillMaxWidth(), singleLine = true) }
        if (model.catalog.optBoolean("has_command")) item { Button(onClick = { model.openCommand() }, modifier = Modifier.fillMaxWidth()) { Text("Pusat komando lapangan") } }
        if (model.screen != "field") items(model.catalog.items("workspaces")) { workspace -> OutlinedCard(onClick = { model.openWorkflow(workspace.getString("path")) }, modifier = Modifier.fillMaxWidth()) { Row(Modifier.padding(18.dp), verticalAlignment = Alignment.CenterVertically) { Icon(Icons.Default.AccountTree, null, tint = Forest); Text(workspace.text("label"), Modifier.padding(start = 14.dp)) } } }
        if (available.isEmpty() && !model.busy) item { Text("Belum ada menu yang tersedia untuk akun ini. Hubungi administrator untuk memeriksa hak akses."); TextButton(onClick = { model.loadCatalog() }) { Text("Muat ulang menu") } }
        for ((module, entries) in available.groupBy { it.module }) {
            item { Text(module.uppercase(), style = MaterialTheme.typography.labelMedium, color = Forest, fontWeight = FontWeight.Bold, modifier = Modifier.padding(top = 12.dp)) }
            items(entries, key = { it.key }) { entry -> ElevatedCard(onClick = { model.open(entry) }, modifier = Modifier.fillMaxWidth()) {
                Row(Modifier.padding(18.dp), verticalAlignment = Alignment.CenterVertically) { Icon(if (module == "Pusat komando") Icons.Default.Explore else Icons.Default.FolderOpen, null, tint = Forest); Text(entry.label, Modifier.weight(1f).padding(horizontal = 14.dp), style = MaterialTheme.typography.titleMedium); Icon(Icons.Default.ChevronRight, null) }
            } }
        }
        item { Spacer(Modifier.height(24.dp)) }
    }
}

@Composable fun RecordsScreen(model: AppModel) {
    var query by remember(model.selected?.key) { mutableStateOf(model.query) }
    LaunchedEffect(query) { delay(450); snapshotFlow { model.busy }.first { !it }; if (query != model.query) model.search(query) }
    LazyColumn(contentPadding = PaddingValues(20.dp), verticalArrangement = Arrangement.spacedBy(12.dp)) {
        item { OutlinedTextField(query, { query = it }, enabled = !model.busy, label = { Text("Cari data") }, modifier = Modifier.fillMaxWidth(), leadingIcon = { Icon(Icons.Default.Search, null) }, singleLine = true) }
        item { Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween) { Text("${model.records.optInt("count")} data", style = MaterialTheme.typography.labelLarge); TextButton(onClick = { model.search(query, model.page) }, enabled = !model.busy) { Text("Segarkan") } } }
        items(model.records.items("results"), key = { it.getString("id") }) { record -> ElevatedCard(onClick = { model.edit(record.getString("id")) }, modifier = Modifier.fillMaxWidth()) { Column(Modifier.padding(18.dp)) { Text(record.text("title"), fontWeight = FontWeight.SemiBold); val values = record.optJSONArray("values"); Text(values?.let { array -> (0 until array.length()).map { i -> array.opt(i).let { value -> if (value is JSONObject && NativeGeo.isGeometry(value)) "Lokasi/batas bidang" else value.toString() } }.filter { it.isNotBlank() }.joinToString(" · ") }.orEmpty(), color = MaterialTheme.colorScheme.onSurfaceVariant, style = MaterialTheme.typography.bodySmall, modifier = Modifier.padding(top = 6.dp)) } } }
        if (model.records.items("results").isEmpty() && !model.busy) item { Text("Data belum tersedia. Gunakan pencarian lain atau tambahkan data jika Anda memiliki izin.") }
        item { Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween, verticalAlignment = Alignment.CenterVertically) { TextButton(onClick = { model.search(query, model.page - 1) }, enabled = model.page > 1 && !model.busy) { Text("Sebelumnya") }; Text("Hal. ${model.page}"); TextButton(onClick = { model.search(query, model.page + 1) }, enabled = model.records.optBoolean("has_next") && !model.busy) { Text("Berikutnya") } } }
        item { Spacer(Modifier.height(70.dp)) }
    }
}

@Composable fun FormScreen(model: AppModel) {
    var deleteDialog by remember { mutableStateOf(false) }
    var readonlyGeometry by remember { mutableStateOf<JSONObject?>(null) }
    val writable = model.schema.optBoolean("can_save")
    LazyColumn(contentPadding = PaddingValues(20.dp), verticalArrangement = Arrangement.spacedBy(14.dp)) {
        item { Text(model.schema.text("title"), style = MaterialTheme.typography.headlineSmall, fontWeight = FontWeight.Bold) }
        items(model.schema.items("readonly")) { row -> Column {
            Text(row.text("label"), style = MaterialTheme.typography.labelMedium, color = Forest)
            val geometry = row.optJSONObject("value")
            if (NativeGeo.isGeometry(geometry)) OutlinedButton(onClick = { readonlyGeometry = geometry }) { Text("Lihat di peta") }
            else Text(row.text("value"))
        } }
        items(model.fields.filter { it.text("type") != "hidden" }, key = { it.getString("name") }) { field -> NativeField(field, model, writable && !field.optBoolean("disabled")) }
        items(model.inlines) { section -> if (writable && section.optBoolean("can_add")) OutlinedButton(onClick = { model.addInline(section) }, modifier = Modifier.fillMaxWidth()) { Icon(Icons.Default.Add, null); Text("Tambah ${section.text("label")}") } }
        items(model.schema.items("actions")) { action -> OutlinedButton(onClick = { model.openAction(action.getString("name")) }, enabled = !model.busy, modifier = Modifier.fillMaxWidth()) { Text(action.text("label")) } }
        items(model.schema.items("workflows")) { workflow -> OutlinedButton(onClick={model.openWorkflow(workflow.getString("path"))},enabled=!model.busy,modifier=Modifier.fillMaxWidth()){Text(workflow.text("label"))} }
        items(model.schema.items("downloads")) { file -> OutlinedButton(onClick={model.openDownload(file)},enabled=!model.busy,modifier=Modifier.fillMaxWidth()){Text(file.text("label"))} }
        if ((model.schema.optJSONArray("errors")?.length() ?: 0) > 0) item { Text(model.schema.optJSONArray("errors")?.toString().orEmpty(), color = MaterialTheme.colorScheme.error) }
        if (writable) {
            item { Button(onClick = { model.save() }, enabled = !model.busy, modifier = Modifier.fillMaxWidth().heightIn(min = 52.dp)) { Icon(Icons.Default.Save, null); Text(if (model.actionName == null) "Simpan" else "Jalankan tindakan", Modifier.padding(start = 10.dp)) } }
            item { OutlinedButton(onClick = { model.saveDraft() }, enabled = !model.busy, modifier = Modifier.fillMaxWidth()) { Text("Simpan draf di perangkat") } }
        }
        if (model.schema.optBoolean("can_delete")) item { TextButton(onClick = { deleteDialog = true }, modifier = Modifier.fillMaxWidth(), colors = ButtonDefaults.textButtonColors(contentColor = MaterialTheme.colorScheme.error)) { Text("Hapus data") } }
        item { Spacer(Modifier.height(24.dp)) }
    }
    readonlyGeometry?.let { geometry -> NativeMapDialog(geometry.toString(), geometry.text("type"), { readonlyGeometry = null }, { readonlyGeometry = null }, readOnly = true) }
    if (deleteDialog) AlertDialog(onDismissRequest = { deleteDialog = false }, title = { Text("Hapus data ini?") }, text = { Text("Data terkait akan diperiksa oleh server. Penghapusan yang berhasil tidak dapat dibatalkan dari aplikasi.") }, confirmButton = { TextButton(onClick = { deleteDialog = false; model.delete() }, enabled = !model.busy) { Text("Hapus") } }, dismissButton = { TextButton(onClick = { deleteDialog = false }) { Text("Batal") } })
}

@Composable fun NativeField(field: JSONObject, model: AppModel, writable: Boolean) {
    val enabled = writable && !model.busy
    val name = field.getString("name"); val type = field.text("type"); val value = model.values[name].orEmpty()
    val label = field.text("label") + if (field.optBoolean("required")) " *" else ""
    val errors = field.optJSONArray("errors")?.let { (0 until it.length()).joinToString("\n") { i -> it.optString(i) } }.orEmpty()
    val context = LocalContext.current
    val scope = rememberCoroutineScope()
    var choiceOpen by remember(name) { mutableStateOf(false) }
    var choices by remember(name) { mutableStateOf(field.items("choices")) }
    var lookup by remember(name) { mutableStateOf("") }
    var mapOpen by remember(name) { mutableStateOf(false) }
    Column(Modifier.fillMaxWidth()) {
        when (type) {
            "signature" -> SignatureField(label,value,enabled){model.values[name]=it}
            "boolean" -> Row(Modifier.fillMaxWidth(), verticalAlignment = Alignment.CenterVertically) { Text(label, Modifier.weight(1f)); Switch(checked = value.equals("true", true) || value == "on", onCheckedChange = { model.values[name] = it.toString() }, enabled = enabled) }
            "choice", "multiple" -> {
                val selected = if (type == "multiple") try { JSONArray(value).let { a -> (0 until a.length()).map { a.optString(it) } } } catch (_: Exception) { emptyList() } else listOf(value)
                val text = choices.filter { it.text("value") in selected }.joinToString(", ") { it.text("label") }
                OutlinedCard(onClick = { if (enabled) choiceOpen = true }, modifier = Modifier.fillMaxWidth()) { Column(Modifier.padding(16.dp)) { Text(label, style = MaterialTheme.typography.labelMedium); Text(text.ifBlank { if (value.isNotBlank() && type == "choice") value else "Pilih…" }, Modifier.padding(top = 6.dp)) } }
                if (choiceOpen) AlertDialog(onDismissRequest = { choiceOpen = false }, title = { Text(field.text("label")) }, text = {
                    Column {
                        OutlinedTextField(lookup, { lookup = it }, label = { Text("Cari pilihan") }, singleLine = true)
                        LaunchedEffect(lookup) {
                            delay(350)
                            if (field.text("lookup").isNotBlank() || (lookup.isNotBlank() && !name.contains('-') && model.screen != "workflow_form")) try {
                                val route = field.text("lookup").takeIf { it.isNotBlank() }?.let { it + "&q=" } ?: (model.formPath + "choices/$name/?q=")
                                val results = model.api.call(route + java.net.URLEncoder.encode(lookup, "UTF-8"))
                                choices = (field.items("choices") + results.items("results")).distinctBy { it.text("value") }
                            } catch (_: Exception) { /* Static choices are searched locally. */ }
                        }
                        LazyColumn(Modifier.heightIn(max = 380.dp)) {
                            if (!field.optBoolean("required")) item { TextButton(onClick = { model.values[name] = if (type == "multiple") "[]" else ""; if (type == "choice") choiceOpen = false }) { Text("Kosongkan pilihan") } }
                            items(choices.filter { it.text("label").contains(lookup, true) }) { option ->
                                Row(Modifier.fillMaxWidth().clickable {
                                    val v = option.text("value")
                                    model.values[name] = if (type == "multiple") JSONArray(if (v in selected) selected - v else selected + v).toString() else v
                                    if (type == "choice") choiceOpen = false
                                }.padding(10.dp), verticalAlignment = Alignment.CenterVertically) {
                                    if (type == "multiple") Checkbox(checked = option.text("value") in selected, onCheckedChange = null)
                                    Text(option.text("label"))
                                }
                            }
                        }
                    }
                }, confirmButton = { TextButton(onClick = { choiceOpen = false }) { Text("Selesai") } })
            }
            "objects" -> ObjectListField(field, model, enabled)
            "file" -> {
                AttachmentField(label, name, model, enabled, field.optBoolean("multiple_upload"), field.optInt("maximum_files", 5))
                field.optJSONObject("download")?.let { download ->
                    TextButton(onClick = { model.openDownload(download) }) { Text("Buka lampiran tersimpan") }
                }
                if (field.text("accept").contains("audio") || name.contains("voice") || name.contains("suara")) VoiceRecorderButton(name, model, enabled)
            }
            "geometry" -> {
                OutlinedButton(onClick = { mapOpen = true }, modifier = Modifier.fillMaxWidth()) { Icon(Icons.Default.Place, null); Text("$label — ${if(enabled) "pilih di peta" else "lihat peta"}") }
                if (value.isNotBlank()) Text("Lokasi/batas bidang sudah diisi.", style = MaterialTheme.typography.labelMedium)
                if (mapOpen) NativeMapDialog(value, field.text("geometry_type", "POINT"), { if(enabled) model.values[name] = it; mapOpen = false }, { mapOpen = false },readOnly=!enabled, canClear = !field.optBoolean("required"))
            }
            else -> {
                if (type == "date" || type == "datetime") {
                    OutlinedButton(onClick = {
                        val cal = Calendar.getInstance()
                        try { if (value.isNotBlank()) cal.timeInMillis = java.time.LocalDate.parse(value.take(10)).atStartOfDay(java.time.ZoneId.systemDefault()).toInstant().toEpochMilli() } catch (_: Exception) { }
                        DatePickerDialog(context, { _, year, month, day ->
                            val date = "%04d-%02d-%02d".format(year, month + 1, day)
                            if (type == "date") model.values[name] = date
                            else android.app.TimePickerDialog(context, { _, hour, minute ->
                                model.values[name] = java.time.LocalDateTime.of(year, month + 1, day, hour, minute).atZone(java.time.ZoneId.systemDefault()).toOffsetDateTime().toString()
                            }, cal.get(Calendar.HOUR_OF_DAY), cal.get(Calendar.MINUTE), true).show()
                        }, cal.get(Calendar.YEAR), cal.get(Calendar.MONTH), cal.get(Calendar.DAY_OF_MONTH)).show()
                    }, enabled = enabled, modifier = Modifier.fillMaxWidth()) { Text("$label: ${value.ifBlank { "Pilih tanggal dan waktu" }}") }
                    if (!field.optBoolean("required") && value.isNotBlank() && enabled) TextButton(onClick = { model.values[name] = "" }) { Text("Kosongkan tanggal") }
                } else OutlinedTextField(value, { model.values[name] = it }, label = { Text(label) }, enabled = enabled,
                    modifier = Modifier.fillMaxWidth(), minLines = if (type == "multiline") 3 else 1, singleLine = type != "multiline",
                    isError = errors.isNotBlank(), visualTransformation = if (type == "password") PasswordVisualTransformation() else androidx.compose.ui.text.input.VisualTransformation.None,
                    keyboardOptions = KeyboardOptions(keyboardType = when(type) { "number" -> KeyboardType.Decimal; "password" -> KeyboardType.Password; else -> KeyboardType.Text }))
            }
        }
        if (field.text("help").isNotBlank()) Text(field.text("help"), style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant, modifier = Modifier.padding(top = 4.dp))
        if (errors.isNotBlank()) Text(errors, color = MaterialTheme.colorScheme.error, style = MaterialTheme.typography.bodySmall)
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
    Text(label, style = MaterialTheme.typography.labelLarge)
    Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
        OutlinedButton(onClick = { pick.launch("*/*") }, enabled = enabled && (!multiple || chosen.size < maximum)) { Icon(Icons.Default.AttachFile, null); Text("Pilih berkas") }
        OutlinedButton(onClick = {
            photo = File(File(context.cacheDir, "attachments").apply { mkdirs() }, "${UUID.randomUUID()}.jpg")
            try { camera.launch(FileProvider.getUriForFile(context, "${context.packageName}.files", photo!!)) } catch (_: Exception) { model.error = "Kamera tidak tersedia. Gunakan pilihan berkas." }
        }, enabled = enabled && (!multiple || chosen.size < maximum)) { Icon(Icons.Default.PhotoCamera, "Ambil foto") }
    }
    chosen.forEach { (key, file) -> Row(verticalAlignment = Alignment.CenterVertically) { Text("${file.extension.uppercase()} · ${file.length()/1024} KB", Modifier.weight(1f)); if (enabled) TextButton(onClick = { model.attachments.remove(key) }) { Text("Lepaskan") } } }
}

@Composable fun AccountScreen(model: AppModel) {
    var confirmLogout by remember { mutableStateOf(false) }
    var confirmDelete by remember { mutableStateOf(false) }
    var deletePassword by remember { mutableStateOf("") }; var deleteReason by remember { mutableStateOf("") }
    var server by remember { mutableStateOf(model.api.server) }
    var old by remember { mutableStateOf("") }; var new by remember { mutableStateOf("") }; var confirm by remember { mutableStateOf("") }
    LazyColumn(contentPadding = PaddingValues(24.dp), verticalArrangement = Arrangement.spacedBy(16.dp)) {
        item { Text("Koneksi sistem", style = MaterialTheme.typography.titleLarge, fontWeight = FontWeight.Bold); Text("Gunakan alamat HTTPS dari administrator instansi.") }
        item { OutlinedTextField(server, { server = it }, label = { Text("Alamat server") }, singleLine = true, modifier = Modifier.fillMaxWidth(), keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Uri)) }
        item { Button(onClick = { model.changeServer(server) }, enabled = !model.busy) { Text("Simpan alamat") } }
        if (model.api.hasSession) {
            item { HorizontalDivider(); Text(model.catalog.optJSONObject("user")?.text("name").orEmpty(), style = MaterialTheme.typography.titleLarge); Text("Ubah kata sandi", fontWeight = FontWeight.Bold) }
            item { OutlinedTextField(old, { old = it }, label = { Text("Kata sandi lama") }, visualTransformation = PasswordVisualTransformation(), modifier = Modifier.fillMaxWidth(), singleLine = true) }
            item { OutlinedTextField(new, { new = it }, label = { Text("Kata sandi baru") }, visualTransformation = PasswordVisualTransformation(), modifier = Modifier.fillMaxWidth(), singleLine = true) }
            item { OutlinedTextField(confirm, { confirm = it }, label = { Text("Ulangi kata sandi baru") }, visualTransformation = PasswordVisualTransformation(), modifier = Modifier.fillMaxWidth(), singleLine = true) }
            item { OutlinedButton(onClick = { model.password(old, new); old = ""; new = ""; confirm = "" }, enabled = !model.busy && old.isNotBlank() && new.isNotBlank() && new == confirm) { Text("Perbarui kata sandi") } }
            item { OutlinedButton(onClick = { confirmLogout = true }, enabled = !model.busy, modifier = Modifier.fillMaxWidth()) { Text("Keluar & hapus sesi perangkat") } }
            item { TextButton(onClick = { deletePassword = ""; deleteReason = ""; confirmDelete = true }, enabled = !model.busy) { Text("Hapus akun", color = MaterialTheme.colorScheme.error) } }
        }
        item { TextButton(onClick = { model.openWorkflow("/portal/privasi/") }, enabled = !model.busy) { Text("Kebijakan privasi") } }
        item { Text("SimLahan ${BuildConfig.VERSION_NAME}", style = MaterialTheme.typography.labelSmall) }
    }
    if (confirmDelete) AlertDialog(
        onDismissRequest = { confirmDelete = false },
        title = { Text("Hapus akun?") },
        text = { Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
            Text("Akun langsung dikunci dan tidak bisa dipakai masuk lagi. Petugas lalu menghapus akun beserta data pribadinya; arsip yang wajib disimpan menurut peraturan tetap disimpan. Data lokal di perangkat ini ikut dihapus.")
            OutlinedTextField(deletePassword, { deletePassword = it }, label = { Text("Kata sandi") }, visualTransformation = PasswordVisualTransformation(), singleLine = true, modifier = Modifier.fillMaxWidth())
            OutlinedTextField(deleteReason, { deleteReason = it }, label = { Text("Alasan (opsional)") }, modifier = Modifier.fillMaxWidth())
        } },
        confirmButton = { TextButton(onClick = { confirmDelete = false; model.deleteAccount(deletePassword, deleteReason); deletePassword = "" }, enabled = deletePassword.isNotBlank()) { Text("Kunci & hapus akun", color = MaterialTheme.colorScheme.error) } },
        dismissButton = { TextButton(onClick = { confirmDelete = false; deletePassword = "" }) { Text("Batal") } })
    if (confirmLogout) AlertDialog(onDismissRequest = { confirmLogout = false }, title = { Text("Keluar dari akun?") }, text = { Text("Sesi, draf, dan ${model.outboxCount} laporan yang belum terkirim pada akun ini akan dihapus dari perangkat.") }, confirmButton = { TextButton(onClick = { confirmLogout = false; model.logout() }) { Text("Keluar & hapus data lokal") } }, dismissButton = { TextButton(onClick = { confirmLogout = false }) { Text("Batal") } })

}
