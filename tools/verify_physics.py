#!/usr/bin/env python3
"""Verify physics import is reproducible and references actual original data."""
import hashlib,json,math,struct,subprocess,sys,xml.etree.ElementTree as ET
from pathlib import Path
R=Path(__file__).resolve().parents[1]; D=R/'assets/equipment'; S=R/'source_data'; H=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
files=[D/'physics.json',R/'analysis/physics_report.json']; before=[H(p) for p in files];subprocess.run([sys.executable,str(R/'tools/build_physics.py')],check=True,cwd=R);assert before==[H(p) for p in files], 'physics data not reproducible'
p=json.loads(files[0].read_text()); r=json.loads(files[1].read_text()); re=json.loads((D/'reactions.json').read_text()); rr=json.loads((R/'analysis/reaction_report.json').read_text())
assert p['params']=={'fps':60,'friction':0.2,'gravity':0.4,'iterations':2};assert len(p['body'])==13;assert len(p['tracks'])==r['root_tracks'];assert sum(map(len,p['tracks'].values()))==r['root_frames'];assert len(p['model_edges'])==r['model_edge_sets']
for n,track in p['tracks'].items():
 info=r['provenance'][n];f=R/info['source'];assert H(f)==info['sha256'];b=f.read_bytes();nf,=struct.unpack_from('<I',b);assert nf==len(track);off=4
 for x in track:
  flag,c=struct.unpack_from('<BI',b,off);off+=5;px=struct.unpack_from('<f',b,off+18*12)[0];assert px==x and math.isfinite(x);off+=c*12
 assert off==len(b) or (off+1==len(b) and b[off:]==b'\1')
for n,frames in re['clips'].items():
 f=S/'reactions'/f'{n}.bytes';assert H(f)==rr['sources'][n]['sha256'];b=f.read_bytes();off=4
 assert len(frames)==struct.unpack_from('<I',b)[0]
 for pts in frames:
  flag,c=struct.unpack_from('<BI',b,off);off+=5;assert len(pts)==c and c>=67;root=struct.unpack_from('<f',b,off+18*12)[0]
  for i,(x,y) in enumerate(pts):
   a,b0,_=struct.unpack_from('<fff',b,off+12*i);assert x==a-root and y==b0
  off+=c*12
for cat,ms in re['mapping'].items():
 for event,v in ms.items():assert v['clip'] in re['clips'] and v['move'] in p['moves']
assert abs(p['tracks']['step_forward'][-1]-p['tracks']['step_forward'][0]-66)<1;assert abs(p['tracks']['forward_roll'][-1]-p['tracks']['forward_roll'][0]-404)<1
for family,actions in json.loads((D/'moves.json').read_text()).items():
 for act,v in actions.items():
  m=p['selected'][family+'|'+v['name']+'|'+v['clip']]
  for iv in v['intervals']:
   assert any(iv['start']==j['start'] and iv['end']==j['end'] and abs(iv['damage']-j['damage'])<1e-5 and iv['edges']==j['edges'] for j in m['attacks'])
print('Physics import verified:',r['root_tracks'],'tracks,',r['root_frames'],'root frames,',len(re['clips']),'reaction clips,',sum(map(len,re['clips'].values())),'reaction frames,',len(p['selected']),'selected motion definitions')
