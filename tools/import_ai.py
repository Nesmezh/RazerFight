#!/usr/bin/env python3
"""Import original tactic XML, preserve duplicates and index compressed matchup tables.
Runtime interpretation is reconstructed; opaque table payloads are not interpreted.
"""
import argparse, bz2, hashlib, json, struct, zipfile
from pathlib import Path
import xml.etree.ElementTree as ET
R=Path(__file__).resolve().parents[1]
def sha(b): return hashlib.sha256(b).hexdigest()
def node(e): return {'tag':e.tag,'attrs':dict(e.attrib),'children':[node(c) for c in e]}
def key(n): return (n['tag'], n['attrs'].get('Name', n['attrs'].get('Animation','')))
def merge(a,b):
    out={'tag':b['tag'],'attrs':{**a['attrs'],**b['attrs']},'children':list(a['children'])}
    for c in b['children']:
        i=next((i for i,x in enumerate(out['children']) if key(x)==key(c)),None)
        if i is None:out['children'].append(c)
        else:out['children'][i]=merge(out['children'][i],c)
    return out

def build():
    src=R/'source_data/config'; raw={n:(src/n).read_bytes() for n in ('tacticSettings.xml','ComputerSettings.xml','animations/moves.xml','perks.xml')}
    t=ET.fromstring(raw['tacticSettings.xml']); c=ET.fromstring(raw['ComputerSettings.xml']); records=[node(x) for x in t.findall('./Tactics/Tactic')]
    by={x['attrs']['Name']:x for x in records}; resolved={}
    def resolve(n,stack=()):
        if n in resolved:return resolved[n]
        if n in stack:raise ValueError('cycle: '+n)
        p=by[n]; parent=p['attrs'].get('Template'); r=merge(resolve(parent,(*stack,n)),p) if parent else p
        weights=next((x for x in p['children'] if x['tag']=='AnimationWeights' and x['children']),None)
        if weights and n!='Beginner':r={**r,'children':[weights if x['tag']=='AnimationWeights' else x for x in r['children']]}
        resolved[n]=r; return r
    for n in by:resolve(n)
    standard=next(x for x in resolved['Standard']['children'] if x['tag']=='AnimationWeights')
    for n,p in list(resolved.items()):
        if not any(x['tag']=='AnimationWeights' and x['children'] for x in p['children']):resolved[n]={**p,'children':[x for x in p['children'] if x['tag']!='AnimationWeights']+[standard]}
    moves=ET.fromstring(raw['animations/moves.xml']); move_rules={}; move_records=[]
    for m in moves.find('Moves'):
        name=m.get('Name',''); clip=Path(m.get('FileName','')).stem.lower(); tactics=m.find('Tactics')
        if tactics is None or not name or not clip:continue
        record=node(tactics); record['attrs']=dict(m.attrib);move_records.append(record);move_rules[name+'|'+clip]=record
    perks=ET.fromstring(raw['perks.xml']); switches=[{'perk':p.get('Name'),'triggers':[node(t) for t in p.findall('Trigger') if t.find('.//SetTactic') is not None]} for p in perks if p.find('.//SetTactic') is not None]
    result={'move_rules':move_rules,'move_records':move_records,'tactic_switches':switches,'hashes':{n:sha(b) for n,b in raw.items()},'records':records,'profiles':resolved,'computer':node(c),'root':node(t),'weapons':[x.get('TacticWeapon') for x in c.findall('.//Weapon')]}
    (R/'assets/data/ai_tactics.json').write_text(json.dumps(result,ensure_ascii=False,separators=(',',':'),allow_nan=False))
    print('AI: original records',len(records),'unique profiles',len(resolved),'weapon/ranged entries',len(result['weapons']),'moves',len(move_records),'unique',len(move_rules),'perk switches',len(switches))
    return raw,result

def index_apk(apk,raw,extract=None):
    from probe import unpack
    from serial import objects
    from import_apk import text
    records=[]
    if extract is not None:extract.mkdir(parents=True,exist_ok=True)
    with zipfile.ZipFile(apk) as z:
        for n,b in raw.items():assert z.read('assets/sfml_data/mod/gamedata/'+n)==b,n
        source='assets/sfml_data/gamedata/bundles/ADDITIONAL/TACTICS'; bundle=z.read(source)
        for cab,d in unpack(bundle):
            if len(d)<48 or struct.unpack_from('>I',d,8)[0]!=22:continue
            for pid,cl,blob in objects(d):
                if cl!=49:continue
                n,b=text(blob); rec={'name':n,'path_id':pid,'compressed_bytes':len(b),'sha256':sha(b)}
                if extract is not None:(extract/(str(pid)+'.bz2')).write_bytes(b)
                try:
                    q=bz2.decompress(b);rec.update(decoded_bytes=len(q),decoded_sha256=sha(q),prefix=q[:16].hex())
                except (OSError,ValueError):rec['error']='BZip2 decode failed'
                records.append(rec)
    out={'source':source,'bundle_sha256':sha(bundle),'tables':sorted(records,key=lambda x:x['name'])}
    (R/'analysis/ai_original_tables.json').write_text(json.dumps(out,indent=2));print('AI table inventory',len(records),'decoded',sum('decoded_bytes' in x for x in records))
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--apk');p.add_argument('--extract-tables',type=Path);a=p.parse_args();raw,_=build()
    if a.apk:index_apk(a.apk,raw,a.extract_tables)
