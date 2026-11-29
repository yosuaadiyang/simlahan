"""Sambungan otomatis Kerja Sama Kawasan ke modul alokasi."""

import logging

from django.db import transaction
from django.db.models.signals import post_save
from django.dispatch import receiver

from alokasi import enums as alokasi_enums
from alokasi.models import InvestmentEvent, InvestmentRequest, LandPlot
from kawasan.models import Lot

logger = logging.getLogger(__name__)

RELEASING_STATUSES = (
    alokasi_enums.InvestmentStatus.REJECTED,
    alokasi_enums.InvestmentStatus.CANCELLED,
)


def _safely(function, *args):
    def run():
        try:
            function(*args)
        except Exception:  # noqa: BLE001 - jangan gagalkan transaksi asal
            logger.exception("Sinkronisasi kerja sama kawasan gagal.")

    return run


def _start_route(pk: int) -> None:
    from kawasan import services

    investment = InvestmentRequest.objects.filter(pk=pk).first()
    if investment is not None:
        services.ensure_route(investment)


@receiver(post_save, sender=InvestmentRequest, dispatch_uid="kawasan_route_start")
def start_route(sender, instance, created, raw=False, **kwargs):
    if created and not raw:
        transaction.on_commit(_safely(_start_route, instance.pk))


@receiver(post_save, sender=InvestmentEvent, dispatch_uid="kawasan_release_loi")
def release_on_close(sender, instance, created, raw=False, **kwargs):
    if raw or not created or instance.status not in RELEASING_STATUSES:
        return
    if not Lot.objects.filter(investment_request_id=instance.request_id).exists():
        return
    from kawasan import services

    services.release_loi(instance.request, instance.actor)


def _metrics(pk: int) -> None:
    from kawasan import spatial

    lot = Lot.objects.filter(pk=pk).select_related("plot").first()
    if lot is not None:
        spatial.compute_metrics(lot)


@receiver(post_save, sender=Lot, dispatch_uid="kawasan_lot_metrics")
def lot_created(sender, instance, created, raw=False, **kwargs):
    if created and not raw:
        transaction.on_commit(_safely(_metrics, instance.pk))


@receiver(post_save, sender=LandPlot, dispatch_uid="kawasan_plot_metrics")
def plot_changed(sender, instance, created, raw=False, update_fields=None, **kwargs):
    if raw or created:
        return
    if update_fields is not None and "geometry" not in update_fields:
        return
    lot_id = (
        Lot.objects.filter(plot_id=instance.pk).values_list("pk", flat=True).first()
    )
    if lot_id:
        transaction.on_commit(_safely(_metrics, lot_id))
