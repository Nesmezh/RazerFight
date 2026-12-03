#!/usr/bin/env python3
"""Extract exact source shader objects and programs from primary Unity serialized files."""
import hashlib,json,re,struct,sys,zipfile
from pathlib import Path
import lz4.block
from serial import objects
from import_apk import named
R=Path(__file__).resolve().parents[1];O=R/'source_data/shaders_preview22';O.mkdir(exist_ok=True)
SHA=lambda b:hashlib.sha256(b).hexdigest()
U=lambda b,o:struct.unpack_from('<I',b,o)[0]
SPECS={('globalgamemanagers.assets',3):('Mesh/Colored',3096),('0000000000000000f000000000000000',5):('Legacy Shaders/Particles/Alpha Blended',3236),('0000000000000000f000000000000000',6):('Mobile/Particles/Additive',2880),('0000000000000000f000000000000000',7):('Mobile/Particles/Alpha Blended',2884),('37e5bcf76a14a214682d1f37d25792e1',1):('UI/AdditiveColor',3724)}
def save(name,b):
 (O/name).write_bytes(b);return {'file':name,'sha256':SHA(b),'bytes':len(b)}
def run(apk):
 results=[];materials=[];all_shaders=[]
 with zipfile.ZipFile(apk) as z:
  for info in z.infolist():
   src=info.filename
   if not src.startswith('assets/bin/Data/') or src.endswith(('.resS','.resource')) or info.file_size<48:continue
   with z.open(info) as f:h=f.read(48)
   if struct.unpack_from('>I',h,8)[0]!=22:continue
   for pid,cls,b in objects(z.read(info)):
    if cls==21:
     n,_=named(b);materials.append({'source':src,'path_id':pid,'name':n,'sha256':SHA(b),'bytes':len(b),'gradient_properties':b'_ModelsColor' in b and b'_OutlineShift' in b})
    if cls!=48:continue
    all_shaders.append({'source':src,'path_id':pid,'sha256':SHA(b),'bytes':len(b)})
    spec=SPECS.get((src.rsplit('/',1)[-1],pid))
    if not spec:continue
    name,p=spec;assert name.encode() in b
    stem=src.rsplit('/',1)[-1]+'_'+str(pid);record={'name':name,'source':src,'path_id':pid,**save(stem+'.bin',b),'programs':[]};n=U(b,p);p+=4;platforms=[U(b,p+4*i) for i in range(n)];p+=4*n
    nested=[]
    for _ in range(3):
     assert U(b,p)==n;p+=4;rows=[]
     for _ in range(n):
      count=U(b,p);p+=4;rows.append([U(b,p+4*i) for i in range(count)]);p+=4*count
     nested.append(rows)
    size=U(b,p);p+=4;blob=b[p:p+size];assert len(blob)==size
    for pl,offs,lens,sizes in zip(platforms,*nested):
     assert len(offs)==len(lens)==len(sizes)
     for j,(off,le,sz) in enumerate(zip(offs,lens,sizes)):
      assert off+le<=len(blob);raw=lz4.block.decompress(blob[off:off+le],uncompressed_size=sz);pre=stem+f'_platform{pl}_{j}';pr={'platform':pl,**save(pre+'.bin',raw),'glsl':[]}
      for k,m in enumerate(re.finditer(rb'#ifdef VERTEX\n#version',raw)):
       pos=m.start();l=U(raw,pos-4);code=raw[pos:pos+l]
       if len(code)!=l or b'#ifdef FRAGMENT' not in code or b'\x00' in code:continue
       code.decode('ascii');pr['glsl'].append(save(pre+f'_{k}.glsl',code))
      record['programs'].append(pr)
    results.append(record)
 assert len(results)==5 and len(materials)==32
 assert not any(m['gradient_properties'] for m in materials)
 report={'objects':results,'material_inventory':materials,'shader_inventory':all_shaders,'notes':'Primary Mesh/Colored is a flat premultiplied uniform color shader, not the gradient variant from LOCATIONS_DOJO. The Mobile/Particles/Additive fragment multiplies texture by clamped vertex color; shader-to-effect bindings remain unverified.'}
 (R/'analysis/core_shaders_preview22.json').write_text(json.dumps(report,indent=2)+'\n')
 print('Core:',len(results),'exact shader objects,',sum(len(p['glsl']) for x in results for p in x['programs']),'GLSL programs;',len(materials),'materials inventoried;',len(all_shaders),'shader records inventoried')
if __name__=='__main__':run(sys.argv[1])
