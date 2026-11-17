"""Nama instansi yang tidak boleh tampil di SimLahan diganti kata netral.

Dipakai saat mengimpor data dari berkas luar (KML/KMZ, GeoJSON, dump lama):
nama lapisan, nama objek, dan nilai atribut dinetralkan sebelum disimpan.
"""

import re

AUTHORITY_REPLACEMENT = "pihak berwenang"
# Garis bawah dianggap pemisah kata (nama berkas/kolom: "Lahan_B_P_..."), jadi
# batas kata ditulis eksplisit, bukan \b.
_AUTHORITY = re.compile(
    r"(?<![A-Za-z0-9])B\s*P\.?[\s._-]*Batam(?![A-Za-z0-9])", re.IGNORECASE
)
# Singkatan "BP" berdiri sendiri (mis. "BP - Pendaftaran SK"); BPN tidak kena.
_BARE = re.compile(r"(?<![A-Za-z0-9])BP(?![A-Za-z0-9])")


def _replacement(match) -> str:
    if match.start() == 0:
        return AUTHORITY_REPLACEMENT[:1].upper() + AUTHORITY_REPLACEMENT[1:]
    return AUTHORITY_REPLACEMENT


def neutralize(text, *, bare: bool = False):
    """Ganti penyebutan instansi terlarang; nilai bukan teks dikembalikan apa adanya.

    ``bare=True`` juga mengganti singkatan "BP" yang berdiri sendiri.
    """
    if not isinstance(text, str):
        return text
    text = _AUTHORITY.sub(_replacement, text)
    if bare:
        text = _BARE.sub(_replacement, text)
    return text
