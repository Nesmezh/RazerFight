#!/usr/bin/env python3
"""Import original single-stream FSB5 AudioClip assets. Full conversion uses vgmstream and FFmpeg; no APK code executes."""
import argparse, collections, hashlib, json, shutil, struct, subprocess, tempfile, wave, zipfile
from pathlib import Path
from contextlib import contextmanager
from probe import unpack
from serial import objects
from import_apk import named
R=Path(__file__).resolve().parents[1]
MOD='assets/sfml_data/gamedata/bundles/'
def sha(b):return hashlib.sha256(b).hexdigest()
@contextmanager
def apk_path(args):
 if args.apk:yield args.apk;return
 files=sorted(args.parts.glob('SF2_mod.zip.[0-9][0-9][0-9]'))
 assert [int(f.suffix[1:]) for f in files]==list(range(1,18)), 'Need all 17 parts'
 with tempfile.TemporaryDirectory() as td:
  t=Path(td); full=t/'source.zip'; apk=t/'source.apk'
  with full.open('wb') as o:
   for f in files:
    with f.open('rb') as i:shutil.copyfileobj(i,o,1024*1024)
  with zipfile.ZipFile(full) as z:
   name=next(x for x in z.namelist() if x.lower().endswith('.apk'))
   with z.open(name) as i,apk.open('wb') as o:shutil.copyfileobj(i,o,1024*1024)
  full.unlink();yield apk

def clip(d,resources):
 n,p=named(d); _,ch,rate,bits=struct.unpack_from('<4I',d,p)
 ln=struct.unpack_from('<I',d,p+32)[0];pos=(p+36+ln+3)&~3
 res=d[p+36:p+36+ln].decode().rstrip('\0').split('/')[-1];off,size=struct.unpack_from('<QQ',d,pos)
 raw=resources(res,off,size);assert len(raw)==size and raw[:4]==b'FSB5', (n,res,off,size)
 ver,count,headers,names,ds,mode=struct.unpack_from('<6I',raw,4)
 assert ver==1 and count==1 and 60+headers+names+ds<=len(raw),n
 samples=struct.unpack_from('<Q',raw,60)[0]>>34
 assert samples>0 and ch>0 and rate>0 and mode in (2,7,11,15),n
 return n,raw,dict(channels=ch,rate=rate,bits=bits,mode=mode,samples=samples,data_offset=60+headers+names,data_size=ds)

def clips(z):
 for b in z.infolist():
  if not b.filename.startswith(MOD):continue
  with z.open(b) as f:
   if f.read(8)!=b'UnityFS\0':continue
  parts=unpack(z.read(b));rs={k.decode().split('/')[-1]:v for k,v in parts if k.endswith((b'.resS',b'.resource'))}
  for cab,d in parts:
   if cab.endswith((b'.resS',b'.resource')) or len(d)<48 or struct.unpack_from('>I',d,8)[0]!=22:continue
   for pid,cl,raw in objects(d):
    if cl==83:yield b.filename,cab.decode(),pid,*clip(raw,lambda n,o,s:rs[n][o:o+s])
 base='assets/bin/Data/'
 def resource(n,o,s):
  with z.open(base+n) as f:f.seek(o);return f.read(s)
 for b in z.infolist():
  if not b.filename.startswith(base) or b.filename.endswith(('.resource','.resS')):continue
  with z.open(b) as f:h=f.read(48)
  if len(h)<48 or struct.unpack_from('>I',h,8)[0]!=22:continue
  for pid,cl,raw in objects(z.read(b)):
   if cl==83:yield b.filename,b.filename,pid,*clip(raw,resource)

def command(args):
 p=subprocess.run([str(x) for x in args],stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=240)
 if p.returncode:raise RuntimeError(' '.join(map(str,args[:3]))+': '+p.stderr.decode(errors='replace')[-1000:])
 return p.stdout

def convert(raw,meta,out,decoder=None):
 with tempfile.TemporaryDirectory() as td:
  td=Path(td);source=td/'source.fsb';source.write_bytes(raw);wav=td/'source.wav';out.parent.mkdir(parents=True,exist_ok=True)
  if decoder:
   command([decoder,'-i','-o',wav,source]);inp=wav
   with wave.open(str(wav),'rb') as f:
    assert f.getnchannels()==meta['channels'] and f.getframerate()==meta['rate'],meta
    assert abs(f.getnframes()-meta['samples'])<=1152,(f.getnframes(),meta)
  elif meta['mode']==2:
   data=raw[meta['data_offset']:meta['data_offset']+meta['data_size']];length=meta['samples']*meta['channels']*2;assert length<=len(data)
   with wave.open(str(wav),'wb') as f:f.setnchannels(meta['channels']);f.setsampwidth(2);f.setframerate(meta['rate']);f.writeframes(data[:length])
   inp=wav
  elif meta['mode']==11:
   inp=td/'source.mp3';inp.write_bytes(raw[meta['data_offset']:meta['data_offset']+meta['data_size']])
  else:raise ValueError('external decoder required')
  tmp=td/'converted.ogg';command(['ffmpeg','-v','error','-y','-i',inp,'-map','0:a:0','-c:a','libvorbis','-q:a','5',tmp]);assert tmp.stat().st_size>0
  info=json.loads(command(['ffprobe','-v','error','-show_streams','-of','json',tmp]))['streams'][0]
  assert int(info['sample_rate'])==meta['rate'] and int(info['channels'])==meta['channels'],(info,meta)
  assert abs(float(info['duration'])-meta['samples']/meta['rate'])<0.20,(info,meta)
  shutil.copyfile(tmp,out)

def run(apk,args):
 entries=[];decoded={};errors=[];unique={};mode=collections.Counter();out=R/'assets/audio/original';out.mkdir(parents=True,exist_ok=True)
 with zipfile.ZipFile(apk) as z:
  for bundle,cab,pid,name,raw,meta in clips(z):
   h=sha(raw);file='audio/original/'+h+'.ogg';e=dict(name=name,bundle=bundle,cab=cab,path_id=pid,sha256=h,file=file,**meta);entries.append(e);mode[meta['mode']]+=1
   if h in unique:continue
   unique[h]=e
   if args.catalog_only or (args.local and (meta['mode'] not in (2,11) or (meta['mode']==11 and sum(v.get('mode')==11 for v in decoded.values())>=3))):continue
   try:
    dest=R/'assets'/file;convert(raw,meta,dest,args.decoder if not args.local else None);decoded[h]=dict(sha256=sha(dest.read_bytes()),bytes=dest.stat().st_size,mode=meta['mode'])
   except Exception as exc:errors.append(dict(name=name,sha256=h,error=str(exc)))
 cat=dict(entries=entries,unique_payloads=len(unique),modes=mode)
 old=R/'analysis/audio_source_catalog.json'
 if old.exists() and not args.catalog_only and not args.local:
  expected=json.loads(old.read_text());assert expected['entries']==entries,'Original APK audio does not match supplied catalog'
 (R/'analysis/audio_source_catalog.json').write_text(json.dumps(cat,ensure_ascii=False,separators=(',',':')))
 report=dict(objects=len(entries),unique_payloads=len(unique),unique_names=len(set(x['name'] for x in entries)),modes=mode,decoded=decoded,errors=errors,complete=len(decoded)==len(unique))
 (R/'analysis/audio_decode_report.json').write_text(json.dumps(report,ensure_ascii=False,indent=2));print({k:v for k,v in report.items() if k not in ('decoded','errors')},'decoded',len(decoded),'errors',len(errors),flush=True)
 if not args.local and not args.catalog_only and not report['complete']:raise SystemExit('Incomplete audio conversion; inspect analysis/audio_decode_report.json')
 if report['complete']:(R/'assets/data/audio_complete.json').write_text(json.dumps(report,separators=(',',':')))

if __name__=='__main__':
 p=argparse.ArgumentParser();g=p.add_mutually_exclusive_group(required=True);g.add_argument('--apk',type=Path);g.add_argument('--parts',type=Path);p.add_argument('--catalog-only',action='store_true');p.add_argument('--local',action='store_true');p.add_argument('--decoder',default='vgmstream-cli');a=p.parse_args();
 with apk_path(a) as apk:run(apk,a)
