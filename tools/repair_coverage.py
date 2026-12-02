#!/usr/bin/env python3
"""Recover source-defined set membership, existing stage perks and orphan inventory model.
No new campaign entries or challenge rules. No fabricated item stats.
"""
import json,xml.etree.ElementTree as ET,hashlib
from pathlib import Path
R=Path(__file__).resolve().parents[1];C=R/'source_data/config';D=R/'assets/data';E=R/'assets/equipment'
def read(p):return json.loads(p.read_text())
def write(p,v):p.write_text(json.dumps(v,ensure_ascii=False,separators=(',',':'))+'\n')
def run():
 content=read(D/'content.json');items=read(E/'items.json');geometry=read(E/'geometry.json');report=read(R/'analysis/equipment_report.json');name='WEAPON_TITAN_KUSARIGAMA';model='weapon_titan_kusarigama';profile=ET.parse(C/'usersDefault.xml').getroot();matches=[i for i in profile.iter('Item') if i.get('Name')==name];assert len(matches)==1;level=int(matches[0].get('UpgradeLevel'));g=geometry[model];count=len(g['triangles'])+len(g['capsules']);assert count==g['total']==339
 if not any(i['id']==name for i in content['items']):content['items'].append({'id':name,'kind':'Weapon','attrs':{'Name':name,'Type':'Weapon','Model':model,'SubType':'Kusarigama','ShopHide':'1'},'upgrades':[],'perks':[]})
 content['profile']['owned'][name]=level
 row={'id':name,'kind':'Weapon','model':model,'subtype':'Kusarigama','renderable':True,'figures':count,'total_figures':g['total'],'approx_figures':g['approx_figures'],'moves':list(read(E/'moves.json')['Kusarigama']),'model_status':'open'};items[name]=row;report['items']=[i for i in report['items'] if i['id']!=name]+[row]
 write(D/'content.json',content);write(E/'items.json',items);write(R/'analysis/equipment_report.json',report)
 counts=read(R/'analysis/content_report.json');counts['items']=len(content['items']);counts['owned']=len(content['profile']['owned']);write(R/'analysis/content_report.json',counts)
 # The underlying original XML remains untouched.
 root=ET.parse(C/'list.xml').getroot();sets={e.get('DefaultComboPerk'):[i.get('Name') for i in e.findall('Item')] for e in root.iter('ItemSet') if e.get('DefaultComboPerk') and e.findall('Item')}
 stages=[ET.parse(C/n).getroot() for n in ('stages.xml','raid_stages_default.xml')];templates={w.get('Name'):w for r in stages for w in r.findall('./Warriors/Templates/Template')}
 def perks(w,seen=()):
  t=w.get('Template');base=perks(templates[t],seen+(t,)) if t in templates and t not in seen else []
  return base+[{'id':p.get('Name'),'params':{k:v for k,v in p.attrib.items() if k!='Name'}} for p in w.findall('./Perks/Perk') if p.get('Name')]
 existing={x['id'] for x in content['fights']};direct={id:[] for id in sorted(existing)}
 for r in stages:
  for z in r.findall('./Zones/Zone'):
   for b in z.findall('Battle'):
    for f in b.findall('Fight'):
     id='|'.join([z.get('Name',''),b.get('Name',''),f.get('Name','')]);w=f.find('./Warriors/Warrior')
     if id in existing and w is not None:direct[id]=perks(w)
 write(D/'coverage_extras.json',{'sets':sets,'direct':direct});print('OK: orphan original profile item,',len(sets),'sets,',sum(bool(v) for v in direct.values()),'existing fights with explicit perks')
if __name__=='__main__':run()
