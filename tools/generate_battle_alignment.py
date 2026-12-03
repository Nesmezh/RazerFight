#!/usr/bin/env python3
"""Bind only unambiguous local highest-priority rules. No special-mode guessing."""
import argparse, json, hashlib
from pathlib import Path
R=Path(__file__).resolve().parents[1]
def generate(source, content):
    targets={x['Name']:float(x['Value']) for x in source['target_attributes']}
    modified={x['Name']:{'threshold':float(x['MinAttributeDifference']),'apply_to_player':x['ApplyTo']=='Player','multiplier':float(x['DamageMultiplier']),'net_damage':float(x['NetDamage'])} for x in source['modified_align']}
    by={(x['source'],x['id']):x for x in source['fights']}
    rows=[]; excluded=[]
    for stage in content['fights']:
        key=(stage['source'],stage['id']); original=by.get(key)
        def skip(reason):excluded.append({'source':key[0],'id':key[1],'reason':reason})
        if original is None or len(original['warriors'])!=1 or len(stage['warriors'])!=1:skip('not one authored opponent');continue
        w=original['warriors'][0]; cw=stage['warriors'][0]['attrs']
        if cw.get('NotAI')=='1':skip('dummy');continue
        if w['unresolved_parent']:skip('unresolved template '+w['unresolved_parent']);continue
        if any(cw.get(k)!=v for k,v in w['attrs'].items()):skip('warrior attributes mismatch');continue
        inherited=[r for name in w['ancestors'] for r in source['templates'][name]['rules']]
        local=w['local_rules']; priority=lambda r:int(r.get('Priority','0'))
        if not local or max(map(priority,local))<=max(map(priority,inherited),default=-1):skip('ambiguous inheritance');continue
        highest=max(map(priority,local))
        selected=[r for r in local if priority(r)==highest]
        if any('Eclipse' in r for r in selected):skip('mode-dependent highest priority');continue
        rules=[{'priority':priority(r),'weight':float(r['Factor']),'shift':float(r['Shift']),'eclipse_enum':2} for r in selected]
        rows.append({'source':key[0],'id':key[1],'rules':rules})
    return {'targets':targets,'modified':modified,'stages':rows,'excluded':excluded,'source_sha256':source['source_sha256']}
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--content',required=True,type=Path);p.add_argument('--out',type=Path,default=R/'assets/data/battle_alignment_recovered.json');a=p.parse_args()
    result=generate(json.loads((R/'analysis/alignment_source.json').read_text()),json.loads(a.content.read_text()))
    a.out.write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n');print(len(result['stages']),'bound stages;',len(result['excluded']),'excluded:',result['excluded'])
