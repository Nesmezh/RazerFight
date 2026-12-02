//! Original Mesh/Colored shader formula translated from the recovered GLES program.
//! Raw Unity shader programs and 9 material presets live in source_data/analysis.
//! Fighters use reconstructed dynamic normals from source 3D geometry (Preview 21).
use bevy::{prelude::*,render::render_resource::{AsBindGroup,ShaderRef,ShaderType},sprite::{AlphaMode2d,Material2d,Material2dPlugin}};
use serde::Deserialize;
use std::{collections::BTreeMap,sync::OnceLock};
#[derive(Clone,Copy,Debug,PartialEq,ShaderType)]
struct Params{fallback:Vec4,models_color:Vec4,override_color:Vec4,bottom:Vec4,middle:Vec4,top:Vec4,shifts:Vec4,outline:Vec4,settings:Vec4,lights:crate::dynamic_lighting::LightUniform}
#[derive(Deserialize,Debug)]
struct Original {
    #[serde(rename="_ModelsColor")] models_color:[f32;4],
    #[serde(rename="_Color")] override_color:[f32;4],
    #[serde(rename="_GradientColorBottom")] bottom:[f32;4],
    #[serde(rename="_GradientColorMiddle")] middle:[f32;4],
    #[serde(rename="_GradientColorTop")] top:[f32;4],
    #[serde(rename="_GradientShiftBottom")] shift_bottom:f32,
    #[serde(rename="_GradientShiftMiddle")] shift_middle:f32,
    #[serde(rename="_GradientShiftTop")] shift_top:f32,
    #[serde(rename="_TripleGradient")] triple:f32,
    #[serde(rename="_OutlineShift")] outline:[f32;4],
}
fn originals()->&'static BTreeMap<String,Original>{static DB:OnceLock<BTreeMap<String,Original>>=OnceLock::new();DB.get_or_init(||serde_json::from_str(include_str!("../assets/data/original_dojo_materials_preview20.json")).expect("original dojo materials"))}
// Do not guess links between a differently named arena and its material.
fn preset(location:&str)->Option<&'static Original>{originals().get(location.strip_suffix("_SE").unwrap_or(location))}
#[derive(Asset,TypePath,AsBindGroup,Clone,Debug)]
pub(crate) struct SilhouetteMaterial{#[uniform(0)] params:Params}
impl SilhouetteMaterial{
    pub(crate) fn new(color:Color)->Self{let c=color.to_linear();let fallback=Vec4::new(c.red,c.green,c.blue,c.alpha);Self{params:Params{fallback,models_color:Vec4::ZERO,override_color:Vec4::ZERO,bottom:Vec4::ZERO,middle:Vec4::ZERO,top:Vec4::ZERO,shifts:Vec4::ZERO,outline:Vec4::ZERO,settings:Vec4::ZERO,lights:Default::default()}}}
    fn set(&mut self,original:Option<&Original>){if let Some(p)=original{self.params.models_color=Vec4::from_array(p.models_color);self.params.override_color=Vec4::from_array(p.override_color);self.params.bottom=Vec4::from_array(p.bottom);self.params.middle=Vec4::from_array(p.middle);self.params.top=Vec4::from_array(p.top);self.params.shifts=Vec4::new(p.shift_bottom,p.shift_middle,p.shift_top,p.triple);self.params.outline=Vec4::from_array(p.outline);self.params.settings.x=1.;}else{self.params.settings.x=0.;}}
}
impl Material2d for SilhouetteMaterial{
    fn fragment_shader()->ShaderRef{"shaders/silhouette_colored_preview20.wgsl".into()}
    fn alpha_mode(&self)->AlphaMode2d{AlphaMode2d::Opaque}
}
fn sync(session:Res<crate::campaign::Session>,content:Res<crate::content::Content>,mut materials:ResMut<Assets<SilhouetteMaterial>>,lighting:Res<crate::dynamic_lighting::Lighting>,q:Query<(&MeshMaterial2d<SilhouetteMaterial>,Option<&crate::rendering::DroppedWeapon>,Option<&crate::menu_preview::PreviewMesh>)>){
    let key=if session.battle_visible(){session.arena.as_deref().or_else(||session.stage.and_then(|i|content.fights.get(i)).map(|st|st.location.as_str())).unwrap_or("dojo")}else{"menu"};
    let p=preset(key);
    // New meshes (e.g. summoned allies) can appear after the arena is loaded.
    // Compare uniforms before updating so unchanged handles do not trigger uploads.
    for (h,drop,preview) in &q {
        let Some(m)=materials.get(&h.0) else{continue};
        let mut next=m.clone();let p=if drop.is_some()||preview.is_some(){None}else{p};next.set(p);next.params.lights=lighting.0;if preview.is_some(){next.params.lights=lighting.1;}
        if next.params!=m.params {if let Some(m)=materials.get_mut(&h.0){*m=next;}}
    }
}
pub(crate) fn plugin(app:&mut App){app.add_plugins(Material2dPlugin::<SilhouetteMaterial>::default()).add_systems(Update,sync.after(crate::arena::apply).after(crate::dynamic_lighting::collect));}
#[cfg(test)]mod tests{use super::*;
#[test]fn recovered_materials_and_explicit_mapping(){assert_eq!(originals().len(),9);assert!(preset("dojo_hw22").is_some());assert!(preset("dojo_hw21_SE").is_some());assert!(preset("unknown").is_none());let mut m=SilhouetteMaterial::new(Color::BLACK);m.set(preset("dojo_hw22"));assert_eq!(m.params.settings.x,1.);assert_eq!(m.params.models_color,Vec4::new(0.,0.,0.,1.));m.set(None);assert_eq!(m.params.settings.x,0.);}}
