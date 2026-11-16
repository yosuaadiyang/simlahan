#!/usr/bin/env python3
"""Assemble verified capture artifacts into a browsable, downloadable submission candidate."""
import argparse
import csv
import hashlib
import html
import json
import shutil
import struct
import zipfile
from pathlib import Path

parser=argparse.ArgumentParser()
parser.add_argument("--input",type=Path,required=True)
parser.add_argument("--output",type=Path,required=True)
parser.add_argument("--run-url",required=True)
args=parser.parse_args()
devices=["android-phone","android-tablet-7","android-tablet-10","ios-iphone-69","ios-ipad-13"]
args.output.mkdir(parents=True,exist_ok=True)
manifests=[]
for device in devices:
    source=args.input/("store-screenshots-"+device)
    manifest=json.loads((source/"manifest.json").read_text())
    if len(manifest["images"])!=8: raise SystemExit(f"Expected 8 captures for {device}")
    destination=args.output/device
    if destination.exists(): shutil.rmtree(destination)
    shutil.copytree(source,destination)
    for row in manifest["images"]:
        if hashlib.sha256((destination/row["file"]).read_bytes()).hexdigest()!=row["sha256"]:
            raise SystemExit(f"Corrupt screenshot: {device}/{row['file']}")
    manifests.append(manifest)
if len({m["source_commit"] for m in manifests})!=1: raise SystemExit("Capture source commits differ")
summary=dict(run_url=args.run_url,source_commit=manifests[0]["source_commit"],devices=manifests,
    review="Technical capture checks passed. Store approval and final product readiness require separate review.")
root=Path(__file__).resolve().parents[1]
shutil.copy2(root/"store/PANDUAN-UNGGAH.md", args.output/"PANDUAN-UNGGAH.md")
branding=[(root/"store/play-icon-512.png",(512,512)),
          (root/"store/play-feature-graphic-1024x500.png",(1024,500)),
          (root/"ios/SimLahan/Assets.xcassets/AppIcon.appiconset/AppIcon.png",(1024,1024))]
assets=args.output/"branding"; assets.mkdir(exist_ok=True)
summary["branding"]=[]
for source,expected in branding:
    data=source.read_bytes()
    if data[:8]!=b'\x89PNG\r\n\x1a\n' or struct.unpack('>II',data[16:24])!=expected:
        raise SystemExit(f'Wrong existing branding asset dimensions: {source}')
    name="ios-app-icon-1024.png" if source.name=="AppIcon.png" else source.name
    destination=assets/name; shutil.copy2(source,destination)
    summary["branding"].append(dict(file="branding/"+name,width=expected[0],height=expected[1],sha256=hashlib.sha256(data).hexdigest()))
(args.output/"manifest.json").write_text(json.dumps(summary,ensure_ascii=False,indent=2)+"\n")
with (args.output/"captions-id.csv").open("w",newline="") as stream:
    writer=csv.writer(stream); writer.writerow(["device","file","caption","width","height"])
    for m in manifests:
        for row in m["images"]: writer.writerow([m["device"],row["file"],row["title"],row["width"],row["height"]])
markdown=["# Screenshot native SimLahan — kandidat unggahan store","",f"Sumber capture: {args.run_url}","",
    "40 screenshot asli dari UI native dengan data contoh: 8 per jenis perangkat. Tidak ada mockup UI atau gambar fitur yang dibuat dengan AI.","",
    "Pemeriksaan otomatis mencakup dimensi, PNG RGB tanpa alpha, berkas tidak kosong, jumlah gambar, kesamaan commit, dan checksum. Pengubahan encoding mempertahankan seluruh piksel RGB asli.","",
    "Pilih folder perangkat yang sesuai di App Store Connect / Play Console. Kebijakan dan kelulusan store harus diperiksa saat pengajuan; paket screenshot tidak menyelesaikan deployment, signing, UAT, atau metadata listing.",""]
markdown += ["[Petunjuk unggah langkah demi langkah](PANDUAN-UNGGAH.md)","",
    "Capture memakai kontrol produksi dan data contoh. iOS menggunakan target capture terpisah; Android memakai instrumentation test. Tidak ada bypass login pada aplikasi rilis.","",
    "Folder `branding/` menyertakan ikon Play 512×512, feature graphic Play 1024×500, dan ikon iOS 1024×1024 yang sudah ada pada source terbaru. Ikon iOS dipasang melalui build aplikasi.",""]
cards=[]
for manifest in manifests:
    device=manifest["device"]; markdown += ["## "+device,""]
    cards.append("<h2>"+html.escape(device)+"</h2><div class='grid'>")
    for row in manifest["images"]:
        link=device+"/"+row["file"]
        markdown += ["### "+row["title"],"",f"![{row['title']}]({link})",""]
        cards.append(f"<figure><a href='{html.escape(link)}'><img loading='lazy' src='{html.escape(link)}' alt='{html.escape(row['title'])}'></a><figcaption>{html.escape(row['title'])}<br>{row['width']} × {row['height']}</figcaption></figure>")
    cards.append("</div>")
(args.output/"README.md").write_text("\n".join(markdown))
(args.output/"index.html").write_text("<!doctype html><html lang='id'><meta charset='utf-8'><meta name='viewport' content='width=device-width,initial-scale=1'><title>Screenshot SimLahan</title><style>body{font:16px system-ui;margin:2rem;background:#f6f8f4;color:#153c31}.grid{display:flex;flex-wrap:wrap;gap:1rem}figure{margin:0;width:280px}img{width:100%;height:auto;border:1px solid #d7dfd9}figcaption{padding:.6rem 0}a{color:inherit}</style><h1>Screenshot native SimLahan</h1><p>Data contoh · ukuran native · kandidat unggahan store</p>"+"".join(cards)+"</html>")
checksums=args.output/"SHA256SUMS"
checksums.write_text("".join(hashlib.sha256(file.read_bytes()).hexdigest()+"  "+file.relative_to(args.output).as_posix()+"\n"
    for file in sorted(args.output.rglob("*")) if file.is_file() and file!=checksums))
package=args.output.parent/"simlahan-store-screenshots.zip"
with zipfile.ZipFile(package,"w",zipfile.ZIP_DEFLATED) as archive:
    for file in sorted(args.output.rglob("*")):
        if file.is_file(): archive.write(file,str(file.relative_to(args.output)))
package.with_suffix(".zip.sha256").write_text(hashlib.sha256(package.read_bytes()).hexdigest()+"  "+package.name+"\n")
print(f"Assembled 40 verified screenshots: {args.output}; ZIP: {package}")
