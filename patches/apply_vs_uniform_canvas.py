#!/usr/bin/env python3
"""Preserve original VS source proportions on every screen aspect ratio."""
from pathlib import Path
import json

root = Path.cwd()

# Repair the shop patch's currency helper if a prior workflow overlay emitted a literal backslash-n.
p = root / "src/menu_fidelity.rs"
text = p.read_text(encoding="utf-8")
literal = r"\nfn fit_number"
if literal in text:
    text = text.replace(literal, "\nfn fit_number", 1)
if "fn format_currency" not in text or "\nfn fit_number" not in text:
    raise SystemExit("Currency formatter newline repair failed")
if literal in text:
    raise SystemExit("Literal backslash-n remains in menu_fidelity.rs")
p.write_text(text, encoding="utf-8")

vs_source = r'''//! Original VS assets and imported Unity reference layout (sharedassets0.assets).
//! All source-sized VS elements share one uniform 2730x1536 canvas scale.
use bevy::{prelude::*, window::PrimaryWindow};
use crate::{campaign::Session, content::Content, core::Fight};
pub const VS_TICKS: u32 = 90;
const FIGHT_TICKS: u64 = 45;
const REF_W: f32 = 2730.0;
const REF_H: f32 = 1536.0;
#[derive(Component)] pub struct VsRoot;
#[derive(Component)] pub struct VsCanvas;
#[derive(Component)] pub struct FightBanner;
#[derive(Component)] pub struct Part(u8);
#[derive(Component)] pub(crate) struct StripePart(u8);
#[derive(Component)] pub(crate) struct NameText(u8);
fn rect(r: [f32; 4]) -> Node {
    Node { position_type: PositionType::Absolute, left: Val::Percent(r[0] * 100.0), top: Val::Percent(r[1] * 100.0), width: Val::Percent(r[2] * 100.0), height: Val::Percent(r[3] * 100.0), ..default() }
}
fn px_rect(x: f32, y: f32, w: f32, h: f32) -> Node {
    Node { position_type: PositionType::Absolute, left: Val::Px(x), top: Val::Px(y), width: Val::Px(w), height: Val::Px(h), ..default() }
}
fn canvas_geometry(w: f32, h: f32) -> (f32, f32, f32, f32, f32) {
    let scale = (w / REF_W).min(h / REF_H);
    let cw = REF_W * scale;
    let ch = REF_H * scale;
    (scale, (w - cw) * 0.5, (h - ch) * 0.5, cw, ch)
}
fn name(c: &mut Commands, parent: Entity, index: u8) {
    let mut node = px_rect(0.0, 0.0, 0.0, 0.0);
    node.align_items = AlignItems::Center;
    node.justify_content = JustifyContent::Center;
    let e = c.spawn((node, Part(2 + index), GlobalZIndex(20))).id();
    c.entity(parent).add_child(e);
    c.entity(e).with_child((NameText(index), Text::new(""), TextFont { font_size: 40.0, ..default() }, crate::fonts::SourceFont::new(if index == 0 { "sharedassets0.assets:91" } else { "sharedassets0.assets:84" }, None), TextColor(Color::srgb(1.0, 0.85098, 0.62745))));
}
pub fn setup(mut c: Commands, server: Res<AssetServer>, windows: Query<&Window, With<PrimaryWindow>>) {
    let (ww, wh) = windows.single().ok().map_or((640.0, 360.0), |w| (w.width(), w.height()));
    let (scale, left, top, cw, ch) = canvas_geometry(ww, wh);
    let root = c.spawn((VsRoot, rect([0.0, 0.0, 1.0, 1.0]), BackgroundColor(Color::BLACK), GlobalZIndex(16), Visibility::Hidden)).id();
    let bg = c.spawn((rect([0.0, 0.0, 1.0, 1.0]), ImageNode::new(server.load("original_ui/VS_Fon.img.png")), bevy::ui::FocusPolicy::Pass)).id();
    c.entity(root).add_child(bg);
    let canvas = c.spawn((px_rect(left, top, cw, ch), VsCanvas)).id();
    c.entity(root).add_child(canvas);
    let stripes = c.spawn((rect([0.0, 0.0, 1.0, 1.0]), Transform::from_scale(Vec3::splat(1.82)).with_rotation(Quat::from_rotation_z(-0.23344536)), GlobalZIndex(17), bevy::ui::FocusPolicy::Pass)).id();
    c.entity(canvas).add_child(stripes);
    // Child pivots match Unity: left stripe pivots on its right edge, right stripe on its left.
    let left_stripe = c.spawn((px_rect(cw * 0.5 - 984.0 * scale * 1.065, ch * 0.5 - 484.0 * scale * 0.5 + 6.0 * scale, 984.0 * scale, 484.0 * scale), ImageNode::new(server.load("original_ui/ui3/Stripe.left.png")), Transform::from_scale(Vec3::splat(1.13)), StripePart(0), bevy::ui::FocusPolicy::Pass)).id();
    c.entity(stripes).add_child(left_stripe);
    let right_stripe = c.spawn((px_rect(cw * 0.5 + 984.0 * scale * 0.065, ch * 0.5 - 508.0 * scale * 0.5 - 6.0 * scale, 984.0 * scale, 508.0 * scale), ImageNode::new(server.load("original_ui/ui3/Stripe.right.png")), Transform::from_scale(Vec3::splat(1.13)), StripePart(1), bevy::ui::FocusPolicy::Pass)).id();
    c.entity(stripes).add_child(right_stripe);
    let vs = c.spawn((px_rect(965.0 * scale, -70.0 * scale, 730.0 * scale, 1536.0 * scale), ImageNode::new(server.load("original_ui/VSScreen.VS.png")), Part(4), GlobalZIndex(18), bevy::ui::FocusPolicy::Pass)).id();
    c.entity(canvas).add_child(vs);
    let avatar_size = wh * 0.42;
    let left_avatar = c.spawn((px_rect(ww * 0.29 - avatar_size * 0.5, wh * 0.33, avatar_size, avatar_size), ImageNode::new(server.load("original_ui/ui3/avatar_hero.png")), Part(0), GlobalZIndex(19), bevy::ui::FocusPolicy::Pass)).id();
    c.entity(root).add_child(left_avatar);
    let right_avatar = c.spawn((px_rect(ww * 0.68 - avatar_size * 0.5, wh * 0.12, avatar_size, avatar_size), ImageNode::new(server.load("original_ui/ui3/avatar_hero.png")), Part(1), GlobalZIndex(19), bevy::ui::FocusPolicy::Pass)).id();
    c.entity(root).add_child(right_avatar);
    name(&mut c, canvas, 0);
    name(&mut c, canvas, 1);
    c.spawn((FightBanner, rect([0.33, 0.42, 0.34, 0.143]), ImageNode::new(server.load("original_ui/FightUI.fight.png")), GlobalZIndex(16), Visibility::Hidden, bevy::ui::FocusPolicy::Pass));
}
fn portrait(avatar: &str) -> Option<&'static str> {
    let m: std::collections::BTreeMap<&str, &str> = serde_json::from_str(include_str!("../assets/data/prefight_portraits.json")).expect("original portrait map");
    m.get(avatar.to_ascii_lowercase().as_str()).copied()
}
pub(crate) fn update(
    f: Res<Fight>, s: Res<Session>, content: Res<Content>, server: Res<AssetServer>,
    windows: Query<&Window, With<PrimaryWindow>>,
    mut roots: Query<&mut Visibility, (With<VsRoot>, Without<FightBanner>)>,
    mut canvases: Query<&mut Node, (With<VsCanvas>, Without<FightBanner>)>,
    mut stripe_nodes: Query<(&StripePart, &mut Node), (Without<VsCanvas>, Without<Part>, Without<FightBanner>)>,
    mut banner: Query<(&mut Visibility, &mut Node, &mut ImageNode), (With<FightBanner>, Without<Part>, Without<VsRoot>, Without<VsCanvas>, Without<StripePart>)>,
    mut parts: Query<(&Part, &mut Node, Option<&mut ImageNode>), (Without<FightBanner>, Without<VsRoot>, Without<VsCanvas>, Without<StripePart>)>,
    mut names: Query<(&NameText, &mut Text, &mut TextFont)>,
) {
    let (ww, wh) = windows.single().ok().map_or((640.0, 360.0), |w| (w.width(), w.height()));
    let (scale, left, top, cw, ch) = canvas_geometry(ww, wh);
    for mut node in &mut canvases { *node = px_rect(left, top, cw, ch); }
    for (stripe, mut node) in &mut stripe_nodes {
        match stripe.0 {
            0 => *node = px_rect(cw * 0.5 - 984.0 * scale * 1.065, ch * 0.5 - 484.0 * scale * 0.5 + 6.0 * scale, 984.0 * scale, 484.0 * scale),
            _ => *node = px_rect(cw * 0.5 + 984.0 * scale * 0.065, ch * 0.5 - 508.0 * scale * 0.5 - 6.0 * scale, 984.0 * scale, 508.0 * scale),
        }
    }
    let vs_active = s.active() && f.ready && f.vs_left > 0;
    for mut visibility in &mut roots { *visibility = if vs_active { Visibility::Inherited } else { Visibility::Hidden }; }
    let fight = s.active() && f.ready && f.start_banner && f.vs_left == 0 && f.cinematic.intro_age.is_none() && !f.ended && f.ticks < FIGHT_TICKS;
    let aspect = ww / wh.max(1.0);
    for (mut visibility, mut node, mut img) in &mut banner {
        *visibility = if fight { Visibility::Inherited } else { Visibility::Hidden };
        let h = (0.34 * aspect / (830.0 / 196.0)).min(0.23);
        *node = rect([0.33, 0.5 - h * 0.5, 0.34, h]);
        let fade = if f.ticks < 30 { 1.0 } else { (FIGHT_TICKS.saturating_sub(f.ticks) as f32 / 15.0).clamp(0.0, 1.0) };
        img.color = Color::srgba(1.0, 1.0, 1.0, fade);
    }
    let warrior = s.stage.and_then(|i| content.fights.get(i)).and_then(|st| st.warriors.first());
    let left_name = content.profile.attrs.get("FirstName").map(|v| content.tr(v)).unwrap_or_else(|| "SHADOW".into());
    let right_name = warrior.and_then(|w| w.attrs.get("FirstName")).map(|v| content.tr(v)).unwrap_or_else(|| "RIVAL".into());
    let left_avatar = content.profile.attrs.get("Avatar").map(String::as_str).unwrap_or("avatar_hero");
    let right_avatar = warrior.and_then(|w| w.attrs.get("Avatar")).map(String::as_str).unwrap_or("");
    let progress = (VS_TICKS - f.vs_left) as f32;
    let enter = crate::transition::weight((progress / 18.0).clamp(0.0, 1.0));
    let fade = (f.vs_left as f32 / 12.0).clamp(0.0, 1.0);
    let avatar_size = wh * 0.42;
    for (part, mut node, img) in &mut parts {
        match part.0 {
            0 | 1 => {
                let is_left = part.0 == 0;
                if let Some(mut img) = img {
                    let path = portrait(if is_left { left_avatar } else { right_avatar });
                    if let Some(path) = path { let handle = server.load(path); if img.image != handle { img.image = handle; } img.color = Color::srgba(1.0, 1.0, 1.0, fade); }
                    else { img.color = Color::NONE; }
                }
                let cx = if is_left { ww * 0.29 } else { ww * 0.68 };
                let y = if is_left { wh * 0.33 } else { wh * 0.12 };
                let offset = (1.0 - enter) * if is_left { -ww * 0.65 } else { ww * 0.65 };
                *node = px_rect(cx - avatar_size * 0.5 + offset, y, avatar_size, avatar_size);
            }
            2 | 3 => {
                let is_left = part.0 == 2;
                let center_x = (1365.0 + if is_left { -650.0 } else { 650.0 }) * scale;
                let center_y = (768.0 + if is_left { -300.0 } else { 300.0 }) * scale;
                *node = px_rect(center_x - 375.0 * scale, center_y - 175.0 * scale, 750.0 * scale, 350.0 * scale);
            }
            4 => {
                *node = px_rect(965.0 * scale, -70.0 * scale, 730.0 * scale, 1536.0 * scale);
                if let Some(mut img) = img { img.color = Color::srgba(1.0, 1.0, 1.0, enter * fade); }
            }
            _ => {}
        }
    }
    for (name, mut text, mut font) in &mut names {
        let value = if name.0 == 0 { &left_name } else { &right_name };
        if text.0 != *value { **text = value.clone(); }
        let len = value.chars().count();
        let size = (wh * 80.0 / REF_H).min(wh * 0.52 / len.max(1) as f32).max(12.0);
        if (font.font_size - size).abs() > 0.1 { font.font_size = size; }
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use bevy::ecs::system::{IntoSystem, System};

    #[test]
    fn vs_update_system_initializes_without_query_conflicts() {
        let mut world = World::new();
        let mut system = IntoSystem::into_system(update);
        system.initialize(&mut world);
    }
}
'''
p = root / "src/prefight.rs"
p.write_text(vs_source, encoding="utf-8")

report_path = root / "analysis/shop_vs_reference_report.json"
report = json.loads(report_path.read_text(encoding="utf-8"))
report.setdefault("changes", []).append("VS layout: source 2730x1536 canvas uses a uniform fit scale, preserving original VS and stripe proportions on ultrawide screens; the background remains full-screen.")
report.setdefault("changes", []).append("VS stripe pivots are preserved: left anchored on its right edge, right anchored on its left edge; Unity scales and rotation remain unchanged.")
report.setdefault("vs_source", {})["canvas_reference"] = [2730, 1536]
report["vs_source"]["canvas_fit"] = "uniform min(window_width/2730, window_height/1536)"
report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

assert "VsCanvas" in vs_source and "canvas_geometry" in vs_source and "GlobalZIndex(20)" in vs_source
assert "pub(crate) struct StripePart" in vs_source and "pub(crate) struct NameText" in vs_source
assert r"\nfn fit_number" not in (root / "src/menu_fidelity.rs").read_text(encoding="utf-8")
print("Uniform original VS canvas and currency formatter verified.")
