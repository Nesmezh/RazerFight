#!/usr/bin/env python3
"""Import the original 3D skeleton, animation depth, Physical* rules and recovery clips."""
import argparse, hashlib, json, math, struct, xml.etree.ElementTree as ET, zipfile
from pathlib import Path
R=Path(__file__).resolve().parents[1]; S=R/'source_data'; D=R/'assets/equipment'
RAW=S/'ragdoll'; RAW.mkdir(exist_ok=True)
def sha(b): return hashlib.sha256(b).hexdigest()
def readj(p): return json.loads(p.read_text())
def num(e,k,default=0): return float(e.get(k,default))
def writej(path,obj): path.write_text(json.dumps(obj,ensure_ascii=False,separators=(',',':'),allow_nan=False))
REC={'standup':'Standup','standup_back':'StandupBack'}
def extract(apk):
 from serial import objects
 from import_apk import text
 from decode_models import decode,from_apk
 rep=readj(R/'analysis/apk_report.json'); by={x['name']:x for x in rep['text_assets'] if x['name'] in REC}
 assert set(by)==set(REC)
 with zipfile.ZipFile(apk) as z:
  for n,o in by.items():
   matches=[text(b)[1] for pid,cl,b in objects(z.read(o['source'])) if cl==49 and pid==o['path_id'] and text(b)[0]==n]
   assert len(matches)==1 and len(matches[0])==o['bytes']; (RAW/f'{n}.bytes').write_bytes(matches[0])
  # Independently verify the standard skeleton against original encrypted TextAsset.
  skp=readj(R/'analysis/equipment_report.json')['provenance']['model:mdl_skeleton']; src,_,pid=skp['source'].partition('::')
  sk=[text(b)[1] for path_id,cl,b in objects(z.read(src)) if cl==49 and path_id==int(pid) and text(b)[0]=='mdl_skeleton']; assert len(sk)==1
  assert sha(sk[0])==skp['encoded_sha256']; assert decode(sk[0],from_apk(z))==(S/'equipment/mdl_skeleton.xml').read_bytes()

def read_frames(b):
 n,=struct.unpack_from('<I',b); off=4; frames=[]
 for _ in range(n):
  flag,c=struct.unpack_from('<BI',b,off);off+=5; assert flag in range(6) and 67<=c<=256
  pts=list(struct.iter_unpack('<fff',b[off:off+c*12]));off+=c*12
  assert len(pts)==c and all(math.isfinite(x) for p in pts for x in p)
  frames.append(pts)
 assert off==len(b) or (off+1==len(b) and b[off:]==b'\1');return frames

def build():
 skpath=S/'equipment/mdl_skeleton.xml'; sk=ET.parse(skpath).getroot(); ns=list(sk.find('Nodes')); ids={n.tag:i for i,n in enumerate(ns)}
 assert len(ns)==67 and ids['NPivot']==18 and ids['NNeck']==1
 nodes=[]
 for n in ns:
  kind=n.get('Type'); kids=[ids[n.get(f'ChildNode{i}')] for i in range(1,int(n.get('NodesCount','0'))+1)]
  nodes.append(dict(name=n.tag,kind=kind,mass=num(n,'Mass'),fixed=n.get('Fixed')=='1',collisible=n.get('Collisible')=='1',children=kids,weights=[num(n,f'LCC{i}') for i in range(1,len(kids)+1)] if kind=='MacroNode' else []))
 edges=[]; colliders=[]; muscles=[]
 for e in sk.find('Edges'):
  a,b=ids[e.get('End1')],ids[e.get('End2')];length=num(e,'Length')
  if e.get('Type')=='Muscle': muscles.append(dict(name=e.tag,a=a,b=b,length=length,tension=num(e,'Tension'),minimum=num(e,'MinLength'),maximum=num(e,'MaxLength')));continue
  edges.append(dict(name=e.tag,a=a,b=b,length=length,signed=e.get('WithSign')=='1'))
  if e.get('Collisible')=='1' and num(e,'Radius')>0:colliders.append(dict(a=a,b=b,radius=num(e,'Radius'),margin1=num(e,'Margin1'),margin2=num(e,'Margin2')))
 assert len(edges)==123 and len(muscles)==70 and len(colliders)==13
 movespath=S/'config/animations/moves.xml'; moves=ET.parse(movespath).getroot().find('Moves'); states={m.get('Name'):m for m in moves}
 def value(m,tag,key,match=None):
  x=next(e for e in states[m].iter(tag) if match is None or match(e));return float(x.attrib[key])
 def intervals(m):return [(max(0,int(i.get('Start','1'))-1),int(i.get('End','99999'))-1) for i in m.findall('./Intervals/Interval') if i.get('Name')=='Unstable']
 unstable={}
 for m in moves:
  clip=Path(m.get('FileName','')).stem.lower();iv=intervals(m)
  if clip and iv and m.get('Name'): unstable.setdefault(m.get('Name')+'|'+clip,[]).extend(iv)
 # Thresholds are literal original XML; solver integration and extra substeps are reconstructed.
 rules=dict(ground_y=value('PhysicalGroundHit','Distance','Max'),ground_timeout=int(value('PhysicalGroundHit','PhysicsFrameNumber','Min')),lying_y=value('PhysicalLying','Distance','Max',lambda e:e.get('Min') is None),lying_timeout=int(value('PhysicalLying','PhysicsFrameNumber','Min')),lying_delta=value('PhysicalLying','Distance','Max',lambda e:e.get('Min') is not None),recovery_dx=value('Standup','Distance','Max',lambda e:e.get('Min')=='-3'),recovery_timeout=int(value('Standup','PhysicsFrameNumber','Min')))
 cfg=readj(D/'physics.json')['params']; tracks=readj(R/'analysis/physics_report.json')['provenance']; catalog={}; depth=bytearray(); recovery={}; source_hashes={}
 for name,info in sorted({**tracks,**{n:{'source':f'source_data/ragdoll/{n}.bytes'} for n in REC}}.items()):
  p=R/info['source']; b=p.read_bytes(); digest=sha(b);assert info.get('sha256',digest)==digest
  fs=read_frames(b); catalog[name]={'offset':len(depth),'frames':len(fs)};source_hashes[name]={'source':info['source'],'sha256':digest}
  for pts in fs:
   # Keep original Z (not inferred from projected X/Y); exactly 67 standard-rig points.
   depth.extend(struct.pack('<67f',*(p[2] for p in pts[:67])))
  if name in REC:
   m=states[REC[name]]; rec=next(i for i in m.findall('./Intervals/Interval') if i.get('Name')=='Recovery'); recovery[name]=dict(name=REC[name],first_tick=(int(m.get('FirstFrame'))-1)*2,invulnerable_until=int(rec.get('End'))*2,root_x=[pts[18][0] for pts in fs],frames=[[[p[0]-pts[18][0],p[1]] for p in pts] for pts in fs])
 out=dict(nodes=nodes,edges=edges,muscles=muscles,colliders=colliders,pivot=18,neck=1,com=ids['COM'],params=cfg,rules=rules,unstable=unstable,depth=catalog,recovery=recovery)
 writej(D/'ragdoll.json',out); (D/'ragdoll_depth.bin').write_bytes(depth)
 report=dict(skeleton_sha256=sha(skpath.read_bytes()),moves_sha256=sha(movespath.read_bytes()),nodes=len(nodes),dynamic_nodes=sum(n['kind']=='Node' and not n['fixed'] for n in nodes),macro_nodes=sum(n['kind']=='MacroNode' for n in nodes),edges=len(edges),muscles=len(muscles),colliders=len(colliders),depth_tracks=len(catalog),depth_frames=sum(v['frames'] for v in catalog.values()),unstable_definitions=len(unstable),rules=rules,source_hashes=source_hashes,depth_sha256=sha(depth),data_sha256=sha((D/'ragdoll.json').read_bytes()))
 writej(R/'analysis/ragdoll_report.json',report); print('Ragdoll:',{k:v for k,v in report.items() if isinstance(v,int)},rules)
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('--apk',type=Path);a=p.parse_args()
 if a.apk:extract(a.apk)
 build()
