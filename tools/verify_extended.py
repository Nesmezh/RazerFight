#!/usr/bin/env python3
import hashlib,json,xml.etree.ElementTree as ET,zipfile,wave
from pathlib import Path
from PIL import Image
R=Path(__file__).resolve().parents[1]; A=R/'assets'; C=R/'source_data/config'; D=json.loads((A/'data/content.json').read_text()); M=json.loads((R/'analysis/media_report.json').read_text()); H=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
for name,v in json.loads((R/'analysis/extended_import.json').read_text()).items():assert H(R/name)==v['sha256'],name
for k,v in M['backgrounds'].items():
 p=A/v['file'];assert H(p)==v['sha256'];Image.open(p).verify()
for k,v in M['sounds'].items():
 p=A/'audio'/f'{k}.wav';assert H(p)==v['sha256'];
 with wave.open(str(p)) as w:assert w.getframerate()==v['rate'] and w.getnchannels()==v['channels'] and w.getnframes()*w.getnchannels()*2==v['bytes']
items={x['id']:x for x in D['items']};assert len(items)==len(D['items'])==864;assert len(D['fights'])==61;assert len({x['id'] for x in D['fights']})==61
assert all(k in items for k in D['profile']['owned']);assert all(v in items for v in D['profile']['equipped'].values());assert all(x['fight'] and x['lines'] for x in D['quests']);assert D['profile']['attrs']['FirstName']=='BOSS_MR_RAZER'
for name,v in json.loads((R/'analysis/extra_clips.json').read_text()).items():assert H(R/'source_data/clips'/f'{name}.bytes')==v['sha256']
assert len(M['backgrounds'])==41 and len(M['sounds'])==4
print('OK: 248 original file hashes, 864 items, 61 definitions, 41 backgrounds, 4 PCM sounds and profile references')

import re
clips=json.loads((A/'fight/clips.json').read_text())['clips']
for name in re.findall(r'=>"([a-z_]+)"', (R/'src/animation.rs').read_text()):assert name in clips,name
assert len(clips)==46 and sum(len(x['frames']) for x in clips.values())==1547
print('OK: runtime animation references and 1547 original-derived frames')
