//! In-game layout editor. Draft is isolated from Profile until successful save.
use bevy::{prelude::*,window::PrimaryWindow};
use crate::{campaign::{Screen,Session},control_layout::{self as l,ControlId,ControlLayout},profile::Profile,menu_transition::Transition};
const VIEW:[f32;4]=[0.15,0.015,0.70,0.70];
#[derive(Clone, Copy, PartialEq, Eq)]enum Pointer{Touch(u64),Mouse}
#[derive(Clone, Copy, PartialEq, Eq)]enum Action{SizeDown,SizeUp,OpacityDown,OpacityUp,Reset,Cancel,Save}
const ACTIONS:[(Action,[f32;4],&str);7]=[
 (Action::SizeDown,[0.25,0.745,0.12,0.105],"Размер −"),(Action::SizeUp,[0.38,0.745,0.12,0.105],"Размер +"),
 (Action::OpacityDown,[0.51,0.745,0.16,0.105],"Прозр. −"),(Action::OpacityUp,[0.68,0.745,0.16,0.105],"Прозр. +"),
 (Action::Reset,[0.15,0.875,0.20,0.105],"Сбросить"),(Action::Cancel,[0.40,0.875,0.20,0.105],"Отмена"),(Action::Save,[0.65,0.875,0.20,0.105],"Сохранить"),
];
#[derive(Clone,Copy)]enum Capture{Drag{pointer:Pointer,id:ControlId,offset:Vec2},Toolbar{pointer:Pointer,action:Action}}
impl Capture{fn pointer(self)->Pointer{match self{Self::Drag{pointer,..}|Self::Toolbar{pointer,..}=>pointer}}}
#[derive(Resource,Default)]pub struct Editor{active:bool,draft:ControlLayout,selected:Option<ControlId>,capture:Option<Capture>,message:String}
#[derive(Component)]pub(crate) struct Art(ControlId,bool);
#[derive(Component)]pub(crate) struct Outline(ControlId);
#[derive(Component)]pub(crate) struct OutlineLine(ControlId);
#[derive(Component)]pub(crate) struct EditorCaption(ControlId);
#[derive(Component)]pub(crate) struct EditorCounter(ControlId);
#[derive(Component)]pub(crate) struct EditorText;
#[derive(Component)]pub(crate) struct EditorMessage;
#[derive(Component)]pub(crate) struct Toolbar(Action);
fn to_view(p:Vec2)->Vec2{(p-Vec2::new(VIEW[0],VIEW[1]))/Vec2::new(VIEW[2],VIEW[3])}
fn action_at(p:Vec2)->Option<Action>{ACTIONS.iter().find(|(_,r,_)|l::contains(*r,p)).map(|(a,_,_)|*a)}
fn text(c:&mut Commands,parent:Entity,s:impl Into<String>,size:f32){c.entity(parent).with_child((Text::new(s),TextFont{font_size:size,..default()},TextColor(Color::WHITE)));}
fn centered(r:[f32;4])->Node{let mut n=l::node(r);n.align_items=AlignItems::Center;n.justify_content=JustifyContent::Center;n}
fn art(c:&mut Commands,parent:Entity,server:&AssetServer,id:ControlId,stick:bool,name:&str,r:[f32;4]){let e=c.spawn((Art(id,stick),centered(r),ImageNode::new(server.load(format!("original_ui/{name}.png"))),bevy::ui::FocusPolicy::Pass)).id();c.entity(parent).add_child(e);if matches!(id,ControlId::Roll|ControlId::Grab){c.entity(e).with_child((EditorCaption(id),Text::new(id.name()),TextFont{font_size:8.,..default()},TextColor(Color::WHITE)));}}
pub fn draw(c:&mut Commands,server:&AssetServer,profile:&Profile){
 let root=c.spawn((crate::menu::MenuRoot,l::node([0.,0.,1.,1.]),BackgroundColor(Color::srgb(0.10,0.065,0.035)),GlobalZIndex(20))).id();
 let view=c.spawn((l::node(VIEW),ImageNode::new(server.load("fight/dojo_bg.png")))).id();c.entity(root).add_child(view);
 // Non-editable reference HUD, so the player can avoid covering health/timer.
 for id in ["health_left","health_right"]{let r=crate::ui_layout::rect(id);let e=c.spawn((l::node(r),ImageNode::new(server.load("original_ui/FightUI.HealthBar_Full.png")))).id();c.entity(view).add_child(e);}
 let timer=c.spawn((centered([0.46337,0.,0.07326,0.10]),Text::new("60"),TextFont{font_size:20.,..default()},TextColor(Color::WHITE))).id();c.entity(view).add_child(timer);
 // The exact same geometry and normal artwork are used by the fight HUD.
 let d=&profile.control_layout;
 for id in ControlId::ALL{art(c,view,server,id,false,id.art(),d.rect(id));if id==ControlId::Joystick{art(c,view,server,id,true,"FightButtons.Joystick_norm",d.stick());}}
 for (id,value) in [(ControlId::Ranged,"3"),(ControlId::Magic,"100%")]{let n=centered(d.counter_rect(id));let e=c.spawn((EditorCounter(id),n,Text::new(value),TextFont{font_size:9.,..default()},TextColor(Color::WHITE))).id();c.entity(view).add_child(e);}
 for id in ControlId::ALL{let e=c.spawn((Outline(id),l::node(d.hit(id)),bevy::ui::FocusPolicy::Pass)).id();c.entity(view).add_child(e);
  for n in [Node{position_type:PositionType::Absolute,left:Val::Px(0.),top:Val::Px(0.),width:Val::Percent(100.),height:Val::Px(2.),..default()},Node{position_type:PositionType::Absolute,left:Val::Px(0.),bottom:Val::Px(0.),width:Val::Percent(100.),height:Val::Px(2.),..default()},Node{position_type:PositionType::Absolute,left:Val::Px(0.),top:Val::Px(0.),width:Val::Px(2.),height:Val::Percent(100.),..default()},Node{position_type:PositionType::Absolute,right:Val::Px(0.),top:Val::Px(0.),width:Val::Px(2.),height:Val::Percent(100.),..default()}]{c.entity(e).with_child((OutlineLine(id),n,BackgroundColor(Color::NONE),bevy::ui::FocusPolicy::Pass));}
 }
 let info=c.spawn((centered([0.855,0.025,0.14,0.19]),Text::new("Перетащи\nкнопку"),TextFont{font_size:13.,..default()},TextColor(Color::WHITE))).id();c.entity(root).add_child(info);
 let selected=c.spawn((centered([0.015,0.745,0.225,0.105]),Text::new(""),TextFont{font_size:14.,..default()},TextColor(Color::WHITE),EditorText)).id();c.entity(root).add_child(selected);
 let msg=c.spawn((l::node([0.015,0.025,0.13,0.62]),Text::new(""),TextFont{font_size:12.,..default()},TextColor(Color::WHITE),EditorMessage)).id();c.entity(root).add_child(msg);
 for (action,r,label) in ACTIONS{let name=if action==Action::Save{"CommonButtons.BtnGreen"}else{"CommonButtons.BtnDark"};let e=c.spawn((centered(r),crate::menu_source::skin(server,name),Toolbar(action))).id();c.entity(root).add_child(e);text(c,e,label,15.);}
}
/// Keep the profile untouched if persistence fails or the layout is invalid.
fn commit_layout(p:&mut Profile,d:&ControlLayout,save:impl FnOnce(&Profile)->Result<(),String>)->Result<(),String>{
 if d.overlap(){return Err("Раздвинь кнопки".into());}let old=p.control_layout.clone();p.control_layout=d.clone();if let Err(err)=save(p){p.control_layout=old;return Err(format!("Ошибка: {err}"));}Ok(())
}
fn activate(action:Action,e:&mut Editor,p:&mut Profile,tr:&mut Transition){
 e.message.clear();match action{
 Action::SizeDown|Action::SizeUp|Action::OpacityDown|Action::OpacityUp=>if let Some(id)=e.selected{match action{Action::SizeDown=>e.draft.resize(id,-0.1),Action::SizeUp=>e.draft.resize(id,0.1),Action::OpacityDown=>e.draft.fade(id,-0.1),Action::OpacityUp=>e.draft.fade(id,0.1),_=>{}}}else{e.message="Выбери кнопку".into();},
 Action::Reset=>{e.draft=ControlLayout::default();e.selected=None;},
 Action::Cancel=>tr.request(Screen::ControlSettings,Screen::Settings,None),
 Action::Save=>match commit_layout(p,&e.draft,Profile::save){Ok(())=>tr.request(Screen::ControlSettings,Screen::Settings,None),Err(err)=>e.message=err},
 }
}
pub fn input(s:Res<Session>,mut p:ResMut<Profile>,mut e:ResMut<Editor>,mut tr:ResMut<Transition>,touches:Res<Touches>,mouse:Res<ButtonInput<MouseButton>>,keys:Res<ButtonInput<KeyCode>>,windows:Query<&Window,With<PrimaryWindow>>){
 if s.screen!=Screen::ControlSettings{e.active=false;e.capture=None;return;}
 if !e.active{e.active=true;e.draft=p.control_layout.clone();e.selected=None;e.capture=None;e.message.clear();}
 if tr.blocks(s.screen){e.capture=None;return;}
 if keys.just_pressed(KeyCode::Escape){e.capture=None;activate(Action::Cancel,&mut e,&mut p,&mut tr);return;}
 let Ok(w)=windows.single()else{return};let size=Vec2::new(w.width(),w.height());if size.min_element()<=0.{return;}
 if e.capture.is_none(){
  let press=touches.iter_just_pressed().next().map(|t|(Pointer::Touch(t.id()),t.position()/size)).or_else(||if touches.iter().next().is_none()&&mouse.just_pressed(MouseButton::Left){w.cursor_position().map(|p|(Pointer::Mouse,p/size))}else{None});
  if let Some((pointer,pos))=press{if let Some(action)=action_at(pos){e.capture=Some(Capture::Toolbar{pointer,action});}else if l::contains(VIEW,pos){let local=to_view(pos);if let Some(id)=e.draft.pick(local){e.selected=Some(id);e.message.clear();let offset=Vec2::from_array(e.draft.get(id).center)-local;e.capture=Some(Capture::Drag{pointer,id,offset});}}}
 }
 let Some(cap)=e.capture else{return};let (pos,released)=match cap.pointer(){
  Pointer::Touch(id)=>if let Some(t)=touches.iter_just_released().find(|t|t.id()==id){(Some(t.position()/size),true)}else{(touches.iter().find(|t|t.id()==id).map(|t|t.position()/size),false)},
  Pointer::Mouse=>(w.cursor_position().map(|p|p/size),!mouse.pressed(MouseButton::Left)),
 };
 if let Some(pos)=pos{match cap{Capture::Drag{id,offset,..}=>e.draft.move_to(id,to_view(pos)+offset),Capture::Toolbar{action,..}=>if released&&action_at(pos)==Some(action){activate(action,&mut e,&mut p,&mut tr);}}}
 if released||pos.is_none(){e.capture=None;}
}
pub fn sync(s:Res<Session>,p:Res<Profile>,e:Res<Editor>,mut art:Query<(&Art,&mut Node,&mut ImageNode),(Without<Outline>,Without<EditorCounter>)>,mut outline:Query<(&Outline,&mut Node),(Without<Art>,Without<EditorCounter>)>,mut lines:Query<(&OutlineLine,&mut BackgroundColor)>,mut captions:Query<(&EditorCaption,&mut TextColor,&mut TextFont),Without<EditorCounter>>,mut counters:Query<(&EditorCounter,&mut Node,&mut TextColor,&mut TextFont),(Without<Art>,Without<Outline>,Without<EditorCaption>)>,mut toolbar:Query<(&Toolbar,&mut ImageNode),(Without<Art>,Without<Outline>)>,mut status:Query<&mut Text,(With<EditorText>,Without<EditorMessage>)>,mut msg:Query<&mut Text,(With<EditorMessage>,Without<EditorText>)>){
 if s.screen!=Screen::ControlSettings||(!s.is_changed()&&!p.is_changed()&&!e.is_changed()){return;}let d=if e.active{&e.draft}else{&p.control_layout};
 for (a,mut n,mut img) in &mut art{l::apply(&mut n,if a.1{d.stick()}else{d.rect(a.0)});img.color=Color::srgba(1.,1.,1.,d.get(a.0).opacity);}
 let overlap=d.overlap();for (o,mut n) in &mut outline{l::apply(&mut n,d.hit(o.0));}for (o,mut color) in &mut lines{color.0=if e.selected==Some(o.0){Color::srgb(1.,0.78,0.28)}else if overlap{Color::srgba(1.,0.25,0.15,0.6)}else{Color::NONE};}for (a,mut color,mut font) in &mut captions{let b=d.get(a.0);color.0=Color::srgba(1.,1.,1.,b.opacity);font.font_size=8.4*b.scale;}for (a,mut n,mut color,mut font) in &mut counters{let b=d.get(a.0);l::apply(&mut n,d.counter_rect(a.0));color.0=Color::srgba(1.,1.,1.,b.opacity);font.font_size=9.8*b.scale;}
 for (a,mut img) in &mut toolbar{let disabled=match a.0{Action::Save=>overlap,Action::SizeDown|Action::SizeUp|Action::OpacityDown|Action::OpacityUp=>e.selected.is_none(),_=>false};img.color=if disabled{Color::srgb(0.52,0.52,0.52)}else{Color::WHITE};}
 for mut t in &mut status{let next=if let Some(id)=e.selected{let a=d.get(id);format!("{}\n{}% / {}%",id.name(),(a.scale*100.).round() as u32,(a.opacity*100.).round() as u32)}else{"Выбери кнопку".into()};if t.0!=next{**t=next;}}
 for mut t in &mut msg{let next=if !e.message.is_empty(){e.message.clone()}else if overlap{"Кнопки\nпересекаются".into()}else{"НАСТРОЙКА\nУПРАВЛЕНИЯ".into()};if t.0!=next{**t=next;}}
}
#[cfg(test)]mod tests{use super::*;#[test]fn preview_coordinates(){let p=Vec2::new(0.31,0.79);let full=Vec2::new(VIEW[0],VIEW[1])+p*Vec2::new(VIEW[2],VIEW[3]);assert!((to_view(full)-p).length()<0.00001);for(a,r,_)in ACTIONS{assert!(r[1]>VIEW[1]+VIEW[3]);assert!(action_at(l::center(r))==Some(a));}}
 #[test]fn failed_save_keeps_previous_profile(){let mut p=Profile::default();p.money=42;let old=p.control_layout.clone();let mut draft=old.clone();draft.move_to(ControlId::Punch,Vec2::new(0.91,0.30));assert!(commit_layout(&mut p,&draft,|_|Err("disk full".into())).is_err());assert_eq!(p.control_layout,old);assert_eq!(p.money,42);assert!(commit_layout(&mut p,&draft,|_|Ok(())).is_ok());assert_eq!(p.control_layout,draft);assert_eq!(p.money,42);}
 #[test]fn overlapping_layout_is_never_saved(){let mut p=Profile::default();let old=p.control_layout.clone();let mut d=old.clone();d.move_to(ControlId::Punch,l::center(d.rect(ControlId::Kick)));assert!(commit_layout(&mut p,&d,|_|panic!("must not write")).is_err());assert_eq!(p.control_layout,old);}
}
