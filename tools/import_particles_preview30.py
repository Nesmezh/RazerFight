#!/usr/bin/env python3
"""Decode candidate Shape/Force/Noise modules from preserved stripped Unity data.
Offsets corroborated across all 35 components; no authoritative Unity type tree.
"""
import json, hashlib, struct, math
from import_particles_preview28 import R,recover,curve,u,f,interval
from import_particles_preview29 import decode

def decode_spatial(d):
    p=recover(d); m=decode(d); s=p['shape_offset']
    shape_type=u(d,s+4); assert u(d,s)==1 and shape_type in (5,15)
    position,rotation,scale=[list(struct.unpack_from('<3f',d,s+x)) for x in (36,48,60)]
    assert position==rotation==[0.,0.,0.] and scale==p['shape_scale']
    assert all(f(d,s+x)==0 for x in (16,20,24))
    _,q=curve(d,m['speed_modifier']['offset']); q+=168; force_offset=q
    force_enabled=u(d,q); assert force_enabled in (0,1); q+=4; force=[]
    for _ in range(3):c,q=curve(d,q);force.append(c)
    # Active profiles have constant/random constant accelerations, local simulation, no per-step randomization.
    force_flags=u(d,q); assert force_flags in (0,256,257)
    if force_enabled:assert force_flags==0 and all(c['mode'] in (0,3) for c in force)
    # The noise block lies at a constant offset from the component end; upstream
    # smoke curves vary in length but this block's structure is identical.
    q=len(d)-3956; noise_offset=q; flag=u(d,q); assert flag in (0,1);q+=4
    strength=[]
    for _ in range(3):c,q=curve(d,q);strength.append(c)
    assert q==len(d)-3820
    separate=u(d,q); frequency=f(d,q+4); damping=u(d,q+8); octaves=u(d,q+12); multiplier=f(d,q+16); scale_factor=f(d,q+20);quality=u(d,q+24)
    assert separate in (0,1) and damping in (0,1) and 1<=octaves<=4 and 0<frequency<=10 and quality in (0,1,2)
    q+=28; scroll,q=curve(d,q);remap=[]
    for _ in range(3):c,q=curve(d,q);remap.append(c)
    remap_enabled=u(d,q);assert remap_enabled in (0,1);q+=4
    amounts=[]
    for _ in range(3):c,q=curve(d,q);amounts.append(c)
    assert q==len(d)-3312
    if flag:assert remap_enabled==0 and interval(amounts[1])==interval(amounts[2])==[0.,0.]
    return dict(shape_type=shape_type,shape_position=position,shape_rotation=rotation,shape_scale=scale,force_enabled=bool(force_enabled),force=force,force_flags=force_flags,force_offset=force_offset,noise=dict(enabled=bool(flag),separate_axes=bool(separate),frequency=frequency,damping=bool(damping),octaves=octaves,multiplier=multiplier,scale_factor=scale_factor,quality=quality,strength=strength,scroll=scroll,remap=remap,remap_enabled=bool(remap_enabled),amounts=amounts,offset=noise_offset),component_sha256=hashlib.sha256(d).hexdigest())

def run():
    data={fn.stem.removesuffix('_198'):decode_spatial(fn.read_bytes()) for fn in sorted((R/'source_data/particles_preview28').glob('*_198.bin'))}
    prev=json.loads((R/'analysis/particles_preview28_report.json').read_text()); assert len(data)==35
    force=[b for b in prev['bindings'] if data[b['name']]['force_enabled']];noise=[b for b in prev['bindings'] if data[b['name']]['noise']['enabled']]
    assert all(data[n]['component_sha256']==p['components']['198']['sha256'] for n,p in prev['prefabs'].items())
    report=dict(profiles=len(data),box_profiles=sum(p['shape_type']==5 for p in data.values()),rectangle_profiles=sum(p['shape_type']==15 for p in data.values()),shape_placements=len(prev['bindings']),force_profiles=[n for n,p in data.items() if p['force_enabled']],force_placements=force,force_arenas=len({b['arena'] for b in force}),noise_profiles=[n for n,p in data.items() if p['noise']['enabled']],noise_placements=noise,notes='Inferred stripped ShapeModule, ForceModule, NoiseModule fields. Active force uses constant per-particle acceleration and signed existing gravity projection. Noise only enabled on unplaced moth profiles; reconstructed smooth value noise rather than native Unity noise. Z birth extent and original linear Z preserved in local trajectory, rendered depth remains XML layer. Initial +Z emission direction for box/rectangle is a reconstructed convention. Native RNG, limit velocity, precise scene gravity, renderer mesh and Android validation remain pending.')
    (R/'assets/data/particles_preview30.json').write_text(json.dumps(data,indent=2)+'\n');(R/'analysis/particles_preview30_report.json').write_text(json.dumps(report,indent=2)+'\n');print({k:v for k,v in report.items() if k!='force_placements'})
if __name__=='__main__':run()
