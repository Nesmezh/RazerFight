#!/usr/bin/env python3
"""Bake original point animation and XML geometry to Bevy-readable atlases.
Index/edge correspondence is reconstructed, not proven. No generated animation frames.
"""
import math,json,struct,xml.etree.ElementTree as ET
from pathlib import Path
from PIL import Image,ImageDraw
ROOT=Path(__file__).resolve().parents[1]; RAW=ROOT/'source_data'; OUT=ROOT/'assets/fight'; OUT.mkdir(exist_ok=True)
# Named anchor correspondences inferred from lengths, position and bilateral symmetry.
N={'NTop':0,'NHeadF':53,'NHeadS_1':51,'NHeadS_2':52,'NHeel_1':30,'NHeel_2':31,'NToe_1':29,'NToe_2':33,'NToeS_1':32,'NToeS_2':34,'NAnkle_1':14,'NAnkle_2':15,'NKnee_1':12,'NKnee_2':13,'NHip_1':10,'NHip_2':11,'NStomach':28,'NPelvisF':50,'NFingertipsSS_2':65,'NFingertipsS_2':42,'NFingertips_2':40,'Weapon-Node1_1':23,'Weapon-Node2_1':24,'Weapon-Node3_1':25,'Weapon-Node4_1':26}
ED={'EHead':(43,0),'ENeck':(1,43),'EChest':(1,28),'EStomach':(28,18),'EGroin':(10,11),'EPelvisM':(18,50)}
for i in (1,2):
 s=i-1;sh=2+s;el=4+s;wr=6+s;ha=8+s;hi=10+s;kn=12+s;an=14+s;ft=16+s; heel=(30,31)[s]; toe=(29,33)[s];toes=(32,34)[s]
 ED.update({k+'_'+str(i):v for k,v in {'EArm':(sh,el),'EForearm':(el,wr),'EClavicle':(1,sh),'EThigh':(hi,kn),'ECalf':(kn,an),'EHand':(wr,ha),'EHandS':(wr,(35,37)[s]),'EHandC':(ha,(39,40)[s]),'EFingers':(ha,(39,40)[s]),'EFingersS':((35,37)[s],(41,42)[s]),'EFoot':(an,ft),'EFootS':(an,heel),'EHeel':(heel,ft),'EHeep':(heel,ft),'EInstep':(an,toe),'EInstepS':(an,toes),'EToe':(ft,toe),'EToeC':(toe,toes),'EToeS':(ft,toes)}.items()})

def read_clip(path):
 b=path.read_bytes();n=struct.unpack_from('<I',b)[0]; assert 0<n<5000;offset=4;frames=[]
 for _ in range(n):
  flag,count=struct.unpack_from('<BI',b,offset);offset+=5;assert flag in (1,3,5) and 0<count<=256
  v=[struct.unpack_from('<fff',b,offset+12*i) for i in range(count)];offset+=12*count
  assert all(math.isfinite(a) and abs(a)<100000 for p in v for a in p);frames.append(v)
 assert offset==len(b), (path,offset,len(b));return frames

def model(name):return ET.fromstring((RAW/'config/models'/name).read_bytes().decode('cp1251'))
BODY=model('body.xml');HEAD=model('head.xml');WEAPON=model('mdl_weapon_cool_katana.xml')
def solve_nodes(scene,v):
 points={k:v[i] for k,i in N.items() if i<len(v)}
 for _ in range(4):
  for x in scene.find('Nodes'):
   if x.tag in points or x.get('Type')!='MacroNode':continue
   n=int(x.get('NodesCount','4')); keys=[x.get(f'ChildNode{i}') for i in range(1,n+1)]
   if all(k in points for k in keys):
    w=[float(x.get(f'LCC{i}','0')) for i in range(1,n+1)];points[x.tag]=tuple(sum(a*points[k][j] for a,k in zip(w,keys)) for j in range(3))
 return points

def figures(scene,v):
 ns=solve_nodes(scene,v);edges={k:(v[a],v[b]) for k,(a,b) in ED.items() if max(a,b)<len(v)}
 for e in scene.find('Edges'):
  a,b=e.get('End1'),e.get('End2')
  if a in ns and b in ns:edges[e.tag]=(ns[a],ns[b])
 for f in scene.find('Figures'):
  if f.get('Type')=='Triangle':
   names=[f.get('Node'+str(i)) for i in (1,2,3)]
   if all(k in ns for k in names):yield ('triangle',[ns[k] for k in names],None)
  elif f.get('Type')=='Capsule' and f.get('Edge') in edges:
   a,b=edges[f.get('Edge')];m1=float(f.get('Margin1','0'));m2=float(f.get('Margin2','0'));p=tuple(x+(y-x)*m1 for x,y in zip(a,b));q=tuple(y+(x-y)*m2 for x,y in zip(a,b));yield ('capsule',[p,q],(float(f.get('Radius1','0')),float(f.get('Radius2','0'))))

def render(v,weapon):
 # x/y plane, root-centered x, original vertical motion retained. Draw actual XML primitives.
 root=v[18][0]; allf=list(figures(BODY,v))+list(figures(HEAD,v))+(list(figures(WEAPON,v)) if weapon else [])
 # fixed world units, dynamic crop; silhouette colors intentionally monochrome
 scale=1.0; cx=600;cy=1000;im=Image.new('RGBA',(1200,1400));d=ImageDraw.Draw(im); ink=(10,8,10,255)
 def pt(p):return (cx+(p[0]-root)*scale,cy-p[1]*scale)
 for typ,p,r in allf:
  coords=[pt(x) for x in p]
  if typ=='triangle':d.polygon(coords,fill=ink)
  else:
   (ax,ay),(bx,by)=coords;ra,rb=[x*scale for x in r];dx,dy=bx-ax,by-ay;length=math.hypot(dx,dy)
   if length>1e-5:
    nx,ny=-dy/length,dx/length;d.polygon([(ax+nx*ra,ay+ny*ra),(bx+nx*rb,by+ny*rb),(bx-nx*rb,by-ny*rb),(ax-nx*ra,ay-ny*ra)],fill=ink)
   for x,y,z in [(ax,ay,ra),(bx,by,rb)]:d.ellipse((x-z,y-z,x+z,y+z),fill=ink)
 box=im.getbbox();assert box and box[0]>0 and box[1]>0 and box[2]<1200 and box[3]<1400,box
 im=im.crop(box);offset=[((box[0]+box[2])/2-cx)/scale,(cy-(box[1]+box[3])/2)/scale]
 return im,offset,[[p[0]-root,p[1]] for p in v],len(allf)

class Packer:
 def __init__(self):self.pages=[];self.x=self.y=self.row=0;self.page=None
 def add(self,im):
  w,h=im.size;assert w+2<2048 and h+2<2048
  if self.page is None or self.y+h+2>2048:self.page=Image.new('RGBA',(2048,2048));self.pages.append(self.page);self.x=self.y=self.row=0
  if self.x+w+2>2048:self.x=0;self.y+=self.row;self.row=0
  if self.y+h+2>2048:self.page=Image.new('RGBA',(2048,2048));self.pages.append(self.page);self.x=self.y=self.row=0
  rect=[self.x+1,self.y+1,w,h];self.page.paste(im,(rect[0],rect[1]));self.x+=w+2;self.row=max(self.row,h+2);return len(self.pages)-1,rect

def bake():
 for p in OUT.glob('atlas_*.png'):p.unlink()
 pack=Packer();clips={};stat={}
 # sword-equipped variants use same source clip for kicks/rolls/hit, but original weapon geometry follows hand.
 for f in sorted((RAW/'clips').glob('*.bytes')):
  frames=read_clip(f);name=f.stem;variants=[(name,name.startswith('one_handed_sword'))]
  if not name.startswith('one_handed_sword') and name not in ('stance_idle','step_forward','step_back','high_punch','heavy_punch'):variants.append(('armed_'+name,True))
  for clip,armed in variants:
   meta=[]
   for v in frames:
    im,off,pts,n=render(v,armed);logical_size=[im.width,im.height];im=im.resize(((im.width+1)//2,(im.height+1)//2),Image.Resampling.LANCZOS);page,rect=pack.add(im);meta.append({'page':page,'rect':rect,'offset':off,'size':logical_size,'points':pts});stat[clip]=n
   clips[clip]={'fps':30.0,'frames':meta,'source':f.name,'armed':armed}
 for i,p in enumerate(pack.pages):p.save(OUT/f'atlas_{i}.png',optimize=True)
 (OUT/'clips.json').write_text(json.dumps({'pages':len(pack.pages),'clips':clips},separators=(',',':')))
 (ROOT/'analysis/bake_report.json').write_text(json.dumps({'frames':{k:len(v['frames']) for k,v in clips.items()},'geometry_figures':stat,'mapping':N,'edge_mapping':ED,'atlas_pages':len(pack.pages),'fps_assumed':30},indent=2));print('baked',len(clips),'clips',sum(len(x['frames']) for x in clips.values()),'frames',len(pack.pages),'atlas pages')

def arena():
 from egl import decode
 images={}
 for j in (RAW/'textures').glob('*.json'):
  m=json.loads(j.read_text());images[j.stem]=decode(j.with_suffix('.bin').read_bytes(),m['w'],m['h'],m['format'])
 # Original atlas layer_2_1 covers first 768px of low atlas. Full composition approximate, no sprite rect verified.
 bg=images['dojo_bg_low'].resize((1024,512),Image.Resampling.LANCZOS);bg.save(OUT/'dojo_bg.png');front=images['dojo_atlas_layer2_low'].crop((0,0,768,256)).resize((1536,512),Image.Resampling.LANCZOS);front.save(OUT/'dojo_front.png')
 canvas=Image.new('RGBA',(1536,512),(40,20,9,255));canvas.alpha_composite(bg,(256,0));canvas.alpha_composite(front,(0,0));canvas.convert('RGB').save(ROOT/'analysis/dojo_preview.jpg',quality=88)
if __name__=='__main__':bake();arena()
