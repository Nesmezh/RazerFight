//! Compact, non-interactive FPS overlay at the top-right of the full UI viewport.
use bevy::{prelude::*, time::Real};
use crate::{fps_sample::{FpsSample,Sample}, profile::Profile};
#[derive(Component)]
pub(crate) struct FpsOverlay;
pub(crate) fn setup(mut commands: Commands, assets: Res<AssetServer>) {
    commands.spawn((
        FpsOverlay,
        Text::new("FPS —"),
        TextFont { font: assets.load("fonts/AGOpusBold.ttf"), font_size: 10., ..default() },
        TextColor(Color::srgb(0.97,0.91,0.80)),
        Node {
            position_type: PositionType::Absolute,
            top: Val::Px(4.), right: Val::Px(4.),
            padding: UiRect::axes(Val::Px(3.), Val::Px(1.)),
            ..default()
        },
        BackgroundColor(Color::srgba(0.,0.,0.,0.35)),
        GlobalZIndex(1000),
        bevy::ui::FocusPolicy::Pass,
        Visibility::Hidden,
    ));
}
pub(crate) fn update(
    real: Res<Time<Real>>, profile: Res<Profile>,
    mut sample: Local<FpsSample>,
    mut last_fps: Local<Option<u32>>,
    mut overlay: Query<(&mut Text,&mut Visibility),With<FpsOverlay>>,
) {
    let Ok((mut text,mut visibility))=overlay.single_mut() else { return; };
    crate::input_latency::set_enabled(profile.show_fps);
    if !profile.show_fps {
        if *visibility != Visibility::Hidden { *visibility=Visibility::Hidden; }
        sample.reset();
        *last_fps=None;
        return;
    }
    if *visibility == Visibility::Hidden {
        *visibility=Visibility::Visible;
        sample.reset();
        *last_fps=None;
        text.0="FPS —".into();
        return;
    }
    // FPS still updates once per second; latency is independently sampled.
    match sample.push(real.delta_secs_f64()) {
        Sample::Pending=>{},
        Sample::Ready(value)=>*last_fps=Some(value),
        Sample::Reset=>*last_fps=None,
    }
    let label=match *last_fps { Some(value)=>format!("FPS {value}"), None=>"FPS —".into() };
    let next=format!("RF LATENCY v1 | {label}\n{}",crate::input_latency::display());
    if text.0!=next{text.0=next;}
}
