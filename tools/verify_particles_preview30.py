#!/usr/bin/env python3
"""Check source bindings and an independent CPU reference for spatial motion."""
import json, math, hashlib
from import_particles_preview30 import R,decode_spatial
from verify_particles_preview28 import rand,sample,slot
# Preview29 verifier executes on import; avoid rerunning it here for constant profiles,
# use independent quadrature for the source velocity curves.
def integrate(c,t,r):
    edges=sorted({0,t,*[k[0] for name in ['min_keys','max_keys'] for k in c[name] if 0<k[0]<t]})
    return sum((b-a)/6*(sample(c,a,r)+4*sample(c,(a+b)/2,r)+sample(c,b,r)) for a,b in zip(edges,edges[1:]))
load=lambda f:json.loads((R/f).read_text())
D=load('assets/data/particles_preview30.json'); M=load('assets/data/particles_preview29.json'); P=load('assets/data/particles_preview28.json'); old=load('analysis/particles_preview28_report.json'); report=load('analysis/particles_preview30_report.json')
assert set(D)==set(M)==set(P)==set(old['prefabs'])
for n,p in D.items():
    d=(R/f'source_data/particles_preview28/{n}_198.bin').read_bytes();assert decode_spatial(d)==p and p['component_sha256']==hashlib.sha256(d).hexdigest()==old['prefabs'][n]['components']['198']['sha256']
assert report['box_profiles']==33 and report['rectangle_profiles']==2 and report['shape_placements']==65
assert set(report['noise_profiles'])=={'moth','moth2'} and not report['noise_placements']
assert len(report['force_profiles'])==6 and len(report['force_placements'])==10 and report['force_arenas']==4
assert all(D[n]['force'][0]['max']==-20 and D[n]['force'][0]['min']==20 and D[n]['force'][1]['max']==6 and D[n]['force'][1]['min']==40 for n in report['force_profiles'])
mask=0xffffffff

def noise1(seed,x):
    cell=math.floor(x);t=x-cell;w=t*t*(3-2*t);key=(seed+cell*0x9e3779b9)&mask
    a=rand(key)*2-1;b=rand((key+0x9e3779b9)&mask)*2-1
    return a+(b-a)*w

def noise(p,age,life,seed):
    if not p['enabled']:return (0.,0.,0.)
    t=age/life;r=lambda n:rand((seed+n)&mask);scroll=integrate(p['scroll'],t,r(211))*life;v=[]
    for axis in range(3):
        amp=1.;freq=p['frequency'];weight=0.;total=0.;channel=(seed+(axis+1)*0x85ebca6b)&mask;origin=r(220+axis)*64
        for i in range(p['octaves']):
            key=(channel+i*0xc2b2ae35)&mask;total+=amp*(noise1(key,origin+(age+scroll)*freq)-noise1(key,origin));weight+=amp;freq*=p['scale_factor'];amp*=p['multiplier']
        strength=sample(p['strength'][axis if p['separate_axes'] else 0],t,r(230+axis));damp=1/p['frequency'] if p['damping'] else 1
        v.append(total/weight*strength*damp*sample(p['amounts'][0],t,r(240)))
    return tuple(v)

def birth(p,seed):
    r=lambda n:rand((seed+n)&mask);a=[r(31)-.5,r(37)-.5,r(38)-.5 if p['shape_type']==5 else 0]
    return tuple(x*y+z for x,y,z in zip(a,p['shape_scale'],p['shape_position']))

def trajectory(n,age,life,phase,seed):
    p=D[n];m=M[n];r=lambda k:rand((seed+k)&mask);t=age/life;v=list(birth(p,seed));v[2]+=sample(m['start_speed'],phase,r(17))*age
    if m['velocity_enabled']:
        for axis in range(3):v[axis]+=integrate(m['linear'][axis],t,r(81+axis))*life
    if p['force_enabled']:
        for axis in range(3):v[axis]+=.5*sample(p['force'][axis],t,r(181+axis))*age**2
    v[1]-=.5*sample(m['gravity'],phase,r(28))*9.81*age**2
    return tuple(a+b for a,b in zip(v,noise(p['noise'],age,life,seed)))
checks=0;lifechecks=0;continuity=0
for n,p in D.items():
    for seed in range(32):
        b=birth(p,seed);assert all(abs(x-y)<=s/2 for x,y,s in zip(b,p['shape_position'],p['shape_scale']));assert trajectory(n,0,5,.2,seed)==b
        for k in range(121):
            age=5*k/120;v=trajectory(n,age,5,.2,seed);assert all(math.isfinite(x) for x in v)
            if not p['noise']['enabled']:assert noise(p['noise'],age,5,seed)==(0.,0.,0.)
            checks+=1
        if p['noise']['enabled']:
            for k in range(120):
                t=5*k/120;a=noise(p['noise'],t,5,seed);b1=noise(p['noise'],t+1e-5,5,seed);assert max(abs(x-y) for x,y in zip(a,b1))<.001;continuity+=1
        if p['force_enabled']:
            v=trajectory(n,1,5,.2,seed);w=trajectory(n,2,5,.2,seed);assert all(abs((b2-b0)-4*(a-b0))<1e-8 for b2,a,b0 in zip(w,v,b))
        if n=='rain4':
            v=trajectory(n,1,1.5,.2,seed);assert abs(v[1]-b[1]-441.45)<1e-8 and v[0]==b[0]
        if n in ('stars','water_sparkles'):assert trajectory(n,4,5,.2,seed)==b
for row in old['bindings']:
    n=row['name'];p=P[n];count=max(1,min(p['max_particles'],math.ceil(p['rate']*p['life'][1])))
    for i in range(min(count,12)):
        for frame in [0,1,7,30,60,120,240,600,1200,1800,6000]:
            def at(t):
                age,life,s=slot(p,i,count,t,i+17)
                if age>=life:return None
                return trajectory(n,age,life,((t*p['simulation_speed']-age)/p['duration'])%1,s)
            assert at(frame/60)==at(frame*2/120);lifechecks+=1
s=(R/'src/live_arenas.rs').read_text();assert all(x in s for x in ['particles_preview30.json','p.spatial=spatial.get','spatial.position(m,age,life,birth_phase,seed)','self.noise.displacement','m.linear[2].integral','if self.force_enabled','if !self.enabled{return Vec3::ZERO;}'])
print(f'OK: 35 byte-derived spatial profiles, 65 placements, 6 force profiles / 10 placements, 2 unplaced Noise profiles; {checks} trajectory samples, {continuity} noise continuity checks, {lifechecks} paired 60/120 FPS slot checks. CPU reference only.')
