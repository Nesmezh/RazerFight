#!/usr/bin/env python3
"""Import cast clips and original launch events without changing the existing physics databases."""
import json,struct,hashlib,zipfile,xml.etree.ElementTree as ET,sys,math,collections
from pathlib import Path
from probe import unpack
from serial import objects
from import_apk import text
def read_frames(b):
 # Same binary layout as the original humanoid tracks. Boss clips also use
 # frame tags 6 and 255; their semantics remain unknown, but pose coordinates
 # are exact. Validate complete byte consumption and all 67-node frames.
 n,=struct.unpack_from('<I',b);assert 0<n<=10000;off=4;frames=[];flags=[]
 for _ in range(n):
  flag,c=struct.unpack_from('<BI',b,off);off+=5;assert flag in {0,1,2,3,4,5,6,255} and 0<c<2000 and off+c*12<=len(b)
  pts=list(struct.iter_unpack('<fff',b[off:off+c*12]));off+=c*12
  assert len(pts)==c and all(math.isfinite(x) for p in pts for x in p)
  frames.append(pts);flags.append(flag)
 assert off==len(b) or (off+1==len(b) and b[off:]==b'\1');return frames,dict(collections.Counter(flags))
R=Path(__file__).resolve().parents[1]; C=R/'source_data/config/animations/moves.xml'; roots=ET.parse(C).getroot().find('Moves'); M=json.loads((R/'assets/data/magic.json').read_text()); types=set(); selected={}; candidates={}
names=['TitanThrowForward','TitanThrowForwardV','KiboAbilityStartPlayer','KiboAbilityStartPlayerHit','KiboHit','MinePlayerBot','MineStartBot','MineIdleBot','HoaxenSpikeStrikePlayer','DirectorHoaxenSpikeStrikePlayer','HoaxenPierceHit']
for fam,seq in [('LongKatana',['Player','Start','End']),('BigNaginata',['Player','Start']),('BigMagariYari',['Player','Start']),('UniqGlaive',['Player','Start','End'])]:names.extend('Assistant'+fam+x for x in seq)
extra={n:n for n in names}
for sub,n in extra.items():
 m=roots.find(f"*[@Name='{n}']")
 if m is not None:selected[sub]=m
types=set(extra); wanted={Path(m.get('FileName')).stem.lower() for m in selected.values()}
for q in json.loads((R/'analysis/apk_report.json').read_text())['text_assets']:
 if q['name'].lower() in wanted:candidates.setdefault(q['source'].split(':')[0],set()).add(q['name'].lower())
for b in json.loads((R/'analysis/bundle_catalog.json').read_text()):
 for q in b['text_assets']:
  if q['name'].lower() in wanted:candidates.setdefault(b['name'],set()).add(q['name'].lower())
found={}; seq={}; prov={}; S=R/'source_data/boss191';S.mkdir(exist_ok=True)
with zipfile.ZipFile(sys.argv[1]) as z:
 for src,ns in candidates.items():
  if ns<=found.keys():continue
  blob=z.read(src); files=unpack(blob) if blob.startswith(b'UnityFS\0') else [(b'',blob)]
  for cab,d in files:
   if len(d)<48 or struct.unpack_from('>I',d,8)[0]!=22:continue
   for pid,cl,raw in objects(d):
    if cl!=49:continue
    n,b=text(raw);n=n.lower()
    if n not in ns or n in found:continue
    try:fs,flags=read_frames(b)
    except (AssertionError,ValueError,struct.error):continue
    found[n]=b;seq[n]=fs;prov[n]={'source':src,'path_id':pid,'sha256':hashlib.sha256(b).hexdigest(),'frame_tags':flags,'frames':len(fs),'node_counts':sorted(set(map(len,fs)))};(S/(n+'.bytes')).write_bytes(b)
casts={}; clips={}
for n,fs in seq.items():
 if any(len(f)!=67 for f in fs):continue
 clips['boss191_'+n]={'fps':30,'frames':[{'page':0,'rect':[0]*4,'offset':[0]*2,'size':[0]*2,'points':[[p[0]-f[18][0],p[1]] for p in f]} for f in fs],'root':[f[18][0] for f in fs],'depth':[[p[2] for p in f[:67]] for f in fs]}
for sub,m in selected.items():
 n=Path(m.get('FileName')).stem.lower()
 if n not in found or any(len(f)!=67 for f in seq[n]):continue
 launch=[int(x.get('Frame','1')) for x in m.findall('./Actions/CreatePlayer') if x.get('Frame','1').isdigit()]
 casts[sub]={'clip':'boss191_'+n,'move':m.get('Name'),'spawn_frame':min(launch) if launch else None,'first_frame':int(m.get('FirstFrame','1'))}
(R/'assets/data/boss191_casts.json').write_text(json.dumps({'casts':casts,'clips':clips},separators=(',',':'),allow_nan=False))
(R/'analysis/boss191_cast_report.json').write_text(json.dumps({'source_hashes':prov,'casts':casts,'missing_subtypes':sorted(types-casts.keys()),'frames':sum(map(len,seq.values()))},indent=2));print('Original casts',len(casts),'clips',len(clips),'frames',sum(map(len,seq.values())),'missing',sorted(types-casts.keys()))
