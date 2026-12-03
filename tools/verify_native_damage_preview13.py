#!/usr/bin/env python3
"""Check scalar AArch64 instruction witnesses, not the complete native controller or Rust execution."""
import argparse, ctypes, hashlib, json, math, struct, zipfile
from pathlib import Path
R=Path(__file__).resolve().parents[1]
D=json.loads((R/'analysis/native_damage_preview13.json').read_text()); W=D['scalar_witnesses']; S=D['settings']
sha=lambda b:hashlib.sha256(b).hexdigest()
f32=lambda x:struct.unpack('<f',struct.pack('<f',x))[0]
exp2=ctypes.CDLL('libm.so.6').exp2f;exp2.argtypes=[ctypes.c_float];exp2.restype=ctypes.c_float
ops={0x1e200800:lambda a,b:a*b,0x1e201800:lambda a,b:a/b,0x1e202800:lambda a,b:a+b,0x1e203800:lambda a,b:a-b}
def target(w,pc):
 i=w&0x3ffffff;return pc+4*(i-(1<<26) if i&(1<<25) else i)
def run(name,r):
 a=W[name];r={k:f32(v) for k,v in r.items()}
 for i,h in enumerate(a['words']):
  w=int(h,16);rd=w&31;rn=(w>>5)&31;rm=(w>>16)&31
  if w&0xffe0fc00 in ops:r[rd]=f32(ops[w&0xffe0fc00](r[rn],r[rm]))
  elif w==0x1e214101:r[1]=-r[8]
  elif w==0x1e3e1001:r[1]=-1.0
  elif w==0x5e21d800:r[0]=f32(int(r[0]))
  elif w&0x7c000000==0x14000000:
   assert target(w,a['va']+4*i)==0x3e1f1b0,(name,h);r[0]=exp2(r[0])
  else:raise AssertionError((name,h))
 return r
count=0
def close(a,b):
 global count
 assert math.isclose(a,b,rel_tol=3e-6,abs_tol=1e-8),(a,b);count+=1
A=S['Aspect'];ran=A['DoublingRange'];lim=A['Limit'];anti=A['Antilimit']
for a in range(-500,2501,25):
 for b in range(-500,2501,25):
  x=a-b
  if x<0:y=run('aspect_negative',{8:x,0:ran,9:anti})[0];ref=anti+2**(x/ran)
  else:y=run('aspect_positive',{8:x,0:ran,9:lim,10:lim})[0];ref=lim-(lim-1)*2**(-x/ran)
  close(y,ref)
for a in range(-60,61):
 for b in range(-60,61):
  x=a-b;close(run('damage_exp2_tail',run('damage_divide',{8:x,0:S['DamageDoublingRange']}))[0],2**(x/S['DamageDoublingRange']))
for i in range(-50000,50001,100):close(run('attribute_factor',{0:i,8:S['attribute_base']})[0],2**(i*S['attribute_base']))
for damage in [0,.5,1,25,100]:
 for factor in [.1,.5,1,2]:
  for n in [.25,.5,1,2,4]:
   for d in [.25,.5,1,2,4]:close(run('converter_ratio',{8:damage,10:factor,9:n,0:d})[0],damage*factor*n/d)
for name,addr in [('aspect_dispatch',0x3018aac),('damage_expression_dispatch',0x339a9b0),('damage_wrapper',0x33c1444)]:
 a=W[name]
 # Damage expression dispatch is the converter getter, not the exp2 routine.
 assert target(int(a['words'][0],16),a['va'])==addr,(name,hex(target(int(a['words'][0],16),a['va'])))
assert W['converter_default']['words'][0]=='1e2e1000' and W['converter_hit']['words'][-1]=='1e200900'
assert W['attribute_disabled']['words'][0]=='1e2e1000'
assert target(int(W['converter_recursive']['words'][1],16),W['converter_recursive']['va']+4)==0x339a390
for name,needles in {'src/native_damage_math.rs':['(delta / range).exp2()','antilimit + (delta / range).exp2()','limit - (limit - 1.0) * (-delta / range).exp2()','damage * converter','(damage_percent / 100.0) / converter'], 'src/damage.rs':['native_damage_math::ordered_hit','converter:converter(a)'], 'src/enchant.rs':['normalize_hit','transfer_damage'], 'src/combat_fidelity.rs':['native_damage_math::aspect']}.items():
 s=(R/name).read_text()
 for n in needles:assert n in s,(name,n)
assert sha((R/'source_data/config/internalSettings.xml').read_bytes())==D['source']['settings_sha256']
ap=argparse.ArgumentParser();ap.add_argument('--apk',type=Path);args=ap.parse_args()
if args.apk:
 with zipfile.ZipFile(args.apk) as z:
  b=z.read('lib/arm64-v8a/libil2cpp.so');m=z.read(next(n for n in z.namelist() if n.endswith('/global-metadata.dat')))
 assert sha(b)==D['source']['il2cpp_sha256'] and sha(m)==D['source']['metadata_sha256'];assert struct.unpack_from('<H',b,18)[0]==183;assert struct.unpack_from('<I',m,4)[0]==31
 for name,a in W.items():assert b[a['va']-0x4000:a['va']-0x4000+4*len(a['words'])]==b''.join(struct.pack('<I',int(w,16)) for w in a['words']),name
 h=struct.unpack_from('<8I',m,8);wanted={v['got']:v['slot'] for v in D['literal_refs'].values()};got={addr:add for addr,info,add in struct.iter_unpack('<QQq',b[0x357b8:0x357b8+0xb5a8c8]) if addr in wanted};assert got==wanted
 for name,v in D['literal_refs'].items():
  idx=v['literal_index'];assert struct.unpack_from('<Q',b,v['slot']-0xc000)[0]==((5<<29)|(idx<<1)|1)
  l,o=struct.unpack_from('<II',m,h[0]+idx*8);assert m[h[2]+o:h[2]+o+l].decode()==name
 print(f'APK verified: {len(W)} instruction slices, {sum(len(a["words"]) for a in W.values())} words, {len(got)} metadata references.')
print(f'Native scalar arithmetic: {count} instruction-emulation comparisons; Rust source wiring checked (not compiled).')
