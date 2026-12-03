#!/usr/bin/env python3
"""Resolve original XML sound events to catalogued, content-addressed audio.
Pack-qualified names are preferred; generic aliases only when exact names absent.
Keep stage and arena music mappings independent from campaign implementation.
"""
from pathlib import Path
import collections, json, xml.etree.ElementTree as ET
R=Path(__file__).resolve().parents[1]
cat=json.loads((R/'analysis/audio_source_catalog.json').read_text())['entries']
names=collections.defaultdict(list)
for e in cat:names[e['name'].casefold()].append(e)
def rank(e):
 b=e['bundle'];return (0 if b.startswith('assets/bin/') else 1 if '/MUSICS/RF2Music' in b else 2 if '/MUSICS/' in b else 3,b,e['path_id'])
def resolve(name,pack=''):
 n=name.strip().casefold(); qualified=n.split('/'); n=qualified[-1]; pack=pack or (qualified[-2] if len(qualified)>1 else ''); candidates=names.get(n) or names.get(n.removeprefix('snd_')) or names.get('snd_'+n) or []
 if not candidates:return None
 if pack:
  exact=[e for e in candidates if pack.casefold() in e['bundle'].casefold().split('/')]
  if exact:candidates=exact
 return min(candidates,key=rank)['file']
index={n:resolve(n) for n in sorted(names)}
for n in list(index):
 if not n.startswith('snd_'):index.setdefault('snd_'+n,index[n])
# Preserve mod menu source exactly; not the vanilla menu clip.
index['mod_menu']='audio/menu.mp3'
root=ET.parse(R/'source_data/config/animations/moves.xml').getroot();moves={};clips=collections.defaultdict(list);missing=collections.Counter();mapped=0;total=0;conflicts=[]
for m in root.find('Moves'):
 name=m.get('Name','');clip=m.get('FileName','').removesuffix('.bytes').lower()
 if not name or not clip:continue
 actions=m.find('Actions');cues=[]
 if actions is not None:
  for a in actions:
   if a.tag not in ('Sound','RandomSound'):continue
   evt=a.get('Event','');frame=a.get('Frame');
   if frame is None and not evt:continue
   try:frame=int(frame) if frame is not None else None
   except ValueError:continue
   if evt not in ('','Strike','AnimationStart','AnimationEnd'):continue
   pack=a.get('PackName',''); sound=[a] if a.tag=='Sound' else list(a.findall('Sound'));paths=[]
   for s in sound:
    n=s.get('Name','');total+=1;p=resolve(n,s.get('PackName',pack))
    if p: mapped+=1;paths.append(p)
    else:missing[n]+=1
   if not paths:continue
   cues.append({'frame':frame,'event':evt,'voice':a.get('Voice',''),'enemy_only':a.get('Player')=='Enemy','volume':min(1.,max(0.,float(a.get('Volume','1')))),'looped':a.get('Looped','0')=='1','paths':paths})
 if name in moves and moves[name]!=cues:conflicts.append(name)
 # last source definition used, matching equipment loader's duplicate policy; report conflict
 moves[name]=cues
 if name not in clips[clip]:clips[clip].append(name)
# Arena selection uses existing mod stage first, then exact music references from base config,
# without enabling the excluded campaign. Preserve all candidates for repeatable round selection.
c=json.loads((R/'assets/data/content.json').read_text());arena=collections.defaultdict(list);stage={};unresolved=set()
def add(loc,n):
 p=resolve(n)
 if p and loc and p not in arena[loc]:arena[loc].append(p)
 return p
for s in c['fights']:
 n=s['music'];p=add(s['location'],n)
 if p:stage[s['id']]=p
 elif n:unresolved.add(n)
for p in sorted((R/'source_data/base_config').glob('stages_*.xml')):
 for b in ET.parse(p).getroot().iter('Battle'):add(b.get('Location',''),b.get('Music',''))
for loc,paths in list(arena.items()):
 if loc.endswith('_SE'):
  for p in paths:
   if p not in arena[loc[:-3]]:arena[loc[:-3]].append(p)
for loc in json.loads((R/'assets/data/arenas.json').read_text()):
 if not arena[loc]:add(loc,loc)
# Explicit lookup by source move first, then source clip candidates.
output={'names':index,'moves':moves,'clips':dict(clips),'stage_music':stage,'arena_music':{k:v for k,v in arena.items() if v}}
(R/'assets/data/audio_index.json').write_text(json.dumps(output,separators=(',',':'),ensure_ascii=False))
report={'moves':len(moves),'moves_with_sound':sum(bool(x) for x in moves.values()),'cues':sum(map(len,moves.values())),'mapped_references':mapped,'references':total,'missing_names':dict(missing),'duplicate_moves':sorted(set(conflicts)),'stage_tracks':len(stage),'unresolved_music':sorted(unresolved),'arena_tracks':len(output['arena_music']),'available_arenas_with_music':len(set(output['arena_music'])&set(json.loads((R/'assets/data/arenas.json').read_text())))}
(R/'analysis/audio_mapping_report.json').write_text(json.dumps(report,indent=2,ensure_ascii=False));print({k:v for k,v in report.items() if k not in ('missing_names','duplicate_moves')},'missing names',len(missing))
