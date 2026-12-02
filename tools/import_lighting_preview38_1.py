#!/usr/bin/env python3
"""Measure radiance centroids from original extracted artwork and audit native Light records."""
import json,sys,zipfile,hashlib
from pathlib import Path
from PIL import Image
from serial import objects
R=Path(__file__).resolve().parents[1]
load=lambda p:json.loads((R/p).read_text())
def run(apk):
 profiles=load('assets/data/lighting_preview38.json');src=load('analysis/lighting_preview38_report.json');catalog=load('analysis/bundle_catalog.json')
 linear=[i/255/12.92 if i/255<=.04045 else ((i/255+.055)/1.055)**2.4 for i in range(256)]
 result={};count=0;shifted=0
 for category,files in profiles.items():
  for file,frames in files.items():
   im=Image.open(R/'assets'/file).convert('RGBA');out=result.setdefault(category,{}).setdefault(file,[])
   for s in frames:
    crop=im.crop(tuple(s['rect']));crop.thumbnail((96,96),Image.Resampling.BOX);w,h=crop.size;total=xsum=ysum=0.
    for i,(r,g,b,a) in enumerate(crop.getdata()):
     weight=a/255*max(linear[r],linear[g],linear[b]);total+=weight;xsum+=weight*((i%w+.5)/w-.5);ysum+=weight*(.5-(i//w+.5)/h)
    center=[round(xsum/total,7),round(ysum/total,7)] if total>1e-10 else [0.,0.]
    shifted+=max(map(abs,center))>.01;count+=1;out.append({'rect':s['rect'],'center':center})
 scanned=[];lights=[];errors=[];total_objects=0
 with zipfile.ZipFile(apk) as z:
  for n in z.namelist():
   if not n.startswith('assets/bin/Data/') or n.endswith(('.resS','.resource','/')):continue
   b=z.read(n)
   if len(b)<48 or int.from_bytes(b[8:12],'big')!=22:continue
   try:
    o=list(objects(b));total_objects+=len(o);scanned.append(n);lights.extend({'file':n,'path_id':p,'sha256':hashlib.sha256(v).hexdigest()} for p,c,v in o if c==108)
   except Exception as e:errors.append({'file':n,'error':str(e)})
 report={'frames':count,'off_center_frames':shifted,'serialized_files':len(scanned),'serialized_objects':total_objects,'serialized_file_names':scanned,'parse_errors':errors,'light_class108_records':lights,'catalogued_bundles':len(catalog),'bundle_class108_count':sum(x.get('class_counts',{}).get('108',0) for x in catalog),'scope':'APK assets/bin/Data serialized version 22; existing bundle catalog only. Native dynamically created light not ruled out. Centroids use source pixels; light intensity/radius remain reconstructed.'}
 (R/'assets/data/lighting_preview38_1.json').write_text(json.dumps(result,separators=(',',':'),sort_keys=True)+'\n');(R/'analysis/lighting_preview38_1_report.json').write_text(json.dumps(report,indent=2)+'\n');print({k:v for k,v in report.items() if k!='serialized_file_names'})
if __name__=='__main__':run(sys.argv[1])
