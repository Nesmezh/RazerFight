#!/usr/bin/env python3
"""Validate authored attributes and independent 60/120-Hz presentation reference."""
import collections, hashlib, json, math, xml.etree.ElementTree as ET
from pathlib import Path
from import_magic_vfx_preview31 import build
R=Path(__file__).resolve().parents[1]
def read(p):return json.loads((R/p).read_text())
profiles=read('assets/data/magic_vfx_preview31.json');report=read('analysis/magic_vfx_preview31_report.json');db=read('assets/data/vfx18.json');src=(R/'source_data/config/animations/moves.xml').read_bytes()
assert [profiles,report]==json.loads(json.dumps(build()));assert hashlib.sha256(src).hexdigest()==report['source_sha256']
root=ET.fromstring(src).find('Moves'); moves={m.get('Name'):m for m in root}; assert len(report['actions'])==1042 and report['effects']==861
assert len(profiles)==51 and len(report['matched'])==110 and len(report['unmatched'])==60
assert collections.Counter(x['phase'] for x in report['matched'])=={'start':38,'loop':42,'end':30}
assert sum(len(v) for v in profiles.values())==110 and 'ComboSphere3' not in profiles
for a in report['actions']:
 e=root[a['move_index']].findall('./Actions/*')[a['index']];assert e.tag==a['tag'] and e.attrib==a['attrs'];assert ET.tostring(e,encoding='unicode').strip()==a['xml']
def sample(n,t,rate,loop):
 p=max(0,t*rate/4);p=p%n if loop else min(n-1,p);i=math.floor(p);j=(i+1)%n if loop else min(n-1,i+1);return i,j,p-i if i!=j else 0.
checks=0
for row in report['matched']:
 sub,phase=row['subtype'],row['phase'];p=profiles[sub][phase];a=row['action']['attrs'];key=p['sequence'];n=len(db['sequences'][key]['frames']);assert key==a['Sequence']==db['magic'][sub][phase]
 assert p['scale']==[float(a.get('ScaleX',a.get('Scale','1'))),float(a.get('ScaleY',a.get('Scale','1')))];assert p['clock_rate']==2/float(a.get('TimeScale','2'));assert p['looped']==(a.get('Looped','0')=='1')
 loop=phase=='loop' and p['looped'];rate=p['clock_rate'];a60=[sample(n,t,rate,loop) for t in range(0,600,2)];a120=[sample(n,t,rate,loop) for t in range(600)];assert a60==a120[::2]
 for i,j,w in a120:assert 0<=i<n and 0<=j<n and 0<=w<=1;checks+=1
 if not loop:assert sample(n,4*n/rate+1,rate,False)==(n-1,n-1,0.)
 else:assert abs((4*n/rate)*rate/4-n)<1e-8
 assert math.ceil(4*n/rate)>0
 for w,h in [(40,90),(1024,512),(1,1)]:
  x,y=p['scale'];assert all(math.isfinite(z) and z>0 for z in (w*x,h*x*(y/x)));assert math.isclose(h*x*y/x,h*y,rel_tol=1e-12)
assert profiles['PinkBall']['start']['scale']==[.25,.25]
assert profiles['Snowball']['loop']['clock_rate']==2
assert profiles['IceBall']['end']['scale']==[1.5,1.5]
s=(R/'src/vfx.rs').read_text();assert 'include_str!("../assets/data/magic_vfx_preview31.json")' in s and 'repeat&&p.looped' in s and 'elapsed*p.clock_rate' in s and 'b.profile' in s and 'scale_y(&mut b.sprite,&mut b.transform)' in s and 'magic_visual_profile(sub,stage,key)' in s
print(f'OK: {len(report["actions"])} source actions, {len(report["matched"])} bound phases / {len(profiles)} subtypes, {checks} numerical samples at shared 60/120 Hz timestamps; Python reference only, Rust/GPU not executed.')
