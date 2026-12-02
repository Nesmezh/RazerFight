#!/usr/bin/env python3
"""Validate raw imported animation bytes, XML bindings, mesh and track reconstruction.
Does not execute the Bevy runtime or establish parity with original IL2CPP.
"""
import hashlib,json,math,struct,xml.etree.ElementTree as ET
from pathlib import Path
R=Path(__file__).resolve().parents[1]; S=R/'source_data/boss191'; A=R/'assets/data'
load=lambda p:json.loads(p.read_text()); sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
report=load(R/'analysis/boss191_cast_report.json'); data=load(A/'boss191_casts.json'); ext=load(A/'boss191_extended.json'); moves=ET.parse(R/'source_data/config/animations/moves.xml').getroot().find('Moves'); raw={}
for name,info in report['source_hashes'].items():
 p=S/(name+'.bytes');assert sha(p)==info['sha256'],name
 b=p.read_bytes(); n,=struct.unpack_from('<I',b);o=4; fs=[]
 for _ in range(n):
  flag,c=struct.unpack_from('<BI',b,o);o+=5; assert flag in {0,1,2,3,4,5,6,255}; pts=list(struct.iter_unpack('<fff',b[o:o+c*12]));o+=c*12;assert len(pts)==c and all(math.isfinite(x) for q in pts for x in q);fs.append(pts)
 assert b[o:] in (b'',b'\1') and n==info['frames'] and sorted(set(map(len,fs)))==info['node_counts'];raw[name]=fs
assert len(raw)==20 and sum(map(len,raw.values()))==1013
for name,c in data['casts'].items():
 m=moves.find(f"*[@Name='{name}']");assert m is not None and name==c['move'];n=Path(m.get('FileName')).stem.lower();assert c['clip']=='boss191_'+n and c['first_frame']==int(m.get('FirstFrame','1'))
 assert c['spawn_frame']==min((int(x.get('Frame','1')) for x in m.findall('./Actions/CreatePlayer') if x.get('Frame','1').isdigit()),default=None)
 track=data['clips'][c['clip']];assert track['fps']==30 and len(track['frames'])==len(raw[n])==len(track['depth'])==len(track['root']);
 for frame,f,d,r in zip(raw[n],track['frames'],track['depth'],track['root']):
  assert r==frame[18][0] and d==[q[2] for q in frame[:67]] and len(f['points'])==67
  for q,p in zip(frame,f['points']):assert math.isclose(p[0],q[0]-r,abs_tol=0.00015) and p[1]==q[1]
assert len(data['casts'])==22 and len(data['clips'])==19
assert sum(len(t['frames']) for t in data['clips'].values())==987
for k,n,indices in [('hoaxen','hoaxen_ability',list(range(67))+list(range(255,279))),('director','tentacle_ability',list(range(91))),('mine','mine_start',list(range(4)))]:
 t=ext[k];g=t['geometry'];fs=raw[n];assert len(t['frames'])==len(fs)
 for i,(f,p) in enumerate(zip(fs,t['frames'])):
  ref=fs[2][1][0] if k=='mine' else f[18][0]; assert len(p)==len(indices)
  for j,q in zip(indices,p):assert math.isclose(q[0],f[j][0]-ref,abs_tol=0.00015) and q[1]==f[j][1]
 for v in g['vertices']:
  assert all(0<=j<len(indices) and math.isfinite(w) for j,w in v)
 for a,b,c in g['triangles']:assert all(0<=i<len(g['vertices']) for i in [a,b,c])
 for a,b,*_ in g['capsules']:assert all(0<=i<len(g['vertices']) for i in [a,b])
 assert all(e in g['edges'] for e in t['edges']);assert all(len(e)==2 and all(0<=i<len(g['vertices']) for i in e) for e in g['edges'].values())
assert len(ext['mine']['geometry']['triangles'])==100
assert sha(S/'mdl_body_tentacle_skeleton.xml')=='f32cdf7ee3c2002b84c2698c43144ca8068d9c5cd3caa7de26c4753e6bd6446c'
perks=ET.parse(R/'source_data/config/perks.xml').getroot(); pp={p.get('Name'):p for p in perks.iter('Perk')}; definitions=load(A/'boss191.json')['perks']
for id,d in definitions.items():
 assert id in pp,id
 s=pp[id].find('Set');assert s is not None
 for key,v in d['params'].items():assert (s.get(key) or pp[pp[id].get("Template")].find("Set").get(key))==v,(id,key,v,s.get(key))
physics=load(R/'assets/equipment/physics.json')['moves'];assert [h['start'] for h in physics['TitanThrowForward']['attacks']]==[20,53];assert len(physics['KiboAbilityStartPlayerHit']['attacks'])==8
print('Boss191 verified: 20 raw animation resources / 1013 frames; 22 mapped moves; 987 shared-skeleton frames; 3 extended models; 6 additional perk definitions; source data only')
