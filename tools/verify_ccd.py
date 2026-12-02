#!/usr/bin/env python3
"""Independent numerical contact reference + source topology audit (not execution of Rust)."""
import argparse, json, math, random
from pathlib import Path
import numpy as np

EPS=.001
THICK=.8

def closest(a,b,c,d):
    u=b-a; v=d-c; r=a-c; aa=u@u; ee=v@v; f=v@r
    if aa<=1e-8 and ee<=1e-8:return 0.,0.
    if aa<=1e-8:return 0.,np.clip(f/ee,0,1)
    cc=u@r
    if ee<=1e-8:return np.clip(-cc/aa,0,1),0.
    bb=u@v; den=aa*ee-bb*bb
    s=np.clip((bb*f-cc*ee)/den,0,1) if den>1e-8*aa*ee else 0.
    t=(bb*s+f)/ee
    if t<0:return np.clip(-cc/aa,0,1),0.
    if t>1:return np.clip((bb-cc)/aa,0,1),1.
    return s,t

def tri_weights(p,v):
    a=v[0]; ab=v[1]-a; ac=v[2]-a; q=p-a; aa=ab@ab; bb=ab@ac; cc=ac@ac; den=aa*cc-bb*bb
    if den>1e-8*max(aa*cc,1e-12):
        u=(cc*(q@ab)-bb*(q@ac))/den; w=(aa*(q@ac)-bb*(q@ab))/den
        if u>=0 and w>=0 and u+w<=1:return np.array([1-u-w,u,w])
    best=float('inf'); result=np.array([1.,0.,0.])
    for i,j in [(0,1),(1,2),(2,0)]:
        e=v[j]-v[i]; ll=e@e; t=np.clip((p-v[i])@e/ll,0,1) if ll>1e-12 else 0.
        dist=np.linalg.norm(p-v[i]-t*e)
        if dist<best:
            best=dist;result=np.zeros(3);result[i]=1-t;result[j]=t
    return result

def at(a,b):
    if len(a)==1:
        w=tri_weights(a[0],b);return a[0]-w@b, w
    t,u=closest(*a,*b);return a[0]*(1-t)+a[1]*t-b[0]*(1-u)-b[1]*u, np.array([t,u])

def sweep(a0,a1,b0,b1,r):
    a0,a1,b0,b1=map(lambda x:np.asarray(x,dtype=float),(a0,a1,b0,b1));
    speed=max(np.linalg.norm(x-y) for x in a1-a0 for y in b1-b0)
    t=0.;last=np.zeros(3)
    for k in range(48):
        d,w=at(a0+(a1-a0)*t,b0+(b1-b0)*t);ll=np.linalg.norm(d)
        if ll<=r+EPS:return t,d/max(ll,1e-20),w,False
        if speed<=1e-8 or t>=1:return None
        last=d;step=(ll-r-EPS)/speed
        if step>1-t:return None
        if step<=1e-7:return t,d/ll,w,True
        t=min(1.,t+step)
    d,w=at(a0+(a1-a0)*t,b0+(b1-b0)*t);return t,d/max(np.linalg.norm(d),1e-20),w,True

def check_math():
    cases=[]
    # Both endpoints outside the contact radius; sweep must still stop crossings.
    for v in [2.,20.,200.,2000.,20000.]:
        for bmove in [0.,v*.25,-v*.25]:
            a=np.array([[-1.,v,0.],[1.,v,0.]]); b=np.array([[0.,0.,-1.],[0.,0.,1.]]); aa=a-[0.,2*v,0.];bb=b+[0.,bmove,0.]
            h=sweep(a,aa,b,bb,.5);assert h is not None and h[1][1]>.99
            expected=(v-.5)/(2*v+bmove);assert abs(h[0]-expected)<.001,(v,bmove,h,expected)
            t,u=h[2];gap=(aa[0]*(1-t)+aa[1]*t-bb[0]*(1-u)-bb[1]*u)@h[1];assert gap<.5
            cases.append({'type':'edge_edge','speed':v,'toi':h[0],'expected':expected})
            tri=np.array([[-3.,0.,-3.],[3.,0.,-3.],[0.,0.,3.]]);p=np.array([[0.,v,0.]]);h=sweep(p,p-[0.,2*v,0.],tri,tri+[0.,bmove,0.],.5);assert h is not None and h[1][1]>.99 and abs(h[0]-expected)<.001
            cases.append({'type':'vertex_triangle','speed':v,'toi':h[0],'expected':expected})
    tri=np.array([[-3.,0.,-3.],[3.,0.,-3.],[0.,0.,3.]])
    assert sweep([[8,10,0]],[[8,-10,0]],tri,tri,.5) is None
    assert sweep([[0,10,0]],[[0,11,0]],tri,tri,.5) is None
    # Momentum under mass-weighted normal response, covering original mass range.
    rng=random.Random(2437);worst=0.
    for _ in range(500):
        masses=np.array([10**rng.uniform(-5,1) for i in range(4)]); inv=1/masses
        t,u=rng.random(),rng.random();grad=np.array([1-t,t,u-1,-u]);vel=np.array([rng.uniform(-20,20) for i in range(4)])
        den=np.sum(inv*grad**2);lam=max(0.,-grad@vel)/den;out=vel+inv*grad*lam
        err=abs(masses@out-masses@vel);worst=max(worst,err);assert err<1e-8 and grad@out>=-1e-8
    # Degenerate triangle collapses to a segment, not a division by zero.
    assert np.allclose(tri_weights(np.array([1.5,2.,0.]),np.array([[0.,0.,0.],[1.,0.,0.],[2.,0.,0.]]))@np.array([[0.,0.,0.],[1.,0.,0.],[2.,0.,0.]]),[1.5,0,0])
    return {'analytic_crossings':len(cases),'separated_cases':2,'momentum_cases':500,'max_momentum_error':worst,'cases':cases}

def topology(root):
    base=root/'assets/equipment'; f=json.loads((base/'flex.json').read_text());g=json.loads((base/'geometry.json').read_text());items=json.loads((base/'items.json').read_text());weapons={i['model'] for i in items.values() if i['kind']=='Weapon'}
    counts={'models':len(f),'models_with_faces':0,'faces':0,'dynamic_edges':0,'chain_or_weapon_segments':0,'particles':0}
    for key,m in f.items():
        geo=g[key]; v={int(i):w for i,w in m['vertices'].items()}; faces=[]; seen=set(); edges=set();n=67+len(m['particles']);counts['particles']+=len(m['particles'])
        for face in geo['triangles']:
            if not any(i in v for i in face):continue
            k=tuple(sorted(face))
            if len(set(k))<3 or k in seen:continue
            seen.add(k);faces.append(face)
            for i in face:
                w=v.get(i,geo['vertices'][i]);assert all(0<=j<n and math.isfinite(c) for j,c in w)
            for a,b in zip(face,face[1:]+face[:1]):
                if a in v or b in v:edges.add(tuple(sorted((a,b))))
        counts['faces']+=len(faces);counts['models_with_faces']+=bool(faces);counts['dynamic_edges']+=len(edges)
        for l in m['links']:
            if l['muscle'] or (key not in weapons and key!='mdl_weapon_cool_katana' and 'chain' not in l['name'].lower()) or len(l['weights'])!=2:continue
            (a,wa),(b,wb)=l['weights'];
            if abs(abs(wa)-1)<1e-5 and abs(abs(wb)-1)<1e-5 and abs(wa+wb)<1e-5:assert 0<=a<n and 0<=b<n;counts['chain_or_weapon_segments']+=1
    assert counts['models']==187 and counts['particles']==4424 and counts['faces']>0
    return counts

def source_crossings(root):
    import xml.etree.ElementTree as ET
    base=root/'assets/equipment'; f=json.loads((base/'flex.json').read_text());g=json.loads((base/'geometry.json').read_text());nodes=list(ET.parse(root/'source_data/equipment/mdl_skeleton.xml').getroot().find('Nodes'));rig=np.array([[float(n.get(k,'0')) for k in 'XYZ'] for n in nodes]);assert len(rig)==67
    result={}
    for key in ['mdl_weapon_kusarigama','mdl_weapon_nunchaku','mdl_armor_super_cloak','mdl_head_june','mdl_armor_robe']:
        m=f[key];geo=g[key];v={int(i):w for i,w in m['vertices'].items()};points=np.concatenate((rig,np.array([n['rest'] for n in m['particles']])));count=0
        for face in geo['triangles']:
            if not any(i in v for i in face):continue
            tri=np.array([sum((points[j]*w for j,w in v.get(i,geo['vertices'][i])),np.zeros(3)) for i in face]);d=np.cross(tri[1]-tri[0],tri[2]-tri[0]);l=np.linalg.norm(d)
            if l<.01:continue
            n=d/l;center=tri.mean(axis=0);h=sweep([center+n*1000],[center-n*1000],tri,tri,.8);assert h is not None and abs(h[0]-(1000-.8)/2000)<.001 and h[1]@n>.999
            count+=1
            if count>=6:break
        result[key]=count
    return result

def source_segments(root):
    import xml.etree.ElementTree as ET
    db=json.loads((root/'assets/equipment/flex.json').read_text());nodes=list(ET.parse(root/'source_data/equipment/mdl_skeleton.xml').getroot().find('Nodes'));rig=np.array([[float(n.get(k,'0')) for k in 'XYZ'] for n in nodes]);result={}
    for key in ['mdl_weapon_kusarigama','mdl_weapon_nunchaku']:
        m=db[key];p=np.concatenate((rig,np.array([n['rest'] for n in m['particles']])));count=0
        for l in m['links']:
            if l['muscle'] or len(l['weights'])!=2:continue
            (a,wa),(b,wb)=l['weights'];
            if abs(abs(wa)-1)>1e-5 or abs(abs(wb)-1)>1e-5 or abs(wa+wb)>1e-5:continue
            d=p[b]-p[a];ll=np.linalg.norm(d)
            if ll<.01:continue
            d/=ll;axis=np.eye(3)[np.argmin(np.abs(d))];n=np.cross(d,axis);n/=np.linalg.norm(n);e=np.cross(n,d);c=(p[a]+p[b])/2;seg=np.array([p[a],p[b]]);cross=np.array([c-e*10,c+e*10]);h=sweep(seg+n*1000,seg-n*1000,cross,cross,.75);assert h is not None and abs(h[0]-(1000-.75)/2000)<.001 and h[1]@n>.999
            count+=1
            if count==6:break
        assert count==6;result[key]=count
    return result

def main():
    p=argparse.ArgumentParser();p.add_argument('--root',type=Path,default=Path(__file__).resolve().parents[1]);p.add_argument('--report',type=Path);args=p.parse_args();r={'scope':'independent float64 mathematical reference and imported topology; not Rust execution or Android test','topology':topology(args.root),'reference':check_math(),'original_triangle_crossings':source_crossings(args.root),'original_segment_crossings':source_segments(args.root)};print(json.dumps({**r['topology'],**{k:v for k,v in r['reference'].items() if k!='cases'}},indent=2));
    print('Original triangle crossings:', r['original_triangle_crossings']);print('Original segment crossings:',r['original_segment_crossings'])
    if args.report:args.report.write_text(json.dumps(r,indent=2)+'\n')
if __name__=='__main__':main()
