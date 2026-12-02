"""Resolve static source RectTransforms and supported Unity layout groups."""
import json
from pathlib import Path
R=Path(__file__).resolve().parents[1]
D=json.loads((R/'assets/data/original_ui_catalog.json').read_text()); W,H=D['reference_canvas']
def field(n,k):return next((c[k] for c in n['components'] if c.get('enabled',True) and k in c),None)
def plan(key,enable=(),disable=(),buttons=None):
 nodes={n['path_id']:n for n in D['scenes'][key]['nodes']}; out=[]; buttons=buttons or {}
 def active(i):return i not in disable and (i in enable or nodes[i]['active_self'])
 def rect(n,p):
  x,y,w,h=p; a,b=n['anchor_min'],n['anchor_max'];u,v=n['pivot'];dx,dy=n['anchored_position'];sw,sh=n['size_delta'];nw=w*(b[0]-a[0])+sw;nh=h*(b[1]-a[1])+sh
  return [x+w*(a[0]+(b[0]-a[0])*u)+dx-nw*u,y+h*(1-a[1]-(b[1]-a[1])*v)-dy-nh*(1-v),nw,nh]
 def group(n,p,ids):
  g=field(n,'layout'); result={i:rect(nodes[i],p) for i in ids}
  if not g:return result
  ids=[i for i in ids if not (field(nodes[i],'layout_element') or {}).get('ignore')]
  if not ids:return result
  main=int(g['axis']=='y'); pad=g['padding']; dims=p[2:];al=g['alignment']; aligns=[al%3/2,al//3/2];starts=[pad[0],pad[2]];ends=[pad[1],pad[3]]
  for a in range(2):
   avail=dims[a]-starts[a]-ends[a];vals=[]
   for i in ids:
    ch=nodes[i];e=field(ch,'layout_element') or {};sz=ch['size_delta'][a];control=g['control_size'][a];m=max(0,e.get('min',[-1,-1])[a]) if control else sz;pref=max(m,e.get('preferred',[-1,-1])[a],sz if field(ch,'label') and not e else 0) if control else sz;flex=max(0,e.get('flexible',[-1,-1])[a]) if control else 0;flex=max(flex,g['force_expand'][a]);vals.append((m,pref,flex,sz))
   if a==main:
    gap=g['spacing'];totalmin=sum(v[0] for v in vals)+gap*(len(ids)-1);totalpref=sum(v[1] for v in vals)+gap*(len(ids)-1);flex=sum(v[2] for v in vals);t=max(0,min(1,(avail-totalmin)/(totalpref-totalmin))) if totalpref>totalmin else 0;extra=max(0,avail-totalpref);cursor=starts[a]+(extra*aligns[a] if flex==0 else 0)
    for i,(m,pr,f,sz) in zip(ids,vals):
     cell=m+(pr-m)*t+(extra*f/flex if flex else 0);size=cell if g['control_size'][a] else sz;result[i][a]=p[a]+cursor+(cell-size)*aligns[a];result[i][a+2]=size;cursor+=cell+gap
   else:
    for i,(m,pr,f,sz) in zip(ids,vals):
     cell=max(m,avail) if f else max(m,min(pr,avail));size=cell if g['control_size'][a] else sz;result[i][a]=p[a]+starts[a]+(avail-cell)*aligns[a]+(cell-size)*aligns[a];result[i][a+2]=size
  return result
 def walk(i,r):
  n=nodes[i]; sx,sy=n['local_scale'][:2];u,v=n['pivot']; x,y,w,h=r; ar=[x+w*u*(1-abs(sx)),y+h*(1-v)*(1-abs(sy)),w*abs(sx),h*abs(sy)];image=field(n,'image');label=field(n,'label'); rot=n['local_rotation'];f_x=(abs(rot[1])>.999) != (sx<0);f_y=(abs(rot[0])>.999) != (sy<0)
  if ar[2]>0 and ar[3]>0 and (image or label or i in buttons):
   item={'id':i,'rect':[ar[0]/W,ar[1]/H,ar[2]/W,ar[3]/H],'flip_x':f_x,'flip_y':f_y}
   if image and (image.get('file') or (not image.get('resource_path') and image.get('sprite_ref')==[0,0])):item['image']=image
   if label:item['label']=label
   if i in buttons:item['action']=buttons[i]
   out.append(item)
  ids=[ch[1] for ch in n['children'] if ch[0]==0 and ch[1] in nodes and active(ch[1])]
  rs=group(n,ar,ids)
  for ch in ids:walk(ch,rs[ch])
 for i,n in nodes.items():
  if n['parent']==[0,0] and active(i):walk(i,rect(n,[0,0,W,H]))
 return out
P={}
for music in [False,True]:
 for sound in [False,True]:
  m=51 if music else 56;s=55 if sound else 60
  P[f'pause_{int(music)}{int(sound)}']=plan('1fce321945040ab4a90dc0291cd331f9',enable=(m,s),disable=(56 if music else 51,60 if sound else 55),buttons={65:'home',m:'music',s:'sound',66:'resume'})
P['settings']=plan('07851c4b523724daeac4af964d0b84df',disable=(89,),buttons={112:'music',83:'sound',99:'more',102:'home'})
P['story']=plan('64ab7593412b94e329211810c6164001',enable=(69,),disable=(64,),buttons={69:'next'})
(R/'assets/data/original_ui3_plans.json').write_text(json.dumps(P,ensure_ascii=False,separators=(',',':'))+'\n')
for k,v in P.items():print(k,len(v),[(e['id'],e['action'],[round(x,3) for x in e['rect']]) for e in v if 'action' in e])
