@file:OptIn(androidx.compose.material3.ExperimentalMaterial3Api::class, androidx.compose.foundation.layout.ExperimentalLayoutApi::class)
package id.web.ptijs.simlahan

import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.text.KeyboardActions
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.outlined.Dns
import androidx.compose.material.icons.outlined.Visibility
import androidx.compose.material.icons.outlined.VisibilityOff
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.autofill.ContentType
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.platform.LocalFocusManager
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
import org.json.JSONObject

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
                    Row(Modifier.fillMaxWidth().clickable(role = Role.Button, onClickLabel = "Ubah server") { model.openAccount() }.heightIn(min = 48.dp).padding(vertical = 6.dp),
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
                    SlButton(onClick = { model.openPage(KAWASAN_PATH, "Peta kawasan") }, kind = SlButtonKind.Accent, icon = "map", modifier = Modifier.fillMaxWidth(), enabled = !model.busy) { Text("Buka peta kawasan") }
                    SlOutlineButton(onClick = { model.openPage("/portal/", "Portal") }, icon = "globe", modifier = Modifier.fillMaxWidth(), enabled = !model.busy) { Text("Lihat lahan & layanan publik") }
                    SlOutlineButton(onClick = { model.openAccount() }, icon = "server", modifier = Modifier.fillMaxWidth()) { Text("Pengaturan koneksi") }
                }
            }
            item {
                SlGroup(title = "Portal") {
                    listOf(
                        Triple("Daftar akun pemohon", "/portal/daftar/", "user"),
                        Triple("Daftar akun investor", "/portal/investasi/daftar/", "trend"),
                        Triple("Lupa kata sandi portal", "/portal/lupa-sandi/", "lock"),
                        Triple("Kebijakan privasi", "/portal/privasi/", "shield"),
                    ).forEach { (label, path, icon) -> SlRow(label, onClick = { model.openPage(path, label) }, icon = icon, enabled = !model.busy) }
                }
            }
        }
    }
}

// ---------------------------------------------------------------- Akun
const val GUIDE_PATH = "/akun/panduan/"
private enum class AccountSheet { PASSWORD, SERVER }

@Composable fun AccountScreen(model: AppModel, route: AccountRoute) {
    var confirmLogout by remember { mutableStateOf(false) }
    var confirmDelete by remember { mutableStateOf(false) }
    var deletePassword by remember { mutableStateOf("") }; var deleteReason by remember { mutableStateOf("") }
    var sheet by remember { mutableStateOf<AccountSheet?>(null) }
    val context = LocalContext.current
    val lockLauncher = rememberLauncherForActivityResult(ActivityResultContracts.StartActivityForResult()) { if (it.resultCode == android.app.Activity.RESULT_OK) model.setLock(!model.lockEnabled) }
    val session = model.session
    val user = model.catalog.optJSONObject("user") ?: JSONObject()
    SlScreen(model, "Akun", large = true, onBack = if (model.canPop(route)) ({ model.goBack() }) else null) { padding ->
        SlContent(model, route, padding, bottom = 32) {
            item("pemberitahuan") { UnofficialNotice(model) }
            if (session) item("profil") {
                Column(Modifier.fillMaxWidth().padding(top = 24.dp), horizontalAlignment = Alignment.CenterHorizontally) {
                    SlAvatar(user.text("name"), 72.dp)
                    Text(user.text("name"), Modifier.padding(top = 12.dp), style = MaterialTheme.typography.titleLarge, color = SlColor.text)
                    val roles = user.optJSONArray("roles")?.let { a -> (0 until a.length()).map { a.optString(it) } }.orEmpty().filter { it.isNotBlank() }
                    if (roles.isNotEmpty()) Text(roles.joinToString(" · "), Modifier.padding(top = 2.dp), style = MaterialTheme.typography.bodyMedium, color = SlColor.textMuted)
                }
            }
            if (session) item("akun") {
                AccountGroup("Akun & keamanan") {
                    if (model.accountType == "applicant") SlRow("Profil pemohon", supporting = "Data diri dan kontak untuk pengajuan", icon = "user", enabled = !model.busy, onClick = { model.openPage("/portal/akun/profil/", "Profil pemohon") })
                    SlRow("Ganti kata sandi", icon = "lock", enabled = !model.busy, onClick = { sheet = AccountSheet.PASSWORD })
                    val lockable = context.hasScreenLock()
                    val toggle = { context.confirmOwner(lockLauncher::launch) { model.setLock(!model.lockEnabled) } }
                    SlRow("Kunci aplikasi", supporting = if (lockable) "Minta sidik jari, wajah, atau PIN saat aplikasi dibuka kembali" else "Pasang PIN atau sidik jari di Setelan ponsel dulu",
                        icon = "shield", enabled = lockable, onClick = toggle, toggled = model.lockEnabled)
                }
            }
            item("aplikasi") {
                AccountGroup("Aplikasi") {
                    if (session && model.isOfficer) SlRow("Panduan peran", supporting = "Langkah kerja sesuai peran Anda", icon = "info", enabled = !model.busy, onClick = { model.openPage(GUIDE_PATH, "Panduan peran") })
                    SlRow("Alamat server", supporting = model.api.server.removePrefix("https://"), icon = "server", enabled = !model.busy, onClick = { sheet = AccountSheet.SERVER })
                    SlRow("Kebijakan privasi", icon = "shield", enabled = !model.busy, onClick = { model.openPage("/portal/privasi/", "Kebijakan privasi") })
                    SlRow("Versi aplikasi", supporting = BuildConfig.VERSION_NAME, icon = "clipboard")
                }
            }
            if (session) item("sesi") {
                AccountGroup(null) {
                    SlRow("Keluar", supporting = "Hapus sesi dan data lokal di ponsel ini", icon = "logout", enabled = !model.busy, onClick = { confirmLogout = true })
                    SlRow("Hapus akun", supporting = "Kunci akun dan minta penghapusan data pribadi", icon = "trash", enabled = !model.busy,
                        iconContainer = MaterialTheme.colorScheme.errorContainer, iconContent = MaterialTheme.colorScheme.onErrorContainer, headlineColor = MaterialTheme.colorScheme.error,
                        onClick = { deletePassword = ""; deleteReason = ""; confirmDelete = true })
                }
            }
        }
    }
    when (sheet) {
        AccountSheet.PASSWORD -> PasswordSheet(model) { sheet = null }
        AccountSheet.SERVER -> ServerSheet(model) { sheet = null }
        null -> Unit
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
        text = { Text(if (model.outboxCount > 0) "${model.outboxCount} laporan yang belum terkirim, sesi, dan draf pada akun ini akan dihapus dari perangkat." else "Sesi dan draf pada akun ini akan dihapus dari perangkat.") },
        confirmButton = { SlDialogButton("Keluar", { confirmLogout = false; model.logout() }, destructive = true) },
        dismissButton = { SlDialogButton("Batal", { confirmLogout = false }) })
}

@Composable private fun AccountGroup(title: String?, rows: @Composable ColumnScope.() -> Unit) = Box(Modifier.padding(top = 24.dp)) { SlGroup(title = title, content = rows) }

/** Lembar bawah untuk pengaturan pendek: judul, isian, dan satu tombol. */
@Composable private fun SettingSheet(title: String, close: () -> Unit, content: @Composable ColumnScope.() -> Unit) =
    ModalBottomSheet(onDismissRequest = close, sheetState = rememberModalBottomSheetState(skipPartiallyExpanded = true), containerColor = MaterialTheme.colorScheme.surfaceContainerLow) {
        Column(Modifier.fillMaxWidth().verticalScroll(rememberScrollState()).imePadding().padding(start = 24.dp, end = 24.dp, bottom = 24.dp), verticalArrangement = Arrangement.spacedBy(12.dp)) {
            Text(title, Modifier.padding(bottom = 4.dp).semantics { heading() }, style = MaterialTheme.typography.titleLarge, color = SlColor.text)
            content()
        }
    }

@Composable private fun PasswordSheet(model: AppModel, close: () -> Unit) {
    var old by remember { mutableStateOf("") }; var new by remember { mutableStateOf("") }; var confirm by remember { mutableStateOf("") }
    val options = KeyboardOptions(keyboardType = KeyboardType.Password)
    SettingSheet("Ganti kata sandi", close) {
        SlTextField(old, { old = it }, label = "Kata sandi lama", visualTransformation = PasswordVisualTransformation(), keyboardOptions = options, modifier = Modifier.semantics { contentType = ContentType.Password })
        SlTextField(new, { new = it }, label = "Kata sandi baru", visualTransformation = PasswordVisualTransformation(), keyboardOptions = options, modifier = Modifier.semantics { contentType = ContentType.NewPassword })
        SlTextField(confirm, { confirm = it }, label = "Ulangi kata sandi baru", visualTransformation = PasswordVisualTransformation(), keyboardOptions = options, modifier = Modifier.semantics { contentType = ContentType.NewPassword },
            isError = confirm.isNotEmpty() && confirm != new, supporting = if (confirm.isNotEmpty() && confirm != new) "Kata sandi belum sama." else null)
        SlButton(onClick = { model.password(old, new); close() }, Modifier.fillMaxWidth(), enabled = !model.busy && old.isNotBlank() && new.isNotBlank() && new == confirm) { Text("Perbarui kata sandi") }
    }
}

@Composable private fun ServerSheet(model: AppModel, close: () -> Unit) {
    var server by remember { mutableStateOf(model.api.server) }
    SettingSheet("Alamat server", close) {
        SlTextField(server, { server = it }, label = "Alamat server", leadingIcon = "server", keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Uri, imeAction = ImeAction.Done),
            supporting = if (model.session) "Mengganti alamat akan mengeluarkan Anda dari akun ini." else "Gunakan alamat HTTPS dari administrator sistem.")
        SlButton(onClick = { model.changeServer(server); close() }, Modifier.fillMaxWidth(), enabled = !model.busy && server.isNotBlank() && server != model.api.server) { Text("Simpan alamat") }
    }
}
