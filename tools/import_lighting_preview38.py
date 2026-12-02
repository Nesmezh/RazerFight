#!/usr/bin/env python3
"""Extract per-frame radiance estimates from the already recovered source art.
These are reconstructed light intensities, not Unity Light components."""
from pathlib import Path
import hashlib,json
from PIL import Image
R=Path(__file__).resolve().parents[1]
def load(path):return json.loads((R/path).read_text())
report=load('analysis/glow_preview23_report.json');seq=load('assets/data/vfx18.json')['sequences'];arenas=load('assets/data/live_arenas.json')
linear=[x/255/12.92 if x/255<=.04045 else ((x/255+.055)/1.055)**2.4 for x in range(256)]
result={'combat':{},'arena':{}};audit=[];cache={}
def add(category,item,frames):
 file=item['file'];p=R/'assets'/file
 if file not in cache:cache[file]=Image.open(p).convert('RGBA')
 im=cache[file];assert hashlib.sha256(p.read_bytes()).hexdigest()==item['sha256']
 samples=result[category].setdefault(file,[])
 for rect in frames:
  if any(s['rect']==rect for s in samples):continue
  crop=im.crop(tuple(rect));crop.thumbnail((96,96),Image.Resampling.BOX)
  pixels=list(crop.getdata());rgb=[0.,0.,0.];energy=0.
  for r,g,b,a in pixels:
   v=[linear[r],linear[g],linear[b]];w=a/255*max(v);energy+=w
   for c in range(3):rgb[c]+=v[c]*w
  peak=max(rgb);color=[round(v/peak,7) if peak>1e-10 else 0. for v in rgb]
  # Mean alpha-weighted brightness determines emission; bounded for dark silhouette style.
  power=round(min(1.,energy/max(1,len(pixels))*2.5)*item['gain'],7)
  samples.append({'rect':rect,'rgb':color,'power':power})
 audit.append({'category':category,'file':file,'sha256':item['sha256'],'source':item.get('sequence',item.get('key')),'frames':len(frames)})
for m in report['combat']:add('combat',m,seq[m['sequence']]['frames'])
for m in report['arena']:
 key,l,i=m['key'].split(':');o=next(o for o in arenas[key]['objects'] if o['layer']==int(l) and o['index']==int(i));assert o['file']==m['file'];add('arena',m,o['frames'])
(R/'assets/data/lighting_preview38.json').write_text(json.dumps(result,sort_keys=True,separators=(',',':'))+'\n')
r={'sources':audit,'combat_atlases':len(result['combat']),'arena_placements':len(report['arena']),'arenas':len({m['key'].split(':')[0] for m in report['arena']}),'arena_textures':len(result['arena']),'combat_frames':sum(map(len,result['combat'].values())),'arena_frames':sum(map(len,result['arena'].values())),'max_lights':8,'original_native_light_parameters_recovered':False,'method':'Per-frame alpha-weighted linear texture radiance; bounded reconstructed screen-plane light radius and strength. No shadows or HDR changes.'}
(R/'analysis/lighting_preview38_report.json').write_text(json.dumps(r,indent=2)+'\n');print({k:v for k,v in r.items() if k!='sources'})
