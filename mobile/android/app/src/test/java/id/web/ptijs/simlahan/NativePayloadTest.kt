package id.web.ptijs.simlahan

import org.json.JSONArray
import org.json.JSONObject
import org.junit.Assert.*
import org.junit.Test

class NativePayloadTest {
    @Test fun satelliteBoundsMatchTheBackendValidatedContract() {
        val field = JSONObject("""{"name":"bbox","type":"geometry","encoding":"bbox"}""")
        val source = requireNotNull(javaClass.classLoader?.getResourceAsStream("satellite-bbox.json"))
        val fixture = source.bufferedReader().use { JSONObject(it.readText()) }
        val body = NativePayload.build(listOf(field), mapOf("bbox" to fixture.getJSONObject("geometry").toString()))
        assertEquals(fixture.getJSONArray("api_bbox").toString(), body.getJSONArray("bbox").toString())
    }
    @Test fun conditionalReportDoesNotSubmitStaleSubtypeFields() {
        val field = JSONObject("""{"name":"ti_pemilik","type":"text","visible_when":{"field":"jenis","values":["temuan_ilegal"]}}""")
        assertFalse(NativePayload.build(listOf(field), mapOf("jenis" to "komsos", "ti_pemilik" to "old")).has("ti_pemilik"))
        assertEquals("owner", NativePayload.build(listOf(field), mapOf("jenis" to "temuan_ilegal", "ti_pemilik" to "owner")).getString("ti_pemilik"))
    }
    @Test fun nestedReportRetainsGPSAndNormalizesCoordinates() {
        val field = JSONObject("""{"name":"temuan_patroli","type":"objects","encoding":"json"}""")
        val value = """[{"deskripsi":"Temuan","_location":"{\"type\":\"Point\",\"coordinates\":[104.15,0.87]}"}]"""
        val report = NativePayload.build(listOf(field), mapOf("temuan_patroli" to value))
        val row = JSONArray(report.getString("temuan_patroli")).getJSONObject(0)
        assertEquals(104.15, row.getDouble("lng"), 0.000001)
        assertEquals(0.87, row.getDouble("lat"), 0.000001)
        assertFalse(row.has("_location"))
    }
    @Test fun residentIDsRoutesAndDecimalCommasUseServerContract() {
        val fields = JSONArray("""[{"name":"warga","type":"multiple","encoding":"csv"},{"name":"sikap","type":"objects","encoding":"stance_map"},{"name":"luas","type":"number"},{"name":"active","type":"boolean"}]""").objects()
        val body = NativePayload.build(fields, mapOf("warga" to "[\"1\",\"9007199254740993\"]", "sikap" to "[{\"warga\":\"9007199254740993\",\"sikap\":\"pro\"}]", "luas" to "1,25", "active" to "false"))
        assertEquals("1,9007199254740993", body.getString("warga"))
        assertEquals("pro", JSONObject(body.getString("sikap")).getString("9007199254740993"))
        assertEquals("1.25", body.getString("luas"))
        assertFalse(body.getBoolean("active"))
    }
}
