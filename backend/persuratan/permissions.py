"""Matriks hak akses panel admin modul persuratan.

Alur surat (Tambah Data, Persetujuan, Antrean Terbit) memakai halaman
/admin/persuratan/… yang memeriksa wewenang sendiri: anggota grup Staf
Persuratan dan Administrator boleh membuat surat; pemeriksa/penanda tangan dan
Document Control ditandai di data Pengguna & pejabat. Data induk (jenis surat,
template, kop PT, pengguna & pejabat, jalur baku, pengaturan, pendaftaran)
hanya dikelola Administrator.
"""

from persuratan.models import (
    ApprovalRoute,
    Letter,
    LetterActivity,
    LetterAttachment,
    LetterCategory,
    Letterhead,
    LetterRevision,
    LetterStep,
    LetterType,
    Official,
    PersuratanSettings,
    RouteStep,
    StaffSignup,
)
from utils.group_permissions import UG, GroupModelPermissions

V = ("view",)
VC = ("view", "change")
ALL = ("view", "add", "change", "delete")


def _roles(admin, staff):
    return {
        "model": {UG.PAAKAYTTAJA: admin, UG.STAF_PERSURATAN: staff},
        "fields": {},
    }


PERSURATAN_GROUP_MODEL_PERMISSIONS: GroupModelPermissions = {
    PersuratanSettings: _roles(VC, None),
    LetterCategory: _roles(ALL, None),
    LetterType: _roles(ALL, None),
    Letterhead: _roles(ALL, None),
    Official: _roles(ALL, None),
    ApprovalRoute: _roles(ALL, None),
    RouteStep: _roles(ALL, None),
    # Daftar surat di panel hanya menampilkan surat yang boleh dilihat
    # pengguna; tindakan lewat halaman alur surat.
    Letter: _roles(V + ("view_all_letter",), V),
    LetterStep: _roles(V, None),
    LetterRevision: _roles(V, None),
    LetterAttachment: _roles(V, None),
    LetterActivity: _roles(V, None),
    StaffSignup: _roles(VC, None),
}
