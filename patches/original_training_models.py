"""Verified original dojo model extraction shared by audit and Rust overlay."""
import collections, hashlib, struct
import xml.etree.ElementTree as ET
import UnityPy
from dojo_model_decode import parameters, decode

def sha(raw): return hashlib.sha256(raw).hexdigest()

MODELS = {
    "mdl_skeleton_punching_bag": ("1cd6877acdddd2547848afbecbe68350","20ba7c20a952212c82b1b48b8fd06b5fcc3fe3bc2d6b6b2416cc2f7e6542667d"),
    "mdl_punch_bag_anniversity_skelet": ("4a3865d000f34ec4e854908fbf134f77","868348311223e46aad1b696652492f87543d6985dee1cc058a8ec4adf8cfcb32"),
    "mdl_punching_bag": ("c0bd058065b659b4f930c0a1f4f06a96","75e3ff726145b9b7ef7a10e1488e3fe49a8cb537271b63076ee0845c6d4a1049"),
    "mdl_punch_bag_anniversity": ("e64443703b9428842b79b0a32d21e992","068837dc72918c68c1b9a31c78eb72412c98c06eada19328273264c73e10889e"),
}
def text_asset(raw):
    n, = struct.unpack_from("<I",raw)
    if not 0<n<10000: raise ValueError("invalid TextAsset name")
    p=(4+n+3)&~3
    l,=struct.unpack_from("<I",raw,p)
    if p+4+l>len(raw): raise ValueError("truncated TextAsset")
    return raw[4:4+n].decode(),raw[p+4:p+4+l]

def models(z, metadata, out):
    result=[]
    for name,(entry,digest) in MODELS.items():
        path="assets/bin/Data/"+entry
        raw=z.read(path)
        matches=[o for o in UnityPy.load(raw).objects if o.type.name=="TextAsset" and o.path_id==1]
        if len(matches)!=1: raise ValueError("Unexpected TextAsset identity: "+path)
        actual,payload=text_asset(matches[0].get_raw_data())
        if actual!=name: raise ValueError("Unexpected model name: "+actual)
        xml=decode(payload,parameters(metadata))
        if sha(xml)!=digest: raise ValueError("Model hash changed: "+name)
        (out/(name+".xml")).write_bytes(xml)
        root=ET.fromstring(xml)
        sections={el.tag:collections.Counter(child.get("Type",child.tag) for child in el) for el in root}
        fixed=[{"name":n.tag,"attributes":dict(n.attrib)} for n in root.findall("./Nodes/*") if n.get("Fixed")=="1"]
        result.append({"name":name,"entry":path,"path_id":1,"asset_sha256":sha(raw),"encoded_sha256":sha(payload),"xml_sha256":sha(xml),"sections":sections,"fixed_nodes":fixed})
    return result

