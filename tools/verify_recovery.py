#!/usr/bin/env python3
"""Static evidence verification; does not execute IL2CPP or compile Rust."""
import argparse, hashlib, json, struct, zipfile, itertools, random, math
from pathlib import Path
R=Path(__file__).resolve().parents[1]
E=json.loads((R/'analysis/evidence.json').read_text())
f=lambda v:struct.unpack('<f',struct.pack('<f',v))[0]
ops={0x1e200800:lambda a,b:a*b,0x1e201800:lambda a,b:a/b,0x1e202800:lambda a,b:a+b,0x1e203800:lambda a,b:a-b}
def op(w,r):
    r[w&31]=f(ops[w&0xffe0fc00](r[(w>>5)&31],r[(w>>16)&31]))
def words(k):return [int(w,16) for w in E['witnesses'][k]['words']]
def native_candidate(raw,aligned,weight,shift,mn):
    r={15:f(1),10:f(weight),8:f(raw),13:f(aligned),0:f(shift)}
    for w in words('min' if mn else 'max'):op(w,r)
    return r[1]
def translation(raw,aligned,w,s,mn):
    v=f(f(aligned*w)+f(raw*f(1-w)))
    return f(v-s if mn else v+s)
count=0
for raw,aligned,w,s,mn in itertools.product(range(-50,51,5),range(-20,21,5),[0.,.125,.25,.5,.75,1.],[-10.,-2.,0.,5.],[False,True]):
    assert native_candidate(f(raw),f(aligned),f(w),f(s),mn)==translation(f(raw),f(aligned),f(w),f(s),mn);count+=1
# Native scalar fadd/fmul chain; maxnm clamp for ordinary finite inputs.
rng=random.Random(44)
for _ in range(10000):
    v=[f(rng.uniform(-1,5)) for _ in range(11)]
    base,extra,ratio,block,crit,attr,model,fists,role,actor,converter=v
    r={12:base,13:extra,11:ratio,9:block,10:crit,8:attr,0:model}
    for w in words('hit_product'):op(w,r)
    s=f(r[0]);s=max(s,0.)
    for x in [fists,role,actor,converter]:s=f(s*x)
    t=f(ratio*f(base+extra));t=f(block*t);t=f(crit*t);t=f(attr*t);t=max(f(t*model),0.)
    t=f(f(f(f(fists*t)*role)*actor)*converter)
    assert s==t
# Predicate and priority selection explicitly transcribed from comparison/branch slices.
for mode,override,kind in itertools.product([False,True],[False,True],range(3)):
    w10=int(kind==0);w11=int(kind==1);w8=int(kind==2);w10=w11 if not mode else w10
    skip=(w8|w10|int(override))==0
    assert (not skip)==(kind==2 or kind==(0 if mode else 1) or override)
ap=argparse.ArgumentParser();ap.add_argument('--apk',type=Path,required=True);a=ap.parse_args()
with zipfile.ZipFile(a.apk) as z:
    b=z.read('lib/arm64-v8a/libil2cpp.so');m=z.read(next(n for n in z.namelist() if n.endswith('/global-metadata.dat')))
assert hashlib.sha256(b).hexdigest()==E['il2cpp_sha256'];assert hashlib.sha256(m).hexdigest()==E['metadata_sha256']
for k,v in E['witnesses'].items():
    off=v['va']-0x4000;assert b[off:off+4*len(v['words'])]==b''.join(struct.pack('<I',int(w,16)) for w in v['words']),k
h=list(struct.iter_unpack('<II',m[8:256]));rels={x:y for x,i,y in struct.iter_unpack('<QQq',b[0x357b8:0xb90080]) if i==1027}
assert rels[0x403cb88]==0xc70c54
for n in E['methods']:
    row=n['row'];d=struct.unpack_from('<9I',m,h[5][0]+row*36);assert d[6]==n['token'];assert rels[0x4343f10+8*((d[6]&0xffffff)-1)]==n['va'];assert d[1]<3424
for n in E['literals']:
    slot=rels[n['got']];v=struct.unpack_from('<Q',b,slot-0xc000)[0];assert v>>29==5;i=(v&0x1fffffff)>>1;l,o=struct.unpack_from('<II',m,h[0][0]+8*i);assert m[h[1][0]+o:h[1][0]+o+l].decode()==n['text']
print(f'APK: {len(E["witnesses"])} slices, {sum(len(x["words"]) for x in E["witnesses"].values())} machine words; {len(E["methods"])} methods; {len(E["literals"])} strings verified.')
print(f'{count} alignment and 10000 hit-product comparisons; 12 filter combinations. Static verification only.')
