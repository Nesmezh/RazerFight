#!/usr/bin/env python3
"""Compile readable XML overrides into typed runtime data; retain original tree and provenance."""
import xml.etree.ElementTree as E,json,collections
from pathlib import Path
R=Path(__file__).resolve().parents[1]; C=R/'source_data/config'; O=R/'assets/data'; O.mkdir(parents=True,exist_ok=True)
def xml(p):
 b=p.read_bytes();return E.fromstring(b.decode('cp1251') if b'windows-1251' in b[:120].lower() else b)
def tree(e):return {'tag':e.tag,'attrs':e.attrib,'text':(e.text or '').strip(),'children':[tree(x) for x in e]}
def num(s,default=0):
 try:return int(s)
 except (ValueError,TypeError):return default
def attrs(e):return dict(e.attrib) if e is not None else {}
items={}; duplicates=[]; r=xml(C/'list.xml'); templates={x.get('Name'):x for x in r.findall('./UpgradeList/Upgrades')}
for x in r.findall('./Items/Item'):
 k=x.get('Name'); t=x.get('Type');
 if not k or not t:continue
 if k in items:duplicates.append(k);continue # explicit first definition wins
 u=x.find('Upgrades'); ups=[]
 if u is not None:
  if u.get('Template') in templates:ups.extend(templates[u.get('Template')].findall('Upgrade'))
  ups.extend(u.findall('Upgrade'))
 items[k]={'id':k,'kind':t,'attrs':attrs(x),'upgrades':[attrs(y) for y in ups],'perks':[p.get('Name','') for p in x.findall('./Perks/Perk')], 'raw':tree(x)}
loc={lang:{x.get('Title'):''.join(x.itertext()).strip() for x in xml(C/f'localizations/{lang}.xml').iter('Word') if x.get('Title')} for lang in ['rus','eng']}
stages=[xml(C/f) for f in ['stages.xml','raid_stages_default.xml']]; warriors={x.get('Name'):x for r in stages for x in r.findall('./Warriors/Templates/Template')};
def resolve(x,seen=()):
 t=x.get('Template'); parent=warriors.get(t); a={}; it=[]
 if parent is not None and t not in seen:a,it=resolve(parent,seen+(t,))
 a.update(x.attrib); it+= [v.get('Name','') for v in x.findall('./Items/Item')];return a,it
fights=[]
for filename,r in zip(['stages.xml','raid_stages_default.xml'],stages):
 for z in r.findall('./Zones/Zone'):
  for b in z.findall('Battle'):
   for f in b.findall('Fight'):
    ws=[{'attrs':a,'items':i} for a,i in (resolve(w) for w in f.findall('./Warriors/Warrior'))]
    rewards=f.findall('./Rewards/Reward'); reward=attrs(rewards[-1]) if rewards else {}; reward_items=[x.get('Name','') for x in rewards[-1].findall('Item') if x.get('Drop')=='1'] if rewards else []
    fights.append({'id':'|'.join([z.get('Name',''),b.get('Name',''),f.get('Name','')]),'zone':z.get('Name',''),'battle':b.get('Name',''),'kind':b.get('Type',''),'title':b.get('Title',b.get('Alias',b.get('Name',''))),'location':b.get('Location',''),'music':b.get('Music',''),'attrs':attrs(f),'battle_attrs':attrs(b),'warriors':ws,'reward':reward,'reward_items':reward_items,'raw':tree(f),'source':filename})
quests=[]; skipped=[]
for p in [C/'quests.xml',*sorted((C/'quest_extensions').rglob('*.xml'))]:
 for q in xml(p).iter('Quest'):
  # Strictly evaluate only conjunctions of direct fight id/result equality; all others preserved but not executed.
  ev=q.find('Events'); cond=q.find('Conditions'); actions=q.find('Actions');
  if ev is None or cond is None or actions is None or len(ev)!=1 or ev[0].tag!='FightEnd' or any(c.tag!='Equal' or c.get('Not','0')!='0' or c.get('Value1') not in ('_$Fight','_$FightResult') for c in cond):continue
  kv={c.get('Value1'):c.get('Value2','') for c in cond};
  if '_$Fight' not in kv:continue
  lines=[{'speaker':d.get('Title',''),'text':line.get('Text','')} for d in actions.findall('Dialog') for line in d.findall('Line') if line.get('Text')]
  if lines:quests.append({'id':q.get('Name',''),'fight':kv['_$Fight'],'result':kv.get('_$FightResult',''),'lines':lines,'source':str(p.relative_to(C))})
w=xml(C/'usersDefault.xml').findall('./Warriors/Warrior')[-1]; profile={'attrs':attrs(w),'owned':{x.get('Name'):num(x.get('UpgradeLevel')) for x in w.findall('./Items/Item') if x.get('Name') in items and num(x.get('Count'),1)>0},'equipped':{items[x.get('Name')]['kind']:x.get('Name') for x in w.findall('./Items/Item') if x.get('Equipped')=='1' and x.get('Name') in items}}
progress=xml(C/'CharacterProgress.xml'); forge=xml(C/'forge.xml'); recipes=[]
for x in forge.findall('./Recipes/Recipe'):
 recipes.append({'id':x.get('Name',''),'raw':tree(x),'perks':list(dict.fromkeys(p.get('Name','') for p in x.iter('Perk')))})
perks=[{'id':x.get('Name',''),'raw':tree(x)} for x in xml(C/'perks.xml').findall('Perk')]
acks=[{'counter':c.get('Name',''),'attrs':attrs(a)} for c in xml(C/'Achievements.xml').findall('Counter') for a in c.findall('Achievement')]
locations=[{'id':p.parent.name,'raw':tree(xml(p))} for p in sorted((C/'locations').glob('*/*.xml'))]
raw={str(p.relative_to(C)):tree(xml(p)) for p in sorted(C.rglob('*.xml')) if 'models' not in p.parts and 'localizations' not in p.parts and p.name not in ['list.xml','stages.xml','raid_stages_default.xml']}
db={'items':list(items.values()),'fights':fights,'quests':quests,'profile':profile,'localization':loc,'thresholds':{x.get('Level'):num(x.get('Exp')) for x in progress.findall('./Thresholds/Threshold')},'recipes':recipes,'perks':perks,'achievements':acks,'locations':locations,'raw':raw}
(R/'analysis'/'raw_content.json').write_text(json.dumps(db['raw'],ensure_ascii=False,separators=(',',':'))); db.pop('raw');
for group in ('items','fights','recipes','perks','locations'):
 for obj in db[group]: obj.pop('raw',None)
(O/'content.json').write_text(json.dumps(db,ensure_ascii=False,separators=(',',':')));  counts={k:len(db[k]) for k in ['items','fights','quests','perks','recipes','achievements','locations']};counts['owned']=len(profile['owned']);counts['duplicates']=duplicates; (R/'analysis/content_report.json').write_text(json.dumps(counts,indent=2,ensure_ascii=False));print(counts)
