#!/usr/bin/env python3
"""Audit imported source data and dispatcher coverage (not runtime parity)."""
import hashlib,json,re,xml.etree.ElementTree as ET
from pathlib import Path
from build_ragdoll import read_frames
R=Path(__file__).resolve().parents[1]; A=R/'assets'; C=R/'source_data/config'; J=lambda p:json.loads(p.read_text()); sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
d=J(A/'data/magic.json'); extra=J(A/'data/magic_extra.json'); scope=J(R/'analysis/ability_scope_14.json'); casts=J(A/'data/magic_casts.json'); cr=J(R/'analysis/magic_cast_report.json'); fx=J(A/'data/magic_fx.json'); content=J(A/'data/content.json')
for p,h in scope['source_sha256'].items():assert sha(R/p)==h,p
all_magic=d['magic']+extra['base_magic']; active=[m for m in all_magic if m['style']!='disabled']; types={m['subtype'] for m in active}; assert len(all_magic)==88 and len(active)==86 and len(types)==68; assert len({m['id'] for m in all_magic})==88
assert {m['id'] for m in all_magic}=={i['id'] for i in content['items'] if i['kind']=='Magic'}
assert len(scope['combined_referenced_ids'])==112 and scope['unique_source_perks']==268
moves=ET.parse(C/'animations/moves.xml').getroot().find('Moves'); assert cr['casts']==casts['casts']; frames=0
for n,info in cr['source_hashes'].items():
 p=R/'source_data/magic_casts'/f'{n}.bytes'; assert sha(p)==info['sha256']; fs=read_frames(p.read_bytes()); track=casts['clips']['cast14_'+n]; frames+=len(fs)
 assert len(fs)==len(track['frames'])==len(track['depth'])==len(track['root']); assert track['fps']==30
 for f,t,z,x in zip(fs,track['frames'],track['depth'],track['root']):
  assert t['points']==[[q[0]-f[18][0],q[1]] for q in f];assert z==[q[2] for q in f[:67]] and x==f[18][0]
for sub,v in casts['casts'].items():
 m=moves.find(f"*[@Name='{v['move']}']");assert m is not None,sub; assert v['clip']=='cast14_'+Path(m.get('FileName')).stem.lower();assert int(m.get('FirstFrame','1'))==v['first_frame']; events=[int(x.get('Frame','1')) for x in m.findall('./Actions/CreatePlayer') if x.get('Frame','1').isdigit()];assert v['spawn_frame']==(min(events) if events else None)
assert frames==cr['frames']==1263 and len(casts['clips'])==27 and len(casts['casts'])==63
# Static coverage only: does a reference have a dispatch mapping? Do not count as parity.
enchant=(R/'src/enchant.rs').read_text(); special=(R/'src/special.rs').read_text(); boss=set(re.findall(r'"(PERK_[A-Z_]+)"=>\("',special)); bases=set(re.findall(r'"(PERK_[A-Z_]+)"=>return ',enchant)); ordinary=set(re.findall(r'"([A-Z_]+)"(?=\||=>)',enchant.split('fn kind(')[1].split('pub struct Effect')[0])); supported={k for k,v in d['perks'].items() if v['base'] in bases or (v['base']=='PERK_BOSS_ABILITY' and k in boss) or (v['base'].startswith('PERK_ITEM_SPECIAL_') and v['base'].removeprefix('PERK_ITEM_SPECIAL_') in ordinary)}
supported |= set(d['perks']) & set(J(A/'data/boss19.json')['perks'])
supported |= set(d['perks']) & set(J(A/'data/boss191.json')['perks'])
assert len(supported)==73, (len(supported),sorted(set(d['perks'])-supported))
report={'scope_note':'Static dispatcher mappings and original data; not verified execution or exact behavior.','records':88,'active':86,'active_subtypes':68,'cast_subtypes':len(types&casts['casts'].keys()),'missing_casts':sorted(types-casts['casts'].keys()),'fx_subtypes':len(types&fx.keys()),'missing_fx':sorted(types-fx.keys()),'cast_frames':frames,'enchantment_mapped':sorted(supported),'enchantment_unmapped':sorted(set(d['perks'])-supported),'other_referenced_ids':sorted(set(scope['combined_referenced_ids'])-set(d['perks']))}
(R/'analysis/magic_coverage_14.json').write_text(json.dumps(report,indent=2)+'\n');print('Magic verified:',{k:v for k,v in report.items() if not isinstance(v,list)});print('No dispatcher:',report['enchantment_unmapped']);print('Missing cast:',report['missing_casts'],'missing FX:',report['missing_fx'])
