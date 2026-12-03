#!/usr/bin/env python3
"""Validate imported frames and dispatch references, not runtime equivalence."""
import collections,hashlib,json,math,struct,xml.etree.ElementTree as ET
from pathlib import Path
R=Path(__file__).resolve().parents[1]
J=lambda p:json.loads((R/p).read_text()); sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
d=J('assets/data/boss19.json'); r=J('analysis/boss_cast_report.json'); c=J('assets/data/boss_casts.json')
for p,h in d['sources'].items(): assert sha(R/p)==h,p
perks=ET.parse(R/'source_data/config/perks.xml').getroot(); items=ET.parse(R/'source_data/config/list.xml').getroot(); moves=ET.parse(R/'source_data/config/animations/moves.xml').getroot().find('Moves')
assert len(d['perks'])==13 and sum(x['base']=='BOSS19_ACTIVE' for x in d['perks'].values())==7
for n,v in d['perks'].items():
 defs=[p for p in perks.iter('Perk') if p.get('Name')==n];assert defs,n
 for p in defs:
  params={}
  if p.get('Template')=='PERK_BOSS_ABILITY':
   for q in next(x for x in perks.iter('Perk') if x.get('Name')=='PERK_BOSS_ABILITY').findall('Set'):params.update(q.attrib)
  for q in p.findall('Set'):params.update(q.attrib)
  assert params==v['params'],n
for i in items.findall('./Items/Item'):
 refs=[{'id':q.get('Name'),'params':{k:v for k,v in q.attrib.items() if k!='Name'}} for q in i.findall('./Perks/Perk') if q.get('Name') in d['perks']]
 assert refs==d['items'].get(i.get('Name'),[]),i.get('Name')
assert len(d['items'])==6
assert r['casts']==c['casts'] and not r['missing_subtypes']; total=0
for n,info in r['source_hashes'].items():
 p=R/'source_data/boss_casts'/f'{n}.bytes';assert sha(p)==info['sha256'];b=p.read_bytes();num,=struct.unpack_from('<I',b);off=4;tags=collections.Counter();track=c['clips']['boss19_'+n];assert track['fps']==30 and num==len(track['frames'])==len(track['depth'])==len(track['root']);total+=num
 for j in range(num):
  tag,count=struct.unpack_from('<BI',b,off);off+=5;assert count==67;tags[str(tag)]+=1;pts=list(struct.iter_unpack('<fff',b[off:off+count*12]));off+=count*12;assert all(math.isfinite(x) for q in pts for x in q);x=pts[18][0];assert track['frames'][j]['points']==[[q[0]-x,q[1]] for q in pts];assert track['root'][j]==x;assert track['depth'][j]==[q[2] for q in pts]
 assert off==len(b) or (off+1==len(b) and b[off:]==b'\1');assert tags==info['frame_tags']
for sub,v in c['casts'].items():
 m=moves.find(f"*[@Name='{v['move']}']");assert m is not None,sub;assert v['clip']=='boss19_'+Path(m.get('FileName')).stem.lower();assert v['first_frame']==int(m.get('FirstFrame','1'));events=[int(x.get('Frame','1')) for x in m.findall('./Actions/CreatePlayer') if x.get('Frame','1').isdigit()];assert v['spawn_frame']==(min(events) if events else None)
assert total==r['frames']==761 and len(c['clips'])==len(c['casts'])==13
boss=(R/'src/boss.rs').read_text(); special=(R/'src/special.rs').read_text();assert all(n in boss for n in d['perks']);assert 'crate::boss::spec(id)' in special
vfx=J('assets/data/vfx18.json')['sequences'];assert all(k in vfx for k in ['mgc_cannonball_strike_start_vfx','mgc_cannonball_strike_vfx','mgc_cannonball_strike_smoke_vfx'])
print('Boss19 verified: 13 definitions, 6 item links, 13 source clips, 761 frames, all source hashes and launch events; runtime not tested')
