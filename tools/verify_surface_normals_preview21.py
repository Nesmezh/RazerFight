#!/usr/bin/env python3
"""Reference numerical checks for the render-only 3D surface reconstruction.
Does not execute the Rust, Bevy or GPU code."""
import json, math, hashlib, struct, zipfile
from pathlib import Path
import numpy as np
import xml.etree.ElementTree as ET
R=Path(__file__).resolve().parents[1]
D=R/'assets/equipment'
load=lambda p:json.loads(p.read_text())
g=load(D/'geometry.json'); depth=load(D/'ragdoll.json')['depth']; raw=(D/'ragdoll_depth.bin').read_bytes()
assert len(g)==596 and len(depth)==400
# Source rest pose uses the same canonical 67 nodes and original figure bindings.
root=ET.parse(R/'source_data/equipment/mdl_skeleton.xml').getroot()
rest=np.array([[float(n.get(k,'0')) for k in 'XYZ'] for n in root.find('Nodes')],dtype=np.float64)
assert rest.shape==(67,3) and np.isfinite(rest).all()
rest[:,0]-=rest[18,0];rest[:,2]-=rest[18,2]
# Validate the actual binary depth track bounds and finite source data.
depth_frames=0
for k,v in depth.items():
 off=v['offset'];size=v['frames']*67*4;assert 0<=off<=off+size<=len(raw)
 xyz=np.frombuffer(raw[off:off+size],dtype='<f4');assert np.isfinite(xyz).all();depth_frames+=v['frames']
# Compute the reference face normals for every source-derived figure in rest pose.
# Runtime uses the interpolated 3D pose and dynamic cloth/chain nodes instead.
triangles=capsules=nonplanar=degenerate=0
for name,m in g.items():
 p=np.array([sum((rest[j]*w for j,w in weights),np.zeros(3)) for weights in m['vertices']]);assert np.isfinite(p).all()
 t=np.array(m['triangles'],dtype=np.int64).reshape(-1,3);triangles+=len(t)
 if len(t):
  a,b,c=np.moveaxis(p[t],1,0);area=np.cross(b-a,c-a);length=np.linalg.norm(area,axis=1);valid=length>1e-5;degenerate+=int((~valid).sum());n=area[valid]/length[valid,None];assert np.isfinite(n).all() and np.allclose(np.linalg.norm(n,axis=1),1)
  nonplanar+=int((np.linalg.norm(n[:,:2],axis=1)>0.01).sum())
 for a,b,m1,m2,r0,r1 in m['capsules']:
  assert all(math.isfinite(v) for v in (m1,m2,r0,r1)) and r0>=0 and r1>=0;capsules+=1
assert nonplanar>100000 and triangles==227819 and capsules==16293
# Reference capsule ring positions, analytic normals and mirror invariance.
cases=0
for q in (np.zeros(3),np.array([0.,0.,5.]),np.array([3.,4.,5.]),np.array([-2.,1.,-5.])):
 for r0,r1 in ((1.,1.),(2.,1.),(0.,2.),(2.,0.)):
  length=np.linalg.norm(q);axis=q/length if length>1e-5 else np.array([0.,1.,0.]);ref=np.array([0.,0.,1.]) if abs(axis[2])<.9 else np.array([1.,0.,0.]);u=np.cross(axis,ref);u/=np.linalg.norm(u);v=np.cross(axis,u)
  for i in range(12):
   radial=u*math.cos(i*math.tau/12)+v*math.sin(i*math.tau/12)
   for latitude in np.linspace(-math.pi/2,math.pi/2,7):
    n=radial*math.cos(latitude)+axis*math.sin(latitude);assert abs(np.linalg.norm(n)-1)<1e-9
    for p,r in ((np.zeros(3),r0),(q,r1)):
     x=p+n*r;assert np.isfinite(x).all() and abs(np.linalg.norm(x-p)-r)<1e-9;cases+=1
   if length>1e-5:
    n=radial-axis*((r1-r0)/length);n/=np.linalg.norm(n);assert abs(np.dot(n,q+radial*(r1-r0)))<1e-9;cases+=1
# The source shader still sees the uncompressed normal; render depth fits within the layer.
for span in (0.,.1,1.,10.,100.,1e5):
 z=np.linspace(-span,span,100);compressed=z/max(span,1.)*.08
 assert (np.abs(compressed)<=.0800001).all() and (np.diff(compressed)>=0).all()
render=(R/'src/rendering.rs').read_text();eq=(R/'src/equipment.rs').read_text();surf=(R/'src/surface_normals.rs').read_text()
assert 'key.depth!=depth' in render and 'key.staged!=staged' in render and 'Mesh::ATTRIBUTE_NORMAL,n' in render
assert 'actor_surface(a,&pose,&frame,x,alpha,false)' in render and 'crate::physics::presented' in render
assert 'if !staged&&depth' in render and 'g.append_surface(pose' in render and 'g.append_flex(frame' in render
assert 's.vertex(i,alpha)' in eq and 'out.triangles(&v,&self.triangles)' in eq and 'a.lerp(b,m1)' in eq
assert 'p[2]=p[2]/span*0.08' in surf and 'area=(q-p).cross(r-p)' in surf
assert 'python tools/verify_surface_normals_preview21.py' in (R/'.github/workflows/build.yml').read_text()
print(f'OK: {len(g)} source-derived geometry records, {triangles} triangles ({nonplanar} nonplanar in rest pose, {degenerate} degenerate), {capsules} capsules; {len(depth)} depth tracks / {depth_frames} frames; {cases} capsule numerical cases. Rust and GPU NOT executed.')
