#!/usr/bin/env python3
"""Recover Halloween 2022 shared source art and alpha-mask geometry from the APK."""
import argparse,hashlib,json,math,struct,zipfile,xml.etree.ElementTree as ET
from pathlib import Path
from PIL import Image
from probe import unpack
from serial import objects
from import_apk import named
from import_ui import texture
from import_live_arenas import num,rgb
R=Path(__file__).resolve().parents[1]; A=R/'assets'
def load(p):return json.loads((R/p).read_text())
def save(p,d,pretty=False):(R/p).write_text(json.dumps(d,ensure_ascii=False,indent=2 if pretty else None,separators=None if pretty else (',',':'))+'\n')
def sha(b):return hashlib.sha256(b).hexdigest()
def runs(im):
 active={};out=[]
 for y in range(im.height):
  row=list(im.crop((0,y,im.width,y+1)).getdata());spans=[];start=None
  for x,v in enumerate(row+[0]):
   if v>=128 and start is None:start=x
   if v<128 and start is not None:spans.append((start,x));start=None
  for k,r in list(active.items()):
   if k not in spans:out.append(r);del active[k]
  for k in spans:
   if k in active:active[k][3]=y+1
   else:active[k]=[k[0],y,k[1],y+1]
 return out+list(active.values())
def main(apk):
 d=load('assets/data/live_arenas.json');q=load('analysis/live_arenas_report.json');a=d['dojo_hw22'];l=q['locations']['dojo_hw22'];T=q['textures'];assert len(l['missing'])==9
 source='assets/sfml_data/gamedata/bundles/ADDITIONAL/LOCATIONS_DOJO';wanted={'dojo_hw22_main','dojo_hw_atlas_layer1','dojo_hw_atlas_layer3','dojo_hw19_atlas_layer1','dojo_hw19_atlas_layer3'};found={}
 with zipfile.ZipFile(apk) as z:parts=unpack(z.read(source))
 res={k.decode():v for k,v in parts if k.endswith((b'.resource',b'.resS'))}
 for cab,raw in parts:
  if cab.endswith((b'.resource',b'.resS')):continue
  obs=list(objects(raw))
  for ti,c,rawtex in obs:
   if c!=28:continue
   n,_=named(rawtex)
   if n not in wanted:continue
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
   key=sha((source+'|'+cab.decode()+'|'+str(ti)).encode())[:24];found[n]=(key,dict(texture=n,source=source,bundle=True,cab=cab.decode(),texture_id=ti,size=[w,h],frames=frames,file='live_arenas/'+key+'.png',format=fmt),im)
 assert set(found)==wanted
 # Check same-name assets across older Halloween variants. Reuse 2019 art only as a documented shared-art reconstruction.
 comparisons={}
 for suffix,names in [('layer1',['tree_1','tree_3']),('layer3',['layer_3_1','layer_3_2','layer_5'])]:
  for n in names:
   _,t1,i1=found['dojo_hw_atlas_'+suffix];_,t2,i2=found['dojo_hw19_atlas_'+suffix];p1=i1.crop(t1['frames'][n]['rect']);p2=i2.crop(t2['frames'][n]['rect']);assert p1.size==p2.size
   comparisons[n]={'size':list(p1.size),'rgba_equal':p1.tobytes()==p2.tobytes(),'alpha_equal':p1.getchannel('A').tobytes()==p2.getchannel('A').tobytes(),'selected':'dojo_hw19_atlas_'+suffix,'basis':'shared Halloween sprite name and matching source dimensions; exact 2022 mapping not recovered'}
 imported={}
 for n in ['dojo_hw22_main','dojo_hw19_atlas_layer1','dojo_hw19_atlas_layer3']:
  k,t,im=found[n];im.save(A/t['file'],compress_level=2);t['sha256']=sha((A/t['file']).read_bytes());T[k]=t;imported[n]=k
 def ref(tex,name):
  t=T[imported[tex]];return {'file':t['file'],'frames':[t['frames'][name]['rect']],'texture':tex}
 layers=ET.parse(R/l['config']).getroot().findall('Layer');fixed=[]
 for li,ei,tag,atlas,n in list(l['missing']):
  lay=layers[li];e=lay[ei];tex=comparisons[n]['selected'];art=ref(tex,n);o={'name':n,'tag':tag,'layer':li,'index':ei,'factor':num(lay,'Factor'),'front':li>6,'scaling':lay.get('Scaling',lay.get('caling','0')),'x':num(e,'X'),'y':num(e,'Y'),'w':num(e,'Width'),'h':num(e,'Height'),'color':rgb(e.get('Color')),'flip_x':e.get('FlipX')=='1','flip_y':e.get('FlipY')=='1','source_attrs':dict(e.attrib),'atlas':atlas,**art,'curves':{},'velocity':[0,0],'wrap_x':None,'wrap_y':None,'frame_speed':num(e,'Speed',3),'frame_offset':num(e,'Offset'),'pause':num(e,'Pause'),'hide_paused':e.get('HidePaused')=='1','frame_start':int(num(e,'FrameStart')),'binding_evidence':'reconstructed shared Halloween art'}
  a['objects'].append(o);fixed.append([li,ei,n,tex]);l['images'][0]+=1
 l['missing']=[]
 for o in a['objects']:
  if o['name'] in ('bg','dojo') and o['layer'] in (0,5):o.update(ref('dojo_hw22_main',o['name']));o['binding_evidence']='exact name in location-specific source atlas'
 a['objects'].sort(key=lambda o:(o['layer'],o['index']));masktex=next(v for v in T.values() if v['texture']=='dojo_hw22_studio');e=layers[4][0];rect=masktex['frames']['mask']['rect'];im=Image.open(A/masktex['file']).crop(rect).getchannel('A');rects=runs(im);assert rects and len(rects)<1000
 a['mask']={'x':num(e,'X'),'y':num(e,'Y'),'w':num(e,'Width'),'h':num(e,'Height'),'factor':num(layers[4],'Factor'),'size':list(im.size),'rects':rects,'file':masktex['file'],'source_rect':rect,'cutoff':128,'source_attrs':dict(e.attrib)}
 for o in a['objects']:
  if o['source_attrs'].get('MaskInteraction')=='VisibleInsideMask':
   o['masked_inside']=True;t=T[Path(o['file']).stem];o['atlas_size']=t['size']
 l['unsupported']=[x for x in l['unsupported'] if x[2]!='SpriteMask'];l['mask_implemented']=True;l['mask_cutoff']='reconstructed default 0.5, 8-bit >=128';a['layered']=l['layered']=True;a['complete']=l['complete']=True
 report={'location':'dojo_hw22','new_textures':imported,'restored_static_images':fixed,'corrected_local_atlas':['bg','dojo'],'shared_art_comparisons':comparisons,'mask':{'file':masktex['file'],'source_rect':rect,'rectangles':len(rects),'opaque_pixels':sum((x2-x)*(y2-y) for x,y,x2,y2 in rects),'affected_objects':sum(o.get('masked_inside',False) for o in a['objects']),'cutoff':128,'basis':'original alpha channel; threshold reconstructed'},'remaining_vfx':load('analysis/vfx_preview17_report.json')['unresolved_top_level'],'limitations':['Exact 2022 shared-art aliases not proven','Unity cutoff and sorting semantics not recovered','Original missing 11 effect assets not identified','ComboSphere3 remains reconstructed']}
 save('assets/data/live_arenas.json',d);save('analysis/live_arenas_report.json',q,True);save('analysis/vfx_preview18_report.json',report,True);print(json.dumps(report,ensure_ascii=False,indent=2))
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('--apk',required=True,type=Path);main(p.parse_args().apk)
