#!/usr/bin/env python3
"""Extract selected original assets and inventory APK, no native code execution."""
import argparse, collections, hashlib, json, os, re, shutil, struct, tempfile, zipfile, xml.etree.ElementTree as ET
from pathlib import Path
from serial import objects
from probe import unpack
ROOT=Path(__file__).resolve().parents[1]
CLIPS='stance_idle step_forward step_back high_punch heavy_punch front_kick low_kick jump forward_roll back_roll middle_block middle_hit middle_hit_fall one_handed_sword_idle one_handed_sword_step_forward one_handed_sword_step_back one_handed_sword_slash one_handed_sword_heavy_slash'.split()
TEXTURES={'dojo_bg_low','dojo_atlas_layer1_low','dojo_atlas_layer2_low','dojo_atlas_layer3_low'}
P='assets/sfml_data/mod/'
def named(d):
 n=struct.unpack_from('<I',d)[0]; assert 0<n<10000; return d[4:4+n].decode(),(4+n+3)&~3
def text(d):
 name,p=named(d); l=struct.unpack_from('<I',d,p)[0]; assert p+4+l<=len(d); return name,d[p+4:p+4+l]
def extract(z,root,full=False):
 raw=root/'source_data'; raw.mkdir(exist_ok=True); (raw/'clips').mkdir(exist_ok=True); (raw/'textures').mkdir(exist_ok=True); (raw/'config').mkdir(exist_ok=True)
 report={'apk_entries':len(z.infolist()),'uncompressed_bytes':sum(x.file_size for x in z.infolist()),'groups':dict(collections.Counter(n.split('/')[0] for n in z.namelist())), 'text_assets':[], 'textures':[], 'errors':[], 'bundles':[], 'xml':[], 'native':[], 'selected':{}}
 def write(rel,data,source):
  out=root/rel;out.parent.mkdir(parents=True,exist_ok=True);out.write_bytes(data);report['selected'][str(rel)]={'source':source,'sha256':hashlib.sha256(data).hexdigest(),'bytes':len(data)}
 def scan(b,src):
  if len(b)<48 or struct.unpack_from('>I',b,8)[0]!=22:return
  for path,cl,d in objects(b):
   if cl==49:
    name,v=text(d);report['text_assets'].append({'name':name,'source':src,'path_id':path,'bytes':len(v),'head_hex':v[:16].hex()})
    if name in CLIPS:write(Path('source_data/clips')/(name+'.bytes'),v,src+':'+str(path))
   elif cl==28:
    name,p=named(d); report['textures'].append({'name':name,'source':src,'path_id':path})
    if name in TEXTURES:
     _,_,w,h,size,_,fmt,_=struct.unpack_from('<8I',d,p); assert fmt in (45,47) and struct.unpack_from('<I',d,p+92)[0]==size
     write(Path('source_data/textures')/(name+'.bin'),d[p+96:p+96+size],src+':'+str(path));write(Path('source_data/textures')/(name+'.json'),json.dumps({'w':w,'h':h,'format':fmt}).encode(),src)
 for info in z.infolist():
  n=info.filename
  if n.startswith('lib/'):
   with z.open(n) as f: header=f.read(64)
   report['native'].append({'name':n,'bytes':info.file_size,'elf_magic':header[:4].hex(),'machine':struct.unpack_from('<H',header,18)[0] if header[:4]==b'\x7fELF' else None})
  if n.endswith('global-metadata.dat'):
   with z.open(n) as f: b=f.read(8)
   report['il2cpp_metadata']={'source':n,'magic':b[:4].hex(),'version':struct.unpack_from('<I',b,4)[0],'bytes':info.file_size}
  if n.startswith(P) and n.endswith('.xml'):
   try:
    b=z.read(n);r=ET.fromstring(b.decode('cp1251') if b'Windows-1251' in b[:100] else b);report['xml'].append({'name':n,'root':r.tag,'elements':sum(1 for _ in r.iter())})
    if n.startswith(P+'gamedata/'):
     rel=Path('source_data/config')/n[len(P+'gamedata/'):];write(rel,b,n)
   except Exception as e:report['errors'].append([n,str(e)])
  if n.startswith(P+'gamedata/') and n.endswith(('.json','.toml')):
   rel=Path('source_data/config')/n[len(P+'gamedata/'):];write(rel,z.read(n),n)
  if n.startswith(P+'UI/Atlases/FightButtons/') and n.endswith('.png'):
   write(Path('assets/ui')/Path(n).name,z.read(n),n)
  if n.startswith(P+'UI/zones/') and n.endswith('.png'):
   # original map data retained in source only, not an active arena
   if Path(n).name=='Map1_RF2.png':write(Path('assets/ui')/Path(n).name,z.read(n),n)
  if n.startswith('assets/bin/Data/') and not n.endswith(('.resS','.resource')):
   try:
    with z.open(n) as f: h=f.read(48)
    if len(h)>=48 and struct.unpack_from('>I',h,8)[0]==22:scan(z.read(n),n)
   except Exception as e:report['errors'].append([n,str(e)])
  if '/bundles/' in n:
   with z.open(n) as f:h=f.read(32)
   report['bundles'].append({'name':n,'bytes':info.file_size,'magic':h[:8].hex()})
   if (full or n.endswith('/ADDITIONAL/ANIMATIONS')) and h.startswith(b'UnityFS\0'):
    try:
     for cab,b in unpack(z.read(n)):
      if not cab.endswith((b'.resource',b'.resS')):scan(b,n+':'+cab.decode())
    except Exception as e:report['errors'].append([n,str(e)])
 (root/'analysis').mkdir(exist_ok=True)
 (root/'analysis/apk_report.json').write_text(json.dumps(report,indent=2,ensure_ascii=False))
 missing=[c for c in CLIPS if not (raw/'clips'/f'{c}.bytes').exists()]
 if missing:raise ValueError(f'Missing required clips: {missing}')
 print('APK:',report['apk_entries'],'entries;',len(report['text_assets']),'TextAssets;',len(report['bundles']),'bundles;',len(report['errors']),'scan errors')
def main():
 p=argparse.ArgumentParser();p.add_argument('--apk',type=Path);p.add_argument('--parts',type=Path);p.add_argument('--full',action='store_true');a=p.parse_args()
 if a.apk:
  with zipfile.ZipFile(a.apk) as z:extract(z,ROOT,a.full)
 elif a.parts:
  files=sorted(a.parts.glob('SF2_mod.zip.[0-9][0-9][0-9]'));assert [int(f.suffix[1:]) for f in files]==list(range(1,18)), 'Expected parts .001–.017'
  with tempfile.TemporaryDirectory() as td:
   full=Path(td)/'full.zip'; apk=Path(td)/'source.apk'
   with full.open('wb') as dst:
    for f in files:
     with f.open('rb') as src:shutil.copyfileobj(src,dst,1024*1024)
   with zipfile.ZipFile(full) as z:
    names=[x for x in z.namelist() if x.lower().endswith('.apk')];assert len(names)==1
    with z.open(names[0]) as src,apk.open('wb') as dst:shutil.copyfileobj(src,dst,1024*1024) # CRC checked by ZipExtFile
   with zipfile.ZipFile(apk) as z:extract(z,ROOT,a.full)
 else:p.error('provide --apk or --parts')
if __name__=='__main__':main()
