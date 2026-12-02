#!/usr/bin/env python3
"""Check every imported node, edge and vertex reference against source XML."""
import json,math,hashlib
from build_flex import R,D,RAW,xml,children,edge_nodes,pos
J=lambda p:json.loads(p.read_text());db=J(D/'flex.json');g=J(D/'geometry.json');report=J(R/'analysis/flex_report.json');items=J(D/'items.json');prov=J(R/'analysis/equipment_report.json')['provenance']
assert not report['rejected'];assert len(db)==report['models'];particles=links=vertices=0
for k,m in db.items():
 b=(RAW/(k+'.xml')).read_bytes();assert hashlib.sha256(b).hexdigest()==m['sha256']==prov['model:'+k]['sha256'];r=xml(b);ns={n.tag:n for n in children(r,'Nodes')};es={}
 for e in children(r,'Edges'):es.setdefault(e.tag,[]).append(e)
 limit=67+len(m['particles']);names=set()
 for n in m['particles']:
  x=ns[n['name']];assert x.get('Type')=='Node' and x.get('Cloth')=='1' and x.get('Fixed')!='1' and x.get('PinFixed')!='1';assert n['name'] not in names;names.add(n['name']);assert n['mass']==float(x.get('Mass'))>0 and n['attenuation']==float(x.get('Attenuation','0.1'));assert n['collisible']==(x.get('Collisible')=='1');assert tuple(n['rest'])==pos(x);assert n['seed'] and all(0<=i<67 and math.isfinite(w) for i,w in n['seed'])
 for l in m['links']:
  assert 0<=l['min']<=l['max'];assert any(l['length']==float(e.get('Length','0')) and l['muscle']==(e.get('Type')=='Muscle') and l['tension']==(float(e.get('Tension','0')) if l['muscle'] else 1) and l['min']==(float(e.get('MinLength','0')) if l['muscle'] else l['length']) and l['max']==(float(e.get('MaxLength','100000')) if l['muscle'] else l['length']) for e in es[l['name']]);assert all(0<=i<limit and math.isfinite(w) for i,w in l['weights']);assert any(i>=67 for i,w in l['weights'])
 for i,w in m['vertices'].items():assert 0<=int(i)<len(g[k]['vertices']) and all(0<=j<limit and math.isfinite(v) for j,v in w) and any(j>=67 for j,v in w)
 particles+=len(m['particles']);links+=len(m['links']);vertices+=len(m['vertices'])
assert (particles,links,vertices)==(report['particles'],report['links'],report['vertices']);assert report['items']==sum(i['model'] in db and i['kind']!='Ranged' for i in items.values());assert {'mdl_weapon_kusarigama','mdl_armor_super_cloak','mdl_head_june'}<=db.keys()
print(f'OK: {len(db)} models, {particles} original Cloth nodes, {links} links, {vertices} dynamic vertex bindings, {report["items"]} item records')
