#!/usr/bin/env python3
"""Recover original TMP alpha atlases, glyph/character tables and material properties from the user APK."""
import collections,hashlib,json,math,struct,sys,zipfile
from pathlib import Path
from PIL import Image
from probe import unpack
from serial import objects
from import_apk import named
R=Path(__file__).resolve().parents[1]
SRC='assets/sfml_data/gamedata/bundles/ADDITIONAL/FONT'
SHA=lambda b:hashlib.sha256(b).hexdigest()
U=lambda b,o:struct.unpack_from('<I',b,o)[0]
F=lambda b,o:struct.unpack_from('<f',b,o)[0]
NAMES={'Arial Regular_TMP':'arial','UTM Americana EB Bold_TMP':'utm','Times New Roman Regular_TMP':'times','NotoSans-Regular_TMP':'noto','BeVietnamPro-Bold_TMP':'vietnam'}

def extract(apk):
 with zipfile.ZipFile(apk) as z: files=dict(unpack(z.read(SRC)))
 cab,raw=next((k,v) for k,v in files.items() if not k.endswith((b'.resS',b'.resource')))
 stream=files[cab+b'.resS']; objs=list(objects(raw)); mats={named(b)[0]:(p,b) for p,c,b in objs if c==21}; atlases={named(b)[0]:(p,b) for p,c,b in objs if c==28}; faces={}
 dest=R/'assets/ui/tmp';dest.mkdir(parents=True,exist_ok=True)
 for pid,cls,b in objs:
  if cls!=114:continue
  name=b[32:32+U(b,28)].decode();key=NAMES[name]
  options=[]
  for o in range(148,300,4):
   count=U(b,o);end=o+4+52*count
   if 100<count<500 and end+4+count*16<len(b) and U(b,end)==count:options.append((o,count,end))
  assert len(options)==1; o,count,end=options[0]
  point=U(b,o-72);scale=F(b,o-68);line=F(b,o-60);ascent=F(b,o-56);baseline=F(b,o-44);descent=F(b,o-40)
  assert 10<point<100 and scale==1 and line>0 and ascent>baseline>descent
  ap,ab=atlases[name+' Atlas'];_,a=named(ab);_,_,w,h,size,_,fmt,_=struct.unpack_from('<8I',ab,a)
  offset,length=struct.unpack_from('<QI',ab,a+96);assert fmt==1 and size==length==w*h and offset+length<=len(stream)
  alpha=stream[offset:offset+length];img=Image.frombytes('L',(w,h),alpha).transpose(Image.Transpose.FLIP_TOP_BOTTOM)
  rgba=Image.new('RGBA',(w,h),'white');rgba.putalpha(img);path=dest/(key+'.png');rgba.save(path,optimize=True)
  mp,mb=mats[name+' Material'];assert struct.unpack_from('<iq',mb,named(mb)[1])==(0,683148379888368288)
  def prop(k,n=1):
   kb=k.encode();tag=struct.pack('<I',len(kb))+kb; assert mb.count(tag)==1
   pos=(mb.index(tag)+len(tag)+3)//4*4;v=list(struct.unpack_from('<'+'f'*n,mb,pos));assert all(map(math.isfinite,v));return v[0] if n==1 else v
  m={k:prop(k) for k in ['_GradientScale','_WeightNormal','_WeightBold','_FaceDilate','_ScaleRatioA','_OutlineWidth','_OutlineSoftness','_Sharpness']};m.update({k:prop(k,4) for k in ['_FaceColor','_OutlineColor']})
  # Material actually points to the exact atlas identified by its name.
  tag=b'\x08\x00\x00\x00_MainTex';pos=mb.index(tag)+len(tag);assert struct.unpack_from('<iq',mb,pos)==(0,ap)
  glyphs={}
  for i in range(count):
   idx,gw,gh,bx,by,advance,x,y,rw,rh,gs,atlas,klass=struct.unpack_from('<I5f4ifii',b,o+4+i*52)
   assert idx not in glyphs and atlas==0 and gs==1 and min(x,y,rw,rh)>=0 and x+rw<=w and y+rh<=h and advance>=0
   glyphs[idx]={'metrics':[gw,gh,bx,by,advance],'rect':[x,h-y-rh,rw,rh]}
  chars={}
  for i in range(count):
   kind,cp,gid,cs=struct.unpack_from('<IIIf',b,end+4+i*16);assert kind==1 and gid in glyphs and cs==1 and str(cp) not in chars
   chars[str(cp)]=glyphs[gid]
  assert all(str(ord(ch)) in chars for ch in 'ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789 ')
  faces[key]={'file':str(path.relative_to(R/'assets')),'size':[w,h],'point_size':point,'line_height':line,'ascent':ascent,'descent':descent,'baseline':baseline,'padding':int(m['_GradientScale']-1),'material':m,'chars':chars,'source':{'font_path_id':pid,'font_sha256':SHA(b),'material_path_id':mp,'material_sha256':SHA(mb),'texture_path_id':ap,'texture_sha256':SHA(ab),'stream_offset':offset,'alpha_sha256':SHA(alpha),'png_sha256':SHA(path.read_bytes()),'glyph_table_offset':o,'character_table_offset':end}}
 assert set(faces)==set(NAMES.values())
 data={'bundle':SRC,'cab':cab.decode(),'faces':faces}
 (R/'assets/data/tmp_preview22.json').write_text(json.dumps(data,ensure_ascii=False,separators=(',',':'))+'\n')
 print('TMP:',len(faces),'original atlases;',sum(len(f['chars']) for f in faces.values()),'character records')
if __name__=='__main__':extract(sys.argv[1])
