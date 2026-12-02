#!/usr/bin/env python3
"""Independent environment surface reference and source binding checks; not GPU execution."""
import itertools, json, math
from pathlib import Path
R=Path(__file__).resolve().parents[1]
read=lambda p:(R/p).read_text()
a=json.loads(read('assets/data/live_arenas.json'))
images=[(k,o) for k,v in a.items() for o in v['objects'] if o['tag']=='Image']
# The current catalog contains these authored image records; incomplete arenas may fall back.
assert len(a)==96 and sum(v['layered'] for v in a.values())==87 and len(images)==1473
assert sum(o['front'] for _,o in images)==967 and sum(o.get('masked_inside',False) for _,o in images)==6
assert all(math.isfinite(o['factor']) for _,o in images)
assert sum(o['file'] is None for _,o in images)==175
assert all((R/'assets'/o['file']).is_file() for _,o in images if o['file'] is not None)
assert sum(a[k]['layered'] and o['file'] is not None for k,o in images)==1255
def gain(f):return .12+.6*max(0,min(1,f))
def extra(base,coverage,light,f):return min(base*min(light*gain(f),.38),1-base)*coverage
n=0
for b,alpha,light,factor,dst in itertools.product((0,.01,.1,.25,.5,.75,1),(0,.1,.25,.5,.75,1),(0,.01,.2,.65,2,5.2),(-.1,0,.1,.25,.5,1,1.5),(0,.2,.5,1)):
 e=extra(b,alpha,light,factor);base=b*alpha+dst*(1-alpha);out=base+e
 # Equivalent to illuminating the straight source color and alpha-compositing once.
 ref=(b+min(b*min(light*gain(factor),.38),1-b))*alpha+dst*(1-alpha)
 assert abs(out-ref)<1e-12 and base-1e-12<=out<=1+1e-12
 if not alpha or not b or not light:assert e==0
 n+=1
culling=0
for x,y,r,w,h,ang in itertools.product((-20,-5,0,5,20),(-20,-5,0,5,20),(1,5,20),(2,10,40),(2,10,40),(0,math.pi/4,math.pi/2)):
 corners=[(a*math.cos(ang)-b*math.sin(ang),a*math.sin(ang)+b*math.cos(ang)) for a,b in itertools.product((-w/2,w/2),(-h/2,h/2))]
 lo=[min(p[i] for p in corners) for i in range(2)];hi=[max(p[i] for p in corners) for i in range(2)]
 nearest=[max(lo[i],min(hi[i],v)) for i,v in enumerate((x,y))]
 hit=(x-nearest[0])**2+(y-nearest[1])**2<r*r
 if not hit:assert all((x-u)**2+(y-v)**2>=r*r-1e-9 for u,v in corners)
 culling+=1
uv=0
for x,y,w,h,flipx,flipy,u,v in itertools.product((0,10),(0,12),(1,4,50),(1,4,50),(0,1),(0,1),(0,.2,.5,.8,1),(0,.2,.5,.8,1)):
 xx=max(x+.5,min(x+w-.5,x+w*(1-u if flipx else u))); yy=max(y+.5,min(y+h-.5,y+h*(1-v if flipy else v)))
 assert x+.5<=xx<=x+w-.5+1e-10 and y+.5<=yy<=y+h-.5+1e-10
 uv+=1
# Ordering: opaque front artwork fully covers light added to a back layer; transparent
# front only lets the corresponding portion through. Alpha never changes in the extra pass.
order=0
for back,front,coverage,light in itertools.product((0,.2,.5,1),(0,.2,.5,1),(0,.25,.5,.75,1),(0,.1,.65,3)):
 lit=back+extra(back,1,light,.4);out=front*coverage+lit*(1-coverage)
 assert 0<=out<=1+1e-12
 if coverage==1:assert out==front
 assert abs(out-(front*coverage+back*(1-coverage))-extra(back,1,light,.4)*(1-coverage))<1e-12
 order+=1
s=read('src/dynamic_lighting.rs');shader=read('assets/shaders/environment_surface_preview38_2.wgsl');arena=read('src/live_arenas.rs')
assert all(x in s for x in ('SURFACE_OFFSET:f32=0.00002','tr.translation.z+=SURFACE_OFFSET','mesh.0.clone()','local_lights(&lighting.0','pool.slots.retain','!active.contains(owner)','receiver_gain','src_factor:BlendFactor::Zero,dst_factor:BlendFactor::One','if *vis!=Visibility::Visible','texture_atlas.is_some()','environment_surface_preview38_2.wgsl'))
assert 'o.tag=="Image"&&!o.original_additive' in arena and 'LiveMaskPart{last_camera:None},crate::dynamic_lighting::EnvironmentReceiver(o.factor)' in arena
assert 'surface.params.w < 0.5' in shader and 'texel.a * surface.tint.a' in shader and 'base * gain' in shader and 'return vec4<f32>(extra, 0.0)' in shader
assert 'verify_lighting_preview38_2.py' in read('.github/workflows/build.yml') and 'environment_surface_preview38_2.wgsl' in read('tools/verify_apk.py')
report={'catalog_arenas':len(a),'layered_arenas':87,'image_records':len(images),'foreground_records':967,'textured_records':1298,'solid_records':175,'textured_records_in_layered_arenas':1255,'background_records':506,'masked_records':6,'composition_cases':n,'culling_cases':culling,'uv_cases':uv,'ordering_cases':order,'total_cases':n+culling+uv+order,'rust_gpu_android_executed':False,'native_lighting_recovered':False,'notes':'Parallax factor is a reconstructed diffuse response proxy. No physical occlusion, shadow maps or normal maps.'}
expected=json.loads(read('analysis/lighting_preview38_2_report.json'));assert expected==report,(expected,report)
print(json.dumps(report,indent=2));print('PASS: independent surface lighting reference; static source routing checked.')
