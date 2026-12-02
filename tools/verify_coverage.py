#!/usr/bin/env python3
import json,hashlib,xml.etree.ElementTree as ET,collections
from pathlib import Path
from PIL import Image
R=Path(__file__).resolve().parents[1];A=R/'assets';C=R/'source_data/config';read=lambda p:json.loads(p.read_text());sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
manifest=read(A/'data/arenas.json');r=read(R/'analysis/arena_coverage_13.json');cfg={p.parent.name:p for p in (C/'locations').glob('*/*.xml')};assert set(manifest)|set(r['missing'])==set(cfg);assert set(manifest).isdisjoint(r['missing']);assert len(manifest)==92 and len(cfg)==96
assert set(r['original'])|set(r['added'])==set(manifest)
for k,v in r['added'].items():
 p=A/v['file'];assert sha(p)==v['sha256'] and sha(R/v['source_config'])==v['config_sha256'];assert v['layers'] and v['opaque_fraction']>=.5;Image.open(p).verify()
for v in manifest.values():Image.open(A/v['file']).verify()
content=read(A/'data/content.json');items=read(A/'equipment/items.json');moves=read(A/'equipment/moves.json');g=read(A/'equipment/geometry.json');assert len(content['fights'])==61;assert len(items)==746
id='WEAPON_TITAN_KUSARIGAMA';assert items[id]['renderable'] and items[id]['figures']==339 and items[id]['model'] in g;assert content['profile']['owned'][id]==5240;assert 'Kusarigama' in moves
extra=read(A/'data/coverage_extras.json');assert set(extra['direct'])=={x['id'] for x in content['fights']};assert any(p['id']=='PERK_TITANS_SHIELD' for x in extra['direct'].values() for p in x)
sets={x.get('DefaultComboPerk'):[i.get('Name') for i in x.findall('Item')] for x in ET.parse(C/'list.xml').getroot().iter('ItemSet') if x.get('DefaultComboPerk') and x.findall('Item')};assert sets==extra['sets'];assert len(sets)==25
counts=collections.Counter((x['kind'],x['renderable']) for x in items.values());print('Coverage:',dict(counts));print('Arenas:',len(manifest),'/',len(cfg),'missing:',list(r['missing']));print('Original sets:',len(sets),'unchanged existing fights:',len(content['fights']))
