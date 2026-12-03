#!/usr/bin/env python3
"""Independent numerical tests of the new PBD constraints, not Rust/Android execution."""
import json, math
import numpy as np
from numba import njit
from simulate_ragdoll_120_reference import R,D,N,inv,contacts,radii,cons,targets,simulate,sparse
from build_ragdoll import read_frames
SH=np.array([[c['a'],c['b'],c['margin1'],c['margin2'],c['radius']] for c in D['colliders']]+[[a,b,.1,.1,r] for a,b,r in [(2,4,5),(4,6,4),(6,8,3),(3,5,5),(5,7,4),(7,9,3)]])
@njit
def closest(a,b,c,d):
 u=b-a;v=d-c;r=a-c;aa=u@u;ee=v@v;f=v@r
 if aa<1e-8 and ee<1e-8:return 0.,0.
 if aa<1e-8:return 0.,min(1.,max(0.,f/ee))
 cc=u@r
 if ee<1e-8:return min(1.,max(0.,-cc/aa)),0.
 bb=u@v;den=aa*ee-bb*bb;s=min(1.,max(0.,(bb*f-cc*ee)/den)) if den>1e-8*aa*ee else 0.;t=(bb*s+f)/ee
 if t<0:t=0.;s=min(1.,max(0.,-cc/aa))
 elif t>1:t=1.;s=min(1.,max(0.,(bb-cc)/aa))
 return s,t
@njit
def cap(p,k):
 a,b,m1,m2,r=SH[k];x=p[int(a)];y=p[int(b)];return x+(y-x)*m1,y+(x-y)*m2,r
@njit
def on(p,a,b):
 d=b-a;den=d@d;return a+d*(min(1.,max(0.,((p-a)@d)/den)) if den>1e-8 else 0.)
@njit
def unit(d,old,axis):
 l=np.linalg.norm(d)
 if l>1e-5:return d/l
 l=np.linalg.norm(old)
 if l>1e-5:return old/l
 q=np.array([axis[1],-axis[0],0.]);l=np.linalg.norm(q);return q/l if l>1e-5 else np.array([1.,0.,0.])
@njit
def limit(v,m):
 l=np.linalg.norm(v);return v*(m/l) if l>m else v
@njit
def weighted(p,ix,w,n):
 out=np.zeros(3)
 for j in range(n):out+=p[ix[j]]*w[j]
 return out
@njit
def flex_test(poses,seed,ix,w,counts,lens,mass,atten,coll):
 n=len(mass);p=np.zeros((N+n,3));p[:N]=poses[0];p[N:]=seed@poses[0];old=p.copy();iv=np.zeros(N+n);iv[N:]=1/np.maximum(mass,1e-6);initial=np.zeros(len(counts));den=np.zeros(len(counts));limits=np.zeros((n,len(SH)))
 for k in range(len(counts)):
  initial[k]=np.linalg.norm(weighted(p,ix[k],w[k],counts[k]))
  for j in range(counts[k]):den[k]+=iv[ix[k,j]]*w[k,j]**2
 for j in range(n):
  for k in range(len(SH)):
   a,b,r=cap(p,k);limits[j,k]=min(r+(1.5 if coll[j] else .75),max(0.,np.linalg.norm(p[N+j]-on(p[N+j],a,b))-.25))
 maxstep=0.;maxextent=0.;err=0.
 for age in range(1,len(poses)):
  start=p[:N].copy();last=p.copy()
  for sub in range(2):
   t=(sub+1)/2;u=min(1.,(age-1+t)/12);release=u*u*u*(10+u*(-15+6*u));p[:N]=start*(1-t)+poses[age]*t
   for j in range(n):
    i=N+j;cur=p[i].copy();p[i]+=limit(cur-old[i],12.)*(1-min(.95,max(0.,atten[j])))**.25+np.array([0.,-.025,0.]);old[i]=cur
   for pas in range(3):
    for i in range(len(counts)):
     k=i if pas%2==0 else len(counts)-1-i;d=weighted(p,ix[k],w[k],counts[k]);l=np.linalg.norm(d)
     if l<1e-6 or den[k]<1e-9:continue
     target,lo,hi,st,mu=lens[k];a=initial[k];target=a+(target-a)*release;lo=a+(lo-a)*release;hi=a+(hi-a)*release
     goal=lo if l<lo else hi if l>hi else l+(target-l)*min(1.,max(0.,st)) if mu else target;fix=d*((goal-l)/l)
     for j in range(counts[k]):
      i=ix[k,j]
      if i>=N:p[i]+=limit(fix*(iv[i]*w[k,j]/den[k]),12.)
    for j in range(n):
     i=N+j;q=p[i].copy()
     for k in range(len(SH)):
      a,b,r=cap(p,k);maximum=r+(1.5 if coll[j] else .75)
      if np.any(q<np.minimum(a,b)-maximum) or np.any(q>np.maximum(a,b)+maximum):limits[j,k]=maximum;continue
      d=q-on(q,a,b);l=np.linalg.norm(d);limits[j,k]=max(limits[j,k],min(l,maximum))
      if l<limits[j,k]:q+=unit(d,old[i]-on(old[i],a,b),b-a)*(min(4.,limits[j,k]-l)*release)
     q[1]=max(.75,q[1]);q[0]=min(419.25,max(-419.25,q[0]));p[i]=q
   for i in range(N,N+n):
    v=limit(p[i]-old[i],12.)
    if p[i,1]<=.76:v[0]*=.9;v[2]*=.9;v[1]=max(0.,v[1])
    if abs(p[i,0])>=419.24:v[0]=0.
    old[i]=p[i]-v
  if not np.isfinite(p).all():return False,0.,0.,0.
  for i in range(N,N+n):maxstep=max(maxstep,np.linalg.norm(p[i]-last[i]));maxextent=max(maxextent,np.linalg.norm(p[i]-poses[age,18]))
 for k in range(len(counts)):
  l=np.linalg.norm(weighted(p,ix[k],w[k],counts[k]));_,lo,hi,_,_=lens[k];err=max(err,lo-l,l-hi)
 return True,maxstep,maxextent,err

def main():
 f=np.array([x[:67] for x in read_frames((R/'source_data/equipment/kusarigama_super_slash.bytes').read_bytes())],dtype=float);f[:,:,0]-=f[:,18:19,0].copy();f[:,:,2]-=f[:,18:19,2].copy();poses=np.stack([f[min(len(f)-1,i//4)]*(1-i%4/4)+f[min(len(f)-1,i//4+1)]*(i%4/4) for i in range(4*len(f))]);poses=np.ascontiguousarray(np.concatenate((poses,np.repeat(poses[-1:],60,axis=0))))
 db=json.loads((R/'assets/equipment/flex.json').read_text());results=[]
 for key in ['mdl_weapon_kusarigama','mdl_weapon_nunchaku','mdl_armor_super_cloak','mdl_head_june','mdl_armor_robe']:
  m=db[key];ps=m['particles'];ls=m['links'];seed=np.zeros((len(ps),N));w=np.zeros((len(ls),N+len(ps)))
  for j,n in enumerate(ps):
   for i,v in n['seed']:seed[j,i]=v
  for j,l in enumerate(ls):
   for i,v in l['weights']:w[j,i]=v
  ix,ww,nn=sparse(w);lens=np.array([[l['length'],l['min'],l['max'],l['tension'],float(l['muscle'])] for l in ls]);ok,step,extent,error=flex_test(poses,seed,ix,ww,nn,lens,np.array([n['mass'] for n in ps]),np.array([n['attenuation'] for n in ps]),np.array([n['collisible'] for n in ps]));row=dict(model=key,steps=len(poses)-1,finite=bool(ok),max_step=round(step,3),max_extent=round(extent,3),final_constraint_error=round(error,3));results.append(row);print(row,flush=True);assert ok and extent<1500,row
 # Two isolated crossing capsule constraints: use real leg nodes and masses, not 2D screen distances.
 p=f[0].copy();a,b=SH[9],SH[10];p[int(b[0])]=p[int(a[0])]+[0,0,1];p[int(b[1])]=p[int(a[1])]+[0,0,1];old=p.copy();dist=[]
 for _ in range(12):
  x,y,_=cap(p,9);z,q,_=cap(p,10);t,u=closest(x,y,z,q);delta=x+(y-x)*t-z-(q-z)*u;l=np.linalg.norm(delta);dist.append(float(l));ta=a[2]+(1-a[2]-a[3])*t;tb=b[2]+(1-b[2]-b[3])*u;ids=[int(a[0]),int(a[1]),int(b[0]),int(b[1])];ws=[1-ta,ta,-(1-tb),-tb];den=sum(inv[i]*v*v for i,v in zip(ids,ws));fix=unit(delta,delta,y-x)*min(2.,max(0.,12-l))*.8/den
  for i,v in zip(ids,ws):p[i]+=fix*(inv[i]*v)
 assert dist[-1]>8,dist
 print('self contact distances',dist,flush=True);(R/'analysis/flex_reference_results.json').write_text(json.dumps({'method':'Independent float64 NumPy/Numba reference. Tests point/capsule cloth contact and isolated leg-pair separation; full Rust, chain segment contacts and recovery integration not executed.','flex_cases':results,'self_contact_distance':dist},indent=2))
if __name__=='__main__':main()
