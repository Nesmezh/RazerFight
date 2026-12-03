#!/usr/bin/env python3
"""Decode base XML TextAssets with the previously recovered metadata parameters.
Does not merge base config with RazerFight overrides: both are retained independently.
"""
import base64,collections,hashlib,json,re,struct,sys,xml.etree.ElementTree as ET,zipfile
from pathlib import Path
from cryptography.hazmat.primitives.ciphers import Cipher,algorithms,modes
from cryptography.hazmat.primitives.padding import PKCS7
from decode_models import from_apk
from import_apk import text,named
from serial import objects
R=Path(__file__).resolve().parents[1]
def decode(data,key,iv):
 raw=base64.b64decode(b''.join(data.split()),validate=True)
 if not raw or len(raw)%16:raise ValueError('not AES block data')
 dec=Cipher(algorithms.AES(key),modes.CBC(iv)).decryptor();pad=dec.update(raw)+dec.finalize();u=PKCS7(128).unpadder();out=u.update(pad)+u.finalize()
 root=ET.fromstring(out);return out,root

def main(apk):
 report=[]; layouts=[]; fails=[]
 with zipfile.ZipFile(apk) as z:
  key,iv=from_apk(z)
  for n in z.namelist():
   if not n.startswith('assets/bin/Data/') or n.endswith(('.resS','.resource')):continue
   with z.open(n) as f:h=f.read(48)
   if len(h)<48 or struct.unpack_from('>I',h,8)[0]!=22:continue
   try:objs=list(objects(z.read(n)))
   except Exception as e:fails.append([n,str(e)]);continue
   if any(c==224 for _,c,_ in objs):
    gos={}; layout=[]
    for pid,cl,d in objs:
     if cl==1:
      count=struct.unpack_from('<I',d)[0];p=4+count*12+4;l=struct.unpack_from('<I',d,p)[0];gos[pid]=d[p+4:p+4+l].decode(errors='replace')
    for pid,cl,d in objs:
     if cl!=224:continue
     try:
      fi,go=struct.unpack_from('<iq',d);num=struct.unpack_from('<I',d,52)[0];p=56+num*12
      if p+52!=len(d):raise ValueError('RectTransform length mismatch')
      parent=struct.unpack_from('<iq',d,p);v=struct.unpack_from('<10f',d,p+12)
      layout.append({'path_id':pid,'game_object_id':go,'name':gos.get(go,''),'parent':list(parent),'children':[list(struct.unpack_from('<iq',d,56+i*12)) for i in range(num)],'local_rotation':list(struct.unpack_from('<4f',d,12)),'local_position':list(struct.unpack_from('<3f',d,28)),'local_scale':list(struct.unpack_from('<3f',d,40)),'anchor_min':v[0:2],'anchor_max':v[2:4],'anchored_position':v[4:6],'size_delta':v[6:8],'pivot':v[8:10]})
     except Exception as e:fails.append([n,pid,str(e)])
    if layout:layouts.append({'source':n,'rect_transforms':layout})
   for pid,cl,d in objs:
    if cl!=49:continue
    name,data=text(d)
    if name.startswith('mdl_') or not data:continue
    try:
     try:root=ET.fromstring(data);out=data;mode='plain'
     except (ET.ParseError,ValueError):out,root=decode(data,key,iv);mode='AES-256-CBC'
    except (ET.ParseError,ValueError,TypeError):continue
    filename=re.sub(r'[^A-Za-z0-9_.-]','_',name)+'_'+n.rsplit('/',1)[-1]+'_'+str(pid)+'.xml'
    dest=R/'source_data/base_config'/filename;dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes(out)
    report.append({'name':name,'root':root.tag,'mode':mode,'source':n,'path_id':pid,'file':str(dest.relative_to(R)),'sha256':hashlib.sha256(out).hexdigest(),'elements':sum(1 for _ in root.iter())})
 (R/'analysis/base_config_report.json').write_text(json.dumps({'files':report,'layouts':len(layouts),'rect_transforms':sum(len(l['rect_transforms']) for l in layouts),'errors':fails},ensure_ascii=False,indent=2));(R/'analysis/original_rect_transforms.json').write_text(json.dumps(layouts,ensure_ascii=False,indent=2));print('XML',len(report),'AES',sum(r['mode']!='plain' for r in report),'layouts',len(layouts),'rects',sum(len(l['rect_transforms']) for l in layouts),'errors',len(fails),flush=True)
if __name__=='__main__':main(sys.argv[1])
