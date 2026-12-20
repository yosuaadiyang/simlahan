"""Endpoint versi data real time (lihat ``utils.realtime``)."""

from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from utils import realtime

# Akun pemohon (portal) hanya melihat versi data yang memang tampil di portal.
PORTAL_APPS = frozenset({"alokasi", "asetlahan", "dokumen", "persuratan", "kawasan"})


class RealtimeVersionsView(APIView):
    """``GET ?topik=operasi,asetlahan.task`` → versi tiap topik.

    Respons: ``{"now": <ms>, "interval": <detik>, "versions": {topik: <ms>}}``.
    Topik yang belum pernah berubah sejak cache dibuat tidak dicantumkan.
    """

    permission_classes = [IsAuthenticated]
    # Polling tiap beberapa detik dari setiap layar terbuka: tanpa pembatas laju
    # bawaan dan tanpa paginasi/penyaring model.
    throttle_classes: list = []
    filter_backends: list = []

    def get(self, request):
        raw = request.query_params.get("topik", "")
        selectors = [part for part in raw.split(",") if part.strip()][:50]
        if hasattr(request.user, "pemohon"):
            selectors = [
                s for s in selectors if s.strip().lower().split(".")[0] in PORTAL_APPS
            ]
        topics = realtime.expand(selectors)
        response = Response(
            {
                "now": realtime.now_ms(),
                "interval": realtime.interval_seconds(),
                "versions": realtime.versions(topics),
            }
        )
        response["Cache-Control"] = "private, no-store"
        return response
