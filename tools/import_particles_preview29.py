#!/usr/bin/env python3
"""Recover velocity curves from preserved stripped Unity components.
The candidate module boundary is relative to the end of RotationModule;
validate the preceding UV block and the full 11-curve layout for every prefab.
Coordinate projection and start direction remain a reconstructed 2D convention.
"""
import json, hashlib
from import_particles_preview28 import R, recover, curve, u, interval

def decode(d):
    p=recover(d)
    _,end=curve(d,p['rotation_over'][-1]['offset'])
    # Texture-sheet block preceding VelocityModule; variable curve lengths.
    _,q=curve(d,end+388); _,q=curve(d,q)
    assert q==end+532 and u(d,q+28)==0xffffffff
    flag=u(d,q+60); assert flag in (0,1)
    q+=64; v=[]
    for _ in range(11):
        c,q=curve(d,q); v.append(c)
    assert v[-1]['mode']==0 and v[-1]['max']==1
    assert all(interval(c)==[0.,0.] for c in v[3:10])
    assert u(d,q)==0
    assert p['size_flags'][0]==p['rotation_flags'][0]==0
    for c in v[:3]+p['size_over']+p['rotation_over']:
        if c['mode'] in (1,2):
            assert all(k[4]==0 for keys in ('min_keys','max_keys') for k in c[keys]),c
    return dict(velocity_enabled=bool(flag),linear=v[:3],orbital_and_offset=v[3:10],speed_modifier=v[10],size_enabled=bool(p['size_flags'][1]),size_curve=p['size_over'][0],rotation_enabled=bool(p['rotation_flags'][1]),rotation_curve=p['rotation_over'][2],start_speed=p['start_speed'],start_size=p['start_size'],start_rotation=p['rotation_z'],gravity=p['gravity'],module_offset=end+592,component_sha256=hashlib.sha256(d).hexdigest())

def run():
    root=R/'source_data/particles_preview28'
    data={f.stem.removesuffix('_198'):decode(f.read_bytes()) for f in sorted(root.glob('*_198.bin'))}
    assert len(data)==35
    old=json.loads((R/'analysis/particles_preview28_report.json').read_text())
    for n,p in data.items(): assert p['component_sha256']==old['prefabs'][n]['components']['198']['sha256']
    (R/'assets/data/particles_preview29.json').write_text(json.dumps(data,indent=2)+'\n')
    active=[b for b in old['bindings'] if data[b['name']]['velocity_enabled']]
    rep=dict(profiles=len(data),velocity_enabled_profiles=sum(p['velocity_enabled'] for p in data.values()),velocity_enabled_placements=len(active),velocity_arenas=len({b['arena'] for b in active}),size_enabled_profiles=[n for n,p in data.items() if p['size_enabled']],rotation_enabled_profiles=[n for n,p in data.items() if p['rotation_enabled']],linear_curve_profiles=[n for n,p in data.items() if p['velocity_enabled'] and any(c['mode'] in (1,2) for c in p['linear'])],bindings=active,notes='Offsets inferred from stripped source data; validated 11-curve block, seven zero orbital/offset/radial curves and constant unit speed modifier for all 35. Original XYZ linear values preserved. Runtime uses analytical unweighted Hermite integral, x / -y projection; nonzero start speed direction and disabled-velocity drift remain reconstructed. Noise, shape direction, Unity RNG, full 3D and Android validation pending.')
    (R/'analysis/particles_preview29_report.json').write_text(json.dumps(rep,indent=2)+'\n');print({k:v for k,v in rep.items() if k!='bindings'})
if __name__=='__main__':run()
