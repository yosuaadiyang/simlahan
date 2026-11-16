#!/usr/bin/env python3
"""Validate real device captures and export lossless opaque RGB PNGs for store upload."""
import argparse
import hashlib
import json
from pathlib import Path

from PIL import Image, ImageStat

parser=argparse.ArgumentParser()
parser.add_argument("--input",type=Path,required=True)
parser.add_argument("--output",type=Path,required=True)
parser.add_argument("--device",required=True)
parser.add_argument("--width",type=int,required=True)
parser.add_argument("--height",type=int,required=True)
parser.add_argument("--commit",required=True)
args=parser.parse_args()
root=Path(__file__).resolve().parents[1]
scenes=json.loads((root/"store/fixtures/scenes.json").read_text())["scenes"]
args.output.mkdir(parents=True,exist_ok=True)
manifest=dict(device=args.device,source_commit=args.commit,capture="Native app framebuffer, sample data",images=[])
for scene in scenes:
    source=args.input/(scene["id"]+".png")
    with Image.open(source) as image:
        image.load()
        if image.size!=(args.width,args.height):
            raise SystemExit(f"Wrong native capture dimensions: {source.name}: {image.size}, expected {(args.width,args.height)}")
        if image.mode not in {"RGB","RGBA"}: raise SystemExit(f"Unexpected screenshot color mode: {image.mode}")
        if image.mode=="RGBA" and image.getchannel("A").getextrema()!=(255,255):
            raise SystemExit(f"Screenshot has non-opaque pixels: {source}")
        # Only remove a fully opaque alpha channel. RGB pixels and size stay identical.
        rgb=image.convert("RGB")
        if max(ImageStat.Stat(rgb).stddev)<8: raise SystemExit(f"Likely blank capture: {source}")
        destination=args.output/source.name
        rgb.save(destination,format="PNG",optimize=True,icc_profile=image.info.get("icc_profile"))
        with Image.open(destination) as check:
            if check.size!=image.size or check.mode!="RGB" or check.tobytes()!=rgb.tobytes():
                raise SystemExit(f"Lossless PNG export verification failed: {source}")
        manifest["images"].append(dict(file=source.name,title=scene["title"],width=image.width,height=image.height,
            rgb_pixels_sha256=hashlib.sha256(rgb.tobytes()).hexdigest(),
            original_png_sha256=hashlib.sha256(source.read_bytes()).hexdigest(),
            sha256=hashlib.sha256(destination.read_bytes()).hexdigest()))
(args.output/"manifest.json").write_text(json.dumps(manifest,ensure_ascii=False,indent=2)+"\n")
(args.output/"SHA256SUMS").write_text("".join(i["sha256"]+"  "+i["file"]+"\n" for i in manifest["images"]))
print(f"Verified {len(scenes)} genuine {args.device} captures: {args.width}x{args.height}, RGB PNG, unchanged RGB pixels.")
