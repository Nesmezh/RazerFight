#!/usr/bin/env python3
"""Preserve original definitions, resolved template parameters and item/profile enchantments."""
import json,xml.etree.ElementTree as E,collections,hashlib
from pathlib import Path
R=Path(__file__).resolve().parents[1];C=R/'source_data/config'
def root(n):return E.parse(C/n).getroot()
def tree(x):return {'tag':x.tag,'attrs':x.attrib,'text':(x.text or '').strip(),'children':[tree(y) for y in x]}
def sets(x):return {k:v for s in x.findall('Set') for k,v in s.attrib.items()}
def refs(x):return [{'id':y.get('Name'),'params':sets(y)} for y in x.findall('./Enchantments/Perk') if y.get('Name')]
items={}; all_magic=[]; duplicates=[]
for i in root('list.xml').findall('./Items/Item'):
 n=i.get('Name');
 if not n:continue
 if n in items:duplicates.append(n);continue
 items[n]=refs(i)
 if i.get('Type')=='Magic':all_magic.append({'id':n,'subtype':i.get('SubType',''),'attrs':i.attrib,'raw':tree(i)})
p=root('perks.xml'); defs={}; dup=[]
for x in p.findall('Perk'):
 n=x.get('Name');
 if n in defs:dup.append(n);continue
 defs[n]=x
def resolve(n,seen=()):
 if n not in defs or n in seen:return {},n
 x=defs[n];t=x.get('Template'); parent,base=resolve(t,seen+(n,)) if t in defs and t!='EndStanceClear' else ({},n);parent.update(sets(x));return parent,base
forge=root('forge.xml'); options={}; recipes=[]
for rec in forge.findall('./Recipes/Recipe'):
 for v in rec.findall('./Variations/Variation'):
  for cond in v.findall('./Conditions/Item'):
   k=cond.get('Type');options.setdefault(k,[]).extend(y['id'] for y in refs(v))
 # Some recipes lack explicit slot conditions: preserve, but do not infer eligibility.
 recipes.append(tree(rec))
profile={i.get('Name'):refs(i) for i in root('usersDefault.xml').findall('./Warriors/Warrior')[-1].findall('./Items/Item') if i.find('Enchantments') is not None}
# Explicit locally reconstructed behavior classes, not recovered IL2CPP dispatch.
groups={
 'projectile':'ArcaneBall Cards EnergyBall FireBall IceBall LagoonBall LightningArrow MagicBomb MagicSaw PinkBall Projectile Snowball Sphere1 Sphere2 Sphere3 SunBall TigerBall WaterBall WaterBallTide Windball',
 'wave':'MagicDarkWave MagicWave MagicWindWave PinkWave RatWave WaterWave FireSplash',
 'target':'Bomb EnergyPillar FirePillar HermitStorm Lightning MagicAsteroid MagicThorns MagicVolcano MassBomb MassBombSeedOfCreation SpiritPillar VerticalTrigger IcePins',
 'ground':'Earthquake GroundPunch',
 'beam':'FearRay FuturistChestRayMagic MagicCyberDragonRay MagicDeathRay MagicDragon MagicHeliosRay',
 'melee':'HitBox MagicKick MagicScythe HungerClaws MagicHungerClaws',
 'aura':'ComboSphere3 MagicAcidCloud MagicColdAura MagicFireAura MagicRevenantAura MagicSnowCloud Mushroom SporeOfDecay WarWhirl',
 'root':'RootStun FlowerRootStun', 'mind':'MindThrow MindThrowNormal VodooMagic'}
styles={v:k for k,vs in groups.items() for v in vs.split()};
for x in all_magic:x['style']=styles.get(x['subtype'],'disabled' if not x['subtype'] else 'unsupported')
ids={x['id'] for a in items.values() for x in a}|{x['id'] for a in profile.values() for x in a}|{x.get('Name') for x in forge.iter('Perk')};
perks={n:{'id':n,'params':resolve(n)[0],'base':resolve(n)[1],'raw':tree(defs[n]) if n in defs else None} for n in sorted(ids)}
# Include all definitions as archive, even unrelated perks.
output={'magic':all_magic,'perks':perks,'items':{k:v for k,v in items.items() if v},'profile':profile,'options':{k:sorted(set(v)) for k,v in options.items()},'recipes':recipes,'aspect_scale':[x.attrib for x in forge.findall('./AspectScale/Aspect')],'all_perks':[tree(x) for x in p]}
(R/'assets/data/magic.json').write_text(json.dumps(output,ensure_ascii=False,separators=(',',':')))
report={'magic_items':len(all_magic),'subtypes':len({x['subtype'] for x in all_magic if x['subtype']}),'classes':dict(collections.Counter(x['style'] for x in all_magic)),'enchantment_ids':len(ids),'missing_definitions':sorted(ids-defs.keys()),'item_enchantments':sum(len(v) for v in items.values()),'profile_enchantments':sum(len(v) for v in profile.values()),'recipes':len(recipes),'duplicate_perks':dup,'source_hashes':{n:hashlib.sha256((C/n).read_bytes()).hexdigest() for n in ('list.xml','perks.xml','forge.xml','usersDefault.xml')}}
(R/'analysis/magic_report.json').write_text(json.dumps(report,indent=2));print(report)
