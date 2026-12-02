//! Render-only planar shadows on the port's shared fight floor. The extracted
//! Unity screen-space shader needs a depth/shadow-map pipeline that this 2D port
//! does not have; projection, contact and blur below are reconstructed.
use bevy::{prelude::*,asset::RenderAssetUsages,render::{mesh::VertexAttributeValues,render_resource::{Extent3d,TextureDimension,TextureFormat},view::NoFrustumCulling}};
use crate::{rendering::{ShadowCaster,StaticProp},dynamic_lighting::LightUniform};
const W:usize=512;const H:usize=64;const DX:f32=4.;const DY:f32=2.;const FLOOR:f32=-174.;const LEFT:f32=-1024.;const BOTTOM:f32=-32.;
const CONTACT_HEIGHT:f32=24.;const GROUND_ROW:f32=(BOTTOM+H as f32*DY)/DY;
#[derive(Component)]pub(crate) struct GroundShadow;
#[derive(Resource)]pub(crate) struct ShadowMask{image:Handle<Image>,cast:Vec<u8>,scratch:Vec<u8>,soft:Vec<u8>,contact:Vec<u8>,last_cast:Vec<u8>,last_contact:Vec<u8>,pixels:Vec<u8>}
pub(crate) fn setup(mut commands:Commands,mut images:ResMut<Assets<Image>>){
 let image=images.add(Image::new_fill(Extent3d{width:W as u32,height:H as u32,depth_or_array_layers:1},TextureDimension::D2,&[5,4,3,0],TextureFormat::Rgba8UnormSrgb,RenderAssetUsages::default()));
 commands.spawn((GroundShadow,Sprite{image:image.clone(),custom_size:Some(Vec2::new(W as f32*DX,H as f32*DY)),..default()},Transform::from_xyz(0.,FLOOR+BOTTOM+H as f32*DY*0.5,0.1),Visibility::Hidden,NoFrustumCulling));
 commands.insert_resource(ShadowMask{image,cast:vec![0;W*H],scratch:vec![0;W*H],soft:vec![0;W*H],contact:vec![0;W],last_cast:vec![0;W*H],last_contact:vec![0;W],pixels:[5,4,3,0].repeat(W*H)});
}
// All inputs are in the same camera-relative world coordinates as the VFX lights.
// A bounded continuous weighted direction avoids switching abruptly between lights.
fn slope(center:Vec2,lights:&LightUniform)->f32{
 let mut sum=0.;let mut weight=0.;
 for (p,c) in lights.positions.iter().zip(lights.colors.iter()){
  if p.w<=0.||p.z<=0.||!p.is_finite()||!c.is_finite(){continue;}
  let delta=center-Vec2::new(p.x,p.y);let a=(1.-delta.length_squared()/(p.z*p.z)).clamp(0.,1.);
  let w=a*a*c.truncate().max_element().clamp(0.,1.)*4.;
  let away=(delta.x/(p.y-FLOOR).abs().max(85.)).clamp(-1.1,1.1);
  sum+=away*w;weight+=w;
 }(0.22+sum)/(1.+weight)
}
fn project(p:Vec3,s:f32)->Vec2{let h=(p.y-FLOOR).clamp(0.,650.);Vec2::new((p.x+h*s-LEFT)/DX,GROUND_ROW-h*0.085/DY)}
fn span(lo:f32,hi:f32,width:usize)->Option<(usize,usize)>{
 if !lo.is_finite()||!hi.is_finite()||lo>hi||hi<0.5||lo>width as f32-0.5{return None;}
 let a=(lo-0.5).ceil().max(0.) as usize;let b=(hi-0.5).floor().min(width as f32-1.) as usize;(a<=b).then_some((a,b))
}
// Scan convert the union of triangles. Repeated, intersecting or reversed faces
// cannot accumulate darkness: occupancy is written, never alpha-blended.
fn raster(mask:&mut [u8],p:[Vec2;3]){
 if !p.iter().all(|v|v.is_finite()){return;}
 let lo=p.iter().map(|v|v.y).fold(f32::INFINITY,f32::min);let hi=p.iter().map(|v|v.y).fold(f32::NEG_INFINITY,f32::max);
 let Some((a,b))=span(lo,hi,H)else{return;};
 for row in a..=b{let y=row as f32+0.5;let mut left=f32::INFINITY;let mut right=f32::NEG_INFINITY;
  for i in 0..3{let u=p[i];let v=p[(i+1)%3];if (u.y<=y&&y<v.y)||(v.y<=y&&y<u.y){let x=u.x+(v.x-u.x)*(y-u.y)/(v.y-u.y);left=left.min(x);right=right.max(x);}}
  if let Some((l,r))=span(left,right,W){mask[row*W+l..=row*W+r].fill(255);}
 }
}
fn contact_span(columns:&mut [u8],p:[Vec3;3]){
 let h=p.map(|v|v.y-FLOOR);let min=h.into_iter().fold(f32::INFINITY,f32::min);if min>=CONTACT_HEIGHT{return;}
 let mut lo=f32::INFINITY;let mut hi=f32::NEG_INFINITY;
 for i in 0..3{let j=(i+1)%3;if h[i]<CONTACT_HEIGHT{lo=lo.min(p[i].x);hi=hi.max(p[i].x);}
  if (h[i]<CONTACT_HEIGHT)!=(h[j]<CONTACT_HEIGHT){let x=p[i].x+(p[j].x-p[i].x)*(CONTACT_HEIGHT-h[i])/(h[j]-h[i]);lo=lo.min(x);hi=hi.max(x);}}
 let strength=((1.-min.max(0.)/CONTACT_HEIGHT)*255.).round() as u8;
 stamp(columns,lo,hi,strength);
}
fn stamp(columns:&mut [u8],lo:f32,hi:f32,strength:u8){if let Some((l,r))=span((lo-LEFT-3.)/DX,(hi-LEFT+3.)/DX,W){for x in &mut columns[l..=r]{*x=(*x).max(strength);}}}
fn blur(src:&[u8],dst:&mut [u8],vertical:bool){const K:[u16;5]=[1,4,6,4,1];for y in 0..H{for x in 0..W{let mut n=0u16;for (i,k) in K.iter().enumerate(){let d=i as isize-2;let xx=x as isize+if vertical{0}else{d};let yy=y as isize+if vertical{d}else{0};if xx>=0&&xx<W as isize&&yy>=0&&yy<H as isize{n+=*k*src[yy as usize*W+xx as usize] as u16;}}dst[y*W+x]=((n+8)/16) as u8;}}}
fn compose(mask:&mut ShadowMask){
 blur(&mask.cast,&mut mask.scratch,false);blur(&mask.scratch,&mut mask.soft,true);
 for x in 0..W{let mut contact=0u16;for (i,k) in [1u16,2,3,4,5,4,3,2,1].iter().enumerate(){let q=x as isize+i as isize-4;if q>=0&&q<W as isize{contact+=*k*mask.contact[q as usize] as u16;}}
  let c=contact as f32/(25.*255.);for y in 0..H{let d=((y as f32+0.5-GROUND_ROW)*DY/11.).abs();let falloff=(1.-d*d).max(0.).powi(2);let ground=(c*falloff*65.).round() as u8;let cast=((mask.soft[y*W+x] as u16*34+127)/255) as u8;mask.pixels[(y*W+x)*4+3]=cast.max(ground);}}
}
pub(crate) fn render_shadows(session:Res<crate::campaign::Session>,fight:Res<crate::core::Fight>,lights:Res<crate::dynamic_lighting::Lighting>,meshes:Res<Assets<Mesh>>,mut images:ResMut<Assets<Image>>,mut mask:ResMut<ShadowMask>,sources:Query<(&Mesh2d,&Transform,&Visibility),With<ShadowCaster>>,props:Query<(&Sprite,&Transform,&Visibility),(With<StaticProp>,Without<GroundShadow>)>,mut output:Query<&mut Visibility,(With<GroundShadow>,Without<ShadowCaster>,Without<StaticProp>)>){
 let Ok(mut vis)=output.single_mut()else{return;};if !session.battle_visible()||!fight.ready{*vis=Visibility::Hidden;return;}
 let mask=&mut *mask;mask.cast.fill(0);mask.contact.fill(0);
 for (h,t,v) in &sources{if *v==Visibility::Hidden{continue;}
  let Some(VertexAttributeValues::Float32x3(vertices))=meshes.get(&h.0).and_then(|m|m.attribute(Mesh::ATTRIBUTE_POSITION))else{continue;};
  if vertices.len()<3{continue;}
  let mut lo=Vec2::splat(f32::INFINITY);let mut hi=Vec2::splat(f32::NEG_INFINITY);
  for p in vertices{let v=t.transform_point(Vec3::from_array(*p)).truncate();if v.is_finite(){lo=lo.min(v);hi=hi.max(v);}}
  if !lo.is_finite()||!hi.is_finite(){continue;}let s=slope((lo+hi)*0.5,&lights.0);
  for tri in vertices.chunks_exact(3){let p=[tri[0],tri[1],tri[2]].map(|v|t.transform_point(Vec3::from_array(v)));if !p.iter().all(|v|v.is_finite()){continue;}
   raster(&mut mask.cast,p.map(|v|project(v,s)));contact_span(&mut mask.contact,p);
  }
 }
 // Static punching bags have no source mesh. Only an approximate footprint,
 // not a fabricated projected silhouette, is contributed for these sprites.
 for (sprite,t,v) in &props{if *v==Visibility::Hidden{continue;}if let Some(size)=sprite.custom_size{let half=size.x*t.scale.x.abs()*0.22;let bottom=t.translation.y-size.y*t.scale.y.abs()*0.5;let h=(bottom-FLOOR).max(0.);if h<CONTACT_HEIGHT{stamp(&mut mask.contact,t.translation.x-half,t.translation.x+half,((1.-h/CONTACT_HEIGHT)*255.).round() as u8);}}}
 if !mask.cast.iter().any(|&v|v!=0)&&!mask.contact.iter().any(|&v|v!=0){*vis=Visibility::Hidden;return;}
 if mask.cast!=mask.last_cast||mask.contact!=mask.last_contact{
  compose(mask);mask.last_cast.copy_from_slice(&mask.cast);mask.last_contact.copy_from_slice(&mask.contact);
 }
 // Retain CPU pixels and avoid GPU uploads if the rasterized result is unchanged.
 if let Some(image)=images.get(&mask.image){if image.data.as_deref()!=Some(mask.pixels.as_slice()){if let Some(image)=images.get_mut(&mask.image){if let Some(data)=image.data.as_mut().filter(|d|d.len()==mask.pixels.len()){data.copy_from_slice(&mask.pixels);}else{image.data=Some(mask.pixels.clone());}}}}
 *vis=Visibility::Visible;
}
#[cfg(test)]mod tests{use super::*;
 #[test]fn projection_and_light(){let mut lights=LightUniform::default();assert_eq!(slope(Vec2::ZERO,&lights),0.22);lights.positions[0]=Vec4::new(100.,50.,500.,1.);lights.colors[0]=Vec4::ONE;assert!(slope(Vec2::ZERO,&lights)<0.);lights.positions[0].x=-100.;assert!(slope(Vec2::ZERO,&lights)>0.22);let p=Vec3::new(20.,FLOOR,0.);assert_eq!(project(p,-1.),project(p,1.));}
 #[test]fn union_and_contact(){let mut m=vec![0;W*H];let p=[Vec2::new(4.,4.),Vec2::new(20.,4.),Vec2::new(4.,20.)];raster(&mut m,p);let old=m.clone();raster(&mut m,[p[2],p[1],p[0]]);assert_eq!(old,m);assert!(m.contains(&255));let mut c=vec![0;W];contact_span(&mut c,[Vec3::new(0.,FLOOR+25.,0.),Vec3::new(10.,FLOOR+30.,0.),Vec3::new(-10.,FLOOR+40.,0.)]);assert!(c.iter().all(|&x|x==0));contact_span(&mut c,[Vec3::new(0.,FLOOR,0.),Vec3::new(10.,FLOOR+20.,0.),Vec3::new(-10.,FLOOR+40.,0.)]);assert!(c.contains(&255));}
}
