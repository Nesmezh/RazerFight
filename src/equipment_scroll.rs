//! Continuous clipped equipment list. Pixel offsets use the same UI scale as the
//! cards; selection is committed on release only, never on a drag.
use bevy::{prelude::*,time::Real,window::PrimaryWindow,input::mouse::{MouseWheel,MouseScrollUnit}};
use crate::{campaign::{Screen,Session},content::Content,profile::Profile,menu,menu_transition::Transition};
pub const ROW:f32=82.;
#[derive(Component)]pub struct Cell;
#[derive(Component)]pub struct Viewport;
#[derive(Component)]pub struct Entries;
#[derive(Clone,Copy,PartialEq,Eq)]enum Pointer{Touch(u64),Mouse}
struct Drag{pointer:Pointer,start:Vec2,last:Vec2,moved:bool}
#[derive(Resource,Default)]pub struct Scroll{key:Option<(Screen,usize)>,offset:f32,pitch:f32,velocity:f32,drag:Option<Drag>}
fn active(s:&Session)->bool{matches!(s.screen,Screen::Shop|Screen::Inventory|Screen::Forge)&&!s.mythic_picker}
fn limit(count:usize,height:f32,pitch:f32)->f32{(count as f32*pitch-2.-height).max(0.)}
fn item_at(offset:f32,y:f32,count:usize,pitch:f32)->Option<usize>{let pos=offset+y;if pos<0.||!pos.is_finite()||pitch<=2.{return None;}let i=(pos/pitch).floor() as usize;(i<count&&pos%pitch<pitch-2.).then_some(i)}
fn adapt_pitch(state:&mut Scroll,width:f32){let pitch=(width/crate::menu_fidelity::shop_cell_aspect()+2.).max(20.);let old=if state.pitch>2.{state.pitch}else{ROW};if (pitch-old).abs()>0.01{state.offset*=pitch/old;state.velocity*=pitch/old;}state.pitch=pitch;}
fn inside(p:Vec2,min:Vec2,size:Vec2)->bool{p.cmpge(min).all()&&p.cmplt(min+size).all()}
pub fn input(mut s:ResMut<Session>,p:Res<Profile>,c:Res<Content>,mut state:ResMut<Scroll>,tr:Res<Transition>,touches:Res<Touches>,mouse:Res<ButtonInput<MouseButton>>,windows:Query<&Window,With<PrimaryWindow>>,view:Query<(&ComputedNode,&GlobalTransform),With<Viewport>>,scale:Res<UiScale>,time:Res<Time<Real>>,mut wheel:EventReader<MouseWheel>){
 let wheel_px:f32=wheel.read().map(|e|match e.unit{MouseScrollUnit::Line=>e.y*ROW,MouseScrollUnit::Pixel=>e.y/scale.0}).sum();
 if !active(&s){state.drag=None;state.velocity=0.;if !s.mythic_picker{state.key=None;}return;}
 let key=(s.screen,s.filter);let list=menu::list_items(&c,&p,&s);
 if state.key!=Some(key){state.key=Some(key);state.offset=list.iter().position(|x|x.0==s.selected).unwrap_or(0) as f32*(if state.pitch>2.{state.pitch}else{ROW});state.velocity=0.;state.drag=None;}
 if tr.blocks(s.screen){state.drag=None;state.velocity=0.;return;}
 let (Ok(w),Ok((node,transform)))=(windows.single(),view.single())else{return};
 let factor=w.scale_factor() as f32;let size=node.size()/factor;let min=transform.translation().truncate()/factor-size/2.;if size.min_element()<=0.{return;}
 let ui=scale.0.max(0.01);adapt_pitch(&mut state,size.x/ui);let pitch=state.pitch;let max=limit(list.len(),size.y/ui,pitch);let dt=time.delta_secs().clamp(0.001,0.05);state.offset=state.offset.clamp(0.,max);
 if let Some(pos)=w.cursor_position(){if inside(pos,min,size)&&wheel_px!=0.{state.offset=(state.offset-wheel_px).clamp(0.,max);state.velocity=0.;}}
 if state.drag.is_none(){
  if let Some(t)=touches.iter_just_pressed().find(|t|inside(t.position(),min,size)){state.drag=Some(Drag{pointer:Pointer::Touch(t.id()),start:t.position(),last:t.position(),moved:false});state.velocity=0.;}
  else if touches.iter().next().is_none()&&mouse.just_pressed(MouseButton::Left){if let Some(pos)=w.cursor_position().filter(|pos|inside(*pos,min,size)){state.drag=Some(Drag{pointer:Pointer::Mouse,start:pos,last:pos,moved:false});state.velocity=0.;}}
 }
 if let Some(mut drag)=state.drag.take(){
  let (position,released)=match drag.pointer{
   Pointer::Touch(id)=>if let Some(t)=touches.iter_just_released().find(|t|t.id()==id){(Some(t.position()),true)}else{(touches.iter().find(|t|t.id()==id).map(|t|t.position()),false)},
   Pointer::Mouse=>(w.cursor_position(),mouse.just_released(MouseButton::Left))};
  if let Some(pos)=position{
   let delta=(pos.y-drag.last.y)/ui;let distance=(pos-drag.start).length()/ui;
   if !drag.moved&&distance>=6.{drag.moved=true;state.offset=(state.offset-(pos.y-drag.start.y)/ui).clamp(0.,max);}
   else if drag.moved{state.offset=(state.offset-delta).clamp(0.,max);}
   if drag.moved&&delta.abs()>0.01{state.velocity=(-delta/dt).clamp(-1600.,1600.);}else if !released{state.velocity*=(-12.*dt).exp();}
   drag.last=pos;
   if released{if !drag.moved&&inside(pos,min,size){if let Some(i)=item_at(state.offset,(pos.y-min.y)/ui,list.len(),pitch){s.selected=list[i].0;s.dirty=true;}}if !drag.moved{state.velocity=0.;}}
   else if drag.pointer!=Pointer::Mouse||mouse.pressed(MouseButton::Left){state.drag=Some(drag);}
  }else{state.velocity=0.;}
 }else if state.velocity.abs()>0.5{state.offset=(state.offset+state.velocity*dt).clamp(0.,max);state.velocity*=(-7.*dt).exp();if state.offset<=0.||state.offset>=max{state.velocity=0.;}}
}
pub fn sync(s:Res<Session>,p:Res<Profile>,c:Res<Content>,mut state:ResMut<Scroll>,mut entries:Query<&mut Node,(With<Entries>,Without<Cell>)>,mut cells:Query<&mut Node,(With<Cell>,Without<Entries>)>,view:Query<&ComputedNode,With<Viewport>>){
 if !active(&s){return;}let list=menu::list_items(&c,&p,&s);let key=(s.screen,s.filter);if state.key!=Some(key){state.key=Some(key);state.offset=list.iter().position(|x|x.0==s.selected).unwrap_or(0) as f32*(if state.pitch>2.{state.pitch}else{ROW});state.velocity=0.;state.drag=None;}
 if let Ok(v)=view.single(){if v.size().min_element()>0.{adapt_pitch(&mut state,v.size().x*v.inverse_scale_factor());let max=limit(list.len(),v.size().y*v.inverse_scale_factor(),state.pitch);state.offset=state.offset.clamp(0.,max);}}
 let height=Val::Px((if state.pitch>2.{state.pitch}else{ROW})-2.);for mut n in &mut cells{if n.height!=height{n.height=height;}}
 for mut n in &mut entries{let top=Val::Px(-state.offset);if n.top!=top{n.top=top;}}
}
#[cfg(test)]mod tests{use super::*;#[test]fn bounds_and_fractional_selection(){assert_eq!(limit(1,100.,44.),0.);assert_eq!(limit(10,100.,44.),338.);assert_eq!(item_at(22.,23.,10,44.),Some(1));assert_eq!(item_at(0.,43.,10,44.),None);assert_eq!(item_at(440.,0.,10,44.),None);}}
