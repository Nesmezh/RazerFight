#!/usr/bin/env python3
"""Extract original texture/Sprite rectangles and arena XML. Runtime timing is reconstructed."""
import argparse,collections,hashlib,json,math,re,struct,zipfile
import xml.etree.ElementTree as ET
from pathlib import Path
from probe import unpack
from serial import objects
from import_apk import named
from import_ui import texture
from import_more_arenas import ALIASES,PREFIX
R=Path(__file__).resolve().parents[1]; A=R/'assets'; OUT=A/'live_arenas'
def norm(s):return s.lower().removesuffix('_low')
def sha(b):return hashlib.sha256(b).hexdigest()
def num(e,k,d=0):
 v=float(e.get(k,d));assert math.isfinite(v);return v
def rgb(s):
 n=int(s or '0xffffff',16);return [(n>>shift&255)/255 for shift in (16,8,0)]
def natural(s):return tuple((0,int(p)) if p.isdigit() else (1,p.lower()) for p in re.split(r'(\d+)',s))
def particle_type(n):
 if 'rain' in n:return 'rain1','rain'
 if 'snow' in n:return 'snow','snow'
 if 'leaf' in n:return ('leafs_red' if 'red' in n else 'leafs_orange' if 'orange' in n else 'leafs_s' if n=='leafs_s' else 'leafs_on'),'leaf'
 if 'smoke' in n:return 'smoke','smoke'
 if 'ash' in n:return n,'ash'
 if 'garbage' in n:return 'garbage_garbage','leaf'
 if 'foliage' in n:return 'garbage_foliage','leaf'
 if 'spark' in n:return n,'spark'
 if 'star' in n:return n,'star'
 return n,'dust'
def main(apk):
 OUT.mkdir(parents=True,exist_ok=True)
 cfg={p.parent.name:p for p in sorted((R/'source_data/config/locations').glob('*/*.xml'))};roots={k:ET.parse(p).getroot() for k,p in cfg.items()}
 wanted={'dojo_atlas_layer3'};prefixes=set()
 for loc,root in roots.items():
  for l in root.findall('Layer'):
   a=l.get('Atlas','');wanted.add(norm(a))
   for e in l.iter():
    n=e.get('ClassName','')
    if e.tag in ('ParticleEffect','NewParticleEffect'):wanted.add(norm(particle_type(n)[0]))
    if e.tag not in ('Image','SimpleEffect'):continue
    if e.get('Type')=='Sequention':wanted.add(norm(n));continue
    if a:
     wanted.add(norm(ALIASES.get(a,{}).get(n,a)))
     if loc=='haloween_dojo' and a.startswith('atlas_layer'):wanted.add(norm('haloween_dojo_'+a))
    else:
     wanted.add(norm(n));prefixes.update(PREFIX.get(loc,()))
     if loc=='road':prefixes.add('road')
 wanted.discard('')
 def relevant(t):return norm(t) in wanted or any(norm(t).startswith(p) for p in prefixes)
 cat=json.loads((R/'analysis/bundle_catalog.json').read_text());ar=json.loads((R/'analysis/apk_report.json').read_text());sources={b['name']:True for b in cat if any(relevant(t) for t in b.get('textures',[]))};sources.update({t['source']:False for t in ar['textures'] if relevant(t['name'])})
 def entries(z,src,bundle):
  parts=unpack(z.read(src)) if bundle else [(b'',z.read(src))];res={k.decode():v for k,v in parts if k.endswith((b'.resource',b'.resS'))}
  for cab,raw in parts:
   if not cab.endswith((b'.resource',b'.resS')):yield cab.decode(),list(objects(raw)),res
 candidates=collections.defaultdict(list);errors=[];used={}
 with zipfile.ZipFile(apk) as z:
  for src,bundle in sorted(sources.items()):
   try:
    for cab,objs,res in entries(z,src,bundle):
     tex={pid:(named(d)[0],d) for pid,c,d in objs if c==28 and relevant(named(d)[0])};spr=collections.defaultdict(dict)
     for pid,c,d in objs:
      if c!=213:continue
      n,p=named(d)
      if len(d)<p+112:continue
      fi,ti=struct.unpack_from('<iq',d,p+100)
      if fi!=0 or ti not in tex:continue
      rect=struct.unpack_from('<4f',d,p)
      if not all(math.isfinite(v) and abs(v-round(v))<.01 for v in rect):continue
      x,y,w,h=map(round,rect)
      if x>=0 and y>=0 and w>0 and h>0:spr[ti][n]=([x,y,w,h],pid)
     for ti,(n,d) in tex.items():
      _,p=named(d);_,_,w,h,*_=struct.unpack_from('<8I',d,p)
      if not 0<w<=8192 or not 0<h<=8192:continue
      frames={k:{'rect':[x,h-y-sh,x+sw,h-y],'sprite_id':pid} for k,((x,y,sw,sh),pid) in spr[ti].items() if x+sw<=w and y+sh<=h}
      candidates[norm(n)].append(dict(texture=n,source=src,bundle=bundle,cab=cab,texture_id=ti,size=[w,h],frames=frames))
   except Exception as e:errors.append([src,str(e)])
  print('Indexed',len(candidates),'texture identities',flush=True)
  def rank(v):return (not v['texture'].lower().endswith('_low'),v['size'][0]*v['size'][1],v['source'],v['texture_id'])
  def exact(n):return sorted(candidates.get(norm(n),[]),key=rank)
  def ref(v,frames):
   key=sha((v['source']+'|'+v['cab']+'|'+str(v['texture_id'])).encode())[:24];used[key]=v;return {'file':'live_arenas/'+key+'.png','frames':frames,'texture':v['texture']}
  def image_for(loc,a,n):
   if n.lower().startswith(('pixel','pix')):return {'file':None,'frames':[],'texture':'solid_xml'}
   opts=exact(ALIASES.get(a,{}).get(n,a)) if a else exact(n)
   if loc=='haloween_dojo' and a.startswith('atlas_layer'):opts+=exact('haloween_dojo_'+a)
   if not a:
    ps=(*PREFIX.get(loc,()),*(['road'] if loc=='road' else []));opts+= [v for k,vs in candidates.items() if any(k.startswith(p) for p in ps) for v in vs]
    if n.startswith('dojo_floor_') or (loc=='ritual_battle_raid' and n in ('left_wall','right_wall')):opts+=exact('dojo_atlas_layer3')
   matches=[(v,f) for v in opts for sn,f in v['frames'].items() if sn==n or sn==a+'.'+n]
   if matches:
    v,f=min(matches,key=lambda vf:rank(vf[0]));return ref(v,[f['rect']])
   if not a or norm(a)==norm(n):
    for v in exact(n):
     if not v['frames']:return ref(v,[[0,0,*v['size']]])
   return None
  def sequence(n):
   for v in exact(n):
    frames=[f['rect'] for sn,f in sorted(v['frames'].items(),key=lambda sf:natural(sf[0])) if sn==n or sn.startswith(n+'_') or sn.startswith(n+'.')]
    if frames:return ref(v,frames)
   return None
  def particle(n):
   tn,kind=particle_type(n)
   for v in exact(tn):
    frames=[f['rect'] for _,f in sorted(v['frames'].items(),key=lambda sf:natural(sf[0]))] or [[0,0,*v['size']]]
    return {**ref(v,frames),'kind':kind,'texture_mapping':'exact name' if tn==n else 'reconstructed alias'}
   return {'file':None,'frames':[],'kind':kind,'texture_mapping':'procedural approximation','texture':'procedural'}
  result={};report={};counts=collections.Counter()
  for loc,root in roots.items():
   rows=[];missing=[];mask=False;front=False;total_images=resolved_images=total_fx=resolved_fx=emit=0;unsupported=[];missing_back=0
   for li,l in enumerate(root.findall('Layer')):
    atlas=l.get('Atlas','');factor=num(l,'Factor');scaling=l.get('Scaling',l.get('caling','0'))
    for ei,e in enumerate(l):
     if e.tag=='ModelsViewer':front=True;continue
     if e.tag=='SpriteMask':mask=True;unsupported.append([li,ei,'SpriteMask']);continue
     if e.tag not in ('Image','SimpleEffect','ParticleEffect','NewParticleEffect'):continue
     n=e.get('ClassName','');isfx=e.tag=='SimpleEffect';isparticle=e.tag in ('ParticleEffect','NewParticleEffect');counts[e.tag]+=1
     if e.get('MaskInteraction'):mask=True
     base={'name':n,'tag':e.tag,'layer':li,'index':ei,'factor':factor,'front':front,'scaling':scaling,'x':num(e,'X'),'y':num(e,'Y'),'w':num(e,'Width'),'h':num(e,'Height'),'color':rgb(e.get('Color')),'flip_x':e.get('FlipX')=='1','flip_y':e.get('FlipY')=='1','source_attrs':dict(e.attrib),'atlas':atlas}
     if isparticle:
      emit+=1;rows.append({**base,**particle(n)});continue
     if isfx:total_fx+=1
     else:total_images+=1
     art=sequence(n) if isfx and e.get('Type')=='Sequention' else image_for(loc,atlas,n)
     if art is None:
      missing.append([li,ei,e.tag,atlas,n]);missing_back+=int(not isfx and not front);continue
     if isfx:resolved_fx+=1
     else:resolved_images+=1
     if e.find('SimpleEffect') is not None:unsupported.append([li,ei,'nested effect trigger'])
     curves={c.tag:{'offset':num(c,'Offset'),'points':[[num(p,'Period'),num(p,'Value'),num(p,'Ease')] for p in c.findall('Point')]} for c in e if c.tag in ('Transparency','OscillationX','OscillationY','Rotation')}
     speed=e.find('Speed');wrap={c.tag:[num(c,'Min'),num(c,'Max')] for c in e if c.tag in ('ReappearX','ReappearY')}
     rows.append({**base,**art,'curves':curves,'velocity':[num(speed,'X'),num(speed,'Y')] if speed is not None else [0,0],'wrap_x':wrap.get('ReappearX'),'wrap_y':wrap.get('ReappearY'),'frame_speed':num(e,'Speed',3),'frame_offset':num(e,'Offset'),'pause':num(e,'Pause'),'hide_paused':e.get('HidePaused')=='1','frame_start':int(num(e,'FrameStart'))})
   layered=total_images>0 and missing_back==0 and not mask and any(r['tag']=='Image' and not r['front'] and abs(r['w']*r['h'])>=100000 and r['file'] for r in rows)
   complete=layered and total_images==resolved_images
   result[loc]={'color':rgb(root.get('Color')),'width':num(root,'Width',1536),'height':num(root,'Height',512),'floor':num(root,'Floor',78),'wall':num(root,'Wall',0),'complete':complete,'layered':layered,'objects':rows}
   report[loc]={'config':str(cfg[loc].relative_to(R)),'sha256':sha(cfg[loc].read_bytes()),'layers':len(root.findall('Layer')),'images':[resolved_images,total_images],'effects':[resolved_fx,total_fx],'emitters':emit,'missing':missing,'unsupported':unsupported,'masked':mask,'complete':complete,'layered':layered}
  requests=collections.defaultdict(dict)
  for key,v in used.items():requests[v['source'],v['bundle']][v['cab'],v['texture_id']]=(key,v)
  decoded={}
  for (src,bundle),req in sorted(requests.items()):
   try:
    for cab,objs,res in entries(z,src,bundle):
     for pid,c,d in objs:
      if c!=28 or (cab,pid) not in req:continue
      key,v=req[cab,pid]
      try:
       img,fmt=texture(d,res);assert list(img.size)==v['size'];path=OUT/(key+'.png');img.save(path,compress_level=2);decoded[key]={**v,'file':'live_arenas/'+key+'.png','sha256':sha(path.read_bytes()),'format':fmt}
      except Exception as e:errors.append([src,v['texture'],str(e)])
   except Exception as e:errors.append([src,str(e)])
  for loc,a in result.items():
   valid=[]
   for row in a['objects']:
    if row['file'] and Path(row['file']).stem not in decoded:
     report[loc]['missing'].append([row['layer'],row['index'],row['tag'],row['atlas'],row['name'],'decode failed'])
     if row['tag']=='Image':
      a['complete']=False;report[loc]['complete']=False;report[loc]['images'][0]-=1
      if not row['front']:a['layered']=False;report[loc]['layered']=False
     elif row['tag']=='SimpleEffect':report[loc]['effects'][0]-=1
     else:row['file']=None;row['frames']=[];row['texture_mapping']='procedural approximation';valid.append(row)
     continue
    valid.append(row)
   a['objects']=valid
  (A/'data/live_arenas.json').write_text(json.dumps(result,separators=(',',':'),ensure_ascii=False)+'\n')
  (R/'analysis/live_arenas_report.json').write_text(json.dumps({'locations':report,'textures':decoded,'errors':errors,'source_counts':dict(counts),'timing':'reconstructed 60 Hz movement/sequence clock, period seconds, easing and offset conventions unverified; particles reconstructed','source':'user APK'},indent=2,ensure_ascii=False)+'\n')
  print('DONE',len(result),'complete',sum(a['complete'] for a in result.values()),'layered',sum(a['layered'] for a in result.values()),'textures',len(decoded),'images',sum(r['images'][0] for r in report.values()),'fx',sum(r['effects'][0] for r in report.values()),'emit',sum(r['emitters'] for r in report.values()),'errors',len(errors),flush=True)
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('--apk',type=Path,required=True);main(p.parse_args().apk)
