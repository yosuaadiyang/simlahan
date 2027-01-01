@file:OptIn(androidx.compose.material3.ExperimentalMaterial3Api::class, androidx.compose.foundation.layout.ExperimentalLayoutApi::class)
package id.web.ptijs.simlahan

import android.content.Context
import android.net.Uri
import androidx.activity.compose.BackHandler
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.LazyListScope
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.lazy.rememberLazyListState
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.selection.toggleable
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.outlined.InsertDriveFile
import androidx.compose.material.icons.outlined.AttachFile
import androidx.compose.material.icons.outlined.Close
import androidx.compose.material.icons.outlined.Image
import androidx.compose.material.icons.outlined.PhotoCamera
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.semantics.clearAndSetSemantics
import androidx.compose.ui.semantics.heading
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.text.input.PasswordVisualTransformation
import androidx.compose.ui.text.input.VisualTransformation
import androidx.compose.ui.unit.dp
import androidx.core.content.FileProvider
import java.io.File
import java.time.Instant
import java.time.LocalDate
import java.time.LocalDateTime
import java.time.OffsetDateTime
import java.time.ZoneId
import java.time.ZoneOffset
import java.util.UUID
import kotlinx.coroutines.delay
import kotlinx.coroutines.flow.filter
import kotlinx.coroutines.flow.first
import org.json.JSONArray
import org.json.JSONObject

/** Formulir layar penuh: data, layanan bertahap, atau laporan lapangan. */
@Composable fun FormScreen(model: AppModel, form: FormRoute) {
    // Gerakan kembali saat ada isian atau kiriman berjalan tidak boleh membuang isian diam-diam.
    BackHandler(model.busy || form.edited) { model.goBack() }
    when {
        !form.hasContent -> SlScreen(model, form.resource?.label.orEmpty(), onBack = { model.goBack() }, closeIcon = true) { padding ->
            Box(Modifier.fillMaxSize().padding(top = padding.calculateTopPadding())) {
                if (form.failure.isBlank()) SlSkeleton() else SlEmptyState("info", "Belum bisa dibuka", form.failure) { SlButton(onClick = { model.refresh(form) }, kind = SlButtonKind.Accent) { Text("Coba lagi") } }
            }
        }
        form.kind == FormRoute.Kind.RECORD -> RecordForm(model, form)
        form.steps.isNotEmpty() -> StepsForm(model, form)
        else -> PageForm(model, form)
    }
}

/** Tombol utama tetap di bawah, di atas papan ketik. */
@Composable private fun FormBar(content: @Composable RowScope.() -> Unit) = Surface(color = MaterialTheme.colorScheme.surfaceContainer) {
    Row(Modifier.fillMaxWidth().navigationBarsPadding().imePadding().padding(horizontal = 16.dp, vertical = 12.dp), horizontalArrangement = Arrangement.spacedBy(12.dp), content = content)
}

private fun contentInset(padding: PaddingValues, side: androidx.compose.ui.unit.Dp) = PaddingValues(start = side, end = side, top = padding.calculateTopPadding() + 8.dp, bottom = padding.calculateBottomPadding() + 24.dp)

/** Kolom isian selebar yang nyaman di tablet; gulir ke isian pertama yang salah. */
@Composable private fun FormList(padding: PaddingValues, form: FormRoute, shown: List<JSONObject>, offset: Int, content: LazyListScope.() -> Unit) {
    val list = rememberLazyListState()
    val wrong = shown.indexOfFirst { (it.optJSONArray("errors")?.length() ?: 0) > 0 }
    LaunchedEffect(form.fields) { if (wrong >= 0) list.animateScrollToItem(wrong + offset) }
    BoxWithConstraints(Modifier.fillMaxSize(), contentAlignment = Alignment.TopCenter) {
        LazyColumn(Modifier.fillMaxSize().testTag("isian"), state = list, contentPadding = contentInset(padding, maxOf(16.dp, (maxWidth - 720.dp) / 2)), verticalArrangement = Arrangement.spacedBy(16.dp), content = content)
    }
}

private fun LazyListScope.fieldItems(model: AppModel, form: FormRoute, fields: List<JSONObject>, writable: Boolean = true) =
    items(fields, key = { "field:" + it.getString("name") }) { field -> NativeField(field, form, model, writable && !field.optBoolean("disabled")) }

@Composable private fun FormErrors(form: FormRoute) {
    val errors = form.schema.optJSONArray("errors") ?: return
    if (errors.length() > 0) SlMessage((0 until errors.length()).joinToString("\n") { errors.optString(it) }, true)
}

@Composable private fun RecordForm(model: AppModel, form: FormRoute) {
    val writable = form.schema.optBoolean("can_save")
    val action = form.actionName != null
    val title = when { action -> form.title; form.recordId == null -> "Tambah ${form.resource?.label.orEmpty().lowercase()}"; else -> "Ubah data" }
    SlScreen(model, title, onBack = { model.goBack() }, closeIcon = true, actions = {
        if (writable) TextButton(onClick = { model.save(form) }, enabled = !model.busy) { Text(if (action) "Jalankan" else "Simpan", style = MaterialTheme.typography.labelLarge) }
    }) { padding ->
        val fields = form.fields.filter { it.text("type") != "hidden" }
        val readonly = if (form.recordId == null || action) form.schema.items("readonly") else emptyList()
        FormList(padding, form, fields, 1) {
            item("kepala") {
                Column(verticalArrangement = Arrangement.spacedBy(12.dp)) {
                    FormErrors(form)
                    if (form.recordId != null && !action) Text(form.title, style = MaterialTheme.typography.titleLarge, color = SlColor.text, modifier = Modifier.semantics { heading() })
                    if (readonly.isNotEmpty()) SlGroup { readonly.forEach { row -> SlRow(row.text("value").ifBlank { "–" }, overline = row.text("label")) } }
                }
            }
            fieldItems(model, form, fields, writable)
            val addable = form.inlines.filter { writable && it.optBoolean("can_add") }
            if (addable.isNotEmpty()) item("tambah") {
                Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
                    addable.forEach { section -> SlOutlineButton(onClick = { form.addInline(section) }, icon = "plus", modifier = Modifier.fillMaxWidth()) { Text("Tambah ${section.text("label")}") } }
                }
            }
        }
    }
}

@Composable private fun SubmitButton(model: AppModel, form: FormRoute, modifier: Modifier = Modifier) =
    SlButton(onClick = { model.submit(form) }, enabled = !model.busy, kind = if (form.emergency) SlButtonKind.DangerFill else SlButtonKind.Primary, icon = if (form.emergency) "sos" else "send", modifier = modifier.heightIn(min = 52.dp)) {
        Text(form.schema.text("button").ifBlank { form.title }.ifBlank { "Kirim" })
    }

@Composable private fun PageForm(model: AppModel, form: FormRoute) {
    SlScreen(model, form.title.ifBlank { "Lengkapi isian" }, onBack = { model.goBack() }, closeIcon = true, bottomBar = { FormBar { SubmitButton(model, form, Modifier.weight(1f)) } }) { padding ->
        val fields = form.visibleFields
        FormList(padding, form, fields, 1) {
            item("galat") { FormErrors(form) }
            fieldItems(model, form, fields)
            val extras = form.schema.items("extras")
            if (extras.isNotEmpty()) item("samping") { FormExtras(model, form, extras) }
        }
    }
}

/** Formulir pendek (balas pesan, batalkan, unggah satu berkas) sebagai lembar bawah. */
@Composable fun FormSheet(model: AppModel, form: FormRoute) {
    val state = rememberModalBottomSheetState(skipPartiallyExpanded = true, confirmValueChange = { it != SheetValue.Hidden || !model.busy && !form.edited })
    ModalBottomSheet(onDismissRequest = { model.closeSheet() }, sheetState = state, containerColor = MaterialTheme.colorScheme.surfaceContainerLow, modifier = Modifier.testTag("lembar.formulir")) {
        Column(Modifier.fillMaxWidth().verticalScroll(rememberScrollState()).padding(start = 16.dp, end = 16.dp, bottom = 16.dp), verticalArrangement = Arrangement.spacedBy(16.dp)) {
            Row(verticalAlignment = Alignment.CenterVertically) {
                Text(form.title, Modifier.weight(1f).padding(start = 4.dp).semantics { heading() }, style = MaterialTheme.typography.titleLarge, color = SlColor.text)
                IconButton(onClick = { model.closeSheet() }, enabled = !model.busy) { Icon(Icons.Outlined.Close, "Tutup") }
            }
            if (model.busy) LinearProgressIndicator(Modifier.fillMaxWidth())
            FormErrors(form)
            // Pesan galat di layar belakang tertutup lembar ini, jadi ditampilkan juga di sini.
            if (model.error.isNotBlank()) SlMessage(model.error, true)
            form.visibleFields.forEach { field -> NativeField(field, form, model, !field.optBoolean("disabled")) }
            val extras = form.schema.items("extras")
            if (extras.isNotEmpty()) FormExtras(model, form, extras)
            SubmitButton(model, form, Modifier.fillMaxWidth())
        }
    }
}

@Composable private fun FormExtras(model: AppModel, form: FormRoute, extras: List<JSONObject>) = Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
    extras.forEach { extra ->
        SlOutlineButton(onClick = { model.runExtra(form, extra) }, enabled = !model.busy, icon = if (extra.text("attach").isBlank()) "download" else "paperclip", modifier = Modifier.fillMaxWidth()) {
            Text(extra.text("label").ifBlank { extra.text("title") })
        }
    }
}

/** Formulir panjang yang dibagi server menjadi langkah (LoI): satu langkah per layar, diakhiri ringkasan. */
@Composable private fun StepsForm(model: AppModel, form: FormRoute) {
    val steps = form.steps
    val index = form.step.coerceIn(0, steps.lastIndex)
    val step = steps[index]
    val last = index == steps.lastIndex
    SlScreen(model, form.title, onBack = { model.goBack() }, closeIcon = true, bottomBar = {
        FormBar {
            if (index > 0) SlOutlineButton(onClick = { model.openStep(form, index - 1) }, enabled = !model.busy, modifier = Modifier.heightIn(min = 52.dp)) { Text("Kembali") }
            SlButton(onClick = { if (last) model.submit(form) else model.nextStep(form) }, enabled = !model.busy, icon = if (last) "send" else null, modifier = Modifier.weight(1f).heightIn(min = 52.dp)) {
                Text(if (last) form.title else "Lanjut")
            }
        }
    }) { padding ->
        val extras = form.schema.items("extras").filter { it.optInt("step", -1) == index }
        val (files, inputs) = form.stepFields(step).partition { it.text("type") == "file" && extras.isNotEmpty() }
        // Tiap langkah mulai dari atas.
        key(index) {
            FormList(padding, form, inputs, 1 + if (last) steps.size - 1 else 0) {
                item("kepala") {
                    Column(Modifier.testTag("langkah")) {
                        Row(Modifier.fillMaxWidth().clearAndSetSemantics { }, horizontalArrangement = Arrangement.spacedBy(4.dp)) {
                            steps.indices.forEach { i -> Box(Modifier.weight(1f).height(4.dp).clip(RoundedCornerShape(2.dp)).background(if (i <= index) SlColor.primary else MaterialTheme.colorScheme.surfaceContainerHighest)) }
                        }
                        Text("Langkah ${index + 1} dari ${steps.size}: ${step.text("title")}", Modifier.padding(top = 12.dp), style = MaterialTheme.typography.labelLarge, color = SlColor.primary)
                        Text(step.text("heading").ifBlank { step.text("title") }, Modifier.padding(top = 4.dp).semantics { heading() }, style = MaterialTheme.typography.headlineSmall, color = SlColor.text)
                        if (step.text("intro").isNotBlank()) Text(step.text("intro"), Modifier.padding(top = 4.dp), style = MaterialTheme.typography.bodyMedium, color = SlColor.textMuted)
                    }
                }
                if (last) items(steps.dropLast(1).withIndex().toList(), key = { "ringkas:${it.index}" }) { (i, item) -> StepReview(model, form, item) { model.openStep(form, i) } }
                fieldItems(model, form, inputs)
                // Unduhan mendahului isian berkas: surat diunduh, ditandatangani, lalu dilampirkan.
                if (extras.isNotEmpty()) item("samping") { FormExtras(model, form, extras) }
                fieldItems(model, form, files)
            }
        }
    }
}

/** Ringkasan satu langkah pada langkah terakhir; isian kosong tidak ditampilkan. */
@Composable private fun StepReview(model: AppModel, form: FormRoute, step: JSONObject, edit: () -> Unit) {
    val rows = form.stepFields(step).mapNotNull { field -> form.answer(field).takeIf { it.isNotBlank() }?.let { field.text("label") to it } }
    SlGroup {
        Row(Modifier.fillMaxWidth().padding(start = 16.dp, end = 4.dp), verticalAlignment = Alignment.CenterVertically) {
            Text(step.text("title"), Modifier.weight(1f).semantics { heading() }, style = MaterialTheme.typography.titleMedium, color = SlColor.text)
            SlTextButton(onClick = edit, enabled = !model.busy) { Text("Ubah") }
        }
        Column(Modifier.padding(start = 16.dp, end = 16.dp, bottom = 12.dp), verticalArrangement = Arrangement.spacedBy(10.dp)) {
            if (rows.isEmpty()) Text("Belum ada isian.", style = MaterialTheme.typography.bodyMedium, color = SlColor.textMuted)
            rows.forEach { (label, value) -> SlKeyValue(label, value) }
        }
    }
}

// ---------------------------------------------------------------- Isian
private fun parseDate(value: String): LocalDate? = try { LocalDate.parse(value.take(10)) } catch (_: Exception) { null }

/** Satu isian menurut tipenya dari server. */
@Composable fun NativeField(field: JSONObject, form: FormRoute, model: AppModel, writable: Boolean) {
    val enabled = writable && !model.busy
    val name = field.getString("name"); val type = field.text("type"); val value = form.values[name].orEmpty()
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
            "signature" -> SignatureField(label, value, enabled) { form.values[name] = it }
            "boolean" -> {
                val checked = value.equals("true", true) || value == "on"
                Surface(shape = RoundedCornerShape(16.dp), color = SlColor.surface, contentColor = SlColor.text, modifier = Modifier.fillMaxWidth()) {
                    ListItem(
                        headlineContent = { Text(slLabelText(label)) },
                        supportingContent = help.takeIf { it.isNotBlank() }?.let { { Text(it) } },
                        trailingContent = { Switch(checked = checked, onCheckedChange = null, enabled = enabled) },
                        modifier = Modifier.toggleable(checked, enabled = enabled, role = Role.Switch) { form.values[name] = it.toString() },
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
                if (choiceOpen) ChoiceSheet(field, form, model, type == "multiple", selected, known, close = { choiceOpen = false })
            }
            "objects" -> ObjectListField(field, form, model, enabled)
            "file" -> {
                AttachmentField(label, name, form, model, enabled, field.optBoolean("multiple_upload"), field.optInt("maximum_files", 5),
                    saved = field.optJSONObject("download"), voice = field.text("accept").contains("audio") || name.contains("voice") || name.contains("suara"))
            }
            "geometry" -> {
                SlSelectBox(label, if (value.isNotBlank()) "Lokasi/batas bidang sudah diisi" else "", if (enabled) "Pilih di peta" else "Lihat peta", icon = "map", onClick = { mapOpen = true }, isError = errors.isNotBlank())
                if (mapOpen) NativeMapDialog(value, field.text("geometry_type", "POINT"), { if (enabled) form.values[name] = it; mapOpen = false }, { mapOpen = false }, readOnly = !enabled, canClear = !field.optBoolean("required"))
            }
            "date", "datetime" -> {
                // Tampil dd-mm-yyyy (HH:mm), disimpan ISO; sama dengan iOS.
                SlSelectBox(label, if (value.isBlank()) "" else summaryValue(value), if (type == "date") "Pilih tanggal" else "Pilih tanggal dan waktu", icon = "calendar",
                    enabled = enabled, onClick = { dateOpen = true }, isError = errors.isNotBlank())
                if (!field.optBoolean("required") && value.isNotBlank() && enabled) SlTextButton(onClick = { form.values[name] = "" }) { Text("Kosongkan tanggal") }
                if (dateOpen) {
                    val state = rememberDatePickerState(initialSelectedDateMillis = (parseDate(value) ?: LocalDate.now()).atStartOfDay(ZoneOffset.UTC).toInstant().toEpochMilli())
                    DatePickerDialog(onDismissRequest = { dateOpen = false },
                        confirmButton = { TextButton(onClick = {
                            val date = state.selectedDateMillis?.let { Instant.ofEpochMilli(it).atZone(ZoneOffset.UTC).toLocalDate() }
                            dateOpen = false
                            if (date != null) { if (type == "date") form.values[name] = date.toString() else timeFor = date }
                        }, enabled = state.selectedDateMillis != null) { Text(if (type == "date") "Pilih" else "Lanjut") } },
                        dismissButton = { TextButton(onClick = { dateOpen = false }) { Text("Batal") } }) { DatePicker(state) }
                }
                timeFor?.let { date ->
                    val current = try { OffsetDateTime.parse(value).atZoneSameInstant(ZoneId.systemDefault()).toLocalTime() } catch (_: Exception) { java.time.LocalTime.now() }
                    val state = rememberTimePickerState(current.hour, current.minute, is24Hour = true)
                    AlertDialog(onDismissRequest = { timeFor = null }, title = { Text("Pilih waktu") }, text = { TimePicker(state) },
                        confirmButton = { TextButton(onClick = {
                            form.values[name] = LocalDateTime.of(date, java.time.LocalTime.of(state.hour, state.minute)).atZone(ZoneId.systemDefault()).toOffsetDateTime().toString()
                            timeFor = null
                        }) { Text("Pilih") } },
                        dismissButton = { TextButton(onClick = { timeFor = null }) { Text("Batal") } })
                }
            }
            else -> SlTextField(value, { form.values[name] = it }, label = label, enabled = enabled,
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
@Composable private fun ChoiceSheet(field: JSONObject, form: FormRoute, model: AppModel, multiple: Boolean, selected: List<String>, known: MutableState<List<JSONObject>>, close: () -> Unit) {
    val name = field.getString("name")
    var lookup by remember { mutableStateOf("") }
    val sheet = rememberModalBottomSheetState(skipPartiallyExpanded = field.items("choices").size > 8 || field.text("lookup").isNotBlank())
    LaunchedEffect(lookup) {
        delay(350)
        if (field.text("lookup").isNotBlank() || (lookup.isNotBlank() && !name.contains('-') && !name.startsWith("@") && form.kind == FormRoute.Kind.RECORD)) try {
            val route = field.text("lookup").takeIf { it.isNotBlank() }?.let { it + "&q=" } ?: (form.recordPath + "choices/$name/?q=")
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
                    modifier = Modifier.clickable(role = Role.Button) { form.values[name] = if (multiple) "[]" else ""; if (!multiple) close() },
                    colors = ListItemDefaults.colors(containerColor = androidx.compose.ui.graphics.Color.Transparent))
            }
            items(options, key = { it.text("value") }) { option ->
                val v = option.text("value")
                val chosen = v in selected
                ListItem(
                    headlineContent = { Text(option.text("label")) },
                    leadingContent = { if (multiple) Checkbox(checked = chosen, onCheckedChange = null) else RadioButton(selected = chosen, onClick = null) },
                    modifier = Modifier.clickable(role = if (multiple) Role.Checkbox else Role.RadioButton) {
                        form.values[name] = if (multiple) JSONArray(if (chosen) selected - v else selected.filter { it.isNotBlank() } + v).toString() else v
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

@Composable fun AttachmentField(label: String, name: String, form: FormRoute, model: AppModel, enabled: Boolean, multiple: Boolean = false, maximum: Int = 5, saved: JSONObject? = null, voice: Boolean = false) {
    val context = LocalContext.current
    var photo by remember { mutableStateOf<File?>(null) }
    val chosen = form.attachments.filterKeys { it == name || it.startsWith(name + "\u001f") }
    val room = !multiple || chosen.size < maximum
    fun add(file: File) {
        if (!multiple) { form.attachments[name] = file; return }
        if (chosen.size >= maximum) { model.error = "Maksimal $maximum berkas."; return }
        val key = (0 until maximum).map { if (it == 0) name else "$name\u001f$it" }.first { it !in form.attachments }
        form.attachments[key] = file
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
                    if (enabled) IconButton(onClick = { form.attachments.remove(key) }) { Icon(Icons.Outlined.Close, "Lepaskan lampiran") }
                }
            }
            saved?.let { download -> SlTextButton(onClick = { model.openDownload(download) }, icon = "download", modifier = Modifier.offset(x = (-12).dp)) { Text("Buka lampiran tersimpan") } }
            if (enabled) FlowRow(Modifier.padding(top = 8.dp, bottom = 4.dp), horizontalArrangement = Arrangement.spacedBy(8.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
                AssistChip(onClick = { pick.launch("*/*") }, enabled = room, label = { Text("Pilih berkas") }, leadingIcon = { Icon(Icons.Outlined.AttachFile, null, Modifier.size(AssistChipDefaults.IconSize)) })
                AssistChip(onClick = {
                    photo = File(File(context.cacheDir, "attachments").apply { mkdirs() }, "${UUID.randomUUID()}.jpg")
                    try { camera.launch(FileProvider.getUriForFile(context, "${context.packageName}.files", photo!!)) } catch (_: Exception) { model.error = "Kamera tidak tersedia. Gunakan pilihan berkas." }
                }, enabled = room, label = { Text("Kamera") }, leadingIcon = { Icon(Icons.Outlined.PhotoCamera, null, Modifier.size(AssistChipDefaults.IconSize)) })
                if (voice) VoiceRecorderButton(name, form, model, enabled)
            }
        }
    }
}

