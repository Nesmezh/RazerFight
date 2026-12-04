"""Convert verified model XML into lossless, immutable Rust physics/geometry records."""
import json, math
import xml.etree.ElementTree as ET
from original_training_models import MODELS, sha

def rs(s):
    return json.dumps(s,ensure_ascii=False)

def attrs(row):
    return "&["+",".join("("+rs(k)+","+rs(v)+")" for k,v in row.attrib.items())+"]"

def rows(section):
    return "&[\n"+",\n".join("    SourceElement { name:"+rs(e.tag)+", attributes:"+attrs(e)+" }" for e in section)+"\n]"

def generate(dest):
    output=[]
    variants=[]
    for name,(_,digest) in MODELS.items():
        raw=(dest/(name+".xml")).read_bytes()
        if sha(raw)!=digest: raise ValueError("unverified source XML: "+name)
        root=ET.fromstring(raw)
        sections=[]
        for tag in ("Nodes","Edges","Figures"):
            section=root.find(tag)
            elements=list(section) if section is not None else []
            sections.append(tag.lower()+":"+rows(elements))
        variants.append("    SourceModel { name:"+rs(name)+", sha256:"+rs(digest)+", "+", ".join(sections)+" }")
    output.append("pub static SOURCE_MODELS: &[SourceModel] = &[\n"+",\n".join(variants)+"\n];\n")
    return "".join(output)
