import io
from decimal import Decimal

import pytest
from django.core.management import call_command
from django.http import QueryDict

from persuratan import builtin, fields, render
from persuratan.admin import LetterTypeForm
from persuratan.models import LetterCategory, LetterType, PersuratanSettings


def test_terbilang():
    assert fields.terbilang(0) == "nol"
    assert fields.terbilang(11) == "sebelas"
    assert fields.terbilang(1100) == "seribu seratus"
    assert (
        fields.terbilang(37_750_000)
        == "tiga puluh tujuh juta tujuh ratus lima puluh ribu"
    )
    assert fields.terbilang_rupiah(Decimal("2000000000")) == "Dua miliar rupiah"


def test_values_from_post_and_render():
    schema = fields.validate_schema(
        [
            {"key": "rincian", "label": "Rincian", "type": "tabel_item"},
            {"key": "tanggal", "label": "Tanggal", "type": "tanggal", "required": True},
            {"key": "catatan", "label": "Catatan", "type": "teks"},
            {"key": "acara", "label": "Acara", "type": "daftar_bernomor"},
        ]
    )
    data = QueryDict(mutable=True)
    data.setlist("isian__rincian__uraian", ["Sewa", ""])
    data.setlist("isian__rincian__jumlah", ["3", ""])
    data.setlist("isian__rincian__satuan", ["bulan", ""])
    data.setlist("isian__rincian__harga", ["12.500.000", ""])
    data["isian__tanggal"] = "2026-11-29"
    data["isian__catatan"] = "<script>alert(1)</script>"
    data["isian__acara"] = "Pembukaan\n\nDiskusi"
    values, errors = fields.values_from_post(schema, data)
    assert not errors
    assert values["rincian"] == [
        {"uraian": "Sewa", "jumlah": "3", "satuan": "bulan", "harga": "12500000"}
    ]
    assert values["acara"] == ["Pembukaan", "Diskusi"]
    shown = fields.render_values(schema, values, {})
    assert "Rp37.500.000" in shown["rincian"]
    assert shown["rincian_terbilang"].startswith("Tiga puluh tujuh juta")
    assert "<script" not in shown["catatan"]
    assert shown["acara"] == "<ol><li>Pembukaan</li><li>Diskusi</li></ol>"
    assert fields.missing_required(schema, {}, set()) == ["Tanggal"]


def test_invalid_schema_rejected():
    with pytest.raises(Exception):
        fields.validate_schema([{"key": "Bad Key", "label": "x", "type": "teks"}])
    with pytest.raises(Exception):
        fields.validate_schema([{"key": "a", "label": "x", "type": "tidak_ada"}])


def test_unknown_fields_detected():
    assert render.unknown_fields("{{ surat.nomor }} {{ isian.x }}", []) == ["isian.x"]
    schema = [{"key": "rincian", "type": "tabel_item"}]
    assert render.unknown_fields("{{ isian.rincian_total }}", schema) == []


def test_builtin_install_is_idempotent(seeded):
    assert LetterType.objects.count() == len(builtin.TYPES)
    assert LetterCategory.objects.count() == len(builtin.CATEGORIES)
    assert builtin.install(LetterCategory, LetterType, PersuratanSettings) == 0
    for item in LetterType.objects.all():
        fields.validate_schema(item.fields)
        assert not render.unknown_fields(item.template_body, item.fields), item.code


def test_reinstall_restores_template(seeded):
    item = LetterType.objects.get(code="A.1.2")
    original = item.template_body
    item.template_body = "<p>diubah</p>"
    item.save()
    call_command("persuratan_bawaan", stdout=io.StringIO())
    item.refresh_from_db()
    assert item.template_body == "<p>diubah</p>"
    call_command("persuratan_bawaan", "--ulang", stdout=io.StringIO())
    item.refresh_from_db()
    assert item.template_body == original
    assert item.template_version >= 2


def test_type_admin_form_rejects_unknown_field(seeded):
    category = LetterCategory.objects.first()
    form = LetterTypeForm(
        data={
            "category": category.pk,
            "code": "Z.1",
            "name": "Uji",
            "layout": "surat",
            "subjects": "",
            "template_body": "<p>{{ isian.tidak_ada }}</p>",
            "fields_json": "[]",
            "number_format": "",
            "order": 1,
            "is_active": "on",
            "template_version": 1,
        }
    )
    assert not form.is_valid()
    assert "isian.tidak_ada" in str(form.errors)
