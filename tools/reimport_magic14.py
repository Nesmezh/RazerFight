#!/usr/bin/env python3
"""Re-extract the original cast/FX resources from the 17 user-provided parts."""
import argparse, shutil, tempfile, subprocess, sys, zipfile
from pathlib import Path
R=Path(__file__).resolve().parents[1]
p=argparse.ArgumentParser();p.add_argument('--parts',type=Path,required=True);a=p.parse_args()
parts=sorted(a.parts.glob('SF2_mod.zip.[0-9][0-9][0-9]'));assert [int(x.suffix[1:]) for x in parts]==list(range(1,18))
with tempfile.TemporaryDirectory() as td:
 full=Path(td)/'full.zip';apk=Path(td)/'original.apk'
 with full.open('wb') as out:
  for x in parts:
   with x.open('rb') as f:shutil.copyfileobj(f,out,1024*1024)
 with zipfile.ZipFile(full) as z:
  names=[n for n in z.namelist() if n.lower().endswith('.apk')];assert len(names)==1
  with z.open(names[0]) as src,apk.open('wb') as out:shutil.copyfileobj(src,out,1024*1024)
 for tool in ['import_magic_casts.py','import_magic_fx.py']:subprocess.run([sys.executable,str(R/'tools'/tool),str(apk)],check=True,cwd=R)
