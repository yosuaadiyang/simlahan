package id.web.ptijs.simlahan

import org.junit.Assert.assertEquals
import org.junit.Test

/** Nilai yang sama dengan iOS NativeValueTests: tanggal dan angka mudah dibaca dalam bahasa Indonesia. */
class NativeValueTest {
    @Test fun decimalsUseIndonesianSeparatorsLikeIos() {
        assertEquals(listOf("56", "100", "1.234,5"), listOf(56.0, 100.0, 1234.5).map(::slDecimal))
    }

    @Test fun chartGeometryAndLabelsMatchIos() {
        assertEquals("09-12-2026", chartLabel("2026-12-09"))
        assertEquals("Minggu 49", chartLabel("Minggu 49"))
        assertEquals(58f, chartX(0, 1, 8f, 100f))
        assertEquals(listOf(8f, 58f, 108f), (0..2).map { chartX(it, 3, 8f, 100f) })
        assertEquals(listOf(0, 1, 2, 2), listOf(0f, 58f, 100f, 116f).map { chartIndexAt(it, 116f, 8f, 3) })
        assertEquals("07-12-2026", summaryValue("2026-12-07"))
    }
}
