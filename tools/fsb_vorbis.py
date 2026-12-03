import ctypes as C,struct,zlib,math,io,os,json
from pathlib import Path
v=C.CDLL('libvorbis.so.0');o=C.CDLL('libogg.so.0')
class VI(C.Structure):_fields_=[('version',C.c_int),('channels',C.c_int),('rate',C.c_long),('upper',C.c_long),('nominal',C.c_long),('lower',C.c_long),('window',C.c_long),('setup',C.c_void_p)]
class VC(C.Structure):_fields_=[('comments',C.c_void_p),('lengths',C.c_void_p),('count',C.c_int),('vendor',C.c_void_p)]
class OP(C.Structure):_fields_=[('packet',C.c_char_p),('bytes',C.c_long),('bos',C.c_long),('eos',C.c_long),('granule',C.c_int64),('number',C.c_int64)]
class PG(C.Structure):_fields_=[('header',C.c_void_p),('header_len',C.c_long),('body',C.c_void_p),('body_len',C.c_long)]
v.vorbis_info_init.argtypes=[C.POINTER(VI)];v.vorbis_info_clear.argtypes=[C.POINTER(VI)];v.vorbis_comment_init.argtypes=[C.POINTER(VC)];v.vorbis_comment_clear.argtypes=[C.POINTER(VC)];v.vorbis_synthesis_headerin.argtypes=[C.POINTER(VI),C.POINTER(VC),C.POINTER(OP)];v.vorbis_packet_blocksize.argtypes=[C.POINTER(VI),C.POINTER(OP)];v.vorbis_packet_blocksize.restype=C.c_long;o.ogg_page_checksum_set.argtypes=[C.POINTER(PG)]
def setup_headers(b):
 rel={a:c for a,info,c in struct.iter_unpack('<QQq',b[0x51d0:0x51d0+0xb0c58]) if info==1027};out={}
 for p in range(0x11253e0,0x1127000,32):
  ptr=rel.get(p+0x8000,0);base=rel.get(p+16+0x8000,0);n,crc=struct.unpack_from('<II',b,p+8);x,y=struct.unpack_from('<II',b,p+24)
  if not ptr or not 1000<n<10000:continue
  if b[ptr:ptr+7]==b'\x05vorbis':d=b[ptr:ptr+n]
  elif base and b[base:base+7]==b'\x05vorbis' and 0<x<n and 0<y<n-x:d=b[base:base+x]+b[ptr:ptr+y]+b[base+x+y:base+n]
  else:continue
  if zlib.crc32(d)==crc:out[crc]=d
 return out
SETUPS={}
def headers(raw,meta):
 p=68;end=60+struct.unpack_from('<I',raw,12)[0];crc=None
 if struct.unpack_from('<Q',raw,60)[0]&1:
  while p+4<=end:
   x=struct.unpack_from('<I',raw,p)[0];n=(x>>1)&0xffffff;t=x>>25;p+=4
   if t==11:crc=struct.unpack_from('<I',raw,p)[0]
   p+=n
   if not x&1:break
 assert crc in SETUPS,hex(crc or 0)
 return SETUPS[crc],crc
COMMENT=b'\x03vorbis'+struct.pack('<I',9)+b'Razerport'+struct.pack('<I',0)+b'\x01'
def ident(meta,small,big):return b'\x01vorbis'+struct.pack('<IBIiiiBB',0,meta['channels'],meta['rate'],0,0,0,(big<<4)|small,1)
def packet(data,i):return OP(data,len(data),i==0,0,0,i)
def packet_data(raw,meta):
 p=meta['data_offset'];end=p+meta['data_size'];packets=[]
 while p+2<=end:
  n=struct.unpack_from('<H',raw,p)[0];p+=2
  if not n:break
  assert p+n<=end,(p,n,end)
  packets.append(raw[p:p+n]);p+=n
 assert packets and not any(raw[p:end]),(p,end)
 return packets
def sizes(hs,packets):
 vi=VI();vc=VC();v.vorbis_info_init(C.byref(vi));v.vorbis_comment_init(C.byref(vc));out=[]
 try:
  for i,h in enumerate(hs):
   p=packet(h,i);assert v.vorbis_synthesis_headerin(C.byref(vi),C.byref(vc),C.byref(p))==0
  for i,data in enumerate(packets):
   p=packet(data,i+3);n=v.vorbis_packet_blocksize(C.byref(vi),C.byref(p));assert n>0;out.append(n)
 finally:v.vorbis_comment_clear(C.byref(vc));v.vorbis_info_clear(C.byref(vi))
 return out
def determine(raw,m):
 setup,crc=headers(raw,m);ps=packet_data(raw,m);ss=sizes([ident(m,8,11),COMMENT,setup],ps);a=sum((x==256)+(y==256) for x,y in zip(ss,ss[1:]));b=2*(len(ss)-1)-a
 choices=[]
 for s in range(6,12):
  for l in range(s+1,14):
   total=(a*(1<<s)+b*(1<<l))//4
   # final granule may trim last packet, initial codec priming not included in total.
   diff=total-m['samples']; last=((1<<s) if ss[-1]==256 else (1<<l));prev=((1<<s) if len(ss)<2 or ss[-2]==256 else (1<<l))
   if 0<=diff<=(last+prev)//4+1024:choices.append((abs(diff),s,l,total))
 return crc,setup,ps,ss,sorted(choices)
def ogg_page(packets,gran,seq,flag,serial=0x52465a52):
 lacing=[]
 for p in packets:lacing.extend([255]*(len(p)//255)+[len(p)%255])
 assert len(lacing)<=255
 body=b''.join(packets);h=bytearray(struct.pack('<4sBBqIIIB',b'OggS',0,flag,gran,serial,seq,0,len(lacing))+bytes(lacing));buf=(C.c_char*len(h)).from_buffer(h);b=C.create_string_buffer(body);page=PG(C.addressof(buf),len(h),C.addressof(b),len(body));o.ogg_page_checksum_set(C.byref(page));return h+body
def rebuild(raw,m,out):
 crc,setup,ps,ss,opts=determine(raw,m)
 if not opts:raise ValueError(('no block sizes',hex(crc),m['samples'],len(ps)))
 _,s,l,total=opts[0]
 # full scan uses typical block sizes when ambiguous
 if any(x[1:3]==(8,11) for x in opts):s,l=8,11
 sb=[(1<<s) if x==256 else (1<<l) for x in ss];gs=[0]
 for a,b in zip(sb,sb[1:]):gs.append(gs[-1]+(a+b)//4)
 # granules need not decrease on last page
 assert gs[-1]>=m['samples']-1024,(gs[-1],m['samples'])
 with open(out,'wb') as f:
  f.write(ogg_page([ident(m,s,l)],0,0,2));f.write(ogg_page([COMMENT,setup],0,1,0));seq=2;start=0;group=[];count=0
  for i,p in enumerate(ps):
   n=len(p)//255+1
   if count+n>255 or len(group)>=32:
    f.write(ogg_page(group,min(gs[i-1],m['samples']),seq,0));seq+=1;group=[];count=0
   group.append(p);count+=n
  f.write(ogg_page(group,m['samples'],seq,4))
 return s,l,gs[-1]-m['samples'],hex(crc)
