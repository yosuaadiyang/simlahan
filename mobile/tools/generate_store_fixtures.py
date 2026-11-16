#!/usr/bin/env python3
"""Public fictitious data for screenshots of the real native views, never a server seed."""
import json
from pathlib import Path

root = Path(__file__).resolve().parents[1]


def field(name, label, kind="text", value="", **extra):
    return dict(name=name, label=label, type=kind, value=value, required=False,
                disabled=False, errors=[], choices=[], help="", **extra)


resources = [
    dict(key="asetlahan.landasset", label="Aset lahan", module="Aset lahan", can_add=True),
    dict(key="asetlahan.task", label="Tugas", module="Aset lahan", can_add=True),
    dict(key="operasi.resident", label="Data warga", module="Pusat komando", can_add=True),
    dict(key="dokumen.signingdocument", label="Dokumen & tanda tangan", module="Dokumen", can_add=False),
]
asset = dict(type="FeatureCollection", features=[
    dict(type="Feature", geometry=dict(type="Polygon", coordinates=[[
        [104.1490, .8690], [104.1510, .8690], [104.1510, .8710],
        [104.1490, .8710], [104.1490, .8690],
    ]]), properties=dict(title="Bidang contoh A", color="#168349")),
    dict(type="Feature", geometry=dict(type="Polygon", coordinates=[[
        [104.1512, .8692], [104.1523, .8692], [104.1523, .8707],
        [104.1512, .8707], [104.1512, .8692],
    ]]), properties=dict(title="Bidang contoh B", color="#1468c2")),
])
report = dict(title="Laporan kegiatan", method="POST", path="/komando/api/kegiatan/",
              fields=[
                  field("jenis", "Jenis kegiatan", "choice", "patroli",
                        choices_override=True),
                  field("judul", "Judul kegiatan", value="Patroli batas bidang contoh"),
                  field("narasi", "Catatan lapangan", "multiline",
                        "Pemeriksaan batas selesai. Patok terlihat jelas dan jalur dapat dilalui."),
                  field("korwil", "Wilayah", "choice", "1"),
                  field("_location", "Lokasi kegiatan", "geometry", asset["features"][0]["geometry"], geometry_type="Polygon"),
                  field("photos", "Foto kegiatan", "file", multiple_upload=True, maximum_files=5),
              ])
report["fields"][0].pop("choices_override")
report["fields"][0]["choices"] = [dict(value="patroli", label="Patroli"), dict(value="komsos", label="Komunikasi sosial")]
report["fields"][3]["choices"] = [dict(value="1", label="Wilayah contoh Rempang")]
catalog = dict(user=dict(id="1", name="Rina Pratama", roles=["Petugas Aset Lahan"]),
               has_command=True, resources=resources, workspaces=[
                   dict(label="Peta tematik", path="/admin/asetlahan/peta/"),
                   dict(label="Dokumen & layanan", path="/admin/dokumen/"),
               ])
records = dict(count=4, page=1, has_next=False, can_add=True, results=[
    dict(id=str(i), title=title, values=values)
    for i, (title, values) in enumerate([
        ("AST-001 · Bidang Contoh Tanjung", ["Tanah", "Terverifikasi", "12.500 m²"]),
        ("AST-002 · Bidang Contoh Bukit", ["Tanah", "Dalam pemeriksaan", "8.200 m²"]),
        ("AST-003 · Area Contoh Pesisir", ["Tanah", "Terverifikasi", "15.000 m²"]),
        ("AST-004 · Area Contoh Kebun", ["Tanah", "Pendataan", "6.750 m²"]),
    ], 1)
])
schema = dict(title="AST-001 · Bidang Contoh Tanjung", can_save=True, can_delete=False,
              fields=[field("code", "Kode aset", value="AST-001"),
                      field("name", "Nama aset", value="Bidang Contoh Tanjung"),
                      field("category", "Kategori", "choice", "1"),
                      field("area_m2", "Luas (m²)", "number", "12500"),
                      field("description", "Keterangan", "multiline", "Data contoh untuk memperlihatkan pengelolaan aset lahan."),
                      field("geometry", "Batas bidang", "geometry", asset["features"][0]["geometry"], geometry_type="Polygon")],
              readonly=[], inlines=[], errors=[], workflows=[], actions=[], downloads=[])
schema["fields"][2]["choices"] = [dict(value="1", label="Tanah")]
command = dict(perms=dict(chat=True), korwils=[dict(id="1", name="Wilayah contoh Rempang")],
               forms=[report, dict(title="Absen masuk / pulang", fields=[], path="/komando/api/absen/", method="POST"),
                      dict(title="Kirim laporan harian", fields=[], path="/komando/api/laporan-harian/", method="POST")],
               reads=[dict(key="tasks", label="Tugas lapangan", path="/komando/api/tugas/"),
                      dict(key="performance", label="Kinerja", path="/komando/api/kinerja/"),
                      dict(key="approvals", label="Antrean persetujuan", path="/komando/api/persetujuan/")],
               maps=[dict(label="Bidang & wilayah", path="/komando/api/lapisan/bidang/")], urls={})
trend = [dict(date=f"2026-{m:02d}-{d:02d}", pro_pct=p, neutral_pct=n, contra_pct=100-p-n)
         for m,d,p,n in [(9,21,42,34),(9,28,46,32),(10,5,49,31),(10,12,52,30),
                         (10,19,57,27),(10,26,60,25),(11,2,64,23),(11,9,68,21)]]
portal_resource = dict(key="portal.applications", label="Permohonan saya", module="Portal pemohon", can_add=True)
portal = dict(count=3, page=1, has_next=False, can_add=True, results=[
    dict(id="101", title="Permohonan Contoh · Usaha pertanian", values=["Dalam verifikasi", "Diajukan 9 November 2026"]),
    dict(id="102", title="Permohonan Contoh · Gudang hasil panen", values=["Perlu kelengkapan", "Lengkapi dokumen pendukung"]),
    dict(id="103", title="Permohonan Contoh · Kebun bibit", values=["Draf", "Isian dapat dilanjutkan"]),
])
payload = dict(
    provenance="Fictitious sample data for native screenshot capture only. Not a production database.",
    catalog=catalog, records=records, schema=schema, report=report, command=command,
    geometry=asset, chart=dict(trend=trend, summary="Dukungan wilayah contoh meningkat dari 42% menjadi 68% selama 8 pekan."), portal_resource=portal_resource, portal=portal,
    scenes=[dict(id=s, title=t) for s,t in [
        ("01-beranda","Ruang kerja sesuai peran"), ("02-aset-lahan","Daftar aset lahan"),
        ("03-detail-aset","Data dan batas bidang"), ("04-pusat-komando","Pekerjaan lapangan"),
        ("05-laporan-kegiatan","Pelaporan kegiatan"), ("06-peta-bidang","Peta dan batas lahan"),
        ("07-grafik-wilayah","Tren dukungan wilayah"), ("08-portal-pemohon","Permohonan dan status layanan")]],
)
path=root/"store/fixtures/scenes.json"
path.parent.mkdir(parents=True,exist_ok=True)
path.write_text(json.dumps(payload,ensure_ascii=False,indent=2)+"\n")
print("Created 8 public screenshot scenarios:",path)
