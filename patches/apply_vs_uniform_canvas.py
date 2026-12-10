#!/usr/bin/env python3
"""Preserve original VS source proportions on every screen aspect ratio."""
from pathlib import Path
import json, os, struct, hashlib, math, zipfile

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

# Source identity and serialized field offsets recovered by audit 48622732709.
# The additional AppendInterval is loaded from the exact ARM64 image, not
# estimated from video. Both APK and host integration workflows supply it.
def source_vs():
    import UnityPy
    apk = Path(os.environ.get("RF_ORIGINAL_APK", ""))
    if apk.is_dir():
        candidates = sorted(apk.glob("*.apk"))
        if len(candidates) == 1: apk = candidates[0]
    if not apk.is_file():
        raise SystemExit("Original APK required to bind exact VS sequence")
    with zipfile.ZipFile(apk) as z:
        elf = z.read("lib/arm64-v8a/libil2cpp.so")
        if hashlib.sha256(elf).hexdigest() != "989303f321fc6abfc8dc4e7a15fb348b5038adc2a042b93aa7f7d36de98ed4d9":
            raise SystemExit("Original VS native source hash changed")
        addr = 0xc66ca8
        ph = struct.unpack_from("<Q", elf, 32)[0]
        es, ct = struct.unpack_from("<HH", elf, 54)
        extra = None
        for i in range(ct):
            kind, flags, off, va, _, size, _, _ = struct.unpack_from("<IIQQQQQQ", elf, ph+i*es)
            if kind == 1 and va <= addr and addr+4 <= va+size:
                extra = struct.unpack_from("<f", elf, off+addr-va)[0]
                break
        if extra is None or not math.isfinite(extra) or not 0 <= extra <= 60:
            raise SystemExit("Unresolved original VS AppendInterval")
        env = UnityPy.load(z.read("assets/bin/Data/sharedassets0.assets"))
        objects = {o.path_id:o for o in env.objects if str(o.assets_file.name)=="-4179219369991791152"}
        raw = objects[144].get_raw_data()
        if hashlib.sha256(raw).hexdigest() != "ad0254b4b322fcb0a9f53576957dfdc7a67aa1794c7ef2fa912b075b2fbf05e7":
            raise SystemExit("Original VS component hash changed")
        fields = struct.unpack_from("<15f", raw, 32)
        rects = {}
        for o in objects.values():
            if o.type.name != "RectTransform": continue
            q = o.read_typetree()
            rects[q["m_GameObject"]["m_PathID"]] = q
        def component_rect(index):
            file_id, path_id = struct.unpack_from("<iq", raw, 92+index*12)
            if file_id != 0: raise SystemExit("Unexpected external VS component")
            component = objects[path_id]
            file_id, go = struct.unpack_from("<iq", component.get_raw_data(), 0)
            if file_id != 0: raise SystemExit("Unexpected external VS GameObject")
            q = rects[go]
            def xy(key): return [q[key]["x"],q[key]["y"]]
            return {"position":xy("m_LocalPosition"),"size":xy("m_SizeDelta"),"scale":xy("m_LocalScale"),"pivot":xy("m_Pivot"),"rotation":q["m_LocalRotation"]}
        rects_source = [component_rect(i) for i in range(7)]
        result = {"fields":list(fields),"extra_interval":extra,"rects":rects_source,"animation_seconds":sum(fields[8:]),"sequence_seconds":sum(fields[8:])+extra}
        print("RF_VS_BOUND_SOURCE",json.dumps(result))
        return result

source = source_vs()
def rust_float(v): return repr(float(v)) + "f32"
def rust_pair(v): return "["+", ".join(rust_float(x) for x in v)+"]"
fields=source["fields"]
rs=source["rects"]
constants = "\n".join([
    "pub const VS_TICKS: u32 = "+str(math.ceil(source["sequence_seconds"]*60-0.0001))+";",
    "const VS_MOVE: f32 = "+rust_float(fields[8])+";",
    "const VS_AFTER_MOVE: f32 = "+rust_float(fields[9])+";",
    "const VS_SCALE_TIME: f32 = "+rust_float(fields[10])+";",
    "const VS_AFTER_SCALE: f32 = "+rust_float(fields[11])+";",
    "const VS_FILL_TIME: f32 = "+rust_float(fields[12])+";",
    "const VS_AFTER_FILL: f32 = "+rust_float(fields[13])+";",
    "const VS_NAME_HOLD: f32 = "+rust_float(fields[14])+";",
    "const VS_EXTRA: f32 = "+rust_float(source["extra_interval"])+";",
    "const VS_AVATAR_START: [[f32;2];2] = ["+", ".join(rust_pair(r["position"]) for r in rs[:2])+"];",
    "const VS_AVATAR_END: [[f32;2];2] = ["+rust_pair(fields[:2])+", "+rust_pair(fields[2:4])+"];",
    "const VS_AVATAR_SIZE: [[f32;2];2] = ["+", ".join(rust_pair([r["size"][i]*r["scale"][i] for i in range(2)]) for r in rs[:2])+"];",
    "const VS_AVATAR_PIVOT: [[f32;2];2] = ["+", ".join(rust_pair(r["pivot"]) for r in rs[:2])+"];",
    "const VS_IMAGE_POS: [f32;2] = "+rust_pair(rs[2]["position"])+";",
    "const VS_IMAGE_SIZE: [f32;2] = "+rust_pair(rs[2]["size"])+";",
    "const VS_IMAGE_PIVOT: [f32;2] = "+rust_pair(rs[2]["pivot"])+";",
    "const VS_IMAGE_START: [f32;2] = "+rust_pair(rs[2]["scale"])+";",
    "const VS_IMAGE_END: [f32;2] = "+rust_pair(fields[4:6])+";",
    "const VS_ALPHA_END: f32 = "+rust_float(fields[6])+";",
    "const VS_FILL_END: f32 = "+rust_float(fields[7])+";",
])
vs_source = r'''//! Original VS assets and imported Unity reference layout (sharedassets0.assets).
//! All source-sized VS elements share one uniform 2730x1536 canvas scale.
use bevy::{prelude::*, window::PrimaryWindow};
use crate::{campaign::Session, content::Content, core::Fight};
// SOURCE_VS_CONSTANTS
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
// Native Init uses Append/Join, with two sequential half-duration fills.
#[derive(Clone, Copy, Debug)]
struct VsSample { avatar:f32, logo:f32, stripe:[f32;2], names:bool }
fn vs_ease(t:f32)->f32 {
    // DOTween standard OutQuad; global source override not yet verified.
    let t=t.clamp(0.,1.); 1.-(1.-t)*(1.-t)
}
fn vs_sample(seconds:f32)->VsSample {
    let logo_start=VS_MOVE+VS_AFTER_MOVE;
    let stripe_start=logo_start+VS_SCALE_TIME+VS_AFTER_SCALE;
    let half=VS_FILL_TIME*0.5;
    let name_start=stripe_start+VS_FILL_TIME+VS_AFTER_FILL;
    VsSample{avatar:vs_ease(seconds/VS_MOVE),
        logo:vs_ease((seconds-logo_start)/VS_SCALE_TIME),
        stripe:[vs_ease((seconds-stripe_start)/half)*VS_FILL_END,vs_ease((seconds-stripe_start-half)/half)*VS_FILL_END],
        names:seconds+0.00001>=name_start}
}
fn source_rect(pos:[f32;2],size:[f32;2],pivot:[f32;2],scale:f32,cw:f32,ch:f32)->Node {
    px_rect(cw*0.5+(pos[0]-size[0]*pivot[0])*scale,
        ch*0.5-(pos[1]+size[1]*(1.-pivot[1]))*scale,size[0]*scale,size[1]*scale)
}
fn lerp_pair(a:[f32;2],b:[f32;2],t:f32)->[f32;2]{
    [a[0]+(b[0]-a[0])*t,a[1]+(b[1]-a[1])*t]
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
    c.entity(canvas).add_child(left_avatar);
    let right_avatar = c.spawn((px_rect(ww * 0.68 - avatar_size * 0.5, wh * 0.12, avatar_size, avatar_size), ImageNode::new(server.load("original_ui/ui3/avatar_hero.png")), Part(1), GlobalZIndex(19), bevy::ui::FocusPolicy::Pass)).id();
    c.entity(canvas).add_child(right_avatar);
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
    images: Res<Assets<Image>>,
    mut roots: Query<&mut Visibility, (With<VsRoot>, Without<FightBanner>)>,
    mut canvases: Query<&mut Node, (With<VsCanvas>, Without<FightBanner>)>,
    mut stripe_nodes: Query<(&StripePart, &mut Node, &mut ImageNode), (Without<VsCanvas>, Without<Part>, Without<FightBanner>)>,
    mut banner: Query<(&mut Visibility, &mut Node, &mut ImageNode), (With<FightBanner>, Without<Part>, Without<VsRoot>, Without<VsCanvas>, Without<StripePart>)>,
    mut parts: Query<(&Part, &mut Node, Option<&mut ImageNode>, &mut Visibility), (Without<FightBanner>, Without<VsRoot>, Without<VsCanvas>, Without<StripePart>)>,
    mut names: Query<(&NameText, &mut Text, &mut TextFont)>,
) {
    let (ww, wh) = windows.single().ok().map_or((640.0, 360.0), |w| (w.width(), w.height()));
    let (scale, left, top, cw, ch) = canvas_geometry(ww, wh);
    for mut node in &mut canvases { *node = px_rect(left, top, cw, ch); }
    let seconds=VS_TICKS.saturating_sub(f.vs_left) as f32/60.;
    let sample=vs_sample(seconds);
    for (stripe, mut node, mut img) in &mut stripe_nodes {
        let i=stripe.0 as usize;
        let fill=sample.stripe[i].clamp(0.,1.);
        let width=984.0*scale;
        let (x,y,h)=if i==0 {(cw*0.5-width*1.065,ch*0.5-484.0*scale*0.5+6.0*scale,484.0*scale)}
            else {(cw*0.5+width*0.065,ch*0.5-508.0*scale*0.5-6.0*scale,508.0*scale)};
        // Reveal from the central edge. Serialized Image fillOrigin still
        // needs verification; preserve the existing stripe parent layout.
        let shift=if i==0{1.-fill}else{0.};
        *node=px_rect(x+width*shift,y,width*fill,h);
        img.color=if fill>0.{Color::WHITE}else{Color::NONE};
        img.rect=images.get(&img.image).map(|image|{
            let size=image.size().as_vec2();
            Rect::new(size.x*shift,0.,size.x*(shift+fill),size.y)
        });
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
    for (part, mut node, img, mut visibility) in &mut parts {
        *visibility=if matches!(part.0,2|3)&&!sample.names{Visibility::Hidden}else{Visibility::Inherited};
        match part.0 {
            0 | 1 => {
                let is_left = part.0 == 0;
                if let Some(mut img) = img {
                    let path = portrait(if is_left { left_avatar } else { right_avatar });
                    if let Some(path) = path { let handle = server.load(path); if img.image != handle { img.image = handle; } img.color = Color::WHITE; }
                    else { img.color = Color::NONE; }
                }
                let i=part.0 as usize;
                *node=source_rect(lerp_pair(VS_AVATAR_START[i],VS_AVATAR_END[i],sample.avatar),
                    VS_AVATAR_SIZE[i],VS_AVATAR_PIVOT[i],scale,cw,ch);
            }
            2 | 3 => {
                let is_left = part.0 == 2;
                let center_x = (1365.0 + if is_left { -650.0 } else { 650.0 }) * scale;
                let center_y = (768.0 + if is_left { -300.0 } else { 300.0 }) * scale;
                *node = px_rect(center_x - 375.0 * scale, center_y - 175.0 * scale, 750.0 * scale, 350.0 * scale);
            }
            4 => {
                let z=lerp_pair(VS_IMAGE_START,VS_IMAGE_END,sample.logo);
                *node=source_rect(VS_IMAGE_POS,[VS_IMAGE_SIZE[0]*z[0],VS_IMAGE_SIZE[1]*z[1]],VS_IMAGE_PIVOT,scale,cw,ch);
                if let Some(mut img)=img{img.color=Color::srgba(1.,1.,1.,sample.logo*VS_ALPHA_END);}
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
    fn native_vs_sequence_boundaries(){
        assert_eq!(vs_sample(0.).avatar,0.);
        assert!((vs_sample(VS_MOVE).avatar-1.).abs()<1e-5);
        let logo=VS_MOVE+VS_AFTER_MOVE;
        assert_eq!(vs_sample(logo-0.01).logo,0.);
        let stripe=logo+VS_SCALE_TIME+VS_AFTER_SCALE;
        let middle=vs_sample(stripe+VS_FILL_TIME*0.5);
        assert!((middle.stripe[0]-VS_FILL_END).abs()<1e-5);
        assert!(middle.stripe[1]<1e-5);
        let names=stripe+VS_FILL_TIME+VS_AFTER_FILL;
        assert!(!vs_sample(names-1./60.).names);
        assert!(vs_sample(names).names);
        let end=names+VS_NAME_HOLD+VS_EXTRA;
        assert!((VS_TICKS as f32/60.-end).abs()<1./60.+1e-5);
    }
    #[test]
    fn vs_update_system_initializes_without_query_conflicts() {
        let mut world = World::new();
        let mut system = IntoSystem::into_system(update);
        system.initialize(&mut world);
    }
}
'''
vs_source=vs_source.replace("// SOURCE_VS_CONSTANTS",constants,1)
p = root / "src/prefight.rs"
p.write_text(vs_source, encoding="utf-8")

report_path = root / "analysis/shop_vs_reference_report.json"
report = json.loads(report_path.read_text(encoding="utf-8"))
report.setdefault("changes", []).append("VS layout: source 2730x1536 canvas uses a uniform fit scale, preserving original VS and stripe proportions on ultrawide screens; the background remains full-screen.")
report.setdefault("changes", []).append("VS stripe pivots are preserved: left anchored on its right edge, right anchored on its left edge; Unity scales and rotation remain unchanged.")
report.setdefault("vs_source", {})["canvas_reference"] = [2730, 1536]
report["vs_source"]["canvas_fit"] = "uniform min(window_width/2730, window_height/1536)"
report["vs_source"]["native_sequence"] = source
report.setdefault("limitations", []).append("VS native durations and endpoints are source-bound; DOTween global easing, initial Image alpha/fill origin and PvP-specific callback binding remain to be verified.")
report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

assert "VsCanvas" in vs_source and "canvas_geometry" in vs_source and "GlobalZIndex(20)" in vs_source
assert "pub(crate) struct StripePart" in vs_source and "pub(crate) struct NameText" in vs_source
assert r"\nfn fit_number" not in (root / "src/menu_fidelity.rs").read_text(encoding="utf-8")
print("Uniform original VS canvas and currency formatter verified.")
