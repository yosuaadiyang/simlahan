"""Matriks hak akses panel admin modul Kerja Sama Kawasan.

Administrator dan Petugas Alokasi Lahan mengelola seluruh data kawasan
(lot, tahap, wilayah/zona, peruntukan, alur direktorat, register, surat).
Tim Verifikasi Teknis melihat peta & papan, mencatat surat, dan menyelesaikan
tugas; anggota direktorat meneruskan permohonan di langkah direktoratnya.
"""

from kawasan.models import (
    CompanyRegister,
    Directorate,
    KawasanSettings,
    KawasanTask,
    LandUse,
    LiveLayer,
    Lot,
    LotLetter,
    Region,
    RequestRoute,
    RouteEvent,
    RouteStep,
    Stage,
    StageEvent,
    Zone,
)
from utils.group_permissions import UG, GroupModelPermissions

V = ("view",)
VA = ("view", "add")
VC = ("view", "change")
VAC = ("view", "add", "change")
ALL = ("view", "add", "change", "delete")


def _roles(admin, officer, verifier):
    return {
        "model": {
            UG.PAAKAYTTAJA: admin,
            UG.PETUGAS_ALOKASI: officer,
            UG.TIM_VERIFIKASI: verifier,
        },
        "fields": {},
    }


KAWASAN_GROUP_MODEL_PERMISSIONS: GroupModelPermissions = {
    KawasanSettings: _roles(VC, V, None),
    Region: _roles(ALL, ALL, V),
    Zone: _roles(ALL, ALL, V),
    LandUse: _roles(ALL, ALL, V),
    Stage: _roles(ALL, V, V),
    Lot: _roles(ALL + ("change_lot_stage",), ALL + ("change_lot_stage",), V),
    StageEvent: _roles(V, V, V),
    Directorate: _roles(ALL, VAC, V),
    RouteStep: _roles(ALL, VAC, V),
    RequestRoute: _roles(
        V + ("forward_requestroute",), V + ("forward_requestroute",), V
    ),
    RouteEvent: _roles(V, V, V),
    KawasanTask: _roles(ALL, ALL, VC),
    CompanyRegister: _roles(ALL, ALL, V),
    LotLetter: _roles(ALL, ALL, VA),
    LiveLayer: _roles(ALL, VAC, V),
}
