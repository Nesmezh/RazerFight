#!/usr/bin/env python3
"""Preserve all source references; add base-only magic without overriding mod entries.
The report is an inventory of definitions, not proof of working IL2CPP parity.
"""
import collections,glob,hashlib,json,xml.etree.ElementTree as ET
from pathlib import Path
R=Path(__file__).resolve().parents[1]; C=R/'source_data/config'; D=R/'assets/data'; B=R/'source_data/base_config'
def read(p):return json.loads(p.read_text())
def write(p,v):p.write_text(json.dumps(v,ensure_ascii=False,separators=(',',':'),allow_nan=False)+'\n')
def tree(x):return {'tag':x.tag,'attrs':x.attrib,'text':(x.text or '').strip(),'children':[tree(y) for y in x]}
def params(x):return {k:v for y in x.findall('Set') for k,v in y.attrib.items()}
def main():
 mod=ET.parse(C/'list.xml').getroot(); base_path=next(B.glob('list_*.xml')); base=ET.parse(base_path).getroot(); magic=read(D/'magic.json'); content=read(D/'content.json'); ids={i['id'] for i in magic['magic']}; existing={i['id'] for i in content['items']}; extra=[]; templates={i.get('Name'):i for i in base.findall('./UpgradeList/Upgrades')}
 for i in base.findall('./Items/Item'):
  if i.get('Type')!='Magic' or i.get('Name') in ids:continue
  name=i.get('Name');sub=i.get('SubType','');style={'TenebrisMagic':'projectile','MagicDarkWave':'wave','':'disabled'}[sub];u=i.find('Upgrades'); ups=[]
  if u is not None:
   t=templates.get(u.get('Template'))
   if t is not None:ups.extend(x.attrib for x in t.findall('Upgrade'))
   ups.extend(x.attrib for x in u.findall('Upgrade'))
  entry={'id':name,'subtype':sub,'style':style,'attrs':i.attrib,'raw':tree(i),'origin':'base_only'};extra.append(entry)
  if name not in existing:content['items'].append({'id':name,'kind':'Magic','attrs':i.attrib,'upgrades':ups,'perks':[p.get('Name') for p in i.findall('./Perks/Perk')]})
 write(D/'content.json',content); report=read(R/'analysis/content_report.json');report['items']=len(content['items']);write(R/'analysis/content_report.json',report)
 ui=read(R/'analysis/ui_import_report.json');icons=read(D/'ui_icons.json');ui['item_records_with_icon']=sum(i['attrs'].get('Image','') in icons for i in content['items']);write(R/'analysis/ui_import_report.json',ui)
 p=ET.parse(C/'perks.xml').getroot();defs={}
 for e in p.findall('Perk'):defs.setdefault(e.get('Name'),e)
 magic_direct={i.get('Name'):[p.get('Name') for p in i.findall('./Perks/Perk')] for i in mod.findall('./Items/Item') if i.get('Type')=='Magic' and i.findall('./Perks/Perk')}
 item_direct={i.get('Name'):[p.get('Name') for p in i.findall('./Perks/Perk')] for i in mod.findall('./Items/Item') if i.findall('./Perks/Perk')}
 stage_ids={p['id'] for v in read(D/'coverage_extras.json')['direct'].values() for p in v}
 scope=set(magic['perks'])|{p for v in item_direct.values() for p in v}|stage_ids
 # Keep undefined references distinct. Do not invent a missing definition.
 write(D/'magic_extra.json',{'base_magic':extra,'magic_direct':magic_direct,'magic_perk_params':{k:params(defs[k]) for k in {v for vs in magic_direct.values() for v in vs} if k in defs},'source_only_perks':{k:tree(defs[k]) for k in sorted(scope-magic['perks'].keys()) if k in defs}})
 write(R/'analysis/ability_scope_14.json',{'mod_magic':len(ids),'base_only_magic':[x['id'] for x in extra],'source_perk_entries':len(p.findall('Perk')),'unique_source_perks':len(defs),'enchantment_ids':len(magic['perks']),'combined_referenced_ids':sorted(scope),'undefined_refs':sorted(scope-defs.keys()),'magic_direct':magic_direct,'direct_item_refs':item_direct,'stage_refs':sorted(stage_ids),'source_sha256':{str(x.relative_to(R)):hashlib.sha256(x.read_bytes()).hexdigest() for x in [C/'list.xml',C/'perks.xml',base_path]}});print('Magic extras:',len(extra),'base-only definitions;',len(scope),'referenced ability IDs;',len(content['items']),'content records')
if __name__=='__main__':main()
