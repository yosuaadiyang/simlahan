package id.web.ptijs.simlahan

import android.graphics.Canvas
import android.graphics.Color
import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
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
                val response=model.api.call("workflow/?path="+URLEncoder.encode(layer.text("url"),"UTF-8"))
                val data=response.optJSONObject("data") ?: throw IllegalStateException("Lapisan bukan data GeoJSON.")
                data.items("features").forEach { all.put(it) }
                require(all.length()<=25000) { "Terlalu banyak objek. Pilih lebih sedikit lapisan atau gunakan filter." }
            }
            features=JSONObject().put("type","FeatureCollection").put("features",all)
        } catch(e: Exception) { feedback=e.message ?: "Lapisan gagal dimuat. Coba kembali."; features=JSONObject().put("type","FeatureCollection").put("features",JSONArray()) }
        finally { loading=false }
    } }
    LaunchedEffect(Unit) { if(!compare) refresh() }
    DisposableEffect(map) { map.onResume(); onDispose { providers.forEach { it.detach() }; map.onPause(); map.onDetach() } }
    val radioColors = RadioButtonDefaults.colors(selectedColor = SlColor.primary, unselectedColor = SlColor.gray400)
    val checkColors = CheckboxDefaults.colors(checkedColor = SlColor.primary, uncheckedColor = SlColor.gray400, checkmarkColor = androidx.compose.ui.graphics.Color.White)
    @Composable fun LayerRow(label: String, toggle: () -> Unit, control: @Composable () -> Unit) {
        Row(Modifier.fillMaxWidth().clickable(onClick = toggle).heightIn(min = 40.dp), verticalAlignment = Alignment.CenterVertically) {
            control(); Text(label, style = SlTypography.bodyMedium, color = SlColor.text)
        }
    }
    Dialog(onDismissRequest=close,properties=DialogProperties(usePlatformDefaultWidth=false)) { Surface(Modifier.fillMaxSize(), color = SlColor.bg) { Column(Modifier.fillMaxSize().navigationBarsPadding()) {
        SlTopBar(if(compare) "Bandingkan peta" else "Peta wilayah", if(compare) "Geser untuk membandingkan" else "Pilih peta dasar dan lapisan", onBack=close) {
            if(!compare) SlChromeButton(onClick={refresh()}, icon="refresh", contentDescription="Muat lapisan", label="Muat", enabled=!loading)
        }
        UnofficialStrip()
        if(compare) Column(Modifier.background(SlColor.surface).padding(horizontal=16.dp, vertical=8.dp)) {
            Text("Kiri: ${config.getJSONObject("left").text("name")} · Kanan: ${config.getJSONObject("right").text("name")}", style=SlTypography.labelMedium, color=SlColor.gray800)
            Slider(divider,{divider=it},colors=SliderDefaults.colors(thumbColor=SlColor.primaryFill, activeTrackColor=SlColor.primary, inactiveTrackColor=SlColor.gray200))
        }
        else Column(Modifier.fillMaxWidth().background(SlColor.surface).heightIn(max=200.dp).verticalScroll(rememberScrollState()).padding(horizontal=12.dp, vertical=6.dp)) {
            if(basemaps.isNotEmpty()) SlSectionLabel("Peta dasar", Modifier.padding(start=4.dp, top=4.dp))
            basemaps.forEachIndexed { index,item -> LayerRow(item.text("name"), {base=index}) { RadioButton(selected=base==index,onClick={base=index},colors=radioColors) } }
            if(config.items("overlays").isNotEmpty() || config.items("layers").isNotEmpty()) SlSectionLabel("Lapisan", Modifier.padding(start=4.dp, top=6.dp))
            config.items("overlays").forEachIndexed { index,item -> LayerRow(item.text("name"), {rasters[index]=rasters[index]!=true}) { Checkbox(rasters[index]==true,{rasters[index]=it},colors=checkColors) } }
            config.items("layers").forEach { item -> LayerRow(item.text("name"), {selected[item.text("url")]=selected[item.text("url")]!=true}) { Checkbox(selected[item.text("url")]==true,{selected[item.text("url")]=it},colors=checkColors) } }
        }
        HorizontalDivider(color=SlColor.border)
        if(loading) SlProgress()
        if(feedback.isNotBlank()) SlMessage(feedback, failure=true, modifier=Modifier.padding(12.dp))
        AndroidView(factory={map},modifier=Modifier.weight(1f).fillMaxWidth(),update={ tiles.forEach { it.ratio=divider }; it.invalidate() })
        Column(Modifier.fillMaxWidth().background(SlColor.surface).padding(horizontal=12.dp, vertical=6.dp)) {
            Text(rasterSpec.joinToString(" · ") { android.text.Html.fromHtml(it.text("attribution",it.text("name")),0).toString() },style=SlTypography.labelSmall,color=SlColor.textMuted)
            Text("Ubin memerlukan jaringan dan akses penyedia. Area kosong berarti ubin belum tersedia.",style=SlTypography.labelSmall,color=SlColor.textMuted)
        }
    } } }
}
