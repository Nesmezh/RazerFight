#!/usr/bin/env python3
import json, hashlib, math, struct
from pathlib import Path
from PIL import Image
R=Path(__file__).resolve().parents[1];D=R/'assets/fight';db=json.loads((D/'clips.json').read_text());report=json.loads((R/'analysis/apk_report.json').read_text()); total=0
for rel,v in report['selected'].items():
 p=R/rel;assert p.is_file(),rel;assert hashlib.sha256(p.read_bytes()).hexdigest()==v['sha256'],rel
for i in range(db['pages']):
 with Image.open(D/f'atlas_{i}.png') as im: assert im.size==(2048,2048);im.verify()
for name,c in db['clips'].items():
 src=(R/'source_data/clips'/c['source']).read_bytes();count=struct.unpack_from('<I',src)[0]; assert len(c['frames'])==count
 pos=4
 for fr in c['frames']:
  flag,n=struct.unpack_from('<BI',src,pos);pos+=5;assert flag in (1,3,5) and n==67
  vals=[struct.unpack_from('<fff',src,pos+12*i) for i in range(n)];pos+=12*n
  x,y,w,h=fr['rect'];assert 0<=fr['page']<db['pages'] and 0<=x<x+w<=2048 and 0<=y<y+h<=2048
  assert all(abs(a[0]-(b[0]-vals[18][0]))<1e-4 and abs(a[1]-b[1])<1e-4 for a,b in zip(fr['points'],vals))
  total+=1
 assert pos==len(src)
for p in D.glob('dojo_*.png'):
 with Image.open(p) as im:im.verify()
print(f'OK: {len(db["clips"])} variants, {total} frames, {db["pages"]} pages, source hashes match')
