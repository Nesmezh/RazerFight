#!/usr/bin/env python3
"""Independent numerical reference and source coverage audit (not execution of Rust)."""
import argparse, collections, json, math, struct
from pathlib import Path
import numpy as np


def cross(a,b): return float(a[0]*b[1]-a[1]*b[0])
def point_seg(p,a,b):
    v=b-a; den=float(v@v)
    t=np.clip(float((p-a)@v)/den,0,1) if den>1e-20 else 0.
    return float(np.linalg.norm(p-a-v*t))
def dist(a,b):
    p,q=a; r,s=b; v=q-p; w=s-r; den=cross(v,w)
    if abs(den)>1e-12:
        t=cross(r-p,w)/den;u=cross(r-p,v)/den
        if 0<=t<=1 and 0<=u<=1:return 0.
    return min(point_seg(p,r,s),point_seg(q,r,s),point_seg(r,p,q),point_seg(s,p,q))

def poly_roots(coef):
    # Independent numpy companion-matrix root finder, not the Rust derivative bisection.
    c=np.asarray(coef,dtype=np.float64)
    scale=np.max(np.abs(c))
    if scale==0:return []
    c=c/scale
    while len(c)>1 and abs(c[-1])<1e-15:c=c[:-1]
    if len(c)<2:return []
    return [float(np.clip(z.real,0,1)) for z in np.polynomial.polynomial.polyroots(c) if abs(z.imag)<2e-6 and -1e-8<=z.real<=1+1e-8]

def roots(p0,p1,a0,a1,b0,b1,r):
    w=p0-a0;dw=p1-p0-(a1-a0);v=b0-a0;dv=b1-b0-(a1-a0); out=[]
    for x,dx in [(w,dw),(w-v,dw-dv)]:out+=poly_roots([x@x-r*r,2*x@dx,dx@dx])
    c=np.array([cross(w,v),cross(w,dv)+cross(dw,v),cross(dw,dv)])
    q=np.convolve(c,c);q[:3]-=r*r*np.array([v@v,2*v@dv,dv@dv]);out+=poly_roots(q)
    return out

def sweep(a,b,c,d,r):
    r+=.02
    if dist(a,c)<=r:return 0.
    candidates=[1.]
    for p,q in zip(a,b):candidates+=roots(p,q,c[0],d[0],c[1],d[1],r)
    for p,q in zip(c,d):candidates+=roots(p,q,a[0],b[0],a[1],b[1],r)
    for t in sorted(candidates):
        if dist(a+(b-a)*t,c+(d-c)*t)<=r+1e-5:return t
    return None

def numeric():
    rng=np.random.default_rng(20261130); count=0
    # Swept vertical blade vs moving target: contact time has a known analytic solution.
    for _ in range(120):
        start=float(rng.uniform(40,10000)); end=float(rng.uniform(40,10000)); rad=float(rng.uniform(1,12)); vx=float(rng.uniform(-15,15)); shift=float(rng.uniform(-8,8));
        a=np.array([[-start,-60.],[-start,60.]])
        b=np.array([[end,-60.+shift],[end,60.+shift]])
        c=np.array([[0.,0.],[8.,0.]])
        d=c+np.array([vx,0.]); expected=(start-rad-.02)/(start+end-vx)
        t=sweep(a,b,c,d,rad); u=sweep(c,d,a,b,rad)
        assert t is not None and abs(t-expected)<1e-6,(t,expected)
        assert u is not None and abs(t-u)<1e-8
        # Mirror player/enemy positions, keeping timing unchanged.
        mir=np.array([-1.,1.]);assert abs(sweep(a*mir,b*mir,c*mir,d*mir,rad)-t)<1e-8
        # Broad horizontal pass, but outside vertical collision radius.
        a[:,1]+=250.;b[:,1]+=250.;assert sweep(a,b,c,d,rad) is None
        count+=4
    # Interior contact of a wide blade vs a capsule, and a crossing with both endpoints clear.
    t=sweep(np.array([[-100.,5.],[-100.,5.]]),np.array([[100.,5.],[100.,5.]]),np.zeros((2,2)),np.zeros((2,2)),5.)
    assert t is not None and 0.49<t<0.51;count+=1
    # Compare analytic results against a dense time oracle on general moving segments.
    # The dense oracle can miss tangencies, so only require it not to find a contact earlier.
    for _ in range(48):
        a,b,c,d=rng.uniform(-80,80,(4,2,2));rad=4.;t=sweep(a,b,c,d,rad)
        sampled=next((x for x in np.linspace(0,1,301) if dist(a+(b-a)*x,c+(d-c)*x)<=rad+.02),None)
        if sampled is not None:assert t is not None and t<=sampled+1e-6,(t,sampled)
        if t is not None:assert dist(a+(b-a)*t,c+(d-c)*t)<=rad+.02002
        count+=1
    return count

def read_clip(raw,idx,name):
    off=idx[name];n,=struct.unpack_from('<I',raw,off);off+=4;frames=[]
    for _ in range(n):
        c,=struct.unpack_from('<H',raw,off);off+=2
        frames.append(np.frombuffer(raw,dtype='<f4',count=2*c,offset=off).reshape(c,2).astype(float));off+=8*c
    return frames

def static_triangle_contact(tri,seg,r):
    a,b,c=tri; area=cross(b-a,c-a)
    if abs(area)>1e-10:
        for p in seg:
            if min(cross(b-a,p-a)/area,cross(c-b,p-b)/area,cross(a-c,p-c)/area)>=-1e-10:return True
    return any(dist(np.array([tri[i],tri[j]]),seg)<=r+.02 for i,j in [(0,1),(1,2),(2,0)])

def audit(root):
    D=root/'assets/equipment';load=lambda n:json.loads((D/(n+'.json')).read_text())
    p,g,it,m,idx=(load(n) for n in ('physics','geometry','items','moves','motion_index'));raw=(D/'motion.bin').read_bytes();sk=p['skeleton_edges']
    counts=collections.Counter();missing=[];coverage=[]
    for id,item in it.items():
        if item['kind']!='Weapon':continue
        counts['catalog_weapons']+=1
        if not item['renderable'] or item['model'] not in g:missing.append(id);continue
        model=g[item['model']];assert model['triangles'] or model['capsules'];counts['renderable_weapons']+=1
        family='HermitSwords' if item['subtype']=='ChineseSwords' else item['subtype'];actions=m.get(family,{})
        if not actions:coverage.append(id);continue
        counts['weapon_items_with_motion']+=1
        for key,move in actions.items():
            info=p['selected'][f'{family}|{move["name"]}|{move["clip"]}'];assert move['clip'] in idx
            for iv in info['attacks']:
                if iv['damage']<=0:continue
                counts['weapon_item_attack_intervals']+=1
                names=[n for n in iv['edges'] if n not in sk];bad=[n for n in names if n not in model['edges'] or n not in p['model_edges'].get(item['model'],{})]
                counts['intervals_with_weapon_edge']+=bool(names);counts['intervals_with_missing_weapon_edge']+=bool(bad)
                counts['intervals_all_named_weapon_edges_missing']+=bool(names and len(bad)==len(names))
                assert iv['edges'],(id,key)
    assert counts['renderable_weapons']==229 and not coverage,coverage
    assert m['TitanGiantSword']['Punch']['name']=='TitanGiantSwordSlash'
    assert m['TitanGiantSword']['Low']['name']=='TitanGiantSwordLowSlash'
    assert m['RuinBringer']['Punch']['name']=='RuinBringerSlash'
    assert m['HermitSwords']['Super']['name']=='ChineseSwordsSuperSlash'
    # Actual imported original attack frames and geometry. Find an actual body
    # capsule contact at ordinary arena distances, rather than a synthetic weapon.
    idle=np.array(json.loads((root/'assets/fight/clips.json').read_text())['clips']['stance_idle']['frames'][0]['points'],dtype=float)
    scenarios=[]
    for id,action in [('WEAPON_TITAN_GIANT_SWORD','Punch'),('WEAPON_TWO_HANDED_SWORD','Punch'),('WEAPON_NONNA','Punch'),('WEAPON_ADMIRAL_SABERS','Super'),('WEAPON_CHINESE_SWORDS','Super')]:
        item=it[id];model=g[item['model']];fam='HermitSwords' if item['subtype']=='ChineseSwords' else item['subtype'];move=m[fam][action];frames=read_clip(raw,idx,move['clip']);interval=move['intervals'][0]
        # Use the same projected skin weights as the renderer for non-flex vertices.
        weights=np.zeros((len(model['vertices']),67));
        for i,row in enumerate(model['vertices']):
            for j,w in row:weights[i,j]+=w
        found=None
        for frame in range(interval['start'],interval['end']+1):
            vertices=weights@frames[frame][:67];triangles=vertices[np.asarray(model['triangles'],dtype=int)] if model['triangles'] else np.empty((0,3,2));lo=triangles.min(axis=1);hi=triangles.max(axis=1)
            for x in [45,60,75,90,110,135,160,185,210]:
                target=idle*np.array([-1.,1.])+np.array([x,0.]);
                for cap in p['body']:
                    a,b=target[cap['a']],target[cap['b']];q=a+(b-a)*cap['margin1'];r=b+(a-b)*cap['margin2'];rad=cap['radius'];seg=np.array([q,r]);L=seg.min(axis=0)-rad-.02;H=seg.max(axis=0)+rad+.02
                    candidates=np.where(np.all(lo<=H,axis=1)&np.all(hi>=L,axis=1))[0]
                    for i in candidates:
                        if static_triangle_contact(triangles[i],seg,rad):
                            mirror=np.array([-1.,1.]);assert static_triangle_contact(triangles[i]*mirror,seg*mirror,rad)
                            found={'item':id,'move':move['name'],'frame':frame,'distance':x,'triangle':int(i),'body_edge':cap['name'],'mirrored_contact':True};break
                    if found:break
                if found:break
            if found:break
        assert found,id;scenarios.append(found)
    return {'coverage':dict(counts),'unavailable_weapon_models':missing,'weapon_items_without_motion':coverage,'original_surface_regressions':scenarios}

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--root',type=Path,default=Path(__file__).resolve().parents[1]);p.add_argument('--output',type=Path);args=p.parse_args()
    r=audit(args.root);r['independent_numeric_checks']=numeric();r['rust_compiled']=False
    out=json.dumps(r,ensure_ascii=False,indent=2);print(out)
    if args.output:args.output.write_text(out+'\n')
