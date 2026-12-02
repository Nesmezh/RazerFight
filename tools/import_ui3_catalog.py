#!/usr/bin/env python3
"""Lossless source-derived catalog, with explicitly decoded common UI fields.
The retained original serialized files remain authoritative for unknown fields.
No inferred text, sprite, layout, or controller is substituted for a missing reference.
"""
import collections,hashlib,json,math,struct,zipfile,xml.etree.ElementTree as ET
from pathlib import Path
from serial import objects
R=Path(__file__).resolve().parents[1]
sha=lambda b:hashlib.sha256(b).hexdigest()
def string(b,p):
 if p+4>len(b):raise ValueError('string bounds')
 n=struct.unpack_from('<I',b,p)[0];end=p+4+n
 if n>len(b)-p-4:raise ValueError('string length')
 return b[p+4:end].decode('utf-8'),(end+3)&~3

def make():
 graph=json.loads((R/'analysis/original_ui_scene_graph.json').read_text()); ui=json.loads((R/'analysis/ui_import_report.json').read_text()); extra=json.loads((R/'analysis/ui3_resources.json').read_text())['resources']; scan=json.loads((R/'analysis/ui3_apk_scan.json').read_text()); assert not scan['omitted'];assert scan['counts']['verified_known']==len(graph['scenes'])
 out={}; counts=collections.Counter(); unresolved=collections.Counter(); scripts=collections.Counter(); loc={}
 for lang in ('eng','rus'):
  path=R/'source_data/config'/f'{lang}.xml';loc[lang]={e.attrib['Title']:e.text or '' for e in ET.parse(path).iter('Word') if 'Title' in e.attrib}
 def translate(l,key):
  seen=set()
  while key in l and key not in seen:
   seen.add(key);v=l[key]
   if not v.startswith('%') or v[1:] not in l:return v
   key=v[1:]
  return l.get(key,'')
 def resolve(path,name):
  if not name:return None
  keys=['mod.'+path.removeprefix('UI/').replace('/','.')+name,name]
  if path=='UI/Items/':keys.insert(0,'item.'+name)
  for key in keys:
   if key in ui['sprites']:return ui['sprites'][key]['file']
  if name in extra:return extra[name]['file']
  unresolved[(path,name)]+=1;return None
 with zipfile.ZipFile(R/'source_data/original_ui_scene_files.zip') as z:
  for scene in graph['scenes']:
   raw=z.read(scene['source']);assert sha(raw)==scene['sha256'];obj={p:(c,d) for p,c,d in objects(raw)}; nodes=[]
   for n in scene['nodes']:
    node={k:v for k,v in n.items() if k!='components'};components=[]
    for c in n['components']:
     cls,b=obj[c['path_id']];assert sha(b)==c['sha256'];v=dict(c);counts['components']+=1
     script=c.get('script');scripts[script or str(cls)]+=1
     if cls==114 and script in ('ResolutionImage','ResolutionImageLE','ResolutionImageSkew','ResolutionImageAvatar','Image') and len(b)>=136:
      color=list(struct.unpack_from('<4f',b,44));assert all(math.isfinite(x) for x in color);v['image']={'color':color,'material_ref':list(struct.unpack_from('<iq',b,32)),'raycast':bool(b[60]),'sprite_ref':list(struct.unpack_from('<iq',b,88)),'image_type':struct.unpack_from('<i',b,100)[0],'preserve_aspect':bool(b[104]),'fill_center':bool(b[108]),'fill_method':struct.unpack_from('<i',b,112)[0],'fill_amount':struct.unpack_from('<f',b,116)[0],'fill_clockwise':bool(b[120]),'fill_origin':struct.unpack_from('<i',b,124)[0]}
      if script!='Image':
       try:
        path,p=string(b,136);name,p=string(b,p)
        if path.startswith('UI/') or not path:
         v['image'].update(resource_path=path,resource_name=name,file=resolve(path,name));counts['image_resource_records']+=1
       except (ValueError,UnicodeDecodeError,struct.error):pass
      counts['image_fields']+=1
     if script in ('LabelAlias','Text') and len(b)>=148:
      try:
       text,end=string(b,144);size=struct.unpack_from('<i',b,100)[0];alignment=struct.unpack_from('<i',b,120)[0];color=list(struct.unpack_from('<4f',b,44));assert 0<=alignment<=8 and 0<=size<=10000 and all(math.isfinite(x) for x in color)
       aliases=[]
       if script=='LabelAlias':
        for p in range(end,len(b)-3,4):
         try:
          a,q=string(b,p)
          if q==len(b)-4 and a and any(a in l for l in loc.values()):aliases.append(a)
         except (ValueError,UnicodeDecodeError,struct.error):pass
       alias=aliases[0] if len(set(aliases))==1 else None
       v['label']={'text':text,'alias':alias,'translations':{lang:translate(l,alias) for lang,l in loc.items() if alias in l},'font_size':size,'alignment':alignment,'color':color,'font_ref':list(struct.unpack_from('<iq',b,88)),'line_spacing':struct.unpack_from('<f',b,140)[0],'raw_font_data_hex':b[84:144].hex()};counts['label_fields']+=1;counts['localized_labels']+=alias is not None
      except (ValueError,UnicodeDecodeError,struct.error,AssertionError):counts['unparsed_label']+=1
     if script in ('HorizontalLayoutGroup','VerticalLayoutGroup') and len(b)==84:
      l,r,t,bt,align,gap,*flags=struct.unpack_from('<5if6i',b,32);v['layout']={'axis':'x' if script.startswith('Horizontal') else 'y','padding':[l,r,t,bt],'alignment':align,'spacing':gap,'force_expand':flags[:2],'control_size':flags[2:4],'scale':flags[4:6]};counts['layout_groups']+=1
     if script=='LayoutElement' and len(b)==64:
      ignore,*vals,priority=struct.unpack_from('<i6fi',b,32);v['layout_element']={'ignore':bool(ignore),'min':vals[:2],'preferred':vals[2:4],'flexible':vals[4:6],'priority':priority};counts['layout_elements']+=1
     components.append(v)
    node['components']=components;nodes.append(node);counts['nodes']+=1
   out[scene['source'].split('/')[-1]]={'source':scene['source'],'sha256':scene['sha256'],'nodes':nodes}
 counts['files']=len(out)
 return {'schema':1,'reference_canvas':[2730,1536],'counts':dict(counts),'unresolved_resources':[{'path':p,'name':n,'count':c} for (p,n),c in sorted(unresolved.items())],'scripts':dict(scripts),'scenes':out}
if __name__=='__main__':
 d=make();(R/'assets/data/original_ui_catalog.json').write_text(json.dumps(d,ensure_ascii=False,separators=(',',':'))+'\n');print(d['counts']);print('unresolved named resources:',len(d['unresolved_resources']))
