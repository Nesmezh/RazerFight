import struct as s,io,glob

def objects(b):
 f=io.BytesIO(b)
 def r(fmt):return s.unpack('<'+fmt,f.read(s.calcsize('<'+fmt)))[0]
 def c():
  a=bytearray()
  while (x:=f.read(1))!=b'\0':
   if not x:raise EOFError
   a+=x
  return a.decode(errors='replace')
 def align():f.seek((f.tell()+3)//4*4)
 ver=s.unpack_from('>I',b,8)[0]; assert ver==22; off=s.unpack_from('>Q',b,32)[0]; f.seek(48); unity=c(); platform=r('i'); tree=r('?'); types=[]
 for _ in range(r('i')):
  cls=r('i'); stripped=r('?'); script=r('h'); f.read(16 if cls==114 else 0); f.read(16)
  if tree:
   nodes=r('i'); strings=r('i'); f.read(nodes*32+strings); deps=r('i'); f.read(4*deps)
  types.append(cls)
 count=r('i'); # header
 for _ in range(count):
  align(); path=r('q'); start=r('q'); size=r('I'); typ=r('i'); yield path,types[typ],b[off+start:off+start+size]
