#!/usr/bin/env python3
"""Import original SF2 UI Sprite rects and item images from supplied APK, no Unity runtime."""
import collections, hashlib, io, json, math, re, struct, sys, zipfile
from pathlib import Path
from PIL import Image
from probe import unpack
from serial import objects
from import_apk import named
from egl import decode
R=Path(__file__).resolve().parents[1]
OUT=R/'assets/original_ui'; OUT.mkdir(parents=True,exist_ok=True)
UI={'MenuButtons','CommonButtons','CommonScrolls','TopPanel','ShopPieces','ShopButtons1','ShopButtons2','SlidersSettings','ProfilePieces','Attributes','ParametersBar','DifficultyBars','MiscSprites','DialogScroll','DialogStripes','FightPause','FightUI','FightButtons','Hints','Logo','Preloader','Map0','RaidMap','BattleBtnStartBase','BattleBtnStartActive','BattleBtnStartPressed','BattleBtnStartLock','BattleBtnStartLockActive','Background_left','VSScreen','VS_Fon','UnknownItems'}
items=json.loads((R/'assets/data/content.json').read_text())['items']; wanted={i['attrs'].get('Image','') for i in items}; wanted.discard('')
manifest={}; errors=[]; counts=collections.Counter(); itemkeys={}
def safe(n):
 return re.sub(r'[^A-Za-z0-9_.-]','_',n)
def save(name,img,source,meta,rank,key=None):
 if name in manifest and manifest[name]['rank']>=rank:return
 file=safe(name)+'.png'; path=OUT/file;img.save(path)
 manifest[name]={'file':'original_ui/'+file,'source':source,'size':list(img.size),'sha256':hashlib.sha256(path.read_bytes()).hexdigest(),'rank':rank,**meta}
 if key: itemkeys[key]=name

def texture(d,resources):
 n,p=named(d); _,_,w,h,size,_,fmt,_=struct.unpack_from('<8I',d,p); inline=struct.unpack_from('<I',d,p+92)[0]
 if not (0<w<=8192 and 0<h<=8192):raise ValueError((w,h))
 buf=None
 # Unity's platform blob can change the location of the image-data length.
 for q in (p+92,p+84):
  inline=struct.unpack_from('<I',d,q)[0]
  if inline==size and q+4+size<=len(d):buf=d[q+4:q+4+size];break
  if inline!=0 or q+20>len(d):continue
  off,sz,ln=struct.unpack_from('<QII',d,q+4)
  if sz!=size or q+20+ln>len(d):continue
  k=d[q+20:q+20+ln].decode(errors='replace').rstrip('\0').split('/')[-1]
  if k in resources and off+sz<=len(resources[k]):buf=resources[k][off:off+sz];break
 if buf is None:raise ValueError('texture size mismatch')
 if fmt==4:return Image.frombytes('RGBA',(w,h),buf[:w*h*4]).transpose(Image.Transpose.FLIP_TOP_BOTTOM),fmt
 if fmt==3:return Image.frombytes('RGB',(w,h),buf[:w*h*3]).convert('RGBA').transpose(Image.Transpose.FLIP_TOP_BOTTOM),fmt
 return decode(buf,w,h,fmt),fmt

def scan(raw,source,resources):
 objs=list(objects(raw)); tex={p:(named(d)[0],d) for p,c,d in objs if c==28}; cache={}
 for pid,cl,d in objs:
  if cl!=213:continue
  try:
   n,p=named(d); key=n.rsplit('.',1)[-1]; base=n.split('.')[0]; isui=base.removesuffix('_low') in UI or base.startswith('BattleBtn'); ik=key if key in wanted else n if n in wanted else None
   if not isui and not ik:continue
   fi,ti=struct.unpack_from('<iq',d,p+100)
   if fi!=0 or ti not in tex:raise ValueError('texture PPtr unresolved')
   tn,td=tex[ti]; rank=1 if tn.lower().endswith('_low') else 2
   outname=n if isui else 'item.'+ik
   if outname in manifest and manifest[outname]['rank']>=rank:continue
   if ti not in cache:cache[ti]=texture(td,resources)
   im,fmt=cache[ti]; rect=struct.unpack_from('<4f',d,p); x,y,w,h=map(round,rect)
   if not all(math.isfinite(v) and abs(v-round(v))<0.01 for v in rect) or not (x>=0 and y>=0 and w>0 and h>0 and x+w<=im.width and y+h<=im.height):raise ValueError(('invalid sprite rect',rect,im.size))
   cropped=im.crop((x,im.height-y-h,x+w,im.height-y))
   save(outname,cropped,source,{'sprite':n,'path_id':pid,'texture_path_id':ti,'texture':tn,'texture_format':fmt,'rect':list(rect),'border':list(struct.unpack_from('<4f',d,p+24))},rank,ik)
   counts['sprite_imports']+=1
  except Exception as e:errors.append([source,locals().get('n','?'),str(e)])

def main(apk):
 with zipfile.ZipFile(apk) as z:
  j=json.loads((R/'analysis/apk_report.json').read_text()); base_sources=sorted({x['source'] for x in j['textures'] if x['source'].startswith('assets/bin') and (x['name'].removesuffix('_low') in UI or x['name'].startswith(('Weapon','BattleBtn')))})
  for src in base_sources:
   try:scan(z.read(src),src,{})
   except Exception as e:errors.append([src,'file',str(e)])
  # Scan all bundles with sprites; no guessed icon mapping.
  for b in json.loads((R/'analysis/bundle_catalog.json').read_text()):
   if not b.get('class_counts',{}).get('213'):continue
   try:
    parts=unpack(z.read(b['name'])); resources={k.decode():v for k,v in parts if k.endswith((b'.resS',b'.resource'))}
    for cab,raw in parts:
     if not cab.endswith((b'.resS',b'.resource')):scan(raw,b['name']+':'+cab.decode(),resources)
   except Exception as e:errors.append([b['name'],'bundle',str(e)])
  # Actual mod overrides are higher precedence than base sprites, retain direct PNG bytes.
  pre='assets/sfml_data/mod/UI/'
  for n in z.namelist():
   if not n.startswith(pre) or not n.endswith(('.png','.toml')):continue
   data=z.read(n); rel=n[len(pre):]; dst=R/'source_data/original_ui'/rel;dst.parent.mkdir(parents=True,exist_ok=True);dst.write_bytes(data);counts['direct_mod_files']+=1
   if not n.endswith('.png'):continue
   name=Path(n).stem; isitem=rel.startswith('items/'); outname='item.'+name if isitem else name if rel.startswith('Atlases/') else 'mod.'+rel.replace('/','.').removesuffix('.png')
   im=Image.open(io.BytesIO(data)).convert('RGBA');save(outname,im,n,{'original_png_sha256':hashlib.sha256(data).hexdigest()},3,name if isitem and name in wanted else None)
  for i in items:
   image=i['attrs'].get('Image','')
   if 'item.'+image in manifest:itemkeys[image]='item.'+image
   elif image in manifest:itemkeys[image]=image
 result={'sprites':manifest,'item_images':{k:manifest[v]['file'] for k,v in itemkeys.items()},'counts':dict(counts),'item_records':len(items),'item_records_with_icon':sum(i['attrs'].get('Image','') in itemkeys for i in items),'missing_item_images':sorted(wanted-itemkeys.keys()),'errors':errors}
 (R/'analysis/ui_import_report.json').write_text(json.dumps(result,ensure_ascii=False,indent=2));(R/'assets/data/ui_icons.json').write_text(json.dumps(result['item_images'],ensure_ascii=False));print('sprites',len(manifest),'item records with icon',result['item_records_with_icon'],'/',len(items),'errors',len(errors),'counts',counts,flush=True)
if __name__=='__main__':main(sys.argv[1])
