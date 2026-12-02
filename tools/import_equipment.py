#!/usr/bin/env python3
import argparse,collections,hashlib,json,math,struct,zipfile,tempfile,shutil
from pathlib import Path
import xml.etree.ElementTree as ET
from PIL import Image,ImageDraw
from probe import unpack
from serial import objects
from import_apk import text
import numpy as np
from decode_models import from_apk,decode
R=Path(__file__).resolve().parents[1];D=R/'assets/equipment';RAW=R/'source_data/equipment';D.mkdir(exist_ok=True);RAW.mkdir(exist_ok=True)
def dump(p,v):p.write_text(json.dumps(v,separators=(',',':'),ensure_ascii=False))
def xml(b):
 try:return ET.fromstring(b)
 except (ET.ParseError,ValueError,LookupError):return ET.fromstring(b.decode('cp1251').replace('WiHM_1-ows-1251','windows-1251'))
def frames(b):
 n,=struct.unpack_from('<I',b);assert 0<n<5000;off=4;out=[]
 for _ in range(n):
  flag,count=struct.unpack_from('<BI',b,off);off+=5;assert flag in (0,1,2,3,4,5) and 67<=count<=256
  pts=list(struct.iter_unpack('<fff',b[off:off+count*12]));off+=count*12;assert len(pts)==count and all(math.isfinite(v) and abs(v)<100000 for p in pts for v in p)
  out.append([(p[0]-pts[18][0],p[1]) for p in pts])
 assert off==len(b) or (off+1==len(b) and b[off:]==b"\x01");return out

def children(root,tag):
 return list(root.find(tag)) if root.find(tag) is not None else []
def pos(n):return tuple(float(n.get(a,'0')) for a in 'XYZ')
def edge_nodes(e):return (e.get('End1') or e.get('Node1'),e.get('End2') or e.get('Node2'))

def geometry(b,skeleton,with_names=False):
 root=xml(b);nodes=children(root,'Nodes');edges=children(root,'Edges');figs=children(root,'Figures');sn=children(skeleton,'Nodes');anchors={x.tag:i for i,x in enumerate(sn)};weights={k:{i:1.} for k,i in anchors.items()};local=[n for n in nodes if n.get('Type')=='Node' and n.tag not in weights];approx=set()
 def macros():
  for _ in range(20):
   changed=False
   for x in nodes:
    if x.tag in weights or x.get('Type')!='MacroNode':continue
    refs=[x.get(f'ChildNode{i}') for i in range(1,int(x.get('NodesCount','4'))+1)]
    if not all(r in weights for r in refs):continue
    w=collections.defaultdict(float)
    for i,ref in enumerate(refs,1):
     for j,v in weights[ref].items():w[j]+=float(x.get(f'LCC{i}','0'))*v
    if all(math.isfinite(v) and abs(v)<1000 for v in w.values()):
     weights[x.tag]={j:round(v,8) for j,v in w.items() if abs(v)>1e-8};changed=True
     if any(r in approx for r in refs):approx.add(x.tag)
   if not changed:break
 macros()
 # Free cloth/chain nodes do not have animation channels. Approximate their
 # rest-position attachment using nearby *original* resolved macro vertices.
 # Do not bind a missile/bag rig to a human rig or simulate cloth here.
 if not any(n.get('ChildNode1','').startswith(('Ranged-','PunchbagSkelet-')) for n in nodes):
  candidates=[n for n in nodes if n.tag in weights and n.get('Type')=='MacroNode']
  if not candidates:candidates=sn
  if candidates:
   xyz=np.array([pos(n) for n in candidates]);
   for n in local:
    target=np.array(pos(n));dist=np.linalg.norm(xyz-target,axis=1);ix=np.argsort(dist)[:min(12,len(dist))];d=xyz[ix]-target;scale=max(float(np.median(dist[ix])),1.);a=np.vstack([d.T/scale,np.ones(len(ix))]);b0=np.array([0.,0.,0.,1.]);penalty=np.diag(0.025*(1+dist[ix]/scale));v=np.linalg.lstsq(np.vstack([a,penalty]),np.concatenate([b0,np.zeros(len(ix))]),rcond=None)[0];ss=float(v.sum())
    if abs(ss)<1e-6 or not np.isfinite(v).all():continue
    v/=ss;w=collections.defaultdict(float)
    for i,c in zip(ix,v):
     for j,u in weights[candidates[int(i)].tag].items():w[j]+=float(c)*u
    if all(math.isfinite(x) and abs(x)<1000 for x in w.values()):weights[n.tag]={j:round(x,7) for j,x in w.items() if abs(x)>1e-7};approx.add(n.tag)
 macros()
 used={};verts=[]
 def vertex(n):
  if n not in weights:return None
  if n not in used:used[n]=len(verts);verts.append(list(weights[n].items()))
  return used[n]
 es={};edge_names={}
 for e in children(skeleton,'Edges')+edges:
  a,b=edge_nodes(e);x,y=vertex(a),vertex(b)
  if x is not None and y is not None:es[e.tag]=[x,y];edge_names[e.tag]=(a,b)
 tri=[];caps=[];approx_figures=0;surface=0;other=collections.Counter();missing=collections.Counter()
 for f in figs:
  typ=f.get('Type')
  if typ=='Triangle':
   surface+=1;refs=[f.get(f'Node{i}') for i in (1,2,3)];ids=[vertex(n) for n in refs]
   if None not in ids:tri.append(ids);approx_figures+=any(n in approx for n in refs)
   else:missing.update(n for n,v in zip(refs,ids) if v is None)
  elif typ=='Capsule':
   surface+=1;edge=f.get('Edge')
   if edge in es:
    a,b=es[edge];caps.append([a,b,*[float(f.get(k,'0')) for k in ('Margin1','Margin2','Radius1','Radius2')]]);approx_figures+=any(n in approx for n in edge_names[edge])
   else:missing[edge]+=1
  else:other[typ]+=1
 result={'vertices':verts,'triangles':tri,'capsules':caps,'edges':es,'total':surface,'approx_figures':approx_figures,'non_surface':dict(other),'missing_refs':dict(missing)}
 if with_names:result.update(names=list(used),weights=weights)
 return result

def ranged_image(k,b,skeleton):
 root=xml(b);nodes={n.tag:pos(n) for n in children(skeleton,'Nodes')+children(root,'Nodes')};es={e.tag:edge_nodes(e) for e in children(skeleton,'Edges')+children(root,'Edges')};fs=[];caps=[];total=0
 for f in children(root,'Figures'):
  typ=f.get('Type')
  if typ=='Triangle':
   total+=1;refs=[f.get(f'Node{i}') for i in (1,2,3)]
   if all(n in nodes for n in refs):fs.append([nodes[n] for n in refs])
  elif typ=='Capsule':
   total+=1;refs=es.get(f.get('Edge'),[])
   if len(refs)==2 and all(n in nodes for n in refs):
    a,b=(np.array(nodes[n]) for n in refs);m1,m2,r1,r2=[float(f.get(k,'0')) for k in ('Margin1','Margin2','Radius1','Radius2')];caps.append((a+(b-a)*m1,b+(a-b)*m2,r1,r2))
 if not fs and not caps:return None
 def area(ax):
  a,b=ax;return sum(abs((q[a]-p[a])*(r[b]-p[b])-(q[b]-p[b])*(r[a]-p[a])) for p,q,r in fs)+sum(math.hypot(q[a]-p[a],q[b]-p[b])*(r1+r2)+math.pi*(r1*r1+r2*r2)/2 for p,q,r1,r2 in caps)
 a,b=max([(0,1),(0,2),(2,1)],key=area);pts=[(p[a],-p[b]) for f in fs for p in f]
 for p,q,r1,r2 in caps:
  for v,r in [(p,r1),(q,r2)]:pts.extend([(v[a]-r,-v[b]-r),(v[a]+r,-v[b]+r)])
 x0,y0=map(min,zip(*pts));x1,y1=map(max,zip(*pts));w=x1-x0;h=y1-y0
 if max(w,h)<=0:return None
 s=124/max(w,h);im=Image.new('RGBA',(max(1,math.ceil(w*s))+4,max(1,math.ceil(h*s))+4));draw=ImageDraw.Draw(im);ink=(12,9,12,255)
 def pt(p):return (2+(p[a]-x0)*s,2+(-p[b]-y0)*s)
 for f in fs:draw.polygon([pt(p) for p in f],fill=ink)
 for p,q,r1,r2 in caps:
  x,y=pt(p);u,v=pt(q);r1*=s;r2*=s;l=math.hypot(u-x,v-y)
  if l>1e-6:
   nx,ny=-(v-y)/l,(u-x)/l;draw.polygon([(x+nx*r1,y+ny*r1),(u+nx*r2,v+ny*r2),(u-nx*r2,v-ny*r2),(x-nx*r1,y-ny*r1)],fill=ink)
  for cx,cy,r in [(x,y,r1),(u,v,r2)]:draw.ellipse((cx-r,cy-r,cx+r,cy+r),fill=ink)
 fn='equipment/ranged/'+k+'.png';im.save(R/'assets'/fn);return {'file':fn,'size':[w,h],'triangles':len(fs),'capsules':len(caps),'total':total,'projection':[a,b]}
def run(z):
 params=from_apk(z);decoded=set();decode_errors={}
 items=[i for i in json.loads((R/'assets/data/content.json').read_text())['items'] if i['kind'] in ('Weapon','Helm','Ranged','Armor')];models={i['attrs'].get('Model','').lower() for i in items}-{''};models|={'head','body','weapon_titan_kusarigama','mdl_sff_ranged_pirate_crossbow_arrow'};skeleton_names={'mdl_skeleton','mdl_skeleton_heavy','mdl_skeleton_missile','mdl_skeleton_punching_bag','mdl_punch_bag_anniversity_skelet','mdl_skeleton_gatekeeper','mdl_skelet_magic_with_mirror_nodes','mdl_skeleton_shogun_wakidzashi','mdl_skeleton_magic'};models|=skeleton_names;types={i['attrs'].get('SubType','') for i in items if i['kind']=='Weapon'};required=set();defs=[]
 for m in xml(z.read('assets/sfml_data/mod/gamedata/animations/moves.xml')).find('Moves'):
  sub=[i.get('SubType','') for i in m.findall('./Locks//Item') if i.get('Type')=='Weapon' and i.get('SubType') in types]; ranged_types=['Ranged:'+i.get('SubType','') for i in m.findall('./Locks//Item') if i.get('Type')=='Ranged' and i.get('SubType')];name=m.get('Name','');clip=Path(m.get('FileName','')).stem.lower();ln=name.lower();action=None;iv=[]
  if not clip:continue
  if ranged_types and m.get('Type')=='ATTACK' and ln.startswith('ranged') and 'player' in ln:
   required.add(clip);defs.append({'name':name,'clip':clip,'types':ranged_types,'action':'Ranged','intervals':[],'priority':int(m.get('Priority','0')) if m.get('Priority','0').isdigit() else 0});continue
  if not sub:continue
  if m.get('Type')=='ATTACK':
   if any(x.get('Type')=='Ranged' for x in m.findall('./Conditions/Keys/Key')):continue
   action=next((a for k,a in [('super','Super'),('special','Super'),('double','Double'),('spinning','Spin'),('spin','Spin'),('upper','Upper'),('low','Low'),('heavy','Heavy')] if k in ln),'Punch')
   for x in m.findall('./Intervals/Interval'):
    dm=x.find('Damage')
    if x.get('Type')!='Attack' or dm is None:continue
    try:lo=int(x.get('Start','1'));hi=int(x.get('End','1'));dmg=float(dm.get('Value','0'))*100
    except ValueError:continue
    if 0<lo<=hi and 0<dmg<=200:iv.append({'start':lo-1,'end':hi-1,'damage':dmg,'edges':[e.get('Name') for e in x.findall('./AttackingParts/Edge') if e.get('Name')]})
   if not iv:continue
  elif 'stepforward' in ln:action='Forward'
  elif 'stepback' in ln:action='Back'
  elif ln.endswith('idle') and not any(s in ln for s in ('stance','start','win','lose')):action='Idle'
  if action:required.add(clip);defs.append({'name':name,'clip':clip,'types':sub,'action':action,'intervals':iv,'priority':int(m.get('Priority','0')) if m.get('Priority','0').isdigit() else 0})
 sources=collections.defaultdict(set)
 for x in json.loads((R/'analysis/apk_report.json').read_text())['text_assets']:
  k=x['name'].lower()
  if k in required|models:sources[x['source'].split(':')[0]].add(k)
 for bundle in json.loads((R/'analysis/bundle_catalog.json').read_text()):
  for x in bundle['text_assets']:
   k=x['name'].lower()
   if k in required|models:sources[bundle['name']].add(k)
 mb={};prov={};cb={};seq={};encoded=set();encoded_provenance={};rejected=[]
 for n in z.namelist():
  if '/mod/gamedata/models/' in n and n.endswith('.xml'):
   k=Path(n).stem.lower();b=z.read(n);mb[k]=b;prov['model:'+k]={'source':n,'sha256':hashlib.sha256(b).hexdigest()}
 for entry,want in sources.items():
  try:
   b=z.read(entry);files=unpack(b) if b.startswith(b'UnityFS\0') else [(b'',b)]
   for cab,data in files:
    if len(data)<48 or struct.unpack_from('>I',data,8)[0]!=22:continue
    for pid,cl,raw in objects(data):
     if cl!=49:continue
     name,b=text(raw);k=name.lower()
     if k not in want:continue
     src={'source':entry+':'+cab.decode()+':'+str(pid),'sha256':hashlib.sha256(b).hexdigest()}
     if k in models and k not in mb:
      try:root=xml(b);assert root.tag=='Scene' and (root.find('Figures') is not None or root.find('Nodes') is not None);mb[k]=b;prov['model:'+k]=src
      except Exception:
       try:
        plain=decode(b,params);mb[k]=plain;decoded.add(k);prov['model:'+k]={**src,'encoded_sha256':src['sha256'],'sha256':hashlib.sha256(plain).hexdigest(),'format':'base64-aes256-cbc-pkcs7'}
       except Exception as e:encoded.add(k);encoded_provenance[k]=src;decode_errors[k]=str(e)
     if k in required and k not in seq:
      try:seq[k]=frames(b);cb[k]=b;prov['clip:'+k]=src
      except Exception as e:rejected.append([k,type(e).__name__])
  except Exception as e:rejected.append([entry,str(e)])
 for k,b in mb.items():(RAW/(k+'.xml')).write_bytes(b)
 for k,b in cb.items():(RAW/(k+'.bytes')).write_bytes(b)
 index={};blob=bytearray()
 for k,ss in sorted(seq.items()):
  index[k]=len(blob);blob+=struct.pack('<I',len(ss))
  for f in ss:blob+=struct.pack('<H',len(f));blob+=b''.join(struct.pack('<ff',*p) for p in f)
 (D/'motion.bin').write_bytes(blob);dump(D/'motion_index.json',index)
 active=collections.defaultdict(dict);allmoves=[]
 for m in defs:
  if m['clip'] not in seq:continue
  m['intervals']=[i for i in m['intervals'] if i['end']<len(seq[m['clip']])]
  if m['action'] not in ('Idle','Forward','Back','Ranged') and not m['intervals']:continue
  allmoves.append(m)
  for t in m['types']:
   old=active[t].get(m['action'])
   if old is None or m['priority']>old['priority']:active[t][m['action']]=m
 dump(D/'moves.json',active);dump(D/'all_moves.json',allmoves)
 gs={};errors={};ranged={};(D/'ranged').mkdir(exist_ok=True)
 skeleton=xml(mb['mdl_skeleton']);missile_skeleton=xml(mb['mdl_skeleton_missile']);assert len(children(skeleton,'Nodes'))==67 and len(children(skeleton,'Edges'))==193
 dump(D/'skeleton.json',{'nodes':[n.tag for n in children(skeleton,'Nodes')],'edges':{e.tag:list(edge_nodes(e)) for e in children(skeleton,'Edges')}})
 for k,b in mb.items():
  if k in skeleton_names:continue
  try:gs[k]=geometry(b,skeleton)
  except Exception as e:errors[k]=str(e)
 for k in ({i['attrs'].get('Model','').lower() for i in items if i['kind']=='Ranged'}|{'mdl_sff_ranged_pirate_crossbow_arrow'})&mb.keys():
  try:
   v=ranged_image(k,mb[k],missile_skeleton)
   if v:ranged[k]=v
  except Exception as e:errors[k]=str(e)
 static={}
 for k,sk in [('mdl_punching_bag','mdl_skeleton_punching_bag'),('mdl_punch_bag_anniversity','mdl_punch_bag_anniversity_skelet')]:
  if k in mb and sk in mb:
   v=ranged_image(k,mb[k],xml(mb[sk]))
   if v:static[k]=v
 dump(D/'static_objects.json',static)
 dump(D/'geometry.json',gs);dump(D/'ranged.json',ranged);eq={};rows=[]
 for i in items:
  k=i['attrs'].get('Model','').lower();t=i['attrs'].get('SubType','');kind=i['kind'];g=gs.get(k);n=len(g['triangles'])+len(g['capsules']) if g else 0;row={'id':i['id'],'kind':kind,'model':k,'subtype':t,'renderable':k in ranged if kind=='Ranged' else bool(n),'figures':(ranged[k]['triangles']+ranged[k]['capsules']) if kind=='Ranged' and k in ranged else n,'total_figures':ranged[k]['total'] if kind=='Ranged' and k in ranged else g['total'] if g else 0,'approx_figures':g['approx_figures'] if g and kind!='Ranged' else 0,'moves':list(active.get(t,{})),'model_status':'decoded' if k in decoded else 'open' if k in mb else 'encoded' if k in encoded else 'not_found'};rows.append(row);eq[i['id']]=row
 dump(D/'items.json',eq);report={'items':rows,'models':{k:{'figures':len(g['triangles'])+len(g['capsules']),'total':g['total'],'approx_figures':g['approx_figures'],'non_surface':g['non_surface'],'missing_refs':g['missing_refs']} for k,g in gs.items()},'skeletons':sorted(skeleton_names&mb.keys()),'decoded_models':sorted(decoded),'decode_errors':decode_errors,'encoded_models':sorted(encoded-mb.keys()),'encoded_provenance':{k:v for k,v in encoded_provenance.items() if k not in mb},'clips':len(seq),'frames':sum(map(len,seq.values())),'move_definitions':len(allmoves),'active_families':sum(not k.startswith('Ranged:') for k in active),'ranged_families':sum(k.startswith('Ranged:') for k in active),'all_definitions':len(defs),'ranged':ranged,'static_objects':static,'errors':errors,'rejected':rejected,'provenance':prov};dump(R/'analysis/equipment_report.json',report);print({k:report[k] for k in ('clips','frames','move_definitions','active_families','all_definitions')});print(collections.Counter((i['kind'],i['renderable']) for i in rows));print('ranged',list(ranged),'errors',errors)
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('--apk',type=Path);p.add_argument('--parts',type=Path);a=p.parse_args()
 if a.apk:
  with zipfile.ZipFile(a.apk) as z:run(z)
 elif a.parts:
  parts=sorted(a.parts.glob('SF2_mod.zip.[0-9][0-9][0-9]'));assert [int(x.suffix[1:]) for x in parts]==list(range(1,18))
  with tempfile.TemporaryDirectory() as t:
   outer=Path(t)/'outer.zip';apk=Path(t)/'source.apk'
   with outer.open('wb') as dst:
    for part in parts:
     with part.open('rb') as src:shutil.copyfileobj(src,dst,1024*1024)
   with zipfile.ZipFile(outer) as z:
    with z.open(next(n for n in z.namelist() if n.endswith('.apk'))) as src,apk.open('wb') as dst:shutil.copyfileobj(src,dst,1024*1024)
   with zipfile.ZipFile(apk) as z:run(z)
 else:p.error('provide --apk or --parts')
