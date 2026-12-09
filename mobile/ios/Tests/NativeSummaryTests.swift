import XCTest
@testable import SimLahan

/// Fixture yang sama dengan Android NativeSummaryTest: label Indonesia, tanpa kode warna/jenis, tanggal mudah dibaca.
final class NativeSummaryTests: XCTestCase {
    func testCommandSummaryUsesIndonesianLabelsAndReadableValues() {
        let data = JSONValue.parse(##"{"counts":{"total":136,"pro_pct":56.0},"activities_week":[{"type":"komsos","label":"Komsos","color":"#0b5fcc","count":8}],"korwil_id":3,"updated_at":"2026-12-08","kind":"bidang"}"##)
        let lines = summaryLines(data).map { "\($0.0): \($0.1)" }
        XCTAssertEqual(lines, ["Kegiatan 7 hari 1 · Jumlah: 8", "Kegiatan 7 hari 1 · Jenis: Komsos", "Jumlah warga · Dukungan (%): 56", "Jumlah warga · Total: 136", "Diperbarui: 08-12-2026"])
    }
    func testDecimalsUseIndonesianSeparatorsLikeAndroid() {
        XCTAssertEqual([56.0, 100.0, 1234.5].map(slDecimal), ["56,0", "100,0", "1.234,5"])
    }
    func testUnknownKeysOnlyCapitaliseTheFirstLetter() {
        XCTAssertEqual(summaryLabel("hari_kerja_efektif"), "Hari kerja efektif")
    }
}
