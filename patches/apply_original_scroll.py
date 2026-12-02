#!/usr/bin/env python3
"""Shared menu built from the original MainMenu prefab and responsive viewport."""
import hashlib,json,os,zipfile,sys
from pathlib import Path
R=Path(os.environ.get("PROJECT_DIR",".")).resolve()
A=R/"assets"
def patch(path,old,new):
 p=R/path;s=p.read_text(encoding="utf-8")
 assert s.count(old)==1,(path,old[:150],s.count(old))
 p.write_text(s.replace(old,new,1),encoding="utf-8")
D=json.loads((A/"data/original_ui_catalog.json").read_text())
scene="ce025dc403a264824958785cdd7f8955";sc=D["scenes"][scene]
nodes={n["path_id"]:n for n in sc["nodes"]}
def rect(i,root,dim):
 if i==root:return [0,0,*dim]
 n=nodes[i];x,y,w,h=rect(n["parent"][1],root,dim)
 a,b,p,s,v=[n[k] for k in ("anchor_min","anchor_max","anchored_position","size_delta","pivot")]
 nw=w*(b[0]-a[0])+s[0];nh=h*(b[1]-a[1])+s[1]
 return [x+w*(a[0]+(b[0]-a[0])*v[0])+p[0]-nw*v[0],y+h*(1-a[1]-(b[1]-a[1])*v[1])-p[1]-nh*(1-v[1]),nw,nh]
dim=nodes[215]["size_delta"];parts={}
for key,i in [("paper_left",235),("paper_center",232),("paper_right",228),("dojo",296),("map",290),("shop",268),("profile",292),("settings",298),("wheel_left",210),("wheel_center",205),("wheel_right",226),("wheel_label",218),("wheel_button",309)]:
 n=nodes[i];img=next((c["image"] for c in n["components"] if (c.get("image") or {}).get("file")),None)
 label=next((c["label"] for c in n["components"] if c.get("label")),None)
 p={"rect":rect(i,215,dim),"file":img["file"] if img else None,"flip":n["local_scale"][0]<0,"label":label,"source":sc["source"],"path_id":i}
 if p["file"]:assert (A/p["file"]).is_file(),p["file"]
 parts[key]=p
shade=next(c["image"]["color"][3] for c in nodes[225]["components"] if c.get("image"))
data={"canvas":D["reference_canvas"],"top":-nodes[215]["anchored_position"][1],"paper_height":dim[1],"wheel_height":nodes[211]["size_delta"][1],"width":dim[0],"dim":shade,"parts":parts}
(A/"data/original_menu_scroll.json").write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding="utf-8")
# Preserve exact MenuScroll controller bytes for subsequent IL2CPP field/curve recovery.
sys.path.insert(0,str(R/"tools"))
from serial import objects
with zipfile.ZipFile(R/"source_data/original_ui_scene_files.zip") as z:
 raw=z.read(sc["source"]);assert hashlib.sha256(raw).hexdigest()==sc["sha256"]
 pid=next(c["path_id"] for c in nodes[215]["components"] if c.get("script")=="MenuScroll")
 controller=next(d for i,cl,d in objects(raw) if i==pid and cl==114)
 report={"source":sc["source"],"source_sha256":sc["sha256"],"menu_scroll_path_id":pid,"controller_sha256":hashlib.sha256(controller).hexdigest(),"controller_bytes_hex":controller.hex(),"source_parts":{k:v["path_id"] for k,v in parts.items()},"geometry":{k:v for k,v in data.items() if k!="parts"},"motion":{"state":"reconstructed reversible smoothstep, not original native curve","opening_seconds":0.32,"closing_seconds":0.26},"viewport":{"reference":D["reference_canvas"],"preserve_aspect":True,"android_cutout":"native window insets when available; zero on unsupported API","limitations":"No Android hardware verification; combat controls retain existing screen-relative layout"}}
(R/"analysis/original_menu_scroll_report.json").write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
# Default closed on every navigation. The persistent animation does not trigger a screen rebuild.
patch("src/campaign.rs","menu_open:true","menu_open:false")
patch("src/campaign.rs","self.screen=s;if s==Screen::Map{self.menu_open=false;}","self.screen=s;self.menu_open=false;")
patch("src/menu.rs","Act::ToggleMenu=>{s.menu_open=!s.menu_open;s.dirty=true;}","Act::ToggleMenu=>{s.menu_open=!s.menu_open;}")
patch("src/menu.rs","if s.menu_open{nav(&mut cmd,root,&server,&s);}return;","return;")
patch("src/menu.rs","if matches!(s.screen,Screen::Home|Screen::Shop|Screen::Inventory|Screen::Forge|Screen::Map|Screen::Settings){nav(&mut cmd,root,&server,&s);}","")
patch("src/menu.rs","q:Query<(&Interaction,&Act),(Changed<Interaction>,With<Button>)>","q:Query<(&Interaction,&Act,Option<&crate::original_scroll::ScrollAction>),(Changed<Interaction>,With<Button>)>")
patch("src/menu.rs","mut preview:ResMut<crate::menu_preview::Preview>){if matches!(s.screen","mut preview:ResMut<crate::menu_preview::Preview>,scroll:Res<crate::original_scroll::Motion>){if matches!(s.screen")
patch("src/menu.rs","for (interaction,a) in &q{if *interaction!=Interaction::Pressed{continue}","for (interaction,a,scroll_button) in &q{if *interaction!=Interaction::Pressed{continue}if scroll_button.is_some()&&!matches!(a,Act::ToggleMenu)&&!s.menu_open{continue;}if scroll_button.is_none()&&(s.menu_open||scroll.blocks_content()){continue;}")
patch("src/menu.rs","if keys.just_pressed(KeyCode::Escape)||ctr.exit{ctr.exit=false;","if keys.just_pressed(KeyCode::Escape)||ctr.exit{ctr.exit=false;if s.menu_open{s.menu_open=false;return;}")
# Old navigation must not draw a competing wheel. Keep the data and font bindings intact.
p=R/"src/original_map.rs";s=p.read_text(encoding="utf-8")
a=s.index(' let wheel=group(c,p,absolute(part("wheel").rect));');b=s.index("\n}",a)
s=s[:a]+s[b:]
# Source plane fits into the region left of the original right-side card.
s=s.replace("profile:&Profile){\n c.entity(p).insert(BackgroundColor", "profile:&Profile,viewport:&crate::original_scroll::Viewport){\n c.entity(p).insert(BackgroundColor",1)
old=" let map=centered(c,p,1298.);\n c.entity(map).insert(MapSwipeArea);"
new=""" let canvas_w=viewport.size.x/viewport.scale/UNIT;
 let card=part("card").rect;let reserved=(2730.-card[0]).max(card[2]);
 let available=(canvas_w-reserved).max(1.);
 let f=(available/2730.).min(1.);
 let map_w=2730.*f;let map_h=1298.*f;
 let map=group(c,p,absolute([(available-map_w)/2.,(1298.-map_h)/2.,map_w,map_h]));
 c.entity(map).insert(MapSwipeArea);"""
assert s.count(old)==1;s=s.replace(old,new)
old="absolute([cx-w/2.,cy-h/2.,w,h])";new="percent([(cx-w/2.)/2730.,(cy-h/2.)/1298.,w/2730.,h/1298.])"
assert s.count(old)==1;s=s.replace(old,new)
s=s.replace("text(c,button,absolute(data().label_rect),tr(content,&m.title).to_uppercase(),l.font_size,l.color,l.alignment,&l.font_binding);","let r=data().label_rect;text(c,button,percent([r[0]/w,r[1]/h,r[2]/w,r[3]/h]),tr(content,&m.title).to_uppercase(),l.font_size*f,l.color,l.alignment,&l.font_binding);")
s=s.replace(' art(c,map,s,"map_shadow",None);',' if let Some(file)=&part("map_shadow").file{let r=part("map_shadow").rect;img(c,map,s,percent([r[0]/2730.,r[1]/1300.,r[2]/2730.,r[3]/1300.]),file,false,None);}')
p.write_text(s,encoding="utf-8")
patch("src/menu.rs","saves:Res<crate::save_menu::Manager>){if !s.dirty","saves:Res<crate::save_menu::Manager>,viewport:Res<crate::original_scroll::Viewport>){if !s.dirty")
patch("src/menu.rs","crate::original_map::draw(&mut cmd,root,&server,&s,&c,&p);","crate::original_map::draw(&mut cmd,root,&server,&s,&c,&p,&viewport);")
patch("src/lib.rs","mod original_map;","mod original_map;\nmod original_scroll;")
patch("src/lib.rs",".init_resource::<menu_transition::Transition>()",".init_resource::<menu_transition::Transition>()\n        .init_resource::<original_scroll::Motion>()\n        .init_resource::<original_scroll::Viewport>()")
patch("src/lib.rs","menu_transition::scale,menu::draw,menu_fidelity::fit_map","original_scroll::viewport,menu::draw,original_scroll::fit_roots,original_scroll::mount,original_scroll::animate,menu_fidelity::fit_map")
# JNI uses the existing NativeActivity bridge; no dependency or external font.
p=R/"src/save_bridge.rs";s=p.read_text(encoding="utf-8")
s+='''
#[cfg(target_os="android")]
pub fn display_cutout()->Result<[f32;4],String>{
 with_activity(|env,a|{
  let window=env.call_method(a,"getWindow","()Landroid/view/Window;",&[])?.l()?;
  let view=env.call_method(&window,"getDecorView","()Landroid/view/View;",&[])?.l()?;
  let insets=env.call_method(&view,"getRootWindowInsets","()Landroid/view/WindowInsets;",&[])?.l()?;
  if insets.is_null(){return Ok([0.;4]);}
  let cutout=env.call_method(&insets,"getDisplayCutout","()Landroid/view/DisplayCutout;",&[])?.l()?;
  if cutout.is_null(){return Ok([0.;4]);}
  let mut result=[0.;4];for (i,method) in ["getSafeInsetLeft","getSafeInsetTop","getSafeInsetRight","getSafeInsetBottom"].iter().enumerate(){result[i]=env.call_method(&cutout,*method,"()I",&[])?.i()? as f32;}
  Ok(result)
 })
}
#[cfg(not(target_os="android"))]
pub fn display_cutout()->Result<[f32;4],String>{Ok([0.;4])}
'''
p.write_text(s,encoding="utf-8")
(R/"src/original_scroll.rs").write_text("//! Shared retractable menu. RectTransforms and artwork are original APK data.\n//! Motion is a reversible reconstruction until native MenuScroll timing is recovered.\nuse bevy::{prelude::*,time::Real,window::PrimaryWindow};\nuse serde::Deserialize;\nuse std::{collections::BTreeMap,sync::OnceLock};\nuse crate::{campaign::{Screen,Session},menu::{Act,OriginalIcon,IconSkin,MenuRoot},content::Content};\nconst UNIT:f32=360./1536.;\n#[derive(Deserialize)]struct Label{font_size:f32,color:[f32;4]}\n#[derive(Deserialize)]struct Part{rect:[f32;4],file:Option<String>,flip:bool,label:Option<Label>}\n#[derive(Deserialize)]struct Data{canvas:[f32;2],top:f32,paper_height:f32,wheel_height:f32,width:f32,dim:f32,parts:BTreeMap<String,Part>}\nfn data()->&'static Data{static D:OnceLock<Data>=OnceLock::new();D.get_or_init(||serde_json::from_str(include_str!(\"../assets/data/original_menu_scroll.json\")).expect(\"original MenuScroll geometry\"))}\nfn part(k:&str)->&'static Part{&data().parts[k]}\nfn px(v:f32)->Val{Val::Px(v*UNIT)}\nfn absolute([x,y,w,h]:[f32;4])->Node{Node{position_type:PositionType::Absolute,left:px(x),top:px(y),width:px(w),height:px(h),..default()}}\n#[derive(Component)]pub struct ScrollPanel;\n#[derive(Component)]pub struct ScrollShade;\n#[derive(Component)]pub struct ScrollAction;\n#[derive(Resource,Default)]pub struct Motion{screen:Option<Screen>,progress:f32}\nimpl Motion{pub fn blocks_content(&self)->bool{self.progress>0.001}}\nfn eligible(s:Screen)->bool{!matches!(s,Screen::Fight|Screen::Pause|Screen::Dialog|Screen::Results|Screen::SaveSettings|Screen::ControlSettings)}\nfn approach(v:f32,target:bool,dt:f32)->f32{let duration=if target{0.32}else{0.26};if target{(v+dt.max(0.)/duration).min(1.)}else{(v-dt.max(0.)/duration).max(0.)}}\nfn eased(v:f32)->f32{let v=v.clamp(0.,1.);v*v*(3.-2.*v)}\nfn attach(c:&mut Commands,p:Entity,e:Entity){c.entity(p).add_child(e);}\nfn art(c:&mut Commands,p:Entity,s:&AssetServer,k:&str){\n let a=part(k);let Some(file)=&a.file else{return};\n let e=c.spawn((absolute(a.rect),ImageNode{flip_x:a.flip,..ImageNode::new(s.load(file.clone()))},bevy::ui::FocusPolicy::Pass)).id();attach(c,p,e);\n}\npub fn mount(mut c:Commands,roots:Query<Entity,Added<MenuRoot>>,s:Res<Session>,server:Res<AssetServer>,content:Res<Content>,motion:Res<Motion>){\n if !eligible(s.screen){return;}\n let d=data();\n for root in &roots{\n  let shade=c.spawn((ScrollShade,Node{position_type:PositionType::Absolute,left:Val::Px(0.),right:Val::Px(0.),top:px(192.),bottom:Val::Px(0.),..default()},BackgroundColor(Color::srgba(0.,0.,0.,0.)),GlobalZIndex(23),bevy::ui::FocusPolicy::Block,Visibility::Hidden)).id();attach(&mut c,root,shade);\n  let frame=c.spawn((Node{position_type:PositionType::Absolute,left:Val::Px(0.),top:px(d.top),bottom:Val::Px(0.),width:px(d.width),overflow:Overflow::clip(),..default()},GlobalZIndex(24),bevy::ui::FocusPolicy::Pass)).id();attach(&mut c,root,frame);\n  let t=if motion.screen==Some(s.screen){eased(motion.progress)}else{0.};\n  let panel=c.spawn((ScrollPanel,absolute([0.,-d.paper_height*(1.-t),d.width,d.paper_height+d.wheel_height]),bevy::ui::FocusPolicy::Pass)).id();attach(&mut c,frame,panel);\n  for k in [\"paper_left\",\"paper_center\",\"paper_right\"]{art(&mut c,panel,&server,k);}\n  for (key,name,screen) in [(\"dojo\",\"Dojo\",Screen::Home),(\"map\",\"Map\",Screen::Map),(\"shop\",\"Shop\",Screen::Shop),(\"profile\",\"Profile\",Screen::Inventory),(\"settings\",\"Settings\",Screen::Settings)]{\n   let a=part(key);let active=s.screen==screen||screen==Screen::Shop&&s.screen==Screen::Forge;\n   let normal=format!(\"MenuButtons.{name}_{}\",if active{\"active\"}else{\"normal\"});\n   let pressed=format!(\"MenuButtons.{name}_{}\",if name==\"Settings\"{\"active\"}else{\"pushed\"});\n   let e=c.spawn((Button,OriginalIcon,ScrollAction,Act::Go(screen),absolute(a.rect),ImageNode::new(server.load(format!(\"original_ui/{normal}.png\"))),IconSkin{normal,pressed})).id();attach(&mut c,panel,e);\n  }\n  for k in [\"wheel_left\",\"wheel_center\",\"wheel_right\"]{art(&mut c,panel,&server,k);}\n  let a=part(\"wheel_button\");let b=c.spawn((Button,OriginalIcon,ScrollAction,Act::ToggleMenu,absolute(a.rect),BackgroundColor(Color::NONE))).id();attach(&mut c,panel,b);\n  let a=part(\"wheel_label\");let l=a.label.as_ref().unwrap();\n  let mut n=absolute(a.rect);n.align_items=AlignItems::Center;n.justify_content=JustifyContent::Center;\n  let e=c.spawn((n,bevy::ui::FocusPolicy::Pass)).id();attach(&mut c,panel,e);\n  c.entity(e).with_child((Text::new(content.tr(\"menu\")),TextFont{font_size:l.font_size*UNIT,..default()},crate::fonts::SourceFont::new(\"ce025dc403a264824958785cdd7f8955:218\",Some(l.font_size*UNIT)),TextColor(Color::srgba(l.color[0],l.color[1],l.color[2],l.color[3])),bevy::ui::FocusPolicy::Pass));\n }\n}\npub fn animate(mut s:ResMut<Session>,time:Res<Time<Real>>,mut m:ResMut<Motion>,mut panels:Query<&mut Node,With<ScrollPanel>>,mut shades:Query<(&mut BackgroundColor,&mut Visibility),With<ScrollShade>>){\n if m.screen!=Some(s.screen){m.screen=Some(s.screen);m.progress=0.;if s.menu_open{s.menu_open=false;}}\n if !eligible(s.screen){m.progress=0.;if s.menu_open{s.menu_open=false;}}\n m.progress=approach(m.progress,s.menu_open,time.delta_secs());\n let t=eased(m.progress);let d=data();\n for mut n in &mut panels{n.top=px(-d.paper_height*(1.-t));}\n for (mut bg,mut vis) in &mut shades{bg.0=Color::srgba(0.,0.,0.,d.dim*t);*vis=if t>0.001{Visibility::Inherited}else{Visibility::Hidden};}\n}\n// Use the usable landscape viewport, not a hardcoded model or resolution.\n#[derive(Resource,Clone,Copy)]pub struct Viewport{pub size:Vec2,pub scale:f32,pub insets:[f32;4]}\nimpl Default for Viewport{fn default()->Self{Self{size:Vec2::new(640.,360.),scale:1.,insets:[0.;4]}}}\nfn fit(width:f32,height:f32)->f32{(height/360.).min(width/(2730.*UNIT)).max(0.01)}\npub fn viewport(windows:Query<&Window,With<PrimaryWindow>>,mut scale:ResMut<UiScale>,mut v:ResMut<Viewport>,mut s:ResMut<Session>,mut ticks:Local<u32>,mut cached:Local<[f32;4]>){\n let Ok(w)=windows.single()else{return};let width=w.width();let height=w.height();if width<=0.||height<=0.{return;}\n *ticks=ticks.wrapping_add(1);if *ticks==1||*ticks%60==0{*cached=crate::save_bridge::display_cutout().unwrap_or([0.;4]).map(|n|n/w.scale_factor() as f32);}\n let mut a=*cached;for (i,n) in a.iter_mut().enumerate(){*n=if n.is_finite(){n.clamp(0.,if i%2==0{width*0.2}else{height*0.2})}else{0.};}\n let size=Vec2::new(width-a[0]-a[2],height-a[1]-a[3]);let next=fit(size.x,size.y);\n if (scale.0-next).abs()>0.0001{scale.0=next;}\n if v.size.distance(size)>0.1||(v.scale-next).abs()>0.0001||v.insets!=a{*v=Viewport{size,scale:next,insets:a};s.dirty=true;}\n}\npub fn fit_roots(v:Res<Viewport>,mut q:Query<&mut Node,With<MenuRoot>>){for mut n in &mut q{\n let a=v.insets.map(|x|x/v.scale);\n n.left=Val::Px(a[0]);n.top=Val::Px(a[1]);n.right=Val::Px(a[2]);n.bottom=Val::Px(a[3]);n.width=Val::Px(v.size.x/v.scale);n.height=Val::Px(v.size.y/v.scale);\n}}\n#[cfg(test)]mod tests{use super::*;\n #[test]fn closed_default_and_reversible_motion(){assert!(!Session::default().menu_open);assert_eq!(approach(0.,false,1.),0.);let p=approach(0.,true,0.12);assert!(p>0.&&p<1.);assert!(approach(p,false,0.05)<p);assert_eq!(approach(p,true,1.),1.);assert_eq!(approach(1.,false,1.),0.);}\n #[test]fn all_screen_changes_close_menu(){for screen in [Screen::Home,Screen::Map,Screen::Shop,Screen::Inventory,Screen::Forge,Screen::Settings,Screen::Tools]{let mut s=Session::default();s.menu_open=true;s.go(screen);assert!(!s.menu_open);}}\n #[test]fn common_aspect_ratios_fit(){for (w,h) in [(640.,360.),(720.,360.),(780.,360.),(800.,360.),(840.,360.),(480.,360.),(320.,568.),(1920.,1080.)]{let z=fit(w,h);assert!(2730.*UNIT*z<=w+0.001);assert!(360.*z<=h+0.001);}}\n #[test]fn original_scroll_geometry(){let d=data();assert_eq!(d.canvas,[2730.,1536.]);assert_eq!(d.paper_height,1240.);assert_eq!(d.wheel_height,114.);assert!(d.top+d.paper_height+d.wheel_height<=1536.);assert!((d.dim-0.4980392).abs()<0.0001);for k in [\"dojo\",\"map\",\"shop\",\"profile\",\"settings\",\"paper_left\",\"paper_center\",\"paper_right\",\"wheel_left\",\"wheel_center\",\"wheel_right\"]{assert!(part(k).file.is_some(),\"{k}\");}}\n}\n",encoding="utf-8")
print("Original shared scroll installed; original controller retained; responsive viewport enabled")
