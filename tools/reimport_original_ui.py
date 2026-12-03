#!/usr/bin/env python3
"""Rebuild original UI and base reference data from the user's own 17-volume APK."""
import argparse,shutil,subprocess,sys,tempfile,zipfile
from pathlib import Path
R=Path(__file__).resolve().parents[1]
p=argparse.ArgumentParser();g=p.add_mutually_exclusive_group(required=True);g.add_argument('--apk',type=Path);g.add_argument('--parts',type=Path);a=p.parse_args()
def run(apk):
 for script in ('import_ui.py','import_base_config.py','import_reactions.py'):
  subprocess.run([sys.executable,str(R/'tools'/script),str(apk.resolve())],check=True,cwd=R)
 subprocess.run([sys.executable,str(R/'tools/build_ui_map.py')],check=True,cwd=R)
 # Recovery extraction needs the current APK; the generated depth is rebuilt after physics.
 from build_ragdoll import extract
 extract(apk)
 from import_more_arenas import run as arenas
 arenas(apk)
if a.apk:run(a.apk)
else:
 parts=sorted(a.parts.glob('SF2_mod.zip.[0-9][0-9][0-9]'));assert [int(f.suffix[1:]) for f in parts]==list(range(1,18))
 with tempfile.TemporaryDirectory() as t:
  outer=Path(t)/'outer.zip';apk=Path(t)/'source.apk'
  with outer.open('wb') as out:
   for part in parts:
    with part.open('rb') as src:shutil.copyfileobj(src,out,1024*1024)
  with zipfile.ZipFile(outer) as z:
   names=[n for n in z.namelist() if n.lower().endswith('.apk')];assert len(names)==1
   with z.open(names[0]) as src,apk.open('wb') as out:shutil.copyfileobj(src,out,1024*1024)
  run(apk)
