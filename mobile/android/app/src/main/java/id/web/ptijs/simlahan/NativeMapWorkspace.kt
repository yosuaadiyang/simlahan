@file:OptIn(androidx.compose.material3.ExperimentalMaterial3Api::class)
package id.web.ptijs.simlahan

import android.graphics.Canvas
import android.graphics.Color
import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.outlined.Layers
import androidx.compose.material3.*
import androidx.compose.ui.semantics.Role
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clipToBounds
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.unit.dp
import androidx.compose.ui.viewinterop.AndroidView
import androidx.compose.ui.window.Dialog
import androidx.compose.ui.window.DialogProperties
import kotlinx.coroutines.launch
import org.json.JSONArray
import org.json.JSONObject
import org.osmdroid.config.Configuration
import org.osmdroid.tileprovider.MapTileProviderBasic
import org.osmdroid.tileprovider.tilesource.OnlineTileSourceBase
import org.osmdroid.util.GeoPoint
import org.osmdroid.util.MapTileIndex
import org.osmdroid.views.MapView
import org.osmdroid.views.Projection
import org.osmdroid.views.overlay.TilesOverlay
import java.net.URLEncoder

private class SwipeTiles(provider: MapTileProviderBasic, map: MapView, val side: Int): TilesOverlay(provider,map.context) {
    var ratio = .5f
    init { loadingBackgroundColor = Color.TRANSPARENT; loadingLineColor = Color.TRANSPARENT }
    override fun draw(canvas: Canvas, projection: Projection) {
        val saved = canvas.save()
        val bounds = projection.screenRect
        val split = bounds.left + bounds.width() * ratio
        if (side == 1) canvas.clipRect(bounds.left.toFloat(),bounds.top.toFloat(),split,bounds.bottom.toFloat())
        if (side == 2) canvas.clipRect(split,bounds.top.toFloat(),bounds.right.toFloat(),bounds.bottom.toFloat())
        super.draw(canvas,projection); canvas.restoreToCount(saved)
    }
}

@Composable fun NativeMapWorkspace(config: JSONObject, model: AppModel, close: () -> Unit) {
    val context = LocalContext.current
    val scope = rememberCoroutineScope()
    val compare = config.optJSONObject("left") != null && config.optJSONObject("right") != null
    val basemaps = config.items("basemaps")
    var base by remember { mutableIntStateOf(0) }
    var divider by remember { mutableFloatStateOf(.5f) }
    val selected = remember { mutableStateMapOf<String,Boolean>().apply { config.items("layers").forEach { put(it.text("url"),it.optBoolean("visible")) } } }
    val rasters = remember { mutableStateMapOf<Int,Boolean>() }
    var features by remember { mutableStateOf(config.optJSONObject("focus") ?: JSONObject().put("type","FeatureCollection").put("features",JSONArray())) }
    var loading by remember { mutableStateOf(false) }
    var feedback by remember { mutableStateOf("") }
    val map = remember { Configuration.getInstance().userAgentValue="SimLahan/1.0 (Android)"; MapView(context).apply {
        setTilesScaledToDpi(true); setMultiTouchControls(true); setBackgroundColor(Color.rgb(224,231,238)); overlayManager.tilesOverlay.isEnabled=false
        val center=config.optJSONArray("center"); controller.setZoom(config.optDouble("zoom",13.0).coerceIn(2.0,19.0)); controller.setCenter(GeoPoint(center?.optDouble(0) ?: .87,center?.optDouble(1) ?: 104.15))
    } }
    val tiles = remember { mutableListOf<SwipeTiles>() }
    val providers = remember { mutableListOf<MapTileProviderBasic>() }
    val rasterSpec = if(compare) listOf(config.getJSONObject("left"),config.getJSONObject("right")) else listOfNotNull(basemaps.getOrNull(base)) + config.items("overlays").filterIndexed { i,_ -> rasters[i]==true }
    val signature = rasterSpec.joinToString { it.toString() }
    LaunchedEffect(signature) {
        tiles.forEach { map.overlays.remove(it) }; providers.forEach { it.detach() }; tiles.clear(); providers.clear()
        for ((index,spec) in rasterSpec.withIndex()) {
            if(NativeTiles.url(spec,0,0,0)==null) { feedback="Sumber peta tidak tersedia: gunakan URL HTTPS XYZ atau WMS yang sah."; continue }
            val source = object: OnlineTileSourceBase("SimLahan-"+NativeTiles.key(spec),0,spec.optInt("maxZoom",19).coerceIn(2,22),256,".png",arrayOf("")) {
                override fun getTileURLString(tile: Long): String = NativeTiles.url(spec,MapTileIndex.getZoom(tile),MapTileIndex.getX(tile),MapTileIndex.getY(tile)).orEmpty()
            }
            val provider=MapTileProviderBasic(context,source); provider.setTileRequestCompleteHandler(map.tileRequestCompleteHandler)
            val overlay=SwipeTiles(provider,map,if(compare) index+1 else 0)
            providers.add(provider); tiles.add(overlay); map.overlays.add(index.coerceAtMost(map.overlays.size),overlay)
        }
        map.invalidate()
    }
    LaunchedEffect(features) {
        map.overlays.removeAll { it !is SwipeTiles }
        NativeGeometry.add(map,features); map.invalidate()
    }
    fun refresh() { scope.launch {
        loading=true; feedback=""
        try {
            val all=JSONArray()
            for(layer in config.items("layers").filter { selected[it.text("url")]==true }) {
                // Lapisan portal datang lewat halaman layanan, lapisan lapangan langsung dari pusat komando.
                val data=if(config.text("source")=="rpc") model.commandLayer(layer.text("url")) else model.api.call("workflow/?path="+URLEncoder.encode(layer.text("url"),"UTF-8")).optJSONObject("data") ?: throw IllegalStateException("Lapisan bukan data GeoJSON.")
                data.items("features").forEach { all.put(it) }
                require(all.length()<=25000) { "Terlalu banyak objek. Pilih lebih sedikit lapisan atau gunakan filter." }
            }
            features=JSONObject().put("type","FeatureCollection").put("features",all)
        } catch(e: Exception) { feedback=e.message ?: "Lapisan gagal dimuat. Coba kembali."; features=JSONObject().put("type","FeatureCollection").put("features",JSONArray()) }
        finally { loading=false }
    } }
    LaunchedEffect(Unit) { if(!compare) refresh() }
    DisposableEffect(map) { map.onResume(); onDispose { providers.forEach { it.detach() }; map.onPause(); map.onDetach() } }
    var layersOpen by remember { mutableStateOf(false) }
    val attribution = rasterSpec.joinToString(" · ") { android.text.Html.fromHtml(it.text("attribution", it.text("name")), 0).toString() }
    Dialog(onDismissRequest = close, properties = DialogProperties(usePlatformDefaultWidth = false, decorFitsSystemWindows = false)) {
        SlFullScreen(if (compare) "Bandingkan peta" else "Peta wilayah", if (compare) "Geser pembatas untuk membandingkan" else null, close, padded = false, actions = {
            if (!compare) IconButton(onClick = { layersOpen = true }) { Icon(Icons.Outlined.Layers, "Peta dasar & lapisan") }
        }) {
            // Peta/permukaan GL bisa menggambar di luar kotaknya; potong agar strip penyangkalan di atasnya tetap terlihat.
            Box(Modifier.weight(1f).fillMaxWidth().clipToBounds()) {
                AndroidView(factory = { map }, modifier = Modifier.fillMaxSize().clipToBounds(), update = { tiles.forEach { it.ratio = divider }; it.invalidate() })
                if (loading) LinearProgressIndicator(Modifier.fillMaxWidth().align(Alignment.TopCenter))
                if (attribution.isNotBlank()) Text(attribution, Modifier.align(Alignment.TopEnd).padding(8.dp).background(SlColor.bg.copy(alpha = .8f), RoundedCornerShape(6.dp)).padding(horizontal = 6.dp, vertical = 2.dp),
                    style = MaterialTheme.typography.labelSmall, color = SlColor.textMuted, maxLines = 2)
                Surface(Modifier.align(Alignment.BottomCenter).fillMaxWidth().padding(12.dp), shape = RoundedCornerShape(24.dp),
                    color = MaterialTheme.colorScheme.surfaceContainer, shadowElevation = 6.dp, tonalElevation = 2.dp) {
                    Column(Modifier.padding(horizontal = 20.dp, vertical = 12.dp)) {
                        if (compare) {
                            Row(Modifier.fillMaxWidth()) {
                                Text(config.getJSONObject("left").text("name"), Modifier.weight(1f), style = MaterialTheme.typography.labelLarge, color = SlColor.text)
                                Text(config.getJSONObject("right").text("name"), style = MaterialTheme.typography.labelLarge, color = SlColor.text)
                            }
                            Slider(divider, { divider = it })
                        } else {
                            Text(if (feedback.isNotBlank()) feedback else "${features.items("features").size} objek ditampilkan", style = MaterialTheme.typography.bodyMedium,
                                color = if (feedback.isNotBlank()) MaterialTheme.colorScheme.error else SlColor.text)
                            Text("Ketuk ikon lapisan untuk memilih peta dasar dan lapisan.", style = MaterialTheme.typography.bodySmall, color = SlColor.textMuted)
                        }
                    }
                }
            }
        }
        if (layersOpen) ModalBottomSheet(onDismissRequest = { layersOpen = false }, containerColor = MaterialTheme.colorScheme.surfaceContainerLow) {
            Row(Modifier.fillMaxWidth().padding(start = 24.dp, end = 12.dp), verticalAlignment = Alignment.CenterVertically) {
                Text("Peta & lapisan", Modifier.weight(1f), style = MaterialTheme.typography.titleLarge, color = SlColor.text)
                TextButton(onClick = { layersOpen = false; refresh() }, enabled = !loading) { Text("Muat lapisan") }
            }
            Column(Modifier.fillMaxWidth().verticalScroll(rememberScrollState()).padding(bottom = 24.dp)) {
                val transparent = ListItemDefaults.colors(containerColor = androidx.compose.ui.graphics.Color.Transparent)
                if (basemaps.isNotEmpty()) SlSectionLabel("Peta dasar", Modifier.padding(start = 8.dp, top = 8.dp))
                basemaps.forEachIndexed { index, item ->
                    ListItem(headlineContent = { Text(item.text("name")) }, leadingContent = { RadioButton(selected = base == index, onClick = null) }, colors = transparent,
                        modifier = Modifier.clickable(role = Role.RadioButton) { base = index })
                }
                if (config.items("overlays").isNotEmpty() || config.items("layers").isNotEmpty()) SlSectionLabel("Lapisan", Modifier.padding(start = 8.dp, top = 8.dp))
                config.items("overlays").forEachIndexed { index, item ->
                    ListItem(headlineContent = { Text(item.text("name")) }, trailingContent = { Switch(checked = rasters[index] == true, onCheckedChange = null) }, colors = transparent,
                        modifier = Modifier.clickable(role = Role.Switch) { rasters[index] = rasters[index] != true })
                }
                config.items("layers").forEach { item ->
                    val key = item.text("url")
                    ListItem(headlineContent = { Text(item.text("name")) }, trailingContent = { Switch(checked = selected[key] == true, onCheckedChange = null) }, colors = transparent,
                        modifier = Modifier.clickable(role = Role.Switch) { selected[key] = selected[key] != true })
                }
                Text("Ubin memerlukan jaringan dan akses penyedia. Area kosong berarti ubin belum tersedia.", Modifier.padding(horizontal = 24.dp, vertical = 12.dp),
                    style = MaterialTheme.typography.bodySmall, color = SlColor.textMuted)
            }
        }
    }
}
