#!/usr/bin/env python3
"""Recover magic rig positions from source binary frames and original LCC macro nodes.
The runtime uses offsets relative to Magic-Node2_1, not native world alignment.
"""
import hashlib,json,math,struct,xml.etree.ElementTree as ET
from pathlib import Path
R=Path(__file__).resolve().parents[1]
def read(p):return json.loads((R/p).read_text())
def sha(b):return hashlib.sha256(b).hexdigest()
def frames(raw):
 n,=struct.unpack_from('<I',raw);off=4;out=[]
 for _ in range(n):
  flag,count=struct.unpack_from('<BI',raw,off);off+=5;assert flag in range(7) and 4<=count<=32
  pts=list(struct.iter_unpack('<fff',raw[off:off+count*12]));off+=count*12
  assert len(pts)==count and all(math.isfinite(x) for p in pts for x in p);out.append(pts)
 assert off==len(raw) or raw[off:]==b'\1';return out
PARTS=['Magic-Node2_1','Magic-Node3_1','Fireball-MacroNode2','MassBomb-MacroNode1']
def build():
 rig=(R/'source_data/equipment/mdl_skeleton_magic.xml').read_bytes();nodes=list(ET.fromstring(rig).find('Nodes'));ids={e.tag:i for i,e in enumerate(nodes)};assert len(ids)==4 and ids[PARTS[0]]==1
 defs={};model_hashes={}
 for p in sorted((R/'source_data/magic_models_preview33').glob('*.xml')):
  b=p.read_bytes();model_hashes[p.stem]=sha(b);defs[p.stem]={e.tag:[sum(float(e.get(f'LCC{k}')) for k in range(1,int(e.get('NodesCount'))+1) if e.get(f'ChildNode{k}')==n.tag) for n in nodes] for e in ET.fromstring(b).find('Nodes') if e.get('Type')=='MacroNode'}
 magic=read('assets/data/magic.json')['magic']+read('assets/data/magic_extra.json')['base_magic'];models={}
 for e in magic:models.setdefault(e['subtype'],set()).add(e['attrs'].get('Model',''))
 stages=read('assets/data/combat_fidelity_preview12.json')['magic_stages'];d=read('assets/data/magic_controller_preview32.json');out={};hashes={};bindings=0
 for sub,v in d['child'].items():
  model,=models[sub];assert model in defs;tracks=[]
  for p,s in zip(v['stages'],stages[sub]['stages']):
   clip=s['clip'];raw=(R/f'source_data/magic_stages_preview12/{clip}.bytes').read_bytes();hashes[clip]=sha(raw);fs=frames(raw);keys={c['part'] for c in p['commands'] if c['kind']=='Effect'}
   # Keep ALL known anchors across a stage boundary: an earlier Follow effect can survive.
   weights={part:[float(i==ids[part]) for i in range(4)] if part in ids else defs[model].get(part) for part in PARTS}
   assert all(weights[k] is not None for k in keys),(sub,keys,weights)
   fs=fs[p['first']-1:p['first']-1+p['duration']//2];assert len(fs)*2==p['duration']
   points=[]
   # In six-node frames, the trailing two values are authored macro positions.
   # For Fireball-MacroNode2 this is independently corroborated by the LCC
   # formula. IcePins deliberately retains LCC (trailing layout differs).
   for f in fs:
    center=f[1];points.append([None if weights[k] is None else [sum(weights[k][i]*(f[i][axis]-center[axis]) for i in range(4)) for axis in range(3)] for k in PARTS])
   tracks.append(dict(move=p['move'],clip=clip,points=points));bindings+=len(keys)
  out[sub]=tracks
 report=dict(rig_sha256=sha(rig),models=model_hashes,clips=hashes,subtypes=len(out),stages=sum(map(len,out.values())),frame_samples=sum(len(t['points']) for ts in out.values() for t in ts),authored_anchor_bindings=bindings,parts=PARTS,projection='LCC source nodes relative to Magic-Node2_1; projected onto existing shot center, not native 3D world alignment')
 return out,report
if __name__=='__main__':
 d,r=build()
 for p,v in [('assets/data/magic_nodes_preview33.json',d),('analysis/magic_controller_preview33_report.json',r)]: (R/p).write_text(json.dumps(v,indent=2,sort_keys=True)+'\n')
 print(r)
