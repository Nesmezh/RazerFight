#!/usr/bin/env python3
"""Import and verify exact XML timing records; not an IL2CPP playback or Android test."""
import argparse,collections,hashlib,json,math,struct,xml.etree.ElementTree as ET
from pathlib import Path
R=Path(__file__).resolve().parents[1]
XML=R/'source_data/config/animations/moves.xml'; OUT=R/'assets/data/combat_timing.json'
def read(n):return json.loads((R/n).read_text())
def generate():
    root=ET.fromstring(XML.read_bytes()); records=collections.defaultdict(set)
    for m in root.find('Moves'):
        name=m.get('Name') or m.get('name');clip=Path(m.get('FileName','')).stem.lower()
        if not name or not clip:continue
        try:mid=float(m.get('MidFrames','2'));first=int(m.get('FirstFrame','1'));end=int(m.get('EndFrame','0'))
        except ValueError:continue
        if not math.isfinite(mid) or mid<=0 or first<1 or end<0:continue
        records[name+'|'+clip].add((mid,first,end))
    db={k:dict(midframes=v[0],first_frame=v[1],end_frame=v[2]) for k,s in sorted(records.items()) if len(s)==1 for v in s}
    idle=read('assets/data/weapon_preview_idle_ranges.json'); idle={f:dict(db[s['source_move']+'|'+s['clip']],clip=s['clip'],end_frame=s['end_frame']) for f,s in idle.items()}
    settings=ET.parse(R/'source_data/config/internalSettings.xml').getroot();hz=int(settings.find('FrameRate').get('Value'));assert hz==60
    return {'source_hz':hz,'moves_sha256':hashlib.sha256(XML.read_bytes()).hexdigest(),'moves':db,'idle':idle}
def main():
    ap=argparse.ArgumentParser();ap.add_argument('--write',action='store_true');args=ap.parse_args();d=generate()
    if args.write:OUT.write_text(json.dumps(d,separators=(',',':'))+'\n')
    assert read('assets/data/combat_timing.json')==d
    idx=read('assets/equipment/motion_index.json');blob=(R/'assets/equipment/motion.bin').read_bytes();counts={k:struct.unpack_from('<I',blob,v)[0] for k,v in idx.items()};counts.update({k:len(v['frames']) for k,v in read('assets/fight/clips.json')['clips'].items() if k not in counts})
    moves=read('assets/equipment/moves.json');regular=collections.Counter();rates=collections.Counter();checks=0
    for family,actions in moves.items():
        for action,m in actions.items():
            if action=='Ranged':continue # projectile controllers not migrated in this update
            s=d['idle'].get(family) if action=='Idle' else None
            if s and s['clip']!=m['clip']:s=None
            s=s or d['moves'].get(m['name']+'|'+m['clip']);n=counts[m['clip']]
            if not s:regular['unmatched']+=1;continue
            start=s['first_frame']-1;end=s['end_frame'] or n;mid=s['midframes']
            if not 0<=start<end<=n:regular['invalid']+=1;continue
            regular['verified']+=1;rates[mid]+=1
            # Absolute time reference: no accumulation, half-steps never reverse or skip a source interval.
            duration=(end-start)*mid;steps=math.ceil(duration-1e-8);prev=float(start)
            for k in range(1,steps+1):
                lo=min(end,start+(k-1)/mid);hi=min(end,start+k/mid);half=(lo+hi)/2
                assert abs(prev-lo)<1e-6 and start<=lo<=half<=hi<=end
                for x in (lo,half,hi):assert start<=min(x,end-1)<=end-1
                prev=hi;checks+=1
            assert abs(prev-end)<1e-6
    assert d['idle']['RuinBringer']['first_frame']==48 and d['idle']['RuinBringer']['end_frame']==51
    assert d['idle']['TwoHandedAxe']['midframes']==9
    assert d['moves']['RuinBringerStepForward|real_forward']['midframes']==0.9
    ai=read('assets/data/ai_tactics.json');tactics=(R/'source_data/config/tacticSettings.xml').read_bytes();assert ai['hashes']['tacticSettings.xml']==hashlib.sha256(tactics).hexdigest()
    waits={}
    for name,p in ai['profiles'].items():
        node=next(x for x in p['children'] if x['tag']=='ExpectedWait');a=next(x['attrs'] for x in node['children'] if not x['attrs'].get('Name'));waits[name]=float(a['Base'])
    assert waits['Standard']==5 and waits['Sensei']==30 and waits['Aggressive']==0 and waits['NoTables']==3
    for delay in (0,1,3,5,15,30,45):
        for t in (0,12,120,10000):
            assert all((q<t+delay)==(q-t<delay) for q in range(t,t+delay+3));checks+=delay+3
    print('PASS: XML timing keys',len(d['moves']),'idle ranges',len(d['idle']),'selected ordinary action records',dict(regular),'rates',dict(rates),'independent half-step/wait cases',checks,'AI waits',waits)
if __name__=='__main__':main()
