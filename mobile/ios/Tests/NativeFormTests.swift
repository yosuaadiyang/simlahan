import XCTest
@testable import SimLahan

/// Formulir pendek dan LoI per langkah, dengan formulir dari kontrak bersama; padanan Android: WorkflowSubmitTest.kt dan KawasanUiTest.kt.
final class NativeFormTests: XCTestCase {
    private func loi() throws -> JSONValue { try XCTUnwrap(sharedContract("loi-form", for: Self.self)["forms"].items.first) }
    private func field(_ form: NativeForm, _ name: String) throws -> JSONValue { try XCTUnwrap(form.fields.first { $0["name"].text == name }) }
    private func marked(_ form: NativeForm) -> [String] { form.fields.filter { !$0["errors"].items.isEmpty }.map { $0["name"].text } }

    func testEveryFieldBelongsToExactlyOneStep() throws {
        let form = NativeForm(try loi())
        XCTAssertEqual(form.steps.map { $0["title"].text }, ["Lokasi", "Rencana usaha", "Perusahaan", "Surat minat", "Periksa dan kirim"])
        let placed = form.steps.indices.flatMap { form.stepFields($0).map { $0["name"].text } }
        XCTAssertEqual(placed.count, Set(placed).count)
        XCTAssertEqual(Set(placed), Set(form.fields.filter { $0["type"].text != "hidden" }.map { $0["name"].text }))
        XCTAssertEqual(form.extras(3).map { $0["attach"].text }, ["", "area_map"])
        XCTAssertTrue(form.extras(0).isEmpty)
    }
    func testStepsStopAtEmptyRequiredFields() throws {
        var form = NativeForm(try loi())
        XCTAssertTrue(form.next())
        XCTAssertFalse(form.next())
        XCTAssertEqual(form.step, 1)
        XCTAssertEqual(marked(form), ["project_name", "activity", "investment_value"])
        form.values["project_name"] = .string("Pabrik"); form.values["activity"] = .string("Produksi"); form.values["investment_value"] = .string("30000000000")
        XCTAssertTrue(form.next())
        XCTAssertEqual(form.step, 2)
        XCTAssertEqual(marked(form), [])
        // Kiriman berhenti di langkah pertama yang belum lengkap.
        form.open(4)
        XCTAssertTrue(form.isLast)
        XCTAssertFalse(form.readyToSubmit())
        XCTAssertEqual(form.step, 2)
    }
    func testReviewShowsReadableAnswersWithoutPasswords() throws {
        var form = NativeForm(try loi())
        form.values["investment_value"] = .string("30000000000"); form.values["akun-password1"] = .string("rahasia-sekali"); form.values["target_start"] = .string("2027-03-01")
        form.values["requested_area_geojson"] = JSONValue.parse(#"{"type":"Polygon","coordinates":[]}"#)
        form.attachments["signed_loi"] = URL(fileURLWithPath: "/tmp/surat.pdf")
        XCTAssertEqual(form.answer(try field(form, "investment_value")), "30.000.000.000")
        XCTAssertEqual(form.answer(try field(form, "akun-password1")), "")
        XCTAssertEqual(form.answer(try field(form, "target_start")), "01-03-2027")
        XCTAssertEqual(form.answer(try field(form, "requested_area_geojson")), "Sudah digambar di peta")
        XCTAssertEqual(form.answer(try field(form, "signed_loi")), "Berkas PDF terlampir")
        XCTAssertEqual(form.answer(try field(form, "agree")), "Tidak")
        XCTAssertTrue(form.answer(try field(form, "plots")).hasPrefix("CONTOH-RMP-10"))
    }
    func testDraftSkipsPasswordsAndKeepsTheLotJustPicked() throws {
        var first = NativeForm(try loi())
        XCTAssertFalse(first.isEdited)
        first.values["project_name"] = .string("Pabrik panel"); first.values["akun-password1"] = .string("rahasia-sekali"); first.values["plots"] = .array([.string("99")])
        XCTAssertTrue(first.isEdited)
        XCTAssertEqual(first.draftKey, "draft:workflow:/portal/investasi/ajukan/")
        XCTAssertFalse(first.draft.text.contains("rahasia-sekali"))
        var second = NativeForm(try loi())
        second.restore(JSONValue.parse(first.draft.text))
        XCTAssertEqual(second.values["project_name"], .string("Pabrik panel"))
        XCTAssertEqual(second.values["akun-password1"]?.text, "")
        XCTAssertEqual(second.values["plots"], .array([.string("10")]))
    }
    func testRejectedFormKeepsAnswersAndOpensTheWrongStep() throws {
        var form = NativeForm(try loi())
        form.values["project_name"] = .string("Pabrik panel"); form.attachments["signed_loi"] = URL(fileURLWithPath: "/tmp/surat.pdf")
        form.open(4)
        var raw = try loi().dictionary
        raw["has_errors"] = .bool(true); raw["messages"] = .array([.string("Ada isian yang perlu diperbaiki. Berkas yang tadi dipilih perlu dipilih lagi.")])
        raw["fields"] = .array(raw["fields"]!.items.map { $0["name"].text == "akun-email" ? .object($0.dictionary.merging(["errors": .array([.string("Surel sudah terdaftar.")])]) { _, new in new }) : $0 })
        XCTAssertEqual(form.reject(.object(raw)), "Ada isian yang perlu diperbaiki.")
        XCTAssertEqual(form.step, 2)
        XCTAssertEqual(marked(form), ["akun-email"])
        XCTAssertEqual(form.values["project_name"], .string("Pabrik panel"))
        XCTAssertEqual(form.attachments.count, 1)
    }
    func testShortFormsOpenAsSheetsAndStopAtEmptyFields() {
        var form = NativeForm(JSONValue.parse(#"{"title":"Balas","button":"Kirim pesan","fields":[{"name":"token","type":"hidden","value":"x"},{"name":"isi","label":"Pesan","type":"multiline","required":true,"value":""},{"name":"berkas","label":"Berkas","type":"file"}]}"#))
        XCTAssertTrue(form.isCompact); XCTAssertEqual(form.submitTitle, "Kirim pesan")
        XCTAssertFalse(form.readyToSubmit()); XCTAssertEqual(form.firstError, "isi")
        XCTAssertFalse(form.isEdited)
        form.values["isi"] = .string("Halo"); form.attachments["berkas\u{001f}1"] = URL(fileURLWithPath: "/tmp/a.pdf"); form.attachments["lain"] = URL(fileURLWithPath: "/tmp/b.pdf")
        XCTAssertTrue(form.readyToSubmit()); XCTAssertNil(form.firstError); XCTAssertTrue(form.isEdited)
        XCTAssertEqual(form.payload(button: JSONValue.parse(#"{"name":"aksi","value":"kirim"}"#)), JSONValue.parse(#"{"token":"x","isi":"Halo","aksi":"kirim"}"#))
        XCTAssertEqual(Array(form.sentFiles.keys), ["berkas\u{001f}1"])
        XCTAssertFalse(NativeForm(JSONValue.parse(#"{"fields":[{"name":"titik","type":"geometry"}]}"#)).isCompact)
    }
    func testInlineRowsFollowTheServerTemplate() {
        var form = NativeForm(JSONValue.parse(#"{"fields":[{"name":"nama","type":"text","required":true,"value":"A"},{"name":"foto-TOTAL_FORMS","type":"hidden","value":"0"}],"inlines":[{"prefix":"foto","max_num":1,"template":[{"name":"foto-__prefix__-judul","type":"text","required":true,"value":""}]}]}"#))
        form.addInline(form.inlines[0]); form.addInline(form.inlines[0])
        XCTAssertEqual(form.fields.map { $0["name"].text }, ["nama", "foto-TOTAL_FORMS", "foto-0-judul"])
        XCTAssertEqual(form.values["foto-TOTAL_FORMS"]?.text, "1")
        XCTAssertTrue(form.readyToSubmit())
    }
}
