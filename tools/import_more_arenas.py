#!/usr/bin/env python3
"""Recover static background images from original Unity Sprite rects and location XML.
No replacement art; unknown/ambiguous assets are recorded. The composite is a
center-camera still, not a reconstruction of moving effects or foreground layers.
"""
import argparse,collections,hashlib,json,math,struct,zipfile,xml.etree.ElementTree as ET
from pathlib import Path
from PIL import Image
from probe import unpack
from serial import objects
from import_apk import named
from import_ui import texture
R=Path(__file__).resolve().parents[1]
# In the mod, these legacy road atlas names refer to the split original textures.
ALIASES={'road_layers': {'background_1':'road_bg','layer0_1':'road_atlas_layer0','layer1_1':'road_atlas_layer1','layer2_1':'road_atlas_layer2'}}
# No Atlas field in these old mod files; limit by original texture identity.
PREFIX={'dojo_hw22':('dojo_hw22_',),'ritual_battle_raid':('ritual_battle_',),'bamboo_grove_old':('bamboo_grove_',)}

def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def number(x,k,d=0):return float(x.get(k,d))
def base(t):return t.lower().removesuffix('_low')
def run(apk,only=None):
 cfg={p.parent.name:p for p in (R/'source_data/config/locations').glob('*/*.xml')}; manifest_path=R/'assets/data/arenas.json'; manifest=json.loads(manifest_path.read_text()); report_path=R/'analysis/arena_coverage_13.json'; prev=json.loads(report_path.read_text()) if report_path.exists() else {'added':{}}
 original={k:v for k,v in manifest.items() if k not in prev['added']}; targets=sorted(set(cfg)-set(original)); report={'original':sorted(original),'added':{},'missing':{},'errors':[]}; specs={}; wanted_names=set();wanted_atlases=set()
 if only:
  targets=[loc for loc in targets if loc in only];report['added']=dict(prev.get('added',{}));report['missing']=dict(prev.get('missing',{}));report['errors']=list(prev.get('errors',[]))
  for loc in targets:report['added'].pop(loc,None);report['missing'].pop(loc,None)
 for loc in targets:
  root=ET.parse(cfg[loc]).getroot(); specs[loc]=[]
  for li,layer in enumerate(root.findall('Layer')):
   if layer.find('ModelsViewer') is not None:break
   atlas=layer.get('Atlas','');factor=number(layer,'Factor',0.1)
   for im in [*layer.findall('Image'),*(e for e in layer.findall('SimpleEffect') if e.get('Type')=='Picture' and e.get('PictureLocation')=='local')]:
    name=im.get('ClassName','');w=number(im,'Width');h=number(im,'Height');
    if not name or not w>0 or not h>0 or name.lower().startswith(('pixel','pix')):continue
    wanted_names.add(name);wanted_atlases.add(base(atlas));specs[loc].append({'layer':li,'factor':factor,'atlas':atlas,'name':name,'x':number(im,'X'),'y':number(im,'Y'),'w':w,'h':h,'color':im.get('Color'),'flip_x':im.get('FlipX')=='1','flip_y':im.get('FlipY')=='1'})
 # Index exact sprite rectangles, using the original serialized object metadata.
 catalog=json.loads((R/'analysis/bundle_catalog.json').read_text()); apk_report=json.loads((R/'analysis/apk_report.json').read_text()); sources=[]
 for b in catalog:
  if b.get('class_counts',{}).get('213') and any(base(t) in wanted_atlases or any(base(t).startswith(p) for ps in PREFIX.values() for p in ps) or any(base(t)==base(alias) for mapping in ALIASES.values() for alias in mapping.values()) for t in b.get('textures',[])):sources.append((b['name'],True))
 for t in apk_report['textures']:
  if base(t['name']) in wanted_atlases or any(base(t['name']).startswith(p) for ps in PREFIX.values() for p in ps):sources.append((t['source'],False))
 sources=list(dict.fromkeys(sources)); index=collections.defaultdict(list)
 def entries(z,src,bundle):
  parts=unpack(z.read(src)) if bundle else [(b'',z.read(src))];res={k.decode():v for k,v in parts if k.endswith((b'.resource',b'.resS'))}
  for cab,raw in parts:
   if cab.endswith((b'.resource',b'.resS')):continue
   yield cab.decode(),list(objects(raw)),res
 with zipfile.ZipFile(apk) as z:
  for src,bundle in sources:
   try:
    for cab,objs,res in entries(z,src,bundle):
     tex={pid:named(d)[0] for pid,c,d in objs if c==28}
     for pid,c,d in objs:
      if c!=213:continue
      n,p=named(d)
      if n not in wanted_names:continue
      fi,ti=struct.unpack_from('<iq',d,p+100)
      if fi!=0 or ti not in tex:continue
      rect=struct.unpack_from('<4f',d,p)
      if not all(math.isfinite(a) and abs(a-round(a))<.01 for a in rect):continue
      index[n].append({'source':src,'bundle':bundle,'cab':cab,'pid':pid,'texture_id':ti,'texture':tex[ti],'rect':list(map(round,rect))})
   except Exception as e:report['errors'].append([src,str(e)])
  chosen=collections.defaultdict(list);missing=collections.defaultdict(list)
  for loc,ims in specs.items():
   for im in ims:
    atlas=im['atlas'];name=im['name'];candidates=index[name]; alias=ALIASES.get(atlas,{}).get(name,atlas)
    if alias: c=[v for v in candidates if base(v['texture'])==base(alias)]
    elif loc in PREFIX:c=[v for v in candidates if any(base(v['texture']).startswith(p) for p in PREFIX[loc])]
    else:c=[]
    if not c:missing[loc].append([im['layer'],atlas,name]);continue
    # Prefer low original assets to keep package and GPU cost small; choose
    # exact aspect ratio and original archive's first occurrence on ties.
    def score(v):
     _,_,w,h=v['rect'];return (abs(math.log(max(w/h,1e-8)/(im['w']/im['h']))),not v['texture'].endswith('_low'),v['source'],v['pid']) if w>0 and h>0 else (999,True,'',0)
    v=min(c,key=score);chosen[loc].append((im,v))
  requests=collections.defaultdict(list)
  for loc,rows in chosen.items():
   for i,(im,v) in enumerate(rows):requests[v['source'],v['bundle']].append((loc,i,v))
  decoded={}
  for (src,bundle),reqs in requests.items():
   try:
    for cab,objs,res in entries(z,src,bundle):
     todo=[(loc,i,v) for loc,i,v in reqs if v['cab']==cab];tex={pid:d for pid,c,d in objs if c==28};cache={}
     for loc,i,v in todo:
      try:
       ti=v['texture_id']
       if ti not in cache:cache[ti]=texture(tex[ti],res)[0]
       img=cache[ti];x,y,w,h=v['rect'];assert x>=0 and y>=0 and w>0 and h>0 and x+w<=img.width and y+h<=img.height
       crop=img.crop((x,img.height-y-h,x+w,img.height-y));crop.thumbnail((1024,1024),Image.Resampling.LANCZOS);decoded[loc,i]=crop
      except Exception as e:report['errors'].append([loc,v['texture'],str(e)])
   except Exception as e:report['errors'].append([src,str(e)])
 # Bake center-camera backgrounds only from matched source images, honoring XML position/scale.
 # Do not publish a location with no meaningful large base image or a missing initial background.
 for loc,rows in chosen.items():
  valid=[(i,im,v) for i,(im,v) in enumerate(rows) if (loc,i) in decoded];
  if not valid:continue
  # Width / height are original world units; use center view, preserve layers.
  root=ET.parse(cfg[loc]).getroot(); W=1536;H=512;scale=.5
  first_layer=min(im['layer'] for _,im,_ in valid);first_requested=min((im['layer'] for im in specs[loc]),default=0)
  # Don't treat isolated overlays as full backgrounds, especially if the actual base is absent.
  if first_layer!=first_requested or not any(im['w']*im['h']>=130000 for _,im,_ in valid):continue
  # Require meaningful visible coverage before accepting; transparent pixels remain transparent.
  canvas=Image.new('RGBA',(int(W*scale),int(H*scale)),(0,0,0,0));used=[]
  for i,im,v in valid:
   crop=decoded[loc,i];w=max(1,round(im['w']*scale));h=max(1,round(im['h']*scale));crop=crop.resize((w,h),Image.Resampling.LANCZOS)
   if im['flip_x']:crop=crop.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
   if im['flip_y']:crop=crop.transpose(Image.Transpose.FLIP_TOP_BOTTOM)
   if im['color'] and im['color'].lower()=='0x000000':continue # tinted geometry not reconstructed here
   x=round((W/2+im['x']-im['w']/2)*scale);y=round((H/2+im['y']-im['h']/2)*scale)
   canvas.alpha_composite(crop,(x,y));used.append({**im,**v})
  alpha=canvas.getchannel('A');coverage=sum(alpha.histogram()[128:])/(canvas.width*canvas.height)
  if coverage<0.50:continue
  dest=R/'assets/arenas'/f'{loc}.png';canvas.save(dest,compress_level=3)
  manifest[loc]={'file':str(dest.relative_to(R/'assets')),'width':W,'height':H,'y':0,'factor':0.1}
  report['added'][loc]={'file':manifest[loc]['file'],'sha256':sha(dest),'source_config':str(cfg[loc].relative_to(R)),'config_sha256':sha(cfg[loc]),'layers':used,'unresolved':missing[loc],'opaque_fraction':coverage,'mode':'static_center_composite'}
 for loc in targets:
  if loc not in report['added']:report['missing'][loc]={'unresolved':missing[loc],'matched_images':len(chosen[loc]),'reason':'No verified, sufficiently complete base background'};manifest.pop(loc,None)
 manifest_path.write_text(json.dumps(manifest,ensure_ascii=False,separators=(',',':')));report_path.write_text(json.dumps(report,ensure_ascii=False,indent=2));print('original',len(original),'added',len(report['added']),'total',len(manifest),'missing',list(report['missing']),'errors',len(report['errors']))
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('--apk',type=Path,required=True);p.add_argument('--only',nargs='+');a=p.parse_args();run(a.apk,a.only)
