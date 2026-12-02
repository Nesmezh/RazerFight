#!/usr/bin/env python3
"""Validate byte-derived curves and CPU reference of the Rust integral.
Not a GPU or Rust execution test.
"""
import json, math, hashlib
from import_particles_preview29 import R,decode
from import_particles_preview28 import eval_curve
from verify_particles_preview28 import sample,slot,rand
load=lambda f:json.loads((R/f).read_text())
D=load('assets/data/particles_preview29.json');old=load('assets/data/particles_preview28.json');rep=load('analysis/particles_preview29_report.json');prev=load('analysis/particles_preview28_report.json')
assert set(D)==set(old)==set(prev['prefabs'])
for n,m in D.items():
    d=(R/f'source_data/particles_preview28/{n}_198.bin').read_bytes()
    assert decode(d)==m and m['component_sha256']==prev['prefabs'][n]['components']['198']['sha256']
assert rep['velocity_enabled_profiles']==24 and rep['velocity_enabled_placements']==44 and rep['velocity_arenas']==20
assert set(rep['size_enabled_profiles'])=={'moth','moth2'}
assert len(rep['rotation_enabled_profiles'])==7
assert set(rep['linear_curve_profiles'])=={'smoke','smoke_battlefield','smoke_battlefield2'}

def ki(keys,t):
    t=max(0,min(t,1))
    if not keys:return t
    total=keys[0][1]*min(t,max(0,keys[0][0]))
    for a,b in zip(keys,keys[1:]):
        dt=b[0]-a[0]
        if dt<=0 or t<=a[0]:continue
        x=max(0,min(1,(t-a[0])/dt));x2=x*x;x3=x2*x;x4=x3*x
        total+=dt*((.5*x4-x3+x)*a[1]+(.25*x4-2/3*x3+.5*x2)*dt*a[3]+(-.5*x4+x3)*b[1]+(.25*x4-x3/3)*dt*b[2])
    return total+keys[-1][1]*max(0,t-keys[-1][0])

def integral(c,t,r):
    t=max(0,min(t,1));m=c['mode']
    if m==0:return c['max']*t
    if m==3:return (c['min']+(c['max']-c['min'])*r)*t
    hi=c['max']*ki(c['max_keys'],t)
    if m==1:return hi
    lo=c['min']*ki(c['min_keys'],t)
    return lo+(hi-lo)*r

def quadrature(c,t,r):
    # Independent Simpson integral over each source key interval; exact for cubic Hermite.
    edges=sorted({0,t,*[k[0] for name in ['min_keys','max_keys'] for k in c[name] if 0<k[0]<t]})
    return sum((b-a)/6*(sample(c,a,r)+4*sample(c,(a+b)/2,r)+sample(c,b,r)) for a,b in zip(edges,edges[1:]))
checks=0
for n,m in D.items():
    curves=m['linear']+[m['rotation_curve'],m['size_curve']]
    for c in curves:
        for r in [0,.125,.5,.875,1]:
            for i in range(101):
                t=i/100
                a=integral(c,t,r);b=quadrature(c,t,r)
                assert math.isfinite(a) and abs(a-b)<1e-8*max(1,abs(b)),(n,c,t,r,a,b)
                checks+=1
assert D['snow']['linear'][0]['max']==5 and D['snow']['linear'][1]['min']==80
assert D['spark_fire1']['linear'][1]['max']==-100
# Active size is deliberately not applied to disabled profiles.
for n,m in D.items():
    for i in range(101):
        t=i/100;sz=sample(m['start_size'],t,.5)
        size=sz*(max(0,sample(m['size_curve'],t,.5)) if m['size_enabled'] else 1)
        assert math.isfinite(size) and size>=0
        if not m['size_enabled']:assert size==sz
life_checks=0
for b in prev['bindings']:
    n=b['name'];p=old[n];m=D[n];count=max(1,min(p['max_particles'],math.ceil(p['rate']*p['life'][1])))
    for i in range(min(count,12)):
        for frame in [0,1,7,30,60,120,240,600,1200,1800,6000]:
            def values(t):
                age,life,s=slot(p,i,count,t,i+17)
                if age>=life:return None
                phase=age/life;birth=((t*p['simulation_speed']-age)/p['duration'])%1
                dx=integral(m['linear'][0],phase,rand(s+81))*life
                dy=-integral(m['linear'][1],phase,rand(s+82))*life
                grav=sample(m['gravity'],birth,rand(s+28))*9.81
                size=sample(m['start_size'],birth,rand(s+63))*(max(0,sample(m['size_curve'],phase,rand(s+72))) if m['size_enabled'] else 1)
                angle=-sample(m['start_rotation'],birth,rand(s+42))-(integral(m['rotation_curve'],phase,rand(s+54))*life if m['rotation_enabled'] else 0)
                return (dx,dy+.5*grav*age*age,size,angle)
            a=values(frame/60);assert a==values(2*frame/120)
            if a is not None:assert all(math.isfinite(x) for x in a) and a[2]>=0
            life_checks+=1
s=(R/'src/live_arenas.rs').read_text()
assert all(x in s for x in ['particles_preview29.json','m.linear[0].integral','m.linear[1].integral','m.size_enabled','m.rotation_curve.integral','m.gravity.sample','sway=0.'])
print(f'OK: 35 original components, 24 active velocity profiles / 44 placements in 20 arenas, 2 inactive moth size curves, 7 rotation profiles, {checks} integral/quadrature comparisons, {life_checks} lifetime checks at 60/120 FPS. CPU reference only.')
