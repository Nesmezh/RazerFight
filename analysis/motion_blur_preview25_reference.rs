//! Global screen-space shutter approximation for the final 2D game image.
//! No scene changes, input remapping, or accumulated feedback into history.
use bevy::{
    core_pipeline::{core_2d::graph::{Core2d, Node2d}, fullscreen_vertex_shader::fullscreen_shader_vertex_state},
    ecs::query::QueryItem, prelude::*,
    render::{extract_component::{ExtractComponent, ExtractComponentPlugin},
        render_graph::{NodeRunError, RenderGraphApp, RenderGraphContext, RenderLabel, ViewNode, ViewNodeRunner},
        render_resource::{binding_types::{sampler, texture_2d, uniform_buffer}, *},
        renderer::{RenderContext, RenderDevice, RenderQueue}, view::ViewTarget, RenderApp},
    ui::graph::NodeUi,
};
use std::{sync::Mutex, time::Instant};

// Only the primary composited window camera: the shop preview is already
// included in the final UI image, so processing it separately would double blur.
#[derive(Component, Clone, Copy, ExtractComponent)]
pub(crate) struct GlobalMotionBlur;

pub(crate) struct MotionBlurPlugin;
impl Plugin for MotionBlurPlugin {
    fn build(&self, app: &mut App) {
        app.add_plugins(ExtractComponentPlugin::<GlobalMotionBlur>::default());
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
struct BlurPipeline { layout: BindGroupLayout, sampler: Sampler, pipeline: CachedRenderPipelineId }
impl FromWorld for BlurPipeline {
    fn from_world(world: &mut World) -> Self {
        let device = world.resource::<RenderDevice>();
        let layout = device.create_bind_group_layout("global_motion_layout", &BindGroupLayoutEntries::sequential(
            ShaderStages::FRAGMENT, (texture_2d(TextureSampleType::Float { filterable: true }),
                texture_2d(TextureSampleType::Float { filterable: true }), sampler(SamplerBindingType::Filtering),
                uniform_buffer::<Vec4>(false))));
        let sampler = device.create_sampler(&SamplerDescriptor {
            label: Some("global_motion_linear_clamp"), mag_filter: FilterMode::Linear,
            min_filter: FilterMode::Linear, ..default()
        });
        let shader = world.load_asset("shaders/global_motion_blur_preview25.wgsl");
        let pipeline = world.resource_mut::<PipelineCache>().queue_render_pipeline(RenderPipelineDescriptor {
            label: Some("global_motion_blur".into()), layout: vec![layout.clone()],
            vertex: fullscreen_shader_vertex_state(), fragment: Some(FragmentState {
                shader, shader_defs: vec![], entry_point: "fragment".into(),
                targets: vec![Some(ColorTargetState { format: TextureFormat::bevy_default(), blend: None, write_mask: ColorWrites::ALL })],
            }), primitive: PrimitiveState::default(), depth_stencil: None, multisample: MultisampleState::default(),
            push_constant_ranges: vec![], zero_initialize_workgroup_memory: false,
        });
        Self { layout, sampler, pipeline }
    }
}
struct History { texture: Texture, view: TextureView, size: Extent3d, format: TextureFormat, entity: Entity, last: Instant, uniform: UniformBuffer<Vec4> }
#[derive(Default)]
struct BlurNode { history: Mutex<Option<History>> }

// Approximately a 240-degree shutter at 60 FPS. Scale by measured frame time,
// with bounded radius and history blend at slow frames. No temporal feedback.
fn shutter(dt: f32, height: u32) -> Vec4 {
    let t = (1.0 / 90.0 / dt.max(1.0 / 240.0)).clamp(0.20, 1.0);
    Vec4::new(t, (height as f32 / 720.0).clamp(0.6, 2.0), 0.22 * t, 0.0)
}
fn copy_frame(context: &mut RenderContext, source: &Texture, history: &Texture, size: Extent3d) {
    context.command_encoder().copy_texture_to_texture(source.as_image_copy(), history.as_image_copy(), size);
}
impl ViewNode for BlurNode {
    type ViewQuery = (&'static ViewTarget, &'static GlobalMotionBlur);
    fn run(&self, graph: &mut RenderGraphContext, context: &mut RenderContext,
        (target, _): QueryItem<Self::ViewQuery>, world: &World) -> Result<(), NodeRunError> {
        let config = world.resource::<BlurPipeline>();
        let Some(pipeline) = world.resource::<PipelineCache>().get_render_pipeline(config.pipeline) else { return Ok(()); };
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
            copy_frame(context, target.main_texture(), &texture, size);
            *slot = Some(History { texture, view, size, format, entity, last: now, uniform: UniformBuffer::from(Vec4::ZERO) });
            return Ok(());
        }
        let h = slot.as_mut().expect("history allocated");
        let dt = now.duration_since(h.last).as_secs_f32();
        h.last = now;
        // Resume, first frame after a render gap, and extremely slow frames:
        // do not blend a stale image into the new scene.
        if dt > 0.085 || dt <= 0.0 {
            copy_frame(context, target.main_texture(), &h.texture, size);
            return Ok(());
        }
        h.uniform.set(shutter(dt, size.height));
        h.uniform.write_buffer(context.render_device(), world.resource::<RenderQueue>());
        let post = target.post_process_write();
        let bind = context.render_device().create_bind_group("global_motion_inputs", &config.layout,
            &BindGroupEntries::sequential((post.source, &h.view, &config.sampler, &h.uniform)));
        {
            let mut pass = context.begin_tracked_render_pass(RenderPassDescriptor {
                label: Some("global_motion_after_ui"),
                color_attachments: &[Some(RenderPassColorAttachment { view: post.destination, resolve_target: None, ops: Operations::default() })],
                depth_stencil_attachment: None, timestamp_writes: None, occlusion_query_set: None,
            });
            pass.set_render_pipeline(pipeline);
            pass.set_bind_group(0, &bind, &[]);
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
                let p = shutter(1. / fps, h);
                assert!((0.2..=1.).contains(&p.x) && (0.6..=2.).contains(&p.y) && p.z <= 0.22);
            }
        }
        assert!(shutter(1. / 60., 720).x < shutter(1. / 120., 720).x);
    }
}
