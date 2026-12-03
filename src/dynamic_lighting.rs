//! Bounded real-time point illumination from recovered emissive frame art.
//! Light color is measured from source pixels; attenuation and intensity are reconstructed.
use bevy::{prelude::*,render::{mesh::MeshVertexBufferLayoutRef,render_resource::{AsBindGroup,BlendComponent,BlendFactor,BlendOperation,BlendState,RenderPipelineDescriptor,ShaderRef,ShaderType,SpecializedMeshPipelineError},view::NoFrustumCulling},sprite::{AlphaMode2d,Material2d,Material2dKey,Material2dPlugin}};
use serde::Deserialize;
use std::{collections::BTreeMap,sync::OnceLock};
pub(crate) const MAX_LIGHTS:usize=8;
#[derive(Clone,Copy,Debug,PartialEq,ShaderType)]
pub(crate) struct LightUniform{pub(crate) positions:[Vec4;MAX_LIGHTS],pub(crate) colors:[Vec4;MAX_LIGHTS]}
impl Default for LightUniform{fn default()->Self{Self{positions:[Vec4::ZERO;MAX_LIGHTS],colors:[Vec4::ZERO;MAX_LIGHTS]}}}
#[derive(Resource,Default)]pub(crate) struct Lighting(pub(crate) LightUniform,pub(crate) LightUniform);
#[derive(Deserialize)]struct Sample{rect:[f32;4],rgb:[f32;3],power:f32}
#[derive(Deserialize)]struct Profiles{combat:BTreeMap<String,Vec<Sample>>,arena:BTreeMap<String,Vec<Sample>>}
fn profiles()->&'static Profiles{static DB:OnceLock<Profiles>=OnceLock::new();DB.get_or_init(||serde_json::from_str(include_str!("../assets/data/lighting_preview38.json")).expect("lighting profiles"))}
fn sample(sprite:&Sprite,arena:bool)->Option<&'static Sample>{let path=sprite.image.path()?.path().to_str()?;let rect=sprite.rect?;let frames=if arena{&profiles().arena}else{&profiles().combat};frames.get(path)?.iter().find(|s|s.rect==[rect.min.x,rect.min.y,rect.max.x,rect.max.y])}
#[derive(Deserialize)]struct Centroid{rect:[f32;4],center:[f32;2]}
#[derive(Deserialize)]struct Centroids{combat:BTreeMap<String,Vec<Centroid>>,arena:BTreeMap<String,Vec<Centroid>>}
fn centroid(sprite:&Sprite,arena:bool)->Vec2{static DB:OnceLock<Centroids>=OnceLock::new();let db=DB.get_or_init(||serde_json::from_str(include_str!("../assets/data/lighting_preview38_1.json")).expect("lighting centroids"));let Some(path)=sprite.image.path().and_then(|p|p.path().to_str())else{return Vec2::ZERO;};let Some(rect)=sprite.rect else{return Vec2::ZERO;};let files=if arena{&db.arena}else{&db.combat};files.get(path).and_then(|frames|frames.iter().find(|s|s.rect==[rect.min.x,rect.min.y,rect.max.x,rect.max.y])).map_or(Vec2::ZERO,|s|Vec2::from_array(s.center))}
#[derive(Clone)]struct Candidate{entity:u64,file:String,origin:Vec2,at:Vec2,radius:f32,rgb:Vec3,arena:bool}
fn pack(mut candidates:Vec<Candidate>)->LightUniform{
 // Adjacent atlas-frame crossfades represent one source, not two lights.
 candidates.sort_by_key(|c|c.entity);let mut merged:Vec<Candidate>=Vec::new();
 for c in candidates{if !c.arena{if let Some(p)=merged.iter_mut().find(|p|!p.arena&&p.file==c.file&&p.origin.distance_squared(c.origin)<1.&& (p.radius-c.radius).abs()<1.){let a=p.rgb.max_element();let b=c.rgb.max_element();p.at=(p.at*a+c.at*b)/(a+b).max(0.000001);p.rgb=(p.rgb+c.rgb).min(Vec3::splat(0.65));continue;}}merged.push(c);}
 merged.sort_by(|a,b|b.rgb.max_element().total_cmp(&a.rgb.max_element()).then_with(||a.entity.cmp(&b.entity)));
 let mut result=LightUniform::default();for (i,c) in merged.into_iter().take(MAX_LIGHTS).enumerate(){result.positions[i]=Vec4::new(c.at.x,c.at.y,c.radius,1.);result.colors[i]=c.rgb.extend(0.);}result
}
fn candidate(entity:Entity,sprite:&Sprite,t:&Transform,arena:bool,preview:bool)->Option<Candidate>{
 let p=sample(sprite,arena)?;let local=sprite.custom_size?;let size=local*t.scale.truncate().abs();let origin=t.translation.truncate();if !size.is_finite()||size.min_element()<=0.||!origin.is_finite(){return None;}
 let center=centroid(sprite,arena)*Vec2::new(if sprite.flip_x{-1.}else{1.},if sprite.flip_y{-1.}else{1.});
 let at=t.transform_point((center*local).extend(0.)).truncate();if !at.is_finite(){return None;}
 let tint=sprite.color.to_linear();let rgb=Vec3::from_array(p.rgb)*Vec3::new(tint.red,tint.green,tint.blue).clamp(Vec3::ZERO,Vec3::ONE)*(p.power*tint.alpha.clamp(0.,1.)*if arena{0.32}else{0.65});
 if !rgb.is_finite()||rgb.max_element()<0.001{return None;}
 let radius=(size.max_element()*if arena{0.65}else{1.15}).clamp(if preview{18.}else{55.},if arena{850.}else if preview{260.}else{420.});
 Some(Candidate{entity:entity.to_bits(),file:sprite.image.path()?.path().to_string_lossy().into_owned(),origin,at,radius,rgb,arena})
}
pub(crate) fn collect(session:Res<crate::campaign::Session>,fight:Res<crate::core::Fight>,images:Res<Assets<Image>>,mut lighting:ResMut<Lighting>,sources:Query<(Entity,&Sprite,&Transform,&Visibility,Option<&crate::vfx_materials::ArenaGlow>),Or<(With<crate::vfx::VfxSprite>,With<crate::vfx_materials::ArenaGlow>)>>,preview_sources:Query<(Entity,&Sprite,&Transform,&Visibility),With<crate::menu_preview::PreviewFx>>,cameras:Query<&Camera,With<crate::menu_preview::PreviewCamera>>){
 // The preview has its own render target and independent light slots.
 lighting.1=if cameras.iter().any(|c|c.is_active){pack(preview_sources.iter().filter_map(|(e,s,t,v)|if *v==Visibility::Visible&&images.get(&s.image).is_some(){candidate(e,s,t,false,true)}else{None}).collect())}else{LightUniform::default()};
 if !session.battle_visible()||!fight.ready{lighting.0=LightUniform::default();return;}
 let mut candidates=Vec::new();for (entity,sprite,t,visible,arena) in &sources{
  if *visible!=Visibility::Visible||images.get(&sprite.image).is_none(){continue;}
  if let Some(c)=candidate(entity,sprite,t,arena.is_some(),false){candidates.push(c);}
 }
 lighting.0=pack(candidates);
}
// A surface receiver uses the source layer's exact texture, alpha, geometry and draw depth.
// This is an additive diffuse contribution, not a second alpha-composited sprite.
#[derive(Component,Clone,Copy)]pub(crate) struct EnvironmentReceiver(pub(crate) f32);
const SURFACE_OFFSET:f32=0.00002;
#[derive(Clone,Copy,Debug,PartialEq,ShaderType)]struct SurfaceUniform{lights:LightUniform,tint:Vec4,rect:Vec4,params:Vec4}
#[derive(Asset,TypePath,AsBindGroup,Clone,Debug)]struct EnvironmentLight{#[uniform(0)] surface:SurfaceUniform,#[texture(1)] #[sampler(2)] atlas:Option<Handle<Image>>}
impl Material2d for EnvironmentLight{
 fn fragment_shader()->ShaderRef{"shaders/environment_surface_preview38_2.wgsl".into()}
 fn alpha_mode(&self)->AlphaMode2d{AlphaMode2d::Blend}
 fn specialize(descriptor:&mut RenderPipelineDescriptor,_:&MeshVertexBufferLayoutRef,_:Material2dKey<Self>)->Result<(),SpecializedMeshPipelineError>{
  let blend=BlendState{color:BlendComponent{src_factor:BlendFactor::One,dst_factor:BlendFactor::One,operation:BlendOperation::Add},alpha:BlendComponent{src_factor:BlendFactor::Zero,dst_factor:BlendFactor::One,operation:BlendOperation::Add}};
  if let Some(fragment)=descriptor.fragment.as_mut(){for target in fragment.targets.iter_mut().flatten(){target.blend=Some(blend);}}Ok(())
 }
}
#[derive(Component)]struct SurfaceSlot;
#[derive(Default)]struct SurfacePool{quad:Option<Handle<Mesh>>,slots:BTreeMap<Entity,Entity>}
fn receiver_gain(factor:f32)->f32{0.12+0.60*factor.clamp(0.,1.)}
fn local_lights(lights:&LightUniform,lo:Vec2,hi:Vec2)->Option<LightUniform>{
 if !lo.is_finite()||!hi.is_finite()||lo.x>hi.x||lo.y>hi.y{return None;}
 let mut result=LightUniform::default();let mut n=0;
 for (p,c) in lights.positions.iter().zip(lights.colors.iter()){
  if p.w<=0.||p.z<=0.{continue;}
  let at=Vec2::new(p.x,p.y);let closest=at.clamp(lo,hi);
  if at.distance_squared(closest)<p.z*p.z{result.positions[n]=*p;result.colors[n]=*c;n+=1;}
 }(n>0).then_some(result)
}
fn bounds(t:&Transform,points:impl IntoIterator<Item=Vec3>)->(Vec2,Vec2){let mut lo=Vec2::splat(f32::INFINITY);let mut hi=Vec2::splat(f32::NEG_INFINITY);for p in points{let at=t.transform_point(p).truncate();lo=lo.min(at);hi=hi.max(at);} (lo,hi)}
struct SurfaceDraw{owner:Entity,mesh:Handle<Mesh>,transform:Transform,uniform:SurfaceUniform,atlas:Option<Handle<Image>>}
fn environment(mut commands:Commands,lighting:Res<Lighting>,images:Res<Assets<Image>>,mut meshes:ResMut<Assets<Mesh>>,base_materials:Res<Assets<ColorMaterial>>,mut materials:ResMut<Assets<EnvironmentLight>>,
 sources:Query<(Entity,&Sprite,&Transform,&Visibility,Option<&EnvironmentReceiver>,Option<&crate::rendering::Backdrop>),Or<(With<EnvironmentReceiver>,With<crate::rendering::Backdrop>)>>,
 masked:Query<(Entity,&Mesh2d,&MeshMaterial2d<ColorMaterial>,&Transform,&Visibility,&EnvironmentReceiver),With<crate::live_arenas::LiveMaskPart>>,
 mut slots:Query<(&MeshMaterial2d<EnvironmentLight>,&mut Mesh2d,&mut Transform,&mut Visibility),(With<SurfaceSlot>,Without<Sprite>,Without<crate::live_arenas::LiveMaskPart>)>,mut pool:Local<SurfacePool>){
 pool.slots.retain(|owner,slot|{if sources.get(*owner).is_err()&&masked.get(*owner).is_err(){commands.entity(*slot).despawn();false}else{true}});
 // No persistent overlay from a previous arena or frame. No source visibility is modified.
 let mut draws=Vec::new();
 if lighting.0.positions.iter().any(|p|p.w>0.){
  for (owner,sprite,t,vis,receiver,backdrop) in &sources{
   if *vis!=Visibility::Visible||sprite.texture_atlas.is_some(){continue;}
   let Some(size)=sprite.custom_size else{continue;};
   if !size.is_finite()||size.min_element()<=0.{continue;}
   let solid=sprite.image.path().is_none()&&receiver.is_some();
   let rect=if solid{Rect::new(0.,0.,1.,1.)}else{let Some(image)=images.get(&sprite.image)else{continue;};let dim=image.texture_descriptor.size;sprite.rect.unwrap_or(Rect::new(0.,0.,dim.width as f32,dim.height as f32))};
   if rect.width()<=0.||rect.height()<=0.{continue;}
   let mut tr=*t;tr.scale.x*=size.x;tr.scale.y*=size.y;
   let (lo,hi)=bounds(&tr,[Vec3::new(-0.5,-0.5,0.),Vec3::new(-0.5,0.5,0.),Vec3::new(0.5,-0.5,0.),Vec3::new(0.5,0.5,0.)]);
   let Some(lights)=local_lights(&lighting.0,lo,hi)else{continue;};
   let c=sprite.color.to_linear();if c.alpha<=0.001{continue;}
   let gain=receiver_gain(receiver.map_or_else(||backdrop.map_or(0.1,|b|b.0),|r|r.0));
   let uniform=SurfaceUniform{lights,tint:Vec4::new(c.red,c.green,c.blue,c.alpha),rect:Vec4::new(rect.min.x,rect.min.y,rect.max.x,rect.max.y),params:Vec4::new(if sprite.flip_x{1.}else{0.},if sprite.flip_y{1.}else{0.},gain,if solid{2.}else{0.})};
   tr.translation.z+=SURFACE_OFFSET;let mesh=pool.quad.get_or_insert_with(||meshes.add(Rectangle::new(1.,1.))).clone();
   draws.push(SurfaceDraw{owner,mesh,transform:tr,uniform,atlas:(!solid).then(||sprite.image.clone())});
  }
  // Reuse the actual clipped SpriteMask mesh and original atlas UVs, not its bounding rectangle.
  for (owner,mesh,base,t,vis,receiver) in &masked{
   if *vis!=Visibility::Visible{continue;}
   let Some(base)=base_materials.get(&base.0)else{continue;};let Some(atlas)=base.texture.as_ref()else{continue;};if images.get(atlas).is_none(){continue;}
   let Some(bevy::render::mesh::VertexAttributeValues::Float32x3(vertices))=meshes.get(&mesh.0).and_then(|m|m.attribute(Mesh::ATTRIBUTE_POSITION))else{continue;};
   let (lo,hi)=bounds(t,vertices.iter().copied().map(Vec3::from_array));let Some(lights)=local_lights(&lighting.0,lo,hi)else{continue;};
   let c=base.color.to_linear();if c.alpha<=0.001{continue;}
   let uniform=SurfaceUniform{lights,tint:Vec4::new(c.red,c.green,c.blue,c.alpha),rect:Vec4::ZERO,params:Vec4::new(0.,0.,receiver_gain(receiver.0),1.)};
   let mut tr=*t;tr.translation.z+=SURFACE_OFFSET;draws.push(SurfaceDraw{owner,mesh:mesh.0.clone(),transform:tr,uniform,atlas:Some(atlas.clone())});
  }
 }
 let active:std::collections::BTreeSet<_>=draws.iter().map(|d|d.owner).collect();
 for (owner,slot) in &pool.slots{if !active.contains(owner){if let Ok((_,_,_,mut vis))=slots.get_mut(*slot){if *vis!=Visibility::Hidden{*vis=Visibility::Hidden;}}}}
 for d in draws{
  if let Some(slot)=pool.slots.get(&d.owner).copied(){if let Ok((h,mut mesh,mut tr,mut vis))=slots.get_mut(slot){
   if materials.get(&h.0).is_some_and(|m|m.surface!=d.uniform||m.atlas!=d.atlas){if let Some(m)=materials.get_mut(&h.0){m.surface=d.uniform;m.atlas=d.atlas.clone();}}
   if mesh.0!=d.mesh{mesh.0=d.mesh;}if *tr!=d.transform{*tr=d.transform;}if *vis!=Visibility::Visible{*vis=Visibility::Visible;}continue;
  }pool.slots.remove(&d.owner);}
  let mat=materials.add(EnvironmentLight{surface:d.uniform,atlas:d.atlas});let slot=commands.spawn((SurfaceSlot,Mesh2d(d.mesh),MeshMaterial2d(mat),d.transform,Visibility::Visible,NoFrustumCulling)).id();pool.slots.insert(d.owner,slot);
 }
}
pub(crate) fn plugin(app:&mut App){app.init_resource::<Lighting>().add_plugins(Material2dPlugin::<EnvironmentLight>::default()).add_systems(Update,(collect,environment.after(collect)).after(crate::vfx::render).after(crate::menu_preview::render).after(crate::live_arenas::update));}
#[cfg(test)]mod tests{use super::*;
 #[test]fn bounded_and_crossfade(){let c=Candidate{entity:1,file:"test".into(),origin:Vec2::ZERO,at:Vec2::ZERO,radius:100.,rgb:Vec3::splat(0.2),arena:false};let mut b=c.clone();b.entity=2;let out=pack(vec![b,c.clone()]);assert_eq!(out.colors[0].x,0.4);assert_eq!(out.positions[1],Vec4::ZERO);let out=pack((0..32).map(|i|Candidate{entity:i,origin:Vec2::new(i as f32*10.,0.),at:Vec2::new(i as f32*10.,0.),..c.clone()}).collect());assert!(out.positions.iter().all(|p|p.w==1.));}
 #[test]fn profiles_nonempty(){assert_eq!(profiles().combat.len(),45);assert!(profiles().arena.values().flatten().all(|s|s.power>=0.&&s.power<=1.));}
}
