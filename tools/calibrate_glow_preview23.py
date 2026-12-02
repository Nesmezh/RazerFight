#!/usr/bin/env python3
"""Deterministic calibration from original atlas pixels; not original Unity emission parameters."""
from pathlib import Path
import json, hashlib, xml.etree.ElementTree as ET
from PIL import Image
R=Path(__file__).resolve().parents[1]
load=lambda p:json.loads((R/p).read_text())
profiles=load('assets/data/vfx_additive_preview20.json')
seq=load('assets/data/vfx18.json')['sequences']
meta=load('analysis/vfx_additive_profiles_preview20.json')['profiles']
linear=[(x/255/12.92 if x/255<=.04045 else ((x/255+.055)/1.055)**2.4) for x in range(256)]
def calibration(file,frames,base):
    p=R/'assets'/file
    im=Image.open(p).convert('RGBA'); bins=[0]*256; count=0
    for rect in frames:
        crop=im.crop(tuple(rect)); step=max(1,int((crop.width*crop.height/16384)**.5))
        if step>1: crop=crop.resize((max(1,crop.width//step),max(1,crop.height//step)),Image.Resampling.NEAREST)
        for r,g,b,a in crop.getdata():
            if a<64:continue
            v=round(linear[max(r,g,b)]*a);bins[v]+=1;count+=1
    target=count*.95; total=0; q=0
    for i,n in enumerate(bins):
        total+=n
        if total>=target:q=i;break
    p95=q/255 if count else 0.
    factor=min(1.08,max(.88,.9/max(p95,.01)))
    return {'gain':round(min(1.,base*factor),5),'p95':round(p95,6),'samples':count,'sha256':hashlib.sha256(p.read_bytes()).hexdigest()}
cal={}; audit=[]
for m in meta:
    s=seq[m['sequence']];file=m['file'];r=calibration(file,s['frames'],profiles[file]);cal[file]=r['gain'];audit.append({'sequence':m['sequence'],'file':file,'old_gain':profiles[file],**r})
# Only explicit authored light/flash SimpleEffect objects with exact XML matches;
# keep the original alpha-composited layer, add a faint optional halo.
light_names={'flame_glow3','spot_light','spot_light2','glow_1','blue_glow','glow_red','glow_red2','light_1','light2','green-light','blue_light','light_NEW','lightning1','lightning2','lightning4','lightning5','lightning6'}
lights={}; light_audit=[]
for key,a in load('assets/data/live_arenas.json').items():
    if not a['layered']:continue
    xml=R/'source_data/config/locations'/key/f'{key}_params.xml'
    if not xml.exists():continue
    root=ET.parse(xml).getroot()
    for o in a['objects']:
        if o['name'] not in light_names or o['tag']!='SimpleEffect' or not o['file'] or len(o['frames'])!=1 or o.get('kind') or o.get('masked_inside') or 'Transparency' not in o['curves']:continue
        matches=[e for e in root.iter('SimpleEffect') if e.attrib==o['source_attrs']]
        if not matches:continue
        r=calibration(o['file'],o['frames'],.6)
        # Keyed by arena and original object index (not atlas, which has non-light frames).
        idx=f"{key}:{o['layer']}:{o['index']}";lights[idx]=r['gain'];light_audit.append({'key':idx,'name':o['name'],'file':o['file'],'attrs':o['source_attrs'],**r})
(R/'assets/data/glow_preview23.json').write_text(json.dumps({'combat':cal,'arena':lights},indent=2,sort_keys=True)+'\n')
(R/'analysis/glow_preview23_report.json').write_text(json.dumps({'combat':audit,'arena':light_audit,'method':'Bounded gain correction from sampled alpha-weighted linear peak channel p95. Halo and calibration are local reconstruction, not recovered Unity Bloom.'},indent=2)+'\n')
print('calibrated',len(cal),'combat atlases;',len(lights),'arena lights across',len({x.split(':')[0] for x in lights}),'arenas;',sum(a['samples'] for a in audit+light_audit),'sampled pixels')
