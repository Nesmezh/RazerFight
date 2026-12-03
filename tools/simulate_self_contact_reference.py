#!/usr/bin/env python3
"""Full body fall reference with the new self contact projection; independent of Rust."""
import inspect,json,math
import numpy as np
from numba import njit
import simulate_ragdoll_120_reference as previous
from simulate_flex_reference import SH,closest,unit,cap
from simulate_ragdoll_120_reference import R,D,N,SUB,RATE,INNER,WALL,COM,inv,W,mass,ci,cv,cs,bi,bv,bs,wi,wv,ws,contacts,cons,radii,targets,get,project,limit,derived
pairs=[]
for i,a in enumerate(SH):
 for j,b in enumerate(SH[i+1:],i+1):
  aa=set(a[:2]);bb=set(b[:2]);torso={1,27,28,10,11,43};shoulder={2,3}
  if aa&bb or (aa&torso and bb&shoulder) or (bb&torso and aa&shoulder):continue
  pairs.append((i,j))
PAIRS=np.array(pairs,dtype=np.int64)
@njit
def pair_limits(p):
 limits=np.empty(len(PAIRS))
 for k in range(len(PAIRS)):
  a,b,r=cap(p,PAIRS[k,0]);c,d,s=cap(p,PAIRS[k,1]);t,u=closest(a,b,c,d);limits[k]=min(r+s-.5,np.linalg.norm(a+(b-a)*t-c-(d-c)*u))
 return limits
@njit
def self_contact(p,old,limits,release):
 for k in range(len(PAIRS)):
  i,j=PAIRS[k];a,b,r=cap(p,i);c,d,s=cap(p,j);maximum=r+s-.5
  if np.any(np.minimum(a,b)-maximum>np.maximum(c,d)) or np.any(np.minimum(c,d)-maximum>np.maximum(a,b)):limits[k]=maximum;continue
  t,u=closest(a,b,c,d);delta=a+(b-a)*t-c-(d-c)*u;l=np.linalg.norm(delta);limits[k]=max(limits[k],min(l,maximum));depth=limits[k]-l
  if depth<=.05:continue
  aa,ab,m1,m2,_=SH[i];ba,bb,m3,m4,_=SH[j];ta=m1+(1-m1-m2)*t;tb=m3+(1-m3-m4)*u;ids=np.array([int(aa),int(ab),int(ba),int(bb)]);ww=np.array([1-ta,ta,-(1-tb),-tb]);den=0.
  for z in range(4):den+=inv[ids[z]]*ww[z]**2
  if den<=1e-8:continue
  prev=old[ids[0]]*(1-ta)+old[ids[1]]*ta-old[ids[2]]*(1-tb)-old[ids[3]]*tb;fix=unit(delta,prev,b-a)*(min(depth,2.)*release*.8/den)
  for z in range(4):p[ids[z]]+=fix*(inv[ids[z]]*ww[z])
# Preserve the previous independently written integration; insert the same new constraint phase.
src=inspect.getsource(previous.simulate.py_func).replace('def simulate(', 'def simulate_contact(').replace('initial=np.empty(len(ci))','initial=np.empty(len(ci));limits=pair_limits(p)').replace('     for k in range(len(bi)):', '     self_contact(p,prev,limits,w)\n     for k in range(len(bi)):')
exec(compile(src,'<reference with self contact>','exec'),globals())
def main():
 db=json.loads((R/'assets/fight/clips.json').read_text())['clips'];depth=np.fromfile(R/'assets/equipment/ragdoll_depth.bin',dtype='<f4');results=[]
 def pose(clip,frame,x,facing):
  xy=np.array(db[clip]['frames'][frame]['points'][:67]);o=D['depth'][clip]['offset']//4+frame*67;z=depth[o:o+67].astype(float);z-=z[18];return np.column_stack((x+xy[:,0]*facing,xy[:,1],z))
 cases=[('center','stance_idle',0,0.,1.,[525.,150.,200.],1.),('right_wall','stance_idle',0,350.,1.,[525.,150.,200.],1.),('left_wall','stance_idle',0,-350.,-1.,[525.,150.,200.],-1.),('airborne','jump',12,0.,1.,[175.,-525.,0.],1.),('poison_ko','stance_idle',0,0.,1.,[0.,0.,0.],-1.),('heavy_down','stance_idle',0,0.,1.,[1250.,-2000.,690.],1.)]
 for name,clip,k,x,face,iv,direction in cases:
  p=pose(clip,k,x,face);old=p+(pose(clip,max(0,k-1),x,face)-p)*.25;imp=np.array(iv)*np.array([face,1.,1.]);traj,gr,ly,ready,settled,sleep=simulate_contact(p,old,k>0,np.array([x,170.]),imp,direction,720,D['params']['gravity'],(1-D['params']['friction'])**(1/INNER));last=traj[-1];caps=contacts@last;lengths=np.linalg.norm(cons[:123]@last,axis=1);err=float(np.max(abs(lengths-targets[:123,0])));floor=float(np.max(np.maximum(0,radii-caps[:,1])));wall=float(np.max(np.maximum(0,abs(caps[:,0])+radii-WALL)))
  row=dict(case=name,lying_tick=int(ly),ready_tick=int(ready),com_y=round(float(last[COM,1]),3),max_edge_error=round(err,3),max_floor_penetration=round(floor,3),max_wall_penetration=round(wall,3),finite=bool(np.isfinite(traj).all()));results.append(row);print(row,flush=True)
  assert row['finite'] and row['com_y']<65 and err<8 and floor<3 and wall<3 and ly>=0,row
 (R/'analysis/self_contact_reference_results.json').write_text(json.dumps({'method':'Independent float64 NumPy/Numba reference, not Rust or Android execution; recovery integration not tested','body_pairs':len(PAIRS),'steps_per_case':720,'cases':results},indent=2))
if __name__=='__main__':main()
