#!/usr/bin/env python3
"""Import only source-backed definitions and their item refs; no guessed boss assignment."""
import json,xml.etree.ElementTree as ET,hashlib
from pathlib import Path
R=Path(__file__).resolve().parents[1]; C=R/'source_data/config'
active={'PERK_INVISIBILITY','PERK_JAGUAR_RAY','PERK_SUPER_BLASTER','PERK_GRASP_OF_DARKNESS','PERK_WASPFLY','PERK_HUNTERFLY','BOSS_PERK_ADMIRAL_CANNONS'}
passive={'PERK_SHADOW_SHIELD','PERK_ITU_PURPLE_CUT','PERK_GATEKEEPER','PERK_NO_PHYSICAL_FALL','PERK_TITAN','PERK_MIRROR'}
ids=active|passive
r=ET.parse(C/'perks.xml').getroot(); defs={}
for p in r.iter('Perk'):
 n=p.get('Name')
 if n not in ids:continue
 params={}
 if p.get('Template')=='PERK_BOSS_ABILITY':
  for b in r.iter('Perk'):
   if b.get('Name')=='PERK_BOSS_ABILITY':
    for q in b.findall('Set'):params.update(q.attrib)
    break
 for q in p.findall('Set'):params.update(q.attrib)
 if n in defs: assert defs[n]["params"]==params,n
 defs[n]={'base':'BOSS19_ACTIVE' if n in active else 'BOSS19_PASSIVE','params':params}
assert set(defs)==ids
items={}
for p in ET.parse(C/'list.xml').getroot().findall('./Items/Item'):
 refs=[]
 for q in p.findall('./Perks/Perk'):
  if q.get('Name') in ids:refs.append({'id':q.get('Name'),'params':{k:v for k,v in q.attrib.items() if k!='Name'}})
 if refs:items[p.get('Name')]=refs
out={'perks':defs,'items':items,'sources':{str(p.relative_to(R)):hashlib.sha256(p.read_bytes()).hexdigest() for p in (C/'perks.xml',C/'list.xml',C/'animations/moves.xml')}}
(R/'assets/data/boss19.json').write_text(json.dumps(out,ensure_ascii=False,indent=2)+'\n')
print('Boss19:',len(active),'active,',len(passive),'passive definitions;',len(items),'item links')
