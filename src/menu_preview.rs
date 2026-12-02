//! Independent render target for fitting original equipment. Never writes Profile or Fight.
use bevy::{prelude::*,asset::RenderAssetUsages,render::{camera::{RenderTarget,ScalingMode},render_resource::{Extent3d,TextureDimension,TextureFormat,TextureUsages},view::{RenderLayers,NoFrustumCulling}},time::Real};
use std::{collections::BTreeMap,sync::OnceLock};
use serde::Deserialize;
use crate::{animation::Move,assets::{Library,Frame,Clip},campaign::{Screen,Session},content::Content,core::Actor,equipment,inventory::Weapon,profile::Profile};
#[derive(Component)]pub struct PreviewCamera;
#[derive(Component)]pub(crate) struct PreviewMesh;
#[derive(Component)]pub(crate) struct PreviewFx(usize);
#[derive(Resource)]pub struct Preview{pub image:Handle<Image>,fitting:Option<Fitting>,elapsed:f32,try_attack:bool,visual:crate::magic_vfx_controller::Runtime,shop_visual:crate::magic_vfx_controller::ShopPreview}
#[derive(Component)]pub struct PreviewView;
#[derive(Clone,Debug,PartialEq,Eq)]struct Selection{gear:[String;5],action:Move,home:bool,screen:Screen,selected_item:Option<usize>}
struct Fitting{selection:Selection,actor:Actor,idle:&'static str,idle_window:FrameWindow,loop_idle:bool,attack:Option<&'static str>,fit:Transform}
fn selection(s:&Session,p:&Profile,c:&Content)->Selection{
 let mut gear=["Weapon","Armor","Helm","Ranged","Magic"].map(|key|p.equipped.get(key).cloned().unwrap_or_default());let mut action=Move::Punch;
 let selected_item=if s.screen==Screen::Home{None}else{crate::menu::selected_item(c,p,s)};
 if let Some(i)=selected_item{let it=&c.items[i];let slot=match it.kind.as_str(){"Weapon"=>Some(0),"Armor"=>Some(1),"Helm"=>Some(2),"Ranged"=>{action=Move::Ranged;Some(3)},"Magic"=>{action=Move::Cast;Some(4)},_=>None};if let Some(j)=slot{gear[j]=it.id.clone();}}
 Selection{gear,action,home:s.screen==Screen::Home,screen:s.screen,selected_item}
}
fn geometry(a:&Actor,f:&Frame,out:&mut Vec<[f32;3]>){if equipment::body_visible(a){equipment::body_model(a).append(f,out);}if equipment::head_visible(a){equipment::head_model(a).append(f,out);}if let Some(w)=equipment::weapon_model(a){w.append(f,out);}}
// XML frame numbers are one-based; the end is inclusive in XML and exclusive here.
#[derive(Clone,Copy,Debug,PartialEq,Eq)]struct FrameWindow{first:usize,end:usize}
impl FrameWindow{
 fn full(clip:&Clip)->Self{Self{first:0,end:clip.frames.len()}}
 fn duration(self,clip:&Clip)->f32{(self.end-self.first) as f32/clip.fps.max(1.)}
 fn valid(self,clip:&Clip)->bool{self.first<self.end&&self.end<=clip.frames.len()&&clip.fps.is_finite()&&clip.fps>0.}
}
#[derive(Deserialize)]struct IdleSpec{clip:String,first_frame:usize,end_frame:usize}
fn idle_specs()->&'static BTreeMap<String,IdleSpec>{static DB:OnceLock<BTreeMap<String,IdleSpec>>=OnceLock::new();DB.get_or_init(||serde_json::from_str(include_str!("../assets/data/weapon_preview_idle_ranges.json")).expect("source preview idle ranges"))}
fn idle_window(family:&str,name:&str,clip:&Clip)->(FrameWindow,bool){
 // Only a source-verified idle interval may loop. An unknown clip is held
 // at its final pose, never replayed as a potentially misclassified attack.
 let specs=idle_specs();
 let spec=specs.get(family).filter(|s|s.clip==name).or_else(||specs.get("Fists").filter(|s|s.clip==name));
 if let Some(s)=spec{let window=FrameWindow{first:s.first_frame.saturating_sub(1),end:s.end_frame};if s.first_frame>0&&window.valid(clip){return(window,true);}}
 (FrameWindow{first:clip.frames.len().saturating_sub(1),end:clip.frames.len()},false)
}
fn sample_window(clip:&Clip,seconds:f32,window:FrameWindow,looping:bool)->Frame{
 debug_assert!(window.valid(clip));let count=window.end-window.first;
 let pos=if seconds.is_finite(){seconds.max(0.)*clip.fps}else{0.};
 let pos=if looping{pos.rem_euclid(count as f32)}else{pos.min((count-1) as f32)};
 let i=window.first+(pos.floor() as usize).min(count-1);
 let j=if i+1<window.end{i+1}else if looping{window.first}else{i};
 let mut f=clip.frames[i].clone();let a=pos.fract();for (p,q) in f.points.iter_mut().zip(&clip.frames[j].points){p[0]+=(q[0]-p[0])*a;p[1]+=(q[1]-p[1])*a;}f
}
// Magic preview uses the same one-shot sampler over its original full clip.
pub(crate) fn sample(clip:&Clip,seconds:f32,looping:bool)->Frame{sample_window(clip,seconds,FrameWindow::full(clip),looping)}
fn advance_trial(elapsed:&mut f32,delta:f32,duration:f32)->bool{
 if !duration.is_finite()||duration<=0.{*elapsed=0.;return true;}
 *elapsed+=if delta.is_finite(){delta.max(0.)}else{0.};
 if *elapsed>=duration{*elapsed=0.;true}else{false}
}
fn fitting(lib:&Library,selection:Selection)->Option<Fitting>{
 let mut actor=Actor::new(0.,1.,Weapon::Fists);let gear=&selection.gear;equipment::equip(&mut actor,gear[0].clone(),gear[1].clone(),gear[2].clone(),gear[3].clone());actor.magic_id=gear[4].clone();
 let valid=|name:&str|lib.db.clips.get(name).is_some_and(|clip|FrameWindow::full(clip).valid(clip));
 let idle=actor.clip();let idle=if valid(idle){idle}else{"stance_idle"};let idle_clip=lib.db.clips.get(idle)?;if !FrameWindow::full(idle_clip).valid(idle_clip){return None;}
 let (idle_window,loop_idle)=idle_window(equipment::family(&actor),idle,idle_clip);
 actor.anim.action=equipment::resolve(&actor,selection.action);let attack=actor.clip();
 // Never turn a missing attack into an endlessly replayed idle/attack alias.
 let attack=(valid(attack)&&attack!=idle).then_some(attack);
 // Frame only the actual idle window and the entire finite trial, not discarded attacks.
 let mut lo=Vec2::splat(f32::INFINITY);let mut hi=Vec2::splat(f32::NEG_INFINITY);let mut verts=Vec::new();
 let mut measure=|f:&Frame|{verts.clear();geometry(&actor,f,&mut verts);for p in &verts{let p=Vec2::new(p[0],p[1]);lo=lo.min(p);hi=hi.max(p);}};
 for f in &idle_clip.frames[idle_window.first..idle_window.end]{measure(f);}
 if let Some(name)=attack{for f in &lib.db.clips[name].frames{measure(f);}}
 let fit=if lo.is_finite()&&hi.is_finite(){let center=(lo+hi)*0.5;let scale=(410./(hi-lo).max_element().max(1.)).min(if selection.home{1.0}else{1.5});let y=if selection.home{-210.-lo.y*scale}else{-center.y*scale};Transform::from_xyz(-center.x*scale,y,0.).with_scale(Vec3::splat(scale))}else{Transform::default()};
 Some(Fitting{selection,actor,idle,idle_window,loop_idle,attack,fit})
}
pub fn setup(mut c:Commands,mut images:ResMut<Assets<Image>>,mut meshes:ResMut<Assets<Mesh>>,mut materials:ResMut<Assets<crate::silhouette_material::SilhouetteMaterial>>){
 let mut image=Image::new_fill(Extent3d{width:512,height:512,depth_or_array_layers:1},TextureDimension::D2,&[0,0,0,0],TextureFormat::Bgra8UnormSrgb,RenderAssetUsages::default());
 image.texture_descriptor.usage=TextureUsages::TEXTURE_BINDING|TextureUsages::COPY_DST|TextureUsages::RENDER_ATTACHMENT;
 let image=images.add(image);
 c.spawn((Camera2d,Camera{target:RenderTarget::Image(image.clone().into()),order:-1,is_active:false,clear_color:Color::NONE.into(),..default()},Projection::Orthographic(OrthographicProjection{scaling_mode:ScalingMode::FixedVertical{viewport_height:512.},..OrthographicProjection::default_2d()}),Msaa::Off,RenderLayers::layer(1),PreviewCamera));
 c.spawn((Mesh2d(meshes.add(crate::rendering::mesh(vec![[0.,0.,0.];3]))),MeshMaterial2d(materials.add(crate::silhouette_material::SilhouetteMaterial::new(Color::srgb(0.035,0.026,0.035)))),Transform::default(),NoFrustumCulling,RenderLayers::layer(1),PreviewMesh));
 for i in 0..24{c.spawn((Sprite::default(),Transform::default(),Visibility::Hidden,RenderLayers::layer(1),PreviewFx(i)));}
 c.insert_resource(Preview{image,fitting:None,elapsed:0.,try_attack:false,visual:Default::default(),shop_visual:Default::default()});
}
pub fn try_attack(preview:&mut Preview){if preview.try_attack{return;}if !preview.fitting.as_ref().is_some_and(|f|f.attack.is_some()){return;}preview.elapsed=0.;preview.try_attack=true;preview.visual=Default::default();preview.shop_visual=Default::default();}
/// A selected shop item is a temporary fitting; it never mutates the saved profile.
pub fn render(s:Res<Session>,p:Res<Profile>,c:Res<Content>,lib:Option<Res<Library>>,server:Res<AssetServer>,time:Res<Time<Real>>,mut preview:ResMut<Preview>,views:Query<(),With<PreviewView>>,mut cameras:Query<&mut Camera,With<PreviewCamera>>,mut q:Query<(&Mesh2d,&mut Transform),With<PreviewMesh>>,mut fx:Query<(&PreviewFx,&mut Sprite,&mut Transform,&mut Visibility),(Without<PreviewMesh>,Without<PreviewCamera>)>,mut meshes:ResMut<Assets<Mesh>>){
 let active=matches!(s.screen,Screen::Home|Screen::Shop|Screen::Inventory|Screen::Forge)&&!views.is_empty();
 for mut camera in &mut cameras{if camera.is_active!=active{camera.is_active=active;}}
 for (_,mut sprite,_,mut visible) in &mut fx{if *visible!=Visibility::Hidden||sprite.image!=Handle::<Image>::default(){*visible=Visibility::Hidden;*sprite=Sprite::default();}}
 if !active{preview.fitting=None;preview.elapsed=0.;preview.try_attack=false;preview.visual=Default::default();preview.shop_visual=Default::default();return;}
 let Some(lib)=lib else{return};
 if preview.fitting.is_none()||s.is_changed()||p.is_changed(){let selected=selection(&s,&p,&c);if preview.fitting.as_ref().map(|f|&f.selection)!=Some(&selected){preview.elapsed=0.;preview.try_attack=false;preview.visual=Default::default();preview.shop_visual=Default::default();preview.fitting=fitting(&lib,selected);}}
 let Some(fit)=preview.fitting.as_ref()else{return};
 let duration=fit.attack.and_then(|name|lib.db.clips.get(name)).map(|clip|FrameWindow::full(clip).duration(clip)).unwrap_or(0.);
 let shop_sub=if preview.try_attack&&fit.selection.action==Move::Cast{crate::enchant::magic(&fit.actor.magic_id).map(|m|m.subtype.as_str())}else{None};
 let trial_duration=shop_sub.and_then(crate::magic_vfx_controller::shop_duration).map(|t|t.max(duration)).unwrap_or(duration);let pose_offset=shop_sub.map(crate::magic_vfx_controller::shop_pose_offset).unwrap_or(0.);
 let idle_duration=lib.db.clips.get(fit.idle).map(|clip|fit.idle_window.duration(clip)).unwrap_or(0.);
 // Keep the existing magic controller timing cap; weapon trials use real elapsed time.
 let delta=if fit.selection.action==Move::Cast{time.delta_secs().min(0.1)}else{time.delta_secs()};
 if preview.try_attack{if advance_trial(&mut preview.elapsed,delta,trial_duration){preview.try_attack=false;preview.visual=Default::default();preview.shop_visual=Default::default();}}
 else if idle_duration>0.{preview.elapsed=(preview.elapsed+delta).rem_euclid(idle_duration);}
 let preview=&mut *preview;let visual=&mut preview.visual;let shop_visual=&mut preview.shop_visual;let is_try=preview.try_attack;let elapsed=preview.elapsed;let fit=preview.fitting.as_ref().unwrap();
 let frame=if is_try{let Some(clip)=fit.attack.and_then(|name|lib.db.clips.get(name))else{return};sample(clip,elapsed+pose_offset,false)}else{let Some(clip)=lib.db.clips.get(fit.idle)else{return};sample_window(clip,elapsed,fit.idle_window,fit.loop_idle)};
 let mut verts=Vec::new();geometry(&fit.actor,&frame,&mut verts);if verts.is_empty(){verts=vec![[0.,0.,0.];3];}
 if let Ok((h,mut t))=q.single_mut(){*t=fit.fit;if let Some(mesh)=meshes.get_mut(&h.0){if mesh.count_vertices()==verts.len(){mesh.insert_attribute(Mesh::ATTRIBUTE_POSITION,verts);}else{*mesh=crate::rendering::mesh(verts);}}}
 // Trial-only decorations use the original ranged model or the original magic atlas. No simulated damage.
 if is_try{let Some(clip)=fit.attack.and_then(|name|lib.db.clips.get(name))else{return};let at=frame.points.get(9).copied().map(Vec2::from_array).unwrap_or(Vec2::ZERO);let scale=fit.fit.scale.x;let pos=at*scale+fit.fit.translation.truncate();let draws=match fit.selection.action{
 Move::Ranged=>equipment::ranged(&fit.actor.ranged_id).map(|m|vec![(Sprite{image:server.load(m.file.clone()),custom_size:Some(Vec2::from_array(m.size)*scale),..default()},Transform::from_xyz(pos.x,pos.y,2.))]).unwrap_or_default(),
 Move::Cast=>crate::enchant::magic(&fit.actor.magic_id).map(|m|crate::vfx::preview_controller_magic(&server,&m.subtype,elapsed,&frame,&fit.fit,(duration*60.).ceil() as u32,visual,shop_visual,clip)).unwrap_or_default(),_=>vec![]};
 for (i,mut sprite,mut t,mut visible) in &mut fx{if let Some((sp,tr))=draws.get(i.0){*sprite=sp.clone();*t=*tr;*visible=Visibility::Visible;}}}
}
#[cfg(test)]mod tests{use super::*;
 #[test]fn fitting_never_equips(){let c=Content::load();let mut p=Profile::default();p.equipped=c.profile.equipped.clone();let before=p.equipped.clone();let mut s=Session::default();s.go(Screen::Shop);s.filter=2;let pick=crate::menu::selected_item(&c,&p,&s).unwrap();let sel=selection(&s,&p,&c);assert_eq!(sel.gear[1],c.items[pick].id);assert_eq!(p.equipped,before);}
 #[test]fn interpolate_idle_seam(){let mk=|x|Frame{page:0,rect:[0.;4],offset:[0.;2],size:[0.;2],points:vec![[x,0.]]};let c=Clip{fps:30.,frames:vec![mk(0.),mk(10.)]};assert!((sample(&c,1.5/30.,true).points[0][0]-5.).abs()<0.001);assert_eq!(sample(&c,1.,false).points[0][0],10.);}
 #[test]fn reused_ruinbringer_clip_loops_only_source_idle(){
  let mut db=crate::assets::ClipDb{pages:1,clips:Default::default()};equipment::add_clips(&mut db);let clip=&db.clips["june_h"];
  let (w,looping)=idle_window("RuinBringer","june_h",clip);assert_eq!(w,FrameWindow{first:47,end:51});assert!(looping);
  let attack_start=&clip.frames[0].points;assert_ne!(sample_window(clip,0.,w,true).points.as_slice(),attack_start.as_slice());
  for fps in [15.,30.,60.,120.,144.]{for tick in 0..(fps as usize*10){let sampled=sample_window(clip,tick as f32/fps,w,true);for (i,p) in sampled.points.iter().enumerate(){for axis in 0..2{let lo=clip.frames[w.first..w.end].iter().map(|f|f.points[i][axis]).fold(f32::INFINITY,f32::min);let hi=clip.frames[w.first..w.end].iter().map(|f|f.points[i][axis]).fold(f32::NEG_INFINITY,f32::max);assert!(p[axis]>=lo-0.001&&p[axis]<=hi+0.001);}}}}
 }
 #[test]fn trial_ends_once_at_all_frame_rates(){for fps in [15.,30.,60.,120.,144.]{let mut elapsed=0.;let duration=51./30.;let mut completed=false;for _ in 0..(fps as usize*3){if advance_trial(&mut elapsed,1./fps,duration){completed=true;break;}}assert!(completed);assert_eq!(elapsed,0.);}let mut elapsed=0.;assert!(advance_trial(&mut elapsed,10.,1.));assert_eq!(elapsed,0.);}
 #[test]fn unknown_idle_holds_final_frame(){let mk=|x|Frame{page:0,rect:[0.;4],offset:[0.;2],size:[0.;2],points:vec![[x,0.]]};let c=Clip{fps:30.,frames:vec![mk(0.),mk(10.)]};let(w,looping)=idle_window("unknown","unknown",&c);assert!(!looping);assert_eq!(sample_window(&c,0.,w,looping).points[0][0],10.);assert_eq!(sample_window(&c,100.,w,looping).points[0][0],10.);}
 #[test]fn switching_equipment_screens_invalidates_trial(){let c=Content::load();let mut p=Profile::default();p.equipped=c.profile.equipped.clone();let mut s=Session::default();s.go(Screen::Shop);let first=selection(&s,&p,&c);s.screen=Screen::Forge;assert_ne!(first,selection(&s,&p,&c));}

 #[test]fn every_imported_weapon_idle_is_bounded(){
  let mut db:crate::assets::ClipDb=serde_json::from_str(include_str!("../assets/fight/clips.json")).unwrap();equipment::add_clips(&mut db);
  let items:BTreeMap<String,equipment::Item>=serde_json::from_str(include_str!("../assets/equipment/items.json")).unwrap();let mut count=0;
  for (id,item) in items{if item.kind!="Weapon"{continue;}count+=1;let mut actor=Actor::new(0.,1.,Weapon::Fists);equipment::equip(&mut actor,id,String::new(),String::new(),String::new());let name=actor.clip();let clip=&db.clips[name];let(w,looping)=idle_window(equipment::family(&actor),name,clip);assert!(w.valid(clip));assert!(looping,"unexpected unverified idle {name}");assert!(sample_window(clip,60.,w,looping).points.len()>=67);}
  assert_eq!(count,236);
 }

}
