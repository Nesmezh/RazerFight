import json,hashlib,xml.etree.ElementTree as E
from pathlib import Path
from PIL import Image
R=Path(__file__).resolve().parents[1];A=R/'assets';C=R/'source_data/config';d=json.loads((A/'data/magic.json').read_text());r=json.loads((R/'analysis/magic_report.json').read_text());fx=json.loads((R/'analysis/magic_fx_report.json').read_text());H=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
for n,h in r['source_hashes'].items():assert H(C/n)==h,n
magic=[x for x in E.parse(C/'list.xml').getroot().findall('./Items/Item') if x.get('Type')=='Magic'];assert len(magic)==len(d['magic'])==85;assert {x.get('Name') for x in magic}=={x['id'] for x in d['magic']};assert len({x['subtype'] for x in d['magic'] if x['subtype']})==67;assert all(x['style']!='unsupported' for x in d['magic']);assert len(d['perks'])==74;assert len(d['all_perks'])==278;assert len(d['recipes'])==8;assert set(r['missing_definitions'])=={'PERK_SHADOW_CLOAK'}
for x in d['magic']:assert x['attrs']['Name']==x['id']
for name,info in fx['textures'].items():
 p=A/info['file'];assert H(p)==info['sha256'];Image.open(p).verify();p=A/'magic'/f'{name}.png';assert H(p)==info['atlas_sha256'];Image.open(p).verify()
assert len(fx['textures'])==62 and len(fx['mapped'])==68 and not fx['errors']
assert fx['mapped']==json.loads((A/'data/magic_fx.json').read_text());assert set(fx['mapped'])<={x['subtype'] for x in d['magic']+json.loads((A/'data/magic_extra.json').read_text())['base_magic']}|{'BossPowerField','BossLightningChain','BossGrasp'};assert all((A/p).is_file() for p in fx['mapped'].values())
clips=json.loads((A/'fight/clips.json').read_text())['clips'];assert all(k in clips for k in ['fireball_player','armed_fireball_player','magic_fire_splash_player','armed_magic_fire_splash_player'])
print('OK: 85 magic IDs, 67 active subtypes, 74 enchantment references, 278 raw perks, 8 recipes, 62 FX textures and 68 subtype/ability mappings')
