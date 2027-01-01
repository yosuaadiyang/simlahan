"""Halaman publik /aset/: peta berbagi baca-saja dan penerima laporan lapangan aset.

Laporan direkam petugas di pusat komando (tab Lapor, "Aset"), disimpan di
perangkat bila tanpa sinyal, lalu dikirim ke ``field_sync``. Sinkronisasi
idempoten lewat ``client_id`` sehingga pengiriman ulang tidak membuat laporan
ganda. Alamat aplikasi lapangan yang lama dialihkan ke pusat komando.
"""

import datetime
import uuid
from decimal import Decimal, InvalidOperation

from django.conf import settings
from django.contrib.gis.geos import Point
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.db.models import F
from django.http import Http404, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.utils.dateparse import parse_datetime
from django.utils.translation import gettext as _
from django.views.decorators.http import require_GET, require_POST, require_safe

from alokasi.templatetags.alokasi_tags import angka
from asetlahan import enums, geo, scope
from asetlahan.models import FieldReport, MapShare

MAX_FEATURES = 5000

# --------------------------------------------------------------------------
# Peta berbagi (tautan publik baca-saja)
# --------------------------------------------------------------------------


def _valid_share(token) -> MapShare:
    from asetlahan.admin import share_allowed_for

    share = get_object_or_404(
        MapShare.objects.select_related("created_by"), token=token
    )
    if not share.is_valid:
        raise Http404
    # Tautan tanpa pembuat (data lama/impor) tetap mengikuti masa berlakunya.
    if share.created_by_id is not None and not share_allowed_for(
        share, share.created_by
    ):
        raise Http404
    return share


@require_GET
def shared_map(request, token):
    share = _valid_share(token)
    MapShare.objects.filter(pk=share.pk).update(view_count=F("view_count") + 1)
    config = {
        "center": [settings.MAP_CENTER_LAT, settings.MAP_CENTER_LNG],
        "zoom": settings.MAP_DEFAULT_ZOOM,
        "data": reverse("asetlahan-share-data", args=[share.token]),
    }
    legend = []
    if share.assets.exists():
        labels = dict(enums.AssetStatus.choices)
        legend += [
            {"label": labels[key], "color": color}
            for key, color in enums.ASSET_STATUS_COLORS.items()
        ]
    if share.pengadaan_project_id:
        legend += [
            {"label": _("Bidang pengadaan"), "color": "#8250df"},
            {"label": _("Bidang sengketa"), "color": "#bf3989"},
        ]
    if share.resettlement_site_id:
        labels = dict(enums.ResettlementUnitStatus.choices)
        legend += [
            {"label": labels[key], "color": color}
            for key, color in enums.RESETTLEMENT_COLORS.items()
        ]
    response = render(
        request,
        "asetlahan/share_map.html",
        {"share": share, "map_config": config, "legend": legend},
    )
    response["X-Robots-Tag"] = "noindex, nofollow"
    return response


def _share_asset_features(share):
    for asset in share.assets.exclude(geometry__isnull=True)[:MAX_FEATURES]:
        rows = [
            [_("Status"), asset.get_status_display()],
            [_("Luas"), f"{angka(asset.area_m2 or 0, 2)} m²"],
            [
                _("Alas hak"),
                f"{asset.get_title_type_display()} {asset.title_number}".strip(),
            ],
        ]
        if share.show_owner_names and asset.registered_owner:
            rows.append([_("Pemegang hak"), asset.registered_owner])
        yield geo.feature(
            asset.geometry,
            {
                "title": f"{asset.code} – {asset.name}",
                "color": asset.status_color,
                "rows": rows,
            },
        )


def _share_parcel_features(share):
    from pengadaan.enums import PartyRole
    from pengadaan.models import AcquisitionParcel

    parcels = AcquisitionParcel.objects.filter(
        project_id=share.pengadaan_project_id
    ).exclude(geometry__isnull=True)
    for parcel in parcels.prefetch_related("parties")[:MAX_FEATURES]:
        rows = [
            [_("Status"), parcel.get_status_display()],
            [_("Luas terkena"), f"{angka(parcel.affected_area_m2 or 0, 2)} m²"],
        ]
        if share.show_owner_names:
            owners = [p.name for p in parcel.parties.all() if p.role == PartyRole.OWNER]
            if owners:
                rows.append([_("Pihak yang berhak"), ", ".join(owners)])
        yield geo.feature(
            parcel.geometry,
            {
                "title": _("Bidang %s") % parcel.parcel_number,
                "color": "#bf3989" if parcel.is_disputed else "#8250df",
                "rows": rows,
            },
        )


def _share_resettlement_features(share):
    site = share.resettlement_site
    yield geo.feature(
        site.geometry,
        {"title": site.name, "color": "#0969da", "outline": True, "rows": []},
    )
    for unit in site.units.exclude(geometry__isnull=True).select_related("household")[
        :MAX_FEATURES
    ]:
        rows = [
            [_("Status"), unit.get_status_display()],
            [_("Tipe"), unit.house_type or "-"],
        ]
        if share.show_owner_names and unit.household_id:
            rows.append([_("Kepala keluarga"), unit.household.head_name])
        yield geo.feature(
            unit.geometry,
            {
                "title": _("Kavling %s") % unit.unit_number,
                "color": enums.RESETTLEMENT_COLORS.get(unit.status, "#57606a"),
                "rows": rows,
            },
        )


@require_GET
def shared_map_data(request, token):
    share = _valid_share(token)
    features = list(_share_asset_features(share))
    if share.pengadaan_project_id:
        features.extend(_share_parcel_features(share))
    if share.resettlement_site_id:
        features.extend(_share_resettlement_features(share))
    response = JsonResponse(geo.collection(features))
    response["Cache-Control"] = "private, no-store"
    response["X-Robots-Tag"] = "noindex, nofollow"
    return response


# --------------------------------------------------------------------------
# Laporan lapangan aset (dikirim dari pusat komando, termasuk saat luring)
# --------------------------------------------------------------------------


@require_safe
def field_app(request):
    """Alamat lama aplikasi lapangan: kini tab Lapor di pusat komando."""
    return redirect("operasi-command")


@require_GET
def field_service_worker(request):
    """Pembersih untuk ponsel yang masih memasang aplikasi lapangan lama."""
    response = render(
        request,
        "asetlahan/field_sw.js",
        content_type="application/javascript; charset=utf-8",
    )
    response["Cache-Control"] = "no-cache"
    return response


def _parse_location(data):
    try:
        lat, lng = float(data.get("lat", "")), float(data.get("lng", ""))
    except ValueError:
        return None
    if not (-90 <= lat <= 90 and -180 <= lng <= 180):
        return None
    return Point(lng, lat, srid=4326)


def _parse_captured_at(value):
    now = timezone.now()
    try:
        captured_at = parse_datetime(value or "") or now
    except ValueError:
        # Format benar tetapi tanggal mustahil (mis. bulan 13).
        captured_at = now
    if timezone.is_naive(captured_at):
        captured_at = timezone.make_aware(captured_at)
    # Jam perangkat yang terlalu maju tidak boleh menghasilkan waktu di masa depan.
    return min(captured_at, now + datetime.timedelta(minutes=10))


def _parse_accuracy(value):
    # Decimal, bukan float: float 14.2 gagal validasi DecimalField(decimal_places=1).
    try:
        accuracy = Decimal(str(value)).quantize(Decimal("0.1")) if value else None
    except (InvalidOperation, ValueError):
        return None
    if accuracy is None or not accuracy.is_finite():
        return None
    return accuracy if 0 <= accuracy < 10_000_000 else None


def _parse_report(request):
    data = request.POST
    errors = {}
    try:
        client_id = uuid.UUID(data.get("client_id", ""))
    except ValueError:
        client_id = None
        errors["client_id"] = _("ID perangkat tidak sah.")
    location = _parse_location(data)
    if location is None:
        errors["location"] = _("Lokasi GPS tidak sah.")
    report_type = data.get("report_type") or enums.FieldReportType.PATROL
    if report_type not in enums.FieldReportType.values:
        errors["report_type"] = _("Jenis laporan tidak dikenal.")
    values = {
        "client_id": client_id,
        "report_type": report_type,
        "captured_at": _parse_captured_at(data.get("captured_at")),
        "location": location,
        "accuracy_m": _parse_accuracy(data.get("accuracy")),
        "note": (data.get("note") or "")[:5000],
    }
    return values, errors


def _duplicate(request, client_id):
    """Laporan dengan ID perangkat yang sama milik petugas ini (kirim ulang)."""
    existing = FieldReport.objects.filter(client_id=client_id).first()
    if existing is None:
        return None
    if existing.reported_by_id != request.user.pk:
        # ID milik laporan petugas lain: jangan bocorkan ID laporannya.
        return JsonResponse(
            {"errors": {"client_id": [_("ID perangkat sudah dipakai laporan lain.")]}},
            status=400,
        )
    return JsonResponse({"id": existing.pk, "duplicate": True})


def _place_report(report, user) -> None:
    """Aset & unit layanan laporan. Hanya aset di unit layanan petugas (bukan
    aset unit lain di titik yang sama)."""
    report.asset = geo.asset_at(report.location, user)
    if report.asset is not None:
        return
    report.service_unit = scope.default_unit(user)
    if report.service_unit is None and user.service_units.exists():
        # Tanpa unit, laporan (catatan & foto) terlihat oleh semua unit.
        raise ValidationError(
            {
                "location": [
                    _(
                        "Titik ini di luar aset unit Anda dan akun Anda "
                        "memiliki beberapa unit layanan. Laporkan dari "
                        "lokasi aset atau minta Administrator mengatur unit."
                    )
                ]
            }
        )


@require_POST
def field_sync(request):
    user = request.user
    if not (user.is_authenticated and user.is_active and user.is_staff):
        # JSON 401, bukan pengalihan ke halaman masuk: pengalihan dibaca antrean
        # di ponsel sebagai "terkirim" dan laporannya ikut terhapus.
        return JsonResponse(
            {"error": _("Sesi berakhir. Silakan masuk kembali.")}, status=401
        )
    if not user.has_perm("asetlahan.add_fieldreport"):
        return JsonResponse(
            {"error": _("Tidak berhak mengirim laporan lapangan.")}, status=403
        )
    values, errors = _parse_report(request)
    if errors:
        return JsonResponse({"errors": errors}, status=400)
    duplicate = _duplicate(request, values["client_id"])
    if duplicate is not None:
        return duplicate
    report = FieldReport(**values, reported_by=request.user)
    if request.FILES.get("photo"):
        report.photo = request.FILES["photo"]
    try:
        report.full_clean(
            exclude=["asset", "service_unit", "encroachment", "reported_by"],
            validate_unique=False,
        )
        _place_report(report, request.user)
        with transaction.atomic():
            report.save()
    except ValidationError as error:
        return JsonResponse({"errors": error.message_dict}, status=400)
    except IntegrityError:
        if report.photo:
            # Berkas sudah tertulis sebelum baris gagal disimpan (kirim ulang
            # bersamaan); hapus agar tidak menjadi berkas yatim.
            report.photo.delete(save=False)
        return _duplicate(request, values["client_id"]) or JsonResponse(
            {"errors": {"client_id": [_("Laporan gagal disimpan.")]}}, status=400
        )
    return JsonResponse(
        {"id": report.pk, "duplicate": False, "asset": str(report.asset or "")},
        status=201,
    )
