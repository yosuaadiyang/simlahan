package id.web.ptijs.simlahan

import org.json.JSONObject
import org.junit.Assert.*
import org.junit.Test

/** Isi layar peta kawasan dari kontrak bersama; padanan iOS: KawasanTests.swift. */
class KawasanTest {
    private val contract = JSONObject(javaClass.getResource("/kawasan-screen.json")!!.readText())
    private val public = KawasanData(contract.getJSONObject("public"))
    private val staff = KawasanData(contract.getJSONObject("staff"))

    @Test fun readsLotsModesAndLinks() {
        assertEquals(11, public.lots.size)
        assertEquals(listOf("status", "use"), public.modes.map { it.key })
        assertEquals(listOf("stage", "status", "use"), staff.modes.map { it.key })
        for (data in listOf(public, staff)) for (mode in data.modes) assertEquals(data.lots.size, mode.items.sumOf { it.count })
        val lot = public.lot("CONTOH-RMP-10")!!
        assertEquals("/portal/investasi/ajukan/?lahan=CONTOH-RMP-10", lot.request)
        assertEquals("", lot.manage)
        assertEquals(60.0, lot.capacity.first().percent!!, 0.0)
        assertNull(lot.capacity.last().percent)
        assertTrue(staff.lot("CONTOH-RMP-10")!!.manage.startsWith("/admin/kawasan/peta/?"))
    }

    @Test fun filtersByTextColorAndZoneTogether() {
        val status = public.mode("status")!!
        assertEquals(2, public.filter("", status, setOf("tersedia"), "").size)
        assertEquals(3, public.filter("", status, setOf("tersedia", "verifikasi"), "").size)
        assertEquals(listOf("CONTOH-RMP-11"), public.filter("PARIWISATA rmp-11", status, emptySet(), "").map { it.code })
        val zone = public.lot("CONTOH-RMP-10")!!.zone
        assertTrue(public.filter("", status, emptySet(), zone).all { it.zone == zone })
        assertTrue(public.filter("tidak ada", status, emptySet(), "").isEmpty())
    }

    @Test fun colorsFollowTheChosenMode() {
        val lot = public.lot("CONTOH-RMP-10")!!
        assertEquals("#22a563", public.color(lot, public.mode("status")))
        assertNotEquals("#22a563", public.color(lot, public.mode("use")))
    }

    @Test fun totalsUseTheServerFormat() {
        assertEquals(public.subtitle, KawasanFormat.summary(public.lots))
        val lot = public.lot("CONTOH-RMP-11")!!
        assertEquals(lot.estimate, KawasanFormat.rupiah(Math.round(lot.areaM2 * lot.rate).toDouble()))
        assertEquals("100 ha", KawasanFormat.hectares(1_000_000.0))
        assertEquals("1.234,5 ha", KawasanFormat.hectares(12_345_000.0))
    }

    @Test fun selectionBuildsOneRequestAndSkipsClosedLots() {
        val chosen = KawasanSelection(public, listOf("CONTOH-RMP-10", "CONTOH-RMP-09", "CONTOH-RMP-05"))
        assertEquals("/portal/investasi/ajukan/?lahan=CONTOH-RMP-10,CONTOH-RMP-09", chosen.requestPath)
        assertEquals(listOf("CONTOH-RMP-05"), chosen.refused)
        assertTrue(chosen.kmlPath.endsWith("CONTOH-RMP-10,CONTOH-RMP-09,CONTOH-RMP-05"))
        assertTrue(chosen.estimate.startsWith("Rp"))
        assertEquals("", KawasanSelection(public, emptyList()).requestPath)
        assertEquals("", KawasanSelection(staff, listOf("CONTOH-RMP-10")).requestPath)
    }

    @Test fun shapeKnowsInsideHolesAndLines() {
        for (lot in public.lots) assertTrue(lot.code, KawasanShape(lot.geometry).contains(lot.longitude!!, lot.latitude!!))
        val ring = KawasanShape(JSONObject("""{"type":"Polygon","coordinates":[[[0,0],[10,0],[10,10],[0,10],[0,0]],[[4,4],[6,4],[6,6],[4,6],[4,4]]]}"""))
        assertTrue(ring.contains(1.0, 1.0)); assertFalse(ring.contains(5.0, 5.0)); assertFalse(ring.contains(11.0, 5.0))
        val line = KawasanShape(JSONObject("""{"type":"MultiLineString","coordinates":[[[0,0],[10,0],[10,10]]]}"""))
        assertFalse(line.isEmpty); assertFalse(line.closed); assertFalse(line.contains(9.0, 1.0))
        assertTrue(KawasanShape(null).isEmpty)
    }
}
