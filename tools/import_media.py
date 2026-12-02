#!/usr/bin/env python3
"""Decode original ETC2 background textures and PCM16 FSB5 effects; unsupported formats reported."""
import argparse,zipfile,json,struct,wave,xml.etree.ElementTree as ET,hashlib
from pathlib import Path
from probe import unpack
from serial import objects
from import_apk import named
from egl import decode
from PIL import Image
ROOT=Path(__file__).resolve().parents[1]; OUT=ROOT/'assets'; CAT=json.loads((ROOT/'analysis/bundle_catalog.json').read_text());
def get_media(z):
 wanted={}; report={'backgrounds':{},'sounds':{},'errors':[]};
 for p in (ROOT/'source_data/config/locations').glob('*/*.xml'):
  r=ET.parse(p).getroot();layer=r.find('Layer');
  if layer is None or not layer.get('Atlas') or len(layer.findall('Image'))!=1:continue
  a=layer.get('Atlas'); im=layer.find('Image');
  if not a.endswith('_bg'):continue
  wanted[a+'_low']=(p.parent.name,float(im.get('Width','1024')),float(im.get('Height','512')),float(im.get('Y','0')),float(layer.get('Factor','0.1')))
 for info in CAT:
  names=set(info.get('textures',[]))&set(wanted); sounds=info['name'].endswith('/MUSICS/SOUNDS');
  if not names and not sounds:continue
  try:parts=unpack(z.read(info['name'])); resources={k.decode():v for k,v in parts if k.endswith((b'.resS',b'.resource'))}
  except Exception as e:report['errors'].append([info['name'],str(e)]);continue
  for cab,b in parts:
   if cab.endswith((b'.resource',b'.resS')):continue
   for path,cl,d in objects(b):
    if cl not in (28,83):continue
    try:
     n,p=named(d)
     if cl==28 and n in names:
      _,_,w,h,size,_,fmt,_=struct.unpack_from('<8I',d,p); inline=struct.unpack_from('<I',d,p+92)[0]
      if fmt not in (45,47):raise ValueError(f'unsupported texture format {fmt}')
      if inline:raw=d[p+96:p+96+inline]
      else:
       off,sz,ln=struct.unpack_from('<QII',d,p+96);res=d[p+112:p+112+ln].decode().split('/')[-1];raw=resources[res][off:off+sz]
      if len(raw)!=size:raise ValueError('texture size mismatch')
      loc,dw,dh,y,factor=wanted[n];im=decode(raw,w,h,fmt);im.thumbnail((1024,1024),Image.Resampling.LANCZOS); dest=OUT/'arenas'/f'{loc}.png';dest.parent.mkdir(exist_ok=True);im.save(dest,optimize=True);report['backgrounds'][loc]={'file':str(dest.relative_to(OUT)),'source':info['name'],'path_id':path,'texture':n,'width':dw,'height':dh,'y':y,'factor':factor,'sha256':hashlib.sha256(dest.read_bytes()).hexdigest()}
     if cl==83 and sounds:
      _,channels,rate,bits=struct.unpack_from('<4I',d,p);ln=struct.unpack_from('<I',d,p+32)[0];pos=(p+36+ln+3)&~3;res=d[p+36:p+36+ln].decode().split('/')[-1];off,sz=struct.unpack_from('<QQ',d,pos);fsb=resources[res][off:off+sz];magic,version,count,headers,namesize,ds,mode=struct.unpack_from('<7I',fsb);assert fsb[:4]==b'FSB5' and version==1 and count==1 and mode==2 and bits==16;pcm=fsb[60+headers+namesize:60+headers+namesize+ds];assert len(pcm)==ds and channels in (1,2);dest=OUT/'audio'/f'{n}.wav';
      with wave.open(str(dest),'wb') as wf:wf.setnchannels(channels);wf.setsampwidth(2);wf.setframerate(rate);wf.writeframes(pcm)
      report['sounds'][n]={'source':info['name'],'path_id':path,'channels':channels,'rate':rate,'bytes':len(pcm),'sha256':hashlib.sha256(dest.read_bytes()).hexdigest()}
    except Exception as e:report['errors'].append([info['name'],locals().get('n','?'),str(e)])
 (OUT/'data').mkdir(exist_ok=True);(ROOT/'analysis/media_report.json').write_text(json.dumps(report,indent=2));(OUT/'data'/'arenas.json').write_text(json.dumps(report['backgrounds'],separators=(',',':'))); print('backgrounds',len(report['backgrounds']),'sounds',len(report['sounds']),'errors',len(report['errors']))
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('--apk',required=True,type=Path);a=p.parse_args();
 with zipfile.ZipFile(a.apk) as z:get_media(z)
