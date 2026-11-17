"""Impor berkas KMZ/KML data spasial Rempang sebagai lapisan peta referensi.

python manage.py impor_peta_rempang /tmp/kmz                # semua .kmz/.kml di folder
python manage.py impor_peta_rempang "Lot Rempang.kmz" ...   # berkas tertentu
python manage.py impor_peta_rempang /tmp/kmz --coba         # baca & laporkan saja
python manage.py impor_peta_rempang x.kmz --jenis lot       # paksa jenis berkas
python manage.py impor_peta_rempang --hapus                 # hapus lapisan hasil impor

Jenis berkas dikenali dari nama berkasnya (atau atributnya): status
administrasi lahan, data penguasaan lahan, usulan tata ruang provinsi, kawasan
pengembangan prioritas, status kawasan hutan, opsi lahan 1.500 ha, NLP, hasil
survei persil 2022, lot Rempang, dan batas perjanjian. Impor ulang mengganti
objek lapisan yang sama (tidak menggandakan).
"""

import os

from django.core.management.base import BaseCommand, CommandError

from asetlahan import peta_rempang


class Command(BaseCommand):
    help = "Impor berkas KMZ/KML Rempang sebagai lapisan peta referensi."

    def add_arguments(self, parser):
        parser.add_argument(
            "paths", nargs="*", help="Berkas .kmz/.kml atau folder berisi berkas."
        )
        parser.add_argument(
            "--coba",
            action="store_true",
            help="Baca dan laporkan isi berkas tanpa menyimpan.",
        )
        parser.add_argument(
            "--jenis",
            choices=sorted(peta_rempang.LAYERS_BY_KEY),
            help="Paksa jenis berkas (hanya untuk satu berkas).",
        )
        parser.add_argument(
            "--hapus",
            action="store_true",
            help="Hapus semua lapisan hasil perintah ini.",
        )

    def handle(self, *args, **options):
        if options["hapus"]:
            count = peta_rempang.delete_all()
            self.stdout.write(self.style.SUCCESS(f"{count} lapisan dihapus."))
            return
        files = self._files(options["paths"])
        if options["jenis"] and len(files) != 1:
            raise CommandError("--jenis hanya untuk satu berkas.")
        results, failed = self._read(files, options["jenis"] or "")
        for result in results:
            if not options["coba"]:
                peta_rempang.save(result)
            self._report(result, options["coba"])
        for message in failed:
            self.stderr.write(self.style.ERROR(message))
        if options["coba"]:
            self.stdout.write("Mode coba: tidak ada yang disimpan.")
        if failed:
            raise CommandError(f"{len(failed)} berkas gagal diimpor.")

    def _read(self, files, key: str):
        results, failed, seen = [], [], {}
        for path in files:
            try:
                result = peta_rempang.read_file(path, key)
            except peta_rempang.PetaRempangError as error:
                failed.append(str(error))
                continue
            if result.spec.key in seen:
                raise CommandError(
                    f"{result.filename} dan {seen[result.spec.key]} sama-sama "
                    f"berjenis {result.spec.key}; impor salah satu saja."
                )
            seen[result.spec.key] = result.filename
            results.append(result)
        return results, failed

    def _files(self, paths) -> list[str]:
        if not paths:
            raise CommandError("Sebutkan berkas .kmz/.kml atau foldernya.")
        files = []
        for path in paths:
            if os.path.isdir(path):
                files.extend(
                    os.path.join(path, name)
                    for name in sorted(os.listdir(path))
                    if name.lower().endswith((".kmz", ".kml"))
                )
            elif os.path.isfile(path):
                files.append(path)
            else:
                raise CommandError(f"Tidak ditemukan: {path}")
        if not files:
            raise CommandError("Tidak ada berkas .kmz/.kml.")
        return files

    def _report(self, result, dry_run: bool):
        types = ", ".join(
            f"{count} {kind}" for kind, count in result.geometry_types.most_common()
        )
        zones = ", ".join(
            f"{zone} {count}" for zone, count in sorted(result.zones.items())
        )
        if dry_run:
            status = "akan diimpor"
        else:
            status = "dibuat" if result.created else "diperbarui"
        line = (
            f"{result.spec.name} [{result.spec.key}] ← {result.filename}: "
            f"{len(result.features)} objek ({types}) {status}"
        )
        if zones:
            line += f"; zona: {zones}"
        self.stdout.write(self.style.SUCCESS(line))
