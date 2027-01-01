package id.web.ptijs.simlahan

import android.app.Application
import androidx.test.core.app.ApplicationProvider
import org.json.JSONObject

/** Isi layar contoh (data fiktif) yang dipakai bersama oleh tes Android dan iOS: mobile/contracts. */
object TestScreens {
    fun contract(name: String) = JSONObject(javaClass.getResource("/$name")!!.readText())
    private val screens get() = contract("app-screens.json")
    fun screen(name: String): JSONObject = screens.getJSONObject(name)
    fun model() = AppModel(ApplicationProvider.getApplicationContext<Application>()).apply { acknowledgeUnofficial() }

    /** Petugas yang sudah masuk; semua akar tab sudah berisi, jadi tidak ada permintaan jaringan. */
    fun signedIn(catalog: JSONObject = screen("catalog")): AppModel = model().apply {
        preview(catalog)
        (stackOf("home").first() as HomeRoute).content = screen("home")
        commandConfig = screen("command")
        (stackOf("map").first() as PageRoute).let { showKawasan(it, KawasanData(contract("kawasan-screen.json").getJSONObject("public")), "") }
    }
    fun AppModel.records() = RecordsRoute(resources.first { it.key == "asetlahan.landasset" }).also { it.data = screen("records"); push(it) }
    fun AppModel.record() = RecordRoute(resources.first { it.key == "asetlahan.landasset" }, "1").also { it.data = screen("record"); push(it) }
    fun AppModel.result(name: String, title: String, vararg add: String) = ResultRoute(title, "/komando/api/contoh/", screen(name), add = add.mapNotNull { form -> commandConfig.items("forms").firstOrNull { it.text("title") == form } }).also(::push)
    fun AppModel.page(name: String) = PageRoute(screen(name).text("path"), page = screen(name)).also(::push)
}
