#!/usr/bin/env python3
"""Shop-only reference framing. Keep original artwork and animation channels."""
from pathlib import Path
import json
import struct

R=Path.cwd()
def edit(path, replacements, append=""):
    p=R/path
    s=p.read_text(encoding="utf-8")
    for old,new in replacements:
        if s.count(old)!=1:
            raise RuntimeError(f"{path}: expected one shop reference anchor: {old[:140]!r}")
        s=s.replace(old,new,1)
    p.write_text(s+append,encoding="utf-8")

# Use actual texture dimensions, not a second equipment-specific multiplier.
# The shared box is estimated from the two 2048x921 reference screenshots.
# Only headers are read: the original pixels are untouched.
dimensions={}
for p in sorted((R/"assets").rglob("*.png")):
    with p.open("rb") as f:
        header=f.read(24)
    if len(header)==24 and header[:8]==b"\x89PNG\r\n\x1a\n" and header[12:16]==b"IHDR":
        w,h=struct.unpack(">II",header[16:24])
        if w and h:
            dimensions[p.relative_to(R/"assets").as_posix()]=[w,h]
assert dimensions,"No original PNG dimensions available"
(R/"assets/data/shop_icon_dimensions.json").write_text(json.dumps(dimensions,separators=(",",":"))+"\n",encoding="utf-8")

edit("src/menu_equipment.rs",[
    (
        'if let Some(path)=menu::item_icon(it){let icon=c.spawn((ImageNode::new(server.load(path)),Node{height:Val::Percent(100.),max_width:Val::Percent(100.),..default()},bevy::ui::FocusPolicy::Pass)).id();attach(c,img_root,icon);if locked{c.entity(icon).insert(crate::original_ui_material::LockedItemGrayscale);}}',
        'if let Some(path)=menu::item_icon(it){let icon_node=if s.screen==Screen::Shop{shop_reference_icon_node(&path)}else{shop_original_icon_node()};let icon=c.spawn((ImageNode::new(server.load(path)),icon_node,bevy::ui::FocusPolicy::Pass)).id();attach(c,img_root,icon);if locked{c.entity(icon).insert(crate::original_ui_material::LockedItemGrayscale);}}'
    ),
    (
        'let root=c.spawn((rect(center_x-w*0.5,84.-h,w,h),ZIndex(-1),bevy::ui::FocusPolicy::Pass)).id();',
        'let root=c.spawn((rect(center_x-w*0.5,shop_preview_bottom(h)-h,w,h),ZIndex(-1),bevy::ui::FocusPolicy::Pass)).id();'
    ),
],r'''
// Equal maximum visible extents, while retaining each source sprite aspect.
fn shop_original_icon_node()->Node{
 Node{height:Val::Percent(100.),max_width:Val::Percent(100.),..default()}
}
fn shop_reference_icon_extent(w:u32,h:u32)->Option<(f32,f32)>{
 if w==0||h==0{return None;}
 let (w,h)=(w as f32,h as f32);
 let k=(164./w).min(76./h);
 Some((w*k,h*k))
}
fn shop_reference_icon_node(path:&str)->Node{
 static D:std::sync::OnceLock<std::collections::BTreeMap<String,[u32;2]>>=std::sync::OnceLock::new();
 let d=D.get_or_init(||serde_json::from_str(include_str!("../assets/data/shop_icon_dimensions.json")).expect("original item texture dimensions"));
 let Some([w,h])=d.get(path).copied()else{return shop_original_icon_node();};
 let Some((w,h))=shop_reference_icon_extent(w,h)else{return shop_original_icon_node();};
 Node{width:Val::Px(w),height:Val::Px(h),max_width:Val::Percent(100.),max_height:Val::Percent(100.),flex_shrink:0.,align_self:AlignSelf::Center,..default()}
}
fn shop_preview_bottom(height:f32)->f32{
 // The private 512px target places the stance foot at y=-248, eight
 // pixels above its bottom. Align that point with the continuous floor.
 crate::original_dojo::SHOP_FLOOR_Y*100.+height*8./512.
}
#[cfg(test)]mod shop_reference_framing_tests{
 use super::*;
 #[test]fn equal_icon_box_keeps_original_aspect(){
  for (w,h) in [(400,100),(100,400),(100,100),(2048,512)]{
   let (x,y)=shop_reference_icon_extent(w,h).unwrap();
   assert!(x<=164.001&&y<=76.001);
   assert!((x/y-w as f32/h as f32).abs()<0.0001);
   assert!((x-164.).abs()<0.001||(y-76.).abs()<0.001);
  }
  assert!(shop_reference_icon_extent(0,100).is_none());
 }
 #[test]fn preview_feet_match_floor(){
  let h=72.;
  assert!((shop_preview_bottom(h)-h*8./512.-crate::original_dojo::SHOP_FLOOR_Y*100.).abs()<0.001);
 }
}
''')

edit("src/menu_preview.rs",[
    (
        ' let center=(lo.x+hi.x)*0.5;\n Some(Transform::from_xyz(-center*scale,-248.-lo.y*scale,0.).with_scale(Vec3::splat(scale)))',
        ' // Original shop clip X is already relative to source node 18.\n // Do not move that root when a new stance changes its visual bounds.\n Some(Transform::from_xyz(0.,-248.-lo.y*scale,0.).with_scale(Vec3::splat(scale)))'
    ),
    ('assert!((foot.x+head.x).abs()<0.001);','assert_eq!(t.translation.x,0.);'),
    ('let mut display_fit=fit.fit.clone();','let display_fit=fit.fit.clone();'),
    ('if let Some((from,old_fit,elapsed_blend))=preview.transition.as_mut(){','if let Some((from,_old_fit,elapsed_blend))=preview.transition.as_mut(){'),
    ('  display_fit=blend_shop_fit(old_fit,&fit.fit,a);','  // Blend the authored pose, not the fixed shop presentation transform.'),
    (
        'let preview_shake=authored.map(|(spec,clip,_,t)|shop_preview_shake(spec,t,clip.fps,display_fit.scale.x)).unwrap_or(Vec2::ZERO);',
        'let preview_shake=Vec2::ZERO; // Shop does not shake the fighter or detached effects.'
    ),
])

# Keep the persistent scenery and its original textures; do not touch Forge,
# Home, or the battle scene. The floor is one continuous source-color strip,
# aligned to the screenshot baseline, rather than multiple tiled quads.
edit("src/original_dojo.rs",[],r'''
pub(crate) const SHOP_FLOOR_Y:f32=780./921.;
pub(crate) fn shop_background_fixed(c:&mut Commands,root:Entity,server:&AssetServer){
 shop_background(c,root,server);
 let shade=c.spawn((node([0.,0.,1.,1.]),BackgroundColor(Color::srgba(0.,0.,0.,0.12)),FocusPolicy::Pass)).id();
 attach(c,root,shade);
 let floor=c.spawn((node([0.,SHOP_FLOOR_Y,1.,1.-SHOP_FLOOR_Y]),BackgroundColor(Color::srgb(40./255.,20./255.,11./255.)),FocusPolicy::Pass)).id();
 attach(c,root,floor);
}
''')
edit("src/menu.rs",[
    ('crate::original_dojo::shop_background(&mut cmd,background,&server);','crate::original_dojo::shop_background_fixed(&mut cmd,background,&server);'),
])
print("RF_SHOP_REFERENCE_FRAMING",json.dumps({"reference":[2048,921],"floor_y":780/921,"floor_rgb":[40,20,11],"shade_alpha":0.12,"icon_max_logical_px":[164,76],"texture_dimensions":len(dimensions),"root":"source node 18 X, fixed presentation transform, no shop ShakeScreen","limitations":"reference-derived layout, device verification pending; no claim of decoded original floor mesh"}))
