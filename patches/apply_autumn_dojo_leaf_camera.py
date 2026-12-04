#!/usr/bin/env python3
"""Share original leaf controller data with Home; bind source camera limits.
The native camera framing equation and Unity particle RNG are not decoded."""
import hashlib
import json
import math
import os
import zipfile
import bisect
import re
import shutil
import subprocess
import tempfile
import urllib.request
from pathlib import Path
import xml.etree.ElementTree as ET
R=Path.cwd()
D=R/"assets/data"
def load(p):return json.loads(p.read_text(encoding="utf-8"))
def save(p,v):p.write_text(json.dumps(v,ensure_ascii=False,indent=2),encoding="utf-8")
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def replace(s,a,b):
    if s.count(a)!=1:raise RuntimeError(f"Expected one anchor, found {s.count(a)}: {a[:160]}")
    return s.replace(a,b,1)
def patch(path,a,b):
    p=R/path;p.write_text(replace(p.read_text(encoding="utf-8"),a,b),encoding="utf-8")

xml=R/"source_data/config/locations/autumn/autumn_params.xml"
source=ET.parse(xml).getroot()
camera_xml=R/"source_data/config/internalSettings.xml"
camera=ET.parse(camera_xml).getroot().find("Camera/CameraSettings").attrib
assert camera["CameraNode"]=="COM" and camera["BindingNode"]=="NPivot"
assert all(float(camera[k])>0 for k in ("MaxWidth","BindingLength","MaxWidthDelta"))
cinematic=load(D/"cinematic.json")
assert cinematic["camera"]==dict(camera)
manifest=load(D/"autumn_dojo_ui.json")
arena=load(D/"live_arenas_autumn_full.json")["autumn"]
profiles=[load(D/f"particles_preview{v}.json") for v in (28,29,30)]
leaves=[]
layer_ids=[]
layer_indices=[]
for li,l in enumerate(source.findall("Layer")):
    for ei,e in enumerate(l):
        if e.tag in ("Image","SimpleEffect"):
            layer_ids.append(li)
            layer_indices.append(ei)
        if e.tag not in ("NewParticleEffect","ParticleEffect"):continue
        name=e.get("ClassName")
        p,m,g=(v[name] for v in profiles)
        assert m["rotation_enabled"] and g["force_enabled"]
        row=next(o for o in arena["objects"] if (o["layer"],o["index"])==(li,ei))
        assert row["name"]==name and row["source_attrs"]==dict(e.attrib)
        assert row["factor"]==float(l.get("Factor"))
        file=R/"assets"/p["file"]
        assert file.is_file()
        count=max(1,min(p["max_particles"],math.ceil(p["rate"]*p["life"][1])))
        leaves.append({"name":name,"layer":li,"index":ei,"file":p["file"],
            "count":count,"sha256":sha(file),"source_xml":dict(e.attrib),"factor":row["factor"],
            "rate":p["rate"],"life":p["life"],"size":p["size"]})
assert {l["name"] for l in leaves}=={"leafs_red","leafs_orange","leafs_red_small","leafs_orange_small"}
assert len(layer_ids)==len(manifest["layers"])
for layer,li,ei in zip(manifest["layers"],layer_ids,layer_indices):
    layer["source_layer"]=li
    layer["source_index"]=ei
    original=source.findall("Layer")[li][ei]
    assert layer["source_xml"]==dict(original.attrib)
    assert layer["name"]==original.get("ClassName")
front_layers={l["source_layer"] for l in manifest["layers"] if l["front"]}
assert all(e["layer"] not in front_layers for e in leaves)
viewer=manifest["viewer"]
center=(float(viewer["PlayerPositionX"])+float(viewer["EnemyPositionX"]))/2
assert center==manifest["world"][0]/2
manifest["leaves"]=leaves
manifest["camera"]={"max_width":float(camera["MaxWidth"]),
    "binding_length":float(camera["BindingLength"]),"max_width_delta":float(camera["MaxWidthDelta"]),
    "center_x":center}
save(D/"autumn_dojo_ui.json",manifest)

# Expose the existing recovered source particle sampler, not its procedural
# fallback. If any controller binding is absent, do not draw a fake particle.
p=R/"src/live_arenas.rs";s=p.read_text(encoding="utf-8")
s+=r'''
/// Home and the autumn practice arena sample identical original controllers.
pub(crate) fn autumn_leaf_sample(db:&LiveArenas,layer:usize,index:usize,slot:usize,count:usize,seconds:f32)->Option<(Vec2,Vec2,f32,Color)>{
 let arena=db.get("autumn")?;
 let o=arena.objects.iter().find(|o|o.layer==layer&&o.index==index)?;
 if !matches!(o.name.as_str(),"leafs_red"|"leafs_orange"|"leafs_red_small"|"leafs_orange_small"){return None;}
 let p=o.controller.as_ref()?;
 if p.motion.is_none()||p.spatial.is_none()||count!=o.particle_count()||slot>=count{return None;}
 let mut sprite=Sprite::default();
 let mut transform=Transform::default();
 if !source_particle(o,p,slot,count,seconds,0.,0.,0.,&mut sprite,&mut transform){return None;}
 let size=sprite.custom_size?;
 let (_,_,angle)=transform.rotation.to_euler(EulerRot::XYZ);
 Some((transform.translation.truncate(),size,angle,sprite.color))
}
#[cfg(test)]
mod autumn_menu_leaf_tests{
 use super::*;
 #[test]fn all_four_source_leaf_controllers_sample_without_fallback(){
  let db=LiveArenas::load();
  let a=db.get("autumn").unwrap();
  for (layer,index,name) in [(0,1,"leafs_red_small"),(0,2,"leafs_orange_small"),(1,1,"leafs_red"),(1,2,"leafs_orange")]{
   let o=a.objects.iter().find(|o|o.layer==layer&&o.index==index).unwrap();
   assert_eq!(o.name,name);let count=o.particle_count();
   assert_eq!(count,15);
   let mut seen=false;
   for i in 0..count{if let Some((pos,size,angle,_))=autumn_leaf_sample(&db,layer,index,i,count,1.){
    assert!(pos.is_finite()&&size.is_finite()&&size.min_element()>0.&&angle.is_finite());seen=true;
   }}
   assert!(seen,name);
  }
 }
}
'''
# assert! expects a literal format string.
s=s.replace("assert!(seen,name);",'assert!(seen,"{name}");')
p.write_text(s,encoding="utf-8")

p=R/"src/original_dojo.rs";s=p.read_text(encoding="utf-8")
s=replace(s,"struct Layer{file:Option<String>,","struct Layer{#[serde(default)]source_layer:usize,#[serde(default)]source_index:usize,file:Option<String>,")
s=replace(s,'#[derive(Deserialize)]struct Dojo{world:[f32;2],floor:f32,player_x:f32,viewer:Viewer,layers:Vec<Layer>,#[serde(default="shop_color")]color:[f32;3]}',
'''#[derive(Deserialize)]struct Leaf{layer:usize,index:usize,file:String,count:usize}
#[derive(Deserialize)]struct CameraBinding{max_width:f32,binding_length:f32,max_width_delta:f32,center_x:f32}
#[derive(Deserialize)]struct Dojo{world:[f32;2],floor:f32,player_x:f32,viewer:Viewer,layers:Vec<Layer>,#[serde(default="shop_color")]color:[f32;3],#[serde(default)]leaves:Vec<Leaf>,camera:Option<CameraBinding>}''')
s=replace(s,"pub struct DojoCanvas{aspect:f32}","pub struct DojoCanvas{aspect:f32,home:bool}")
s=replace(s,"DojoCanvas{aspect:w/h}","DojoCanvas{aspect:w/h,home:preview.is_some()}")
s=replace(s,' for l in d.layers.iter().filter(|l|!l.front){art(c,canvas,server,l);}',
''' // Merge source image and particle objects in exact XML order instead of
 // drawing all particles at the end of their layer.
 for (_,_,image,emitter) in background_order(d,preview.is_some()){
  if let Some(l)=image{art(c,canvas,server,l);}
  if let Some(e)=emitter{spawn_leaves(c,canvas,server,e);}
 }''')
s=replace(s,"let (x,y)=cover(size.x,size.y,canvas.aspect);",
'''let (x,y)=if canvas.home{home_cover(size.x,size.y,data())}else{cover(size.x,size.y,canvas.aspect)};''')
s+=r'''
fn background_order(d:&Dojo,with_leaves:bool)->Vec<(usize,usize,Option<&Layer>,Option<&Leaf>)>{
 let mut order:Vec<_>=d.layers.iter().filter(|l|!l.front).map(|l|(l.source_layer,l.source_index,Some(l),None)).collect();
 // Ordinary shop background keeps its existing order and has no particles.
 if with_leaves{
  order.extend(d.leaves.iter().map(|e|(e.layer,e.index,None,Some(e))));
  order.sort_by_key(|r|(r.0,r.1));
 }
 order
}
#[derive(Component)]
pub struct DojoLeaf{layer:usize,index:usize,slot:usize,count:usize,elapsed:f32}
fn spawn_leaves(c:&mut Commands,p:Entity,server:&AssetServer,e:&Leaf){
 let image=server.load(e.file.clone());
 for slot in 0..e.count{
  let leaf=c.spawn((DojoLeaf{layer:e.layer,index:e.index,slot,count:e.count,elapsed:0.},
   node([0.,0.,0.,0.]),ImageNode::new(image.clone()),Transform::default(),
   Visibility::Hidden,FocusPolicy::Pass)).id();
  attach(c,p,leaf);
 }
}
pub fn animate_leaves(time:Res<Time<Real>>,db:Res<crate::live_arenas::LiveArenas>,
 mut q:Query<(&mut DojoLeaf,&mut Node,&mut ImageNode,&mut Transform,&mut Visibility)>){
 let [w,h]=data().world;
 for (mut f,mut n,mut img,mut tr,mut vis) in &mut q{
  f.elapsed+=time.delta_secs().min(0.1);
  let sample=crate::live_arenas::autumn_leaf_sample(&db,f.layer,f.index,f.slot,f.count,f.elapsed);
  let Some((pos,size,angle,color))=sample else{*vis=Visibility::Hidden;continue;};
  n.left=Val::Percent((0.5+(pos.x-size.x*0.5)/w)*100.);
  n.top=Val::Percent((0.5+(-pos.y-size.y*0.5)/h)*100.);
  n.width=Val::Percent(size.x/w*100.);n.height=Val::Percent(size.y/h*100.);
  tr.rotation=Quat::from_rotation_z(angle);
  img.color=color;*vis=Visibility::Inherited;
 }
}
/// Source camera width cap, centered on the authored ModelsViewer anchors.
/// This is a fixed menu-camera adapter, not the recovered native tracking law.
fn home_cover(w:f32,h:f32,d:&Dojo)->(f32,f32){
 if w<=0.||h<=0.{return (1.,1.);}
 let Some(cam)=&d.camera else{return cover(w,h,d.world[0]/d.world[1]);};
 let [world_w,world_h]=d.world;
 let aspect=w/h;
 let visible_h=world_h.min(cam.max_width/aspect);
 // On extreme aspect ratios preserve the source floor rather than crop it
 // entirely. Native device-specific framing has not been recovered.
 if visible_h<=world_h-2.*d.floor{return cover(w,h,world_w/world_h);}
 let scale=h/visible_h;
 (world_w*scale/w,world_h*scale/h)
}
#[cfg(test)]mod autumn_camera_tests{
 use super::*;
 #[test]fn source_camera_and_leaf_bindings(){
  let d=data();let c=d.camera.as_ref().unwrap();
  assert_eq!(c.max_width,1100.);assert_eq!(c.binding_length,100.);assert_eq!(c.max_width_delta,50.);
  assert_eq!(c.center_x,(d.player_x+d.viewer.enemy_x)*0.5);
  assert_eq!(d.leaves.len(),4);assert_eq!(d.leaves.iter().map(|l|l.count).sum::<usize>(),60);
  assert!(shop_data().camera.is_none()&&shop_data().leaves.is_empty());
  let ordered=background_order(d,true);
  assert!(ordered.windows(2).all(|p|(p[0].0,p[0].1)<(p[1].0,p[1].1)));
  assert_eq!(ordered.iter().filter_map(|p|p.3.map(|e|(e.layer,e.index))).collect::<Vec<_>>(),vec![(0,1),(0,2),(1,1),(1,2)]);
  assert!(background_order(shop_data(),false).iter().all(|p|p.3.is_none()));
  for (w,h) in [(640.,360.),(1536.,691.),(2400.,1080.),(2560.,1080.)]{
   let (x,y)=home_cover(w,h,d);
   assert!((w*x/(h*y)-d.world[0]/d.world[1]).abs()<0.00001);
   assert!(d.world[0]/x<=c.max_width+0.01);
   assert!(d.world[1]/y>d.world[1]-2.*d.floor);
  }
 }
}
'''
p.write_text(s,encoding="utf-8")
patch("src/lib.rs","(original_dojo::fit,original_dojo::animate).after(menu::draw)","(original_dojo::fit,original_dojo::animate,original_dojo::animate_leaves).after(menu::draw)")

# Dojo practice alone uses the original width cap, not the earlier requested
# +10% battle camera zoom-out. Keep the existing battle camera untouched.
p=R/"src/cinematic.rs";s=p.read_text(encoding="utf-8")
sig="fn target(lo:f32,hi:f32,top:f32,aspect:f32,focus:f32,close:bool)->(f32,f32,f32){"
s=replace(s,sig,'''fn target(lo:f32,hi:f32,top:f32,aspect:f32,focus:f32,close:bool)->(f32,f32,f32){
 target_scaled(lo,hi,top,aspect,focus,close,BATTLE_VIEW_SCALE)
}
fn target_scaled(lo:f32,hi:f32,top:f32,aspect:f32,focus:f32,close:bool,view_scale:f32)->(f32,f32,f32){''')
s=replace(s,".min(max_width)*BATTLE_VIEW_SCALE;",".min(max_width)*view_scale;")
s=replace(s,"let (center,height,y)=target(l0.min(l1),h0.max(h1),t0.max(t1),aspect,focus,close);",
'''let dojo_practice=s.training&&s.stage.is_none()&&s.arena.as_deref().is_none_or(|id|matches!(id,"dojo"|"autumn"));
   let view_scale=if dojo_practice{1.}else{BATTLE_VIEW_SCALE};
   let (center,height,y)=target_scaled(l0.min(l1),h0.max(h1),t0.max(t1),aspect,focus,close,view_scale);''')
s=replace(s,".min(max_width*BATTLE_VIEW_SCALE/aspect);",".min(max_width*view_scale/aspect);")
s+=r'''
#[cfg(test)]mod dojo_practice_camera_tests{
 use super::*;
 #[test]fn dojo_cap_does_not_change_other_battle_zoom(){
  for aspect in [1.77,2.1,2.4]{
   let (_,h,_)=target_scaled(-400.,400.,240.,aspect,0.,false,1.);
   let (_,battle,_)=target(-400.,400.,240.,aspect,0.,false);
   assert!(h*aspect<=1100.01);assert!((battle/h-BATTLE_VIEW_SCALE).abs()<0.00001);
  }
 }
}
'''
p.write_text(s,encoding="utf-8")
# Retain exact source camera and Dojo controller identifiers from the original
# scene catalog as evidence for later native decoding. Do not assign arbitrary
# serialized byte offsets to projection or runtime fields.
graph=load(R/"analysis/original_ui_scene_graph.json")
evidence=[]
for scene in graph["scenes"]:
    for n in scene["nodes"]:
        for c in n["components"]:
            name=c.get("script","") or ""
            if c["class_id"]==20 or "camera" in name.lower() or "dojo" in name.lower():
                evidence.append({"source":scene["source"],"node":n["name"],"node_id":n["path_id"],"component":c})
# Compare the retained camera and arena XML with the actual runner APK.
apk=Path(os.environ["RF_ORIGINAL_APK"])
if apk.is_dir():apk=apk/"SF2_mod.apk"
xml_evidence={}
if apk.is_file():
    with zipfile.ZipFile(apk) as z:
        names=z.namelist()
        for src in (xml,camera_xml):
            suffix=str(src.relative_to(R/"source_data/config")).replace(os.sep,"/")
            candidates=[n for n in names if n.endswith("/"+suffix)]
            matching=[n for n in candidates if hashlib.sha256(z.read(n)).hexdigest()==sha(src)]
            xml_evidence[suffix]={"sha256":sha(src),"matching_apk_entries":matching}
print("Autumn XML source evidence:",json.dumps(xml_evidence,ensure_ascii=False))
# Obtain candidate native methods from the original ARM64 binary and metadata.
# This produces evidence for decoding, not a replacement tracking equation.
def native_evidence(apk):
    result={"status":"unresolved","methods":[]}
    if not apk.is_file():
        return {**result,"reason":"Direct APK not available"}
    with tempfile.TemporaryDirectory(prefix="rf-dojo-native-") as temp:
        temp=Path(temp)
        elf=temp/"libil2cpp.so";metadata=temp/"global-metadata.dat"
        with zipfile.ZipFile(apk) as z:
            metas=[n for n in z.namelist() if n.endswith("/global-metadata.dat")]
            if len(metas)!=1:return {**result,"reason":"No unique global metadata entry"}
            for entry,target in (("lib/arm64-v8a/libil2cpp.so",elf),(metas[0],metadata)):
                with z.open(entry) as inp,target.open("wb") as out:shutil.copyfileobj(inp,out,1024*1024)
        result["il2cpp_sha256"]=sha(elf);result["metadata_sha256"]=sha(metadata)
        dotnet=shutil.which("dotnet")
        if not dotnet:return {**result,"reason":"dotnet unavailable"}
        tool=temp/"tool";tool.mkdir()
        archive=temp/"dumper.zip"
        url="https://github.com/Perfare/Il2CppDumper/releases/download/v6.7.46/Il2CppDumper-net6-v6.7.46.zip"
        with urllib.request.urlopen(url,timeout=25) as inp,archive.open("wb") as out:shutil.copyfileobj(inp,out)
        if archive.stat().st_size!=406027:raise ValueError("Unexpected Il2CppDumper asset length")
        with zipfile.ZipFile(archive) as z:z.extractall(tool)
        dll=next(tool.rglob("Il2CppDumper.dll"))
        config=dll.parent/"config.json"
        if config.is_file():
            conf=load(config);conf.update({"GenerateDummyDll":False,"GenerateStruct":False,"DumpMethod":True,"DumpField":True,"DumpMethodOffset":True})
            save(config,conf)
        output=temp/"out";output.mkdir()
        run=subprocess.run([dotnet,str(dll),str(elf),str(metadata),str(output)],cwd=dll.parent,env={**os.environ,"DOTNET_ROLL_FORWARD":"Major"},stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,errors="replace",timeout=120)
        scripts=output/"script.json"
        if not scripts.is_file():return {**result,"reason":"Method address map unavailable","diagnostic":run.stdout[-1500:]}
        methods=load(scripts).get("ScriptMethod",[])
        # Search original names and serialized field identifiers. Obfuscated
        # classes that cannot be identified remain unresolved.
        pattern=re.compile(r"camera|dojo|leaf|particle|modelsviewer",re.I)
        excluded=("UnityEngine.","UnityEngine_","Unity.","System.","TMPro.")
        names={str(v["component"].get("script") or "") for v in evidence}
        names={n.rsplit(".",1)[-1] for n in names if n and pattern.search(n)}
        dump=output/"dump.cs"
        classes=set(names)
        if dump.is_file():
            current=""
            for line in dump.open(encoding="utf-8",errors="replace"):
                match=re.match(r"^(?:public|internal|private|protected)\s+.*?\b(?:class|struct)\s+([^\s:{]+)",line)
                if match:current=match.group(1)
                if current and re.search(r"\b(?:MaxWidthDelta|BindingLength|CameraNode|BindingNode)\b",line):
                    classes.add(current)
        chosen=[]
        for m in methods:
            name=m.get("Name","")
            owner=name.split("$",1)[0].rsplit(".",1)[-1]
            if owner in classes or (pattern.search(name) and not name.startswith(excluded)):
                chosen.append(m)
        # Prioritize actual source-linked owners, followed by game camera and
        # dojo names, then the remaining particle candidates.
        chosen.sort(key=lambda m:(0 if m.get("Name","").split("$",1)[0].rsplit(".",1)[-1] in classes else 1 if re.search(r"camera|dojo|modelsviewer",m.get("Name",""),re.I) else 2,m.get("Address",0)))
        addresses=sorted({m["Address"] for m in methods if isinstance(m.get("Address"),int) and m["Address"]>0})
        ndk=os.environ.get("ANDROID_NDK_HOME","")
        objdump=Path(ndk)/"toolchains/llvm/prebuilt/linux-x86_64/bin/llvm-objdump"
        for m in chosen[:80]:
            addr=m.get("Address")
            if not isinstance(addr,int) or addr<=0:continue
            row={"name":m["Name"],"address":hex(addr),"signature":m.get("Signature")}
            i=bisect.bisect_right(addresses,addr)
            if objdump.is_file() and i<len(addresses) and len(result["methods"])<12:
                end=min(addresses[i],addr+2048)
                if end>addr:
                    dis=subprocess.run([str(objdump),"-d","--start-address="+str(addr),"--stop-address="+str(end),str(elf)],capture_output=True,text=True,errors="replace",timeout=15)
                    if dis.returncode==0:row["arm64"]=dis.stdout
            result["methods"].append(row)
        result.update({"status":"method_candidates_only","candidate_count":len(chosen),"configuration_classes":sorted(classes)})
        return result
try:
    native=native_evidence(apk)
except Exception as exc:
    native={"status":"unresolved","reason":type(exc).__name__+": "+str(exc)}
save(R/"analysis/autumn_dojo_native_evidence.json",native)
print("Autumn original native evidence:",json.dumps({k:v for k,v in native.items() if k!="methods"},ensure_ascii=False))
for row in native.get("methods",[]):
    print("Autumn native method candidate:",json.dumps({k:v for k,v in row.items() if k!="arm64"},ensure_ascii=False))
for row in native.get("methods",[])[:12]:
    if row.get("arm64"):print(row["arm64"][:16000])
report={"native_evidence_status":native["status"],"original_apk_xml_evidence":xml_evidence,"camera":dict(camera),"camera_xml_sha256":sha(camera_xml),"models_viewer":viewer,
 "camera_component_evidence":evidence,"leaf_controllers":leaves,
 "particle_data_hashes":{str(v):sha(D/f"particles_preview{v}.json") for v in (28,29,30)},
 "limitations":["Menu camera uses source midpoint and MaxWidth; native tracking equation still unresolved.",
 "Training camera uses the existing reconstructed controller at original scale, not a fully decoded DojoScene camera.",
 "Particle source curves and textures reused; native RNG, projection and Unity renderer behavior still require verification."]}
save(R/"analysis/autumn_dojo_leaf_camera_report.json",report)
print("Autumn Home: four original leaf controllers, 60 slots; original camera width cap and source viewer center bound; native tracking remains unresolved.")
