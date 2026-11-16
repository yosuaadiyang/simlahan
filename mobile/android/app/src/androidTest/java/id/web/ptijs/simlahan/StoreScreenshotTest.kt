package id.web.ptijs.simlahan

import android.app.Application
import android.graphics.Bitmap
import androidx.activity.ComponentActivity
import android.view.View
import android.view.ViewGroup
import org.osmdroid.views.MapView
import androidx.compose.runtime.*
import androidx.compose.ui.test.junit4.createAndroidComposeRule
import androidx.compose.ui.test.*
import androidx.test.ext.junit.runners.AndroidJUnit4
import androidx.test.platform.app.InstrumentationRegistry
import org.json.JSONObject
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith
import java.io.File

/** Instrumentation-only data injection; none of this class/asset is shipped in the app. */
@RunWith(AndroidJUnit4::class)
class StoreScreenshotTest {
    @get:Rule val compose=createAndroidComposeRule<ComponentActivity>()
    @Test fun captureNativeStoreScenes() {
        val instrumentation=InstrumentationRegistry.getInstrumentation()
        val context=instrumentation.targetContext
        val fixtures=JSONObject(instrumentation.context.assets.open("scenes.json").bufferedReader().use { it.readText() })
        val output=File(context.getExternalFilesDir(null),"store-screenshots").apply { mkdirs() }
        var current by mutableStateOf<AppModel?>(null)
        var mapOpen by mutableStateOf(false)
        compose.runOnUiThread { compose.activity.enableSimLahanEdgeToEdge() }
        compose.setContent { SimLahanTheme {
            current?.let { model -> NativeApp(model) }
            if(mapOpen) NativeMapDialog(initial=fixtures.getJSONObject("geometry").toString(),geometryType="Geometry",save={},close={},readOnly=true)
        } }
        for(scene in fixtures.items("scenes")) {
            val id=scene.text("id")
            compose.runOnUiThread {
                // Create the model without credentials, so init cannot request a real server.
                val storage=SecureStore(context); storage.clear()
                val model=AppModel(context.applicationContext as Application)
                model.store.setSession("capture-only","capture-only",model.api.server+"|screenshot-example")
                model.catalog=fixtures.getJSONObject("catalog").copyObject()
                model.resources=model.catalog.items("resources").map(NativeResource::from)
                model.commandConfig=fixtures.getJSONObject("command").copyObject()
                model.selected=model.resources.first()
                model.screen="home"
                when(id) {
                    "02-aset-lahan" -> { model.screen="records"; model.records=fixtures.getJSONObject("records") }
                    "03-detail-aset" -> {
                        model.screen="form"; model.recordId="1"; model.schema=fixtures.getJSONObject("schema")
                        model.fields=model.schema.items("fields"); model.fields.forEach { model.values[it.text("name")]=it.text("value") }
                    }
                    "04-pusat-komando" -> model.screen="command"
                    "05-laporan-kegiatan" -> {
                        model.screen="workflow_form"; model.workflowForm=fixtures.getJSONObject("report")
                        model.fields=model.workflowForm.items("fields"); model.fields.forEach { model.values[it.text("name")]=it.text("value") }
                    }
                    "07-grafik-wilayah" -> { model.screen="command_result"; model.commandResult=fixtures.getJSONObject("chart"); model.commandTitle="Tren dukungan wilayah" }
                    "08-portal-pemohon" -> { model.screen="records"; model.selected=NativeResource.from(fixtures.getJSONObject("portal_resource")); model.records=fixtures.getJSONObject("portal") }
                }
                current=model; mapOpen=id=="06-peta-bidang"
            }
            compose.waitForIdle()
            val expected=when(id) {
                "01-beranda" -> "Halo, Rina Pratama"
                "02-aset-lahan" -> "AST-001"
                "03-detail-aset" -> "Kode aset"
                "04-pusat-komando" -> "Pusat komando"
                "05-laporan-kegiatan" -> "Judul kegiatan"
                "06-peta-bidang" -> "Ukur jarak"
                "07-grafik-wilayah" -> "Tren dukungan"
                else -> "Permohonan Contoh"
            }
            compose.onAllNodesWithText(expected,substring=true).onFirst().assertIsDisplayed()
            if(id=="06-peta-bidang") compose.runOnUiThread {
                // The same zoom available to a user, applied to the actual native map.
                fun zoom(view: View) {
                    if(view is MapView) view.controller.setZoom(17.0)
                    if(view is ViewGroup) for(i in 0 until view.childCount) zoom(view.getChildAt(i))
                }
                for(root in android.view.inspector.WindowInspector.getGlobalWindowViews()) zoom(root)
            }
            // Actual framebuffer capture, with the production Compose/MapView controls.
            Thread.sleep(if(id=="06-peta-bidang") 8000 else 2000)
            val bitmap=instrumentation.uiAutomation.takeScreenshot() ?: error("Device screenshot unavailable: $id")
            File(output,"$id.png").outputStream().use { check(bitmap.compress(Bitmap.CompressFormat.PNG,100,it)) }
            bitmap.recycle()
        }
        check(output.listFiles()?.count { it.extension=="png" }==8)
    }
}
