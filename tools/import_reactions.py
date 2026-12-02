#!/usr/bin/env python3
"""Import generic original hit/block/fall reactions from the provided APK."""
import argparse,json,struct,zipfile,hashlib,xml.etree.ElementTree as E
from pathlib import Path
from serial import objects
from probe import unpack
from import_apk import text
from import_equipment import frames
R=Path(__file__).resolve().parents[1]; S=R/'source_data/reactions';D=R/'assets/equipment'
GROUPS={'guard':'HighBlock HighBlockPlus MiddleBlock MiddleBlockPlus SweepBlock OverheadBlock HighBlockHeavy MiddleBlockHeavy SweepBlockHeavy OverheadBlockHeavy','hit':'HighHitPlusStable MiddleHitHeavyStable HighHitShort HighHitShortPlus MiddleHitShort MiddleHitShortPlus HighHit HighHitPlus MiddleHit MiddleHitPlus SweepHit LowHit SpinningHit OverheadHit HighHitHeavy MiddleHitHeavy MiddleHitHeavyPlus HighHitHeavyStable SweepHitHeavy LowHitHeavy SpinningHitHeavy OverheadHitHeavy LowPullHitHeavy HighHitLong ElectrocutionHit ToxicHit RootHit MindThrowHit','fall':'HighHitFall MiddleHitFall SweepHitFall SpinningHitFall OverheadHitFall RatWaveHitFall WaterWaveHitFall'}
def run(apk):
 roots=E.parse(R/'source_data/config/animations/moves.xml').getroot().find('Moves'); names={n:g for g,ss in GROUPS.items() for n in ss.split()}; wanted={Path(m.get('FileName','')).stem.lower() for m in roots if m.get('Name') in names}; found={};prov={}; seq={}; candidates={}
 for q in json.loads((R/'analysis/apk_report.json').read_text())['text_assets']:
  if q['name'].lower() in wanted:candidates.setdefault(q['source'].split(':')[0],set()).add(q['name'].lower())
 for b in json.loads((R/'analysis/bundle_catalog.json').read_text()):
  for q in b['text_assets']:
   if q['name'].lower() in wanted:candidates.setdefault(b['name'],set()).add(q['name'].lower())
 with zipfile.ZipFile(apk) as z:
  for src,ns in candidates.items():
   if ns<=found.keys():continue
   b=z.read(src); files=unpack(b) if b.startswith(b'UnityFS\0') else [(b'',b)]
   for cab,d in files:
    if len(d)<48 or struct.unpack_from('>I',d,8)[0]!=22:continue
    for pid,cl,raw in objects(d):
     if cl!=49:continue
     n,blob=text(raw);n=n.lower()
     if n not in ns or n in found:continue
     try:pts=frames(blob)
     except Exception:continue
     found[n]=blob;seq[n]=pts;prov[n]={'source':src,'cab':cab.decode(),'path_id':pid,'sha256':hashlib.sha256(blob).hexdigest()}
 S.mkdir(exist_ok=True)
 for n,b in found.items():(S/(n+'.bytes')).write_bytes(b)
 mapping={k:{} for k in GROUPS}
 for m in roots:
  n=m.get('Name',''); clip=Path(m.get('FileName','')).stem.lower()
  if n not in names or clip not in seq:continue
  for e in m.findall('./Events/Hit'):
   if e.get('Name'):mapping[names[n]].setdefault(e.get('Name'),{'clip':clip,'move':n})
 (D/'reactions.json').write_text(json.dumps({'clips':seq,'mapping':mapping},separators=(',',':'),allow_nan=False))
 (R/'analysis/reaction_report.json').write_text(json.dumps({'clips':len(seq),'frames':sum(map(len,seq.values())),'mapping':{k:len(v) for k,v in mapping.items()},'missing':sorted(wanted-found.keys()),'sources':prov},indent=2)); print('reactions:',len(seq),'clips;',sum(map(len,seq.values())),'frames;', {k:len(v) for k,v in mapping.items()})
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('apk',type=Path);run(p.parse_args().apk)
