//! Source-derived geometry for the reconstructed native settings, pause and story screens.
//! Unresolved resource pointers and unsupported controllers are not replaced with fabricated art.
use bevy::prelude::*;
use serde::Deserialize;
use std::{collections::BTreeMap,sync::OnceLock};
use crate::{menu::{Act,OriginalIcon},campaign::Screen,profile::Profile,content::Content};
#[derive(Deserialize)]struct Picture{file:Option<String>,color:[f32;4],image_type:u32}
#[derive(Deserialize)]struct Label{text:String,translations:BTreeMap<String,String>,font_size:f32,alignment:usize,color:[f32;4]}
#[derive(Deserialize)]struct Element{id:i64,rect:[f32;4],flip_x:bool,flip_y:bool,image:Option<Picture>,label:Option<Label>,action:Option<String>}
fn plans()->&'static BTreeMap<String,Vec<Element>>{static P:OnceLock<BTreeMap<String,Vec<Element>>>=OnceLock::new();P.get_or_init(||serde_json::from_str(include_str!("../assets/data/original_ui3_plans.json")).expect("source UI3 plans"))}
fn color([r,g,b,a]:[f32;4])->Color{Color::srgba(r,g,b,a)}
fn node(r:[f32;4])->Node{crate::control_layout::node(r)}
fn add(c:&mut Commands,p:Entity,e:Entity){c.entity(p).add_child(e);}
fn draw(c:&mut Commands,p:Entity,s:&AssetServer,key:&str,profile:&Profile,story:Option<(&str,&str,&str)>){
 let list=&plans()[key];
 for e in list{
  if let Some(img)=&e.image{
   let mut file=img.file.as_deref();
   if key=="settings"{if e.id==113&&!profile.music{file=Some("original_ui/SettingsButtons.music_off.png");}if e.id==108&&!profile.sound{file=Some("original_ui/SettingsButtons.sound_off.png");}}
   let child=if let Some(file)=file{let mut image=if img.image_type==1&&file.starts_with("original_ui/"){crate::menu_source::skin(s,file.trim_start_matches("original_ui/").trim_end_matches(".png"))}else{ImageNode::new(s.load(file.to_owned()))};image.color=color(img.color);image.flip_x=e.flip_x;image.flip_y=e.flip_y;c.spawn((node(e.rect),image,bevy::ui::FocusPolicy::Pass)).id()}else{c.spawn((node(e.rect),BackgroundColor(color(img.color)),bevy::ui::FocusPolicy::Pass)).id()};add(c,p,child);
  }
  if let Some(l)=&e.label{
   let mut value=l.translations.get("eng").filter(|x|!x.is_empty()).unwrap_or(&l.text).clone();
   if let Some((title,body,button))=story{match e.id{50=>value=title.to_owned(),58=>value=body.to_owned(),74=>value=button.to_owned(),_=>{}}}
   if value.is_empty(){continue;}
   let mut n=node(e.rect);n.align_items=match l.alignment/3{0=>AlignItems::Start,2=>AlignItems::End,_=>AlignItems::Center};n.justify_content=match l.alignment%3{0=>JustifyContent::Start,2=>JustifyContent::End,_=>JustifyContent::Center};
   let group=c.spawn((n,bevy::ui::FocusPolicy::Pass)).id();add(c,p,group);
   // Native text renderer uses an original recovered font; per-prefab font pointers are not resolved yet.
   let text=c.spawn((Text::new(value),TextFont{font:s.load("fonts/AGOpusBold.ttf"),font_size:l.font_size*360./1536.,..default()},TextColor(color(l.color)),Node{max_width:Val::Percent(100.),max_height:Val::Percent(100.),..default()},bevy::ui::FocusPolicy::Pass)).id();add(c,group,text);
  }
 }
 for e in list{if let Some(a)=e.action.as_deref(){let action=match a{"home"=>Act::Go(Screen::Home),"music"=>Act::Music,"sound"=>Act::Sound,"resume"=>Act::Resume,"more"=>Act::SettingsAdvanced(true),"next"=>Act::Next,_=>continue};let child=c.spawn((Button,OriginalIcon,action,node(e.rect),BackgroundColor(Color::NONE))).id();add(c,p,child);}}
}
pub fn pause(c:&mut Commands,p:Entity,s:&AssetServer,profile:&Profile){draw(c,p,s,&format!("pause_{}{}",profile.music as u8,profile.sound as u8),profile,None);}
pub fn settings(c:&mut Commands,p:Entity,s:&AssetServer,profile:&Profile){let root=c.spawn((node([0.,0.,1.,1.]),GlobalZIndex(25))).id();add(c,p,root);draw(c,root,s,"settings",profile,None);}
pub fn story(c:&mut Commands,p:Entity,s:&AssetServer,profile:&Profile,content:&Content,speaker:&str,text:&str){let title=content.tr(speaker);let body=content.tr(text);let button=content.tr("dlgStoryBtnMore");draw(c,p,s,"story",profile,Some((&title,&body,&button)));}
