package id.web.ptijs.simlahan

import androidx.compose.foundation.background
import androidx.compose.foundation.horizontalScroll
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.rememberScrollState
import androidx.compose.material3.*
import androidx.compose.runtime.Composable
import androidx.compose.runtime.*
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalUriHandler
import androidx.compose.ui.unit.dp
import org.json.JSONArray

@Composable fun WorkflowScreen(model: AppModel) {
    val page = model.workflowPage
    var mapOpen by remember(page) { mutableStateOf(false) }
    if(mapOpen) page.optJSONObject("map")?.let { NativeMapWorkspace(it,model) { mapOpen=false } }
    LazyColumn(contentPadding = PaddingValues(16.dp), verticalArrangement = Arrangement.spacedBy(12.dp)) {
        item { SlScreenTitle(page.text("title", "SimLahan")) }
        if(page.optJSONObject("map")!=null) item { SlButton(onClick={mapOpen=true},icon="map",modifier=Modifier.fillMaxWidth()) { Text(if(page.getJSONObject("map").has("left")) "Buka pembanding citra" else "Buka peta & lapisan") } }
        val paragraphs = page.optJSONArray("paragraphs") ?: JSONArray()
        items((0 until paragraphs.length()).map { paragraphs.optString(it) }) { paragraph -> Text(paragraph, style = SlTypography.bodyMedium, color = SlColor.text) }
        val tables = page.optJSONArray("tables") ?: JSONArray()
        for (index in 0 until tables.length()) {
            val table = tables.optJSONArray(index) ?: continue
            item { SlCard(Modifier.fillMaxWidth(), contentPadding = PaddingValues(0.dp)) { Column(Modifier.fillMaxWidth().horizontalScroll(rememberScrollState())) {
                for (rowIndex in 0 until table.length()) {
                    val row = table.optJSONArray(rowIndex) ?: continue
                    Row(Modifier.background(if (rowIndex == 0) SlColor.gray50 else SlColor.surface).padding(vertical = 10.dp, horizontal = 6.dp)) {
                        for (cell in 0 until row.length()) Text(row.optString(cell), Modifier.widthIn(min = 100.dp, max = 220.dp).padding(horizontal = 8.dp),
                            style = if (rowIndex == 0) SlTypography.labelMedium else SlTypography.bodySmall, color = if (rowIndex == 0) SlColor.gray700 else SlColor.text)
                    }
                    if (rowIndex < table.length() - 1) HorizontalDivider(thickness = 1.dp, color = SlColor.border)
                }
            } } }
        }
        items(page.items("forms")) { form -> SlButton(onClick = { model.openWorkflowForm(form) }, modifier = Modifier.fillMaxWidth(), enabled = !model.busy) { Text(form.text("title", "Lanjutkan")) } }
        items(page.items("links")) { link -> SlListRow(link.text("label"), onClick = { model.openWorkflow(link.getString("path")) }, enabled = !model.busy) }
        items(page.items("external_links").filter { it.text("url").startsWith("https://") }) { link ->
            val uri = LocalUriHandler.current
            SlTextButton(onClick = { runCatching { uri.openUri(link.getString("url")) } }, icon = "external", modifier = Modifier.fillMaxWidth()) { Text(link.text("label"), Modifier.weight(1f)) }
        }
        if (page.has("detail")) item { Text(page.text("detail"), style = SlTypography.bodyMedium, color = SlColor.text) }
        item { SlTextButton(onClick = { model.openWorkflow(model.workflowTarget) }, enabled = !model.busy, icon = "refresh") { Text("Segarkan halaman") } }
    }
}

@Composable fun WorkflowFormScreen(model: AppModel) {
    LazyColumn(contentPadding = PaddingValues(16.dp), verticalArrangement = Arrangement.spacedBy(14.dp)) {
        item { SlScreenTitle(model.workflowForm.text("title", "Lengkapi isian")) }
        items(model.fields.filter { it.text("type") != "hidden" && NativePayload.visible(it, model.values) }, key = { it.getString("name") }) { field -> NativeField(field, model, !field.optBoolean("disabled")) }
        item { SlButton(onClick = { model.submitWorkflow() }, enabled = !model.busy, icon = "send", modifier = Modifier.fillMaxWidth().heightIn(min = 48.dp)) { Text(model.workflowForm.text("title", "Kirim")) } }
    }
}
