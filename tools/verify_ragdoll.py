#!/usr/bin/env python3
"""Verify reproducible conversion, all 3D depth samples, skeleton and original recovery clips."""
import hashlib,json,math,struct,subprocess,sys,xml.etree.ElementTree as ET
from pathlib import Path
from build_ragdoll import read_frames
R=Path(__file__).resolve().parents[1];D=R/'assets/equipment'; S=R/'source_data'; H=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
files=[D/'ragdoll.json',D/'ragdoll_depth.bin',R/'analysis/ragdoll_report.json']; before=[H(p) for p in files]
subprocess.run([sys.executable,str(R/'tools/build_ragdoll.py')],check=True,cwd=R); assert before==[H(p) for p in files], 'non-reproducible ragdoll import'
d=json.loads(files[0].read_text());raw=files[1].read_bytes();r=json.loads(files[2].read_text());assert H(files[0])==r['data_sha256'] and H(files[1])==r['depth_sha256']
sk=S/'equipment/mdl_skeleton.xml';moves=S/'config/animations/moves.xml';assert H(sk)==r['skeleton_sha256'] and H(moves)==r['moves_sha256'];root=ET.parse(sk).getroot()
assert [n.tag for n in root.find('Nodes')]==[n['name'] for n in d['nodes']]; assert len(d['nodes'])==67 and sum(n['kind']=='Node' for n in d['nodes'])==54 and d['nodes'][d['com']]['name']=='COM'
for n,e in zip(d['nodes'],root.find('Nodes')):assert n['mass']==float(e.get('Mass','0')) and n['fixed']==(e.get('Fixed')=='1')
for m in d['nodes']:
 assert all(0<=i<67 for i in m['children']);assert m['kind']!='MacroNode' or (len(m['children'])==len(m['weights']) and abs(sum(m['weights'])-1)<1e-4)
assert len(d['edges'])==123 and len(d['muscles'])==70 and len(d['colliders'])==13
for e in d['edges']+d['muscles']:assert 0<=e['a']<67 and 0<=e['b']<67 and e['length']>=0
assert d['params']=={'fps':60,'friction':0.2,'gravity':0.4,'iterations':2};assert d['rules']=={'ground_y':45.0,'ground_timeout':120,'lying_y':30.0,'lying_timeout':240,'lying_delta':1.0,'recovery_dx':3.0,'recovery_timeout':180}
end=0;total=0
for name,tr in sorted(d['depth'].items(),key=lambda x:x[1]['offset']):
 assert end==tr['offset'];info=r['source_hashes'][name];p=R/info['source'];assert H(p)==info['sha256'];frames=read_frames(p.read_bytes());assert len(frames)==tr['frames']
 for i,f in enumerate(frames):
  assert raw[end:end+268]==struct.pack('<67f',*(p[2] for p in f[:67]));end+=268;total+=1
  if name in d['recovery']:
   rec=d['recovery'][name];assert rec['frames'][i]==[[p[0]-f[18][0],p[1]] for p in f] and rec['root_x'][i]==f[18][0]
assert end==len(raw) and total==r['depth_frames'] and len(d['depth'])==r['depth_tracks'];assert len(d['unstable'])==r['unstable_definitions']
assert d['recovery']['standup']['first_tick']==12 and d['recovery']['standup_back']['first_tick']==10
assert d['recovery']['standup']['invulnerable_until']==50 and d['recovery']['standup_back']['invulnerable_until']==36
print(f'Ragdoll resources verified: {len(d["depth"])} depth tracks, {total} frames, {total*67} Z coordinates, 67 nodes, 193 links, 2 original recovery clips')
