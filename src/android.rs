use bevy::prelude::*;
use bevy::window::{WindowMode, MonitorSelection, PresentMode};
pub fn window() -> Window {
    Window {title:"RazerFight Rust | 0.20.0 preview9".into(), resolution:(1280.,720.).into(),
        mode: if cfg!(target_os="android") { WindowMode::BorderlessFullscreen(MonitorSelection::Primary) } else {WindowMode::Windowed},
        present_mode: PresentMode::AutoVsync, ..default() }
}
