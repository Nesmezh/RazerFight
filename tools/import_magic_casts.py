#!/usr/bin/env python3
"""Import cast clips and original launch events without changing the existing physics databases."""
import json,struct,hashlib,zipfile,xml.etree.ElementTree as ET,sys
from pathlib import Path
from probe import unpack
from serial import objects
from import_apk import text
from build_ragdoll import read_frames
R=Path(__file__).resolve().parents[1]; C=R/'source_data/config/animations/moves.xml'; roots=ET.parse(C).getroot().find('Moves'); M=json.loads((R/'assets/data/magic.json').read_text()); types={m['subtype'] for m in M['magic'] if m['subtype']}; selected={}; candidates={}
# Prefer actual Magic locks, not names guessed from the texture.
for m in roots:
 t=m.get('Template',''); n=m.get('Name',''); f=m.get('FileName','');
 if not f or 'MagicPlayer' not in t or 'Director' in n or 'Shop' in n:continue
 for item in m.findall('./Locks//Item'):
  sub=item.get('SubType');
  if item.get('Type')=='Magic' and sub in types and sub not in selected:selected[sub]=m
# Explicit source-name links for internal magic/boss abilities which use Perk locks.
extra={'HermitStorm':'HermitStormPlayer','Earthquake':'ButcherEarthquakePlayer','FearRay':'PerkFearRayPlayer','RatWave':'RatWavePlayer','WarWhirl':'MagicWarAbilityPlayer','SporeOfDecay':'AbilitySporeOfDecayPlayer','HungerClaws':'PerkHungerClawsPlayer','GroundPunch':'GroundPunchPlayer','LagoonBall':'LagoonBallPlayer','MagicThorns':'MagicThornsPlayer','FuturistChestRayMagic':'MagicFuturistPlayer','MagicHungerClaws':'MagicHungerClawsPlayer','Mushroom':'MushroomPlayer','MagicKick':'MagicArcaneMartialArtMagicKickPlayer','MagicVolcano':'MagicVolcanoPlayer','MagicDragon':'MagicDragonSentinelPlayer','Sphere1':'RaidChargeSphere1Player','Sphere2':'RaidChargeSphere2Player','Sphere3':'RaidChargeSphere3Player','MindThrowNormal':'MindThrowPlayer2','TenebrisMagic':'TenebrisMagicPlayer','BossTeleport':'WidowTeleportationStart','BossPowerField':'GateKeeperPowerField','BossLightningChain':'LightingChainPlayer','BossGrasp':'BlacknessGraspAbilityPlayer'}
for sub,n in extra.items():
 m=roots.find(f"*[@Name='{n}']")
 if m is not None:selected[sub]=m
wanted={Path(m.get('FileName')).stem.lower() for m in selected.values()}
for q in json.loads((R/'analysis/apk_report.json').read_text())['text_assets']:
 if q['name'].lower() in wanted:candidates.setdefault(q['source'].split(':')[0],set()).add(q['name'].lower())
for b in json.loads((R/'analysis/bundle_catalog.json').read_text()):
 for q in b['text_assets']:
  if q['name'].lower() in wanted:candidates.setdefault(b['name'],set()).add(q['name'].lower())
found={}; seq={}; prov={}; S=R/'source_data/magic_casts';S.mkdir(exist_ok=True)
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
    try:fs=read_frames(b)
    except (AssertionError,ValueError,struct.error):continue
    found[n]=b;seq[n]=fs;prov[n]={'source':src,'path_id':pid,'sha256':hashlib.sha256(b).hexdigest()};(S/(n+'.bytes')).write_bytes(b)
casts={}; clips={}
for n,fs in seq.items():clips['cast14_'+n]={'fps':30,'frames':[{'page':0,'rect':[0]*4,'offset':[0]*2,'size':[0]*2,'points':[[p[0]-f[18][0],p[1]] for p in f]} for f in fs],'root':[f[18][0] for f in fs],'depth':[[p[2] for p in f[:67]] for f in fs]}
for sub,m in selected.items():
 n=Path(m.get('FileName')).stem.lower()
 if n not in found:continue
 launch=[int(x.get('Frame','1')) for x in m.findall('./Actions/CreatePlayer') if x.get('Frame','1').isdigit()]
 casts[sub]={'clip':'cast14_'+n,'move':m.get('Name'),'spawn_frame':min(launch) if launch else None,'first_frame':int(m.get('FirstFrame','1'))}
(R/'assets/data/magic_casts.json').write_text(json.dumps({'casts':casts,'clips':clips},separators=(',',':'),allow_nan=False))
(R/'analysis/magic_cast_report.json').write_text(json.dumps({'source_hashes':prov,'casts':casts,'missing_subtypes':sorted(types-casts.keys()),'frames':sum(map(len,seq.values()))},indent=2));print('Original casts',len(casts),'clips',len(clips),'frames',sum(map(len,seq.values())),'missing',sorted(types-casts.keys()))
