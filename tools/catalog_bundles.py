#!/usr/bin/env python3
"""Read every UnityFS bundle and count serialized object types, without executing APK code."""
import argparse,collections,json,zipfile,struct
from pathlib import Path
from probe import unpack
from serial import objects
from import_apk import text,named

def main():
 p=argparse.ArgumentParser();p.add_argument('apk',type=Path);p.add_argument('--output',type=Path,default=Path('analysis/bundle_catalog.json'));a=p.parse_args();out=[]
 with zipfile.ZipFile(a.apk) as z:
  for i in z.infolist():
   if '/bundles/' not in i.filename:continue
   entry={'name':i.filename,'bytes':i.file_size};out.append(entry)
   try:
    b=z.read(i.filename)
    if not b.startswith(b'UnityFS\0'):entry['format']='other';entry['magic']=b[:16].hex();continue
    entry['format']='UnityFS';entry['files']=[];counts=collections.Counter();texts=[];textures=[];audio=[]
    for name,raw in unpack(b):
     name=name.decode(errors='replace');entry['files'].append({'name':name,'bytes':len(raw)})
     if name.endswith(('.resS','.resource')):continue
     if len(raw)<48 or struct.unpack_from('>I',raw,8)[0]!=22:continue
     for path,cl,d in objects(raw):
      counts[cl]+=1
      if cl==49:
       nm,v=text(d);texts.append({'name':nm,'bytes':len(v),'magic':v[:12].hex(),'path_id':path})
      elif cl in (28,83):
       nm,_=named(d);(textures if cl==28 else audio).append(nm)
    entry.update({'class_counts':dict(counts),'text_assets':texts,'textures':textures,'audio_clips':audio})
   except Exception as e:entry['error']=repr(e)
 a.output.parent.mkdir(exist_ok=True,parents=True);a.output.write_text(json.dumps(out,indent=2,ensure_ascii=False));print('Catalog:',len(out),'bundles;',sum('error' in x for x in out),'errors;',sum(x.get('format')=='UnityFS' for x in out),'UnityFS; text',sum(len(x.get('text_assets',[])) for x in out))
if __name__=='__main__':main()
