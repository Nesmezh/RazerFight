#!/usr/bin/env python3
"""Optional offline asset preparation from the user's own APK. Never used by build.yml.
Linux host: FFmpeg, libvorbis, libogg, numpy, soundfile, lz4. No APK code is executed.
"""
import argparse,sys,struct,json,collections,hashlib,subprocess,tempfile,wave,concurrent.futures,traceback,os,time,zipfile
from pathlib import Path
import numpy as np
import soundfile as sf
import fsb_vorbis as vorbis
from fsb_vorbis import headers,ident,COMMENT,sizes,packet_data,ogg_page
from import_audio import clips,sha
R=Path(__file__).resolve().parents[1];O=R/'assets/audio/original';B=None
def ff(args,data=None):
 p=subprocess.run(['ffmpeg','-nostdin','-hide_banner','-v','error','-y','-threads','1']+list(map(str,args)),input=data,stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=240)
 if p.returncode:raise ValueError(p.stderr.decode()[-1500:])
 return p.stdout
# Xbox/FSB IMA stores one predictor and 63 additional samples in each 36-byte channel block. The WAV decoder emits 65; trim the last nibble of each block.
def adpcm(data,e):
 ch=e['channels'];rate=e['rate'];align=36*ch;blocks=(e['samples']+63)//64;d=data[:blocks*align];assert len(d)==blocks*align
 a=np.frombuffer(d,dtype=np.uint8).reshape(-1,align)
 for c in range(ch):assert np.all(a[:,4*c+2]<=88) and np.all(a[:,4*c+3]==0)
 fmt=struct.pack('<HHIIHHHH',0x11,ch,rate,rate*align//65,align,4,2,65)
 wave_data=b'WAVEfmt '+struct.pack('<I',len(fmt))+fmt+b'data'+struct.pack('<I',len(d))+d
 wav=b'RIFF'+struct.pack('<I',len(wave_data))+wave_data
 pcm=ff(['-f','wav','-i','pipe:0','-f','s16le','-acodec','pcm_s16le','pipe:1'],wav)
 arr=np.frombuffer(pcm,dtype='<i2').reshape(blocks,65,ch)[:,:64,:].reshape(-1,ch)[:e['samples']];return arr.tobytes()
def remux_vorbis(raw,e,dest):
 setup,crc=headers(raw,e);ps=packet_data(raw,e);ss=sizes([ident(e,8,11),COMMENT,setup],ps)
 gs=[0]
 for a,b in zip(ss,ss[1:]):gs.append(gs[-1]+(a+b)//4)
 # The fixed block sizes used by the game: 256 and 2048. Sample count is stored by FMOD.
 if not (0<=gs[-1]-e['samples']<=2048):raise ValueError(('granules',gs[-1],e['samples'],hex(crc),len(ps)))
 with dest.open('wb') as f:
  f.write(ogg_page([ident(e,8,11)],0,0,2));f.write(ogg_page([COMMENT,setup],0,1,0));seq=2;group=[];count=0
  for i,p in enumerate(ps):
   n=len(p)//255+1
   if count+n>255 or len(group)>=32:
    f.write(ogg_page(group,min(gs[i-1],e['samples']),seq,0));seq+=1;group=[];count=0
   group.append(p);count+=n
  f.write(ogg_page(group,e['samples'],seq,4))
 return {'setup_crc':f'{crc:08x}','source_packets':len(ps),'granule_trim':gs[-1]-e['samples']}
def mpeg_frames(data,e):
 p=0;packets=[]
 while p+4<=len(data) and len(packets)*1152<e['samples']:
  x=int.from_bytes(data[p:p+4],'big');v=(x>>19)&3;layer=(x>>17)&3;br=(x>>12)&15;sr=(x>>10)&3;pad=(x>>9)&1
  assert x>>21==0x7ff and layer==1 and v==3 and sr<3 and 0<br<15,(p,hex(x))
  rate=[44100,48000,32000][sr];bitrate=[0,32,40,48,56,64,80,96,112,128,160,192,224,256,320,0][br];size=144000*bitrate//rate+pad
  assert rate==e['rate'] and p+size<=len(data)
  packets.append(data[p:p+size]);p+=(size+3)//4*4
 assert len(packets)*1152==e['samples'] and len(data)-p<32,(len(packets),e['samples'],len(data)-p)
 return b''.join(packets)
def run(e):
 h=e['sha256'];dest=O/(h+'.ogg');tmp=dest.with_suffix('.tmp.ogg');extra={}
 try:
  raw=(B/(h+'.fsb')).read_bytes();assert hashlib.sha256(raw).hexdigest()==h
  data=raw[e['data_offset']:e['data_offset']+e['data_size']];ch=e['channels'];rate=e['rate'];mode=e['mode'];samples=e['samples']
  if mode==15:extra=remux_vorbis(raw,e,tmp)
  elif mode in (2,7):
   pcm=data[:samples*ch*2] if mode==2 else adpcm(data,e);assert len(pcm)==samples*ch*2
   ff(['-f','s16le','-ar',rate,'-ac',ch,'-i','pipe:0','-c:a','libvorbis','-q:a','5',tmp],pcm)
  elif mode==11:
   # MPEG data is a full stream with trailing bank alignment; preserve all decoded samples up to the source count.
   pcm=ff(['-f','mp3','-i','pipe:0','-f','s16le','-acodec','pcm_s16le','pipe:1'],mpeg_frames(data,e))
   n=len(pcm)//(2*ch);extra={'mpeg_decoded_samples':n};assert abs(n-samples)<=2304,(n,samples)
   pcm=pcm[:samples*ch*2]
   ff(['-f','s16le','-ar',rate,'-ac',ch,'-i','pipe:0','-c:a','libvorbis','-q:a','5',tmp],pcm)
  else:raise ValueError(mode)
  with sf.SoundFile(tmp) as f:
   assert f.samplerate==rate and f.channels==ch and abs(f.frames-samples)<=2304,(f.frames,samples)
   # Decode the entire stream and verify finite samples and length.
   count=0;peak=0.
   for block in f.blocks(blocksize=65536,dtype='float32',always_2d=True):
    assert np.isfinite(block).all();count+=len(block);peak=max(peak,float(np.max(np.abs(block)))) if len(block) else peak
   assert count==f.frames,(count,f.frames)
   extra.update(frames=count,peak=peak)
  tmp.replace(dest);return h,dict(sha256=hashlib.sha256(dest.read_bytes()).hexdigest(),bytes=dest.stat().st_size,mode=mode,**extra),None
 except Exception as x:
  tmp.unlink(missing_ok=True);return h,None,dict(name=e['name'],sha256=h,error=repr(x),mode=e['mode'])
def main():
 global B
 a=argparse.ArgumentParser();a.add_argument('--apk',type=Path,required=True);a.add_argument('--jobs',type=int,default=4);args=a.parse_args()
 assert 1<=args.jobs<=16;O.mkdir(parents=True,exist_ok=True)
 cat=json.loads((R/'analysis/audio_source_catalog.json').read_text());es={e['sha256']:e for e in cat['entries']}
 with tempfile.TemporaryDirectory() as td:
  B=Path(td)
  with zipfile.ZipFile(args.apk) as z:
   vorbis.SETUPS=vorbis.setup_headers(z.read('lib/arm64-v8a/libunity.so'));assert len(vorbis.SETUPS)==161
   for _,_,_,name,raw,meta in clips(z):
    h=sha(raw);assert h in es;bank=B/(h+'.fsb')
    if not bank.exists():bank.write_bytes(raw)
  assert len(list(B.glob('*.fsb')))==len(es)
  decoded={};errors=[]
  with concurrent.futures.ThreadPoolExecutor(max_workers=args.jobs) as ex:
   for i,(h,m,err) in enumerate(ex.map(run,es.values()),1):
    if err:errors.append(err);print(err,flush=True)
    else:decoded[h]=m
    if i%100==0:print(i,len(decoded),len(errors),flush=True)
  report=dict(objects=len(cat['entries']),unique_payloads=len(es),unique_names=len(set(e['name'] for e in cat['entries'])),modes=cat['modes'],decoded=decoded,errors=errors,complete=len(decoded)==len(es))
  (R/'analysis/audio_decode_report.json').write_text(json.dumps(report,indent=2))
  if errors:raise SystemExit('Incomplete conversion; see report')
  (R/'assets/data/audio_complete.json').write_text(json.dumps(report,separators=(',',':')))
  print('All',len(decoded),'unique audio assets decoded and checked')
if __name__=='__main__':main()
