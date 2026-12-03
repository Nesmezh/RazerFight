#!/usr/bin/env python3
"""Archive original serialized shader objects; decode validated GLES program tables.
Runtime ports are separate WGSL, not Unity binaries."""
import hashlib,json,re,struct,sys,zipfile,collections
from pathlib import Path
import lz4.block
from serial import objects
from import_materials_preview24 import Reader
R=Path(__file__).resolve().parents[1];O=R/'source_data/shaders_preview37'
sha=lambda b:hashlib.sha256(b).hexdigest()
def save(b,suffix):
 f=sha(b)+suffix;(O/f).write_bytes(b);return {'file':f,'sha256':sha(b),'bytes':len(b)}
def decode(b):
 # Serialized name is followed by 20 bytes of shader metadata and a nested platform table.
 # Validate complete LZ4 blocks and at least one length-prefixed GLES program before accepting.
 for m in re.finditer(rb'[\x20-\x7e]{4,160}',b):
  p=m.start();v=m.group()
  if p<4 or p%4 or struct.unpack_from('<I',b,p-4)[0]!=len(v):continue
  off=(p+len(v)+3)&~3;off+=20
  try:
   r=Reader(b);r.p=off;n=r.get('I')
   if not 1<=n<=8:continue
   platforms=[r.get('I') for _ in range(n)]
   if not set(platforms)<={5,9,18} or not set(platforms)&{5,9} or len(set(platforms))!=n:continue
   tables=[]
   for _ in range(3):
    assert r.get('I')==n;rows=[]
    for _ in range(n):
     k=r.get('I');assert 0<k<=64;rows.append([r.get('I') for _ in range(k)])
    tables.append(rows)
   count=r.get('I');blob=b[r.p:r.p+count];assert 0<count==len(blob);decoded=[]
   for platform,oo,ll,ss in zip(platforms,*tables):
    assert len(oo)==len(ll)==len(ss)
    for start,length,size in zip(oo,ll,ss):
     assert 0<length and start+length<=count and 0<size<=16*1024*1024
     raw=lz4.block.decompress(blob[start:start+length],uncompressed_size=size);assert len(raw)==size
     codes=[]
     for match in re.finditer(rb'#ifdef VERTEX\n#version',raw):
      i=match.start();assert i>=4;l=struct.unpack_from('<I',raw,i-4)[0];code=raw[i:i+l]
      if len(code)==l and b'#ifdef FRAGMENT' in code and b'\0' not in code:code.decode('ascii');codes.append(code)
     decoded.append((platform,raw,codes))
   if not any(c for _,_,c in decoded):continue
   return v.decode('ascii'),off,decoded
  except (AssertionError,ValueError,UnicodeError,struct.error,OverflowError,lz4.block.LZ4BlockError):continue
 return None

def run(apk):
 O.mkdir(exist_ok=True);inv=json.loads((R/'analysis/core_shaders_preview22.json').read_text())['shader_inventory'];rows=[]
 with zipfile.ZipFile(apk) as z:
  for src in sorted({i['source'] for i in inv}):
   wanted={i['path_id']:i for i in inv if i['source']==src}
   for p,c,b in objects(z.read(src)):
    if c!=48:continue
    i=wanted[p];assert sha(b)==i['sha256'];row={**i,**save(b,'.bin'),'name':None,'programs':[]};found=decode(b)
    if found:
     name,offset,decoded=found;row.update(name=name,table_offset=offset,programs=[{'platform':pl,**save(raw,'.program.bin'),'glsl':[save(g,'.glsl') for g in codes]} for pl,raw,codes in decoded])
    rows.append(row)
 assert len(rows)==len(inv)==73
 known={x['sha256'] for x in json.loads((R/'analysis/core_shaders_preview22.json').read_text())['objects']}
 known|={x['shader']['sha256'] for x in json.loads((R/'analysis/shader_programs_preview24.json').read_text())}
 report={'objects':rows,'total':len(rows),'decoded':sum(bool(x['programs']) for x in rows),'new_decoded':sum(bool(x['programs']) and x['sha256'] not in known for x in rows),'programs':sum(len(x['programs']) for x in rows),'glsl_records':sum(len(p['glsl']) for x in rows for p in x['programs']),'runtime_notes':'Recovered objects and program blobs are archival only. Grayscale fragment equation ported to Bevy UI; use on level-locked shop cards is a reconstructed binding. Nested NGUI clip variants are archived; Bevy scroll clipping is used.'}
 (R/'analysis/shaders_preview37_report.json').write_text(json.dumps(report,indent=2)+'\n');print({k:v for k,v in report.items() if k!='objects'})
 for x in rows:print(x['path_id'],x['name'],len(x['programs']))
if __name__=='__main__':run(sys.argv[1])
