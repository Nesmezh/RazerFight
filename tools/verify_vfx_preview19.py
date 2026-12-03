#!/usr/bin/env python3
"""Validate original atlas provenance and independent numeric emitter reference.
Does not execute Rust, compile shaders, or compare rendered Android frames."""
from pathlib import Path
import collections,hashlib,json,math
R=Path(__file__).resolve().parents[1]
def load(p):return json.loads((R/p).read_text())
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
recipes=load('assets/data/vfx_layers_preview19.json'); db=load('assets/data/vfx18.json'); src=load('analysis/vfx18_report.json')['atlases'];report=load('analysis/vfx_preview19_report.json');inventory=load('analysis/vfx_preview19_material_inventory.json')
assert len(recipes)==report['recipe_count']==11
assert len(db['sequences'])==561 and sum(len(s['frames']) for s in db['sequences'].values())==12192
assert collections.Counter(i['class'] for i in inventory)=={21:22,48:3}
classes=collections.Counter()
for b in load('analysis/bundle_catalog.json'):
 for k,n in b['class_counts'].items():classes[int(k)]+=n
assert classes[21]==22 and classes[48]==3 and classes[198]==classes[199]==0
assert len({(i['cab'],i['path_id']) for i in inventory})==25
assert all(len(i['sha256'])==64 and i['bytes']>0 for i in inventory)
counts=collections.Counter();pairs=[]
for base,layers in recipes.items():
 assert base in db['sequences'] and 1<=len(layers)<=3
 for l in layers:
  k=l['sequence'];assert k in db['sequences'];assert src[k]['source']==src[base]['source'];assert sha(R/'assets'/db['sequences'][k]['file'])==src[k]['sha256']
  assert all(math.isfinite(n) for n in [l['scale'],l['z'],l['opacity'],l['period'],l['life'],l['gravity'],*l['offset'],*l['tint'],*l['spread'],*l['velocity'],*l['growth']]);assert 0<l['scale']<=2 and 0<=l['opacity']<=1 and abs(l['z'])<=.05 and 1<=l['count']<=12 and 0<l['life']<=l['period'] and min(l['growth'])>0
  assert all(0<=c<=1 for c in l['tint']) and len(l['offset'])==len(l['velocity'])==len(l['spread'])==len(l['growth'])==2
  counts[l['mode']]+=1;pairs.append((base,k,l['mode']))
assert counts=={'overlay':9,'emitter':3} and report['overlay_count']==9 and report['emitter_count']==3
assert set(pairs)=={(x['primary'],x['secondary'],x['mode']) for x in report['pairs']}
for x in report['pairs']:assert x['secondary_sha256']==src[x['secondary']]['sha256']
mask=0xffffffff
def noise(n):
 n=(n+0x9e3779b9)&mask;n^=n>>16;n=(n*0x7feb352d)&mask;n^=n>>15;n=(n*0x846ca68b)&mask;n^=n>>16
 return (n>>8)/16777216

def evaluate(l,i,t,repeat,parent,child):
 if not math.isfinite(t) or t<0 or i>=min(l['count'],12):return None
 if l['mode']=='overlay':return (t if repeat else min(t/parent,1)*child,l['offset'],l['scale'],l['opacity'])
 period=l['period'];life=l['life'];elapsed=t-period*i/l['count']
 if elapsed<0:return None
 cycle=math.floor(elapsed/period) if repeat else 0;age=elapsed-cycle*period
 if age>=life:return None
 seed=(i*131+cycle*977)&mask;x=noise(seed)-.5;y=noise((seed+19)&mask)-.5
 sec=age/120;p=age/life;fade=min(p*8,1)*min((1-p)*4,1)
 return (p*child,[l['offset'][0]+x*l['spread'][0]+(l['velocity'][0]+x*.18)*sec,l['offset'][1]+y*l['spread'][1]+l['velocity'][1]*sec+.5*l['gravity']*sec*sec],l['scale']*(l['growth'][0]+(l['growth'][1]-l['growth'][0])*p),l['opacity']*fade)
checks=0
for base,layers in recipes.items():
 parent=len(db['sequences'][base]['frames'])*4
 for l in layers:
  child=len(db['sequences'][l['sequence']]['frames'])*4
  for repeat in (False,True):
   for i in range(l['count']):
    a=[evaluate(l,i,t,repeat,parent,child) for t in range(0,480,2)]
    b=[evaluate(l,i,t,repeat,parent,child) for t in range(480)]
    assert a==b[::2]
    for s in b:
     if s is not None:assert all(math.isfinite(n) for n in (s[0],*s[1],s[2],s[3])) and s[2]>0 and 0<=s[3]<=1
     checks+=1
    if l['mode']=='emitter':
     assert evaluate(l,i,l['period']*i/l['count']+l['life'],False,parent,child) is None
    else:assert evaluate(l,i,parent,False,parent,child)[0]==child
# Model allocation in the exact order: primary, primary crossfade, layer, layer crossfade.
for primary in range(193):
 for layers in (0,1,7,30,192,500):
  n=primary;primary_mix=min(n,192-n);n+=primary_mix;decor=min(layers,192-n);n+=decor;mix=min(decor,192-n);n+=mix;assert primary<=n<=192
s=(R/'src/vfx.rs').read_text();core=(R/'src/core.rs').read_text();lib=(R/'src/lib.rs').read_text();workflow=(R/'.github/workflows/build.yml').read_text();model=(R/'src/vfx_layers.rs').read_text()
assert 'mod vfx_layers;' in lib and 'vfx_layers::evaluate' in s and 'finish_draws(&mut out,&server)' in s and 'finish_draws(&mut draws,server)' in s
assert 'for i in 0..24{c.spawn((Sprite::default()' in (R/'src/menu_preview.rs').read_text()
assert 'cache.keep_layers(server,key)' in s and 'MAX_SPRITES.saturating_sub(out.len())' in s and 'spare-=1' in s and 'out.extend(secondary_blends)' in s
assert 'effect_rage_back_start","effect_rage_back_end' in s and 'a.status.frenzy>0];' in core
assert 'elapsed/period' in model and 'age/120.' in model and 'noise(seed)' in model and 'python tools/verify_vfx_preview19.py' in workflow
print(f'OK: 11 VFX recipes, 9 overlays, 3 emitters, {checks} numeric sample cases, 1158 capacity cases; original paired atlas hashes, 22 materials and 3 shader objects indexed, 561 atlases/12192 frames retained. Python reference/source checks only; Rust/GPU not executed.')
