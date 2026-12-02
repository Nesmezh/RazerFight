#!/usr/bin/env python3
"""Bind original fonts from the provided APK; never synthesize or download a font."""
import collections, hashlib, io, json, os, re, struct, sys, zipfile
import xml.etree.ElementTree as ET
from pathlib import Path
from PIL import ImageFont
R=Path(os.environ.get("PROJECT_DIR",".")).resolve()
A=R/"assets"
def read(path):return json.loads((R/path).read_text(encoding="utf-8"))
def write(path,value):(R/path).write_text(json.dumps(value,ensure_ascii=False,indent=2),encoding="utf-8")
def sha(b):return hashlib.sha256(b).hexdigest()
report=read("analysis/font_report.json")
assert len(report)==11
files={}
by_ref={}
for name,v in report.items():
    p=R/v["file"]; b=p.read_bytes()
    assert len(b)==v["bytes"] and sha(b)==v["sha256"],name
    file=p.relative_to(A).as_posix()
    files[name]=file
    by_ref[(v["source"].rsplit("/",1)[-1].lower(),v["path_id"])]=file
    if "duplicate_path_id" in v:by_ref[(v["source"].rsplit("/",1)[-1].lower(),v["duplicate_path_id"])]=file
    ImageFont.truetype(io.BytesIO(b),24)
cfg=R/"source_data/config/localization.xml"
xml=ET.parse(cfg).getroot()
defaults=xml.find("DefaultFonts").attrib
locales={}
for lang in xml.findall("./Languages/Language"):
    attrs={**defaults,**lang.find("Fonts").attrib}
    locales[lang.get("Name")]={"content":files[attrs["ContentFont"]],"title":files[attrs["TitleFont"]],"button":files[attrs["ButtonFont"]],"scale":float(attrs.get("FontSizeScale",1)),"line_spacing":float(attrs.get("LineSpacing",1)),"custom_line_spacing_scale":float(attrs.get("CustomLineSpacingScale",1))}
content=read("assets/data/content.json")
language=content["profile"]["attrs"].get("Language",xml.find("Languages").get("Default"))
assert language in locales,language
# Read serialized-file external tables. Unity v22 object IDs are 64-bit;
# external IDs are one-based indices, not globally interchangeable.
def externals(raw):
    f=io.BytesIO(raw)
    def take(n):
        b=f.read(n)
        if len(b)!=n:raise EOFError("short serialized metadata")
        return b
    def r(fmt):return struct.unpack("<"+fmt,take(struct.calcsize("<"+fmt)))[0]
    def string():
        a=bytearray()
        while True:
            x=take(1)
            if x==b"\0":return a.decode("utf-8",errors="replace")
            a+=x
    def align():f.seek((f.tell()+3)//4*4)
    assert struct.unpack_from(">I",raw,8)[0]==22
    f.seek(48);string();r("i");tree=r("?")
    types=r("i");assert 0<=types<100000
    for _ in range(types):
        cls=r("i");r("?");r("h");take(16 if cls==114 else 0);take(16)
        if tree:
            n=r("i");sz=r("i");assert 0<=n<1000000 and 0<=sz<len(raw);take(n*32+sz)
            n=r("i");assert 0<=n<1000000;take(n*4)
    n=r("i");assert 0<=n<1000000
    for _ in range(n):align();take(24)
    n=r("i");assert 0<=n<100000
    for _ in range(n):r("i");align();r("q")
    n=r("i");assert 0<=n<100000
    result=[]
    for _ in range(n):
        string();take(16);r("i");result.append(string())
    return result
catalog=read("assets/data/original_ui_catalog.json")
bindings={};unresolved=[];external_errors=[];source_counts=collections.Counter()
with zipfile.ZipFile(R/"source_data/original_ui_scene_files.zip") as z:
    for scene,sc in catalog["scenes"].items():
        raw=z.read(sc["source"]);assert sha(raw)==sc["sha256"],sc["source"]
        try:ext=externals(raw)
        except Exception as e:ext=[];external_errors.append({"scene":scene,"error":str(e)})
        for node in sc["nodes"]:
            for c in node["components"]:
                l=c.get("label")
                if not l:continue
                key=scene+":"+str(node["path_id"]);script=c.get("script","")
                fi,pid=l["font_ref"]
                external=sc["source"] if fi==0 else ext[fi-1] if 0<fi<=len(ext) else None
                filename=external.replace("\\","/").rsplit("/",1)[-1].lower() if external else ""
                file=by_ref.get((filename,pid))
                # LabelAlias fonts are selected by the source localization controller,
                # not by a guessed script, font size or alphabet heuristic.
                bindings[key]={"script":script,"file":file,"source":sc["source"],"font_ref":[fi,pid],"external":external,"line_spacing":float(l.get("line_spacing",1)),"font_size":l["font_size"]}
                if script=="LabelAlias":source_counts["localized_labels"]+=1
                elif file:source_counts["exact_raw_text"]+=1
                else:
                    source_counts["unresolved_raw_text"]+=1
                    unresolved.append({"key":key,"node":node["name"],"font_ref":[fi,pid],"external":external,"text":l["text"][:80]})
# Some Unity raw Text objects refer to a font in the APK's built-in resource file.
# Recover it only if the actual serialized Font object and its length-delimited
# SFNT payload can be identified and decoded without ambiguity.
sys.path.insert(0,str(R/"tools"))
from serial import objects
from import_apk import named
apk_dir=Path(os.environ.get("RF_ORIGINAL_APK",""))
apk=apk_dir if apk_dir.is_file() else apk_dir/"SF2_mod.apk"
builtin=[]
if apk.is_file():
    with zipfile.ZipFile(apk) as z:
        for path in ("assets/bin/Data/unity default resources","assets/bin/Data/Resources/unity_builtin_extra"):
            if path not in z.namelist():continue
            raw=z.read(path)
            try:
                for pid,cls,obj in objects(raw):
                    if cls!=128:continue
                    refs=[(k,v) for k,v in bindings.items() if v["file"] is None and v["script"]!="LabelAlias" and v["font_ref"][1]==pid and v["external"] and v["external"].replace("\\","/").rsplit("/",1)[-1].lower()==path.rsplit("/",1)[-1].lower()]
                    if not refs:continue
                    candidates=[]
                    for m in re.finditer(b"\x00\x01\x00\x00|OTTO",obj):
                        off=m.start()
                        if off<4 or off%4:continue
                        n=struct.unpack_from("<I",obj,off-4)[0]
                        if not 1000<=n<=len(obj)-off:continue
                        b=obj[off:off+n]
                        try:
                            count=struct.unpack_from(">H",b,4)[0]
                            if not 0<count<100 or 12+16*count>len(b):continue
                            tags=[]
                            for i in range(count):
                                tag,_,o,size=struct.unpack_from(">4sIII",b,12+i*16)
                                if o+size>len(b):raise ValueError("table bounds")
                                tags.append(tag)
                            if b"cmap" not in tags or not any(t in tags for t in (b"glyf",b"CFF ",b"CFF2")):continue
                            ImageFont.truetype(io.BytesIO(b),24).getmask("Shadow Fight 0123")
                            candidates.append(b)
                        except Exception:continue
                    if len({sha(b) for b in candidates})!=1:continue
                    b=candidates[0];file="fonts/unity_original_"+str(pid)+(".otf" if b.startswith(b"OTTO") else ".ttf")
                    (A/file).write_bytes(b);files[file]=file
                    builtin.append({"source":path,"path_id":pid,"name":named(obj)[0],"file":file,"sha256":sha(b),"bytes":len(b)})
                    for k,v in refs:v["file"]=file
            except Exception as e:external_errors.append({"source":path,"error":str(e)})
unresolved=[u for u in unresolved if bindings[u["key"]]["file"] is None]
write("assets/data/original_font_bindings.json",{"language":language,"locales":locales,"files":sorted(set(files.values())),"bindings":bindings})
write("analysis/original_font_binding_report.json",{"original_font_payloads_verified":len(report),"original_builtin_fonts_recovered":builtin,"localization_source_sha256":sha(cfg.read_bytes()),"language":language,"locales":locales,"total_label_bindings":len(bindings),"localized_labels":source_counts["localized_labels"],"raw_labels_bound":sum(v["script"]!="LabelAlias" and v["file"] is not None for v in bindings.values()),"unresolved_raw_text":unresolved,"external_errors":external_errors,"runtime_limitations":["LabelAlias runtime sizing and Unity line spacing translated to Bevy relative metrics; not pixel verified","Unresolved raw Text and port-only UI labels use the original locale content font, not an external font","Original TMP glyph atlases retained but size-based automatic substitution disabled"]})
print("Original fonts:",len(report),"verified;",len(builtin),"builtin recovered;",len(bindings),"source labels;",len(unresolved),"unresolved raw Text bindings; locale:",language)
def patch(path,old,new):
    p=R/path;s=p.read_text(encoding="utf-8")
    assert s.count(old)==1,(path,old[:150],s.count(old))
    p.write_text(s.replace(old,new,1),encoding="utf-8")
# Resolve every generated map label against its actual prefab/node identity.
p=R/"assets/data/original_map_port.json";d=read("assets/data/original_map_port.json")
for part in d["parts"].values():
    if part.get("label"):
        key=part["source"].rsplit("/",1)[-1]+":"+str(part["path_id"])
        assert key in bindings,key
        part["label"]["font_binding"]=key
write("assets/data/original_map_port.json",d)
p=R/"assets/data/original_ui3_plans.json";d=read("assets/data/original_ui3_plans.json")
for name,rows in d.items():
    scene="1fce321945040ab4a90dc0291cd331f9" if name.startswith("pause_") else {"settings":"07851c4b523724daeac4af964d0b84df","story":"64ab7593412b94e329211810c6164001"}[name]
    for e in rows:
        if e.get("label"):
            key=scene+":"+str(e["id"])
            assert key in bindings,key
            e["label"]["font_binding"]=key
write("assets/data/original_ui3_plans.json",d)
patch("src/original_map.rs",'struct Label{font_size:f32,color:[f32;4],alignment:u8}','struct Label{font_size:f32,color:[f32;4],alignment:u8,font_binding:String}')
patch("src/original_map.rs",'value:String,size:f32,color:[f32;4],alignment:u8){','value:String,size:f32,color:[f32;4],alignment:u8,binding:&str){')
patch("src/original_map.rs",'TextFont{font_size:size*UNIT,..default()},TextColor','TextFont{font_size:size*UNIT,..default()},crate::fonts::SourceFont::new(binding,Some(size*UNIT)),TextColor')
p=R/"src/original_map.rs";s=p.read_text(encoding="utf-8");assert s.count("l.font_size,l.color,l.alignment)")==3;s=s.replace("l.font_size,l.color,l.alignment)","l.font_size,l.color,l.alignment,&l.font_binding)");p.write_text(s,encoding="utf-8")
patch("src/source_ui.rs",'alignment:usize,color:[f32;4]}','alignment:usize,color:[f32;4],font_binding:String}')
patch("src/source_ui.rs",'l.translations.get("eng")','l.translations.get(crate::fonts::language())')
patch("src/source_ui.rs",'TextFont{font:s.load("fonts/AGOpusBold.ttf"),font_size:l.font_size*360./1536.,..default()},TextColor','TextFont{font_size:l.font_size*360./1536.,..default()},crate::fonts::SourceFont::new(l.font_binding.clone(),Some(l.font_size*360./1536.)),TextColor')
# The previous renderer picked TMP faces based on size (not source binding).
# Keep original TMP assets and explicit renderer, but do not guess the font.
p=R/"src/menu_fidelity.rs";s=p.read_text(encoding="utf-8")
pat=r'if value\.chars\(\)\.any\(\|ch\|ch\.is_ascii_alphabetic\(\)\)\{let mobile=size<=13\.;c\.entity\(e\)\.insert\(crate::tmp_text::Label::new\(value,size,color,fallback,if mobile\{"arial"\}else\{"utm"\},mobile\)\);\}'
s,n=re.subn(pat,"",s);assert n==1,("TMP auto-selection",n);p.write_text(s,encoding="utf-8")
# Explicitly bind the combat HUD and VS names to their original source labels.
patch("src/ui.rs",'Opponent,Text::new("RIVAL"),TextFont{font_size:20.,..default()},TextColor','Opponent,Text::new("RIVAL"),TextFont{font_size:20.,..default()},crate::fonts::SourceFont::new("b11ce08164ff9cc48bb528b55f14a4fa:72",None),TextColor')
patch("src/ui.rs",'Timer,Text::new("60"),TextFont{font_size:34.,..default()},TextColor','Timer,Text::new("60"),TextFont{font_size:34.,..default()},crate::fonts::SourceFont::new("b11ce08164ff9cc48bb528b55f14a4fa:75",None),TextColor')
patch("src/prefight.rs",'Part(2+i),Text::new(""),TextFont{font_size:40.,..default()},TextColor','Part(2+i),Text::new(""),TextFont{font_size:40.,..default()},crate::fonts::SourceFont::new(if i==0{"sharedassets0.assets:91"}else{"sharedassets0.assets:84"},None),TextColor')
# Prevent the compiled-in Bevy FiraMono from being used on unbound widgets.
patch("Cargo.toml",'"default_font", ',"")
(R/"src/fonts.rs").write_text("//! Only font payloads recovered from the original APK are loaded.\n//! Locale roles are generated from the original localization.xml.\nuse bevy::prelude::*;\nuse bevy::text::LineHeight;\nuse serde::Deserialize;\nuse std::{collections::BTreeMap,sync::OnceLock};\n#[derive(Deserialize)]struct Locale{content:String,title:String,button:String,scale:f32,line_spacing:f32}\n#[derive(Deserialize)]struct Binding{script:String,file:Option<String>,line_spacing:f32}\n#[derive(Deserialize)]struct Catalog{language:String,locales:BTreeMap<String,Locale>,bindings:BTreeMap<String,Binding>,files:Vec<String>}\nfn catalog()->&'static Catalog{static DB:OnceLock<Catalog>=OnceLock::new();DB.get_or_init(||serde_json::from_str(include_str!(\"../assets/data/original_font_bindings.json\")).expect(\"original font bindings\"))}\npub fn language()->&'static str{&catalog().language}\nfn locale()->&'static Locale{&catalog().locales[language()]}\n#[derive(Resource)]pub struct OriginalFonts{handles:BTreeMap<String,Handle<Font>>}\n#[derive(Component)]pub struct SourceFont{key:String,base_size:Option<f32>}\nimpl SourceFont{pub fn new(key:impl Into<String>,base_size:Option<f32>)->Self{Self{key:key.into(),base_size}}}\npub fn load(mut c:Commands,s:Res<AssetServer>){c.insert_resource(OriginalFonts{handles:catalog().files.iter().map(|p|(p.clone(),s.load(p.clone()))).collect()});}\nfn resolved(key:Option<&str>)->(&'static str,f32,f32){\n let l=locale();\n if let Some(b)=key.and_then(|k|catalog().bindings.get(k)){\n  if b.script==\"LabelAlias\"{return (&l.content,l.scale,l.line_spacing);}\n  if let Some(file)=&b.file{return (file,1.,b.line_spacing);}\n }\n (&l.content,1.,l.line_spacing)\n}\npub fn apply(fonts:Option<Res<OriginalFonts>>,mut q:Query<(&mut TextFont,Option<&SourceFont>)>){\n let Some(f)=fonts else{return};\n for (mut font,src) in &mut q{\n  let (file,scale,line)=resolved(src.map(|s|s.key.as_str()));\n  let handle=&f.handles[file];if font.font!=*handle{font.font=handle.clone();}\n  if let Some(size)=src.and_then(|s|s.base_size){let size=size*scale;if (font.font_size-size).abs()>0.001{font.font_size=size;}}\n  if !matches!(&font.line_height,LineHeight::RelativeToFont(v) if (*v-line).abs()<0.0001){font.line_height=LineHeight::RelativeToFont(line);}\n }\n}\n#[cfg(test)]mod tests{use super::*;\n #[test]fn source_locales_and_font_paths(){let c=catalog();assert_eq!(c.locales[\"rus\"].content,\"fonts/AGOpusBold.ttf\");assert_eq!(c.locales[\"eng\"].content,\"fonts/majallab.ttf\");assert_eq!(c.locales[\"rus\"].title,c.locales[\"rus\"].button);assert_eq!(c.locales[\"eng\"].title,c.locales[\"eng\"].button);assert!((c.locales[\"rus\"].scale-0.69).abs()<0.0001);assert!((c.locales[\"rus\"].line_spacing-1.15).abs()<0.0001);for l in c.locales.values(){for f in [&l.content,&l.title,&l.button]{assert!(c.files.contains(f));}}for b in c.bindings.values(){if let Some(f)=&b.file{assert!(c.files.contains(f));}}}\n #[test]fn mapped_source_labels(){for key in [\"614278cdf9004411fba78d5f194dfa73:323\",\"614278cdf9004411fba78d5f194dfa73:430\",\"ce025dc403a264824958785cdd7f8955:231\",\"502c9c4c4dbda4df2aba00ae9cae86b8:7\",\"sharedassets0.assets:91\",\"b11ce08164ff9cc48bb528b55f14a4fa:75\"]{assert!(catalog().bindings.contains_key(key),\"{key}\");let (f,_,_)=resolved(Some(key));assert!(catalog().files.iter().any(|v|v==f));}}\n}\n",encoding="utf-8")
print("Source-only font binding installed: map, settings, pause, story, VS, combat and general text")
