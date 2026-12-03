#!/usr/bin/env python3
"""Bind RazerFight battle markers to original icon names and XML coordinates."""
import json,collections
from pathlib import Path
R=Path(__file__).resolve().parents[1]
content=json.loads((R/'assets/data/content.json').read_text()); ui=json.loads((R/'analysis/ui_import_report.json').read_text())['sprites']
# Actual map assignments from raid_stages_default.xml; other map pages are art-only.
zone_map={f'ZONE_BOSSES_RF2_{i}':i-1 for i in range(1,7)};zone_map['ZONE_RAIDDEMONS']=6
markers=[];missing=[];seen=set()
for i,f in enumerate(content['fights']):
 a=f['battle_attrs'];key=(f['zone'],f['battle']);page=zone_map.get(f['zone'])
 if page is None or key in seen or 'X' not in a or 'Y' not in a:continue
 seen.add(key);icon=a.get('Icon',''); atlas=a.get('IconAtlas','')
 suffix='.base_'+icon
 candidates=[k for k in ui if k.lower().endswith(suffix.lower()) and k.startswith('BattleBtn')]
 preferred=[k for k in candidates if atlas and k.startswith(atlas+'Base')]
 preferred+= [k for k in candidates if k.startswith('BattleBtnBase_raid' if icon.endswith('_raid') else 'BattleBtnBase.')]
 # An exact mod override with matching icon suffix always wins over a base image.
 preferred=[k for k in candidates if ui[k].get('rank')==3]+preferred+candidates
 name=next(iter(preferred),None)
 if not name:missing.append([f['id'],icon]);continue
 markers.append({'stage':i,'id':f['id'],'page':page,'x':float(a['X']),'y':float(a['Y']),'icon':ui[name]['file'],'title':f['title']})
(R/'assets/data/map_markers.json').write_text(json.dumps(markers,ensure_ascii=False,separators=(',',':')))
(R/'analysis/map_marker_report.json').write_text(json.dumps({'markers':len(markers),'missing':missing,'by_page':dict(collections.Counter(m['page'] for m in markers)),'projection':'Original X/Y in logical coordinates; reconstructed 1365 x 649 reference plane, not verified in Unity.'},ensure_ascii=False,indent=2));print('map markers',len(markers),'missing',missing)
