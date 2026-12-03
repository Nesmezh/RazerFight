#!/usr/bin/env python3
"""Validate complete offline atlas payload and every original frame reference."""
import collections,hashlib,json,re,math,sys,zipfile
from pathlib import Path
from PIL import Image
R=Path(__file__).resolve().parents[1];A=R/'assets';r=json.loads((R/'analysis/vfx18_report.json').read_text());d=json.loads((A/'data/vfx18.json').read_text())
assert not r['missing'] and not r['errors'] and not r['mod_errors']
assert len(r['atlases'])==561 and r['mod_atlases']==21
assert len(d['sequences'])==len(r['atlases']) and set(d['sequences'])==set(r['atlases'])
assert d['magic']==r['magic'] and d['events']==r['events'] and d['status']==r['status']
assert len(d['magic'])==71 and len(d['status'])==10 and len(d['events'])==7
assert set(d['magic']['FireBall'])=={'start','loop','end'}
assert sum(len(m)==3 for m in d['magic'].values())==45
seen=set();frames=0
for key,v in r['atlases'].items():
 f=A/v['file'];assert f.resolve().is_relative_to(A.resolve()) and f.is_file() and f not in seen;seen.add(f)
 assert hashlib.sha256(f.read_bytes()).hexdigest()==v['sha256'],key
 with Image.open(f) as im:assert list(im.size)==v['size'] and max(im.size)<=4096;im.verify()
 seq=d['sequences'][key];assert seq['file']==v['file'] and seq['atlas_size']==v['size'];assert seq['frames']==[x['rect'] for x in v['frames']];assert seq['offsets']==[x.get('offset',[0,0]) for x in v['frames']]
 assert len(seq['frames'])==len(seq['offsets']) and seq['frames'];w,h=v['size'];cw,ch=seq['canvas'];assert cw>0 and ch>0
 for fr in seq['frames']:
  x,y,a,b=fr;assert all(isinstance(t,int) for t in fr) and 0<=x<a<=w and 0<=y<b<=h and a-x<=cw and b-y<=ch,(key,fr)
 frames+=len(v['frames'])
 assert len({x['name'] for x in v['frames']})==len(v['frames']),key
assert frames==12192
assert all(k in d['sequences'] for k in [*d['status'].values(),*d['events'].values(),*(v for m in d['magic'].values() for v in m.values())])
assert all(set(m)<={'start','loop','end'} and 'loop' in m for m in d['magic'].values())
assert set((A/'vfx').glob('*.png'))==seen
# Active subtype coverage is counted independently from aliases and hidden helpers.
magic=json.loads((A/'data/magic.json').read_text())['magic']+json.loads((A/'data/magic_extra.json').read_text())['base_magic'];active={m['subtype'] for m in magic if m['subtype'] and m['style'] not in ('disabled','unsupported')};assert active-set(d['magic'])=={'HitBox','VerticalTrigger'}
if len(sys.argv)>1:
 with zipfile.ZipFile(sys.argv[1]) as z:
  for k,v in r['atlases'].items():
   if 'plist' in v:
    assert hashlib.sha256(z.read(v['source'])).hexdigest()==v['sha256']
    assert hashlib.sha256(z.read(v['plist'])).hexdigest()==v['plist_sha256']
print(f'OK: {len(seen)} atlases, {frames} source frames, {len(active&set(d["magic"]))}/{len(active)} active subtypes, 45 complete visual phase mappings, 10 status roles. Rust runtime not exercised.')
