package id.web.ptijs.simlahan

import androidx.compose.foundation.layout.*
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import androidx.compose.ui.window.Dialog
import androidx.compose.ui.window.DialogProperties
import org.json.JSONArray
import org.json.JSONObject

@Composable fun ObjectListField(field: JSONObject, model: AppModel, enabled: Boolean) {
    val name = field.getString("name")
    val rows = try { JSONArray(model.values[name].orEmpty()).objects() } catch (_: Exception) { emptyList() }
    var editing by remember(name) { mutableStateOf<Int?>(null) }
    val children = field.items("fields")
    fun open(index: Int) {
        val row = rows.getOrNull(index)
        children.forEach { child -> model.values["@$name:${child.getString("name")}"] = row?.text(child.getString("name")) ?: child.text("value") }
        editing = index
    }
    OutlinedCard(Modifier.fillMaxWidth()) {
        Column(Modifier.padding(12.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
            Text(field.text("label"), style = MaterialTheme.typography.titleSmall)
            rows.forEachIndexed { index, row ->
                Row(Modifier.fillMaxWidth()) {
                    TextButton(onClick = { open(index) }, modifier = Modifier.weight(1f)) {
                        Text("${index + 1}. " + listOf("nama", "deskripsi", "warga", "kategori").firstNotNullOfOrNull { row.text(it).takeIf(String::isNotBlank) }.orEmpty())
                    }
                    if (enabled) TextButton(onClick = { model.values[name] = JSONArray(rows.filterIndexed { i, _ -> i != index }).toString() }) { Text("Hapus") }
                }
            }
            if (enabled) TextButton(onClick = { open(rows.size) }, enabled = rows.size < field.optInt("maximum", 50)) { Text("Tambah ${field.text("label").lowercase()}") }
        }
    }
    editing?.let { index ->
        Dialog(onDismissRequest = { editing = null }, properties = DialogProperties(usePlatformDefaultWidth = false)) {
            Surface(Modifier.fillMaxSize(), color = MaterialTheme.colorScheme.background) {
                Column(Modifier.padding(20.dp)) {
                    Text(field.text("label"), style = MaterialTheme.typography.titleLarge)
                    Column(Modifier.weight(1f).verticalScroll(rememberScrollState()), verticalArrangement = Arrangement.spacedBy(14.dp)) {
                        Spacer(Modifier.height(8.dp))
                        children.forEach { child -> NativeField(child.copyObject().put("name", "@$name:${child.getString("name")}"), model, enabled) }
                    }
                    Row(horizontalArrangement = Arrangement.spacedBy(12.dp)) {
                        OutlinedButton(onClick = { editing = null }) { Text("Tutup") }
                        if (enabled) Button(onClick = {
                            val data = NativePayload.build(children, children.associate { child -> child.getString("name") to model.values["@$name:${child.getString("name")}"].orEmpty() }, normalizeGeometry = false)
                            val updated = rows.toMutableList()
                            if (index < updated.size) updated[index] = data else updated.add(data)
                            model.values[name] = JSONArray(updated).toString(); editing = null
                        }) { Text("Simpan ke laporan") }
                    }
                }
            }
        }
    }
}
