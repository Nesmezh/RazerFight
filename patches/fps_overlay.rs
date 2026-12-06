//! Non-interactive overlay in the top-right of the full UI viewport.
use bevy::{prelude::*, time::Real};
use crate::{fps_sample::FrameSample, profile::Profile};
#[derive(Component)]
pub(crate) struct FpsOverlay;
pub(crate) fn setup(mut commands: Commands, assets: Res<AssetServer>) {
    commands.spawn((
        FpsOverlay,
        Text::new("FPS —"),
        TextFont { font: assets.load("fonts/AGOpusBold.ttf"), font_size: 16., ..default() },
        TextColor(Color::WHITE),
        Node {
            position_type: PositionType::Absolute,
            top: Val::Px(8.), right: Val::Px(8.),
            padding: UiRect::axes(Val::Px(6.), Val::Px(3.)),
            ..default()
        },
        BackgroundColor(Color::srgba(0.,0.,0.,0.65)),
        GlobalZIndex(1000),
        bevy::ui::FocusPolicy::Pass,
        Visibility::Hidden,
    ));
}
pub(crate) fn update(
    real: Res<Time<Real>>, profile: Res<Profile>,
    mut sample: Local<FrameSample>,
    mut overlay: Query<(&mut Text,&mut Visibility),With<FpsOverlay>>,
) {
    let Ok((mut text,mut visibility))=overlay.single_mut() else { return; };
    if !profile.show_fps {
        if *visibility != Visibility::Hidden { *visibility=Visibility::Hidden; }
        sample.reset();
        return;
    }
    if *visibility == Visibility::Hidden {
        *visibility=Visibility::Visible;
        text.0="FPS —".into();
        sample.reset();
        return;
    }
    let delta=real.delta_secs_f64();
    if delta>2.0 && text.0!="FPS —" { text.0="FPS —".into(); }
    if let Some(fps)=sample.push(delta) {
        let next=format!("FPS {fps}");
        if text.0!=next { text.0=next; }
    }
}
