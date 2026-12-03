#!/usr/bin/env python3
"""Verify native arithmetic and source wiring; not a full native execution or Rust test."""
import argparse,ctypes,hashlib,json,math,struct,zipfile,xml.etree.ElementTree as ET
from pathlib import Path
R=Path(__file__).resolve().parents[1]
D=json.loads((R/'analysis/native_damage_preview14.json').read_text()); W=D['witnesses']
sha=lambda b:hashlib.sha256(b).hexdigest()
f=lambda x:struct.unpack('<f',struct.pack('<f',x))[0]
libm=ctypes.CDLL('libm.so.6'); powf=libm.powf; powf.argtypes=[ctypes.c_float]*2;powf.restype=ctypes.c_float
mask=0x7fffffff
# Derive constants from the actual MOV/MOVK instructions, not just a pasted formula.
w=[int(s,16) for s in W['rng_state']['words']]
imm=lambda i:(i>>5)&0xffff
mul=imm(w[1])|(imm(w[2])<<16); inc=imm(w[3]);den=imm(int(W['rng_modulus']['words'][0],16))<<16
assert (mul,inc,den)==(1103515245,12345,2147483648)
assert w[4:6]==[0x1b092908,0x12007908]
def state(s):return (s*mul+inc)&mask
# Independent instruction-level scalar emulation of fadd/fsub/fmul/fdiv.
ops={0x1e200800:lambda a,b:a*b,0x1e201800:lambda a,b:a/b,0x1e202800:lambda a,b:a+b,0x1e203800:lambda a,b:a-b}
def op(w,r):
 w=int(w,16);r[w&31]=f(ops[w&0xffe0fc00](r[(w>>5)&31],r[(w>>16)&31]))
def rng_ref(s,lo,hi):
 a=state(s);b=state(a);r={0:f(a),1:f(den),2:f(b),3:f(den)}
 for w in W['rng_unit']['words'][22:24]:op(w,r)
 r[2]=f(den)
 for w in W['rng_unit']['words'][25:27]:op(w,r)
 r[1]=f((hi+1-lo)&0xffffffff);op(W['rng_integer']['words'][4],r)
 return lo+int(r[0]),b
# High-level translation with explicit single-precision operations.
def rng_port(s,lo,hi):
 a=(s*1103515245+12345)%2**31;b=(a*1103515245+12345)%2**31
 u=f(f(f(a)/2**31)+f(f(f(b)/2**31)/2**31));return lo+int(f(u*f(hi+1-lo))),b
s=1;expected=[1103527590,377401575,662824084,1147902781]
for x in expected:s=state(s);assert s==x
assert rng_port(1,-30,30)==(1,377401575)
# Check the f32 rounded upper endpoint instead of silently claiming strict bounds.
edge=((mask-inc)*pow(mul,-1,2**31))&mask
assert state(edge)==mask and rng_port(edge,-30,30)[0]==31
count=0
for s in list(range(0,10000))+[edge,mask,0xffffffff]:
 for lo,hi in [(-30,30),(0,0),(-100,100),(0,1000),(-400,-10)]:
  assert rng_ref(s,lo,hi)==rng_port(s,lo,hi);count+=1
align=0
for raw in range(-50,51,5):
 for aligned in range(-30,31,5):
  for weight in [0.,.1,.25,.5,.75,1.]:
   for shift in [-5.,0.,5.]:
    for mn in [True,False]:
     r={15:f(1),10:f(weight),8:f(raw),13:f(aligned),0:f(shift)}
     for w in W['alignment_min' if mn else 'alignment_max']['words'][:5]:op(w,r)
     blended=f(f(f(aligned)*f(weight))+f(f(raw)*f(1-f(weight))))
     assert r[1]==f(blended-f(shift) if mn else blended+f(shift));align+=1
# Recovered nonlinear ranged transformation with original constants and instruction ordering.
settings=ET.parse(R/'source_data/config/internalSettings.xml').getroot(); m=settings.find('./ModifiedAlignFormula/DamageAttribute').attrib
assert m=={'Name':'RangedDamage','DamageMultiplier':'1.4','NetDamage':'0.3','MinAttributeDifference':'0','ApplyTo':'Player'}
assert float(settings.find('DamageDoublingRange').get('Value'))==10.
for x in range(0,1001):
 q=powf(f(1.4),f(-x/10));r={15:f(1),8:f(.3),11:q}
 for w in W['modified_log']['words'][:4]:op(w,r)
 ref=f(10*f(math.log(r[0])/math.log(2)))
 port=f(10*f(math.log(f(f(1-f(f(1-f(.3))*q))/f(.3)))/math.log(2)))
 assert ref==port;align+=1
p=R/'source_data/config/perks.xml';assert sha(p.read_bytes())==D['perks_sha256']
perks=ET.parse(p).getroot();bomb=next(x for x in perks.iter('Perk') if x.get('Name')=='PERK_ITEM_SPECIAL_TIME_BOMB');assert any(x.get('Damage')=='0.23 * ?PlayerParameter[Me].DamageConverter * _Base' for x in bomb.iter('SetHit'))
forge=json.loads((R/'assets/data/forge_aspect.json').read_text());assert len(forge['scale'])==52 and forge['relative_range']==[-30,30]
for n,needles in {'src/native_damage_math.rs':['wrapping_mul(1_103_515_245)','r1 / DENOM + (r2 / DENOM) / DENOM','base.wrapping_add(native_random_inclusive','pub fn modified_align_delta'], 'src/forge_economy.rs':['native_damage_math::random_aspect','*rng=state as u64'], 'src/enchant.rs':['23.*attacker_converter*base.max(0.)','transfer_damage(actual,base.abs()/10000.,crate::damage::converter(b),attacker_converter)']}.items():
 s=(R/n).read_text();assert all(x in s for x in needles),n
ap=argparse.ArgumentParser();ap.add_argument('--apk',type=Path);args=ap.parse_args()
if args.apk:
 with zipfile.ZipFile(args.apk) as z:
  b=z.read('lib/arm64-v8a/libil2cpp.so');m=z.read(next(n for n in z.namelist() if n.endswith('/global-metadata.dat')))
 assert sha(b)==D['il2cpp_sha256'] and sha(m)==D['metadata_sha256']
 for name,a in W.items():assert b[a['va']-0x4000:a['va']-0x4000+4*len(a['words'])]==b''.join(struct.pack('<I',int(w,16)) for w in a['words']),name
 refs=[];base=0x1b5d508
 for i,(w,) in enumerate(struct.iter_unpack('<I',memoryview(b)[0x1b59508:0x1b59508+0x22c1b5c])):
  if w&0xfc000000==0x94000000:
   v=w&0x3ffffff;v-=0x4000000 if v>=0x2000000 else 0
   if base+(i+v)*4==0x339a390:refs.append(base+i*4)
 assert refs==D['setter_direct_bl'],refs
 v=D['literal'];h=struct.unpack_from('<8I',m,8);idx=v['index'];assert struct.unpack_from('<Q',b,v['slot']-0xc000)[0]==((5<<29)|(idx<<1)|1)
 l,o=struct.unpack_from('<II',m,h[0]+idx*8);assert m[h[2]+o:h[2]+o+l].decode()==v['name']
 assert any(addr==v['got'] and add==v['slot'] for addr,info,add in struct.iter_unpack('<QQq',b[0x357b8:0x357b8+0xb5a8c8]))
 print(f'APK: {len(W)} slices, {sum(len(a["words"]) for a in W.values())} instruction words, {len(refs)} direct setter calls, RandomAspect literal verified.')
print(f'Preview14: {count} RNG comparisons, {align} alignment arithmetic comparisons; no native full-function execution or Rust compilation.')
