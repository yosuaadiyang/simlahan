"""Status lot di semua halaman portal sama dengan peta kawasan publik."""

import pytest
from django.urls import reverse

from alokasi import enums as alokasi_enums
from alokasi.investment_forms import available_plots, interest_plots
from kawasan import enums, services
from kawasan.models import Lot

pytestmark = pytest.mark.django_db


@pytest.fixture
def taken(lot):
    """Lahannya masih "Tersedia", tetapi lotnya sudah di tahap kerja sama."""
    plot = lot.plot
    plot.status = alokasi_enums.PlotStatus.AVAILABLE
    plot.is_published = plot.offer_allocation = True
    plot.save()
    services.set_stage(lot, None, services.stage_by_order(2))
    lot.refresh_from_db()
    return lot


def _detail(client, lot):
    return client.get(reverse("portal:plot_detail", args=[lot.code])).content.decode()


def test_reserved_lot_is_not_offered_anywhere(client, taken):
    assert services.held_plots() == {taken.plot_id: enums.PublicStatus.RESERVED}
    page = _detail(client, taken)
    assert "Sudah dipesan" in page and "badge-tersedia" not in page
    assert "Ajukan minat investasi" not in page
    assert "Permohonan alokasi langsung" not in page
    assert "sedang tidak menerima permohonan" in page

    form = client.get(
        reverse("portal:investment_request_create"), {"lahan": taken.code}
    )
    assert form.context["closed_codes"] == [taken.code]
    assert taken.plot not in interest_plots()
    # Petugas tetap dapat menawarkannya kepada investor lot itu.
    assert taken.plot in available_plots()

    home = client.get(reverse("portal:home"))
    assert not home.context["stats"]["total"]


def test_plot_list_filters_and_colours_follow_the_lot(client, taken):
    url, data = reverse("portal:plot_list"), reverse("portal:plot_geojson")
    assert taken.code not in client.get(url, {"status": "tersedia"}).content.decode()
    page = client.get(url, {"status": "dipesan"}).content.decode()
    assert taken.code in page and "Sudah dipesan" in page
    row = client.get(data).json()["features"][0]["properties"]
    assert (row["status"], row["status_label"]) == ("dipesan", "Sudah dipesan")


def test_open_lot_can_be_requested_again(client, taken):
    services.set_stage(taken, None, services.stage_by_order(0))
    assert services.held_plots() == {}
    page = _detail(client, taken)
    assert "Ajukan minat investasi" in page and "badge-tersedia" in page
    form = client.get(
        reverse("portal:investment_request_create"), {"lahan": taken.code}
    )
    assert form.context["closed_codes"] == []


def test_lot_without_stage_asks_to_contact_the_manager(client, taken):
    Lot.objects.filter(pk=taken.pk).update(stage=None)
    page = _detail(client, taken)
    assert "Hubungi pengelola" in page and "Ajukan minat investasi" not in page
