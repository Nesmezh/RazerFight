//! Additional source-derived menu geometry. Unity dynamic layout/animator state
//! is not encoded by RectTransform alone. Closed prefab coordinates are not
//! blindly used as the positions of open panels.
use bevy::prelude::*;
use serde::Deserialize;
use std::{collections::BTreeMap,sync::OnceLock};
use crate::{menu::{Act,OriginalIcon},profile::Profile,campaign::Screen};
#[derive(Deserialize)]struct Binding{rect:[f32;4],size_delta:[f32;2]}
#[derive(Deserialize)]struct Data{reference_canvas:[f32;2],bindings:BTreeMap<String,Binding>}
fn data()->&'static Data{static D:OnceLock<Data>=OnceLock::new();D.get_or_init(||serde_json::from_str(include_str!("../assets/data/ui20_source_geometry.json")).expect("original UI geometry"))}
pub fn percent_rect(id:&str)->[f32;4]{data().bindings[id].rect.map(|v|v*100.)}
fn size(id:&str)->[f32;2]{let d=data();let [w,h]=d.bindings[id].size_delta;[w/d.reference_canvas[0]*100.,h/d.reference_canvas[1]*100.]}
fn rect([x,y,w,h]:[f32;4])->Node{Node{position_type:PositionType::Absolute,left:Val::Percent(x),top:Val::Percent(y),width:Val::Percent(w),height:Val::Percent(h),..default()}}
fn image(c:&mut Commands,p:Entity,s:&AssetServer,name:&str,r:[f32;4]){let e=c.spawn((rect(r),ImageNode::new(s.load(format!("original_ui/{name}.png"))),bevy::ui::FocusPolicy::Pass)).id();c.entity(p).add_child(e);}
pub fn settings(c:&mut Commands,p:Entity,s:&AssetServer){for (id,name) in [("settings_top_stripe","DialogStripes.MW_stripe"),("settings_bottom_stripe","DialogStripes.MW_Bottomstripe")]{image(c,p,s,name,percent_rect(id));}}
/// Original pause artwork and source sizes; dynamic button group placement is
/// reconstructed centrally because the original runtime layout group is absent.
pub fn pause(c:&mut Commands,p:Entity,s:&AssetServer,profile:&Profile){
 let [w,h]=size("pause_buttons");let [iw,ih]=size("pause_icon");
 let top=40.;let [lw,lh]=size("pause_left");let [rw,rh]=size("pause_right");
 image(c,p,s,"FightPause.PauseLeft",[50.-lw,22.,lw,lh]);image(c,p,s,"FightPause.PauseRight",[50.,22.,rw,rh]);
 let mut n=rect([50.-w/2.,top,w,h]);n.justify_content=JustifyContent::SpaceEvenly;n.align_items=AlignItems::Center;
 let row=c.spawn(n).id();c.entity(p).add_child(row);
 for (art,a) in [("FightPause.home",Act::Go(Screen::Home)),(if profile.music{"FightPause.PauseMusic_on"}else{"FightPause.PauseMusic_off"},Act::Music),(if profile.sound{"FightPause.PauseSound_on"}else{"FightPause.PauseSound_off"},Act::Sound),("FightPause.play",Act::Resume)]{
  let e=c.spawn((Button,OriginalIcon,a,Node{width:Val::Percent(iw/w*100.),height:Val::Percent(ih/h*100.),flex_shrink:0.,..default()},ImageNode::new(s.load(format!("original_ui/{art}.png"))))).id();c.entity(row).add_child(e);
 }
}

#[derive(Deserialize)]struct RelativeTable{relative:[f32;4]}
/// Child table is resolved relative to its actual source panel, then fitted to the port panel.
pub fn table_rect(inventory:bool)->Node{static D:OnceLock<BTreeMap<String,RelativeTable>>=OnceLock::new();let d=D.get_or_init(||serde_json::from_str(include_str!("../assets/data/ui20_dynamic.json")).expect("table geometry"));let [x,y,w,h]=d[if inventory{"inventory"}else{"shop"}].relative.map(|n|100.*n);let top=y.max(12.);rect([x.max(2.),top,w.min(98.-x),h.min(94.-top)])}

/// Slice boundaries come from source Sprite.m_Border (left,bottom,right,top).
/// Stretch mode is a local choice until the original Image.type is recovered.
#[derive(Deserialize)]struct Slice{border:[f32;4]}
pub fn skin(server:&AssetServer,name:&str)->ImageNode{
 static S:OnceLock<BTreeMap<String,Slice>>=OnceLock::new();
 let slices=S.get_or_init(||serde_json::from_str(include_str!("../assets/data/ui20_slice.json")).expect("source sprite borders"));
 let image=ImageNode::new(server.load(format!("original_ui/{name}.png")));
 if let Some(s)=slices.get(name){let [left,bottom,right,top]=s.border;image.with_mode(bevy::ui::widget::NodeImageMode::Sliced(bevy::sprite::TextureSlicer{border:bevy::sprite::BorderRect{left,right,top,bottom},center_scale_mode:bevy::sprite::SliceScaleMode::Stretch,sides_scale_mode:bevy::sprite::SliceScaleMode::Stretch,max_corner_scale:1.}))}else{image}
}
