package id.web.ptijs.simlahan

import org.json.JSONObject
import org.junit.Assert.assertEquals
import org.junit.Test

/** Fixture yang sama dengan iOS NativeSummaryTests: label Indonesia, tanpa kode warna/jenis, tanggal mudah dibaca. */
class NativeSummaryTest {
    @Test fun commandSummaryUsesIndonesianLabelsAndReadableValues() {
        val data = JSONObject("""{"counts":{"total":136,"pro_pct":56.0},"activities_week":[{"type":"komsos","label":"Komsos","color":"#0b5fcc","count":8}],"korwil_id":3,"updated_at":"2026-12-08","kind":"bidang"}""")
        val lines = summaryLines(data).map { "${it.first}: ${it.second}" }
        assertEquals(listOf("Kegiatan 7 hari 1 · Jumlah: 8", "Kegiatan 7 hari 1 · Jenis: Komsos", "Jumlah warga · Dukungan (%): 56", "Jumlah warga · Total: 136", "Diperbarui: 08-12-2026"), lines)
    }

    @Test fun decimalsUseIndonesianSeparatorsLikeIos() {
        assertEquals(listOf("56,0", "100,0", "1.234,5"), listOf(56.0, 100.0, 1234.5).map(::slDecimal))
    }

    @Test fun chartGeometryAndLabelsMatchIos() {
        assertEquals("09-12-2026", chartLabel("2026-12-09"))
        assertEquals("Minggu 49", chartLabel("Minggu 49"))
        assertEquals(58f, chartX(0, 1, 8f, 100f))
        assertEquals(listOf(8f, 58f, 108f), (0..2).map { chartX(it, 3, 8f, 100f) })
        assertEquals(listOf(0, 1, 2, 2), listOf(0f, 58f, 100f, 116f).map { chartIndexAt(it, 116f, 8f, 3) })
        assertEquals("07-12-2026", summaryValue("2026-12-07"))
    }

    @Test fun unknownKeysOnlyCapitaliseTheFirstLetter() {
        assertEquals("Hari kerja efektif", summaryLabel("hari_kerja_efektif"))
    }
}
