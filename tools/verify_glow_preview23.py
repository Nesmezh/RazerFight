#!/usr/bin/env python3
"""CPU references + provenance, bounds, UI, routing. Not WGSL compilation/GPU validation."""
import itertools,json,hashlib,math,xml.etree.ElementTree as ET
from pathlib import Path
R=Path(__file__).resolve().parents[1];load=lambda f:json.loads((R/f).read_text());read=lambda f:(R/f).read_text()
cal=load('assets/data/glow_preview23.json');audit=load('analysis/glow_preview23_report.json');old=load('assets/data/vfx_additive_preview20.json');arenas=load('assets/data/live_arenas.json');seq=load('assets/data/vfx18.json')['sequences']
assert set(cal['combat'])==set(old) and len(old)==45
assert len(audit['arena'])==len(cal['arena'])==25
assert len({a['key'].split(':')[0] for a in audit['arena']})==10
for item in audit['combat']+audit['arena']:
    assert hashlib.sha256((R/'assets'/item['file']).read_bytes()).hexdigest()==item['sha256']
    assert item['samples']>0 and 0<=item['p95']<=1
    base=item.get('old_gain',.6);assert item['gain'] == round(min(1.,base*min(1.08,max(.88,.9/max(item['p95'],.01)))),5)
for item in audit['combat']:
    assert cal['combat'][item['file']]==item['gain'] and seq[item['sequence']]['file']==item['file']
for item in audit['arena']:
    key,layer,index=item['key'].split(':');ar=arenas[key];assert ar['layered'];o=next(x for x in ar['objects'] if x['layer']==int(layer) and x['index']==int(index));assert o['name']==item['name'] and o['file']==item['file'] and o['source_attrs']==item['attrs'] and o['tag']=='SimpleEffect' and len(o['frames'])==1 and not o.get('masked_inside') and not o.get('kind')
    assert cal['arena'][item['key']]==item['gain']
    root=ET.parse(R/'source_data/config/locations'/key/f'{key}_params.xml').getroot();assert any(x.attrib==item['attrs'] and x.find('Transparency') is not None for x in root.iter('SimpleEffect'))
# Padded mesh maps the original core to identical world bounds, for both flips
# and non-square sprites; each sample remains within its own atlas frame.
geometry=0
for w,h,x0,y0,fw,fh,flip_x,flip_y,mode in itertools.product((.01,2.,40.,200.,1400.),(1.,16.,160.,1200.),(0,7),(0,11),(1,3,200),(1,13),(0,1),(0,1),(0,1,2)):
    radius=min(24.,max(2.,min(w,h)*.10)) if mode else 0.
    px=min(.20,radius/w);py=min(.20,radius/h)
    for u,v in ((0,0),(.25,.5),(1,1)):
        mu=(u+px)/(1+2*px);mv=(v+py)/(1+2*py)
        assert abs((mu-.5)*w*(1+2*px)-(u-.5)*w)<1e-8
        assert abs((mv-.5)*h*(1+2*py)-(v-.5)*h)<1e-8
        for du,dv in itertools.product((-px,0,px),(-py,0,py)):
            su=u+du;sv=v+dv;fu=1-su if flip_x else su;fv=1-sv if flip_y else sv
            tx=x0+.5+(fw-1)*min(1,max(0,fu));ty=y0+.5+(fh-1)*min(1,max(0,fv))
            assert x0+.5<=tx<=x0+fw-.5 and y0+.5<=ty<=y0+fh-.5
            geometry+=1
# Normalized 9-tap kernel and premultiplied additive equivalence, no darkening.
weights=[4,2,2,2,2,1,1,1,1];assert sum(weights)==16
smooth=lambda v:(lambda t:t*t*(3-2*t))(min(1,max(0,(v-.08)/.24)))
blend=0
for dst,src,a,gain,brightness,arena in itertools.product((0.,.1,.5,1.),(0.,.1,.5,1.),(0.,.01,.5,1.),(.6,.9,1.),(0.,.2,1.),(False,True)):
    prev=dst
    for mode in (0,1,2):
        strength=(0,.35,.65)[mode]*(.55 if arena else 1);core=0 if arena else src*a*gain
        peak=src*a*gain;halo=sum(w*peak*brightness*smooth(peak) for w in weights)/16*strength
        out=dst+core+halo
        assert out>=dst and out>=prev-1e-9 and math.isfinite(out)
        if mode==0:assert out==dst+core
        if a==0 or src==0:assert out==dst
        prev=out;blend+=1
rust=read('src/vfx_materials.rs');shader=read('assets/shaders/vfx_bloom_preview23.wgsl');live=read('src/live_arenas.rs');profile=read('src/profile.rs');menu=read('src/menu.rs');ui=read('src/menu_fidelity.rs');save=read('src/save_archive.rs');ci=read('.github/workflows/build.yml');apk=read('tools/verify_apk.py')
assert all(x in rust for x in ('vfx_bloom_preview23.wgsl','src_factor:BlendFactor::One,dst_factor:BlendFactor::One','With<ArenaGlow>','if !arena{*visible=Visibility::Hidden;}','after(crate::live_arenas::update)','profile.bloom_mode','pool.slots.retain','strength>0.'))
assert 'textureSampleLevel' in shader and 'select(0.0' in shader and 'glow.params.w > 0.0' in shader and 'return vec4<f32>(rgb, a)' in shader
assert 'arena_glow(if db.0.contains_key(requested)' in live and 'o.frames.len()==1' in live
assert 'pub bloom_mode:u8' in profile and 'bloom_mode:1' in profile and 'Act::Bloom' in menu and 'Bloom: {}' in ui and 'p.bloom_mode>2' in save and 'k!="bloom_mode"' in save
assert 'verify_glow_preview23.py' in ci and 'vfx_bloom_preview23.wgsl' in apk and 'glow_preview23.json' in apk
print(f'Glow Preview 23: 45 calibrated combat atlases, 25 authored lights / 10 arenas, {sum(x["samples"] for x in audit["combat"]+audit["arena"])} sampled pixels, {geometry} padded atlas cases, {blend} additive reference cases; static checks only, no GPU execution.')
