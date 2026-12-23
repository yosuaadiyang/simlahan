package id.web.ptijs.simlahan

import androidx.compose.foundation.background
import androidx.compose.foundation.horizontalScroll
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.*
import androidx.compose.material3.pulltorefresh.PullToRefreshBox
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.platform.LocalUriHandler
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.semantics.clearAndSetSemantics
import androidx.compose.ui.semantics.heading
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.unit.dp
import org.json.JSONArray
import org.json.JSONObject

/** Halaman layanan/portal yang dirender native: paragraf, tabel, formulir, tautan, sumber resmi. */
@OptIn(ExperimentalMaterial3Api::class)
@Composable fun WorkflowScreen(model: AppModel) {
    val page = model.workflowPage
    var mapOpen by remember(page) { mutableStateOf(false) }
    var refreshing by remember { mutableStateOf(false) }
    LaunchedEffect(model.busy) { if (!model.busy) refreshing = false }
    val uri = LocalUriHandler.current
    val map = page.optJSONObject("map")
    SlScreen(model, page.text("title", "SimLahan"), large = true, onBack = { model.goBack() }, actions = {
        if (map != null) IconButton(onClick = { mapOpen = true }) { SlIcon("map", if (map.has("left")) "Buka pembanding citra" else "Buka peta & lapisan") }
    }) { padding ->
        PullToRefreshBox(isRefreshing = refreshing && model.busy, onRefresh = { refreshing = true; model.refreshWorkflow() },
            modifier = Modifier.fillMaxSize().padding(top = padding.calculateTopPadding())) {
            LazyColumn(Modifier.fillMaxSize(), contentPadding = PaddingValues(start = 16.dp, end = 16.dp, top = 8.dp, bottom = padding.calculateBottomPadding() + 32.dp),
                verticalArrangement = Arrangement.spacedBy(16.dp)) {
                if (map != null) item("peta") {
                    SlButton(onClick = { mapOpen = true }, kind = SlButtonKind.Accent, icon = "map", modifier = Modifier.fillMaxWidth()) {
                        Text(if (map.has("left")) "Buka pembanding citra" else "Buka peta & lapisan")
                    }
                }
                val paragraphs = page.optJSONArray("paragraphs") ?: JSONArray()
                if (paragraphs.length() > 0) item("paragraf") {
                    Column(Modifier.padding(horizontal = 4.dp), verticalArrangement = Arrangement.spacedBy(12.dp)) {
                        for (i in 0 until paragraphs.length()) Text(paragraphs.optString(i), style = MaterialTheme.typography.bodyLarge, color = SlColor.text)
                    }
                }
                val tables = page.optJSONArray("tables") ?: JSONArray()
                for (index in 0 until tables.length()) {
                    val table = tables.optJSONArray(index) ?: continue
                    item("tabel:$index") {
                        SlCard(Modifier.fillMaxWidth(), contentPadding = PaddingValues(0.dp)) {
                            Column(Modifier.fillMaxWidth().horizontalScroll(rememberScrollState())) {
                                for (rowIndex in 0 until table.length()) {
                                    val row = table.optJSONArray(rowIndex) ?: continue
                                    Row(Modifier.background(if (rowIndex == 0) MaterialTheme.colorScheme.surfaceContainerHigh else SlColor.surface).padding(vertical = 12.dp, horizontal = 8.dp)) {
                                        for (cell in 0 until row.length()) Text(row.optString(cell), Modifier.widthIn(min = 100.dp, max = 220.dp).padding(horizontal = 8.dp),
                                            style = if (rowIndex == 0) MaterialTheme.typography.labelLarge else MaterialTheme.typography.bodyMedium, color = if (rowIndex == 0) SlColor.textMuted else SlColor.text)
                                    }
                                    if (rowIndex < table.length() - 1) HorizontalDivider(color = MaterialTheme.colorScheme.outlineVariant)
                                }
                            }
                        }
                    }
                }
                // Tindakan samping (unduh surat, buat lampiran) tampil di dalam formulirnya.
                val forms = page.items("forms").filterNot { it.optBoolean("extra") }
                if (forms.isNotEmpty()) item("formulir") {
                    Column(verticalArrangement = Arrangement.spacedBy(10.dp)) {
                        forms.forEach { form -> SlButton(onClick = { model.openWorkflowForm(form) }, modifier = Modifier.fillMaxWidth(), enabled = !model.busy) { Text(form.text("title", "Lanjutkan")) } }
                    }
                }
                val links = page.items("links")
                if (links.isNotEmpty()) item("tautan") {
                    SlGroup { links.forEach { link -> SlRow(link.text("label"), onClick = { model.openWorkflow(link.getString("path")) }, enabled = !model.busy) } }
                }
                val external = page.items("external_links").filter { it.text("url").startsWith("https://") }
                if (external.isNotEmpty()) item("sumber") {
                    SlGroup(title = "Sumber resmi terkait") {
                        external.forEach { link ->
                            SlRow(link.text("label"), supporting = link.text("url"), icon = "external", onClick = { runCatching { uri.openUri(link.getString("url")) } })
                        }
                    }
                }
                if (page.has("detail")) item("detail") { Text(page.text("detail"), Modifier.padding(horizontal = 4.dp), style = MaterialTheme.typography.bodyLarge, color = SlColor.text) }
            }
        }
    }
    if (mapOpen && map != null) NativeMapWorkspace(map, model) { mapOpen = false }
}

/** Isian layanan: bidang bergaris Material, tombol kirim tetap di bawah. */
@Composable fun WorkflowFormScreen(model: AppModel) {
    val emergency = model.workflowForm.optBoolean("emergency")
    SlScreen(model, model.workflowForm.text("title", "Lengkapi isian"), onBack = { model.goBack() }, closeIcon = true, bottomBar = {
        Surface(color = MaterialTheme.colorScheme.surfaceContainer) {
            SlButton(onClick = { model.submitWorkflow() }, enabled = !model.busy, kind = if (emergency) SlButtonKind.DangerFill else SlButtonKind.Primary, icon = if (emergency) "sos" else "send",
                modifier = Modifier.fillMaxWidth().navigationBarsPadding().imePadding().padding(horizontal = 16.dp, vertical = 12.dp).heightIn(min = 52.dp)) {
                Text(model.workflowForm.text("title").ifBlank { "Kirim" })
            }
        }
    }) { padding ->
        LazyColumn(Modifier.fillMaxSize(), contentPadding = PaddingValues(start = 16.dp, end = 16.dp, top = padding.calculateTopPadding() + 8.dp, bottom = padding.calculateBottomPadding() + 24.dp),
            verticalArrangement = Arrangement.spacedBy(16.dp)) {
            items(model.fields.filter { it.text("type") != "hidden" && NativePayload.visible(it, model.values) }, key = { "field:" + it.getString("name") }) { field -> NativeField(field, model, !field.optBoolean("disabled")) }
            val extras = model.workflowForm.items("extras")
            if (extras.isNotEmpty()) item("samping") { WorkflowExtras(model, extras) }
        }
    }
}

@Composable private fun WorkflowExtras(model: AppModel, extras: List<JSONObject>) {
    Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
        extras.forEach { extra ->
            SlOutlineButton(onClick = { model.runExtra(extra) }, enabled = !model.busy, icon = if (extra.text("attach").isBlank()) "download" else "paperclip", modifier = Modifier.fillMaxWidth()) {
                Text(extra.text("label").ifBlank { extra.text("title") })
            }
        }
    }
}

/** Formulir panjang yang dibagi server menjadi langkah (LoI): satu langkah per layar, diakhiri ringkasan. */
@Composable fun WorkflowStepsScreen(model: AppModel) {
    val steps = model.steps
    val index = model.formStep.coerceIn(0, steps.lastIndex)
    val step = steps[index]
    val last = index == steps.lastIndex
    SlScreen(model, model.workflowForm.text("title"), onBack = { model.goBack() }, closeIcon = true, bottomBar = {
        Surface(color = MaterialTheme.colorScheme.surfaceContainer) {
            Row(Modifier.fillMaxWidth().navigationBarsPadding().imePadding().padding(horizontal = 16.dp, vertical = 12.dp), horizontalArrangement = Arrangement.spacedBy(12.dp)) {
                if (index > 0) SlOutlineButton(onClick = { model.openStep(index - 1) }, enabled = !model.busy, modifier = Modifier.heightIn(min = 52.dp)) { Text("Kembali") }
                SlButton(onClick = { if (last) model.submitSteps() else model.nextStep() }, enabled = !model.busy, icon = if (last) "send" else null, modifier = Modifier.weight(1f).heightIn(min = 52.dp)) {
                    Text(if (last) model.workflowForm.text("title") else "Lanjut")
                }
            }
        }
    }) { padding ->
        // Tiap langkah mulai dari atas.
        key(index) {
            LazyColumn(Modifier.fillMaxSize().testTag("langkah"), contentPadding = PaddingValues(start = 16.dp, end = 16.dp, top = padding.calculateTopPadding() + 12.dp, bottom = padding.calculateBottomPadding() + 24.dp),
                verticalArrangement = Arrangement.spacedBy(16.dp)) {
                item("kepala") {
                    Column {
                        Row(Modifier.fillMaxWidth().clearAndSetSemantics { }, horizontalArrangement = Arrangement.spacedBy(4.dp)) {
                            steps.indices.forEach { i -> Box(Modifier.weight(1f).height(4.dp).clip(RoundedCornerShape(2.dp)).background(if (i <= index) SlColor.primary else MaterialTheme.colorScheme.surfaceContainerHighest)) }
                        }
                        Text("Langkah ${index + 1} dari ${steps.size}: ${step.text("title")}", Modifier.padding(top = 12.dp), style = MaterialTheme.typography.labelLarge, color = SlColor.primary)
                        Text(step.text("heading").ifBlank { step.text("title") }, Modifier.padding(top = 4.dp).semantics { heading() }, style = MaterialTheme.typography.headlineSmall, color = SlColor.text)
                        if (step.text("intro").isNotBlank()) Text(step.text("intro"), Modifier.padding(top = 4.dp), style = MaterialTheme.typography.bodyMedium, color = SlColor.textMuted)
                    }
                }
                if (last) items(steps.dropLast(1).withIndex().toList(), key = { "ringkas:${it.index}" }) { (i, item) -> WorkflowReview(model, item) { model.openStep(i) } }
                val extras = model.workflowForm.items("extras").filter { it.optInt("step", -1) == index }
                val (files, inputs) = model.stepFields(step).partition { it.text("type") == "file" && extras.isNotEmpty() }
                items(inputs, key = { "field:" + it.getString("name") }) { field -> NativeField(field, model, !field.optBoolean("disabled")) }
                // Unduhan mendahului isian berkas: surat diunduh, ditandatangani, lalu dilampirkan.
                if (extras.isNotEmpty()) item("samping") { WorkflowExtras(model, extras) }
                items(files, key = { "field:" + it.getString("name") }) { field -> NativeField(field, model, !field.optBoolean("disabled")) }
            }
        }
    }
}

/** Ringkasan satu langkah pada langkah terakhir; isian kosong tidak ditampilkan. */
@Composable private fun WorkflowReview(model: AppModel, step: JSONObject, edit: () -> Unit) {
    val rows = model.stepFields(step).mapNotNull { field -> model.answer(field).takeIf { it.isNotBlank() }?.let { field.text("label") to it } }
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
