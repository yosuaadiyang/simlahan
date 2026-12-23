"""Layanan Kerja Sama Kawasan: tahap, LoI, alur direktorat, hitung spasial."""

from decimal import Decimal

import pytest
from django.contrib.gis.geos import MultiPolygon, Polygon
from django.core import mail
from django.core.exceptions import PermissionDenied, ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile

from alokasi import enums as alokasi_enums
from alokasi import investment_services as inv
from alokasi.investment_forms import InvestmentRequestForm
from alokasi.models import InvestmentEvent, InvestmentSector, LandPlot
from asetlahan.enums import OverlayKind
from asetlahan.models import MapOverlay, MapOverlayFeature
from kawasan import builtin, enums, impor_lot, services, spatial
from kawasan.models import (
    CompanyRegister,
    Directorate,
    KawasanTask,
    LandUse,
    Lot,
    RequestRoute,
    RouteStep,
    Stage,
)
from utils.group_permissions import UserGroup

from .conftest import pdf_file

S = alokasi_enums.InvestmentStatus
P = enums.PublicStatus


def open_for_loi(plots):
    """Hanya lot di tahap "Tersedia" yang menerima LoI dari portal."""
    Lot.objects.filter(plot__in=plots, stage=None).update(
        stage=Stage.objects.get(order=0)
    )


def _form_data(plots=(), **overrides):
    data = {
        "scheme": alokasi_enums.InvestmentScheme.ALLOCATION,
        "sector": InvestmentSector.objects.get(name="Industri").pk,
        "project_name": "Pabrik Panel Surya",
        "activity": "Produksi panel surya.",
        "investment_value": "30000000000",
        "workforce": "100",
        "capital_origin": alokasi_enums.CapitalOrigin.DOMESTIC,
        "agree": "on",
        "plots": [p.pk for p in plots],
        "signer_name": "Rina",
        "signer_position": "Direktur",
    }
    data.update(overrides)
    return data


def _files():
    return {"signed_loi": pdf_file("loi.pdf"), "area_map": pdf_file("peta.pdf")}


def submit(applicant, plots, **overrides):
    open_for_loi(plots)
    form = InvestmentRequestForm(_form_data(plots, **overrides), _files())
    assert form.is_valid(), form.errors
    return inv.submit_request(applicant, form)


# --------------------------------------------------------------------------
# Data bawaan & hitungan
# --------------------------------------------------------------------------


def test_builtin_install_is_idempotent(kawasan):
    assert Stage.objects.count() == len(builtin.STAGES) == 13
    assert LandUse.objects.count() == len(builtin.LAND_USES)
    assert RouteStep.objects.count() == len(builtin.ROUTE_STEPS)
    stage = Stage.objects.get(order=3)
    stage.name = "Diubah"
    stage.save()
    builtin.install(__import__("django.apps").apps.apps)
    assert Stage.objects.count() == 13
    assert Stage.objects.get(order=3).name == "Diubah"
    builtin.install(__import__("django.apps").apps.apps, reset=True)
    assert Stage.objects.get(order=3).name != "Diubah"


def test_envelope_rules(kawasan):
    use = LandUse.objects.get(name="Industri")
    use.kdb, use.klb, use.kdh, use.max_floors = (
        Decimal("60"),
        Decimal("1.8"),
        Decimal("10"),
        4,
    )
    use.floor_height_m = Decimal("6")
    env = spatial.envelope(Decimal("10000"), use)
    assert env["footprint_m2"] == 6000
    assert env["gfa_m2"] == 18000
    assert env["floors_by_klb"] == 3 and env["floors"] == 3
    assert env["gfa_effective_m2"] == 18000
    assert env["height_m"] == 18.0
    assert env["rth_min_m2"] == 1000
    use.max_floors = 2
    env = spatial.envelope(Decimal("10000"), use)
    assert env["floors"] == 2 and env["limited_by_height"]
    assert env["gfa_effective_m2"] == 12000
    assert spatial.envelope(Decimal("10000"), None) is None
    conservation = LandUse.objects.get(name="RTH / Konservasi")
    assert spatial.envelope(Decimal("10000"), conservation)["floors"] == 1


def test_forest_and_control_metrics(lot):
    geometry = lot.plot.geometry
    xmin, ymin, xmax, ymax = geometry.extent
    mid = (xmin + xmax) / 2
    forest = MapOverlay.objects.create(name="Hutan", kind=OverlayKind.FOREST)
    half = MultiPolygon(
        Polygon(((xmin, ymin), (mid, ymin), (mid, ymax), (xmin, ymax), (xmin, ymin))),
        srid=4326,
    )
    other = MultiPolygon(
        Polygon(((mid, ymin), (xmax, ymin), (xmax, ymax), (mid, ymax), (mid, ymin))),
        srid=4326,
    )
    MapOverlayFeature.objects.create(
        overlay=forest, geometry=half, properties={"Kode fungsi": "HPK"}
    )
    MapOverlayFeature.objects.create(
        overlay=forest, geometry=other, properties={"Kode fungsi": "APL"}
    )
    control = MapOverlay.objects.create(
        name="Penguasaan", kind=OverlayKind.CADASTRE, source="KMZ: Data Penguasaan"
    )
    MapOverlayFeature.objects.create(
        overlay=control, geometry=half, properties={"Keterangan lahan": "Diserahkan"}
    )
    spatial.compute_metrics(lot)
    lot.refresh_from_db()
    total = float(lot.area_m2 if lot.plot.area_m2 else 0)
    assert set(lot.forest_classes) == {"HPK", "APL"}
    area = float(spatial._area(geometry))
    assert lot.forest_classes["HPK"] == pytest.approx(area / 2, rel=0.01)
    # Hanya kode di pengaturan (HPK) yang perlu HPL; APL tidak.
    assert float(lot.forest_need_hpl_m2) == pytest.approx(area / 2, rel=0.01)
    assert lot.control_classes == {"Diserahkan": pytest.approx(area / 2, rel=0.01)}
    assert float(lot.control_m2) == pytest.approx(area / 2, rel=0.01)
    assert lot.metrics_at is not None
    assert total > 0


def test_slivers_ignored(lot):
    geometry = lot.plot.geometry
    xmin, ymin, xmax, ymax = geometry.extent
    forest = MapOverlay.objects.create(name="Hutan", kind=OverlayKind.FOREST)
    sliver = MultiPolygon(
        Polygon(
            (
                (xmax - 0.00000001, ymin),
                (xmax + 0.01, ymin),
                (xmax + 0.01, ymax),
                (xmax - 0.00000001, ymax),
                (xmax - 0.00000001, ymin),
            )
        ),
        srid=4326,
    )
    MapOverlayFeature.objects.create(
        overlay=forest, geometry=sliver, properties={"Kode fungsi": "HL"}
    )
    classes, need = spatial.forest_breakdown(geometry)
    assert classes == {} and need == 0


def test_assign_areas(make_lot, zone):
    lot = make_lot()
    assert spatial.assign_areas() == 1
    lot.refresh_from_db()
    assert lot.zone == zone and lot.region == zone.region
    assert spatial.assign_areas() == 0


# --------------------------------------------------------------------------
# Tahap & status publik
# --------------------------------------------------------------------------


def test_stage_and_tracks_are_logged(lot, officer):
    stage = Stage.objects.get(order=2)
    services.set_stage(lot, officer, stage, "uji")
    services.set_stage(lot, officer, stage, "sama")  # tidak dicatat dua kali
    services.set_track(lot, officer, "hpl", 2, "")
    services.set_track(lot, officer, "pl", 1, "Menunggu jawaban")
    lot.refresh_from_db()
    assert (
        lot.stage == stage and lot.hpl_step == 2 and lot.pl_note == "Menunggu jawaban"
    )
    events = list(lot.events.order_by("pk"))
    assert [e.track for e in events] == ["kerja_sama", "hpl", "pl"]
    assert events[0].note == "uji" and events[0].actor == officer
    with pytest.raises(ValidationError):
        services.set_track(lot, officer, "hpl", 9)
    dates = services.stage_dates(lot)
    assert stage.pk in dates


def test_public_status(lot, applicant, kawasan):
    plot = lot.plot
    assert services.public_status(lot) == P.INFO  # tahap belum diisi
    services.set_stage(lot, None, Stage.objects.get(order=0))
    lot.refresh_from_db()
    assert services.public_status(lot) == P.AVAILABLE
    assert services.loi_open(lot, P.AVAILABLE)
    submit(applicant, [plot])
    assert services.public_status(lot) == P.VERIFYING
    services.set_stage(lot, None, Stage.objects.get(order=2))
    lot.refresh_from_db()
    assert services.public_status(lot) == P.RESERVED
    services.set_stage(lot, None, Stage.objects.get(order=kawasan.public_activity_from))
    lot.refresh_from_db()
    assert services.public_status(lot) == P.ACTIVE
    lot.public_visibility = enums.PublicVisibility.HIDE
    lot.save()
    plot.refresh_from_db()
    assert plot.is_published is False


def test_open_and_close_for_loi(lot, officer):
    services.set_loi_open(lot, officer, False)
    lot.plot.refresh_from_db()
    assert lot.plot.status == alokasi_enums.PlotStatus.CLOSED
    services.set_loi_open(lot, officer, True)
    lot.refresh_from_db()
    assert lot.plot.status == alokasi_enums.PlotStatus.AVAILABLE
    assert lot.plot.is_published and lot.stage.order == 0
    # Lot yang sudah berjalan tahap kerja samanya tidak bisa dibuka ulang.
    lot = services.set_stage(lot, officer, Stage.objects.get(order=2), "")
    with pytest.raises(ValidationError):
        services.set_loi_open(lot, officer, True)
    lot = services.set_stage(lot, officer, Stage.objects.get(order=0), "")
    lot.plot.status = alokasi_enums.PlotStatus.ALLOCATED
    lot.plot.save()
    with pytest.raises(ValidationError):
        services.set_loi_open(lot, officer, True)


def test_admin_form_changes_are_logged(lot, officer):
    before = {"stage_id": None, "hpl_step": 0, "pl_step": 0, "cc_step": 0}
    lot.stage = Stage.objects.get(order=4)
    lot.cc_step = 2
    lot.save()
    services.log_admin_changes(lot, before, officer, "admin")
    assert sorted(e.track for e in lot.events.all()) == ["cc", "kerja_sama"]


# --------------------------------------------------------------------------
# LoI & alur direktorat
# --------------------------------------------------------------------------


def test_kawasan_lot_requires_loi_files(lot, applicant, kawasan):
    open_for_loi([lot.plot])
    form = InvestmentRequestForm(_form_data([lot.plot], signer_name=""))
    assert not form.is_valid()
    for name in ("signed_loi", "area_map", "signer_name"):
        assert name in form.errors
    kawasan.require_loi_files = False
    kawasan.save()
    form = InvestmentRequestForm(_form_data([lot.plot], signer_name=""))
    assert form.is_valid(), form.errors


def test_request_starts_route_and_notifies(
    lot, applicant, django_capture_on_commit_callbacks
):
    member = __import__("django.contrib.auth").contrib.auth.get_user_model()
    user = member.objects.create_user("dbi", email="dbi@contoh.id", password="x")
    first = RouteStep.objects.order_by("order").first()
    first.directorate.members.add(user)
    with django_capture_on_commit_callbacks(execute=True):
        investment = submit(applicant, [lot.plot])
    route = RequestRoute.objects.get(request=investment)
    assert route.step == first
    task = KawasanTask.objects.get(request=investment)
    assert task.directorate == first.directorate and task.due_date is not None
    assert any("dbi@contoh.id" in m.to for m in mail.outbox)


def test_forward_permissions(lot, applicant, officer, verifier, django_user_model):
    investment = submit(applicant, [lot.plot])
    route = services.ensure_route(investment)
    steps = list(RouteStep.objects.order_by("order"))
    # Tim verifikasi bukan anggota direktorat langkah 1: ditolak.
    with pytest.raises(PermissionDenied):
        services.forward(investment, verifier, steps[1])
    steps[0].directorate.members.add(verifier)
    route = services.forward(investment, verifier, steps[2], "lanjut")
    assert route.step == steps[2]
    assert (
        KawasanTask.objects.get(request=investment, step=steps[0]).status == "selesai"
    )
    with pytest.raises(ValidationError):
        services.forward(investment, officer, steps[1])  # mundur tidak boleh
    route = services.forward(investment, officer, None)
    assert route.step is None
    assert services.route_progress(route)["percent"] == 100
    assert [e.step_label for e in route.events.order_by("pk")][
        -1
    ] == "Alur internal selesai"


def test_accept_loi_reserves_lots_and_registers(
    make_lot, applicant, officer, make_applicant
):
    first, second = make_lot(), make_lot()
    second.plot.area_m2 = Decimal("98000")
    second.plot.save()
    investment = submit(applicant, [first.plot, second.plot])
    lots = services.accept_loi(investment, officer, "Selamat")
    assert len(lots) == 2
    for lot in lots:
        lot.refresh_from_db()
        lot.plot.refresh_from_db()
        assert lot.plot.status == alokasi_enums.PlotStatus.RESERVED
        assert lot.investor == applicant and lot.investment_request == investment
        assert lot.stage.order == 1
    first.refresh_from_db()
    second.refresh_from_db()
    # Nilai investasi & tenaga kerja dibagi sebanding luas, jumlahnya utuh.
    assert first.investment_value + second.investment_value == Decimal("30000000000")
    assert second.investment_value == 2 * first.investment_value
    assert first.workforce + second.workforce == 100
    register = CompanyRegister.objects.get(name=applicant.name)
    assert register.status == enums.RegisterStatus.LOI
    assert set(register.lots.all()) == {first, second}
    investment.refresh_from_db()
    assert investment.status == S.REVIEW
    assert investment.route.loi_accepted_at is not None
    with pytest.raises(ValidationError):
        services.accept_loi(investment, officer)
    # Investor lain tidak dapat mengajukan lot yang sudah dipesan LoI.
    other = make_applicant()
    form = InvestmentRequestForm(_form_data([first.plot]), _files())
    assert not form.is_valid()
    assert "plots" in form.errors
    assert other is not None


def test_accept_loi_requires_permission(lot, applicant, verifier):
    investment = submit(applicant, [lot.plot])
    with pytest.raises(PermissionDenied):
        services.accept_loi(investment, verifier)


def test_rejection_releases_loi(lot, applicant, officer):
    investment = submit(applicant, [lot.plot])
    services.accept_loi(investment, officer)
    inv.reject(investment, officer, "Tidak sesuai tata ruang")
    lot.refresh_from_db()
    lot.plot.refresh_from_db()
    assert lot.plot.status == alokasi_enums.PlotStatus.AVAILABLE
    assert lot.investor is None and lot.investment_request is None
    assert lot.stage.order == 0
    assert CompanyRegister.objects.get(name=applicant.name).status == "booking"
    assert InvestmentEvent.objects.filter(
        request=investment, status=S.REJECTED
    ).exists()


def test_recap_totals(make_lot, region, officer):
    a = make_lot(region=region)
    make_lot()
    services.set_stage(a, officer, Stage.objects.get(order=1))
    data = services.recap()
    assert data["total"]["lots"] == 2
    assert [row["label"] for row in data["regions"]][0] == region.name
    assert sum(g["lots"] for g in data["stage_groups"]) == 2
    assert round(sum(g["percent"] for g in data["stage_groups"])) == 100


def test_directorate_workload(lot, applicant):
    investment = submit(applicant, [lot.plot])
    services.ensure_route(investment)
    rows = {row["directorate"].short_name: row for row in services.workload()}
    assert rows["DBI"]["requests"] == 1 and rows["DBI"]["tasks"] == 1
    assert isinstance(Directorate.objects.first().label, str)


# --------------------------------------------------------------------------
# Impor lot dari KMZ/KML
# --------------------------------------------------------------------------


def _feature(use, sub, x, island="Pulau Uji"):
    return (
        use,
        MultiPolygon(
            Polygon(
                ((x, 0.8), (x + 0.002, 0.8), (x + 0.002, 0.802), (x, 0.802), (x, 0.8))
            ),
            srid=4326,
        ),
        {
            "Peruntukan": use,
            "Sub-lot": sub,
            "Pulau": island,
            "Wilayah": "Kawasan bebas",
        },
    )


def test_import_lots_groups_and_is_idempotent(kawasan):
    features = [
        _feature("INDUSTRI", "45-A", 104.10),
        _feature("INDUSTRI", "45-A", 104.102),  # poligon kedua sub-lot sama
        _feature("KOMERSIAL & SPU", "7", 104.11),
        _feature("PARIWISATA", "7", 104.12),  # nomor sama, peruntukan beda
        _feature("AREA PULAU SEKITAR", "", 104.13),
    ]
    rows = impor_lot.group_features(features)
    assert [r.code for r in rows] == [
        "KR-45-A",
        "KR-7",
        "KR-7-PARIWISATA",
        "KR-AREA-PULAU-SEKITAR",
    ]
    assert len(rows[0].polygons) == 2
    assert rows[1].use == "Campuran" and rows[1].name == "Komersial & SPU · lot 7"
    result = impor_lot.apply(rows)
    assert result["created"] == 4
    lot = Lot.objects.get(plot__code="KR-45-A")
    assert lot.plot.status == alokasi_enums.PlotStatus.CLOSED
    assert lot.plot.is_published is False
    assert lot.sublot == "45-A" and lot.island == "Pulau Uji"
    assert lot.free_zone_status == "Kawasan bebas"
    assert lot.land_use.name == "Industri"
    assert lot.plot.area_m2 > 0
    assert LandUse.objects.filter(name="Area Pulau Sekitar").exists()
    lot.plot.status = alokasi_enums.PlotStatus.AVAILABLE
    lot.plot.save()
    result = impor_lot.apply(impor_lot.group_features(features))
    assert result == {
        "created": 0,
        "updated": 4,
        "regions": 0,
        "zones": 0,
        "assigned": 0,
    }
    lot.plot.refresh_from_db()
    # Impor ulang tidak mengubah status yang diatur petugas.
    assert lot.plot.status == alokasi_enums.PlotStatus.AVAILABLE
    assert LandPlot.objects.filter(code__startswith="KR-").count() == 4


def test_import_lots_rejects_empty(kawasan):
    with pytest.raises(impor_lot.LotImportError):
        impor_lot.group_features([])


def test_letter_file_validation(lot, officer):
    from kawasan.forms import LetterForm

    form = LetterForm(
        {"date": "2026-11-01", "direction": "masuk", "subject": "Uji"},
        {"file": SimpleUploadedFile("x.pdf", b"bukan pdf", "application/pdf")},
    )
    assert not form.is_valid()
    assert "file" in form.errors
    assert UserGroup.PETUGAS_ALOKASI
