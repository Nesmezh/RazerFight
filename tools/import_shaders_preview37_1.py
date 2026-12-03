#!/usr/bin/env python3
"""Recover the remaining seven shader tables, including the empty font stub.
The earlier decoder requires a zero-length suffix and a fixed editor-name layout.
Use exact source identities and validate the alternative table and directory."""
import json,struct,re,zipfile,sys
from pathlib import Path
import lz4.block
from import_shaders_preview37 import R,O,sha,Reader
from serial import objects
DEST=R/'source_data/shaders_preview37_1'
LAYOUT={7:('Legacy Shaders/Diffuse',10624),9004:('Hidden/Internal-GUIRoundedRect',5100),9007:('Hidden/Internal-GUIRoundedRectWithColorPerBorder',5116),10782:('UI/Default Font',916),16002:('Hidden/VideoDecodeOSX',5288),16003:('Hidden/VideoDecodeAndroid',5288),19011:('Hidden/TextCore/Distance Field SSD',4524)}
def decode_remaining(b,pid):
 name,off=LAYOUT[pid]; encoded=name.encode();assert struct.pack('<I',len(encoded))+encoded in b[:off]
 r=Reader(b);r.p=off;platforms=r.array(lambda:r.get('I'));assert platforms==[5,9]
 tables=[r.array(lambda:r.array(lambda:r.get('I'))) for _ in range(3)];assert all(len(t)==2 and all(len(row)==1 for row in t) for t in tables)
 count=r.get('I');blob=b[r.p:r.p+count];suffix=b[r.p+count:];assert len(blob)==count and 0<len(suffix)<=64
 end=0;decoded=[]
 for pl,oo,ll,ss in zip(platforms,*tables):
  start,length,size=oo[0],ll[0],ss[0];assert start==end and 0<length<=count-start and 0<size<2**24;end=start+length
  raw=lz4.block.decompress(blob[start:end],uncompressed_size=size);assert len(raw)==size
  n=struct.unpack_from('<I',raw)[0];assert 0<=n<=256 and 4+12*n<=len(raw)
  for i in range(n):
   pos,le,seg=struct.unpack_from('<III',raw,4+12*i);assert pos>=4+12*n and le>0 and pos+le<=len(raw) and seg==0
  codes=[]
  for m in re.finditer(rb'#ifdef VERTEX\n#version',raw):
   pos=m.start();length=struct.unpack_from('<I',raw,pos-4)[0];code=raw[pos:pos+length]
   if len(code)==length and b'#ifdef FRAGMENT' in code and b'\0' not in code:code.decode('ascii');codes.append(code)
  # Older handwritten video shaders put #version before the VERTEX guard.
  if pid in (16002,16003):
   assert not codes
   for i in range(n):
    start,le,_=struct.unpack_from('<III',raw,4+12*i);entry=raw[start:start+le]
    for m in re.finditer(rb'#version (?:100|300 es)',entry):
     pos=m.start()
     if pos<4:continue
     length=struct.unpack_from('<I',entry,pos-4)[0];code=entry[pos:pos+length]
     if len(code)==length and b'#ifdef VERTEX' in code and b'#ifdef FRAGMENT' in code and b'\0' not in code:
      code.decode('ascii');codes.append(code)
   assert len(codes)==12
  assert (n==0)==(pid==10782)
  decoded.append((pl,raw,codes,n))
 assert end==count
 return name,off,suffix,decoded

def run(apk):
 DEST.mkdir(exist_ok=True);base=json.loads((R/'analysis/shaders_preview37_report.json').read_text());remaining=[x for x in base['objects'] if not x['programs']];assert len(remaining)==7
 def save(b,ext):
  f=sha(b)+ext;(DEST/f).write_bytes(b);return {'file':f,'bytes':len(b),'sha256':sha(b)}
 out=[]
 with zipfile.ZipFile(apk) as z:
  for x in remaining:
   b=next(d for p,c,d in objects(z.read(x['source'])) if p==x['path_id'] and c==48);assert sha(b)==x['sha256'] and b==(O/x['file']).read_bytes()
   name,off,suffix,programs=decode_remaining(b,x['path_id']);out.append({**x,'name':name,'table_offset':off,'suffix_hex':suffix.hex(),'programs':[{'platform':pl,'directory_entries':n,**save(raw,'.program.bin'),'glsl':[save(g,'.glsl') for g in codes]} for pl,raw,codes,n in programs]})
 allrows=[x for x in base['objects'] if x['programs']]+out
 report={'original_objects':73,'decoded_tables':len(allrows),'nonempty_tables':sum(any(p['directory_entries'] for p in x['programs']) for x in out)+base['decoded'],'program_blocks':sum(len(x['programs']) for x in allrows),'glsl_records':sum(len(p['glsl']) for x in allrows for p in x['programs']),'unique_glsl':len({g['sha256'] for x in allrows for p in x['programs'] for g in p['glsl']}),'recovered':out,'runtime_port':'Custom/Sprite-UI-Opaque for verified fully opaque world map backgrounds; reconstructed Bevy binding, not recovered prefab material assignment.'}
 (R/'analysis/shaders_preview37_1_report.json').write_text(json.dumps(report,indent=2)+'\n');print({k:v for k,v in report.items() if k!='recovered'})
 for x in out:print(x['name'],[(p['directory_entries'],len(p['glsl'])) for p in x['programs']])
if __name__=='__main__':run(sys.argv[1])
