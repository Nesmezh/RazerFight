//! Dojo artwork, geometry and draw order read from the supplied Unity APK.
//! Native camera and easing are reconstructed; all textures are full-resolution source crops.
use bevy::{prelude::*,time::Real,ui::FocusPolicy};
use serde::Deserialize;
use std::sync::OnceLock;
use crate::{menu::{Act,OriginalIcon},menu_preview::{Preview,PreviewView}};
#[derive(Deserialize)]struct Layer{file:String,rect:[f32;4],tint:[f32;4],front:bool,transparency:Vec<[f32;3]>}
#[derive(Deserialize)]struct Dojo{world:[f32;2],floor:f32,player_x:f32,viewer:Viewer,layers:Vec<Layer>}
#[derive(Deserialize)]struct Viewer{#[serde(rename="EnemyPositionX",deserialize_with="number")]enemy_x:f32,#[serde(rename="EnemyPositionY",deserialize_with="number")]enemy_y:f32}
fn number<'de,D:serde::Deserializer<'de>>(d:D)->Result<f32,D::Error>{let v=String::deserialize(d)?;v.parse().map_err(serde::de::Error::custom)}
fn data()->&'static Dojo{static D:OnceLock<Dojo>=OnceLock::new();D.get_or_init(||serde_json::from_str(include_str!("../assets/data/original_dojo_ui.json")).expect("source dojo manifest"))}
#[derive(Component)]pub struct DojoViewport;
#[derive(Component)]pub struct DojoCanvas;
#[derive(Component)]pub struct DojoFader{rgb:[f32;3],points:Vec<[f32;3]>,time:f32}
fn node(r:[f32;4])->Node{crate::control_layout::node(r)}
fn attach(c:&mut Commands,p:Entity,e:Entity){c.entity(p).add_child(e);}
fn art(c:&mut Commands,p:Entity,server:&AssetServer,l:&Layer){let [r,g,b,a]=l.tint;let e=c.spawn((node(l.rect),ImageNode{color:Color::srgba(r,g,b,a),..ImageNode::new(server.load(l.file.clone()))},FocusPolicy::Pass)).id();attach(c,p,e);if !l.transparency.is_empty(){c.entity(e).insert(DojoFader{rgb:[r,g,b],points:l.transparency.clone(),time:0.});}}
/// The square target is mapped to original world units, not stretched to the display.
pub fn draw(c:&mut Commands,root:Entity,server:&AssetServer,preview:&Preview){
 let d=data();let [w,h]=d.world;
 let view=c.spawn((DojoViewport,Node{position_type:PositionType::Absolute,width:Val::Percent(100.),height:Val::Percent(100.),justify_content:JustifyContent::Center,align_items:AlignItems::Center,overflow:Overflow::clip(),..default()},BackgroundColor(Color::srgb(40./255.,20./255.,9./255.)),FocusPolicy::Pass)).id();attach(c,root,view);
 let canvas=c.spawn((DojoCanvas,Node{width:Val::Percent(100.),height:Val::Percent(100.),flex_shrink:0.,..default()},FocusPolicy::Pass)).id();attach(c,view,canvas);
 for l in d.layers.iter().filter(|l|!l.front){art(c,canvas,server,l);}
 let floor=h-d.floor;let size=512.;let bottom=(256.+210.)/512.;
 let actor=c.spawn((PreviewView,ImageNode::new(preview.image.clone()),node([(d.player_x-size/2.)/w,(floor-bottom*size)/h,size/w,size/h]),FocusPolicy::Pass)).id();attach(c,canvas,actor);
 for l in d.layers.iter().filter(|l|l.front){art(c,canvas,server,l);}
 // The original training artwork is used. Button placement is a local binding to
 // the recovered enemy position; DojoScene's runtime control logic is not decoded.
 let size=278./1536.*h;let x=d.viewer.enemy_x;let y=h/2.+d.viewer.enemy_y;
 let training=c.spawn((Button,OriginalIcon,Act::Practice("Training"),node([(x-size/2.)/w,(y-size/2.)/h,size/w,size/h]),ImageNode::new(server.load("original_ui/MenuButtons.btn_punching_bag.png")))).id();attach(c,canvas,training);
}
fn cover(w:f32,h:f32,aspect:f32)->(f32,f32){if w<=0.||h<=0.||aspect<=0.{return (1.,1.);}let viewport=w as f64/h as f64;let a=aspect as f64;if viewport<a{((a/viewport) as f32,1.)}else{(1.,(viewport/a) as f32)}}
pub fn fit(view:Query<&ComputedNode,With<DojoViewport>>,mut canvas:Query<&mut Node,With<DojoCanvas>>){let Ok(view)=view.single()else{return};let size=view.size();if size.min_element()<=0.{return;}let d=data();let (x,y)=cover(size.x,size.y,d.world[0]/d.world[1]);for mut n in &mut canvas{let width=Val::Percent(x*100.);let height=Val::Percent(y*100.);if n.width!=width{n.width=width;}if n.height!=height{n.height=height;}}}
fn alpha(points:&[[f32;3]],seconds:f32)->f32{let period:f32=points.iter().map(|p|p[0].max(0.)).sum();if period<=0.{return 1.;}let mut t=seconds.rem_euclid(period);let mut prev=points.last().map(|p|p[1]).unwrap_or(100.);for &[dt,v,ease] in points{if dt>0.&&t<dt{let a=t/dt;let a=if ease<0.{a*a}else if ease>0.{1.-(1.-a)*(1.-a)}else{a};return ((prev+(v-prev)*a)/100.).clamp(0.,1.);}t-=dt.max(0.);prev=v;} (prev/100.).clamp(0.,1.)}
pub fn animate(time:Res<Time<Real>>,mut q:Query<(&mut DojoFader,&mut ImageNode)>){for (mut f,mut img) in &mut q{f.time+=time.delta_secs().min(0.1);let [r,g,b]=f.rgb;img.color=Color::srgba(r,g,b,alpha(&f.points,f.time));}}
#[cfg(test)]mod tests{use super::*;#[test]fn source_layers_and_cover(){let d=data();assert_eq!(d.layers.len(),18);assert!(d.layers.iter().any(|l|l.front));assert_eq!(d.world,[1960.,565.]);for (w,h) in [(640.,360.),(1536.,691.),(2400.,1080.),(320.,200.),(4200.,800.)]{let (x,y)=cover(w,h,d.world[0]/d.world[1]);assert!(x>=1.&&y>=1.);assert!((w*x/(h*y)-d.world[0]/d.world[1]).abs()<0.00001);}}#[test]fn original_curve_loops(){let d=data();let p=&d.layers.iter().find(|l|!l.transparency.is_empty()).unwrap().transparency;for i in 0..1000{let a=alpha(p,i as f32/60.);assert!((0.4499..=0.7501).contains(&a));}}}
