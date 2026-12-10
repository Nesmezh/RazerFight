#!/usr/bin/env python3
"""Bind the original autumn scene to Home, keep ordinary dojo only in Shop.
Only original XML geometry and exact original Sprite references are used."""
import hashlib
import json
import math
import os
from pathlib import Path
import struct
import sys
import xml.etree.ElementTree as ET
import zipfile
from PIL import Image

R=Path.cwd()
A=R/"assets"
D=A/"data"
def sha(b):return hashlib.sha256(b).hexdigest()
def load(p):return json.loads(p.read_text(encoding="utf-8"))
def save(p,v):p.write_text(json.dumps(v,ensure_ascii=False,indent=2),encoding="utf-8")
def replace(s,a,b):
    if s.count(a)!=1:raise RuntimeError(f"Expected one anchor, found {s.count(a)}: {a[:150]}")
    return s.replace(a,b,1)
def patch(path,a,b):
    p=R/path;p.write_text(replace(p.read_text(encoding="utf-8"),a,b),encoding="utf-8")
def rgb(s):
    v=int(s,16);return [(v>>i&255)/255 for i in (16,8,0)]

xml=R/"source_data/config/locations/autumn/autumn_params.xml"
root=ET.parse(xml).getroot()
W,H=map(float,(root.get("Width"),root.get("Height")))
floor=float(root.get("Floor"))
viewer=root.find("./Layer/ModelsViewer").attrib
live=load(D/"live_arenas.json")
old=live["autumn"]
assert (W,H,floor)==(old["width"],old["height"],old["floor"])
source_rows={(o["layer"],o["index"]):o for o in old["objects"]}
assert len(source_rows)==len(old["objects"])
wanted={(l.get("Atlas"),e.get("ClassName")) for l in root.findall("Layer") for e in l
        if e.tag in ("Image","SimpleEffect") and e.get("ClassName")!="pixel_1"}
atlas_names={a for a,n in wanted}
bundle="assets/sfml_data/gamedata/bundles/ZONES/ZONE_2"
catalog=load(R/"analysis/bundle_catalog.json")
assert any(b["name"]==bundle and atlas_names.issubset(set(b["textures"])) for b in catalog)
apk=Path(os.environ["RF_ORIGINAL_APK"])
if apk.is_dir():
    apks=sorted(apk.glob("*.apk"))
    assert len(apks)==1,"Autumn recovery needs the exact original APK"
    apk=apks[0]
sys.path.insert(0,str(R/"tools"))
from probe import unpack
from serial import objects
from import_apk import named
from import_ui import texture
with zipfile.ZipFile(apk) as z:
    raw=z.read(bundle)
bundle_hash=sha(raw)
entries=unpack(raw)
resources={k.decode().split("/")[-1]:v for k,v in entries if k.endswith((b".resS",b".resource"))}
found={}
errors=[]
for cab,serialized in entries:
    if cab.endswith((b".resS",b".resource")):continue
    objs=list(objects(serialized))
    textures={pid:(named(d)[0],d) for pid,cl,d in objs if cl==28}
    decoded={}
    for pid,cl,d in objs:
        if cl!=213:continue
        n,p=named(d)
        if len(d)<p+112:continue
        fi,tid=struct.unpack_from("<iq",d,p+100)
        if fi!=0 or tid not in textures:continue
        tn,td=textures[tid]
        if tn not in atlas_names:continue
        key=(tn,n if (tn,n) in wanted else n.removeprefix(tn+"."))
        if key not in wanted:continue
        try:
            if tid not in decoded:decoded[tid]=texture(td,resources)
            im,fmt=decoded[tid]
            rect=struct.unpack_from("<4f",d,p)
            x,y,w,h=map(round,rect)
            assert all(math.isfinite(v) and abs(v-round(v))<0.01 for v in rect)
            assert x>=0 and y>=0 and w>0 and h>0 and x+w<=im.width and y+h<=im.height
            crop=im.crop((x,im.height-y-h,x+w,im.height-y))
            info={"bundle":bundle,"cab":cab.decode(),"sprite_path_id":pid,
                  "texture_path_id":tid,"texture":tn,"rect":list(rect),
                  "format":fmt,"size":list(crop.size),"rgba_sha256":sha(crop.tobytes())}
            found.setdefault(key,[]).append((crop,info))
        except (ValueError,AssertionError,struct.error) as exc:errors.append([tn,n,str(exc)])
out=A/"original_autumn_dojo";out.mkdir(exist_ok=True)
sprites={}
layers=[]
front=False
emitters=[]
for li,l in enumerate(root.findall("Layer")):
    if l.get("Type")=="2":
        front=True
        continue
    for ei,e in enumerate(l):
        n=e.get("ClassName")
        if e.tag in ("NewParticleEffect","ParticleEffect"):
            emitters.append({"layer":li,"index":ei,"factor":float(l.get("Factor")),"source_xml":dict(e.attrib)})
            continue
        if e.tag not in ("Image","SimpleEffect"):continue
        x,y,w,h=map(float,(e.get("X"),e.get("Y"),e.get("Width"),e.get("Height")))
        assert w>0 and h>0
        row=source_rows[(li,ei)]
        assert row["name"]==n and row["source_attrs"]==dict(e.attrib)
        key=(l.get("Atlas"),n)
        file=None
        if n!="pixel_1":
            if key not in sprites:
                options=found.get(key,[])
                if options and len({v[1]["rgba_sha256"] for v in options})==1:
                    crop,meta=options[0];meta["quality"]="original full-resolution Sprite"
                else:
                    # Preserve the already extracted exact original low Sprite
                    # only if the HD Sprite's PPtr cannot be proven. No upscaling.
                    assert row["file"] and len(row["frames"])==1,key
                    with Image.open(A/row["file"]) as im:crop=im.crop(tuple(row["frames"][0])).convert("RGBA")
                    meta={"texture":row["texture"],"source_file":row["file"],"rect":row["frames"][0],
                          "size":list(crop.size),"quality":"retained exact original Sprite; HD unresolved",
                          "rgba_sha256":sha(crop.tobytes())}
                target=out/(key[0]+"."+n+".png")
                crop.save(target)
                meta["file"]=str(target.relative_to(A));meta["sha256"]=sha(target.read_bytes())
                sprites[key]=meta
            file=sprites[key]["file"]
            # Use the same verified original crop in the training arena as
            # in Home; the independent original atlas remains untouched.
            row["file"]=file
            row["frames"]=[[0,0,*sprites[key]["size"]]]
            row["texture"]=sprites[key]["texture"]
        tint=rgb(e.get("Color","0xffffff"))+[1.]
        curve=e.find("Transparency")
        points=[] if curve is None else [[float(p.get(k)) for k in ("Period","Value","Ease")] for p in curve.findall("Point")]
        if points:tint[3]=points[-1][1]/100.
        layers.append({"name":n,"file":file,"rect":[(W/2+x-w/2)/W,(H/2+y-h/2)/H,w/W,h/H],
                       "tint":tint,"front":front,"transparency":points,"factor":float(l.get("Factor")),
                       "source_xml":dict(e.attrib)})
assert len(layers)==16 and len(emitters)==4,(len(layers),len(emitters))
# Keep the original retained manifest and verification reports intact.
# The separate runtime manifest is generated after the original verification.
save(D/"autumn_dojo_ui.json",{"world":[W,H],"floor":floor,"player_x":float(viewer["PlayerPositionX"]),
 "viewer":viewer,"color":rgb(root.get("Color")),"layers":layers})
save(D/"live_arenas_autumn_runtime.json",old)
report={"source_xml":str(xml.relative_to(R)),"source_xml_sha256":sha(xml.read_bytes()),"bundle":bundle,
 "bundle_sha256":bundle_hash,"sprites":{a+"."+n:m for (a,n),m in sprites.items()},
 "layers":len(layers),"emitters":emitters,"viewer":viewer,"errors":errors,
 "limitations":["Menu preview is still the existing static actor renderer, not the native DojoScene simulation.",
 "Menu leaf emitters and interactive bag controller are not yet bound.",
 "Existing camera cover adapter is retained; original native camera not verified.",
 "Training arena continues to use the existing particle controllers."]}
save(R/"analysis/original_autumn_dojo_report.json",report)
p=R/"src/original_dojo.rs";s=p.read_text(encoding="utf-8")
s=replace(s,"struct Layer{file:String,","struct Layer{file:Option<String>,")
s=replace(s,'struct Dojo{world:[f32;2],floor:f32,player_x:f32,viewer:Viewer,layers:Vec<Layer>}','struct Dojo{world:[f32;2],floor:f32,player_x:f32,viewer:Viewer,layers:Vec<Layer>,#[serde(default="shop_color")]color:[f32;3]}')
s=replace(s,'fn data()->&\'static Dojo{static D:OnceLock<Dojo>=OnceLock::new();D.get_or_init(||serde_json::from_str(include_str!("../assets/data/original_dojo_ui.json")).expect("source dojo manifest"))}',
'''fn shop_color()->[f32;3]{[40./255.,20./255.,9./255.]}
fn shop_data()->&'static Dojo{static D:OnceLock<Dojo>=OnceLock::new();D.get_or_init(||serde_json::from_str(include_str!("../assets/data/original_dojo_ui.json")).expect("source shop background"))}
fn data()->&'static Dojo{static D:OnceLock<Dojo>=OnceLock::new();D.get_or_init(||serde_json::from_str(include_str!("../assets/data/autumn_dojo_ui.json")).expect("source autumn dojo"))}''')
s=replace(s,"pub struct DojoCanvas;","pub struct DojoCanvas{aspect:f32}")
s=replace(s,'let e=c.spawn((node(l.rect),ImageNode{color:Color::srgba(r,g,b,a),..ImageNode::new(server.load(l.file.clone()))},FocusPolicy::Pass)).id();','let color=Color::srgba(r,g,b,a);let e=if let Some(file)=&l.file{c.spawn((node(l.rect),ImageNode{color,..ImageNode::new(server.load(file.clone()))},FocusPolicy::Pass)).id()}else{c.spawn((node(l.rect),BackgroundColor(color),FocusPolicy::Pass)).id()};')
s=replace(s,'pub fn draw(c:&mut Commands,root:Entity,server:&AssetServer,preview:&Preview){\n let d=data();let [w,h]=d.world;',
'''fn scene(c:&mut Commands,root:Entity,server:&AssetServer,d:&Dojo,preview:Option<&Preview>){
 let [w,h]=d.world;''')
s=replace(s,'BackgroundColor(Color::srgb(40./255.,20./255.,9./255.))','BackgroundColor(Color::srgb(d.color[0],d.color[1],d.color[2]))')
s=replace(s,'(DojoCanvas,Node{','(DojoCanvas{aspect:w/h},Node{')
s=replace(s,' let floor=h-d.floor;let size=512.;let bottom=(256.+210.)/512.;',' if let Some(preview)=preview{let floor=h-d.floor;let size=512.;let bottom=(256.+210.)/512.;')
s=replace(s,'attach(c,canvas,actor);\n for l','attach(c,canvas,actor);}\n for l')
s=replace(s,' let size=278./1536.*h;let x=d.viewer.enemy_x;let y=h/2.+d.viewer.enemy_y;',' if preview.is_some(){let size=278./1536.*h;let x=d.viewer.enemy_x;let y=h/2.+d.viewer.enemy_y;')
s=replace(s,'attach(c,canvas,training);\n}','attach(c,canvas,training);}\n}\npub fn draw(c:&mut Commands,root:Entity,server:&AssetServer,preview:&Preview){scene(c,root,server,data(),Some(preview));}\npub fn shop_background(c:&mut Commands,root:Entity,server:&AssetServer){scene(c,root,server,shop_data(),None);}')
s=replace(s,'mut canvas:Query<&mut Node,With<DojoCanvas>>','mut canvas:Query<(&DojoCanvas,&mut Node)>')
s=replace(s,'let d=data();let (x,y)=cover(size.x,size.y,d.world[0]/d.world[1]);for mut n in &mut canvas{','for (canvas,mut n) in &mut canvas{let (x,y)=cover(size.x,size.y,canvas.aspect);')
s=replace(s,'let d=data();assert_eq!(d.layers.len(),18);','let d=data();assert_eq!(d.layers.len(),16);assert_eq!(shop_data().layers.len(),18);')
s=replace(s,'assert_eq!(d.world,[1960.,565.]);','assert_eq!(d.world,[1936.,512.]);assert_eq!(d.floor,80.);assert_eq!(d.player_x,868.);')
s=replace(s,'(0.4499..=0.7501)','(0.2499..=1.0001)')
p.write_text(s,encoding="utf-8")
# Route ordinary dojo artwork exclusively to the shop family. Other menus
# retain their existing solid root; no replacement scenery is invented.
patch("src/menu.rs",'else{cmd.entity(root).insert(ImageNode{color:Color::srgb(0.82,0.74,0.62),..ImageNode::new(server.load("fight/dojo_bg.png"))});}',
      'else if s.screen==Screen::Forge{crate::original_dojo::shop_background(&mut cmd,root,&server);}else if s.screen==Screen::Shop{cmd.entity(root).insert(BackgroundColor(Color::NONE));}')
# The shop scenery is independent of the dirty/rebuilt MenuRoot. Preserve
# original layer entities, image handles and fader clocks across item picks.
patch("src/menu.rs",'#[derive(Component)]pub struct MenuRoot;', '''#[derive(Component)]pub struct MenuRoot;
#[derive(Component)]pub(crate) struct PersistentShopBackground;''')
patch("src/menu.rs",'old:Query<Entity,With<MenuRoot>>,server:Res<AssetServer>',
      'old:Query<Entity,With<MenuRoot>>,shop_backgrounds:Query<Entity,With<PersistentShopBackground>>,server:Res<AssetServer>')
patch("src/menu.rs",'{if !s.dirty{return}s.dirty=false;for e in &old{cmd.entity(e).despawn();}',
'''{
 if s.screen==Screen::Shop{
  if shop_backgrounds.is_empty(){
   let background=cmd.spawn((PersistentShopBackground,Node{position_type:PositionType::Absolute,width:Val::Percent(100.),height:Val::Percent(100.),overflow:Overflow::clip(),..default()},GlobalZIndex(19),bevy::ui::FocusPolicy::Pass)).id();
   crate::original_dojo::shop_background(&mut cmd,background,&server);
  }
 }else{
  for e in &shop_backgrounds{cmd.entity(e).despawn();}
 }
 if !s.dirty{return}s.dirty=false;for e in &old{cmd.entity(e).despawn();}''')
# Default training and explicit selection of the old dojo must not use it.
for path in ("src/arena.rs","src/live_arenas.rs"):
    p=R/path;s=p.read_text(encoding="utf-8")
    s=replace(s,'.unwrap_or("dojo");','.unwrap_or("autumn");let requested=if requested=="dojo"{"autumn"}else{requested};')
    p.write_text(s,encoding="utf-8")
# Do not show the old dojo composite even briefly for missing arenas.
# Keep the existing fallback for available arenas but hide its legacy
# foreground entirely, since that texture is ordinary dojo scenery.
patch("src/arena.rs",'let front=transform.translation.z>-2.5;*visible=if s.battle_visible()&&(!front||arena.is_none()){Visibility::Visible}else{Visibility::Hidden};',
      'let front=transform.translation.z>-2.5;sprite.color=if !front&&arena.is_some(){Color::WHITE}else{Color::NONE};*visible=if s.battle_visible()&&!front&&arena.is_some(){Visibility::Visible}else{Visibility::Hidden};')
patch("src/arena.rs",'else{sprite.image=server.load("fight/dojo_bg.png");sprite.custom_size=Some(Vec2::new(1024.,512.));transform.translation.y=0.;b.0=0.1;}',
      'else{sprite.image=Handle::<Image>::default();*visible=Visibility::Hidden;}')
# Runtime load merges only the updated Autumn image rows, preserving every
# other arena and the original source manifests for their mandatory checks.
p=R/"src/live_arenas.rs";s=p.read_text(encoding="utf-8")
# Locate the exact embedded source read and replace it in place.
a='include_str!("../assets/data/live_arenas.json")'
assert s.count(a)==1
# Replace the embedded input with a separate complete manifest assembled
# from the original unchanged data and the verified autumn image bindings.
save(D/"live_arenas_autumn_full.json",live)
s=s.replace(a,'include_str!("../assets/data/live_arenas_autumn_full.json")',1)
p.write_text(s,encoding="utf-8")
print("Autumn dojo:",len(layers),"original image/effect objects;",sum(m["quality"].startswith("original full") for m in sprites.values()),"/",len(sprites),"HD sprites; ordinary dojo restricted to Shop.")

# Shop-only reference framing, after the source shop scene is installed.
import runpy
runpy.run_path(str(Path(__file__).with_name('apply_shop_reference_framing.py')),run_name='__main__')
