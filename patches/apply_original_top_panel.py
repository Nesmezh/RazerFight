#!/usr/bin/env python3
"""Share APK-derived TopPanel geometry and font bindings across main screens."""
import hashlib
import json
import os
import zipfile
from pathlib import Path
from PIL import Image, ImageFont

R=Path.cwd()
D=R/"assets/data"
def load(name):return json.loads((D/name).read_text(encoding="utf-8"))
def save(name,value):(D/name).write_text(json.dumps(value,ensure_ascii=False,indent=2),encoding="utf-8")
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def replace(s,a,b):
    if s.count(a)!=1:raise RuntimeError(f"Expected one anchor, found {s.count(a)}: {a[:160]}")
    return s.replace(a,b,1)
source=load("original_map_port.json")
catalog=load("original_ui_catalog.json")
fonts=load("original_font_bindings.json")
scene="ce025dc403a264824958785cdd7f8955"
assert catalog["reference_canvas"]==[2730,1536]
nodes={n["path_id"]:n for n in catalog["scenes"][scene]["nodes"]}
# Validate the retained prefab against the actual APK supplied to the runner.
# A matching basename is not sufficient evidence: compare the full raw SHA256.
# If the scene is inside a serialized bundle, report it as unresolved rather
# than claiming the retained catalog has been checked against the APK.
def verify_apk_scene(entry, expected_sha):
    apk_arg=os.environ.get("RF_ORIGINAL_APK")
    result={"source":entry,"expected_sha256":expected_sha,"status":"unverified"}
    if not apk_arg:
        return {**result,"reason":"RF_ORIGINAL_APK not supplied"}
    apk=Path(apk_arg)
    if apk.is_dir():
        apk=apk/"SF2_mod.apk"
    if not apk.is_file():
        return {**result,"reason":"Direct original APK unavailable (possibly split archive)"}
    with zipfile.ZipFile(apk) as z:
        names=z.namelist()
        candidates=[entry] if entry in names else [n for n in names if n.rsplit("/",1)[-1]==entry.rsplit("/",1)[-1]]
        actual=[]
        for name in candidates:
            digest=hashlib.sha256()
            with z.open(name) as stream:
                for chunk in iter(lambda:stream.read(1024*1024),b""):
                    digest.update(chunk)
            actual.append({"entry":name,"sha256":digest.hexdigest()})
        matches=[a for a in actual if a["sha256"]==expected_sha]
        if len(matches)==1:
            return {**result,"status":"verified","apk_entry":matches[0]["entry"],"actual_sha256":matches[0]["sha256"]}
        if entry in names and not matches:
            raise RuntimeError("Original TopPanel APK scene SHA256 mismatch: "+entry)
        return {**result,"reason":"No unique byte-identical direct APK entry; bundle recovery not verified","candidates":actual}

scene_record=catalog["scenes"][scene]
with zipfile.ZipFile(R/"source_data/original_ui_scene_files.zip") as retained:
    retained_sha=hashlib.sha256(retained.read(scene_record["source"])).hexdigest()
    if retained_sha!=scene_record["sha256"]:
        raise RuntimeError("Retained original TopPanel prefab SHA256 mismatch")
apk_scene_verification=verify_apk_scene(scene_record["source"],retained_sha)
print("TopPanel original APK scene evidence:",json.dumps(apk_scene_verification,ensure_ascii=False))

identities={"level_icon":286,"level_label":231,"level_max":214,"unlimited_energy":202,
            "coins_icon":224,"coins_label":304,"gems_icon":233,"gems_label":262,"add_money":281}
parts={}
locale=fonts["locales"][fonts["language"]]
for key,pid in identities.items():
    p=source["parts"][key]
    assert p["path_id"]==pid and p["source"].rsplit("/",1)[-1]==scene,(key,p)
    assert pid in nodes
    assert len(p["rect"])==4 and p["rect"][2]>0 and p["rect"][3]>0,(key,p["rect"])
    if p.get("file"):
        assert (R/"assets"/p["file"]).is_file()
    if p.get("label"):
        label=p["label"];binding=label["font_binding"]
        assert binding==f"{scene}:{pid}" and binding in fonts["bindings"]
        font=fonts["bindings"][binding]
        # Match fonts::resolved, including the original locale scale.
        alias=font["script"]=="LabelAlias"
        filename=locale["content"] if alias else (font["file"] or locale["content"])
        scale=locale["scale"] if alias else 1.
        font_path=R/"assets"/filename
        assert font_path.is_file(),filename
        face=ImageFont.truetype(str(font_path),size=1024)
        label["advance"]={ch:face.getlength(ch)/1024 for ch in "0123456789 -"}
        label["locale_scale"]=scale
        label["font_sha256"]=sha(font_path)
        label["font_file"]=filename
    parts[key]=p

# The existing map importer has resolved these original group rectangles from
# the recovered Unity layout elements. Retain its documented runtime adapter,
# not the independent hand-placed shop/dojo coordinates.
widths=source["header_widths"];money=source["money_widths"]
assert len(widths)==5 and len(money)==3 and min(widths+money)>0
assert abs(sum(widths)-2730)<1 and abs(sum(money)-widths[3])<1
bg="original_ui/TopPanel.Top_Panel.png"
assert (R/"assets"/bg).is_file()
# Non-max XP region is the earlier source RectTransform binding; its existing
# raw XP display is retained without inventing a progression fraction.
fidelity=load("ui20_fidelity16.json")
xp=fidelity["bindings"]["xp_bar"]["rect"]
assert len(xp)==4 and xp[2]>0 and xp[3]>0
xp_file="original_ui/TopPanel.level_bar_Empty_short.png"
assert (R/"assets"/xp_file).is_file()
# Max-level screenshot (320x100), measured visible artwork bounds:
# star x38..117/y15..91, digits x119..164/y36..66, MAX x175..259/y37..68.
# Anchor to the recovered star's visible top-left and height, then use one
# uniform reference scale. Account for transparent padding in original sprites.
def sprite_ink(p):
    with Image.open(R/"assets"/p["file"]) as im:
        w,h=im.size
        box=im.convert("RGBA").getchannel("A").getbbox()
    assert box is not None, p["file"]
    return (box[0]/w,box[1]/h,box[2]/w,box[3]/h)
def visible_rect(p):
    x,y,w,h=p["rect"];a,b,c,d=sprite_ink(p)
    return (x+a*w,y+b*h,(c-a)*w,(d-b)*h)
def sprite_rect(p,target):
    x,y,w,h=target;a,b,c,d=sprite_ink(p)
    sw=w/(c-a);sh=h/(d-b)
    return [x-a*sw,y-b*sh,sw,sh]
sx,sy,_,sh=visible_rect(parts["level_icon"])
scale=sh/76
assert scale>0
def ref_rect(x,y,w,h):
    return [sx+(x-38)*scale,sy+(y-15)*scale,w*scale,h*scale]
level_font=parts["level_label"]["label"]
face=ImageFont.truetype(str(R/"assets"/level_font["font_file"]),size=1024)
glyph=face.getbbox("52")
ink_height=(glyph[3]-glyph[1])/1024
assert ink_height>0 and level_font["locale_scale"]>0
max_layout={
    "star":sprite_rect(parts["level_icon"],ref_rect(38,15,79,76)),
    "digits":ref_rect(114.5,13,54,76),
    "max":sprite_rect(parts["level_max"],ref_rect(175,37,84,31)),
    "font_size":30*scale/(ink_height*level_font["locale_scale"]),
}
print("Max-level reference layout:",json.dumps(max_layout))
save("original_top_panel.json",{"canvas":[2730,1536],"height":192,"parts":parts,"max_layout":max_layout,
 "header_widths":widths,"money_widths":money,"background":bg,"xp_rect":xp,"xp_file":xp_file})
(R/"src/original_top_panel.rs").write_text(r'''//! Shared original TopPanel. Sprite and label geometry is recovered from the
//! original prefab; the retained Unity layout adapter is shared by all menus.
use bevy::prelude::*;
use serde::Deserialize;
use std::{collections::BTreeMap,sync::OnceLock};
use crate::{menu::{Act,OriginalIcon},campaign::Screen,profile::Profile};
const UNIT:f32=360./1536.;
#[derive(Clone,Deserialize)]struct Label{font_size:f32,color:[f32;4],alignment:u8,font_binding:String,advance:BTreeMap<char,f32>,locale_scale:f32}
#[derive(Deserialize)]struct Part{rect:[f32;4],file:Option<String>,label:Option<Label>,flip:bool}
#[derive(Deserialize)]struct MaxLayout{star:[f32;4],digits:[f32;4],max:[f32;4],font_size:f32}
#[derive(Deserialize)]struct Data{max_layout:MaxLayout,canvas:[f32;2],height:f32,parts:BTreeMap<String,Part>,header_widths:[f32;5],money_widths:[f32;3],background:String,xp_rect:[f32;4],xp_file:String}
fn data()->&'static Data{static D:OnceLock<Data>=OnceLock::new();D.get_or_init(||serde_json::from_str(include_str!("../assets/data/original_top_panel.json")).expect("original top panel bindings"))}
fn part(k:&str)->&'static Part{&data().parts[k]}
fn px(v:f32)->Val{Val::Px(v*UNIT)}
fn absolute([x,y,w,h]:[f32;4])->Node{Node{position_type:PositionType::Absolute,left:px(x),top:px(y),width:px(w),height:px(h),..default()}}
fn group(c:&mut Commands,p:Entity,n:Node)->Entity{let e=c.spawn((n,bevy::ui::FocusPolicy::Pass)).id();c.entity(p).add_child(e);e}
fn image(c:&mut Commands,p:Entity,s:&AssetServer,n:Node,file:&str,flip:bool,action:Option<Act>){
 let e=c.spawn((n,ImageNode{flip_x:flip,..ImageNode::new(s.load(file.to_owned()))})).id();
 if let Some(a)=action{c.entity(e).insert((Button,OriginalIcon,a));}else{c.entity(e).insert(bevy::ui::FocusPolicy::Pass);}
 c.entity(p).add_child(e);
}
fn art(c:&mut Commands,p:Entity,s:&AssetServer,k:&str,action:Option<Act>){let a=part(k);if let Some(file)=&a.file{image(c,p,s,absolute(a.rect),file,a.flip,action);}}
fn money(n:i64)->String{
 let raw=n.to_string();let (sign,digits)=if let Some(x)=raw.strip_prefix('-'){("-",x)}else{("",raw.as_str())};
 let mut out=String::from(sign);for (i,ch) in digits.chars().enumerate(){if i>0&&(digits.len()-i)%3==0{out.push(' ');}out.push(ch);}out
}
fn fitted_size(l:&Label,value:&str,width:f32)->f32{
 let advance=value.chars().map(|ch|l.advance.get(&ch).copied().unwrap_or(1.)).sum::<f32>();
 if advance<=0.||l.locale_scale<=0.{return l.font_size}
 l.font_size.min(width/(advance*l.locale_scale))
}
fn text(c:&mut Commands,p:Entity,r:[f32;4],l:&Label,value:String,fit:bool){
 let mut n=absolute(r);
 n.align_items=match l.alignment/3{0=>AlignItems::Start,2=>AlignItems::End,_=>AlignItems::Center};
 n.justify_content=match l.alignment%3{0=>JustifyContent::Start,2=>JustifyContent::End,_=>JustifyContent::Center};
 let size=if fit{fitted_size(l,&value,r[2])}else{l.font_size}*UNIT;
 let e=group(c,p,n);
 c.entity(e).with_child((Text::new(value),TextFont{font_size:size,..default()},crate::fonts::SourceFont::new(l.font_binding.clone(),Some(size)),TextColor(Color::srgba(l.color[0],l.color[1],l.color[2],l.color[3])),bevy::ui::FocusPolicy::Pass));
}
fn label(c:&mut Commands,p:Entity,k:&str,value:String,fit:bool){let a=part(k);if let Some(l)=&a.label{text(c,p,a.rect,l,value,fit);}}
/// The UI scale is already fitted to the usable viewport by original_scroll.
/// Keep the entire source canvas uniform; never stretch icons independently.
pub fn draw(c:&mut Commands,p:Entity,s:&AssetServer,profile:&Profile,absolute_bar:bool){
 let d=data();
 let bar=group(c,p,Node{position_type:if absolute_bar{PositionType::Absolute}else{PositionType::Relative},left:Val::Px(0.),top:Val::Px(0.),width:Val::Percent(100.),height:px(d.height),flex_shrink:0.,justify_content:JustifyContent::Center,..default()});
 c.entity(bar).insert(GlobalZIndex(22));
 image(c,bar,s,Node{position_type:PositionType::Absolute,width:Val::Percent(100.),height:Val::Percent(100.),..default()},&d.background,false,None);
 let canvas=group(c,bar,Node{width:px(d.canvas[0]),height:px(d.height),flex_shrink:0.,..default()});
 let w=d.header_widths;let h=d.height;
 let xp=group(c,canvas,absolute([w[0],0.,w[1],h]));
 if profile.level>=52{
  let layout=&d.max_layout;
  for (key,r) in [("level_icon",layout.star),("level_max",layout.max)]{
   let a=part(key);if let Some(file)=&a.file{image(c,xp,s,absolute(r),file,a.flip,None);}
  }
  if let Some(l)=&part("level_label").label{
   let mut l=l.clone();l.alignment=4;l.font_size=layout.font_size;
   text(c,xp,layout.digits,&l,profile.level.to_string(),false);
  }
 }else{
  art(c,xp,s,"level_icon",None);label(c,xp,"level_label",profile.level.to_string(),false);
  let [x,y,bw,bh]=d.xp_rect;
  image(c,xp,s,absolute([x*w[1],y*h,bw*w[1],bh*h]),&d.xp_file,false,None);
  // Preserve the port's existing saved XP value (not a fabricated progress ratio).
  if let Some(l)=&part("level_label").label{let r=[x*w[1],(y+bh)*h,bw*w[1],((1.-y-bh)*h).max(0.)];if r[3]>0.{text(c,xp,r,l,money(profile.xp),true);}}
 }
 let energy=group(c,canvas,absolute([w[0]+w[1],0.,w[2],h]));art(c,energy,s,"unlimited_energy",None);
 let m=group(c,canvas,absolute([w[0]+w[1]+w[2],0.,w[3],h]));let mw=d.money_widths;
 let coins=group(c,m,absolute([0.,0.,mw[0],h]));art(c,coins,s,"coins_icon",None);label(c,coins,"coins_label",money(profile.money),true);
 let gems=group(c,m,absolute([mw[0],0.,mw[1],h]));art(c,gems,s,"gems_icon",None);label(c,gems,"gems_label",money(profile.gems),true);
 let add=group(c,m,absolute([mw[0]+mw[1],0.,mw[2],h]));art(c,add,s,"add_money",Some(Act::Go(Screen::Shop)));
}
#[cfg(test)]mod tests{
 use super::*;
 #[test]fn groups_and_original_assets(){let d=data();assert_eq!(d.canvas,[2730.,1536.]);assert!((d.header_widths.iter().sum::<f32>()-2730.).abs()<1.);assert!((d.money_widths.iter().sum::<f32>()-d.header_widths[3]).abs()<1.);for k in ["level_icon","level_max","unlimited_energy","coins_icon","gems_icon","add_money"]{assert!(part(k).file.is_some(),"{k}");}}
 #[test]fn normal_currency_does_not_use_character_count_heuristics(){
  assert_eq!(money(100165),"100 165");assert_eq!(money(101613),"101 613");assert_eq!(money(1001651620000),"1 001 651 620 000");assert_eq!(money(-123456),"-123 456");assert_eq!(money(i64::MIN),"-9 223 372 036 854 775 808");
  for key in ["coins_label","gems_label"]{let p=part(key);let l=p.label.as_ref().unwrap();for v in [0,100165,101613,1001651620000,i64::MAX,i64::MIN]{let value=money(v);let z=fitted_size(l,&value,p.rect[2]);let width=value.chars().map(|c|l.advance[&c]).sum::<f32>()*z*l.locale_scale;assert!(z>0.&&z<=l.font_size);assert!(width<=p.rect[2]+0.01);}}
 }
}
''',encoding="utf-8")
p=R/"src/original_map.rs";s=p.read_text(encoding="utf-8")
start=s.index("fn header(c:&mut Commands,")
end=s.index("\npub fn draw(",start)
s=s[:start]+s[end:]
s=replace(s," header(c,p,s,profile);"," crate::original_top_panel::draw(c,p,s,profile,true);")
p.write_text(s,encoding="utf-8")
p=R/"src/menu_fidelity.rs";s=p.read_text(encoding="utf-8")
signature="pub fn header(c:&mut Commands,root:Entity,server:&AssetServer,p:&Profile,s:Screen){"
s=replace(s,signature,signature+"""
 if s==Screen::Forge{return;}
 if matches!(s,Screen::Home|Screen::Shop|Screen::Inventory|Screen::Settings|Screen::Map){
  crate::original_top_panel::draw(c,root,server,p,false);return;
 }""")
p.write_text(s,encoding="utf-8")
# Forge uses its own Back action; never mount the shared menu wheel or shade.
p=R/"src/original_scroll.rs";s=p.read_text(encoding="utf-8")
s=replace(s,"fn eligible(s:Screen)->bool{!matches!(s,Screen::Fight|","fn eligible(s:Screen)->bool{!matches!(s,Screen::Forge|Screen::Fight|")
p.write_text(s,encoding="utf-8")
p=R/"src/lib.rs";s=p.read_text(encoding="utf-8")
s=replace(s,"mod original_map;","mod original_map;\nmod original_top_panel;")
p.write_text(s,encoding="utf-8")
report={"source_scene":scene,"catalog_sha256":sha(D/"original_ui_catalog.json"),
 "retained_scene_sha256":retained_sha,"original_apk_scene_verification":apk_scene_verification,
 "source_node_ids":identities,"original_background_sha256":sha(R/"assets"/bg),
 "sprite_sha256":{k:sha(R/"assets"/p["file"]) for k,p in parts.items() if p.get("file")},
 "font_bindings":{k:p["label"] for k,p in parts.items() if p.get("label")},
 "reference_canvas":[2730,1536],"header_widths":widths,"money_widths":money,
 "max_level_reference_layout":max_layout,
 "screens":["Home","Map","Shop","Inventory","Settings"],
 "forge_excluded":True,
 "limitations":["Existing recovered Unity group sizing adapter retained; native MenuMoneyPanel runtime layout not yet verified.",
 "Non-max XP value and AddMoney local action retain existing behavior.",
 "Safe-area viewport fitting retained; exact original CanvasScaler and on-device pixel comparison pending."]}
(R/"analysis/original_top_panel_report.json").write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
print("Original shared TopPanel: verified source node identities, original sprites, source font metrics and common menu renderer.")
