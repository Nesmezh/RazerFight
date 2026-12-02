//! Source RectTransform geometry recovered directly from RazerFight's Unity data.
//! Runtime money grouping and offline settings slots remain explicit adaptations.
use bevy::prelude::*;
use serde::Deserialize;
use std::{collections::BTreeMap,sync::OnceLock};
use crate::{campaign::Screen,menu::{Act,OriginalIcon},profile::Profile};
#[derive(Deserialize)]struct Binding{rect:[f32;4]}
#[derive(Deserialize)]struct MapArt{file:String,size:[f32;2]}
#[derive(Deserialize)]struct Source{bindings:BTreeMap<String,Binding>,maps:Vec<MapArt>}
fn data()->&'static Source{static DATA:OnceLock<Source>=OnceLock::new();DATA.get_or_init(||serde_json::from_str(include_str!("../assets/data/ui20_fidelity16.json")).expect("source interface geometry"))}
fn rect(id:&str)->[f32;4]{data().bindings[id].rect}
fn node(r:[f32;4])->Node{crate::control_layout::node(r)}
fn attach(c:&mut Commands,p:Entity,e:Entity){c.entity(p).add_child(e);}
fn art(c:&mut Commands,p:Entity,s:&AssetServer,name:&str,r:[f32;4]){let e=c.spawn((node(r),ImageNode::new(s.load(format!("original_ui/{name}.png"))),bevy::ui::FocusPolicy::Pass)).id();attach(c,p,e);}
fn group(c:&mut Commands,p:Entity,r:[f32;4])->Entity{let e=c.spawn((node(r),bevy::ui::FocusPolicy::Pass)).id();attach(c,p,e);e}
fn text(c:&mut Commands,p:Entity,r:[f32;4],value:impl Into<String>,size:f32,color:Color){let mut n=node(r);n.align_items=AlignItems::Center;n.justify_content=JustifyContent::Center;let value=value.into();let e=c.spawn((n,bevy::ui::FocusPolicy::Pass)).id();attach(c,p,e);let fallback=c.spawn((Text::new(value.clone()),TextFont{font_size:size,..default()},TextColor(color),bevy::ui::FocusPolicy::Pass)).id();c.entity(e).add_child(fallback);if value.chars().any(|ch|ch.is_ascii_alphabetic()){let mobile=size<=13.;c.entity(e).insert(crate::tmp_text::Label::new(value,size,color,fallback,if mobile{"arial"}else{"utm"},mobile));}}
fn screen_title(s:Screen)->&'static str{match s{Screen::Home=>"DOJO",Screen::Tools=>"MOD TOOLS",Screen::Map=>"MAP",Screen::Shop=>"SHOP",Screen::Inventory=>"PROFILE",Screen::Forge=>"FORGE",Screen::Settings=>"SETTINGS",Screen::ArenaSelect=>"ARENAS",Screen::MagicLab=>"MAGIC LAB",Screen::Editor=>"EDITOR",Screen::Achievements=>"ACHIEVEMENTS",Screen::Perks=>"PERKS",Screen::Results=>"RESULTS",_=>"RAZERFIGHT"}}
/// Original header is 192 of 1536 source units. Title and level layout use
/// source dimensions; currency groups have zero serialized size and are fitted.
pub fn header(c:&mut Commands,root:Entity,server:&AssetServer,p:&Profile,s:Screen){
 let height=rect("header")[3];let bar=c.spawn((Node{width:Val::Percent(100.),height:Val::Percent(height*100.),flex_shrink:0.,..default()},ImageNode::new(server.load("original_ui/TopPanel.Top_Panel.png")),bevy::ui::FocusPolicy::Pass)).id();attach(c,root,bar);
 let [x,_,w,_]=rect("scene_title");let title=group(c,bar,[x,0.0,w,1.]);art(c,title,server,"TopPanel.plank",[0.,0.,1.,0.844]);
 let [tx,ty,tw,th]=rect("scene_title_text");text(c,title,[tx+0.12,ty*0.844,tw-0.24,th*0.844],screen_title(s),14.,Color::WHITE);
 let back=c.spawn((Button,OriginalIcon,Act::Go(Screen::Home),node([0.0,0.10,0.16,0.64]),ImageNode::new(server.load("original_ui/MenuButtons.Dojo_normal.png")))).id();attach(c,title,back);
 // The source ExperiencePanel overlaps SceneTitlePanel in its closed state.
 // Fit the whole group after the title, preserving its internal geometry.
 let level=group(c,bar,[0.25,0.,rect("xp_group")[2],1.]);
 art(c,level,server,"TopPanel.level",rect("level_icon"));text(c,level,rect("level_text"),p.level.to_string(),18.,Color::WHITE);
 // XP thresholds are not cumulative in the recovered data. Do not invent a
 // level-progress percentage; display the actual saved XP in the source region.
 let [bx,by,bw,bh]=rect("xp_bar");art(c,level,server,"TopPanel.level_bar_Empty_short",[bx,by,bw,bh]);text(c,level,[bx,by+bh,bw,0.32],p.xp.to_string(),fit_number(p.xp,10.),Color::WHITE);
 for (x,icon,icon_id,label_id,value) in [(0.56,"TopPanel.gold","coin_icon","coin_text",p.money),(0.76,"TopPanel.ruby","gem_icon","gem_text",p.gems)]{let e=group(c,bar,[x,0.,360./2730.,1.]);art(c,e,server,icon,rect(icon_id));text(c,e,rect(label_id),value.to_string(),fit_number(value,18.),Color::WHITE);}
}
fn fit_number(n:i64,normal:f32)->f32{let len=n.to_string().len().max(1) as f32;normal.min(104./len).max(5.)}
/// Three source scroll strips, not a single stretched dialog texture.
pub fn home_scroll(c:&mut Commands,p:Entity,s:&AssetServer){let paper=group(c,p,rect("nav_paper"));for (id,name) in [("nav_left","CommonScrolls.Paper_left"),("nav_center","CommonScrolls.Roll_MAP"),("nav_right","CommonScrolls.Paper_right")]{art(c,paper,s,name,rect(id));}}
#[derive(Deserialize)]struct WheelPart{sprite:String,rect:[f32;4],flip_x:bool}
#[derive(Deserialize)]struct Wheel{reference_canvas:[f32;2],wheel_size:[f32;2],parts:Vec<WheelPart>,button_rect:[f32;4],label_rect:[f32;4],open_y:f32}
/// Original scroll wheel and original RectTransform child sizes. The local
/// open/closed state replaces the unrecovered Unity menu animator.
pub fn menu_wheel(c:&mut Commands,p:Entity,server:&AssetServer,open:bool){
 static W:OnceLock<Wheel>=OnceLock::new();let d=W.get_or_init(||serde_json::from_str(include_str!("../assets/data/original_menu_wheel.json")).expect("source menu wheel"));
 let [w,h]=d.wheel_size;let [cw,ch]=d.reference_canvas;let y=if open{d.open_y}else{rect("header")[3]};let wheel=c.spawn((node([0.,y,w/cw,h/ch]),GlobalZIndex(23),bevy::ui::FocusPolicy::Pass)).id();attach(c,p,wheel);
 for part in &d.parts{let e=c.spawn((node(part.rect),ImageNode{flip_x:part.flip_x,..ImageNode::new(server.load(format!("original_ui/{}.png",part.sprite)))},bevy::ui::FocusPolicy::Pass)).id();attach(c,wheel,e);}
 let e=c.spawn((Button,OriginalIcon,Act::ToggleMenu,node(d.button_rect))).id();attach(c,wheel,e);text(c,e,d.label_rect,"MENU",15.,Color::srgb(0.18,0.10,0.05));
}
#[derive(Deserialize)]struct Ui2Layout{bindings:BTreeMap<String,Binding>,cell_size:[f32;2],bottom_cell_size:[f32;2],bottom_panel_size:[f32;2]}
fn ui2()->&'static Ui2Layout{static D:OnceLock<Ui2Layout>=OnceLock::new();D.get_or_init(||serde_json::from_str(include_str!("../assets/data/original_ui2_layout.json")).expect("source UI2 geometry"))}
pub fn source_rect(id:&str)->[f32;4]{ui2().bindings[id].rect}
pub fn shop_cell_aspect()->f32{let [w,h]=ui2().cell_size;w/h}
pub fn shop_tab_ratio()->f32{ui2().bottom_cell_size[1]/ui2().bottom_panel_size[1]}
fn source_button(c:&mut Commands,p:Entity,s:&AssetServer,r:[f32;4],skin:&str,value:&str,action:Act){let e=c.spawn((Button,OriginalIcon,action,node(r),crate::menu_source::skin(s,skin))).id();attach(c,p,e);text(c,e,[0.,0.,1.,1.],value,15.,if skin=="CommonButtons.BtnWhite"{Color::srgb(0.18,0.10,0.05)}else{Color::WHITE});}
/// Original SettingsDialog scroll, source RectTransforms and native button handlers.
/// Offline-only extensions are on the separate More page.
pub fn original_settings(c:&mut Commands,p:Entity,s:&AssetServer,profile:&Profile){crate::source_ui::settings(c,p,s,profile);}
/// Original source paper strips and horizontal roller geometry in the shop.
pub fn shop_paper(c:&mut Commands,p:Entity,s:&AssetServer){
 for (id,name) in [("shop_scroll_paper","CommonScrolls.Roll_MAP"),("shop_scroll_left","CommonScrolls.Paper_left"),("shop_scroll_right","CommonScrolls.Paper_right")]{art(c,p,s,name,source_rect(id));}
 for (slot,center,left,right) in [("shop_roll_top","shop_roll_top_center","shop_roll_top_left","shop_roll_top_right"),("shop_roll_bottom","shop_roll_bottom_center","shop_roll_bottom_left","shop_roll_bottom_right")]{let e=group(c,p,source_rect(slot));art(c,e,s,"CommonScrolls.Roll_center",source_rect(center));art(c,e,s,"CommonScrolls.Roll_left",source_rect(left));let mut r=source_rect(right);r[0]-=r[2];let cap=c.spawn((node(r),ImageNode{flip_x:true,..ImageNode::new(s.load("original_ui/CommonScrolls.Roll_left.png"))},bevy::ui::FocusPolicy::Pass)).id();attach(c,e,cap);}
}
/// Map panel and the source lamp template. Dynamic lamp placement across the
/// recovered ten pages is native; the Unity scroll animator is not executed.
pub fn map_lamps(c:&mut Commands,p:Entity,s:&AssetServer,page:usize,name:&str){
 art(c,p,s,"RaidMap.map_shadow",source_rect("map_shadow"));
 let mut r=source_rect("map_location");r[0]=0.5-r[2]/2.;text(c,p,r,name,15.,Color::WHITE);
 let [_,y,w,h]=source_rect("map_lamp");let gap=w*0.42;let total=10.*w+9.*gap;
 for i in 0..10{let e=c.spawn((Button,OriginalIcon,Act::MapPage(i),node([0.5-total/2.+i as f32*(w+gap),y,w,h]),ImageNode{color:if i==page{Color::WHITE}else{Color::srgba(0.55,0.48,0.35,0.65)},..ImageNode::new(s.load("original_ui/MiscSprites.bulb.png"))})).id();attach(c,p,e);}
 source_button(c,p,s,[0.81,0.895,0.17,0.09],"CommonButtons.BtnDark","Fights",Act::MapImage);
}
fn setting(c:&mut Commands,p:Entity,s:&AssetServer,id:&str,icon_id:&str,text_id:&str,art_name:&str,value:String,action:Act){
 let e=c.spawn((Button,OriginalIcon,action,node(rect(id)))).id();attach(c,p,e);art(c,e,s,art_name,rect(icon_id));text(c,e,rect(text_id),value,18.,Color::srgb(0.18,0.10,0.05));
}
fn custom(c:&mut Commands,p:Entity,s:&AssetServer,id:&str,value:&str,action:Act){let e=c.spawn((Button,OriginalIcon,action,node(rect(id)),crate::menu_source::skin(s,"CommonButtons.BtnDark"))).id();attach(c,p,e);text(c,e,[0.,0.,1.,1.],value,15.,Color::WHITE);}
pub fn settings_controls(c:&mut Commands,p:Entity,s:&AssetServer,profile:&Profile){
 setting(c,p,s,"music_button","music_icon","music_text",if profile.music{"SettingsButtons.music"}else{"SettingsButtons.music_off"},format!("Music: {}",if profile.music{"ON"}else{"OFF"}),Act::Music);
 setting(c,p,s,"sound_button","sound_icon","sound_text",if profile.sound{"SettingsButtons.sound"}else{"SettingsButtons.sound_off"},format!("Sound: {}",if profile.sound{"ON"}else{"OFF"}),Act::Sound);
 // Offline-only extensions occupy the unused social/language/support slots.
 let fps=group(c,p,rect("fps_slot"));text(c,fps,[0.,0.,1.,0.34],"FPS · Physics 120 Hz",13.,Color::srgb(0.18,0.10,0.05));
 for (x,hz) in [(0.,60),(0.51,120)]{let e=c.spawn((Button,OriginalIcon,Act::Fps(hz),node([x,0.36,0.49,0.60]),crate::menu_source::skin(s,if profile.fps_limit==hz{"CommonButtons.BtnGreen"}else{"CommonButtons.BtnDark"}))).id();attach(c,fps,e);text(c,e,[0.,0.,1.,1.],format!("{hz} FPS"),14.,Color::WHITE);}
 let glow=c.spawn((Button,OriginalIcon,Act::Bloom,node([0.375,0.615,0.2344,0.105]),crate::menu_source::skin(s,"CommonButtons.BtnDark"))).id();attach(c,p,glow);text(c,glow,[0.,0.,1.,1.],format!("Bloom: {}",match profile.bloom_mode{1=>"Normal",2=>"High",_=>"Off"}),14.,Color::WHITE);
 // Motion Blur controls are a native settings extension, below Bloom.
 let blur=group(c,p,[0.26,0.735,0.48,0.15]);
 let value=crate::motion_blur::normalize_intensity(profile.motion_blur_percent);
 text(c,blur,[0.,0.,1.,0.38],format!("Motion Blur: {value}%"),15.,Color::srgb(0.18,0.10,0.05));
 for (x,w,label,action,active) in [(0.,0.24,"-10%",Act::MotionBlur(-10),value>0),(0.26,0.48,"Reset 100%",Act::MotionBlurReset,value!=100),(0.76,0.24,"+10%",Act::MotionBlur(10),value<200)]{
  let e=c.spawn((Button,OriginalIcon,action,node([x,0.40,w,0.60]),crate::menu_source::skin(s,"CommonButtons.BtnDark"))).id();attach(c,blur,e);text(c,e,[0.,0.,1.,1.],label,13.,if active{Color::WHITE}else{Color::srgb(0.60,0.60,0.60)});
 }
 custom(c,p,s,"controls_slot","Настройка управления",Act::Go(Screen::ControlSettings));custom(c,p,s,"save_slot","Сохранения",Act::Go(Screen::SaveSettings));custom(c,p,s,"back_slot","Back",Act::SettingsAdvanced(false));
 let tools=c.spawn((Button,OriginalIcon,Act::Go(Screen::Tools),node([0.79,0.76,0.18,0.10]),crate::menu_source::skin(s,"CommonButtons.BtnDark"))).id();attach(c,p,tools);text(c,tools,[0.,0.,1.,1.],"Mod tools",14.,Color::WHITE);
}
#[derive(Component)]pub struct MapViewport;
#[derive(Component)]pub struct MapFit(pub f32);
pub fn map_art(page:usize)->(&'static str,f32){let m=&data().maps[page%data().maps.len()];(&m.file,m.size[0]/m.size[1])}
fn fit(w:f32,h:f32,aspect:f32)->(f32,f32){if w<=0.||h<=0.||aspect<=0.{return (0.,0.);}let width=w.min(h*aspect);(width/w,width/aspect/h)}
/// Both the texture and its hit regions share this fitted image parent.
/// ComputedNode is measured in physical pixels: ratios are DPI independent.
pub fn fit_map(view:Query<&ComputedNode,With<MapViewport>>,mut maps:Query<(&MapFit,&mut Node)>){let Ok(view)=view.single()else{return};let size=view.size();if size.min_element()<=0.{return;}for (m,mut n) in &mut maps{let (w,h)=fit(size.x,size.y,m.0);let width=Val::Percent(w*100.);let height=Val::Percent(h*100.);if n.width!=width{n.width=width;}if n.height!=height{n.height=height;}}}
#[cfg(test)]mod tests{use super::*;#[test]fn map_preserves_ratio(){for i in 0..10{let (_,a)=map_art(i);for (w,h) in [(640.,360.),(640.,480.),(2400.,1080.),(320.,200.)]{let (x,y)=fit(w,h,a);assert!(x<=1.&&y<=1.);assert!((w*x/(h*y)-a).abs()<0.00001);}}}#[test]fn money_never_overflows_number_budget(){assert!(fit_number(1001650000000,18.)<18.);assert!(fit_number(1,18.)==18.);}}
