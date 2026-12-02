#!/usr/bin/env python3
"""Verify original resource hashes, every motion frame, geometry and runtime references."""
import hashlib,json,math,struct,collections
from pathlib import Path
from PIL import Image
from import_equipment import frames,xml,children,edge_nodes
R=Path(__file__).resolve().parents[1];D=R/'assets/equipment';S=R/'source_data/equipment';J=lambda p:json.loads(p.read_text());r=J(R/'analysis/equipment_report.json');idx=J(D/'motion_index.json');g=J(D/'geometry.json');m=J(D/'moves.json');raw=(D/'motion.bin').read_bytes();total=0;end=0
for k,info in r['provenance'].items():
 typ,n=k.split(':',1);p=S/(n+('.xml' if typ=='model' else '.bytes'));assert hashlib.sha256(p.read_bytes()).hexdigest()==info['sha256'],k
sk=xml((S/'mdl_skeleton.xml').read_bytes());sk_names=[n.tag for n in children(sk,'Nodes')];sk_edges={e.tag:list(edge_nodes(e)) for e in children(sk,'Edges')};assert len(sk_names)==67 and len(sk_edges)==193
assert J(D/'skeleton.json')=={'nodes':sk_names,'edges':sk_edges};assert sk_names[18]=='NPivot' and sk_names[19]=='Weapon-Node1_1' and sk_names[23]=='Weapon-Node1_2'
assert not r['encoded_models'] and not r['decode_errors'];assert all(r['provenance']['model:'+n]['format']=='base64-aes256-cbc-pkcs7' for n in r['decoded_models'])
for n,offset in sorted(idx.items(),key=lambda x:x[1]):
 assert offset==end;seq=frames((S/(n+'.bytes')).read_bytes());count,=struct.unpack_from('<I',raw,offset);assert count==len(seq);p=offset+4
 for f in seq:
  k,=struct.unpack_from('<H',raw,p);p+=2;assert k==len(f)
  for a,b in f:
   aa,bb=struct.unpack_from('<ff',raw,p);p+=8;assert abs(a-aa)<0.001 and abs(b-bb)<0.001
  total+=1
 end=p
assert end==len(raw) and total==r['frames'] and len(idx)==r['clips']
for n,v in g.items():
 count=len(v['vertices']);assert len(v['triangles'])+len(v['capsules'])<=v['total'];assert all(0<=i<67 and math.isfinite(w) for a in v['vertices'] for i,w in a)
 assert all(0<=i<count for t in v['triangles'] for i in t);assert all(0<=i<count for e in v['edges'].values() for i in e);assert all(0<=a<count and 0<=b<count and all(map(math.isfinite,rest)) for a,b,*rest in v['capsules'])
for t,acts in m.items():
 for k,v in acts.items():
  assert v['clip'] in idx;count,=struct.unpack_from('<I',raw,idx[v['clip']]);assert all(0<=i['start']<=i['end']<count and i['damage']>0 for i in v['intervals']);assert len(v['intervals'])<=64
for k,v in {**J(D/'ranged.json'),**J(D/'static_objects.json')}.items():
 p=R/'assets'/v['file'];Image.open(p).verify();assert all(math.isfinite(s) and s>=0 for s in v['size'])
items=J(D/'items.json');base=J(R/'assets/data/content.json')['items'];assert set(items)=={i['id'] for i in base if i['kind'] in ('Weapon','Armor','Helm','Ranged')};assert all(not v['renderable'] or (v['model'] in (J(D/'ranged.json') if v['kind']=='Ranged' else g)) for v in items.values())
print('OK:',len(idx),'clips,',total,'frames,',len(g),'XML models,',len(r['provenance']),'source hashes,',len(items),'equipment records')
print('Model coverage:',dict(collections.Counter((x['kind'],x['renderable']) for x in items.values())))
