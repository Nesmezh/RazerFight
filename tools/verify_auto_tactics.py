#!/usr/bin/env python3
"""Audit imported assignments and source integration; does not execute Rust."""
from collections import Counter
from pathlib import Path
import json, xml.etree.ElementTree as ET
R=Path(__file__).resolve().parents[1]
content=json.loads((R/'assets/data/content.json').read_text())
profiles=json.loads((R/'assets/data/ai_tactics.json').read_text())['profiles']
xml={}
for source in ('stages.xml','raid_stages_default.xml'):
    root=ET.parse(R/'source_data/config'/source).getroot()
    for z in root.findall('.//Zone'):
        for b in z.findall('Battle'):
            for f in b.findall('Fight'):
                xml[(source,'|'.join((z.get('Name',''),b.get('Name',''),f.get('Name',''))))]=[w.get('Tactic') for w in f.findall('Warriors/Warrior')]
all_tactics=[]; first=[]
for s in content['fights']:
    ws=s['warriors']; ts=[w['attrs'].get('Tactic') for w in ws]
    key=(s['source'],s['id'])
    assert key in xml, key
    assert ts==xml[key],(key,ts,xml[key])
    assert all(t is None or t in profiles for t in ts)
    all_tactics.extend(ts)
    if ws:first.append(ts[0])
assert Counter(all_tactics)==Counter({'Aggressive':56,'Titan_Aggressive':1,'Standard':1,'Beginner':1,None:1})
assert len(first)==59 and sum(t is not None for t in first)==58
menu=(R/'src/menu.rs').read_text(); profile=(R/'src/profile.rs').read_text(); campaign=(R/'src/campaign.rs').read_text()
assert 'AiTactic' not in menu and 'practice_tactic' not in menu+campaign
assert 'pub practice_tactic' not in profile
assert 'opponent_tactic(s.stage.and_then(|i|c.fights.get(i)))' in campaign
assert 'Act::Fps' in menu and 'Act::Music' in menu and 'Act::Sound' in menu
print('OK: 60 original records, 59 active first records, 58 explicit profiles; menu and profile integration statically checked. Rust not executed.')
