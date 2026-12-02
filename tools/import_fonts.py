#!/usr/bin/env python3
"""Import original game fonts locally from an APK or all 17 volumes. No redistribution of font binaries."""
import argparse,hashlib,json,struct,zipfile,tempfile,shutil,io
from pathlib import Path
from PIL import ImageFont
from serial import objects
from import_apk import named
from probe import unpack
R=Path(__file__).resolve().parents[1]
# APK-specific serialized source, object ID, exact sfnt payload offset.
entries=[('assets/bin/Data/75bd5dfb98fe58f46b1e51477446e27f',3,'CarterOne',84),('assets/bin/Data/bfc4c22ee422314459309c4b687507b6',3,'NotoSans-Regular',88),('assets/bin/Data/sharedassets0.assets',6,'majallab',80),('assets/bin/Data/sharedassets0.assets',7,'AGOpusBold',9524)]
bundle='assets/sfml_data/gamedata/bundles/ADDITIONAL/FONT'
entries += [(bundle,-2988632922238800733,'Arial-Regular',2352),(bundle,430433951855111807,'BeVietnamPro-Bold',92),(bundle,3153669823087477956,'TimesNewRoman-Regular',3424),(bundle,6090474555563934245,'UTM-Americana-EB-Bold',96),(bundle,8376393515804992143,'NotoSans-Extended',88)]
asian='assets/sfml_data/gamedata/bundles/ADDITIONAL/ASIAN'
entries += [(asian,-4638338804942264458,'NotoSansMonoCJKsc-Regular',100),('assets/sfml_data/gamedata/bundles/SF3/fight_ui_remaster',-1126463012786568033,'CarterOneMultiCyr',92)]
def run(apk):
 report={};pending={};duplicate=None
 with zipfile.ZipFile(apk) as z:
  for src in dict.fromkeys(e[0] for e in entries):
   b=z.read(src); files=unpack(b) if b.startswith(b'UnityFS\0') else [(b'',b)]
   for cab,data in files:
    if len(data)<48 or struct.unpack_from('>I',data,8)[0]!=22:continue
    for pid,cl,d in objects(data):
     if src==asian and cl==128 and pid==-2525702624435794823:
      n=struct.unpack_from('<I',d,96)[0];duplicate=hashlib.sha256(d[100:100+n]).hexdigest()
     for source,pid0,name,off in entries:
      if source!=src or pid!=pid0 or cl!=128:continue
      size=struct.unpack_from('<I',d,off-4)[0];b=d[off:off+size];assert len(b)==size and b[:4] in (b'\0\1\0\0',b'OTTO');n=struct.unpack_from('>H',b,4)[0];assert 0<n<100
      tags=[]
      for i in range(n):
       tag,cs,o,l=struct.unpack_from('>4sIII',b,12+i*16);assert o+l<=len(b);tags.append(tag)
      assert b'cmap' in tags and (b'glyf' in tags or b'CFF ' in tags or b'CFF2' in tags)
      f=ImageFont.truetype(io.BytesIO(b),24);f.getmask('Shadow Fight 0123')
      ext='otf' if b[:4]==b'OTTO' else 'ttf';dst=R/'assets/fonts'/f'{name}.{ext}';pending[dst]=b
      report[name]={'source':src,'unity_name':named(d)[0],'path_id':pid,'file':str(dst.relative_to(R)),'sha256':hashlib.sha256(b).hexdigest(),'bytes':len(b)}
 assert len(report)==len(entries),(len(report),len(entries))
 assert duplicate==report['NotoSansMonoCJKsc-Regular']['sha256'];report['NotoSansMonoCJKsc-Regular']['duplicate_path_id']=-2525702624435794823
 expected=R/'analysis/font_report.json'
 if expected.exists():
  old=json.loads(expected.read_text());assert all(name in report and old[name]['sha256']==report[name]['sha256'] for name in old), 'APK font hash mismatch'
 for dst,b in pending.items():dst.parent.mkdir(exist_ok=True);dst.write_bytes(b)
 expected.write_text(json.dumps(report,indent=2));print('original fonts verified:',len(report))
def main():
 p=argparse.ArgumentParser();g=p.add_mutually_exclusive_group(required=True);g.add_argument('--apk',type=Path);g.add_argument('--parts',type=Path);a=p.parse_args()
 if a.apk:run(a.apk);return
 if (a.parts/'SF2_mod.apk').is_file():run(a.parts/'SF2_mod.apk');return
 parts=sorted(a.parts.glob('SF2_mod.zip.[0-9][0-9][0-9]'));assert [int(f.suffix[1:]) for f in parts]==list(range(1,18)), 'Place the 17 original parts or SF2_mod.apk in original/'
 with tempfile.TemporaryDirectory() as t:
  outer=Path(t)/'outer.zip';apk=Path(t)/'source.apk'
  with outer.open('wb') as out:
   for part in parts:
    with part.open('rb') as src:shutil.copyfileobj(src,out,1024*1024)
  with zipfile.ZipFile(outer) as z:
   names=[n for n in z.namelist() if n.lower().endswith('.apk')];assert len(names)==1
   with z.open(names[0]) as src,apk.open('wb') as out:shutil.copyfileobj(src,out,1024*1024)
  run(apk)
if __name__=='__main__':main()
