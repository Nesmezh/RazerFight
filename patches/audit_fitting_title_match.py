#!/usr/bin/env python3
"""Offline calibration on original screenshots only, never a runtime node proof."""
import argparse
import base64
import hashlib
import json
from pathlib import Path
from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageStat

TITLE=(412,70,513,113)
ICON=(248,105,391,188)

def load(path):
    im=Image.open(path).convert("RGB")
    if im.size!=(640,320):
        raise ValueError(f"{path}: unexpected screen dimensions {im.size}")
    return im

def text_features(im):
    gray=im.crop(TITLE).convert("L")
    # Local dark strokes instead of absolute parchment brightness.
    bg=gray.filter(ImageFilter.MaxFilter(9))
    return ImageChops.subtract(bg,gray).point(lambda x: 255 if x>=45 else 0)

def mask_error(a,b):
    # Allow small translations, retain penalization of missing/extra strokes.
    best=1.0
    for dy in range(-2,3):
        for dx in range(-2,3):
            shifted=Image.new("L",a.size)
            shifted.paste(b,(dx,dy))
            union=ImageChops.lighter(a,shifted).histogram()[255]
            diff=ImageChops.difference(a,shifted).histogram()[255]
            if union:
                best=min(best,diff/union)
    return best

def scores(ref,im,ref_mask=None):
    if ref_mask is None:ref_mask=text_features(ref)
    raw=max(ImageStat.Stat(ImageChops.difference(ref.crop(TITLE),im.crop(TITLE))).mean)
    icon=max(ImageStat.Stat(ImageChops.difference(ref.crop(ICON),im.crop(ICON))).mean)
    return {"raw":raw,"stroke_error":mask_error(ref_mask,text_features(im)),"icon_error":icon}

def contact_sheet(rows,out):
    tile_w,tile_h=304,224
    sheet=Image.new("RGB",(tile_w*3,tile_h*((len(rows)+2)//3)),(24,24,24))
    draw=ImageDraw.Draw(sheet)
    for i,(row,im) in enumerate(rows):
        x,y=(i%3)*tile_w,(i//3)*tile_h
        sheet.paste(im.crop((230,32,534,240)),(x,y+16))
        draw.text((x+3,y+1),f"{row['file']} S={row['stroke_error']:.3f} I={row['icon_error']:.1f}",fill=(255,255,255))
    sheet.save(out,quality=90)
    data=base64.b64encode(out.read_bytes()).decode()
    chunks=[data[i:i+2500] for i in range(0,len(data),2500)]
    for i,chunk in enumerate(chunks,1):
        print(f"RF_TITLE_CALIBRATION_SCREEN {i}/{len(chunks)} {chunk}")

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("reference",type=Path)
    parser.add_argument("failed",type=Path)
    parser.add_argument("out",type=Path)
    a=parser.parse_args()
    a.out.mkdir(parents=True,exist_ok=True)
    refpath=a.reference/"ranged-survey-18.png"
    assert hashlib.sha256(refpath.read_bytes()).hexdigest()=="7abcd33e3c3317b1723c95704da431b11ceeb96f14cc4262c12ac36f8038d0ca"
    ref=load(refpath)
    ref_mask=text_features(ref)
    historical=[]
    for path in sorted(a.reference.glob("ranged-survey-*.png")):
        historical.append({"file":path.name,**scores(ref,load(path),ref_mask)})
    failed=[]
    for path in sorted(a.failed.glob("wind-search-*.png")):
        im=load(path)
        failed.append(({"file":path.name,**scores(ref,im,ref_mask)},im))
    if len(historical)!=45 or len(failed)!=56:
        raise ValueError("incomplete original screenshot evidence")
    by_stroke=sorted(failed,key=lambda x:(x[0]["stroke_error"],x[0]["icon_error"]))
    by_icon=sorted(failed,key=lambda x:(x[0]["icon_error"],x[0]["stroke_error"]))
    by_raw=sorted(failed,key=lambda x:x[0]["raw"])
    chosen={}
    for group in (by_stroke[:4],by_icon[:4],by_raw[:4]):
        for row,im in group:chosen.setdefault(row["file"],(row,im))
    baseline={"file":"REF-18",**scores(ref,ref,ref_mask)}
    report={"reference_run":48285442996,"failed_run":48287779146,
            "historical_scores":historical,"failed_scores":[r for r,_ in failed],
            "nearest_strokes":[r for r,_ in by_stroke[:8]],
            "nearest_icons":[r for r,_ in by_icon[:8]],
            "nearest_raw":[r for r,_ in by_raw[:8]],
            "visual_confirmation_required":True,"runtime_snapshot":False}
    (a.out/"title-calibration.json").write_text(json.dumps(report,indent=2))
    print("RF_TITLE_CALIBRATION",json.dumps(report))
    contact_sheet([(baseline,ref),*chosen.values()],a.out/"title-calibration.jpg")
if __name__=="__main__":
    main()
