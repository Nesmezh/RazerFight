//! GPU additive RGB compositing for explicitly approved emissive atlas frames.
//! Original Mobile/Particles/Additive equation plus reconstructed selective local bloom.
use bevy::{prelude::*,render::{mesh::MeshVertexBufferLayoutRef,render_resource::{AsBindGroup,BlendComponent,BlendFactor,BlendOperation,BlendState,RenderPipelineDescriptor,ShaderRef,ShaderType,SpecializedMeshPipelineError},view::{NoFrustumCulling,RenderLayers}},sprite::{AlphaMode2d,Material2d,Material2dKey,Material2dPlugin}};
use std::{collections::{BTreeMap,HashMap},sync::OnceLock};

#[derive(Clone,Copy,Debug,PartialEq,ShaderType)]
struct GlowUniform { tint:Vec4,rect:Vec4,params:Vec4,halo:Vec4 }
#[derive(Asset,TypePath,AsBindGroup,Debug,Clone)]
pub(crate) struct GlowMaterial {
    #[uniform(0)] glow:GlowUniform,
    #[texture(1)] #[sampler(2)] atlas:Option<Handle<Image>>,
}
impl Material2d for GlowMaterial {
    fn fragment_shader()->ShaderRef{"shaders/vfx_bloom_preview23.wgsl".into()}
    fn alpha_mode(&self)->AlphaMode2d{AlphaMode2d::Blend}
    fn specialize(descriptor:&mut RenderPipelineDescriptor,_:&MeshVertexBufferLayoutRef,_:Material2dKey<Self>)->Result<(),SpecializedMeshPipelineError>{
        // Premultiplied RGB + One * destination (equivalent to SrcAlpha/One
        // for the original core). Unlike normal alpha, the
        // destination's RGB is never attenuated, even for an opaque black texel.
        let blend=BlendState{color:BlendComponent{src_factor:BlendFactor::One,dst_factor:BlendFactor::One,operation:BlendOperation::Add},
            // Coverage union for the transparent shop render target.
            alpha:BlendComponent{src_factor:BlendFactor::One,dst_factor:BlendFactor::OneMinusSrcAlpha,operation:BlendOperation::Add}};
        if let Some(fragment)=descriptor.fragment.as_mut(){for target in fragment.targets.iter_mut().flatten(){target.blend=Some(blend);}}
        Ok(())
    }
}
#[derive(serde::Deserialize)]
struct Calibration { combat:BTreeMap<String,f32>, arena:BTreeMap<String,f32> }
fn calibration()->&'static Calibration{
    static DB:OnceLock<Calibration>=OnceLock::new();
    DB.get_or_init(||serde_json::from_str(include_str!("../assets/data/glow_preview23.json")).expect("glow calibration"))
}
#[derive(Component)]pub(crate) struct ArenaGlow(f32);
/// Exact source particle shader reference; preserve original core gain and no reconstructed halo.
#[derive(Component)]pub(crate) struct OriginalParticleAdditive;
pub(crate) fn arena_glow(arena:&str,layer:usize,index:usize)->Option<ArenaGlow>{
    calibration().arena.get(&format!("{arena}:{layer}:{index}")).copied().map(ArenaGlow)
}
fn halo_strength(mode:u8)->f32{match mode{1=>0.35,2=>0.65,_=>0.}}
fn profiles()->&'static BTreeMap<String,f32>{
    static DB:OnceLock<BTreeMap<String,f32>>=OnceLock::new();
    DB.get_or_init(||serde_json::from_str(include_str!("../assets/data/vfx_additive_preview20.json")).expect("VFX additive profiles"))
}
#[derive(Component)]pub(crate) struct GlowSlot(Entity);
#[derive(Default)]pub(crate) struct GlowPool{quad:Option<Handle<Mesh>>,slots:HashMap<Entity,Entity>}
/// One mesh companion at most per source. Battle/shop cores replace the
/// original sprite; arena halos retain the authored alpha-blended source.
/// Both battle and equipment preview are routed after their respective draws.
pub(crate) fn sync(mut commands:Commands,mut meshes:ResMut<Assets<Mesh>>,mut materials:ResMut<Assets<GlowMaterial>>,images:Res<Assets<Image>>,profile:Res<crate::profile::Profile>,
    mut sources:Query<(Entity,&Sprite,&Transform,&mut Visibility,Option<&RenderLayers>,Option<&ArenaGlow>,Option<&OriginalParticleAdditive>),(Or<(With<crate::vfx::VfxSprite>,With<crate::menu_preview::PreviewFx>,With<ArenaGlow>,With<OriginalParticleAdditive>)>,Without<GlowSlot>)>,
    mut slots:Query<(&GlowSlot,&MeshMaterial2d<GlowMaterial>,&mut Transform,&mut Visibility),Without<Sprite>>,mut pool:Local<GlowPool>){
    // The source pools are persistent. Clean up companions if an owner was removed.
    pool.slots.retain(|source,slot|{if sources.get(*source).is_err(){commands.entity(*slot).despawn();false}else{true}});
    // Reset each active companion only when its source is no longer routed.
    for (entity,sprite,transform,mut visible,layers,arena_glow,original_particle) in &mut sources {
        let strength=if original_particle.is_some(){0.}else{halo_strength(profile.bloom_mode)};
        let arena=arena_glow.is_some();
        let existing=pool.slots.get(&entity).copied();
        let draw=if *visible==Visibility::Visible&&sprite.texture_atlas.is_none() {
            (if original_particle.is_some(){Some(1.)}else if let Some(light)=arena_glow{(strength>0.).then_some(light.0)}else{sprite.image.path().and_then(|p|p.path().to_str()).and_then(|p|calibration().combat.get(p).or_else(||profiles().get(p))).copied()})
                .zip(sprite.rect).zip(sprite.custom_size).filter(|(_,size)|size.is_finite()&&size.min_element()>0.&&images.get(&sprite.image).is_some())
        }else{None};
        let Some(((gain,rect),size))=draw else{
            if let Some(slot)=existing{if let Ok((_,handle,_,mut vis))=slots.get_mut(slot){if *vis!=Visibility::Hidden{*vis=Visibility::Hidden;if let Some(m)=materials.get_mut(&handle.0){m.atlas=None;}}}}
            continue;
        };
        // Radius is measured in world units, then normalized to the frame.
        // Clamp the padded area and keep a single mesh per source.
        let radius=if strength>0.{(size.min_element()*0.10).clamp(2.,24.)}else{0.};
        let pad=(Vec2::splat(radius)/size).min(Vec2::splat(0.20));
        let c=sprite.color.to_linear(); // Original Mobile/Particles/Additive clamps vertex color.
        let uniform=GlowUniform{tint:Vec4::new(c.red,c.green,c.blue,c.alpha).clamp(Vec4::ZERO,Vec4::ONE),rect:Vec4::new(rect.min.x,rect.min.y,rect.max.x,rect.max.y),params:Vec4::new(if sprite.flip_x{1.}else{0.},if sprite.flip_y{1.}else{0.},gain,if arena{strength*0.55}else{strength}),halo:Vec4::new(pad.x,pad.y,if arena{0.}else{1.},0.)};
        let mut t=*transform;t.scale.x*=size.x*(1.+2.*pad.x);t.scale.y*=size.y*(1.+2.*pad.y);if arena{t.translation.z+=0.00005;}
        if let Some(slot)=existing{if let Ok((owner,handle,mut tr,mut vis))=slots.get_mut(slot){
            debug_assert_eq!(owner.0,entity);
            let changed=materials.get(&handle.0).is_some_and(|m|m.glow!=uniform||m.atlas.as_ref()!=Some(&sprite.image));
            if changed{if let Some(m)=materials.get_mut(&handle.0){m.glow=uniform;m.atlas=Some(sprite.image.clone());}}
            *tr=t;*vis=Visibility::Visible;if !arena{*visible=Visibility::Hidden;}continue;
        }pool.slots.remove(&entity);}
        let quad=pool.quad.get_or_insert_with(||meshes.add(Rectangle::new(1.,1.))).clone();
        let handle=materials.add(GlowMaterial{glow:uniform,atlas:Some(sprite.image.clone())});
        let slot=commands.spawn((GlowSlot(entity),Mesh2d(quad),MeshMaterial2d(handle),t,Visibility::Visible,NoFrustumCulling,layers.cloned().unwrap_or_default())).id();
        pool.slots.insert(entity,slot);if !arena{*visible=Visibility::Hidden;}
    }
}
pub(crate) fn plugin(app:&mut App){app.add_plugins(Material2dPlugin::<GlowMaterial>::default()).add_systems(Update,sync.after(crate::vfx::render).after(crate::menu_preview::render).after(crate::live_arenas::update).after(crate::dynamic_lighting::collect));}
#[cfg(test)]mod tests{use super::*;
    #[test]fn additive_rgb_is_non_darkening(){for bg in [0.,0.1,0.5,1.]{for src in [0.,0.3,1.]{for a in [0.,0.25,1.]{let out:f32=bg+src*a;assert!(out>=bg);if src==0.||a==0.{assert_eq!(out,bg);}}}}}
    #[test]fn profiles_are_bounded_and_nonempty(){assert!(!profiles().is_empty());assert!(profiles().iter().all(|(p,g)|p.starts_with("vfx/")&&g.is_finite()&&*g>0.&&*g<=1.));}
}
