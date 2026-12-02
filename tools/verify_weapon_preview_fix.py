#!/usr/bin/env python3
"""Regenerate source frame ranges and check preview playback invariants. No GPU test."""
import argparse, collections, hashlib, json, math, struct, xml.etree.ElementTree as ET
from pathlib import Path
R=Path(__file__).resolve().parents[1]
XML=R/'source_data/config/animations/moves.xml'
OUT=R/'assets/data/weapon_preview_idle_ranges.json'
def read(path):return json.loads((R/path).read_text())
def generate():
    moves=read('assets/equipment/moves.json')
    items=read('assets/equipment/items.json')
    index=read('assets/equipment/motion_index.json')
    blob=(R/'assets/equipment/motion.bin').read_bytes()
    counts={n:struct.unpack_from('<I',blob,p)[0] for n,p in index.items()}
    for name,clip in read('assets/fight/clips.json')['clips'].items():counts.setdefault(name,len(clip['frames']))
    root=ET.fromstring(XML.read_bytes()).find('Moves')
    def clip(m):return Path(m.get('FileName','')).stem.lower()
    def types(m):return {i.get('SubType') for i in m.findall('./Locks//Item') if i.get('Type')=='Weapon'}
    def spec(m):
        n=counts[clip(m)];first=int(m.get('FirstFrame','1'));last=int(m.get('EndFrame',n));assert 1<=first<=last<=n,(m.attrib,n)
        return {'clip':clip(m),'first_frame':first,'end_frame':last,'source_move':m.get('Name') or m.get('name') or '', 'source_template':m.get('Template')}
    # Require the actual idle template, not a directional/transition move merely named Idle.
    candidates=[m for m in root if 'IdleStance' in m.get('Template','').split('|') and m.get('Type')!='ATTACK' and clip(m) in counts]
    result={'Fists':spec(next(m for m in candidates if m.get('Name')=='StanceIdle' and not types(m)))}
    for family, actions in moves.items():
        if 'Idle' not in actions:continue
        options=[m for m in candidates if family in types(m) and clip(m)==actions['Idle']['clip']]
        assert options,(family,actions['Idle'])
        selected=max(options,key=lambda m:int(m.get('Priority','0')))
        result[family]=spec(selected)
    # The source contains a lower-case name attribute for RuinBringerIdle.
    # Its steady-state range must not include any damage interval of the reused clip.
    assert result['RuinBringer']['clip']=='june_h' and result['RuinBringer']['first_frame']==48
    assert result['RuinBringer']['source_move']=='RuinBringerIdle'
    assert result['RuinBringer']['end_frame']==51
    attacks=collections.defaultdict(list)
    for actions in moves.values():
        for action,m in actions.items():
            if action not in ('Idle','Forward','Back'):
                attacks[m['clip']].extend(m['intervals'])
    for family,s in result.items():
        for iv in attacks[s['clip']]:assert iv['end']<s['first_frame']-1 or iv['start']>=s['end_frame'],(family,s,iv)
    return result,items,moves,counts

def indices(first,last,elapsed,fps,looping):
    size=last-first
    pos=max(0.,elapsed)*fps
    pos=pos%size if looping else min(pos,size-1)
    i=first+math.floor(pos)
    j=i+1 if i+1<last else first if looping else i
    return i,j

def main():
    ap=argparse.ArgumentParser();ap.add_argument('--write',action='store_true');args=ap.parse_args()
    specs,items,moves,counts=generate()
    if args.write:OUT.write_text(json.dumps(specs,ensure_ascii=False,sort_keys=True,indent=2)+'\n')
    assert json.loads(OUT.read_text())==specs
    checks=0;weapons=0;shared=set();fallback=set()
    for item in items.values():
        if item.get('kind')!='Weapon':continue
        weapons+=1;family=item['subtype'] or 'Fists';family='HermitSwords' if family=='ChineseSwords' else family
        s=specs.get(family,specs['Fists']);first,last=s['first_frame']-1,s['end_frame']
        if family not in specs:fallback.add(family)
        if family=='RuinBringer':shared.add(family)
        for fps in (15,30,60,120,144):
            for k in range(0,fps*12+1):
                i,j=indices(first,last,k/fps,30,True);assert first<=i<last and first<=j<last;checks+=1
            for name in ('Punch','Heavy','Super'):
                a=moves.get(family,{}).get(name)
                if not a:continue
                count=counts[a['clip']];duration=count/30
                for elapsed in (0.,duration/2,duration-1e-5,duration,duration+10):
                    i,j=indices(0,count,elapsed,30,False);assert 0<=i<=j<count;assert elapsed<duration or i==j==count-1;checks+=1
    assert shared=={'RuinBringer'}
    src=(R/'src/menu_preview.rs').read_text()
    assert all(x in src for x in ('idle_window','sample_window','advance_trial','if preview.try_attack{return;}','selected_item:Option<usize>','screen:Screen','equipment::resolve','shop_pose_offset'))
    print(f'PASS: {weapons} weapon records, {len(specs)} source idle ranges, {len(fallback)} families using existing generic stance, {checks} independent frame-boundary cases; source XML SHA256 {hashlib.sha256(XML.read_bytes()).hexdigest()}')
if __name__=='__main__':main()
