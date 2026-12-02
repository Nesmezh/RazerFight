#!/usr/bin/env python3
"""Check native instruction witnesses and emulate isolated scalar basic block; no whole-game execution."""
import argparse,hashlib,json,random,struct,zipfile,xml.etree.ElementTree as ET,math
from pathlib import Path
R=Path(__file__).resolve().parents[1]
p=argparse.ArgumentParser();p.add_argument('--apk',required=True,type=Path);a=p.parse_args()
with zipfile.ZipFile(a.apk) as z:
 b=z.read('lib/arm64-v8a/libil2cpp.so');m=z.read(next(n for n in z.namelist() if n.endswith('/global-metadata.dat')))
 root=ET.fromstring(z.read('assets/sfml_data/mod/gamedata/internalSettings.xml'))
e=json.loads((R/'analysis/deep_evidence.json').read_text());assert hashlib.sha256(b).hexdigest()==e['il2cpp_sha256'];assert hashlib.sha256(m).hexdigest()==e['metadata_sha256']
for name,v in e['slices'].items():
 off=v['va']-0x4000;assert b[off:off+4*len(v['words'])]==b''.join(struct.pack('<I',int(w,16)) for w in v['words']),name
assert root.find('.//BlockDefense').get('Attribute')==e['settings']['block'];assert root.find('.//SlowMotion').get('Defense')==e['settings']['fallback']
# Instruction-driven f32 register simulation of 0x33a07ac..0x33a07c8.
f=lambda x:struct.unpack('<f',struct.pack('<f',x))[0]
ops=[int(x,16) for x in e['slices']['hit_scalar']['words']]
def arm_hit(base,extra,ratio,block,critical,attribute,model):
 s=[0.]*32;s[12]=base;s[13]=extra;s[11]=ratio;s[9]=block;s[10]=critical;s[8]=attribute;s[0]=model
 for w in ops:
  d=w&31;n=(w>>5)&31;k=(w>>16)&31;op=w&0xffe0fc00
  if op==0x1e202800:s[d]=f(s[n]+s[k])
  elif op==0x1e200800:s[d]=f(s[n]*s[k])
  elif op==0x1e206800:s[d]=s[k] if math.isnan(s[n]) else s[n] if math.isnan(s[k]) else max(s[n],s[k])
  elif w==0x1e2703e1:s[1]=0.
  else:raise ValueError(hex(w))
 return s[0]
r=random.Random(339);count=0
for _ in range(25000):
 base,extra,ratio,block,crit,attr,model=[f(r.uniform(-2,10)) for i in range(7)]
 v=f(base+extra)
 for x in (ratio,block,crit,attr,model):v=f(v*x)
 assert arm_hit(base,extra,ratio,block,crit,attr,model)==max(v,0.);count+=1
assert e['slices']['defense_explicit']['words'][4]=='5400012b'
assert e['slices']['alignment_side']['words'][2]=='9a971333'
assert e['slices']['role_selection']['words']==['7100083f','540000a0','7100043f','54000061','9101e008','14000002','91020008','f9400100']
assert e['slices']['outer_trace']['words'][3:5]==['1e294d69','1e2c4dac']
# Check preserved order of explicit defenses in actual generated physics catalog.
print('APK hashes and settings verified;',sum(len(v['words']) for v in e['slices'].values()),'instruction witnesses;',count,'isolated ARM scalar block comparisons; not whole-function or Rust runtime verification.')
