//! Original TMP glyph tables/atlases with orthographic SDF shaders.
//! Narrow opt-in for static menu text; shaped/unsupported text stays Bevy Text.
use bevy::{prelude::*,render::render_resource::{AsBindGroup,ShaderRef,ShaderType},ui::{UiMaterial,UiMaterialPlugin,MaterialNode,FocusPolicy}};
use serde::Deserialize;
use std::{collections::BTreeMap,sync::OnceLock};
#[derive(Deserialize)]struct Glyph{metrics:[f32;5],rect:[u32;4]}
#[derive(Deserialize)]struct Face{file:String,size:[u32;2],point_size:f32,line_height:f32,ascent:f32,descent:f32,baseline:f32,padding:f32,material:BTreeMap<String,serde_json::Value>,chars:BTreeMap<u32,Glyph>}
#[derive(Deserialize)]struct Db{faces:BTreeMap<String,Face>}
fn db()->&'static Db{static DB:OnceLock<Db>=OnceLock::new();DB.get_or_init(||serde_json::from_str(include_str!("../assets/data/tmp_preview22.json")).expect("original TMP data"))}
impl Face{fn prop(&self,name:&str)->f32{self.material[name].as_f64().unwrap() as f32}fn color(&self,name:&str)->Vec4{let a=self.material[name].as_array().unwrap();Vec4::new(a[0].as_f64().unwrap() as f32,a[1].as_f64().unwrap() as f32,a[2].as_f64().unwrap() as f32,a[3].as_f64().unwrap() as f32)}}
#[derive(Clone,Copy,Debug,PartialEq,ShaderType)]struct Params{face:Vec4,outline:Vec4,rect:Vec4,shape:Vec4,settings:Vec4}
#[derive(Asset,TypePath,AsBindGroup,Clone,Debug)]pub(crate) struct TmpMaterial{#[uniform(0)]params:Params,#[texture(1)]#[sampler(2)]atlas:Handle<Image>}
impl UiMaterial for TmpMaterial{fn fragment_shader()->ShaderRef{"shaders/tmp_distance_field_preview22.wgsl".into()}}
#[derive(Resource,Default)]struct Atlases(BTreeMap<String,Handle<Image>>);
fn load(mut cmd:Commands,s:Res<AssetServer>){cmd.insert_resource(Atlases(db().faces.iter().map(|(key,f)|(key.clone(),s.load(f.file.clone()))).collect()));}
#[derive(Component)]pub(crate) struct Label{value:String,size:f32,color:Color,fallback:Entity,face:&'static str,mobile:bool,rendered:Option<(Entity,f32)>}
impl Label{pub(crate) fn new(value:String,size:f32,color:Color,fallback:Entity,face:&'static str,mobile:bool)->Self{Self{value,size,color,fallback,face,mobile,rendered:None}}}
#[derive(Debug)]struct Quad{pos:Vec2,size:Vec2,rect:Vec4}
/// Restrict this layout to independent Latin glyphs. No false claim of shaping
/// or recovered kerning. Missing glyph -> fallback for the whole label.
fn layout(face:&Face,text:&str)->Option<(Vec2,Vec<Quad>)>{
 if text.is_empty()||text.chars().count()>64||!text.chars().all(|c|c.is_ascii_graphic()||c==' '||c=='·'){return None;}
 let mut pen=0.;let mut quads=Vec::new();let mut lo=Vec2::ZERO;let mut hi=Vec2::new(0.,face.line_height);let pad=face.padding;let baseline=(face.ascent-face.baseline).max(0.);
 for c in text.chars(){let g=face.chars.get(&(c as u32))?;let [gw,gh,bx,by,advance]=g.metrics;let [x,y,w,h]=g.rect;
  if w>0&&h>0&&gw>0.&&gh>0.{let size=Vec2::new(gw+2.*pad,gh+2.*pad);let pos=Vec2::new(pen+bx-pad,baseline-by-pad);
   let rect=Vec4::new((x as f32-pad).max(0.)/face.size[0] as f32,(y as f32-pad).max(0.)/face.size[1] as f32,((x+w) as f32+pad).min(face.size[0] as f32)/face.size[0] as f32,((y+h) as f32+pad).min(face.size[1] as f32)/face.size[1] as f32);
   lo=lo.min(pos);hi=hi.max(pos+size);quads.push(Quad{pos,size,rect});}
  pen+=advance;
 }
 hi.x=hi.x.max(pen);for q in &mut quads{q.pos-=lo;}let size=hi-lo;if size.min_element()<=0.||quads.is_empty(){return None;}Some((size,quads))
}
fn draw(mut cmd:Commands,atlases:Option<Res<Atlases>>,images:Res<Assets<Image>>,mut materials:ResMut<Assets<TmpMaterial>>,mut labels:Query<(Entity,&ComputedNode,&mut Label)>,mut fallback_nodes:Query<&mut Node,Without<Label>>){
 let Some(atlases)=atlases else{return};
 for (entity,node,mut label) in &mut labels{
  let Some(face)=db().faces.get(label.face) else{continue};let Some(atlas)=atlases.0.get(label.face) else{continue};
  if images.get(atlas).is_none(){continue;}
  let Some((extent,quads))=layout(face,&label.value) else{continue};let available=node.size()*node.inverse_scale_factor();
  if available.min_element()<=1.{continue;}
  let scale=(label.size/face.point_size).min(available.x/extent.x).min(available.y/extent.y);
  if !scale.is_finite()||scale<=0.{continue;}
  if label.rendered.is_some_and(|(_,old)|(old-scale).abs()<0.001){continue;}
  let Ok(mut fallback)=fallback_nodes.get_mut(label.fallback) else{continue};
  if let Some((old,_))=label.rendered.take(){cmd.entity(old).despawn();}
  let group=cmd.spawn((Node{width:Val::Px(extent.x*scale),height:Val::Px(extent.y*scale),flex_shrink:0.,..default()},FocusPolicy::Pass)).id();cmd.entity(entity).add_child(group);
  let c=label.color.to_linear();let tint=Vec4::new(c.red,c.green,c.blue,c.alpha);let col=face.color("_FaceColor");
  let face_col=Vec4::new(col.x*tint.x,col.y*tint.y,col.z*tint.z,col.w);let ratio=face.prop("_ScaleRatioA");
  for quad in quads{let m=materials.add(TmpMaterial{params:Params{face:face_col,outline:face.color("_OutlineColor"),rect:quad.rect,shape:Vec4::new(face.prop("_GradientScale"),(face.prop("_WeightNormal")*0.25+face.prop("_FaceDilate"))*ratio,face.prop("_OutlineWidth")*ratio,face.prop("_OutlineSoftness")*ratio),settings:Vec4::new(face.prop("_Sharpness"),if label.mobile{1.}else{0.},tint.w,0.)},atlas:atlas.clone()});
   let glyph=cmd.spawn((Node{position_type:PositionType::Absolute,left:Val::Px(quad.pos.x*scale),top:Val::Px(quad.pos.y*scale),width:Val::Px(quad.size.x*scale),height:Val::Px(quad.size.y*scale),..default()},MaterialNode(m),FocusPolicy::Pass)).id();cmd.entity(group).add_child(glyph);
  }
  fallback.display=Display::None;label.rendered=Some((group,scale));
 }
}
pub(crate) fn plugin(app:&mut App){app.add_plugins(UiMaterialPlugin::<TmpMaterial>::default()).add_systems(Startup,load).add_systems(Update,draw.after(crate::menu::draw));}
#[cfg(test)]mod tests{use super::*;
 #[test]fn exact_source_tables_and_fallback(){assert_eq!(db().faces.len(),5);for f in db().faces.values(){assert_eq!(f.chars.len(),229);assert!(f.ascent>f.baseline&&f.baseline>f.descent);let (size,q)=layout(f,"SHADOW FIGHT 2").unwrap();assert_eq!(q.len(),12);assert!(size.min_element()>0.);assert!(q.iter().all(|v|v.rect.min_element()>=0.&&v.rect.max_element()<=1.));assert!(layout(f,"Тень").is_none());}}
}
