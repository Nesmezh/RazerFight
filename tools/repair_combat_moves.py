#!/usr/bin/env python3
"""Correct three imported attack-button selections using actual source moves/clips.
No new animation, interval, or damage is fabricated. Idempotent after reimport.
"""
import argparse, json
from pathlib import Path
FIXES={('TitanGiantSword','Punch'):'TitanGiantSwordSlash',('TitanGiantSword','Low'):'TitanGiantSwordLowSlash',('RuinBringer','Punch'):'RuinBringerSlash'}
def run(root,output=None):
    d=Path(root)/'assets/equipment'
    old=json.loads((d/'moves.json').read_text()); all_moves=json.loads((d/'all_moves.json').read_text()); idx=json.loads((d/'motion_index.json').read_text())
    for (family,action),name in FIXES.items():
        matches=[m for m in all_moves if family in m['types'] and m['action']==action and m['name']==name and m['clip'] in idx]
        assert len(matches)==1,(family,action,name,len(matches))
        assert matches[0]['intervals'] and all(i['edges'] for i in matches[0]['intervals'])
        old[family][action]=matches[0]
    path=Path(output) if output else d/'moves.json'
    path.write_text(json.dumps(old,ensure_ascii=False,separators=(',',':'))+'\n')
    print('OK: 3 source-authored weapon button selections:', ', '.join(FIXES.values()))
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--root',type=Path,default=Path(__file__).resolve().parents[1]);p.add_argument('--output',type=Path);a=p.parse_args();run(a.root,a.output)
