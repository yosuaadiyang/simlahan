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

@Composable fun ObjectListField(field: JSONObject, form: FormRoute, model: AppModel, enabled: Boolean) {
    val name = field.getString("name")
    val rows = try { JSONArray(form.values[name].orEmpty()).objects() } catch (_: Exception) { emptyList() }
    var editing by remember(name) { mutableStateOf<Int?>(null) }
    val children = field.items("fields")
    fun open(index: Int) {
        val row = rows.getOrNull(index)
        children.forEach { child -> form.values["@$name:${child.getString("name")}"] = row?.text(child.getString("name")) ?: child.text("value") }
        editing = index
    }
    fun store(index: Int) {
        val data = NativePayload.build(children, children.associate { child -> child.getString("name") to form.values["@$name:${child.getString("name")}"].orEmpty() }, normalizeGeometry = false)
        val updated = rows.toMutableList()
        if (index < updated.size) updated[index] = data else updated.add(data)
        form.values[name] = JSONArray(updated).toString(); editing = null
    }
    SlGroup(title = field.text("label")) {
        if (rows.isEmpty()) Text("Belum ada isian.", Modifier.padding(horizontal = 16.dp, vertical = 12.dp), style = MaterialTheme.typography.bodyMedium, color = SlColor.textMuted)
        rows.forEachIndexed { index, row ->
            val headline = listOf("nama", "deskripsi", "warga", "kategori").firstNotNullOfOrNull { row.text(it).takeIf(String::isNotBlank) } ?: "Isian ${index + 1}"
            SlRow(headline, overline = "Isian ${index + 1}", onClick = { open(index) },
                trailing = if (enabled) ({ IconButton(onClick = { form.values[name] = JSONArray(rows.filterIndexed { i, _ -> i != index }).toString() }) { SlIcon("trash", "Hapus isian ${index + 1}", tint = MaterialTheme.colorScheme.error) } }) else null)
        }
        if (enabled) SlRow("Tambah ${field.text("label").lowercase()}", icon = "plus", headlineColor = SlColor.primary, enabled = rows.size < field.optInt("maximum", 50), onClick = { open(rows.size) })
    }
    editing?.let { index ->
        Dialog(onDismissRequest = { editing = null }, properties = DialogProperties(usePlatformDefaultWidth = false, decorFitsSystemWindows = false)) {
            SlFullScreen(field.text("label"), "Isian ${index + 1}", close = { editing = null }, padded = false, actions = {
                if (enabled) TextButton(onClick = { store(index) }) { Text("Simpan") }
            }) {
                Column(Modifier.weight(1f).verticalScroll(rememberScrollState()).padding(16.dp), verticalArrangement = Arrangement.spacedBy(16.dp)) {
                    children.forEach { child -> NativeField(child.copyObject().put("name", "@$name:${child.getString("name")}"), form, model, enabled) }
                }
            }
        }
    }
}
