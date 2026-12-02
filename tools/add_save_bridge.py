"""Insert the small compiled Android bridge before zipalign and signing.
No external DEX is accepted; validate the declared classes and header checksum.
"""
import hashlib, struct, sys, zipfile, zlib
from pathlib import Path
PREFIX='Lcom/razerfight/bridge/SaveBridge'
def check_dex(d):
    assert len(d)>=112 and d[:4]==b'dex\n' and d[7]==0, 'not a DEX file'
    assert struct.unpack_from('<I',d,8)[0]==zlib.adler32(d[12:])&0xffffffff
    assert d[12:32]==hashlib.sha1(d[32:]).digest()
    assert struct.unpack_from('<I',d,32)[0]==len(d)
    u=lambda off:struct.unpack_from('<I',d,off)[0]
    strings_n,strings_off,types_n,types_off=u(56),u(60),u(64),u(68)
    defs_n,defs_off=u(96),u(100)
    assert defs_n>0 and defs_n<64
    def string(i):
        assert i<strings_n
        p=u(strings_off+4*i)
        while d[p]&128:p+=1
        p+=1
        return d[p:d.index(0,p)].decode('ascii')
    classes=[]
    for i in range(defs_n):
        t=u(defs_off+32*i);assert t<types_n
        classes.append(string(u(types_off+4*t)))
    assert PREFIX+';' in classes and all(x==PREFIX+';' or x.startswith(PREFIX+'$') for x in classes),classes
    return classes

def main():
    apk,dex,dest=map(Path,sys.argv[1:]);d=dex.read_bytes();print('Bridge classes:',check_dex(d))
    with zipfile.ZipFile(apk) as src,zipfile.ZipFile(dest,'w',allowZip64=True) as out:
        names=set();assert src.testzip() is None
        for i in src.infolist():
            assert i.filename not in names and not i.filename.endswith('.dex'),i.filename;names.add(i.filename)
            if i.filename.upper().startswith('META-INF/') and i.filename.upper().endswith(('.RSA','.DSA','.EC','.SF','MANIFEST.MF')):continue
            # Stream large entries instead of allocating the entire APK.
            with src.open(i) as a,out.open(i,'w',force_zip64=False) as b:
                import shutil;shutil.copyfileobj(a,b,1024*1024)
        out.writestr('classes.dex',d,compress_type=zipfile.ZIP_DEFLATED)
    with zipfile.ZipFile(dest) as out:assert out.testzip() is None;assert out.read('classes.dex')==d
if __name__=='__main__':main()
