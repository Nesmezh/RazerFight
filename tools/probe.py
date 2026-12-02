import struct as s,zipfile,io,lz4.block as lz, lzma
def unpack(b):
 f=io.BytesIO(b)
 def c():
  a=bytearray()
  while (x:=f.read(1))!=b'\0':
   if not x: raise EOFError
   a+=x
  return bytes(a)
 def u(fmt):return s.unpack('>'+fmt,f.read(s.calcsize('>'+fmt)))[0]
 def dec(b,n,m):
  if m==0:out=b
  elif m in (2,3):out=lz.decompress(b,uncompressed_size=n)
  elif m==1:
   # UnityFS LZMA blocks store the five-byte LZMA1 properties, not the 8-byte .lzma size field.
   prop=lzma._decode_filter_properties(lzma.FILTER_LZMA1,b[:5]);out=lzma.LZMADecompressor(format=lzma.FORMAT_RAW,filters=[prop]).decompress(b[5:],max_length=n)
  else:raise ValueError(f'Unsupported compression {m}')
  if len(out)!=n:raise ValueError(f'Block size {len(out)} != {n}')
  return out
 sig=c(); ver=u('I'); v=c(); rev=c(); size=u('Q'); ci=u('I'); ui=u('I'); flags=u('I'); f.seek((f.tell()+15)//16*16 if ver>=7 else f.tell()); pos=f.tell()
 if flags&128:f.seek(len(b)-ci)
 info=io.BytesIO(dec(f.read(ci),ui,flags&63));
 if flags&128:f.seek(pos)
 if flags&512:f.seek((f.tell()+15)//16*16)
 p=f; f=info; f.read(16); blocks=[(u('I'),u('I'),u('H')) for _ in range(u('I'))]; entries=[(u('Q'),u('Q'),u('I'),c()) for _ in range(u('I'))]; f=p
 raw=b''.join(dec(f.read(cs),us,fl&63) for us,cs,fl in blocks)
 return [(name,raw[o:o+n]) for o,n,fl,name in entries]
