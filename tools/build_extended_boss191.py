#!/usr/bin/env python3
"""Build projected extended geometry using original node names and authored pose tracks.
Hoaxen's 279-channel track includes a 24-channel tentacle block at 255..278;
its match to the director's 91-channel track is verified across all frames.
"""
import json,struct,hashlib,xml.etree.ElementTree as ET,copy
from pathlib import Path
import numpy as np
from import_equipment import geometry
R=Path(__file__).resolve().parents[1]; S=R/'source_data/boss191'; E=R/'source_data/equipment'
def frames(n):
 b=(S/(n+'.bytes')).read_bytes();k,=struct.unpack_from('<I',b);o=4;f=[]
 for _ in range(k):
  t,c=struct.unpack_from('<BI',b,o);o+=5;f.append(np.frombuffer(b,dtype='<f4',count=c*3,offset=o).reshape(-1,3));o+=c*12
 assert o==len(b) or (o+1==len(b) and b[o:]==b'\1');return np.array(f)
base=ET.parse(E/'mdl_skeleton.xml').getroot();director=ET.parse(S/'mdl_body_tentacle_skeleton.xml').getroot();assert [x.tag for x in base.find('Nodes')]==[x.tag for x in list(director.find('Nodes'))[:67]]
anchors=copy.deepcopy(director); ns=anchors.find('Nodes');assert len(ns)==101
for x in list(ns)[91:]:ns.remove(x)
a=frames('hoaxen_ability');b=frames('tentacle_ability');assert a.shape==(51,279,3) and b.shape==(51,91,3)
# The two poses share their base motion; tentacle tracks correspond in sequence,
# but the left arm has an intentional position difference. Preserve both sources.
err=np.sqrt(np.mean((a[:,255:279]-b[:,67:91])**2,axis=(0,2)));assert np.max(err)<12
assert np.mean(np.abs(a[:,:67]-b[:,:67]))<0.01
out={}; cast_path=R/'assets/data/boss191_casts.json'; casts=json.loads(cast_path.read_text())
for key,move,fs,model in [('hoaxen','HoaxenSpikeStrikePlayer',np.concatenate([a[:,:67],a[:,255:279]],axis=1),E/'mdl_body_hoaxen_raid.xml'),('director','DirectorHoaxenSpikeStrikePlayer',b,S/'mdl_body_tentacle_skeleton.xml')]:
 g=geometry(model.read_bytes(),anchors);extended=lambda i:any(j>=67 for j,w in g['vertices'][i])
 # Render only the extended appendages over the existing humanoid mesh.
 g['triangles']=[t for t in g['triangles'] if any(extended(i) for i in t)]
 g['capsules']=[t for t in g['capsules'] if extended(t[0]) or extended(t[1])]
 edges={k:float(1.0) for k in ('Edge132','Edge139','Edge174','Edge175')};xml=ET.parse(model).getroot()
 for n in xml.find('Figures'):
  if n.get('Edge') in edges:edges[n.get('Edge')]=max(float(n.get('Radius1','1')),float(n.get('Radius2','1')))
 assert all(k in g['edges'] for k in edges)
 assert len(g['triangles'])+len(g['capsules'])>0
 normalized=fs.copy();normalized[:,:,0]-=fs[:,18:19,0];track='boss191_'+('hoaxen_ability' if key=='hoaxen' else 'tentacle_ability')
 out[key]={'geometry':g,'frames':normalized[:,:,:2].tolist(),'edges':edges,'source':model.relative_to(R).as_posix()}
 # The shared base uses the existing 67-node Ragdoll solver; all extended
 # channels stay in the overlay and edge sampler, never truncate raw sources.
 casts['clips'][track]={'fps':30,'frames':[{'page':0,'rect':[0]*4,'offset':[0]*2,'size':[0]*2,'points':f[:67].tolist()} for f in normalized[:,:,:2]],'root':fs[:,18,0].tolist(),'depth':fs[:,:67,2].tolist()}
 casts['casts'][move]={'clip':track,'move':move,'spawn_frame':None,'first_frame':1}
 print(key,'triangles',len(g['triangles']),'capsules',len(g['capsules']),'edges',edges)
# Mine has exactly four authored nodes, in the missile skeleton order.
ms=ET.parse(E/'mdl_skeleton_missile.xml').getroot();m=frames('mine_start');assert m.shape==(26,4,3)
assert [n.tag for n in ms.find('Nodes')]==['Ranged-Node1_1','Ranged-Node2_1','Ranged-Node3_1','Ranged-Node4_1']
g=geometry((E/'mdl_mine.xml').read_bytes(),ms);assert len(g['triangles'])==100 and 'Mine-Edge1' in g['edges'];m[:,:,0]-=m[2,1,0];out['mine']={'geometry':g,'frames':m[:,:,:2].tolist(),'edges':{'Mine-Edge1':0.5},'source':'source_data/equipment/mdl_mine.xml'}
cast_path.write_text(json.dumps(casts,separators=(',',':'),allow_nan=False));(R/'assets/data/boss191_extended.json').write_text(json.dumps(out,separators=(',',':'),allow_nan=False));print('mine triangles',len(g['triangles']),'mapping maximum RMS',float(max(err)))
