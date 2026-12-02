#!/usr/bin/env python3
"""Import actual Unity UI GameObjects, RectTransforms, script names and sprite references.
Requires the user's original APK. Unity/IL2CPP is never executed. Native animation
and layout state are not decoded by this importer."""
import collections, hashlib, io, json, re, struct, sys, zipfile
import xml.etree.ElementTree as ET
from pathlib import Path
from PIL import Image, ImageChops
from serial import objects
from import_apk import named
from import_ui import texture
from probe import unpack
R=Path(__file__).resolve().parents[1]
sha=lambda b:hashlib.sha256(b).hexdigest()
def read(path):return json.loads((R/path).read_text())
def write(path,data):
 p=R/path;p.parent.mkdir(parents=True,exist_ok=True);p.write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n')
def pptr(b,at):return list(struct.unpack_from('<iq',b,at))
def unpack_rect(d):
 go=pptr(d,0); rot=list(struct.unpack_from('<4f',d,12)); pos=list(struct.unpack_from('<3f',d,28)); scale=list(struct.unpack_from('<3f',d,40)); n=struct.unpack_from('<I',d,52)[0]
 parent=pptr(d,56+12*n); assert len(d)==108+12*n
 vals=struct.unpack_from('<10f',d,68+12*n)
 return dict(game_object_id=go[1],parent=parent,children=[pptr(d,56+12*i) for i in range(n)],local_rotation=rot,local_position=pos,local_scale=scale,**dict(zip(('anchor_min','anchor_max','anchored_position','size_delta','pivot'),[list(vals[i:i+2]) for i in range(0,10,2)])))
def go(d):
 n=struct.unpack_from('<I',d)[0]; at=4+12*n; layer=struct.unpack_from('<I',d,at)[0]; l=struct.unpack_from('<I',d,at+4)[0];name=d[at+8:at+8+l].decode('utf-8');return name,layer,bool(d[-1]),[pptr(d,4+12*i) for i in range(n)]
def sprite_refs(d):
 refs=[]
 for m in re.finditer(rb'UI/Atlases/',d):
  start=(m.end()+3)&~3
  if start+4<=len(d):
   n=struct.unpack_from('<I',d,start)[0]
   if 0<n<180 and start+4+n<=len(d):
    v=d[start+4:start+4+n].decode('ascii','ignore')
    if re.fullmatch(r'[A-Za-z0-9_. /-]+',v):refs.append(v)
 return refs

def main(apk):
 ui=read('analysis/ui_import_report.json'); groups=read('analysis/original_rect_transforms.json'); ar=read('analysis/apk_report.json'); bundle=read('analysis/bundle_catalog.json')
 apk=zipfile.ZipFile(apk); gm='assets/bin/Data/globalgamemanagers.assets'; scripts={p:named(d)[0] for p,c,d in objects(apk.read(gm)) if c==115}; refcounts=collections.Counter(); result=[]; counts=collections.Counter(); source_zip=R/'source_data/original_ui_scene_files.zip';source_zip.parent.mkdir(parents=True,exist_ok=True)
 with zipfile.ZipFile(source_zip,'w',zipfile.ZIP_DEFLATED,compresslevel=6) as out:
  out.writestr(gm,apk.read(gm));
  for group in groups:
   src=group['source']; raw=apk.read(src); out.writestr(src,raw); objs={p:(c,d) for p,c,d in objects(raw)}; nodes=[]
   for old in group['rect_transforms']:
    pid=old['path_id']; cls,d=objs[pid];assert cls==224; r=unpack_rect(d);assert all(r[k]==old[k] for k in r),(src,pid)
    goid=r['game_object_id']; name,layer,active,comps=go(objs[goid][1]);assert name==old['name']; components=[]
    for file_id,comp in comps:
     if file_id!=0 or comp not in objs:continue
     cls,raw_comp=objs[comp]; c={'path_id':comp,'class_id':cls,'sha256':sha(raw_comp)};counts['components']+=1
     if cls==114:
      sp=pptr(raw_comp,16);c.update(script_ref=sp,script=scripts.get(sp[1]) if sp[0]==1 else None,enabled=bool(raw_comp[12]));refs=sprite_refs(raw_comp);c['sprite_refs']=refs;refcounts.update(refs);counts['monobehaviours']+=1
     components.append(c)
    nodes.append({'path_id':pid,'name':name,'active_self':active,'layer':layer,**r,'components':components});counts['nodes']+=1
   result.append({'source':src,'sha256':sha(raw),'nodes':nodes});counts['files']+=1
  # Original dojo location and source texture assets retained byte-for-byte, not shipped as Unity runtime.
  cfg='assets/sfml_data/mod/gamedata/locations/dojo/dojo_params.xml'; xml=apk.read(cfg);out.writestr(cfg,xml)
  for v in ar['textures']:
   if v['name'] in {'dojo_bg','dojo_atlas_layer1','dojo_atlas_layer2','dojo_atlas_layer3'}:out.writestr(v['source'],apk.read(v['source']))
 before=set(ui['sprites']);missing=set(refcounts)-before; wanted_prefix={v.split('.')[0] for v in missing}; found={}; failures=[]
 def scan(raw,src,resources):
  objs=list(objects(raw)); tex={p:d for p,c,d in objs if c==28};cache={}
  for pid,cl,d in objs:
   if cl!=213:continue
   n,p=named(d)
   if n not in missing:continue
   try:
    fi,ti=struct.unpack_from('<iq',d,p+100);assert fi==0 and ti in tex;tn,_=named(tex[ti]);rank=1 if tn.lower().endswith('_low') else 2
    if n in found and found[n]['rank']>=rank:continue
    if ti not in cache:cache[ti]=texture(tex[ti],resources)
    im,fmt=cache[ti];rect=struct.unpack_from('<4f',d,p);x,y,w,h=map(round,rect);assert 0<=x<x+w<=im.width and 0<=y<y+h<=im.height
    cropped=im.crop((x,im.height-y-h,x+w,im.height-y));file='original_ui/'+n+'.png';path=R/'assets'/file;path.parent.mkdir(parents=True,exist_ok=True);cropped.save(path)
    found[n]={'file':file,'source':src,'size':list(cropped.size),'sha256':sha(path.read_bytes()),'rank':rank,'sprite':n,'path_id':pid,'texture_path_id':ti,'texture':tn,'texture_format':fmt,'rect':list(rect),'border':list(struct.unpack_from('<4f',d,p+24))}
   except Exception as e:failures.append([src,n,str(e)])
 for v in ar['textures']:
  if v['name'].removesuffix('_low') in wanted_prefix:
   scan(apk.read(v['source']),v['source'],{})
 for b in bundle:
  if not set(x.removesuffix('_low') for x in b.get('textures',[]))&wanted_prefix:continue
  for cab,raw in (parts:=unpack(apk.read(b['name']))):
   if not cab.endswith((b'.resS',b'.resource')):scan(raw,b['name']+':'+cab.decode(),{k.decode():v for k,v in parts if k.endswith((b'.resS',b'.resource'))})
 ui['sprites'].update(found);ui['counts']['original_scene_sprite_imports']=len(found);write('analysis/ui_import_report.json',ui)
 write('analysis/original_ui_scene_graph.json',{'format':1,'counts':dict(counts),'scenes':result,'sprite_references':dict(refcounts),'new_sprites':sorted(found),'unresolved_sprites':sorted(set(refcounts)-set(ui['sprites'])),'decode_failures':failures,'source_archive_sha256':sha(source_zip.read_bytes())})
 # Recover every dojo sprite from the high-resolution original Texture2D and Sprite rect.
 root=ET.fromstring(xml);W,H=float(root.get('Width')),float(root.get('Height')); layers=[];textures={};sprite_sources={};names={'dojo_bg','dojo_atlas_layer1','dojo_atlas_layer2','dojo_atlas_layer3'}
 for v in ar['textures']:
  if v['name'] not in names:continue
  raw=apk.read(v['source']);o=list(objects(raw));tex={p:d for p,c,d in o if c==28};textures[v['name']]=v['source'];cache={}
  for pid,cl,d in o:
   if cl!=213:continue
   n,p=named(d);fi,ti=struct.unpack_from('<iq',d,p+100);assert fi==0 and ti in tex
   if ti not in cache:cache[ti]=texture(tex[ti],{})
   im,fmt=cache[ti];rect=struct.unpack_from('<4f',d,p);x,y,w,h=map(round,rect);assert 0<=x<x+w<=im.width and 0<=y<y+h<=im.height
   crop=im.crop((x,im.height-y-h,x+w,im.height-y));path='original_dojo/'+n+'.png';pout=R/'assets'/path;pout.parent.mkdir(parents=True,exist_ok=True);crop.save(pout)
   sprite_sources[n]={'file':path,'source':v['source'],'texture':v['name'],'texture_path_id':ti,'path_id':pid,'rect':list(rect),'format':fmt,'size':list(crop.size),'sha256':sha(pout.read_bytes()),'rgba_sha256':sha(crop.tobytes())}
 front=False;viewer=None
 for layer in root.findall('Layer'):
  if layer.get('Type')=='2':viewer=layer.find('ModelsViewer').attrib;front=True;continue
  for e in layer:
   if e.tag not in ('Image','SimpleEffect'):continue
   name=e.get('ClassName');assert name in sprite_sources,name
   x,y,w,h=[float(e.get(k)) for k in ['X','Y','Width','Height']];rgb=int(e.get('Color','0xffffff'),16);alpha=1.;curve=e.find('Transparency');points=[]
   if curve is not None:points=[[float(p.get(k)) for k in ('Period','Value','Ease')] for p in curve.findall('Point')];alpha=points[0][1]/100.
   layers.append({'name':name,'file':sprite_sources[name]['file'],'rect':[(W/2+x-w/2)/W,(H/2+y-h/2)/H,w/W,h/H],'tint':[(rgb>>16&255)/255.,(rgb>>8&255)/255.,(rgb&255)/255.,alpha],'front':front,'transparency':points,'source_xml':dict(e.attrib)})
 assert viewer; floor=float(root.get('Floor')); manifest={'world':[W,H],'floor':floor,'player_x':float(viewer['PlayerPositionX']),'viewer':viewer,'layers':layers,'sprites':sprite_sources,'source_xml':cfg,'source_xml_sha256':sha(xml)}
 write('assets/data/original_dojo_ui.json',manifest)
 # MainMenu wheel pieces: derive geometry from the original Unity transform hierarchy.
 menu=next(x for x in result if x['source'].endswith('ce025dc403a264824958785cdd7f8955')); nodes={r['path_id']:r for r in menu['nodes']}
 def rect(pid,root_id,W,H):
  if pid==root_id:return (0.,0.,W,H)
  r=nodes[pid];parent=r['parent'][1];px,py,pw,ph=rect(parent,root_id,W,H) if parent in nodes else (0.,0.,W,H)
  a,b,pos,sz,pv=[r[k] for k in ('anchor_min','anchor_max','anchored_position','size_delta','pivot')];w=pw*(b[0]-a[0])+sz[0];h=ph*(b[1]-a[1])+sz[1]
  return (px+pw*(a[0]+(b[0]-a[0])*pv[0])+pos[0]-w*pv[0],py+ph*(a[1]+(b[1]-a[1])*pv[1])+pos[1]-h*pv[1],w,h)
 def rel(pid,root_id,W,H):
  x,y,w,h=rect(pid,root_id,W,H);return [x/W,(H-y-h)/H,w/W,h/H]
 wheel=nodes[211]; W,H=wheel['size_delta'];parts=[]
 for pid in (210,205,226):
  r=nodes[pid]; refs=[ref for c in r['components'] for ref in c.get('sprite_refs',[])];assert len(refs)==1
  parts.append({'path_id':pid,'sprite':refs[0],'rect':rel(pid,211,W,H),'flip_x':r['local_scale'][0]<0})
 write('assets/data/original_menu_wheel.json',{'reference_canvas':[2730,1536],'wheel_size':[W,H],'scroll_path_id':215,'wheel_path_id':211,'parts':parts,'button_path_id':309,'label_path_id':218,'button_rect':rel(309,211,W,H),'label_rect':rel(218,211,W,H),'label_source':'menu','open_y':(148+1240)/1536,'source':menu['source'],'source_sha256':menu['sha256']})
 print('Source scene counts:',dict(counts),'sprite refs',len(refcounts),'new',len(found),'unresolved',len(set(refcounts)-set(ui['sprites'])),'errors',len(failures),'dojo layers',len(layers),'sprites',len(sprite_sources))
if __name__=='__main__':main(sys.argv[1])
