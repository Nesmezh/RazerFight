"""Independent centroid and light routing references; not a GPU test."""
from pathlib import Path
import itertools,json,math
from PIL import Image
R=Path(__file__).resolve().parents[1]
load=lambda p:json.loads((R/p).read_text());read=lambda p:(R/p).read_text()
p=load('assets/data/lighting_preview38_1.json');old=load('assets/data/lighting_preview38.json');r=load('analysis/lighting_preview38_1_report.json')
linear=[i/255/12.92 if i/255<=.04045 else ((i/255+.055)/1.055)**2.4 for i in range(256)]
count=shift=0
for category,files in p.items():
 assert files.keys()==old[category].keys()
 for file,frames in files.items():
  im=Image.open(R/'assets'/file).convert('RGBA');assert [s['rect'] for s in frames]==[s['rect'] for s in old[category][file]]
  for s in frames:
   crop=im.crop(tuple(s['rect']));crop.thumbnail((96,96),Image.Resampling.BOX);w,h=crop.size
   weights=[a/255*max(linear[rr],linear[g],linear[b]) for rr,g,b,a in crop.getdata()];total=sum(weights)
   x=sum(v*(i%w+.5) for i,v in enumerate(weights))/total/w-.5 if total>1e-10 else 0.
   y=.5-sum(v*(i//w+.5) for i,v in enumerate(weights))/total/h if total>1e-10 else 0.
   assert all(abs(a-b)<1e-7 for a,b in zip(s['center'],[x,y]));assert all(-.5<=a<=.5 for a in s['center']);count+=1;shift+=max(map(abs,s['center']))>.01
assert count==r['frames']==754 and shift==r['off_center_frames']==706
assert r['serialized_files']==len(r['serialized_file_names'])==1004 and not r['parse_errors'] and not r['light_class108_records'] and r['bundle_class108_count']==0
n=0
for x,y,sx,sy,fx,fy,angle in itertools.product((-.5,-.1,0.,.3,.5),(-.5,0.,.5),(-2.,.5,1.),(.5,2.),(-1,1),(-1,1),(0.,math.pi/2,math.pi)):
 a=x*sx*fx;b=y*sy*fy;c=math.cos(angle);d=math.sin(angle);xx=a*c-b*d;yy=a*d+b*c;assert abs(xx*xx+yy*yy-a*a-b*b)<1e-10;n+=1
fade=0
for a,b,t in itertools.product((-.5,0.,.5),(-.5,0.,.5),range(121)):
 w=t/120.;c=a*(1-w)+b*w;assert min(a,b)-1e-10<=c<=max(a,b)+1e-10;fade+=1
routing=0
for battle,ready,camera,visible,loaded,preview in itertools.product((False,True),repeat=6):
 world=battle and ready and visible and loaded and not preview;shop=camera and visible and loaded and preview;assert not(world and shop);routing+=1
s=read('src/dynamic_lighting.rs');m=read('src/silhouette_material.rs');f=read('src/menu_preview.rs')
assert all(x in s for x in ('lighting.1=if cameras.iter().any','lighting.0=pack(candidates)','With<crate::menu_preview::PreviewFx>','t.transform_point','sprite.flip_x','sprite.flip_y','p.origin.distance_squared(c.origin)','p.at*a+c.at*b','after(crate::live_arenas::update)','after(crate::menu_preview::render)'))
assert 'next.params.lights=lighting.1' in m and 'drop.is_some()||preview.is_some(){None}else{p};next.set(p)' in m
assert 'SilhouetteMaterial::new(Color::srgb(0.035,0.026,0.035))' in f and 'RenderLayers::layer(1),PreviewMesh' in f
assert 'lighting_preview38_1.json' in read('tools/verify_apk.py')
print(f'Preview38.1: {count} source centroids, {n} transform cases, {fade} interpolation cases, {routing} routing cases; Rust/GPU not executed.')
