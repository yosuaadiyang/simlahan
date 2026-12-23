"""Impor lot kawasan dari berkas KMZ/KML atau lapisan referensi lot.

python manage.py kawasan_impor_lot "Lot Rempang.kmz" --coba   # pratinjau
python manage.py kawasan_impor_lot "Lot Rempang.kmz"
python manage.py kawasan_impor_lot --lapisan "KMZ Rempang: Lot Rempang"
"""

import os

from django.core.management.base import BaseCommand, CommandError

from asetlahan.models import MapOverlay
from kawasan import impor_lot

DEFAULT_SOURCE = "KMZ Rempang: Lot Rempang"
MAX_FILE_BYTES = 50 * 1024 * 1024


class Command(BaseCommand):
    help = "Buat/perbarui lot kawasan dari berkas lot KMZ/KML atau lapisan referensi."

    def add_arguments(self, parser):
        parser.add_argument(
            "berkas", nargs="?", help="Berkas .kmz/.kml/.geojson/.zip lot."
        )
        parser.add_argument(
            "--lapisan",
            help=f'Sumber data lapisan referensi (bawaan "{DEFAULT_SOURCE}") bila tanpa berkas.',
        )
        parser.add_argument(
            "--awalan", default="KR-", help="Awalan kode lahan (bawaan KR-)."
        )
        parser.add_argument(
            "--coba", action="store_true", help="Pratinjau tanpa menyimpan."
        )

    def handle(self, *args, **options):
        prefix = options["awalan"] or ""
        try:
            if options["berkas"]:
                path = options["berkas"]
                if not os.path.isfile(path):
                    raise CommandError(f"Berkas tidak ditemukan: {path}")
                if os.path.getsize(path) > MAX_FILE_BYTES:
                    raise CommandError("Berkas lebih dari 50 MB.")
                with open(path, "rb") as handle:
                    rows = impor_lot.read_file(
                        handle.read(), os.path.basename(path), prefix
                    )
            else:
                source = options["lapisan"] or DEFAULT_SOURCE
                overlay = (
                    MapOverlay.objects.filter(source=source).first()
                    or MapOverlay.objects.filter(name=source).first()
                )
                if overlay is None:
                    raise CommandError(
                        f'Lapisan "{source}" tidak ada. Jalankan impor_peta_rempang '
                        "atau sebutkan berkas lot."
                    )
                rows = impor_lot.read_overlay(overlay, prefix)
        except impor_lot.LotImportError as error:
            raise CommandError(str(error))

        for row in rows:
            self.stdout.write(
                f"{row.code:<16} {row.use or '-':<22} {len(row.polygons):>3} poligon  {row.name}"
            )
        if options["coba"]:
            self.stdout.write(
                self.style.WARNING(f"Pratinjau: {len(rows)} lot, tidak disimpan.")
            )
            return
        result = impor_lot.apply(rows)
        self.stdout.write(
            self.style.SUCCESS(
                "Lot kawasan: {created} baru, {updated} diperbarui. "
                "Wilayah baru {regions}, zona baru {zones}, "
                "{assigned} lot diberi wilayah/zona dari batasnya.".format(**result)
            )
        )
        if result["created"]:
            self.stdout.write(
                "Lot baru tertutup & tidak tampil di portal. Buka untuk LoI dari "
                "peta kawasan atau aksi admin."
            )
