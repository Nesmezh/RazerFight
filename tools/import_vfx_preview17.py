#!/usr/bin/env python3
"""Targeted source-backed VFX repair. Retains missing/ambiguous assets rather than inventing art.
Run on Preview16 data with the original user APK. No APK required at build time.
"""
import argparse, hashlib, json, math, re, struct, zipfile
import xml.etree.ElementTree as ET
from pathlib import Path
from probe import unpack
from serial import objects
from import_apk import named
from import_ui import texture
from import_live_arenas import num, rgb, natural, norm
R=Path(__file__).resolve().parents[1]; A=R/'assets'
def load(p): return json.loads((R/p).read_text())
def save(p,d,pretty=False): (R/p).write_text(json.dumps(d,ensure_ascii=False,indent=2 if pretty else None,separators=None if pretty else (',',':'))+'\n')
def sha(b): return hashlib.sha256(b).hexdigest()
def main(apk):
 d=load('assets/data/live_arenas.json');q=load('analysis/live_arenas_report.json');T=q['textures'];L=q['locations'];
 requested={'road_light','road_pink_leaves','cave_atlas_layer4_low','drop_low','drop2_low'}
 imported={}
 with zipfile.ZipFile(apk) as z:
  for b in load('analysis/bundle_catalog.json'):
   names=requested.intersection(b.get('textures',[]))-set(imported)
   if not names:continue
   parts=unpack(z.read(b['name']));res={k.decode():v for k,v in parts if k.endswith((b'.resource',b'.resS'))}
   for cab,raw in parts:
    if cab.endswith((b'.resource',b'.resS')):continue
    obs=list(objects(raw));tx={p:(named(v)[0],v) for p,c,v in obs if c==28 and named(v)[0] in names}
    for ti,(n,rawtex) in tx.items():
     im,fmt=texture(rawtex,res);w,h=im.size;frames={}
     for pid,c,v in obs:
      if c!=213:continue
      sn,p=named(v)
      if len(v)<p+112:continue
      fi,tid=struct.unpack_from('<iq',v,p+100)
      if fi!=0 or tid!=ti:continue
      rect=struct.unpack_from('<4f',v,p)
      if not all(math.isfinite(x) and abs(x-round(x))<.01 for x in rect):continue
      x,y,sw,sh=map(round,rect)
      if x>=0 and y>=0 and sw>0 and sh>0 and x+sw<=w and y+sh<=h:frames[sn]={'rect':[x,h-y-sh,x+sw,h-y],'sprite_id':pid}
     assert frames,(n,b['name'])
     key=sha((b['name']+'|'+cab.decode()+'|'+str(ti)).encode())[:24];file='live_arenas/'+key+'.png';im.save(A/file,compress_level=2)
     T[key]={'texture':n,'source':b['name'],'bundle':True,'cab':cab.decode(),'texture_id':ti,'size':[w,h],'frames':frames,'file':file,'sha256':sha((A/file).read_bytes()),'format':fmt};imported[n]=key
 assert requested==set(imported),(requested,imported)
 def ref(tex,sprite,sequence=False):
  matches=[(k,v) for k,v in T.items() if v['texture']==tex]; assert len(matches)==1,(tex,len(matches));k,v=matches[0]
  fs=[f['rect'] for n,f in sorted(v['frames'].items(),key=lambda x:natural(x[0])) if n.startswith(sprite+'_')] if sequence else [v['frames'][sprite]['rect']]
  assert fs,(tex,sprite);return {'file':v['file'],'frames':fs,'texture':tex}
 def row(l,e,li,ei,front,art):
  speed=e.find('Speed');wrap={c.tag:[num(c,'Min'),num(c,'Max')] for c in e if c.tag in ('ReappearX','ReappearY')}
  curves={c.tag:{'offset':num(c,'Offset'),'points':[[num(p,'Period'),num(p,'Value'),num(p,'Ease')] for p in c.findall('Point')]} for c in e if c.tag in ('Transparency','OscillationX','OscillationY','Rotation')}
  return {'name':e.get('ClassName'),'tag':e.tag,'layer':li,'index':ei,'factor':num(l,'Factor'),'front':front,'scaling':l.get('Scaling',l.get('caling','0')),'x':num(e,'X'),'y':num(e,'Y'),'w':num(e,'Width'),'h':num(e,'Height'),'color':rgb(e.get('Color')),'flip_x':e.get('FlipX')=='1','flip_y':e.get('FlipY')=='1','source_attrs':dict(e.attrib),'atlas':l.get('Atlas',''),**art,'curves':curves,'velocity':[num(speed,'X'),num(speed,'Y')] if speed is not None else [0,0],'wrap_x':wrap.get('ReappearX'),'wrap_y':wrap.get('ReappearY'),'frame_speed':num(e,'Speed',3),'frame_offset':num(e,'Offset'),'pause':num(e,'Pause'),'hide_paused':e.get('HidePaused')=='1','frame_start':int(num(e,'FrameStart'))}
 fixed=[]
 for loc,li,ei,tex,sprite,confidence in [('haloween_dojo',2,3,'haloween_dojo_atlas_layer3','light_left','exact sprite name in same location'),('haloween_dojo',2,4,'haloween_dojo_atlas_layer3','light_right','exact sprite name in same location'),('road',4,0,'road_light','light','exact sprite name in road atlas'),('road',5,26,'road_pink_leaves','road_pink_leaves','reconstructed name alias; original pink-leaf art')]:
  a=d[loc];rep=L[loc];layers=ET.parse(R/rep['config']).getroot().findall('Layer');l=layers[li];e=l[ei];front=any(c.tag=='ModelsViewer' for j,ll in enumerate(layers) for k,c in enumerate(ll) if (j,k)<(li,ei));o=row(l,e,li,ei,front,ref(tex,sprite));o['standalone_overlay']=True;o['binding_evidence']=confidence
  missing=[m for m in rep['missing'] if m[:3]==[li,ei,'SimpleEffect']];assert len(missing)==1;rep['missing'].remove(missing[0]);rep['effects'][0]+=1;a['objects'].append(o);a['objects'].sort(key=lambda o:(o['layer'],o['index']));fixed.append({'location':loc,'layer':li,'index':ei,'xml_name':o['name'],'texture':tex,'sprite':sprite,'evidence':confidence})
 # Recover every child from the three cave chains. Keep hierarchy separate from the top-level counters.
 a=d['cave'];rep=L['cave'];layers=ET.parse(R/rep['config']).getroot().findall('Layer');nested=[]
 for li,ei in [(1,0),(1,1),(3,0)]:
  l=layers[li];e=l[ei];idx=next(i for i,o in enumerate(a['objects']) if (o['layer'],o['index'])==(li,ei));parent=a['objects'][idx]
  assert e.get('EndAnimChildLaunch')=='1' and parent['name']=='cave_drop'
  child=e.find('SimpleEffect');assert child is not None
  ch=row(l,child,li,ei,parent['front'],ref('cave_atlas_layer4_low',child.get('ClassName')));ch['trigger']={'parent':idx,'event':'end_animation'};ch['source_path']=[li,ei,0];ch['standalone_overlay']=True
  assert ch['velocity'][1]<0 and ch['wrap_y'];childidx=len(a['objects'])+len(nested);nested.append(ch)
  grand=child.find('SimpleEffect')
  if grand is not None:
   assert child.get('ReappearChildLaunch')=='1';name=grand.get('ClassName');g=row(l,grand,li,ei,parent['front'],ref(name+'_low',name,True));g['trigger']={'parent':childidx,'event':'reappear_y'};g['source_path']=[li,ei,0,0];g['standalone_overlay']=True;nested.append(g)
 assert len(nested)==5;a['nested_effects']=nested
 rep['nested_effects']={'resolved':5,'total':5,'timing':'reconstructed from XML EndAnimChildLaunch/ReappearChildLaunch and source frame counts; not original controller code'};rep['unsupported']=[x for x in rep['unsupported'] if x[2]!='nested effect trigger']
 # ComboSphere3 is a real config subtype; the exact original effect-controller binding is absent.
 # Use the same named Sphere3 family (shared model) as an explicitly reconstructed visual fallback.
 v=load('assets/data/vfx18.json');vr=load('analysis/vfx18_report.json');v['magic']['ComboSphere3']=dict(v['magic']['Sphere3']);vr['magic']=v['magic'];vr['reconstructed_bindings']={'ComboSphere3':{'basis':'Subtype name and shared mdl_acid_cloud model with Sphere3; exact controller not recovered','mapping':v['magic']['ComboSphere3']}}
 save('assets/data/vfx18.json',v);save('analysis/vfx18_report.json',vr,True);save('assets/data/live_arenas.json',d);save('analysis/live_arenas_report.json',q,True)
 save('analysis/vfx_preview17_report.json',{'fixed_top_level':fixed,'nested_cave':rep['nested_effects'],'new_textures':imported,'unresolved_top_level':[{'location':loc,'entry':x} for loc,r in L.items() for x in r['missing'] if x[2]=='SimpleEffect'],'magic_binding':vr['reconstructed_bindings'],'limitations':['Original trigger/controller timing not recovered','Pink_leafs alias and ComboSphere3 mapping reconstructed','No original named assets identified for remaining effects','SpriteMask, Unity shaders and original particle controllers not implemented']},True)
 print('Recovered',len(fixed),'top-level effects,',len(nested),'nested records,',len(imported),'source textures; remaining',sum(x['effects'][1]-x['effects'][0] for x in L.values()))
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('--apk',type=Path,required=True);main(p.parse_args().apk)
