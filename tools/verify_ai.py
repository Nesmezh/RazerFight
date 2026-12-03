#!/usr/bin/env python3
"""Validate the AI source import and independent projection of original attacks.
Does not execute Rust or claim original OutcomeTable semantics.
"""
import argparse, hashlib, json, math, sys, zipfile
from pathlib import Path
import xml.etree.ElementTree as ET
import numpy as np
from import_ai import build
from verify_combat import read_clip
R=Path(__file__).resolve().parents[1]
sha=lambda b:hashlib.sha256(b).hexdigest()

def numeric():
    rng=np.random.default_rng(20261130); checks=0
    def separation(a,b):return float(np.linalg.norm(np.maximum(np.maximum(a[0]-b[1],b[0]-a[1]),0)))
    for _ in range(200):
        a=np.sort(rng.uniform(-600,600,(2,2)),axis=0);b=np.sort(rng.uniform(-600,600,(2,2)),axis=0)
        mirrored=lambda x:np.sort(x*np.array([-1.,1.]),axis=0)
        assert abs(separation(a,b)-separation(mirrored(a),mirrored(b)))<1e-10; checks+=1
        assert abs(separation(a,b)-separation(b,a))<1e-10; checks+=1
        assert separation(a,a)==0.; checks+=1
        assert separation(a,a+np.array([0.,1500.]))>0.;checks+=1
    return checks

def audit():
    path=R/'assets/data/ai_tactics.json'; old=sha(path.read_bytes());raw,j=build();assert sha(path.read_bytes())==old,'AI JSON not reproducible'
    assert len(j['records'])==14 and len(j['profiles'])==13 and len(j['weapons'])==85
    assert len(j['move_records'])==493 and len(j['move_rules'])==483
    assert len([r for r in j['records'] if r['attrs']['Name']=='Titan_Aggressive'])==2
    for n,h in j['hashes'].items():assert sha(raw[n])==h
    def weight(profile,name):
        p=j['profiles'][profile]; return float(next((x['attrs'].get('Base','0') for w in p['children'] if w['tag']=='AnimationWeights' for x in w['children'] if x['attrs'].get('Name','')==name),'0'))
    assert weight('Titan_Aggressive','ShortAttack')==400 and weight('Aggressive','ForwardStep')==1000
    assert weight('Lynx_Invisible','MagicPlayer')==0 and weight('Sensei','Weapon')>0
    tables=json.loads((R/'analysis/ai_original_tables.json').read_text())['tables'];assert len(tables)==1573 and len(set(t['path_id'] for t in tables))==1573
    assert all(t['decoded_bytes']>0 and len(t['sha256'])==len(t['decoded_sha256'])==64 for t in tables)
    D=R/'assets/equipment';load=lambda n:json.loads((D/(n+'.json')).read_text())
    p,g,it,m,idx,rig=(load(n) for n in ('physics','geometry','items','moves','motion_index','skeleton'));raw=(D/'motion.bin').read_bytes()
    assert {n:rig['nodes'].index(n) for n in ['NPivot','NHeel_1','NHeel_2','NToe_2']}=={'NPivot':18,'NHeel_1':31,'NHeel_2':30,'NToe_2':16}
    mapped=sum((v['name']+'|'+v['clip']) in j['move_rules'] for fam in m.values() for v in fam.values())
    idle=np.array(json.loads((R/'assets/fight/clips.json').read_text())['clips']['stance_idle']['frames'][0]['points'],dtype=float); body=p['body'];out=[]
    for id in ['WEAPON_TITAN_GIANT_SWORD','WEAPON_TWO_HANDED_SWORD','WEAPON_NONNA','WEAPON_ADMIRAL_SABERS','WEAPON_CHINESE_SWORDS']:
        item=it[id];model=g[item['model']];family='HermitSwords' if item['subtype']=='ChineseSwords' else item['subtype'];move=m[family]['Punch'];frames=read_clip(raw,idx,move['clip']);iv=move['intervals'][0]
        weights=np.zeros((len(model['vertices']),67));
        for i,row in enumerate(model['vertices']):
            for k,w in row:weights[i,k]+=w
        track=p['tracks'].get(move['clip'],[0]*len(frames));count=0;near=[];far=[]
        for i in range(iv['start'],min(iv['end']+1,len(frames))):
            v=weights@frames[i][:67]; v[:,0]+=track[i]-track[0];lo=v.min(0);hi=v.max(0)
            assert np.isfinite(v).all() and np.all(lo<=hi)
            for x in (45,60,90,120,180,240,350,500,2500):
                target=idle*np.array([-1.,1.])+np.array([x,0.]);a=[];b=[]
                for cap in body:
                    r=cap['radius'];q=target[cap['a']];s=target[cap['b']];a.append(np.minimum(q,s)-r);b.append(np.maximum(q,s)+r)
                tl=np.min(a,axis=0);th=np.max(b,axis=0);gap=np.linalg.norm(np.maximum(np.maximum(lo-th,tl-hi),0));mir=lambda l,h:(np.array([-h[0],l[1]]),np.array([-l[0],h[1]]));ml,mh=mir(lo,hi);al,ah=mir(tl,th);mg=np.linalg.norm(np.maximum(np.maximum(ml-ah,al-mh),0));assert abs(gap-mg)<1e-8
                if gap<=22:near.append(x)
                if x==2500:far.append(float(gap))
                count+=1
        assert near and far and min(far)>22,id
        out.append({'item':id,'move':move['name'],'candidate_distances':sorted(set(near)),'far_min_gap':min(far),'mirrored_predictions':count})
    content=json.loads((R/'assets/data/content.json').read_text());assigned=[w['attrs']['Tactic'] for f in content['fights'] for w in f['warriors'] if 'Tactic' in w['attrs']];assert all(x in j['profiles'] for x in assigned)
    result={'profiles':len(j['profiles']),'source_tactic_records':len(j['records']),'source_move_records':len(j['move_records']),'source_move_keys':len(j['move_rules']),'matched_equipment_action_records':mapped,'equipment_action_records':sum(map(len,m.values())),'assigned_warriors':len(assigned),'bzip2_tables':len(tables),'decompressed_bytes':sum(t['decoded_bytes'] for t in tables),'numeric_checks':numeric(),'original_model_predictions':out,'rust_executed':False,'original_table_semantics_recovered':False}
    print(json.dumps(result,ensure_ascii=False,indent=2));return result
if __name__=='__main__':
    a=argparse.ArgumentParser();a.add_argument('--output',type=Path);args=a.parse_args();r=audit()
    if args.output:args.output.write_text(json.dumps(r,ensure_ascii=False,indent=2)+'\n')
