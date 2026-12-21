package id.web.ptijs.simlahan

import androidx.compose.foundation.background
import androidx.compose.foundation.horizontalScroll
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.rememberScrollState
import androidx.compose.material3.*
import androidx.compose.material3.pulltorefresh.PullToRefreshBox
import androidx.compose.runtime.*
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalUriHandler
import androidx.compose.ui.unit.dp
import org.json.JSONArray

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
                val forms = page.items("forms")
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
        }
    }
}
