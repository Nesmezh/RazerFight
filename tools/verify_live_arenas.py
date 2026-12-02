#!/usr/bin/env python3
"""Verify original XML/atlas metadata and reference math; not a compiled game test."""
import collections, hashlib, json, math, sys, zipfile
import xml.etree.ElementTree as ET
from pathlib import Path
from PIL import Image
R=Path(__file__).resolve().parents[1]; A=R/'assets'
def read(p):return json.loads((R/p).read_text())
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def same(a,b):return math.isclose(a,b,abs_tol=1e-8,rel_tol=1e-8)
D=read('assets/data/live_arenas.json'); Q=read('analysis/live_arenas_report.json'); T=Q['textures'];L=Q['locations']
assert set(D)==set(L) and len(D)==96 and not Q['errors']
seen=set();frames=0
for key,v in T.items():
 p=A/v['file'];assert p.resolve().is_relative_to(A.resolve()) and p.is_file() and p not in seen;seen.add(p)
 assert sha(p)==v['sha256'] and p.stem==key
 with Image.open(p) as im:assert list(im.size)==v['size'] and max(im.size)<=4096;im.verify()
 w,h=v['size'];ids=set()
 for n,s in v['frames'].items():
  x,y,a,b=s['rect'];assert 0<=x<a<=w and 0<=y<b<=h and s['sprite_id'] not in ids;ids.add(s['sprite_id']);frames+=1
assert seen==set((A/'live_arenas').glob('*.png'))
counts=collections.Counter();resolved=collections.Counter();curves=0;emit=0;active=0;partial=0;nested=0;seq_count=0;texture_mappings=collections.Counter();max_bytes=0
for loc,a in D.items():
 rep=L[loc];cfg=R/rep['config'];assert sha(cfg)==rep['sha256'];root=ET.parse(cfg).getroot()
 for k in ('Width','Height','Floor','Wall'):assert same(float(root.get(k,0)),a[k.lower()])
 layers=root.findall('Layer');assert len(layers)==rep['layers'];counts['Layer']+=len(layers)
 byid={(o['layer'],o['index']):o for o in a['objects']};assert len(byid)==len(a['objects']);miss={tuple(x[:2]):x for x in rep['missing']};assert not set(byid)&set(miss)
 front=False;missing_back=0;total=collections.Counter();got=collections.Counter()
 for li,l in enumerate(layers):
  for ei,e in enumerate(l):
   if e.tag=='ModelsViewer':front=True;continue
   if e.tag not in ('Image','SimpleEffect','ParticleEffect','NewParticleEffect'):continue
   total[e.tag]+=1;counts[e.tag]+=1
   if e.tag=='SimpleEffect':nested+=len(list(e.iter('SimpleEffect')))-1
   o=byid.get((li,ei))
   if o is None:
    assert (li,ei) in miss,(loc,li,ei);missing_back+=int(not front and e.tag=='Image');continue
   got[e.tag]+=1;resolved[e.tag]+=1;assert o['tag']==e.tag and o['name']==e.get('ClassName') and o['source_attrs']==e.attrib and o['front']==front
   assert o['factor']==float(l.get('Factor')) and o['atlas']==l.get('Atlas','') and o['scaling']==l.get('Scaling',l.get('caling','0'))
   for k,v in [('X','x'),('Y','y'),('Width','w'),('Height','h')]:assert same(o[v],float(e.get(k,0)))
   if o['file']:
    t=T[Path(o['file']).stem];assert t['texture']==o['texture'];w,h=t['size'];known={tuple(f['rect']) for f in t['frames'].values()}
    for x,y,b,c in o['frames']:assert 0<=x<b<=w and 0<=y<c<=h and (tuple([x,y,b,c]) in known or [x,y,b,c]==[0,0,w,h])
   if e.tag in ('ParticleEffect','NewParticleEffect'):
    emit+=1;assert o['kind'] in ('rain','snow','leaf','smoke','ash','dust','spark','star');texture_mappings[o['texture_mapping']]+=1;continue
   assert o['w']!=0 and o['h']!=0
   assert o['flip_x']==(e.get('FlipX')=='1') and o['flip_y']==(e.get('FlipY')=='1')
   c=int(e.get('Color','0xffffff'),16);assert o['color']==[(c>>shift&255)/255 for shift in (16,8,0)]
   for key in ('Transparency','OscillationX','OscillationY','Rotation'):
    node=e.find(key)
    if node is None:assert key not in o['curves'];continue
    v=o['curves'][key];assert v['offset']==float(node.get('Offset',0));assert v['points']==[[float(p.get(k,0)) for k in ('Period','Value','Ease')] for p in node.findall('Point')];assert all(p[0]>=0 for p in v['points']) and sum(p[0] for p in v['points'])>0;curves+=len(v['points'])
   speed=e.find('Speed');assert o['velocity']==([float(speed.get(k,0)) for k in ('X','Y')] if speed is not None else [0,0])
   for tag,k in [('ReappearX','wrap_x'),('ReappearY','wrap_y')]:
    n=e.find(tag);assert o[k]==([float(n.get(i)) for i in ('Min','Max')] if n is not None else None)
   assert o['frame_speed']==float(e.get('Speed',3)) and o['frame_offset']==float(e.get('Offset',0)) and o['pause']==float(e.get('Pause',0))
   if len(o['frames'])>1 and e.tag=='SimpleEffect':seq_count+=1
 assert rep['images']==[got['Image'],total['Image']] and rep['effects']==[got['SimpleEffect'],total['SimpleEffect']]
 assert rep['emitters']==got['ParticleEffect']+got['NewParticleEffect']
 assert a['layered']==rep['layered'] and a['complete']==rep['complete']
 if a['layered']:assert missing_back==0 and (not rep['masked'] or rep.get('mask_implemented') and a.get('mask'));active+=1
 if a['layered'] and not a['complete']:partial+=1
 if a['complete']:assert got['Image']==total['Image'] and a['layered']
 files={Path(o['file']).stem for o in a['objects'] if o['file'] and (a['layered'] or 'kind' in o or (o['tag']=='SimpleEffect' and len(o['frames'])>1))};max_bytes=max(max_bytes,sum(math.prod(T[f]['size'])*4 for f in files))
assert counts['Layer']==771 and counts['Image']==1620 and counts['SimpleEffect']+nested==577 and emit==67
assert resolved['Image']==sum(x['images'][0] for x in L.values()) and resolved['SimpleEffect']==sum(x['effects'][0] for x in L.values())
# Test continuous reference time and source curve ranges, including wrap and sequence blending.
def wrap(v,r):return r[0]+(v-r[0])%(r[1]-r[0]) if r and r[1]>r[0] else v
def curve(c,t):
 p=c['points'];t=(t+c['offset']/60)%sum(x[0] for x in p);v=p[-1][1]
 for duration,value,ease in p:
  if duration>0 and t<duration:
   a=t/duration;a=a*a if ease<0 else 1-(1-a)**2 if ease>0 else a;return v+(value-v)*a
  t-=max(0,duration);v=value
 return v
def seq(o,t):
 n=len(o['frames']);start=min(o['frame_start'],n-1);d=max(.05,o['frame_speed']);length=(n-start)*d;tick=(t*60+o['frame_offset'])%(length+max(0,o['pause']));f=min(n-1,start+math.floor(tick/d));nxt=f+1 if f+1<n else f if o['pause']>0 else start;mix=0 if tick>=length or nxt==f else tick/d%1;return f,nxt,mix
checks=0
for a in D.values():
 for o in a['objects']:
  if o['tag']!='SimpleEffect':continue
  for t in (0,0.5,1,3,7,30,120):
   for c in o['curves'].values():assert math.isfinite(curve(c,t));checks+=1
   for v,r in [(o['x']+o['velocity'][0]*t*60,o['wrap_x']),(-o['y']+o['velocity'][1]*t*60,o['wrap_y'])]:
    if r and max(r)>min(r):assert min(r)-1e-6<=wrap(v,sorted(r))<max(r)+1e-6;checks+=1
   if len(o['frames'])>1:
    i,j,m=seq(o,t);assert 0<=i<len(o['frames']) and 0<=j<len(o['frames']) and 0<=m<=1;checks+=1
# Recheck same elapsed time under two frame rates; no per-frame movement increments.
for fps in (60,120):
 elapsed=sum(1/fps for _ in range(3*fps));assert abs(elapsed-3)<1e-9
 for a in D.values():
  for o in a['objects']:
   for c in o.get('curves',{}).values():assert abs(curve(c,elapsed)-curve(c,3))<1e-5;checks+=1
src=(R/'src/live_arenas.rs').read_text();lib=(R/'src/lib.rs').read_text();workflow=(R/'.github/workflows/build.yml').read_text()
assert 'PARTICLE_BUDGET:usize=512' in src and 'scene.handles.clear()' in src and 'despawn()' in src and 'is_loaded_with_dependencies' in src
assert 'if session.active() && scene.ready' in src and 'live_arenas::update' in lib and 'live_arenas::LiveArenas::load()' in lib and 'verify_live_arenas.py' in workflow
print(f'OK: {len(D)} configs, {active} layered ({active-partial} complete static images + {partial} incomplete foreground), {len(T)} original textures, {resolved["Image"]}/{counts["Image"]} images, {resolved["SimpleEffect"]}/{counts["SimpleEffect"]} top-level effects, {nested} nested XML records (separate trigger verification in preview17), {curves} curve points, {seq_count} sequences, {emit} emitters, {checks} math checks; peak arena atlas RGBA {max_bytes/2**20:.2f} MiB. No Rust/Android execution.')
print('Emitter texture mappings:',dict(texture_mappings))
