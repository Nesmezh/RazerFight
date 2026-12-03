//! Source Custom/SimpleQuadGradient shader, white-texture variant.
use bevy::{prelude::*,render::render_resource::{AsBindGroup,ShaderRef,ShaderType},ui::{UiMaterial,UiMaterialPlugin,MaterialNode}};
use serde::Deserialize;
use std::collections::BTreeMap;
#[derive(Deserialize)]struct Preset{color:[f32;4],mask:[f32;4],params:[f32;4]}
#[derive(Clone,Copy,Debug,ShaderType)]struct Params{color:Vec4,mask:Vec4,gradient:Vec4}
#[derive(Asset,TypePath,AsBindGroup,Clone,Debug)]struct GradientMaterial{#[uniform(0)]params:Params}
impl UiMaterial for GradientMaterial{fn fragment_shader()->ShaderRef{"shaders/ui_gradient_preview24.wgsl".into()}}
#[derive(Resource)]struct Gradients(BTreeMap<String,Handle<GradientMaterial>>);
#[derive(Component)]pub(crate) struct ShopFader;
fn load(mut cmd:Commands,mut materials:ResMut<Assets<GradientMaterial>>){
    let presets:BTreeMap<String,Preset>=serde_json::from_str(include_str!("../assets/data/ui_gradient_preview24.json")).expect("original UI gradients");
    cmd.insert_resource(Gradients(presets.into_iter().map(|(key,p)| (key,materials.add(GradientMaterial{params:Params{color:Vec4::from_array(p.color),mask:Vec4::from_array(p.mask),gradient:Vec4::from_array(p.params)}}))).collect()));
}
fn apply(mut cmd:Commands,gradients:Res<Gradients>,q:Query<Entity,(With<ShopFader>,Without<MaterialNode<GradientMaterial>>)>) {
    if let Some(h)=gradients.0.get("ShopBottomPanelFader"){for e in &q{cmd.entity(e).insert(MaterialNode(h.clone()));}}
}
// Source grayscale fragment equation; assignment to level-locked shop cards
// is a port-side choice, not a recovered Unity prefab material reference.
#[derive(Component)]pub(crate) struct LockedItemGrayscale;
#[derive(Clone,Copy,Debug,ShaderType)]struct GrayParams{tint:Vec4}
#[derive(Asset,TypePath,AsBindGroup,Clone,Debug)]struct GrayMaterial{
    #[uniform(0)]params:GrayParams,
    #[texture(1)]#[sampler(2)]atlas:Handle<Image>,
}
impl UiMaterial for GrayMaterial{fn fragment_shader()->ShaderRef{"shaders/ui_grayscale_preview37.wgsl".into()}}
fn apply_grayscale(mut cmd:Commands,images:Res<Assets<Image>>,mut materials:ResMut<Assets<GrayMaterial>>,q:Query<(Entity,&ImageNode),(With<LockedItemGrayscale>,Without<MaterialNode<GrayMaterial>>)>) {
    // Keep the normal icon until the texture is actually available. The shop
    // supplies explicit node sizes; the material inherits the same UI clipping.
    for (entity,image) in &q {
        if images.get(&image.image).is_none(){continue;}
        let c=image.color.to_linear();
        let handle=materials.add(GrayMaterial{params:GrayParams{tint:Vec4::new(c.red,c.green,c.blue,c.alpha)},atlas:image.image.clone()});
        cmd.entity(entity).remove::<ImageNode>().insert(MaterialNode(handle));
    }
}
// Original opaque UI fragment. Only MapFit nodes use it: all map images
// in the validated catalogue have alpha=255 everywhere. Child markers and
// explicit map dimensions are left untouched. This is a port-side binding.
#[derive(Clone,Copy,Debug,ShaderType)]struct OpaqueParams{tint:Vec4,sample_add:Vec4}
#[derive(Asset,TypePath,AsBindGroup,Clone,Debug)]struct OpaqueUiMaterial{
    #[uniform(0)]params:OpaqueParams,
    #[texture(1)]#[sampler(2)]atlas:Handle<Image>,
}
impl UiMaterial for OpaqueUiMaterial{fn fragment_shader()->ShaderRef{"shaders/ui_opaque_preview37_1.wgsl".into()}}
fn apply_opaque_map(mut cmd:Commands,images:Res<Assets<Image>>,mut materials:ResMut<Assets<OpaqueUiMaterial>>,q:Query<(Entity,&ImageNode),(With<crate::menu_fidelity::MapFit>,Without<MaterialNode<OpaqueUiMaterial>>)>) {
    for (entity,image) in &q {
        if images.get(&image.image).is_none(){continue;}
        let c=image.color.to_linear();
        let handle=materials.add(OpaqueUiMaterial{params:OpaqueParams{tint:Vec4::new(c.red,c.green,c.blue,c.alpha),sample_add:Vec4::ZERO},atlas:image.image.clone()});
        cmd.entity(entity).remove::<ImageNode>().insert(MaterialNode(handle));
    }
}
pub(crate) fn plugin(app:&mut App){app.add_plugins((UiMaterialPlugin::<GradientMaterial>::default(),UiMaterialPlugin::<GrayMaterial>::default(),UiMaterialPlugin::<OpaqueUiMaterial>::default())).add_systems(Startup,load).add_systems(Update,(apply,apply_grayscale,apply_opaque_map).after(crate::menu::draw));}
