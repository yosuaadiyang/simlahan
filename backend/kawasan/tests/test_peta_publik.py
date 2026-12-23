"""Peta kawasan publik (/portal/kawasan/peta/) dan ringkasan beranda portal."""

from decimal import Decimal

import pytest
from django.core.cache import cache
from django.urls import reverse

from alokasi import enums as alokasi_enums
from kawasan import enums, public_views
from kawasan.models import LandUse, Stage

from .test_services import submit

DATA = "kawasan-public-map-data"


@pytest.fixture
def lots(make_lot):
    """Satu lot terbit, satu belum dibuka, satu disembunyikan."""
    shown = make_lot(code="LOT-BUKA", stage=Stage.objects.get(order=0))
    closed = make_lot(code="LOT-TUTUP", investor_name="PT Rahasia")
    closed.plot.is_published = False
    closed.plot.status = alokasi_enums.PlotStatus.CLOSED
    closed.plot.save()
    hidden = make_lot(
        code="LOT-SEMBUNYI", public_visibility=enums.PublicVisibility.HIDE
    )
    return shown, closed, hidden


def _by_code(client):
    data = client.get(reverse(DATA)).json()
    return {f["properties"]["code"]: f["properties"] for f in data["lots"]["features"]}


def test_public_map_page_is_open_and_keeps_disclaimer(client, lots):
    response = client.get(reverse("kawasan-public-map"))
    body = response.content.decode()
    assert response.status_code == 200
    assert "Bukan aplikasi resmi pemerintah" in body
    assert reverse("portal:official_sources") in body


def test_public_map_shows_only_what_the_public_may_see(client, lots, kawasan):
    rows = _by_code(client)
    assert set(rows) == {"LOT-BUKA", "LOT-TUTUP"}
    assert rows["LOT-BUKA"]["loi"] and rows["LOT-BUKA"]["url"]
    assert not rows["LOT-TUTUP"]["loi"] and not rows["LOT-TUTUP"]["url"]
    body = client.get(reverse(DATA)).content.decode()
    assert "PT Rahasia" not in body and "LOT-SEMBUNYI" not in body

    kawasan.public_show_all = False
    kawasan.save()
    cache.clear()
    assert set(_by_code(client)) == {"LOT-BUKA"}


def test_public_map_data_uses_etag(client, lots):
    first = client.get(reverse(DATA))
    again = client.get(reverse(DATA), HTTP_IF_NONE_MATCH=first["ETag"])
    assert again.status_code == 304 and not again.content


def test_public_map_never_names_the_applicant(client, lots, applicant):
    submit(applicant, [lots[0].plot])
    cache.clear()
    body = client.get(reverse(DATA)).content.decode()
    assert applicant.name not in body and applicant.pic_name not in body


def test_ipl_rate_falls_back_to_land_use(client, lots):
    LandUse.objects.filter(name="Industri").update(ipl_rate_per_m2_year=Decimal(8500))
    lot = lots[0]
    lot.refresh_from_db()
    assert lot.effective_ipl_rate == Decimal(8500)
    lot.ipl_rate_per_m2_year = Decimal(12000)
    lot.save()
    cache.clear()
    assert _by_code(client)["LOT-BUKA"]["rate"] == 12000


def test_home_sheet_and_simulator(client, lots):
    data = public_views.home_payload()
    assert [row["code"] for row in data["lots"]] == ["LOT-BUKA", "LOT-TUTUP"]
    for row in data["lots"]:
        assert row["d"].startswith("M") and row["d"].endswith("Z")
        assert 0 <= row["x"] <= data["width"] and 0 <= row["y"] <= data["height"]
    assert sum(status["count"] for status in data["statuses"]) == 2
    assert data["uses"] and data["ticks"]["x"]
    body = client.get(reverse("portal:home")).content.decode()
    assert "LOT-BUKA" in body and "LOT-SEMBUNYI" not in body


def test_home_without_any_lot(client, kawasan):
    assert public_views.home_payload()["lots"] == []
    assert client.get(reverse("portal:home")).status_code == 200


def test_old_tracking_address_uses_the_shared_page(client, lots, applicant):
    investment = submit(applicant, [lots[0].plot])
    for name in ("kawasan-track", "portal:track"):
        cache.clear()
        page = client.get(reverse(name), {"nomor": investment.number})
        assert investment.number in page.content.decode()
        response = client.post(
            reverse(name),
            {"number": investment.number, "pin": investment.tracking_pin},
        )
        body = response.content.decode()
        assert investment.project_name in body and "LOT-BUKA" in body, name
        assert applicant.user.email not in body and applicant.phone not in body
        response = client.post(
            reverse(name), {"number": investment.number, "pin": "000000"}
        )
        body = response.content.decode()
        assert "Nomor atau PIN pelacakan tidak cocok" in body
        assert investment.project_name not in body
