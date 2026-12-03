#!/usr/bin/env python3
"""Preserve authored alignment rules and template lineage, without guessing native merge semantics."""
import argparse, hashlib, json, zipfile, xml.etree.ElementTree as ET
from pathlib import Path
FILES=('stages.xml','raid_stages_default.xml','internalSettings.xml')
PREFIX='assets/sfml_data/mod/gamedata/'
def extract(apk):
    with zipfile.ZipFile(apk) as z:
        data={n:z.read(PREFIX+n) for n in FILES}
    roots={n:ET.fromstring(b) for n,b in data.items()}
    templates={}; fights=[]; nodes=[]
    def walk(e,path,file):
        if e.tag=='AttributesAlign':nodes.append({'source':file,'path':path,'rules':[dict(x.attrib) for x in e.findall('Delta')]})
        for i,x in enumerate(e):walk(x,f'{path}/{x.tag}[{i}]',file)
    def local(e):return [dict(x.attrib) for x in e.findall('./AttributesAlign/Delta')]
    for n in FILES[:2]:
        r=roots[n];walk(r,r.tag,n)
        for x in r.findall('./Warriors/Templates/Template'):
            templates[x.get('Name')]={'source':n,'attrs':dict(x.attrib),'rules':local(x)}
    def lineage(w):
        out=[]; seen=set(); t=w.get('Template')
        while t and t in templates:
            if t in seen:raise ValueError('template cycle '+t)
            seen.add(t);out.append(t);t=templates[t]['attrs'].get('Template')
        return {'ancestors':out[::-1],'unresolved_parent':t,'local_rules':local(w),'attrs':dict(w.attrib)}
    for n in FILES[:2]:
        for z in roots[n].findall('./Zones/Zone'):
            for b in z.findall('Battle'):
                for f in b.findall('Fight'):
                    fights.append({'source':n,'id':'|'.join(x.get('Name','') for x in (z,b,f)),'warriors':[lineage(w) for w in f.findall('./Warriors/Warrior')]})
    s=roots['internalSettings.xml']; damage=s.find('.//DamageFactor'); target=s.find('.//AlignTargetAttributes'); mod=s.find('.//ModifiedAlignFormula')
    return {'source_sha256':{n:hashlib.sha256(b).hexdigest() for n,b in data.items()},'damage_factor':{'authored':dict(damage.attrib),'max_default_native':20000},'target_attributes':[dict(x.attrib) for x in target],'modified_align':[dict(x.attrib) for x in mod],'templates':templates,'fights':fights,'raw_alignment_nodes':nodes}
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--apk',type=Path,required=True);p.add_argument('--out',type=Path,required=True);a=p.parse_args();d=extract(a.apk);a.out.parent.mkdir(parents=True,exist_ok=True);a.out.write_text(json.dumps(d,ensure_ascii=False,indent=2)+'\n');print(len(d['fights']),sum(len(f['warriors']) for f in d['fights']),len(d['templates']),len(d['raw_alignment_nodes']),sum(len(x['rules']) for x in d['raw_alignment_nodes']))
