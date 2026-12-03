#!/usr/bin/env python3
import hashlib,json,math,xml.etree.ElementTree as ET
from pathlib import Path
from PIL import Image
R=Path(__file__).resolve().parents[1]
def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()
j=json.loads((R/'analysis/ui_import_report.json').read_text()); assert not j['errors'],j['errors']; seen=set()
for name,v in j['sprites'].items():
 p=R/'assets'/v['file'];assert p.is_file() and sha(p)==v['sha256'],name;assert v['file'] not in seen;seen.add(v['file'])
 with Image.open(p) as im:assert list(im.size)==v['size'];im.verify()
icons=json.loads((R/'assets/data/ui_icons.json').read_text());assert icons==j['item_images'];assert set(icons.values())<=seen
c=json.loads((R/'assets/data/content.json').read_text());assert sum(i['attrs'].get('Image','') in icons for i in c['items'])==j['item_records_with_icon']
markers=json.loads((R/'assets/data/map_markers.json').read_text());assert len(markers)==len({m['id'] for m in markers})
for m in markers:
 f=c['fights'][m['stage']];assert m['id']==f['id'] and m['icon'] in seen;assert m['x']==float(f['battle_attrs']['X']) and m['y']==float(f['battle_attrs']['Y']);assert 0<=m['page']<10
b=json.loads((R/'analysis/base_config_report.json').read_text());assert not b['errors'];assert all(sha(R/v['file'])==v['sha256'] and ET.parse(R/v['file']).getroot().tag==v['root'] for v in b['files'])
l=json.loads((R/'analysis/original_rect_transforms.json').read_text());assert sum(len(x['rect_transforms']) for x in l)==b['rect_transforms'];assert len(l)==b['layouts']
for scene in l:
 ids={r['path_id'] for r in scene['rect_transforms']};assert len(ids)==len(scene['rect_transforms'])
 for rect in scene['rect_transforms']:
  for k in ('anchor_min','anchor_max','anchored_position','size_delta','pivot'):
   assert len(rect[k])==2 and all(math.isfinite(x) for x in rect[k])
for name in ['MenuButtons.Map_normal','MenuButtons.Shop_normal','MenuButtons.Settings_normal','MenuButtons.Profile_normal','MenuButtons.Dojo_normal','MenuButtons.btn_punching_bag','TopPanel.plank','TopPanel.gold','TopPanel.ruby','TopPanel.level','SettingsButtons.music','SettingsButtons.music_off','SettingsButtons.sound','SettingsButtons.sound_off','CommonButtons.BtnGreen','CommonButtons.BtnGold','CommonButtons.BtnDark','FightUI.HealthBar_Empty','FightUI.HealthBar_Full']:
 assert name in j['sprites'],name
print(f"UI verified: {len(seen)} sprite files, {j['item_records_with_icon']} item icon references, {len(markers)} map markers, {len(b['files'])} XML, {b['rect_transforms']} rect transforms")
