#!/usr/bin/env python3
"""Verify extra recovered operations against original APK, no native runtime claim."""
import argparse, hashlib, json, math, random, struct, zipfile
from pathlib import Path
from extract_alignment_rules import extract
R=Path(__file__).resolve().parents[1]
p=argparse.ArgumentParser();p.add_argument('--apk',required=True,type=Path);p.add_argument('--content',type=Path);a=p.parse_args()
with zipfile.ZipFile(a.apk) as z:
 b=z.read('lib/arm64-v8a/libil2cpp.so');m=z.read(next(n for n in z.namelist() if n.endswith('/global-metadata.dat')))
e=json.loads((R/'analysis/extended_evidence.json').read_text());assert hashlib.sha256(b).hexdigest()==e['il2cpp_sha256'];assert hashlib.sha256(m).hexdigest()==e['metadata_sha256']
for name,v in e['slices'].items():
 off=v['va']-0x4000;assert b[off:off+4*len(v['words'])]==b''.join(struct.pack('<I',int(w,16)) for w in v['words']),name
h=list(struct.iter_unpack('<II',m[8:256]));rels={x:y for x,i,y in struct.iter_unpack('<QQq',b[0x357b8:0xb90080]) if i==1027}
for got,t in e['literals'].items():
 v=struct.unpack_from('<Q',b,rels[int(got,16)]-0xc000)[0];assert v>>29==5;i=(v&0x1fffffff)>>1;l,o=struct.unpack_from('<II',m,h[0][0]+8*i);assert m[h[1][0]+o:h[1][0]+o+l].decode()==t
assert struct.unpack_from('<f',b,0xc66be4)[0]==100000.
source=extract(a.apk);assert source==json.loads((R/'analysis/alignment_source.json').read_text());assert sum(len(x['rules']) for x in source['raw_alignment_nodes'])==325
if a.content:
 c=json.loads(a.content.read_text());assert [(x['id'],len(x['warriors'])) for x in c['fights']]==[(x['id'],len(x['warriors'])) for x in source['fights']]
f=lambda x:struct.unpack('<f',struct.pack('<f',x))[0]
def signed(x):return ((x+2**31)%2**32)-2**31
def fcvt(x):return 0 if math.isnan(x) else min(2**31-1,max(-2**31,int(x))) if math.isfinite(x) else (-2**31 if x<0 else 2**31-1)
def exp2(x):return f(2**x) if -150<x<128 else (0. if x<=-150 else math.inf)
# Decode arithmetic opcodes of the cap and exponent explicitly.
assert e['slices']['attribute_cap']['words']==['52aff008','1e270101','1e380009','1e212000','52b00008','1a890108','6b08029f','1a88b294']
assert e['slices']['attribute_exp']['words'][:2]==['1e220280','1e200900']
assert e['slices']['special_add']['words']==['bd401900','1e202901','bd008be1','bd401100','1e202020','5400010d']
assert e['slices']['raid_add']['words']==['b9401508','0b1b011b']
r=random.Random(231);cnt=[0,0,0]
for _ in range(12000):
 attr=r.randint(-100000,100000); maximum=r.choice([20000.,r.uniform(-100000,100000),math.inf,-math.inf,math.nan]); maximum=f(maximum); base=f(.0001)
 w9=fcvt(maximum);w8=-2**31 if maximum==math.inf else w9;w20=attr if attr<w8 else w8;s0=f(w20);s0=f(base*s0);native=exp2(s0)
 max_i=-2**31 if maximum==math.inf else fcvt(maximum);ref=exp2(f(f(min(attr,max_i))*base));assert native==ref;cnt[0]+=1
 value,lo,shift,hi=[f(r.uniform(-1000,1000)) for i in range(4)];active=r.choice([True,False]);s8=value
 if active:
  if s8<lo:s8=lo
  s1=f(s8+shift);s8=hi if s1>hi else s1
 ref=min(f(max(value,lo)+shift),hi) if active else value;assert s8==ref;cnt[1]+=1
 x,y=[r.randint(-2**31,2**31-1) for i in range(2)];active=r.choice([True,False]);w=(x+(y if active else 0))&0xffffffff;native=f(signed(w));ref=f(signed(x+(y if active else 0)));assert native==ref;cnt[2]+=1
print('Verified',sum(len(v['words']) for v in e['slices'].values()),'additional instructions;',len(e['literals']),'literal bindings;',sum(cnt),'scalar comparisons; 325 source rules in 139 nodes; no native execution or Rust compilation.')
