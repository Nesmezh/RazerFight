#!/usr/bin/env python3
"""Independent checks of original alpha mask coverage and parallax clipping.
Not a GPU or Rust runtime test. Older Halloween assets are explicitly reconstructed aliases.
"""
import hashlib,json,math,xml.etree.ElementTree as ET
from pathlib import Path
from PIL import Image,ImageChops
R=Path(__file__).resolve().parents[1];A=R/'assets'
def load(p):return json.loads((R/p).read_text())
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
d=load('assets/data/live_arenas.json');q=load('analysis/live_arenas_report.json');r=load('analysis/vfx_preview18_report.json');a=d['dojo_hw22'];l=q['locations']['dojo_hw22'];m=a['mask'];t=q['textures'];assert a['layered'] and a['complete'] and l['mask_implemented'] and l['images']==[24,24] and not l['missing'];assert len(r['restored_static_images'])==9
layers=ET.parse(R/l['config']).getroot().findall('Layer');e=layers[4][0];assert e.tag=='SpriteMask' and m['source_attrs']==e.attrib and m['factor']==float(layers[4].get('Factor'))
for k,v in [('X','x'),('Y','y'),('Width','w'),('Height','h')]:assert float(e.get(k))==m[v]
tex=t[Path(m['file']).stem];assert tex['texture']=='dojo_hw22_studio' and tex['frames']['mask']['rect']==m['source_rect'];assert sha(A/m['file'])==tex['sha256']
im=Image.open(A/m['file']).crop(m['source_rect']).getchannel('A');assert list(im.size)==m['size']==[409,490];expected=im.point(lambda p:255 if p>=m['cutoff'] else 0);assert m['cutoff']==128
covered=Image.new('L',im.size);pixel_count=0
for x,y,b,c in m['rects']:
 assert 0<=x<b<=im.width and 0<=y<c<=im.height
 assert covered.crop((x,y,b,c)).getbbox() is None,'overlap'
 covered.paste(255,(x,y,b,c));pixel_count+=(b-x)*(c-y)
assert ImageChops.difference(covered,expected).getbbox() is None and pixel_count==r['mask']['opaque_pixels']==90967 and len(m['rects'])==421
objects=[o for o in a['objects'] if o.get('masked_inside')];assert len(objects)==6
assert {o['name'] for o in objects}=={'studio','camera','chair','diffuser','lamp_1','lamp_2'}
for n,k in r['new_textures'].items():
 v=t[k];assert v['texture']==n and sha(A/v['file'])==v['sha256']
for li,ei,n,texname in r['restored_static_images']:
 o=next(o for o in a['objects'] if [o['layer'],o['index']]==[li,ei]);assert o['name']==n and o['texture']==texname and o['source_attrs']==layers[li][ei].attrib and 'reconstructed' in o['binding_evidence'];assert o['frames']==[t[Path(o['file']).stem]['frames'][n]['rect']]
for n in ('bg','dojo'):
 o=next(o for o in a['objects'] if o['name']==n);assert o['texture']=='dojo_hw22_main' and o['frames']==[t[Path(o['file']).stem]['frames'][n]['rect']]
# Independently model intersections and atlas coordinates for a wide camera range.
def clip(o,cam):
 w,h=abs(o['w']),abs(o['h']);x=o['x']-cam*o['factor'];y=-o['y'];l=x-w/2;r=x+w/2;b=y-h/2;top=y+h/2;ml=m['x']-cam*m['factor']-m['w']/2;mt=-m['y']+m['h']/2;tw,th=o['atlas_size'];ax,ay,bx,by=o['frames'][0];area=0
 for u,v,uu,vv in m['rects']:
  x0=max(l,ml+u*m['w']/m['size'][0]);x1=min(r,ml+uu*m['w']/m['size'][0]);y0=max(b,mt-vv*m['h']/m['size'][1]);y1=min(top,mt-v*m['h']/m['size'][1]);
  if x0>=x1 or y0>=y1:continue
  area+=(x1-x0)*(y1-y0)
  for px,py in ((x0,y0),(x1,y1)):
   dx=(px-l)/w;dy=(top-py)/h
   assert -1e-8<=dx<=1+1e-8 and -1e-8<=dy<=1+1e-8
   U=(ax+(bx-ax)*dx)/tw;V=(ay+(by-ay)*dy)/th
   assert ax/tw-1e-8<=U<=bx/tw+1e-8 and ay/th-1e-8<=V<=by/th+1e-8
 assert area<=min(w*h,pixel_count*m['w']*m['h']/(m['size'][0]*m['size'][1]))+1e-6
 return area
checks=0;varying=0
for o in objects:
 assert o['source_attrs']['MaskInteraction']=='VisibleInsideMask' and o['atlas_size']==t[Path(o['file']).stem]['size']
 values=[clip(o,cam) for cam in range(-520,521,10)];assert max(values)>0;varying+=int(max(values)-min(values)>1e-6);checks+=len(values)
assert varying>=1
s=(R/'src/live_arenas.rs').read_text();assert 'mask_geometry(o,mask,camera,y_adjust)' in s and 'state.last_camera!=Some(camera)' in s and 'Mesh::ATTRIBUTE_UV_0,uvs' in s and 'texture:Some(texture.clone())' in s and 'Without<LiveMaskPart>' in s
assert 'python tools/verify_vfx_preview18.py' in (R/'.github/workflows/build.yml').read_text()
assert len(r['remaining_vfx'])==11 and len(load('analysis/vfx_preview17_report.json')['unresolved_top_level'])==11
print(f'OK: exact original 409x490 alpha mask, {len(m["rects"])} disjoint rectangles, {pixel_count} covered pixels; six masked objects, {checks} camera/object geometry cases; nine reconstructed static images, two exact local atlas corrections. GPU and Rust runtime not exercised.')
