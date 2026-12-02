//! Global current-frame shutter reconstruction with a half-resolution optical-flow buffer.
//! History is used only to estimate displacement, never as an output color source.
use bevy::{
    core_pipeline::{core_2d::graph::{Core2d, Node2d}, fullscreen_vertex_shader::fullscreen_shader_vertex_state},
    ecs::query::QueryItem, prelude::*,
    render::{extract_component::{ExtractComponent, ExtractComponentPlugin},
        render_graph::{NodeRunError, RenderGraphApp, RenderGraphContext, RenderLabel, ViewNode, ViewNodeRunner},
        render_resource::{binding_types::{sampler, texture_2d, uniform_buffer}, *},
        renderer::{RenderContext, RenderDevice, RenderQueue}, view::ViewTarget, RenderApp},
    ui::graph::NodeUi,
};
use std::{sync::Mutex, time::Instant, hash::{Hash, Hasher}, collections::hash_map::DefaultHasher};

// Only the primary composited window camera: the shop preview is already
// included in the final UI image, so processing it separately would double blur.
#[derive(Component, Clone, Copy, ExtractComponent)]
pub(crate) struct GlobalMotionBlur { scene_key: u64, intensity_percent: u16 }
impl Default for GlobalMotionBlur {
    fn default() -> Self { Self { scene_key: 0, intensity_percent: 100 } }
}
/// A ten-percent step keeps touch targets simple and old profiles at exactly 100%.
pub(crate) fn normalize_intensity(value: u16) -> u16 { ((value.min(200) + 5) / 10 * 10).min(200) }
pub(crate) fn adjust_intensity(value: u16, delta: i16) -> u16 {
    normalize_intensity((i32::from(normalize_intensity(value)) + i32::from(delta)).clamp(0, 200) as u16)
}

// Reset on real screen/arena cuts, not ordinary scrolling or camera movement.
// PostUpdate observes the screen committed by the menu transition system.
fn update_scene_key(session: Res<crate::campaign::Session>, profile: Res<crate::profile::Profile>, mut cameras: Query<&mut GlobalMotionBlur>) {
    let mut hasher = DefaultHasher::new();
    (session.screen as u32).hash(&mut hasher);
    session.arena.hash(&mut hasher);
    session.stage.hash(&mut hasher);
    let key = hasher.finish();
    for mut camera in &mut cameras {
        if camera.scene_key != key { camera.scene_key = key; }
        let intensity = normalize_intensity(profile.motion_blur_percent);
        if camera.intensity_percent != intensity { camera.intensity_percent = intensity; }
    }
}

pub(crate) struct MotionBlurPlugin;
impl Plugin for MotionBlurPlugin {
    fn build(&self, app: &mut App) {
        app.add_plugins(ExtractComponentPlugin::<GlobalMotionBlur>::default())
            .add_systems(PostUpdate, update_scene_key);
        if let Some(render) = app.get_sub_app_mut(RenderApp) {
            render.add_render_graph_node::<ViewNodeRunner<BlurNode>>(Core2d, BlurLabel)
                .add_render_graph_edges(Core2d, (NodeUi::UiPass, BlurLabel, Node2d::Upscaling));
        }
    }
    fn finish(&self, app: &mut App) {
        if let Some(render) = app.get_sub_app_mut(RenderApp) { render.init_resource::<BlurPipeline>(); }
    }
}
#[derive(Debug, Clone, Copy, PartialEq, Eq, Hash, RenderLabel)]
struct BlurLabel;

#[derive(Resource)]
struct BlurPipeline {
    flow_layout: BindGroupLayout, blur_layout: BindGroupLayout, sampler: Sampler,
    flow_pipeline: CachedRenderPipelineId, blur_pipeline: CachedRenderPipelineId,
}
impl FromWorld for BlurPipeline {
    fn from_world(world: &mut World) -> Self {
        let device = world.resource::<RenderDevice>();
        let flow_layout = device.create_bind_group_layout("global_motion_flow_layout", &BindGroupLayoutEntries::sequential(
            ShaderStages::FRAGMENT, (texture_2d(TextureSampleType::Float { filterable: true }),
                texture_2d(TextureSampleType::Float { filterable: true }), sampler(SamplerBindingType::Filtering),
                uniform_buffer::<Vec4>(false))));
        let blur_layout = device.create_bind_group_layout("global_motion_resolve_layout", &BindGroupLayoutEntries::sequential(
            ShaderStages::FRAGMENT, (texture_2d(TextureSampleType::Float { filterable: true }),
                texture_2d(TextureSampleType::Float { filterable: true }), sampler(SamplerBindingType::Filtering),
                uniform_buffer::<Vec4>(false), texture_2d(TextureSampleType::Float { filterable: false }))));
        let sampler = device.create_sampler(&SamplerDescriptor {
            label: Some("global_motion_linear_clamp"), mag_filter: FilterMode::Linear,
            min_filter: FilterMode::Linear, ..default()
        });
        let shader: Handle<Shader> = world.load_asset("shaders/global_motion_blur_preview26.wgsl");
        let descriptor = |label: &'static str, entry: &'static str, layout: BindGroupLayout, format: TextureFormat| RenderPipelineDescriptor {
            label: Some(label.into()), layout: vec![layout], vertex: fullscreen_shader_vertex_state(),
            fragment: Some(FragmentState { shader: shader.clone(), shader_defs: vec![], entry_point: entry.into(),
                targets: vec![Some(ColorTargetState { format, blend: None, write_mask: ColorWrites::ALL })] }),
            primitive: PrimitiveState::default(), depth_stencil: None, multisample: MultisampleState::default(),
            push_constant_ranges: vec![], zero_initialize_workgroup_memory: false,
        };
        let mut cache = world.resource_mut::<PipelineCache>();
        let flow_pipeline = cache.queue_render_pipeline(descriptor("global_motion_optical_flow", "estimate_flow", flow_layout.clone(), TextureFormat::Rgba16Float));
        let blur_pipeline = cache.queue_render_pipeline(descriptor("global_motion_current_only", "resolve_blur", blur_layout.clone(), TextureFormat::bevy_default()));
        Self { flow_layout, blur_layout, sampler, flow_pipeline, blur_pipeline }
    }
}
struct History {
    texture: Texture, view: TextureView, _flow_texture: Texture, flow_view: TextureView,
    size: Extent3d, format: TextureFormat, entity: Entity, scene_key: u64, last: Instant, uniform: UniformBuffer<Vec4>,
}
#[derive(Default)]
struct BlurNode { history: Mutex<Option<History>> }

// Approximately a 240-degree shutter at 60 FPS. Scale by measured frame time,
// with the identical Preview 25 exposure and radius, without any history blend.
fn shutter(dt: f32, height: u32, intensity_percent: u16) -> Vec4 {
    let t = (1.0 / 90.0 / dt.max(1.0 / 240.0)).clamp(0.20, 1.0);
    Vec4::new(t, (height as f32 / 720.0).clamp(0.6, 2.0), f32::from(normalize_intensity(intensity_percent)) / 100.0, 0.0)
}
fn copy_frame(context: &mut RenderContext, source: &Texture, history: &Texture, size: Extent3d) {
    context.command_encoder().copy_texture_to_texture(source.as_image_copy(), history.as_image_copy(), size);
}
impl ViewNode for BlurNode {
    type ViewQuery = (&'static ViewTarget, &'static GlobalMotionBlur);
    fn run(&self, graph: &mut RenderGraphContext, context: &mut RenderContext,
        (target, camera): QueryItem<Self::ViewQuery>, world: &World) -> Result<(), NodeRunError> {
        // OFF: do not swap the target or run either GPU pass. Drop history so
        // re-enabling starts from a fresh current frame, never a stale image.
        if camera.intensity_percent == 0 {
            if let Ok(mut slot) = self.history.lock() { *slot = None; }
            return Ok(());
        }
        let config = world.resource::<BlurPipeline>();
        let cache = world.resource::<PipelineCache>();
        let Some(flow_pipeline) = cache.get_render_pipeline(config.flow_pipeline) else { return Ok(()); };
        let Some(blur_pipeline) = cache.get_render_pipeline(config.blur_pipeline) else { return Ok(()); };
        let size = target.main_texture().size();
        let format = target.main_texture_format();
        // Current main camera is SDR. Do not swap or allocate for unsupported formats.
        if size.width == 0 || size.height == 0 || format != TextureFormat::bevy_default() { return Ok(()); }
        let entity = graph.view_entity();
        let now = Instant::now();
        let Ok(mut slot) = self.history.lock() else { return Ok(()); };
        let recreate = slot.as_ref().map_or(true, |h| h.size != size || h.format != format || h.entity != entity);
        if recreate {
            let texture = context.render_device().create_texture(&TextureDescriptor {
                label: Some("global_motion_raw_history"), size, mip_level_count: 1, sample_count: 1,
                dimension: TextureDimension::D2, format,
                usage: TextureUsages::COPY_DST | TextureUsages::TEXTURE_BINDING, view_formats: &[],
            });
            let view = texture.create_view(&TextureViewDescriptor::default());
            let flow_size = Extent3d { width: (size.width + 1) / 2, height: (size.height + 1) / 2, depth_or_array_layers: 1 };
            let flow_texture = context.render_device().create_texture(&TextureDescriptor {
                label: Some("global_motion_velocity_confidence"), size: flow_size, mip_level_count: 1, sample_count: 1,
                dimension: TextureDimension::D2, format: TextureFormat::Rgba16Float,
                usage: TextureUsages::RENDER_ATTACHMENT | TextureUsages::TEXTURE_BINDING, view_formats: &[],
            });
            let flow_view = flow_texture.create_view(&TextureViewDescriptor::default());
            copy_frame(context, target.main_texture(), &texture, size);
            *slot = Some(History { texture, view, _flow_texture: flow_texture, flow_view, size, format, entity, scene_key: camera.scene_key, last: now, uniform: UniformBuffer::from(Vec4::ZERO) });
            return Ok(());
        }
        let h = slot.as_mut().expect("history allocated");
        let dt = now.duration_since(h.last).as_secs_f32();
        h.last = now;
        // Resume, first frame after a render gap, and extremely slow frames:
        // do not blend a stale image into the new scene.
        if dt > 0.085 || dt <= 0.0 || h.scene_key != camera.scene_key {
            h.scene_key = camera.scene_key;
            copy_frame(context, target.main_texture(), &h.texture, size);
            return Ok(());
        }
        h.uniform.set(shutter(dt, size.height, camera.intensity_percent));
        h.uniform.write_buffer(context.render_device(), world.resource::<RenderQueue>());
        let post = target.post_process_write();
        let flow_bind = context.render_device().create_bind_group("global_motion_flow_inputs", &config.flow_layout,
            &BindGroupEntries::sequential((post.source, &h.view, &config.sampler, &h.uniform)));
        {
            let mut pass = context.begin_tracked_render_pass(RenderPassDescriptor {
                label: Some("global_motion_estimate_velocity"),
                color_attachments: &[Some(RenderPassColorAttachment { view: &h.flow_view, resolve_target: None, ops: Operations::default() })],
                depth_stencil_attachment: None, timestamp_writes: None, occlusion_query_set: None,
            });
            pass.set_render_pipeline(flow_pipeline);
            pass.set_bind_group(0, &flow_bind, &[]);
            pass.draw(0..3, 0..1);
        }
        let blur_bind = context.render_device().create_bind_group("global_motion_resolve_inputs", &config.blur_layout,
            &BindGroupEntries::sequential((post.source, &h.view, &config.sampler, &h.uniform, &h.flow_view)));
        {
            let mut pass = context.begin_tracked_render_pass(RenderPassDescriptor {
                label: Some("global_motion_after_ui_current_only"),
                color_attachments: &[Some(RenderPassColorAttachment { view: post.destination, resolve_target: None, ops: Operations::default() })],
                depth_stencil_attachment: None, timestamp_writes: None, occlusion_query_set: None,
            });
            pass.set_render_pipeline(blur_pipeline);
            pass.set_bind_group(0, &blur_bind, &[]);
            pass.draw(0..3, 0..1);
        }
        // Save the pristine composed source, not the blurred destination.
        copy_frame(context, post.source_texture, &h.texture, size);
        Ok(())
    }
}
#[cfg(test)]
mod tests {
    use super::*;
    #[test] fn exposure_bounds() {
        for fps in [15., 30., 60., 90., 120., 240.] {
            for h in [360, 720, 1080, 1440, 2160] {
                let p = shutter(1. / fps, h, 100);
                assert!((0.2..=1.).contains(&p.x) && (0.6..=2.).contains(&p.y) && p.z == 1.0);
            }
        }
        assert!(shutter(1. / 60., 720, 100).x < shutter(1. / 120., 720, 100).x);
        for value in (0..=200).step_by(10) {
            assert_eq!(shutter(1. / 60., 720, value).z, f32::from(value)/100.0);
            assert_eq!(adjust_intensity(value, -10), value.saturating_sub(10));
            assert_eq!(adjust_intensity(value, 10), (value+10).min(200));
        }
        assert_eq!(normalize_intensity(u16::MAX),200);
        assert_eq!(GlobalMotionBlur::default().intensity_percent,100);
    }
}
