#!/usr/bin/env python3
"""Independent numerical reference for the Rust PBD solver (numpy, numba).
Does not execute Rust, test the Bevy integration or claim Android correctness."""
import json, math
from pathlib import Path
import numpy as np
from numba import njit
R=Path(__file__).resolve().parents[1]; D=json.loads((R/'assets/equipment/ragdoll.json').read_text()); N=67; SUB=2; RATE=2; INNER=SUB*RATE; WALL=420.; COM=D["com"]
inv=np.zeros(N); W=np.zeros((N,N));mass=np.array([n['mass'] for n in D['nodes']]);
for i,n in enumerate(D['nodes']):
 if n['kind']=='Node':
  W[i,i]=1
  if not n['fixed'] and n['mass']>0:inv[i]=1/n['mass']
 elif n['kind']=='MacroNode':W[i,n['children']]=n['weights']
 else:W[i,n['children']]=mass[n['children']]/mass[n['children']].sum()
cons=[]; targets=[]; contacts=[]; radii=[]
for e in D['edges']:
 cons.append(W[e['b']]-W[e['a']]);targets.append([e['length'],e['length'],e['length'],1.])
for m in D['muscles']:
 cons.append(W[m['b']]-W[m['a']]);targets.append([m['length'],m['minimum'],m['maximum'],min(1,max(0,m['tension']))])
for i,n in enumerate(D['nodes']):
 if n['collisible'] and inv[i]>0:contacts.append(W[i]);radii.append(0.)
for c in D['colliders']:
 a,b=c['a'],c['b'];m1,m2=c['margin1'],c['margin2'];contacts.extend([W[a]*(1-m1)+W[b]*m1,W[b]*(1-m2)+W[a]*m2]);radii.extend([c['radius']]*2)
cons=np.array(cons);targets=np.array(targets);contacts=np.array(contacts);radii=np.array(radii)
def sparse(a):
 idxs=np.full(a.shape,-1,dtype=np.int64); vals=np.zeros_like(a);sizes=np.zeros(len(a),dtype=np.int64)
 for i,w in enumerate(a):
  ids=np.flatnonzero(abs(w)>1e-7);sizes[i]=len(ids);idxs[i,:len(ids)]=ids;vals[i,:len(ids)]=w[ids]
 return idxs,vals,sizes
ci,cv,cs=sparse(cons);bi,bv,bs=sparse(contacts);wi,wv,ws=sparse(W)
@njit
def get(p,idx,w,n):
 v=np.zeros(3)
 for j in range(n):v+=p[idx[j]]*w[j]
 return v
@njit
def project(p,idx,w,n,delta):
 den=0.
 for j in range(n):den+=inv[idx[j]]*w[j]*w[j]
 if den<=1e-9:return
 for j in range(n):p[idx[j]]+=delta*(inv[idx[j]]*w[j]/den)
@njit
def limit(v,maximum):
 l=np.linalg.norm(v);return v*(maximum/l) if l>maximum else v
@njit
def derived(p):
 for i in range(N):
  if inv[i]==0:p[i]=get(p,wi[i],wv[i],ws[i])
@njit
def simulate(start,old,has_old,point,imp,tip_dir,nframes,gravity,friction):
 p=start.copy();prev=p.copy();com=p[COM].copy();scale=.35/(60*INNER)
 initial=np.empty(len(ci))
 for k in range(len(ci)):initial[k]=np.linalg.norm(get(p,ci[k],cv[k],cs[k]))
 for i in range(N):
  if inv[i]<=0:continue
  inherited=limit((p[i]-old[i])/SUB,12.) if has_old else np.zeros(3)
  local=1/(1+(np.linalg.norm(p[i,:2]-point)/45.)**2);fac=min(2.5,.45+local*min(2.5,max(.5,2/math.sqrt(max(.1,mass[i])))))
  tip=tip_dir*min(1.5,max(-1.5,(p[i,1]-com[1])/100.))*.45
  v=limit(inherited+imp*(scale*fac)+np.array([tip,0.,0.]),12.);prev[i]=p[i]-v
 traj=np.empty((nframes+1,N,3));traj[0]=p;phase=0;lying=0;quiet=0;sleeping=False;ground_frame=-1;lying_frame=-1;ready_frame=-1;settled_frame=-1
 for age in range(1,nframes+1):
  c0=p[COM].copy()
  if not sleeping:
   for sub in range(SUB):
    u=min(1.,(age-1+(sub+1)/SUB)/6);w=u*u*u*(10+u*(-15+6*u))
    for i in range(N):
     if inv[i]<=0:continue
     cur=p[i].copy();v=limit(cur-prev[i],12.)*.998;p[i]+=v+np.array([0.,-gravity/(INNER*INNER),0.]);prev[i]=cur
    floor=np.zeros(N,dtype=np.bool_);walls=np.zeros(N,dtype=np.bool_)
    for pas in range(2):
     for ix in range(len(ci)):
      k=ix if pas==0 else len(ci)-1-ix
      delta=get(p,ci[k],cv[k],cs[k]);l=np.linalg.norm(delta);tar,lo,hi,st=targets[k]
      if l<1e-6:continue
      tar=initial[k]+(tar-initial[k])*w;lo=initial[k]+(lo-initial[k])*w;hi=initial[k]+(hi-initial[k])*w
      if l<lo:goal=lo
      elif l>hi:goal=hi
      elif st>0:goal=l+(tar-l)*st
      else:continue
      if abs(goal-l)>1e-5:project(p,ci[k],cv[k],cs[k],delta*((goal-l)/l))
     for k in range(len(bi)):
      q=get(p,bi[k],bv[k],bs[k]);r=radii[k];dy=max(0.,r-q[1]);dx=min(WALL-r,max(-WALL+r,q[0]))-q[0]
      if dy>0 or dx!=0:project(p,bi[k],bv[k],bs[k],np.array([dx,dy,0.]))
      for j in range(bs[k]):
       if bv[k,j]<=0:continue
       if q[1]<=r+.05:floor[bi[k,j]]=True
       if dx!=0:walls[bi[k,j]]=True
    for i in range(N):
     if inv[i]<=0:continue
     v=limit(p[i]-prev[i],12.)
     if floor[i]:v[0]*=friction;v[2]*=friction;v[1]=max(v[1],0.)*.1
     if walls[i]:v[0]=0.
     prev[i]=p[i]-v
    derived(p)
  dc=(p[COM]-c0)*RATE;y=p[COM,1]
  if phase==0 and (y<=45 or age>=120*RATE):phase=1;ground_frame=age
  if phase==1 and abs(dc[1])<=1 and (y<=30 or age>=240*RATE):phase=2;lying_frame=age
  if phase==2:
   lying+=1;speed=0.
   for i in range(N):
    if inv[i]>0:speed=max(speed,np.linalg.norm(p[i]-prev[i])*INNER)
   if speed<.35:quiet+=1
   else:quiet=0
   if quiet>=20*RATE:sleeping=True;prev=p.copy()
   if ready_frame<0 and lying>=12*RATE and (abs(dc[0])<=3 or age>=180*RATE):ready_frame=age
   if settled_frame<0 and lying>=12*RATE and (sleeping or np.linalg.norm(dc)<.5):settled_frame=age
  traj[age]=p
 return traj,ground_frame,lying_frame,ready_frame,settled_frame,sleeping

def weight(u):return u*u*u*(10+u*(-15+6*u))
def check_transition(name,traj,ready,depth):
 i=ready if ready>=0 else len(traj)-1;start=traj[i].copy();vel=(start-traj[max(0,i-1)])*120.
 # Reference uses prior outer-step velocity, Rust uses internal velocity.
 rows=[]
 for clip,r in D['recovery'].items():
  frames=np.array(r['frames']);off=D['depth'][clip]['offset']//4;z=depth[off:off+len(frames)*N].reshape(-1,N).astype(float);z-=z[:,18:19].copy()
  facing=1. if start[18,0]-start[1,0]>=0 else -1.;anchor=1 if clip=='standup_back' else 18;first=r['first_tick'];root0=start[18,0];root_target=np.clip(start[anchor,0]-frames[first//2,anchor,0]*facing,-WALL,WALL)
  prev=start.copy();max_jump=0.;worst=None;max_body=0.;max_correction=0.
  k=first//2;xy=frames[k];zz=z[k];target=np.column_stack((root_target+xy[:,0]*facing,xy[:,1],zz));offset=start[anchor,2]-target[anchor,2];target[:,2]+=offset
  xy2=frames[k]*.75+frames[k+1]*.25;zz2=z[k]*.75+z[k+1]*.25;root=(r['root_x'][k+1]-r['root_x'][k])*.25*facing;following=np.column_stack((np.clip(root_target+root,-WALL,WALL)+xy2[:,0]*facing,xy2[:,1],zz2+offset));end_velocity=(following-target)*120
  end_velocity*=np.minimum(1,2880/np.maximum(np.linalg.norm(end_velocity,axis=1),1e-10))[:,None];vel*=np.minimum(1,2880/np.maximum(np.linalg.norm(vel,axis=1),1e-10))[:,None]
  n=int(np.clip(np.ceil(1.875*np.linalg.norm(start-target,axis=1).max()/12),24,59));duration=(n+1)&~1
  for tick in range(duration+1):
   u=tick/duration;w=weight(u);a=np.clip(tick/4,0,1);b=np.clip((tick-duration+4)/4,0,1)
   p=start*(1-w)+target*w+vel*(4/120*a*(1-a)**2)+end_velocity*(4/120*b*b*(b-1));env=4*w*(1-w)
   raw=p.copy()
   if env>1e-6:
    for _ in range(2):
     for j in range(123):
      delta=cons[j]@p;length=np.linalg.norm(delta)
      if length<1e-5:continue
      goal=np.linalg.norm(cons[j]@start)*(1-w)+np.linalg.norm(cons[j]@target)*w
      project(p,ci[j],cv[j],cs[j],delta*((goal-length)/length)*env*.5)
     for j in range(len(contacts)):
      q=contacts[j]@p;a=contacts[j]@start;b=contacts[j]@target;rad=radii[j];floor=min(a[1]-rad,0)*(1-w)+min(b[1]-rad,0)*w+rad;wall=WALL-rad;lo=min(-wall,a[0])*(1-w)+min(-wall,b[0])*w;hi=max(wall,a[0])*(1-w)+max(wall,b[0])*w
      project(p,bi[j],bv[j],bs[j],np.array([np.clip(q[0],lo,hi)-q[0],max(0,floor-q[1]),0.])*env)
    resolved=p.copy();derived(resolved);p[54:]=p[54:]*(1-env)+resolved[54:]*env
    correction=p-raw;correction*=np.minimum(1,8*env/np.maximum(np.linalg.norm(correction,axis=1),1e-10))[:,None];p=raw+correction
   assert np.isfinite(p).all()
   if tick==0:assert np.array_equal(p,start)
   if tick==duration:assert np.array_equal(p,target)
   delta=np.linalg.norm(p-prev,axis=1);max_body=max(max_body,float(delta[:19].max()));max_correction=max(max_correction,float(np.max(np.linalg.norm(p-raw,axis=1))));
   if delta.max()>max_jump:max_jump=float(delta.max());worst=(tick,D['nodes'][int(delta.argmax())]['name'],round(float(np.linalg.norm(raw[int(delta.argmax())]-prev[int(delta.argmax())])),2))
   prev=p.copy()
  rows.append(dict(clip=clip,duration_ticks=duration,endpoint_error=float(np.max(abs(p-target))),max_step_displacement=round(max_jump,3),max_body_step=round(max_body,3),worst=worst,max_correction=round(max_correction,3)))
 return dict(case=name,clips=rows)

def main():
 db=json.loads((R/'assets/fight/clips.json').read_text())['clips'];depth=np.fromfile(R/'assets/equipment/ragdoll_depth.bin',dtype='<f4');
 def pose(clip,frame,x,facing):
  xy=np.array(db[clip]['frames'][frame]['points'][:67]);o=D['depth'][clip]['offset']//4+frame*67;z=depth[o:o+67].astype(float);z-=z[18];return np.column_stack((x+xy[:,0]*facing,xy[:,1],z))
 results=[]; transitions=[]
 cases=[('center','stance_idle',0,0.,1.,[525.,150.,200.],1.),('right_wall','stance_idle',0,350.,1.,[525.,150.,200.],1.),('left_wall','stance_idle',0,-350.,-1.,[525.,150.,200.],-1.),('airborne','jump',12,0.,1.,[175.,-525.,0.],1.),('poison_ko','stance_idle',0,0.,1.,[0.,0.,0.],-1.),('heavy_down','stance_idle',0,0.,1.,[1250.,-2000.,690.],1.)]
 for name,clip,k,x,face,iv,direction in cases:
  p=pose(clip,k,x,face);old=p+(pose(clip,max(0,k-1),x,face)-p)*0.25;imp=np.array(iv)*np.array([face,1.,1.]);point=np.array([x,170.]);traj,gr,ly,ready,settled,sleep=simulate(p,old,k>0,point,imp,direction,720,D['params']['gravity'],(1-D['params']['friction'])**(1/INNER));last=traj[-1];caps=contacts@last;lengths=np.linalg.norm(cons[:123]@last,axis=1);err=float(np.max(abs(lengths-targets[:123,0])));floor=float(np.max(np.maximum(0,radii-caps[:,1])));wall=float(np.max(np.maximum(0,abs(caps[:,0])+radii-WALL)))
  row=dict(case=name,ground_tick=int(gr),lying_tick=int(ly),ready_tick=int(ready if ready>=0 else 720),settled_tick=int(settled),sleeping=bool(sleep),com_y=round(float(last[COM,1]),3),max_edge_error=round(err,3),max_floor_penetration=round(floor,3),max_wall_penetration=round(wall,3),finite=bool(np.isfinite(traj).all()));results.append(row);print(row,flush=True)
  transitions.append(check_transition(name,traj,ready,depth));
  assert row['finite'] and row['com_y']<65 and err<8 and floor<3 and wall<3 and gr>=0 and ly>=0,row
 (R/'analysis/ragdoll_120_reference_results.json').write_text(json.dumps({'method':'independent float64 NumPy/Numba reference, not Rust execution','outer_hz':120,'inner_hz':240,'steps_per_case':720,'cases':results,'transitions':transitions},indent=2))
if __name__=='__main__':main()
