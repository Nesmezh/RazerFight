#!/usr/bin/env python3
import argparse,tempfile,shutil,zipfile,hashlib,json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]; P='assets/sfml_data/mod/'
def import_from(z):
 report={}
 for n in z.namelist():
  if n.startswith(P+'gamedata/') and n.endswith(('.xml','.json','.toml')): dest=ROOT/'source_data/config'/n[len(P+'gamedata/'):]
  elif n.startswith(P+'UI/zones/') and n.endswith('.png'): dest=ROOT/'assets/maps'/Path(n).name
  elif n.startswith(P+'gamedata/music/tracks/menu/') and n.endswith('.mp3'): dest=ROOT/'assets/audio/menu.mp3'
  else:continue
  b=z.read(n);dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes(b);report[str(dest.relative_to(ROOT))]={'apk_path':n,'sha256':hashlib.sha256(b).hexdigest(),'bytes':len(b)}
 (ROOT/'analysis/extended_import.json').write_text(json.dumps(report,indent=2,ensure_ascii=False));print('verified original entries:',len(report))
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('--parts',type=Path);p.add_argument('--apk',type=Path);p.add_argument('--media',action='store_true');a=p.parse_args()
 def run(z):
  import_from(z)
  if a.media:
   from import_extra_clips import extract
   extract(z)
   from import_media import get_media
   get_media(z)
   from import_magic_fx import extract as extract_magic_fx
   extract_magic_fx(z)
 if a.apk:
  with zipfile.ZipFile(a.apk) as z:run(z)
 elif a.parts:
  parts=sorted(a.parts.glob('SF2_mod.zip.[0-9][0-9][0-9]'));assert [int(x.suffix[1:]) for x in parts]==list(range(1,18))
  with tempfile.TemporaryDirectory() as t:
   outer=Path(t)/'outer.zip';apk=Path(t)/'source.apk'
   with outer.open('wb') as dst:
    for part in parts:
     with part.open('rb') as src:shutil.copyfileobj(src,dst,1024*1024)
   with zipfile.ZipFile(outer) as z:
    names=[x for x in z.namelist() if x.endswith('.apk')];assert len(names)==1
    with z.open(names[0]) as src,apk.open('wb') as dst:shutil.copyfileobj(src,dst,1024*1024)
   with zipfile.ZipFile(apk) as z:run(z)
 else:p.error('provide --parts or --apk')
