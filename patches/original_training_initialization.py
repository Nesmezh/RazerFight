"""Exact source native candidate windows for cloth mass and Disciple setup.

Literal references and direct call edges are evidence, not proof of dispatch.
"""
import bisect,collections,struct,re
import numpy as np

LITERALS={"Disciple","ShowDojoDisciple","Punchbag","MenuButtons.btn_disciple","MenuButtons.btn_punching_bag","/dojo_buttons"}
ROOTS={0x30349a0:"XML float reader",0x3321304:"effective mass reader",0x3320af0:"node initializer",
0x31fe218:"node cloth parser slice",0x3549d0c:"cloth parser slice B",
0x33c289c:"participant preparation",0x33c1af0:"participant source candidate",
0x33c1dc0:"participant list candidate",0x33c1524:"participant selection candidate",0x329bcc8:"participant setup candidate",
0x1d0f680:"random state setter candidate",0x1d1068c:"random state getter candidate"}
def trace_initialization(n,methods):
    index=collections.defaultdict(list)
    for a,c,s in methods:index[a].append({"class":c,"signature":s})
    starts=sorted(index)
    def owner(pc):
        i=bisect.bisect_right(starts,pc)-1
        if i<0 or i+1==len(starts) or pc-starts[i]>=32768:return None
        return starts[i]
    def region(a,label):
        i=bisect.bisect_right(starts,a)
        if i==len(starts):return None
        size=min(8192,starts[i]-a);size-=size%4
        if size<4:return None
        try:r=n.region(a,label,size)
        except ValueError:return None
        r["metadata"]=index.get(a,[])
        for call in r["calls"]:call["metadata"]=index.get(int(call["target"],16),[])
        return r
    # Match the exact metadata string token and pointer slot, then resolve
    # executable ADRP/LDR references without scanning every method in Python.
    literals={}
    for i in range(n.sections[0][1]//8):
        try:v=n.literal(i)
        except (ValueError,UnicodeError,struct.error):continue
        if v in LITERALS:literals[0xa0000001|(i<<1)]=v
    objects={}
    for off,va,fs,flags in n.segments:
        if flags&1:continue
        delta=(-va)%8
        words=np.frombuffer(n.elf,dtype="<u8",count=(fs-delta)//8,offset=off+delta)
        for j in np.flatnonzero(np.isin(words,list(literals))):
            objects[va+delta+int(j)*8]=literals[int(words[j])]
    slots={}
    for off,va,fs,flags in n.segments:
        if flags&1:continue
        delta=(-va)%8
        words=np.frombuffer(n.elf,dtype="<u8",count=(fs-delta)//8,offset=off+delta)
        for j in np.flatnonzero(np.isin(words,list(objects))):
            slots[va+delta+int(j)*8]=objects[int(words[j])]
    refs=[]
    for off,va,fs,flags in n.segments:
        if not flags&1:continue
        words=np.frombuffer(n.elf,dtype="<u4",count=fs//4,offset=off)
        for begin in range(0,len(words)-1,1024*1024):
            chunk=words[begin:min(len(words),begin+1024*1024+1)]
            a,b=chunk[:-1],chunk[1:]
            ii=np.flatnonzero(((a&0x9f000000)==0x90000000)&((b&0xffc00000)==0xf9400000)&((a&31)==((b>>5)&31)))
            av,bv=a[ii],b[ii]
            pc=va+(begin+ii.astype(np.int64))*4
            imm=(((av>>5)&0x7ffff)<<2|((av>>29)&3)).astype(np.int64)
            imm=np.where(imm>=0x100000,imm-0x200000,imm)
            addr=(pc&~0xfff)+(imm<<12)+(((bv>>10)&0xfff).astype(np.int64)*8)
            for k in np.flatnonzero(np.isin(addr,list(slots))):
                p=int(pc[k]);o=owner(p)
                refs.append({"pc":hex(p),"literal":slots[int(addr[k])],"owner":hex(o) if o else None,"metadata":index.get(o,[])})
    roots=dict(ROOTS)
    for row in refs:
        if row["owner"]:roots.setdefault(int(row["owner"],16),"exact dojo literal reference")
    # Inspect the source node class and XML parser class for writes to
    # the configured/effective ObscuredFloat fields (+0x58..0x7c).
    mass_candidates=[]
    for a,items in index.items():
        if not any(x["class"] in {"ILLIPBFOIJK","KMGJMADMHKN","BDAEMGMNBPE","MKOAKJBABIJ"} for x in items):continue
        r=region(a,"mass candidate")
        if not r:continue
        writes=[line for line in r["assembly"] if re.search(r": st(?:r|ur|p)\w* .*#0x(?:58|5c|60|64|68|6c|70|74|78|7c)\]",line)]
        lit=[x for x in r["literals"] if x["literal"] in {"Mass","Attenuation","Cloth","MC","LCC","Fixed"}]
        if writes or lit:
            mass_candidates.append({"address":hex(a),"metadata":items,"writes":writes,"literals":lit})
            if lit or any(x["class"]=="ILLIPBFOIJK" for x in items):roots.setdefault(a,"node mass write or parser")
    regions=[r for a,label in sorted(roots.items()) if (r:=region(a,label)) is not None]
    return {"literal_references":refs,"mass_candidates":mass_candidates,"regions":regions,
      "limitations":["Adjacent metadata bounds and direct references are candidates only; runtime mass aggregation and weapon dispatch not assumed."]}
