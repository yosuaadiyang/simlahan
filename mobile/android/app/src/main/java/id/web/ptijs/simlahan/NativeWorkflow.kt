package id.web.ptijs.simlahan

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
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import org.json.JSONArray

@Composable fun WorkflowScreen(model: AppModel) {
    val page = model.workflowPage
    var mapOpen by remember(page) { mutableStateOf(false) }
    if(mapOpen) page.optJSONObject("map")?.let { NativeMapWorkspace(it,model) { mapOpen=false } }
    LazyColumn(contentPadding = PaddingValues(20.dp), verticalArrangement = Arrangement.spacedBy(14.dp)) {
        item { Text(page.text("title", "SimLahan"), style = MaterialTheme.typography.headlineSmall, fontWeight = FontWeight.Bold) }
        if(page.optJSONObject("map")!=null) item { Button(onClick={mapOpen=true},modifier=Modifier.fillMaxWidth()) { Text(if(page.getJSONObject("map").has("left")) "Buka pembanding citra" else "Buka peta & lapisan") } }
        val paragraphs = page.optJSONArray("paragraphs") ?: JSONArray()
        items((0 until paragraphs.length()).map { paragraphs.optString(it) }) { paragraph -> Text(paragraph, style = MaterialTheme.typography.bodyMedium) }
        val tables = page.optJSONArray("tables") ?: JSONArray()
        for (index in 0 until tables.length()) {
            val table = tables.optJSONArray(index) ?: continue
            item { Column(Modifier.fillMaxWidth().horizontalScroll(rememberScrollState())) {
                for (rowIndex in 0 until table.length()) {
                    val row = table.optJSONArray(rowIndex) ?: continue
                    Row(Modifier.padding(vertical = 7.dp)) { for (cell in 0 until row.length()) Text(row.optString(cell), Modifier.widthIn(min = 100.dp, max = 220.dp).padding(horizontal = 8.dp), style = MaterialTheme.typography.bodySmall, fontWeight = if (rowIndex == 0) FontWeight.Bold else FontWeight.Normal) }
                    HorizontalDivider()
                }
            } }
        }
        items(page.items("forms")) { form -> Button(onClick = { model.openWorkflowForm(form) }, modifier = Modifier.fillMaxWidth(), enabled = !model.busy) { Text(form.text("title", "Lanjutkan")) } }
        items(page.items("links")) { link -> OutlinedButton(onClick = { model.openWorkflow(link.getString("path")) }, modifier = Modifier.fillMaxWidth(), enabled = !model.busy) { Text(link.text("label")) } }
        items(page.items("external_links").filter { it.text("url").startsWith("https://") }) { link ->
            val uri = LocalUriHandler.current
            TextButton(onClick = { runCatching { uri.openUri(link.getString("url")) } }, modifier = Modifier.fillMaxWidth()) { Text("${link.text("label")} ↗") }
        }
        if (page.has("detail")) item { Text(page.text("detail")) }
        item { TextButton(onClick = { model.openWorkflow(model.workflowTarget) }, enabled = !model.busy) { Text("Segarkan halaman") } }
    }
}

@Composable fun WorkflowFormScreen(model: AppModel) {
    LazyColumn(contentPadding = PaddingValues(20.dp), verticalArrangement = Arrangement.spacedBy(14.dp)) {
        item { Text(model.workflowForm.text("title", "Lengkapi isian"), style = MaterialTheme.typography.headlineSmall) }
        items(model.fields.filter { it.text("type") != "hidden" && NativePayload.visible(it, model.values) }, key = { it.getString("name") }) { field -> NativeField(field, model, !field.optBoolean("disabled")) }
        item { Button(onClick = { model.submitWorkflow() }, enabled = !model.busy, modifier = Modifier.fillMaxWidth().heightIn(min = 52.dp)) { Text(model.workflowForm.text("title", "Kirim")) } }
    }
}
