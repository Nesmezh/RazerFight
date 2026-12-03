use bevy::prelude::*;
mod core;
mod fonts;
mod tmp_text;
mod assets;
mod rendering;
mod shadow_mask;
mod surface_normals;
mod animation;
mod combat_timing;
mod skeleton;
mod physics;
mod ragdoll;
mod transition;
mod flex;
mod collision3;
mod cloth_contact;
mod frame_limit;
mod combat;
mod damage;
mod native_damage_math;
mod native_battle_context;
mod combat_fidelity;
mod combat_ccd;
mod ai;
mod input;
mod ui;
mod ui_layout;
mod control_layout;
mod control_editor;
mod inventory;
mod equipment;
mod save_system;
mod save_archive;
mod save_bridge;
mod save_menu;
mod android;
mod content;
mod profile;
mod campaign;
mod menu;
mod menu_equipment;
mod menu_preview;
mod menu_transition;
mod special;
mod vfx;
mod vfx_clock;
mod vfx_layers;
mod vfx_materials;
mod silhouette_material;
mod dynamic_lighting;
mod original_ui_material;
mod motion_blur;
mod enchant;
mod boss;
mod boss191;
mod boss_geometry;
mod magic_casts;
mod magic_vfx_controller;
mod mythic_extra;
mod mythic_forge;
mod forge_economy;
mod equipment_scroll;
mod menu_source;
mod source_ui;
mod menu_fidelity;
mod original_dojo;
mod audio;
mod arena;
mod live_arenas;
mod cinematic;
mod mod_loader;

#[bevy_main]
pub fn main() {
    let content=content::Content::load();
    let mut profile=profile::Profile::load(&content);
    if let Err(e)=mod_loader::load(&content,&mut profile){eprintln!("Local mod rejected: {e}");}
    let wins=profile.total_round_wins.unwrap_or_else(save_system::load);
    profile.total_round_wins=Some(wins);
    App::new()
        .insert_resource(content)
        .insert_resource(arena::Arenas::load())
        .insert_resource(live_arenas::LiveArenas::load())
        .init_resource::<live_arenas::Scene>()
        .init_resource::<cinematic::Rig>()
        .insert_resource(profile)
        .init_resource::<campaign::Session>()
        .init_resource::<menu_transition::Transition>()
        .init_resource::<equipment_scroll::Scroll>()
        .add_plugins(DefaultPlugins.set(WindowPlugin { primary_window: Some(android::window()), ..default() }))
        .add_plugins((vfx_materials::plugin,silhouette_material::plugin,dynamic_lighting::plugin,tmp_text::plugin,original_ui_material::plugin,motion_blur::MotionBlurPlugin))
        .insert_resource(ClearColor(Color::srgb(0.15,0.07,0.03)))
        .insert_resource(Time::<Fixed>::from_hz(physics::fps()))
        .init_resource::<input::Controls>()
        .init_resource::<control_editor::Editor>()
        .insert_resource(core::Fight{wins,..default()})
        .init_resource::<save_menu::Manager>()
        .add_systems(Startup, (assets::load, fonts::load, rendering::setup, shadow_mask::setup, ui::setup, menu_preview::setup, menu_transition::setup).chain())
        .add_systems(First, frame_limit::pace.before(bevy::time::TimeSystem))
        .add_systems(PreUpdate, input::read.after(bevy::input::InputSystem))
        .add_systems(FixedUpdate, core::tick)
        .add_systems(Update, (campaign::finish,audio::ui_feedback,(menu::handle,save_menu::handle,save_menu::poll,menu::scroll_input,equipment_scroll::input,control_editor::input,menu_transition::update,menu_transition::scale,menu::draw,menu_fidelity::fit_map,control_editor::sync,equipment_scroll::sync,menu::style_buttons,menu::icon_feedback,menu_preview::render,fonts::apply).chain(),ui::visibility,ui::arena_note,arena::apply,cinematic::update,rendering::render,live_arenas::update,rendering::render_static,rendering::render_assistants,rendering::render_boss_geometry,rendering::render_dropped,vfx::render,(ui::update,ui::control_art,ui::control_positions,ui::joystick_art,ui::round_markers,ui::combat_status,ui::counters,ui::mythic_status,audio::sync,audio::effects).chain()).chain())
        .add_systems(Update, (original_dojo::fit,original_dojo::animate).after(menu::draw))
        .add_systems(Update, rendering::render_shadows.after(dynamic_lighting::collect).after(rendering::render_dropped))
        .run();
}
