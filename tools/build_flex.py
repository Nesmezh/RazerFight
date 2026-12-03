#!/usr/bin/env python3
"""Compile original Cloth nodes and links to sparse constraints; keep old geometry intact."""
import collections, json, math, hashlib
from import_equipment import R,D,RAW,xml,children,geometry,edge_nodes,pos,dump

def compile_model(b, sk, old):
    root=xml(b); nodes=children(root,'Nodes'); edges=children(root,'Edges'); sn=children(sk,'Nodes'); names={n.tag:i for i,n in enumerate(sn)}
    candidates=[n for n in nodes if n.get('Type')=='Node' and n.get('Cloth')=='1' and n.get('Fixed')!='1' and n.get('PinFixed')!='1' and n.tag not in names]
    if not candidates:return None,0
    g=geometry(b,sk,True); assert len(g['vertices'])==len(old['vertices']) and g['triangles']==old['triangles'] and g['capsules']==old['capsules'] and g['edges']==old['edges'], 'geometry order mismatch'
    for a,b0 in zip(g['vertices'],old['vertices']):
        a,b0=dict(a),dict(b0);assert all(abs(a.get(i,0)-b0.get(i,0))<1e-5 for i in a.keys()|b0.keys()), 'geometry weight mismatch'
    base=g['weights']; candidates=[n for n in candidates if n.tag in base and float(n.get('Mass','0'))>0]
    # Resolve exact macro coordinates, using the old reconstruction only for non-cloth local nodes.
    def make(active):
        w={n.tag:{i:1.} for i,n in enumerate(sn)}
        w.update({n.tag:{len(sn)+i:1.} for i,n in enumerate(active)})
        w.update({n.tag:base[n.tag] for n in nodes if n.get('Type')=='Node' and n.tag not in w and n.tag in base})
        for _ in range(40):
            changed=False
            for n in nodes:
                if n.tag in w or n.get('Type')!='MacroNode':continue
                refs=[n.get(f'ChildNode{i}') for i in range(1,int(n.get('NodesCount','4'))+1)]
                if not all(r in w for r in refs):continue
                v=collections.defaultdict(float)
                for i,r in enumerate(refs,1):
                    for j,u in w[r].items():v[j]+=float(n.get(f'LCC{i}','0'))*u
                if all(math.isfinite(x) and abs(x)<1000 for x in v.values()):w[n.tag]={j:x for j,x in v.items() if abs(x)>1e-8};changed=True
            if not changed:break
        links=[]
        for e in edges:
            a,b=edge_nodes(e)
            if a not in w or b not in w:continue
            v=collections.defaultdict(float)
            for i,s in [(a,-1),(b,1)]:
                for j,u in w[i].items():v[j]+=s*u
            v={j:u for j,u in v.items() if abs(u)>1e-7}
            if not any(j>=67 for j in v):continue
            length=float(e.get('Length','0')); muscle=e.get('Type')=='Muscle'; lo=float(e.get('MinLength','0')) if muscle else length; hi=float(e.get('MaxLength','100000')) if muscle else length
            if not all(math.isfinite(x) for x in (length,lo,hi)) or min(length,lo)<0 or hi<lo:continue
            links.append({'name':e.tag,'weights':sorted(v.items()),'length':length,'min':lo,'max':hi,'tension':float(e.get('Tension','0')) if muscle else 1.0,'muscle':muscle})
        return w,links
    w,links=make(candidates)
    # Only simulate components attached to the original fighter. A free disconnected decorative object cannot drift away.
    connected=set(range(67)); changed=True
    while changed:
        changed=False
        for e in links:
            ix={i for i,_ in e['weights']}
            if ix&connected and not ix<=connected:connected|=ix;changed=True
    active=[n for i,n in enumerate(candidates,67) if i in connected]
    if not active:return None,len(candidates)
    w,links=make(active)
    vertices={str(i):sorted(w[name].items()) for i,name in enumerate(g['names']) if name in w and any(j>=67 for j in w[name])}
    if not vertices:return None,len(candidates)
    particles=[{'name':n.tag,'seed':sorted(base[n.tag].items()),'mass':float(n.get('Mass')),'attenuation':float(n.get('Attenuation','0.1')),'collisible':n.get('Collisible')=='1','rest':pos(n)} for n in active]
    return {'particles':particles,'links':links,'vertices':vertices,'sha256':hashlib.sha256(b).hexdigest()},len(candidates)-len(active)

def run():
    old=json.loads((D/'geometry.json').read_text());items=json.loads((D/'items.json').read_text()); allowed={i['model'] for i in items.values() if i['kind']!='Ranged'}|{'body','head','mdl_weapon_cool_katana'}
    sk=xml((RAW/'mdl_skeleton.xml').read_bytes()); out={}; rejected={}; unconnected=0
    for k in sorted(allowed & old.keys()):
        try:
            model,skipped=compile_model((RAW/(k+'.xml')).read_bytes(),sk,old[k]);unconnected+=skipped
            if model:out[k]=model
        except Exception as e:rejected[k]=repr(e)
    dump(D/'flex.json',out);report={'models':len(out),'particles':sum(len(m['particles']) for m in out.values()),'links':sum(len(m['links']) for m in out.values()),'vertices':sum(len(m['vertices']) for m in out.values()),'unattached_or_unused':unconnected,'rejected':rejected,'items':sum(i['model'] in out and i['kind']!='Ranged' for i in items.values()),'weapon_models':sorted({i['model'] for i in items.values() if i['kind']=='Weapon' and i['model'] in out})};dump(R/'analysis/flex_report.json',report); print(report)
if __name__=='__main__':run()
