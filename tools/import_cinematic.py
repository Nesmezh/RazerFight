#!/usr/bin/env python3
"""Import original staged animations and source camera parameters (research only)."""
import collections, hashlib, json, math, pathlib, struct, sys, zipfile, xml.etree.ElementTree as ET
from probe import unpack
from serial import objects
from import_apk import text
R=pathlib.Path(__file__).resolve().parents[1]
def decode(raw):
 n,=struct.unpack_from('<I',raw); assert 0<n<5000; p=4; frames=[]; roots=[]
 for _ in range(n):
  flag,count=struct.unpack_from('<BI',raw,p); p+=5; assert 67<=count<=256
  pts=list(struct.iter_unpack('<fff',raw[p:p+count*12])); p+=count*12
  assert len(pts)==count and all(math.isfinite(v) and abs(v)<100000 for q in pts for v in q)
  roots.append(pts[18][0]);frames.append([[q[0]-pts[18][0],q[1]] for q in pts[:67]])
 assert p==len(raw) or (p+1==len(raw) and raw[p:]==b'\1')
 return frames,roots

def definitions():
 root=ET.parse(R/'source_data/config/animations/moves.xml').getroot(); out=[]
 for m in root.iter('Move'):
  name=m.get('Name',''); tpl=m.get('Template','').split('|'); f=m.get('FileName','')
  if not f.lower().endswith('.bytes'):continue
  kind='win' if 'Win' in tpl and name.startswith('Win_') else 'left' if 'StartStance' in tpl and 'StanceLeft' in tpl else 'right' if 'StartStance' in tpl and 'StanceRight' in tpl else None
  if not kind:continue
  # Only explicit weapon locks, no invented aliases. Fists intro has no weapon lock.
  locks=m.find('Locks'); screens={i.get('Name') for i in locks.iter('Screen')} if locks is not None else set()
  if screens and 'Fight' not in screens:continue
  families=sorted({i.get('SubType') for i in locks.iter('Item') if i.get('Type')=='Weapon' and i.get('SubType')}) if locks is not None else []
  if not families and name.startswith('FistsStartStance'):families=['Fists']
  if not families:continue
  out.append(dict(name=name,kind=kind,families=families,clip=pathlib.Path(f).stem.lower(),first=int(m.get('FirstFrame','1')),end=int(m.get('EndFrame','0')),mid=max(1,int(m.get('MidFrames','2'))),priority=int(m.get('Priority','0')),pack=m.get('PackName','')))
 return out

def main(apk):
 defs=definitions(); required={d['clip'] for d in defs}; sources=collections.defaultdict(set)
 for x in json.loads((R/'analysis/apk_report.json').read_text())['text_assets']:
  if x['name'].lower() in required:sources[x['source'].partition(':')[0]].add(x['name'].lower())
 for b in json.loads((R/'analysis/bundle_catalog.json').read_text()):
  for x in b['text_assets']:
   if x['name'].lower() in required:sources[b['name']].add(x['name'].lower())
 clips={}; tracks={}; prov={}; errors=[]
 with zipfile.ZipFile(apk) as z:
  for entry,want in sources.items():
   if want<=clips.keys():continue
   try:
    b=z.read(entry); files=unpack(b) if b.startswith(b'UnityFS\0') else [(b'',b)]
    for cab,data in files:
     if len(data)<48 or struct.unpack_from('>I',data,8)[0]!=22:continue
     for pid,cl,d in objects(data):
      if cl!=49:continue
      name,raw=text(d); k=name.lower()
      if k not in want or k in clips:continue
      try:
       frames,roots=decode(raw);clips[k]=frames;tracks[k]=roots;prov[k]={'entry':entry,'cab':cab.decode(),'path_id':pid,'sha256':hashlib.sha256(raw).hexdigest(),'frames':len(frames)}
      except Exception as e:errors.append([k,entry,str(e)])
   except Exception as e:errors.append([entry,str(e)])
 mappings={}
 for d in sorted(defs,key=lambda x:x['priority']):
  if d['clip'] not in clips or not 1<=d['first']<=len(clips[d['clip']]):continue
  for family in d['families']:mappings.setdefault(family,{})[d['kind']]=dict({k:d[k] for k in ('name','clip','first','mid')},end=max(d['first'],min(d['end'] or len(clips[d['clip']]),len(clips[d['clip']]))))
 used={d['clip'] for f in mappings.values() for d in f.values()};clips={k:v for k,v in clips.items() if k in used};prov={k:v for k,v in prov.items() if k in used}
 cfg=ET.parse(R/'source_data/config/internalSettings.xml').getroot(); cam=cfg.find('Camera/CameraSettings'); hits=cfg.find('HitEffects'); assert cam is not None and hits is not None
 data={'camera':dict(cam.attrib),'hit_effects':{h.get('Type'):dict(h.attrib) for h in hits},'slow_motion':dict(cfg.find('SlowMotion').attrib),'families':mappings,'clips':clips,'root_tracks':{k:tracks[k] for k in clips}}
 target=R/'assets/data/cinematic.json';target.write_text(json.dumps(data,separators=(',',':')))
 report={'clips':prov,'missing_clips':sorted(required-clips.keys()),'rejected':errors,'families':len(mappings),'mappings':sum(map(len,mappings.values())),'frames':sum(map(len,clips.values())),'data_sha256':hashlib.sha256(target.read_bytes()).hexdigest()};(R/'analysis/cinematic_report.json').write_text(json.dumps(report,indent=2));print({k:v for k,v in report.items() if k not in ('clips','rejected')})
if __name__=='__main__':main(sys.argv[1])
