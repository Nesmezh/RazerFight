#!/usr/bin/env python3
"""Shop-only reference framing. Keep original artwork and animation channels."""
from pathlib import Path
import json
import struct
from PIL import Image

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
visible_rects={}
for p in sorted((R/"assets").rglob("*.png")):
    with p.open("rb") as f:
        header=f.read(24)
    if len(header)==24 and header[:8]==b"\x89PNG\r\n\x1a\n" and header[12:16]==b"IHDR":
        w,h=struct.unpack(">II",header[16:24])
        if w and h:
            key=p.relative_to(R/"assets").as_posix()
            dimensions[key]=[w,h]
            # Read alpha only for textures of plausible item-icon size.
            # Larger source textures keep the full rect, avoiding excessive
            # decoding of scene atlases. No texture is rewritten.
            if w<=2048 and h<=2048:
                with Image.open(p) as im:
                    if "A" in im.getbands() or "transparency" in im.info:
                        alpha=im.getchannel("A") if "A" in im.getbands() else im.convert("RGBA").getchannel("A")
                        box=alpha.getbbox()
                        if box and box!=(0,0,w,h):
                            visible_rects[key]=list(box)
assert dimensions,"No original PNG dimensions available"
(R/"assets/data/shop_icon_dimensions.json").write_text(json.dumps(dimensions,separators=(",",":"))+"\n",encoding="utf-8")
(R/"assets/data/shop_icon_visible_rects.json").write_text(json.dumps(visible_rects,separators=(",",":"))+"\n",encoding="utf-8")

# Preserve the original shop manifest for Forge. Bake the same RGB
# attenuation into every scenery layer, including its base color, so
# no foreground image can bypass a separate overlay. Keep source alpha
# and transparency animation unchanged.
SHOP_SCENE_LIGHT=0.76
shop=json.loads((R/"assets/data/original_dojo_ui.json").read_text(encoding="utf-8"))
def dim_rgb(color):
    return [v*SHOP_SCENE_LIGHT if i<3 else v for i,v in enumerate(color)]
shop["color"]=dim_rgb(shop.get("color",[40/255,20/255,9/255]))
for layer in shop["layers"]:
    layer["tint"]=dim_rgb(layer["tint"])
(R/"assets/data/shop_reference_dimmed.json").write_text(json.dumps(shop,separators=(",",":"))+"\n",encoding="utf-8")

edit("src/menu_equipment.rs",[
    (
        'if let Some(path)=menu::item_icon(it){let icon=c.spawn((ImageNode::new(server.load(path)),Node{height:Val::Percent(100.),max_width:Val::Percent(100.),..default()},bevy::ui::FocusPolicy::Pass)).id();attach(c,img_root,icon);if locked{c.entity(icon).insert(crate::original_ui_material::LockedItemGrayscale);}}',
        'if let Some(path)=menu::item_icon(it){let mut image=ImageNode::new(server.load(path.clone()));let icon_node=if s.screen==Screen::Shop{shop_reference_icon_node(&path,&mut image)}else{shop_original_icon_node()};let icon=c.spawn((image,icon_node,bevy::ui::FocusPolicy::Pass)).id();attach(c,img_root,icon);if locked{c.entity(icon).insert(crate::original_ui_material::LockedItemGrayscale);}}'
    ),
    (
        'let root=c.spawn((rect(center_x-w*0.5,84.-h,w,h),ZIndex(-1),bevy::ui::FocusPolicy::Pass)).id();',
        'let root=c.spawn((rect(center_x-w*0.5,shop_preview_bottom(h)-h,w,h),ZIndex(2),bevy::ui::FocusPolicy::Pass)).id();'
    ),
    (
        'let image=c.spawn((PreviewView,ImageNode::new(pv.image.clone()),Node{width:Val::Percent(100.),height:Val::Percent(100.),..default()},bevy::ui::FocusPolicy::Pass)).id();attach(c,root,image);',
        'let image=c.spawn((PreviewView,ImageNode{color:crate::original_dojo::shop_reference_preview_tint(),..ImageNode::new(pv.image.clone())},Node{width:Val::Percent(100.),height:Val::Percent(100.),..default()},bevy::ui::FocusPolicy::Pass)).id();attach(c,root,image);'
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
fn shop_reference_icon_node(path:&str,image:&mut ImageNode)->Node{
 static D:std::sync::OnceLock<std::collections::BTreeMap<String,[u32;2]>>=std::sync::OnceLock::new();
 static R:std::sync::OnceLock<std::collections::BTreeMap<String,[u32;4]>>=std::sync::OnceLock::new();
 let d=D.get_or_init(||serde_json::from_str(include_str!("../assets/data/shop_icon_dimensions.json")).expect("original item texture dimensions"));
 let r=R.get_or_init(||serde_json::from_str(include_str!("../assets/data/shop_icon_visible_rects.json")).expect("original item alpha bounds"));
 let Some([w,h])=d.get(path).copied()else{return shop_original_icon_node();};
 let (w,h)=if let Some([x0,y0,x1,y1])=r.get(path).copied().filter(|[x0,y0,x1,y1]|x0<x1&&y0<y1&&*x1<=w&&*y1<=h){
  image.rect=Some(bevy::math::Rect::new(x0 as f32,y0 as f32,x1 as f32,y1 as f32));
  (x1-x0,y1-y0)
 }else{(w,h)};
 let Some((w,h))=shop_reference_icon_extent(w,h)else{return shop_original_icon_node();};
 // Set the limiting axis and let the intrinsic ratio determine the other.
 // The parent can constrain either dimension without stretching the image.
 Node{width:Val::Px(w),height:Val::Auto,aspect_ratio:Some(w/h),max_width:Val::Percent(100.),max_height:Val::Px(h),flex_shrink:0.,align_self:AlignSelf::Center,..default()}
}
fn shop_preview_bottom(height:f32)->f32{
 crate::original_dojo::shop_preview_bottom_percent(height)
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
  let ground=crate::original_dojo::SHOP_GROUND_TARGET_Y;
  let target=crate::original_dojo::SHOP_TARGET_SIZE;
  assert!((shop_preview_bottom(h)-h*(0.5+ground/target)-crate::original_dojo::SHOP_FLOOR_Y*100.).abs()<0.001);
 }
}
''')

# Reference crop 1: the two original source sprites use the same
# presentation rectangle, not the generic resizable button skin.
edit("src/menu_equipment.rs",[
    (
        'fn action(c:&mut Commands,p:Entity,s:impl Into<String>,a:Act,green:bool,server:&AssetServer)->Entity{let height=if matches!(&a,Act::Equip(_)|Act::ForgeItem(_)){26.}else{29.};let skin=if green{"CommonButtons.BtnGreen"}else{"CommonButtons.BtnWhite"};let e=c.spawn((Button,OriginalIcon,a,Node{min_height:Val::Px(height),width:Val::Percent(100.),flex_shrink:0.,align_items:AlignItems::Center,justify_content:JustifyContent::Center,..default()},crate::menu_source::skin(server,skin))).id();attach(c,p,e);text(c,e,s,13.,ink());e}',
        'fn action(c:&mut Commands,p:Entity,s:impl Into<String>,a:Act,green:bool,server:&AssetServer)->Entity{let pair=matches!(&a,Act::Equip(_)|Act::ForgeItem(_));let skin=if green{"CommonButtons.BtnGreen"}else{"CommonButtons.BtnWhite"};let e=if pair{c.spawn((Button,OriginalIcon,a,Node{width:Val::Percent(100.),height:Val::Px(26.4),min_height:Val::Px(26.4),max_height:Val::Px(26.4),flex_shrink:0.,align_items:AlignItems::Center,justify_content:JustifyContent::Center,..default()},ImageNode::new(server.load(format!("original_ui/{skin}.png"))))).id()}else{c.spawn((Button,OriginalIcon,a,Node{min_height:Val::Px(29.),width:Val::Percent(100.),flex_shrink:0.,align_items:AlignItems::Center,justify_content:JustifyContent::Center,..default()},crate::menu_source::skin(server,skin))).id()};attach(c,p,e);text(c,e,s,13.,ink());e}'
    ),
    (
        'let [bw,bh]=dimensions("try");\n let (button_top,button_gap)=if s.screen==Screen::Shop{(20.7,7.)}else{(20.2,5.)};',
        'let [bw,bh]=dimensions("try");\n let (bw,bh)=if s.screen==Screen::Shop{(17.8,26.4/3.6)}else{(bw,bh)};\n let (button_top,button_gap)=if s.screen==Screen::Shop{(20.7,6.6)}else{(20.2,5.)};'
    ),
    (
        'let bg=c.spawn((rect(0.,100.-cat_h,100.,cat_h),crate::original_ui_material::ShopFader,bevy::ui::FocusPolicy::Pass)).id();attach(c,band,bg);',
        'if s.screen!=Screen::Shop{let bg=c.spawn((rect(0.,100.-cat_h,100.,cat_h),crate::original_ui_material::ShopFader,bevy::ui::FocusPolicy::Pass)).id();attach(c,band,bg);}'
    ),
])
# Reference crop 2: resolve the original locale's ButtonFont role, not
# the general content fallback used for LabelAlias. Keep the source
# wheel geometry, translation and click behavior.
edit("src/fonts.rs",[
    (' let l=locale();\n if let Some(b)=key.and_then(|k|catalog().bindings.get(k)){',
     ' let l=locale();\n if key==Some("role:button"){return (&l.button,1.,l.line_spacing);}\n if let Some(b)=key.and_then(|k|catalog().bindings.get(k)){'),
])
edit("src/original_scroll.rs",[
    ('Text::new(content.tr("menu")),TextFont{font_size:l.font_size*UNIT,..default()},crate::fonts::SourceFont::new("ce025dc403a264824958785cdd7f8955:218",Some(l.font_size*UNIT))',
     'Text::new(content.tr("menu").to_uppercase()),TextFont{font_size:17.,..default()},crate::fonts::SourceFont::new("role:button",Some(17.))'),
])
# Level/MAX layout is owned by apply_shop_vs_reference.py.
# Do not overwrite its reference coordinates or require obsolete anchors.

# Rebase the preview-only flex history when the fighter's scene origin
# moves. All three Verlet fields and the previous anchor sample must
# move together; changing just the current particles invents velocity.
edit("src/flex.rs",[
    ('state:Option<State>,previous:Option<Pose>,accumulator:f32,',
     'state:Option<State>,previous:Option<Pose>,accumulator:f32,scene_origin:Option<Vec3>,'),
    ('impl ShopWeaponFlex{\n pub(crate) fn advance(',
     '''impl ShopWeaponFlex{
 pub(crate) fn rebase_scene(&mut self,origin:Vec3){
  if !origin.is_finite(){*self=Self::default();return;}
  if let Some(old)=self.scene_origin{
   let shift=old-origin;
   if let Some(state)=self.state.as_mut(){
    for field in [&mut state.p,&mut state.old,&mut state.last]{
     for p in field.iter_mut(){*p+=shift;}
    }
   }
   if let Some(pose)=self.previous.as_mut(){for p in pose{*p+=shift;}}
  }
  self.scene_origin=Some(origin);
 }
 pub(crate) fn advance('''),
])
edit("src/menu_preview.rs",[
    ('shop_demo_held:bool,shop_demo_hold_age:f32,trial_cursor:', 'shop_root_anchor:f32,shop_scene_floor:Option<ShopSceneFloor>,shop_demo_held:bool,shop_demo_hold_age:f32,trial_cursor:'),
    ('shop_demo_held:false,shop_demo_hold_age:0.,trial_cursor:', 'shop_root_anchor:0.,shop_scene_floor:None,shop_demo_held:false,shop_demo_hold_age:0.,trial_cursor:'),
    ('preview.trial_cursor=None;preview.weapon_flex=Default::default();preview.shop_demo_held=false;', 'preview.trial_cursor=None;preview.weapon_flex=Default::default();if preview.transition.is_none(){preview.shop_root_anchor=0.;}preview.shop_scene_floor=None;preview.shop_demo_held=false;'),
    (
        ' let center=(lo.x+hi.x)*0.5;\n Some(Transform::from_xyz(-center*scale,-248.-lo.y*scale,0.).with_scale(Vec3::splat(scale)))',
        ' // Original shop clip X is already relative to source node 18.\n // Do not move that root when a new stance changes its visual bounds.\n Some(Transform::from_xyz(0.,crate::original_dojo::SHOP_GROUND_TARGET_Y-lo.y*scale,0.).with_scale(Vec3::splat(scale)))'
    ),
    ('assert!((foot.x+head.x).abs()<0.001);','assert_eq!(t.translation.x,0.);'),
    ('fn begin_shop_transition(preview:&mut Preview){\n preview.transition=preview.last_pose.as_ref().map(|(f,t)|(f.clone(),t.clone(),0.));',
     'fn begin_shop_transition(preview:&mut Preview){\n preview.shop_root_anchor=preview.last_pose.as_ref().and_then(|(f,t)|shop_display_root_x(f,t)).unwrap_or(0.);\n preview.shop_scene_floor=None;\n preview.transition=preview.last_pose.as_ref().map(|(f,t)|(f.clone(),t.clone(),0.));'),
    ('preview.intro_elapsed=None;preview.transition=None;preview.elapsed=0.;preview.try_attack=true;',
     'preview.intro_elapsed=None;if preview.fitting.as_ref().is_some_and(|f|f.selection.screen==Screen::Shop){begin_shop_transition(preview);}else{preview.transition=None;}preview.elapsed=0.;preview.try_attack=true;'),
    ('  preview.last_pose=None;\n  preview.transition=None;\n  preview.elapsed=0.;',
     '  preview.last_pose=None;\n  preview.transition=None;\n  preview.shop_root_anchor=0.;preview.shop_scene_floor=None;\n  preview.elapsed=0.;'),
    ('  if preview.shop_demo_held{preview.transition=None;}\n  false','  // Finish any entry blend even if the source clip is already held.\n  false'),
    ('   if preview.shop_demo_held{preview.transition=None;}\n  }else if advance_trial','   // The terminal source sample remains fixed while the entry blend completes.\n  }else if advance_trial'),
    ('fn shop_effect_draws(server:&AssetServer,spec:&ShopEntrySpec,clip:&Clip,window:FrameWindow,elapsed:f32,frame:&Frame,fit:&Transform,hold_age:Option<f32>)->Vec<(Sprite,Transform)>{',
     'fn shop_effect_draws(server:&AssetServer,spec:&ShopEntrySpec,clip:&Clip,window:FrameWindow,elapsed:f32,frame:&Frame,fit:&Transform,hold_age:Option<f32>,scene:Option<(&ShopSceneFloor,f32)>)->Vec<(Sprite,Transform)>{'),
    ('  let sampled=if !e.follow{Some(shop_effect_anchor(clip,window,e.birth))}\n   else if let Some(frame)=detached{Some(shop_effect_anchor(clip,window,frame))}\n   else{None};',
     '  let anchor_frame=if !e.follow{Some(e.birth)}else{detached};\n  let sampled=anchor_frame.map(|i|shop_effect_anchor(clip,window,i));'),
    ('  out.extend(crate::vfx::shop_effect_draw(server,&e.sequence,elapsed-birth+hold_age.unwrap_or(0.),at,fit,e.scale,e.rate,e.looped,e.background,rotation));',
     '  let anchor_fit=anchor_frame.and_then(|i|scene.and_then(|(c,root)|shop_effect_scene_fit(c,root,&spec.clip,window,clip.fps,i,fit)));\n  out.extend(crate::vfx::shop_effect_draw(server,&e.sequence,elapsed-birth+hold_age.unwrap_or(0.),at,anchor_fit.as_ref().unwrap_or(fit),e.scale,e.rate,e.looped,e.background,rotation));'),
    ('shop_effect_draws(&server,spec,clip,w,t,&frame,&display_fit,None)',
     'shop_effect_draws(&server,spec,clip,w,t,&frame,&display_fit,None,preview.shop_scene_floor.as_ref().map(|c|(c,preview.shop_root_anchor)))'),
    ('shop_effect_draws(&server,spec,clip,w,t,&frame,&display_fit,Some(preview.shop_demo_hold_age))',
     'shop_effect_draws(&server,spec,clip,w,t,&frame,&display_fit,Some(preview.shop_demo_hold_age),preview.shop_scene_floor.as_ref().map(|c|(c,preview.shop_root_anchor)))'),
    ('   if !was_held{preview.weapon_flex.advance_seeded(key,&pose,&seeds,delta);}',
     '   if let Some(origin)=shop_flex_scene_origin(&display_fit){preview.weapon_flex.rebase_scene(origin);}\n   if !was_held{preview.weapon_flex.advance_seeded(key,&pose,&seeds,delta);}'),
    (' if let Some((spec,clip,_,t))=authored.filter(|_|!preview.shop_demo_held){\n  shop_child_geometry(spec,t,clip.fps,&fit.fit,&mut verts);',
     ' if let Some((spec,clip,w,t))=authored.filter(|_|!preview.shop_demo_held){\n  shop_child_geometry_scene(spec,t,clip.fps,&fit.fit,&display_fit,preview.shop_scene_floor.as_ref().map(|c|(c,preview.shop_root_anchor,w)),&mut verts);'),
    ('fn shop_effect_end(spec:&ShopEntrySpec,clip:&Clip,duration:f32,fit:Option<&Transform>)->f32{',
     '''fn shop_effect_end(spec:&ShopEntrySpec,clip:&Clip,duration:f32,fit:Option<&Transform>)->f32{
 shop_effect_end_scene(spec,clip,duration,fit,None)
}
fn shop_effect_end_scene(spec:&ShopEntrySpec,clip:&Clip,duration:f32,fit:Option<&Transform>,scene:Option<(&ShopSceneFloor,f32,FrameWindow)>)->f32{'''),
    ('let visible=fit.map(|f|shop_child_visible_frames(c,f)).unwrap_or(c.points.len());',
     'let visible=fit.map(|f|shop_child_visible_frames_scene(spec,c,clip.fps,f,scene)).unwrap_or(c.points.len());'),
    (' let intro_duration=fit.intro.and_then(|(name,w)|lib.db.clips.get(name).map(|c|{',
     ''' // Prepare the same contact track before calculating the child tail.
 if is_shop{
  let active=if preview.try_attack{
   fit.attack.and_then(|name|lib.db.clips.get(name).map(|clip|(name,clip,shop_trial_window(fit,clip))))
  }else if preview.intro_elapsed.is_some(){
   fit.intro.and_then(|(name,w)|lib.db.clips.get(name).map(|clip|(name,clip,w)))
  }else{None};
  if let Some((name,clip,w))=active{
   shop_scene_floor_cache(&fit.actor,name,clip,w,hold_weapon,&mut preview.shop_scene_floor);
  }
 }
 let intro_duration=fit.intro.and_then(|(name,w)|lib.db.clips.get(name).map(|c|{'''),
    ('shop_intro_spec(fit).map(|spec|shop_effect_end(spec,c,duration,Some(&fit.fit))).unwrap_or(duration)',
     'shop_intro_spec(fit).map(|spec|shop_effect_end_scene(spec,c,duration,Some(&fit.fit),preview.shop_scene_floor.as_ref().map(|floor|(floor,preview.shop_root_anchor,w)))).unwrap_or(duration)'),
    ('shop_effect_end(spec,clip,trial_duration,Some(&fit.fit))',
     'shop_effect_end_scene(spec,clip,trial_duration,Some(&fit.fit),preview.shop_scene_floor.as_ref().map(|floor|(floor,preview.shop_root_anchor,shop_trial_window(fit,clip))))'),
    ('fn shop_child_draws(server:&AssetServer,spec:&ShopEntrySpec,elapsed:f32,fps:f32,fit:&Transform,visibility_fit:&Transform)->Vec<(Sprite,Transform)>{',
     'fn shop_child_draws(server:&AssetServer,spec:&ShopEntrySpec,elapsed:f32,fps:f32,fit:&Transform,visibility_fit:&Transform,scene:Option<(&ShopSceneFloor,f32,FrameWindow)>)->Vec<(Sprite,Transform)>{'),
    ('let visible_frames=shop_child_visible_frames(child,visibility_fit);',
     'let visible_frames=shop_child_visible_frames_scene(spec,child,fps,visibility_fit,scene);'),
    ('   out.extend(crate::vfx::shop_effect_draw(server,&v.sequence,age,Vec2::from_array(root)+Vec2::from_array(v.shift),fit,v.scale,v.rate,v.looped,v.background,0.));',
     '   let child_t=if v.follow{t}else{v.birth as f32};\n   let projection=shop_child_scene_fit(spec,child,child_t,fps,fit,visibility_fit,scene,!v.follow);\n   out.extend(crate::vfx::shop_effect_draw(server,&v.sequence,age,Vec2::from_array(root)+Vec2::from_array(v.shift),&projection,v.scale,v.rate,v.looped,v.background,0.));'),
    ('shop_child_draws(&server,spec,t,clip.fps,&display_fit,&fit.fit)',
     'shop_child_draws(&server,spec,t,clip.fps,&display_fit,&fit.fit,preview.shop_scene_floor.as_ref().map(|c|(c,preview.shop_root_anchor,w)))'),
    ('let mut display_fit=fit.fit.clone();','let display_fit=fit.fit.clone();'),
    ('if let Some((from,old_fit,elapsed_blend))=preview.transition.as_mut(){','if let Some((from,old_fit,elapsed_blend))=preview.transition.as_mut(){'),
    ('  if fit.actor.weapon_id=="WPN_ITU_IPRAXHIM_MADE"&&frame.points.len()==75&&from.points.len()==67{','  let aligned=shop_pose_in_fit(from,old_fit,&display_fit);\n  let from=&aligned;\n  if fit.actor.weapon_id=="WPN_ITU_IPRAXHIM_MADE"&&frame.points.len()==75&&from.points.len()==67{'),
    ('  display_fit=blend_shop_fit(old_fit,&fit.fit,a);','  // The old pose is already in the current fitting coordinates.\n  if fit.selection.screen==Screen::Shop&&a>0.{shop_transition_floor_guard(&fit.actor,&mut frame,&display_fit);}'),
    ('let display_fit=fit.fit.clone();\n if let Some((from,old_fit,elapsed_blend))=preview.transition.as_mut(){','let mut display_fit=fit.fit.clone();\n if fit.selection.screen==Screen::Shop{\n  let track=if is_try{fit.attack.and_then(|name|lib.db.clips.get(name).map(|clip|(name,clip,shop_trial_window(fit,clip),elapsed+pose_offset)))}else if let (Some(t),Some((name,w)))=(preview.intro_elapsed,fit.intro){lib.db.clips.get(name).map(|clip|(name,clip,w,t))}else{None};\n  if let Some((name,clip,w,t))=track{shop_scene_pose(&fit.actor,&frame,&mut display_fit,name,clip,w,t,hold_weapon,&mut preview.shop_scene_floor);}else{shop_ground_idle(&fit.actor,&mut frame,&display_fit);}\n  display_fit.translation.x+=preview.shop_root_anchor;\n }\n if let Some((from,old_fit,elapsed_blend))=preview.transition.as_mut(){'),
    (
        'let preview_shake=authored.map(|(spec,clip,_,t)|shop_preview_shake(spec,t,clip.fps,display_fit.scale.x)).unwrap_or(Vec2::ZERO);',
        'let preview_shake=Vec2::ZERO; // Shop does not shake the fighter or detached effects.'
    ),
],r'''
// Express the old displayed pose in the new fitting coordinates before
// interpolation. Root transform stays fixed and the first blended frame
// occupies the same screen position even when the previous floor offset differs.
// NPivot is source node 18 for both the 67- and 75-node rigs.
// Capture its displayed coordinate, including an in-progress blend,
// instead of the target transform alone (which may already be moving).
fn shop_display_root_x(frame:&Frame,fit:&Transform)->Option<f32>{
 let p=frame.points.get(18)?;
 let x=p[0]*fit.scale.x+fit.translation.x;
 x.is_finite().then_some(x)
}
fn shop_transition_floor_guard(actor:&Actor,frame:&mut Frame,fit:&Transform){
 if !fit.scale.y.is_finite()||fit.scale.y<=0.{return;}
 if let Some(low)=shop_body_low(actor,frame){
  let y=low*fit.scale.y+fit.translation.y;
  let lift=shop_native_floor_lift(y-SHOP_GROUND_TARGET_Y)/fit.scale.y;
  if lift>0.&&lift.is_finite(){for p in &mut frame.points{p[1]+=lift;}}
 }
}
fn shop_pose_in_fit(from:&Frame,old:&Transform,new:&Transform)->Frame{
 let mut aligned=from.clone();
 if !old.scale.is_finite()||!new.scale.is_finite()||new.scale.x<=0.||new.scale.y<=0.{
  return aligned;
 }
 for p in &mut aligned.points{
  p[0]=(p[0]*old.scale.x+old.translation.x-new.translation.x)/new.scale.x;
  p[1]=(p[1]*old.scale.y+old.translation.y-new.translation.y)/new.scale.y;
 }
 aligned
}
// The scene and its UI floor share the same target-space plane.
// Source clips were imported relative to NPivot in X, so reapply the
// authored pivot displacement rather than pinning the fighter to the origin.
use crate::original_dojo::SHOP_GROUND_TARGET_Y;
struct ShopSceneFloor{clip:String,first:usize,end:usize,origin:f32,sole_offset:f32,contact_track:Vec<Vec2>,duration:f32,terminal_ground:bool}
fn shop_source_roots()->&'static std::collections::BTreeMap<String,Vec<f32>>{
 static ROOTS:std::sync::OnceLock<std::collections::BTreeMap<String,Vec<f32>>>=std::sync::OnceLock::new();
 ROOTS.get_or_init(||serde_json::from_str(include_str!("../assets/data/shop_root_tracks.json")).expect("original shop pivot tracks"))
}
fn shop_body_low(actor:&Actor,frame:&Frame)->Option<f32>{
 if !equipment::body_visible(actor){return None;}
 let mut body=Vec::new();
 equipment::body_model(actor).append(frame,&mut body);
 let low=body.iter().map(|p|p[1]).filter(|v|v.is_finite()).fold(f32::INFINITY,f32::min);
 low.is_finite().then_some(low)
}
// Use the original independent physical nodes and Collisible mask,
// never the weapon mesh or an arbitrary extra channel of a 75-node rig.
fn shop_physical_support(frame:&Frame)->Option<f32>{
 use crate::original_physical_solver as native;
 native::independent().iter().copied()
  .filter(|&i|native::nodes()[i].collisible)
  .filter_map(|i|frame.points.get(i).map(|p|p[1]))
  .filter(|y|y.is_finite()).reduce(f32::min)
}
// The native floor is Y=0. For a kinematic authored pose use its
// vertical response only, as a common translation, not as individual
// node edits (which would deform the animation). X/Z remain authored.
// Equal previous/current X/Z intentionally disables friction in this
// adapter; this is not the dynamic ragdoll solver.
fn shop_native_floor_lift(y:f32)->f32{
 if !y.is_finite(){return 0.;}
 let p=Vec3::new(0.,y,0.);
 let resolved=crate::original_node_boundary::boundary(p,p,true,-f32::MAX,f32::MAX,0.);
 resolved.y-y
}
fn shop_root_delta(roots:&[f32],w:FrameWindow,frame:f32)->Option<f32>{
 if w.first>=w.end||w.end>roots.len()||!frame.is_finite(){return None;}
 let t=frame.clamp(0.,(w.end-w.first-1) as f32);
 let i=w.first+t.floor() as usize;let j=(i+1).min(w.end-1);
 let x=roots[i]+(roots[j]-roots[i])*t.fract()-roots[w.first];
 x.is_finite().then_some(x)
}
// Read the same source skeleton and friction parameter as the battle
// solver. Foot identity comes from the source names, not mesh vertices.
#[derive(serde::Deserialize)]struct ShopFloorNode{name:String,kind:String,children:Vec<usize>,weights:Vec<f32>}
#[derive(serde::Deserialize)]struct ShopFloorParams{friction:f32,iterations:usize}
#[derive(serde::Deserialize)]struct ShopFloorSource{nodes:Vec<ShopFloorNode>,com:usize,params:ShopFloorParams}
fn shop_floor_source()->&'static ShopFloorSource{
 static SOURCE:std::sync::OnceLock<ShopFloorSource>=std::sync::OnceLock::new();
 SOURCE.get_or_init(||serde_json::from_str(include_str!("../assets/equipment/ragdoll.json")).expect("source shop floor nodes and friction"))
}
fn shop_foot_nodes()->impl Iterator<Item=(usize,usize)>{
 let source=shop_floor_source();
 use crate::original_physical_solver as native;
 native::independent().iter().copied().filter_map(move |i|{
  let name=&source.nodes[i].name;
  if !native::nodes()[i].collisible||!(name.starts_with("NHeel")||name.starts_with("NToe")||name.starts_with("NFoot")){return None;}
  let side=if name.ends_with("_1"){0}else if name.ends_with("_2"){1}else{return None;};
  Some((i,side))
 })
}
// Same source COM child list and masses as ragdoll::rig(). This is a
// kinematic support projection, not a recovered dynamic balance controller.
fn shop_com_x(frame:&Frame)->Option<f32>{
 let source=shop_floor_source();
 let mut x=0.;let mut mass=0.;
 for &i in &source.nodes.get(source.com)?.children{
  let m=crate::original_physical_solver::nodes().get(i)?.mass;
  let p=frame.points.get(i)?[0];
  if !m.is_finite()||m<0.||!p.is_finite(){return None;}
  x+=m*p;mass+=m;
 }
 (mass>0.&&x.is_finite()).then(||x/mass)
}
#[derive(Clone,Copy,Default)]
struct ShopFootContact{mass:f32,x:f32,correction:f32}
impl ShopFootContact{
 fn add(&mut self,x:f32,correction:f32,mass:f32){
  if mass<=0.||!mass.is_finite()||!x.is_finite()||!correction.is_finite(){return;}
  self.mass+=mass;self.x+=x*mass;self.correction+=correction*mass;
 }
 fn mean(self)->Option<(f32,f32)>{
  (self.mass>0.).then(||(self.x/self.mass,self.correction/self.mass))
 }
}
fn shop_support_correction(feet:[ShopFootContact;2],com:Option<f32>)->f32{
 match (feet[0].mean(),feet[1].mean()){
  (None,None)=>0.,
  (Some((_,c)),None)|(None,Some((_,c)))=>c,
  (Some((x,a)),Some((y,b)))=>{
   // Project the source COM onto the support segment. No artificial
   // force toward its midpoint and no root correction from a lifted foot.
   let t=if (y-x).abs()>f32::EPSILON{
    com.filter(|v|v.is_finite()).map(|v|((v-x)/(y-x)).clamp(0.,1.))
     .unwrap_or(feet[1].mass/(feet[0].mass+feet[1].mass))
   }else{feet[1].mass/(feet[0].mass+feet[1].mass)};
   a+(b-a)*t
  }
 }
}
fn shop_foot_friction(current:Vec3,previous:Vec3,friction:f32)->f32{
 // The native contact is penetration-dependent, including the first
 // landing tick. A foot above the floor has no horizontal response.
 if !current.is_finite()||!previous.is_finite()||!friction.is_finite()||current.y>0.{return 0.;}
 crate::original_node_boundary::boundary(current,previous,true,-f32::MAX,f32::MAX,friction.max(0.)).x-current.x
}
// Same endpoint activity and XML order as the recovered standard
// battle solver (0x354ac04 / 0x31b563c). Edge and Muscle use the
// common length correction; MacroNode endpoints remain inactive.
// Keep the original animation: only the difference between the
// contact and reference passes contributes to the shop root response.
fn shop_contact_active(i:usize)->bool{
 let n=&crate::original_physical_solver::nodes()[i];
 crate::original_physical_solver::independent().contains(&i)&&!n.fixed&&n.mass>0.
}
fn shop_contact_post_solve(points:&mut [Vec3]){
 let source=shop_floor_source();
 let native=crate::original_physical_solver::nodes();
 if points.len()<source.nodes.len(){return;}
 // Original post-solver order: COM first, then weighted MacroNodes.
 let mut com=Vec3::ZERO;let mut total=0.;
 for &i in &source.nodes[source.com].children{
  let mass=native[i].mass;com+=points[i]*mass;total+=mass;
 }
 if total>0.&&total.is_finite()&&com.is_finite(){points[source.com]=com/total;}
 for (i,node) in source.nodes.iter().enumerate(){
  if node.kind!="MacroNode"{continue;}
  let mut value=Vec3::ZERO;
  for (&child,&weight) in node.children.iter().zip(&node.weights){value+=points[child]*weight;}
  if value.is_finite(){points[i]=value;}
 }
}
fn shop_contact_links(base:&mut [Vec3],contact:&mut [Vec3]){
 use crate::original_physical_solver as native;
 let nodes=native::nodes();
 if base.len()<nodes.len()||contact.len()<nodes.len(){return;}
 let active:Vec<_>=(0..nodes.len()).map(shop_contact_active).collect();
 for _ in 0..shop_floor_source().params.iterations{
  for link in crate::original_node_boundary::links(){
   let (a,b)=(link.a,link.b);
   if !active[a]&&!active[b]{continue;}
   let (ma,mb)=(nodes[a].mass,nodes[b].mass);
   if let (Some([pa,pb]),Some([qa,qb]))=(
    native::constrain(base[a],base[b],ma,mb,link.length,active[a],active[b]),
    native::constrain(contact[a],contact[b],ma,mb,link.length,active[a],active[b])
   ){
    base[a]=pa;base[b]=pb;contact[a]=qa;contact[b]=qb;
   }
  }
 }
 shop_contact_post_solve(base);
 shop_contact_post_solve(contact);
}
fn shop_contact_pose(name:&str,w:FrameWindow,frame:&Frame,t:f32,root:f32,origin:f32)->Option<Vec<Vec3>>{
 let n=crate::original_physical_solver::nodes().len();
 let rows=shop_depth().get(name)?;
 let i=w.first+t.floor() as usize;let j=(i+1).min(w.end-1);
 let a=rows.get(i)?;let b=rows.get(j)?;
 if frame.points.len()<n||a.len()<n||b.len()<n{return None;}
 let pose:Vec<_>=(0..n).map(|k|Vec3::new(frame.points[k][0]+root,frame.points[k][1]-origin,a[k]+(b[k]-a[k])*t.fract())).collect();
 pose.iter().all(|p|p.is_finite()).then_some(pose)
}
// Continuous nonpenetration correction. No grounded/airborne branch
// that changes the vertical origin or pulls a lifted body down.
fn shop_floor_lift(actor:&Actor,frame:&Frame,origin:f32,sole_offset:f32)->f32{
 let physical=shop_physical_support(frame).map(|y|shop_native_floor_lift(y-origin)).unwrap_or(0.);
 let visual=shop_body_low(actor,frame).map(|y|shop_native_floor_lift(y-origin-sole_offset)).unwrap_or(0.);
 physical.max(visual)
}
// Retain the actual previous resolved position. The native boundary
// derives the per-tick displacement (velocity * dt) from this history,
// rather than retroactively translating the previous frame by today's
// accumulated root correction.
#[derive(Clone,Copy)]
struct ShopFloorHistory{authored_root:f32,correction:Vec2}
impl ShopFloorHistory{
 fn world_root(self)->f32{self.authored_root+self.correction.x}
 fn point(self,p:[f32;2],origin:f32)->Vec3{
  Vec3::new(p[0]+self.world_root(),p[1]-origin+self.correction.y,0.)
 }
}
// Held weapon poses must stand on the same visible floor as idle.
// Use a short presentation-only approach over the final six 60 Hz
// ticks, without altering the source points or the earlier jump arc.
// This settling interval is a port-side choice, not a decoded curve.
fn shop_terminal_weight(seconds:f32,duration:f32,enabled:bool)->f32{
 if !enabled||!seconds.is_finite()||!duration.is_finite(){return 0.;}
 if duration<=0.||seconds>=duration{return 1.;}
 let span=duration.min(6./60.);
 let x=((seconds-(duration-span))/span).clamp(0.,1.);
 x*x*(3.-2.*x)
}
fn shop_terminal_lift(base:f32,mesh_min:f32,weight:f32)->f32{
 if weight>=1.{return mesh_min;}
 (base+(mesh_min-base)*weight).max(mesh_min)
}
fn shop_display_floor_lift(actor:&Actor,frame:&Frame,origin:f32,sole_offset:f32,base:f32,weight:f32)->f32{
 if weight<=0.{return base;}
 let Some(low)=shop_body_low(actor,frame)else{return base;};
 // Signed offset: unlike the collision-only lift, this may lower
 // a hovering final pose. No mesh vertex is edited.
 shop_terminal_lift(base,origin+sole_offset-low,weight)
}
fn shop_floor_track(actor:&Actor,name:&str,clip:&Clip,w:FrameWindow,roots:&[f32],origin:f32,sole_offset:f32,terminal_ground:bool)->Vec<Vec2>{
 // Precompute once at the original 60 Hz. The presentation only
 // interpolates this track; rendering frequency cannot change friction.
 let last=(w.end-w.first-1) as f32;
 let duration=last/clip.fps;
 let ticks=(duration*60.).ceil() as usize;
 let mut corrections=Vec::with_capacity(ticks+1);
 let mut previous=sample_window(clip,0.,w,false);
 let mut history=ShopFloorHistory{authored_root:0.,correction:Vec2::new(0.,shop_floor_lift(actor,&previous,origin,sole_offset))};
 corrections.push(Vec2::new(history.correction.x,shop_display_floor_lift(actor,&previous,origin,sole_offset,history.correction.y,shop_terminal_weight(0.,duration,terminal_ground))));
 let friction=shop_floor_source().params.friction;
 let feet:Vec<_>=shop_foot_nodes().collect();
 for tick in 1..=ticks{
  let seconds=(tick as f32/60.).min(last/clip.fps);
  let frame=sample_window(clip,seconds,w,false);
  let root=shop_root_delta(roots,w,seconds*clip.fps).unwrap_or(history.authored_root);
  let offset=history.correction.x;
  let mut support=[ShopFootContact::default();2];
  // The original Z channels are required for rigid length constraints.
  // Missing depth retains the existing 2D contact response, never Z=0
  // masquerading as a recovered 3D skeleton.
  let t=(seconds*clip.fps).min(last);
  let pt=(((tick-1) as f32/60.)*clip.fps).min(last);
  let constrained=shop_contact_pose(name,w,&frame,t,root+offset,origin)
   .zip(shop_contact_pose(name,w,&previous,pt,history.world_root(),origin))
   .and_then(|(mut base,mut prior)|{
    for p in &mut prior{p.y+=history.correction.y;}
    let mut contact=base.clone();
    let mut touching=false;
    for &(i,_) in &feet{
     if base[i].y<=0.{
      contact[i]=crate::original_node_boundary::boundary(base[i],prior[i],true,-f32::MAX,f32::MAX,friction.max(0.));
      touching=true;
     }
    }
    if !touching{return None;}
    shop_contact_links(&mut base,&mut contact);
    Some((base,contact))
   });
  for &(i,side) in &feet{
   let (Some(p),Some(q))=(frame.points.get(i),previous.points.get(i))else{continue;};
   let a=Vec3::new(p[0]+root+offset,p[1]-origin,0.);
   let b=history.point(*q,origin);
   if a.is_finite()&&b.is_finite()&&a.y<=0.{
    let raw=shop_foot_friction(a,b,friction);
    // Keep the response inside the native friction interval. Rigid
    // projection can redistribute it but cannot invent propulsion or
    // reverse the direction of the authored slide.
    let correction=constrained.as_ref().map(|(base,contact)|{
     (contact[i].x-base[i].x).clamp(raw.min(0.),raw.max(0.))
    }).filter(|v|v.is_finite()).unwrap_or(raw);
    support[side].add(a.x,correction,crate::original_physical_solver::nodes()[i].mass);
   }
  }
  let com=shop_com_x(&frame).map(|x|x+root+offset);
  let next=Vec2::new(offset+shop_support_correction(support,com),shop_floor_lift(actor,&frame,origin,sole_offset));
  history=ShopFloorHistory{authored_root:root,correction:next};
  // Keep the native contact history separate from the presentation
  // settling offset; a visual sole calibration is not a new collision.
  corrections.push(Vec2::new(next.x,shop_display_floor_lift(actor,&frame,origin,sole_offset,next.y,shop_terminal_weight(seconds,duration,terminal_ground))));
  previous=frame;
 }
 corrections
}
fn shop_floor_at(track:&[Vec2],seconds:f32,duration:f32)->Vec2{
 if track.is_empty()||!seconds.is_finite()||!duration.is_finite(){return Vec2::ZERO;}
 if seconds>=duration{return *track.last().unwrap();}
 let t=(seconds.max(0.)*60.).min((track.len()-1) as f32);
 let i=t.floor() as usize;let j=(i+1).min(track.len()-1);
 if i==j{return track[i];}
 // The final sample may be a fractional tick. Interpolate to its
 // actual source time, then retain that exact terminal correction.
 let end=(j as f32/60.).min(duration);
 let start=i as f32/60.;
 let a=if end>start{((seconds-start)/(end-start)).clamp(0.,1.)}else{1.};
 track[i]+(track[j]-track[i])*a
}
// An effect with a source birth/detach anchor is in scene space,
// not in the fighter's current moving transform. Reconstruct the
// projection at the event time from the same cached 60 Hz track.
// Pre-window events and a different clip have no recovered history;
// retain the existing fallback for those rather than inventing it.
fn shop_event_fit(c:&ShopSceneFloor,root:f32,roots:&[f32],w:FrameWindow,fps:f32,event:i32,fit:&Transform)->Option<Transform>{
 if c.first!=w.first||c.end!=w.end||event<0||!fps.is_finite()||fps<=0.||!root.is_finite()||!fit.scale.is_finite()||fit.scale.x<=0.||fit.scale.y<=0.{return None;}
 shop_event_fit_at(c,root,roots,w,fps,event as f32/fps,fit)
}
fn shop_event_fit_at(c:&ShopSceneFloor,root:f32,roots:&[f32],w:FrameWindow,fps:f32,seconds:f32,fit:&Transform)->Option<Transform>{
 if c.first!=w.first||c.end!=w.end||!seconds.is_finite()||seconds<0.||!fps.is_finite()||fps<=0.||!root.is_finite()||!fit.scale.is_finite()||fit.scale.x<=0.||fit.scale.y<=0.{return None;}
 let correction=shop_floor_at(&c.contact_track,seconds,c.duration);
 let x=shop_root_delta(roots,w,seconds*fps)?;
 let mut anchor=fit.clone();
 anchor.translation.x=root+(x+correction.x)*fit.scale.x;
 anchor.translation.y=SHOP_GROUND_TARGET_Y+(-c.origin-c.sole_offset+correction.y)*fit.scale.y;
 anchor.translation.is_finite().then_some(anchor)
}
fn shop_effect_scene_fit(c:&ShopSceneFloor,root:f32,name:&str,w:FrameWindow,fps:f32,event:i32,fit:&Transform)->Option<Transform>{
 if c.clip!=name{return None;}
 shop_event_fit(c,root,shop_source_roots().get(name)?,w,fps,event,fit)
}
fn shop_flex_scene_origin(fit:&Transform)->Option<Vec3>{
 if !fit.scale.is_finite()||fit.scale.x<=0.||fit.scale.y<=0.{return None;}
 let origin=Vec3::new(fit.translation.x/fit.scale.x,fit.translation.y/fit.scale.y,0.);
 origin.is_finite().then_some(origin)
}
// Child tracks are exported relative to the parent NPivot until flight.
// The exported flight tail retains the final start-stage origin, so
// freeze the projection at that sample instead of applying the moving
// fighter's later root/floor corrections a second time.
fn shop_child_anchor_time(child:&ShopChild,t:f32,fps:f32,detached:bool)->Option<f32>{
 let sample=match child.flight_start{
  Some(start) if t>=start as f32=>start.saturating_sub(1) as f32,
  _ if detached=>t,
  _=>return None,
 };
 let time=child.birth as f32/fps+sample/shop_child_fps(child,fps);
 (time.is_finite()&&time>=0.).then_some(time)
}
fn shop_child_scene_fit(spec:&ShopEntrySpec,child:&ShopChild,t:f32,fps:f32,fit:&Transform,visibility_fit:&Transform,scene:Option<(&ShopSceneFloor,f32,FrameWindow)>,detached:bool)->Transform{
 let Some(time)=shop_child_anchor_time(child,t,fps,detached)else{return fit.clone();};
 let resolved=scene.and_then(|(c,root,w)|{
  if c.clip!=spec.clip{return None;}
  shop_event_fit_at(c,root,shop_source_roots().get(&spec.clip)?,w,fps,time,fit)
 });
 // Missing source history uses the same fixed fitting projection
 // for geometry, visual effects and lifetime; never the moving parent.
 resolved.unwrap_or_else(||visibility_fit.clone())
}
fn shop_child_visible_frames_scene(spec:&ShopEntrySpec,child:&ShopChild,fps:f32,visibility_fit:&Transform,scene:Option<(&ShopSceneFloor,f32,FrameWindow)>)->usize{
 let Some(start)=child.flight_start else{return child.points.len();};
 let projection=shop_child_scene_fit(spec,child,start as f32,fps,visibility_fit,visibility_fit,scene,false);
 // Preserve the established right-edge exit policy and source sample
 // lifetime; only the projection changes. No invented collision target.
 shop_child_visible_frames(child,&projection)
}
fn shop_child_geometry_scene(spec:&ShopEntrySpec,elapsed:f32,fps:f32,visibility_fit:&Transform,fit:&Transform,scene:Option<(&ShopSceneFloor,f32,FrameWindow)>,verts:&mut Vec<[f32;3]>){
 for child in &spec.children{
  let t=shop_child_time(child,elapsed,fps);
  if t>=shop_child_visible_frames_scene(spec,child,fps,visibility_fit,scene) as f32{continue;}
  if let (Some(model),Some(frame))=(shop_child_models().get(&child.model),shop_child_frame(child,elapsed,fps)){
   let projection=shop_child_scene_fit(spec,child,t,fps,fit,visibility_fit,scene,false);
   let aligned=shop_pose_in_fit(&frame,&projection,fit);
   model.append(&aligned,verts);
  }
 }
}
fn shop_scene_floor_cache(actor:&Actor,name:&str,clip:&Clip,w:FrameWindow,terminal_ground:bool,cache:&mut Option<ShopSceneFloor>){
 if !w.valid(clip)||!clip.fps.is_finite()||clip.fps<=0.{*cache=None;return;}
 let last=(w.end-w.first-1) as f32;
 // A fixed source-space floor for the whole clip. Use the lower
 // endpoint contact as origin, and the corresponding sole mesh offset
 // once, rather than interpolating a moving floor through the clip.
 if cache.as_ref().is_none_or(|c|c.clip!=name||c.first!=w.first||c.end!=w.end||c.terminal_ground!=terminal_ground){
  let a=&clip.frames[w.first];let b=&clip.frames[w.end-1];
  *cache=shop_physical_support(a).zip(shop_physical_support(b)).and_then(|(ay,by)|{
   let (origin,pose)=if ay<=by{(ay,a)}else{(by,b)};
   let sole_offset=shop_body_low(actor,pose)?-origin;
   let roots=shop_source_roots().get(name).map(Vec::as_slice).unwrap_or(&[]);
   let contact_track=shop_floor_track(actor,name,clip,w,roots,origin,sole_offset,terminal_ground);
   Some(ShopSceneFloor{clip:name.to_owned(),first:w.first,end:w.end,origin,sole_offset,contact_track,duration:last/clip.fps,terminal_ground})
  });
 }
}
fn shop_scene_pose(actor:&Actor,frame:&Frame,fit:&mut Transform,name:&str,clip:&Clip,w:FrameWindow,seconds:f32,terminal_ground:bool,cache:&mut Option<ShopSceneFloor>){
 if !w.valid(clip)||!clip.fps.is_finite()||clip.fps<=0.||!fit.scale.is_finite()||fit.scale.y<=0.{return;}
 let last=(w.end-w.first-1) as f32;
 let t=(seconds.max(0.)*clip.fps).clamp(0.,last);
 if let Some(x)=shop_source_roots().get(name).and_then(|roots|shop_root_delta(roots,w,t)){
  fit.translation.x+=x*fit.scale.x;
 }
 shop_scene_floor_cache(actor,name,clip,w,terminal_ground,cache);
 if let Some(c)=cache.as_ref(){
  let plane=c.origin+c.sole_offset;
  let correction=shop_floor_at(&c.contact_track,seconds,c.duration);
  // Interpolation is presentation-only. The continuous guard prevents
  // a sampled mesh crossing the floor between two physics ticks.
  let weight=shop_terminal_weight(seconds,c.duration,c.terminal_ground);
  let base=shop_floor_lift(actor,frame,c.origin,c.sole_offset);
  let guarded=shop_display_floor_lift(actor,frame,c.origin,c.sole_offset,base,weight);
  // At the held endpoint use the actual terminal mesh height, not
  // an interpolated collision offset from an earlier pose.
  let lift=if weight>=1.{guarded}else{correction.y.max(guarded)};
  fit.translation.y=SHOP_GROUND_TARGET_Y+(-plane+lift)*fit.scale.y;
  fit.translation.x+=correction.x*fit.scale.x;
 }
}
// Idle uses the same scene floor, without applying root motion.
fn shop_ground_idle(actor:&Actor,frame:&mut Frame,fit:&Transform){
 if !equipment::body_visible(actor)||!fit.scale.y.is_finite()||fit.scale.y<=0.{return;}
 let mut body=Vec::new();
 equipment::body_model(actor).append(frame,&mut body);
 let low=body.iter().map(|p|p[1]).filter(|v|v.is_finite()).fold(f32::INFINITY,f32::min);
 if !low.is_finite(){return;}
 let dy=(SHOP_GROUND_TARGET_Y-fit.translation.y)/fit.scale.y-low;
 if !dy.is_finite(){return;}
 for p in &mut frame.points{p[1]+=dy;}
}
#[cfg(test)]mod shop_vertical_anchor_tests{
 use super::*;
 #[test]fn foot_friction_uses_native_penetration_without_air_lock(){
  let prev=Vec3::ZERO;
  assert_eq!(shop_foot_friction(Vec3::new(4.,2.,0.),prev,0.5),0.);
  assert_eq!(shop_foot_friction(Vec3::new(4.,0.,0.),prev,0.5),0.);
  assert_eq!(shop_foot_friction(Vec3::new(4.,-2.,0.),prev,0.5),-1.);
  assert_eq!(shop_foot_friction(Vec3::new(4.,-2.,0.),Vec3::Y,0.5),-1.);
  let track=[Vec2::ZERO,Vec2::new(-2.,4.),Vec2::new(-4.,2.)];
  assert_eq!(shop_floor_at(&track,1./120.,2./60.),Vec2::new(-1.,2.));
  assert_eq!(shop_floor_at(&track,10.,2./60.),track[2]);
  assert_eq!(shop_floor_at(&track,0.025,0.025),track[2]);
 }
 #[test]fn history_keeps_previous_resolved_position_and_lift(){
  let prior=ShopFloorHistory{authored_root:10.,correction:Vec2::new(-3.,2.)};
  let next=ShopFloorHistory{authored_root:14.,correction:Vec2::new(-4.,0.)};
  assert_eq!(prior.point([1.,-2.],0.),Vec3::new(8.,0.,0.));
  assert_eq!(next.point([1.,-2.],0.),Vec3::new(11.,-2.,0.));
  assert_eq!(shop_foot_friction(next.point([1.,-2.],0.),prior.point([1.,-2.],0.),0.5),-1.);
  // Previous root and height are not rewritten when next is produced.
  assert_eq!(prior.world_root(),7.);
 }
 #[test]fn rigid_contact_projection_does_not_change_authored_pose_without_contact(){
  let n=crate::original_physical_solver::nodes().len();
  let original:Vec<_>=(0..n).map(|i|Vec3::new(i as f32*3.,i as f32*2.+10.,i as f32)).collect();
  let mut base=original.clone();let mut contact=original.clone();
  shop_contact_links(&mut base,&mut contact);
  assert_eq!(base,contact);
  assert!(base.iter().all(|p|p.is_finite()));
  let links=crate::original_node_boundary::links();
  assert_eq!(links.iter().filter(|l|l.direct&&l.kind=="Edge").count(),101);
  assert_eq!(links.iter().filter(|l|l.direct&&l.kind=="Muscle").count(),70);
  assert_eq!(links.iter().filter(|l|!l.direct).count(),22);
  assert_eq!(links.iter().filter(|l|!shop_contact_active(l.a)&&!shop_contact_active(l.b)).count(),6);
  assert_eq!(shop_floor_source().params.iterations,2);
  let source=shop_floor_source();
  for (i,node) in source.nodes.iter().enumerate(){
   if node.kind=="MacroNode"{
    assert!(!shop_contact_active(i));
    let expected=node.children.iter().zip(&node.weights).fold(Vec3::ZERO,|p,(&j,&w)|p+base[j]*w);
    assert_eq!(base[i],expected);
   }
  }
 }
 #[test]fn support_load_follows_source_com_without_forcing_a_stance(){
  let mut feet=[ShopFootContact::default();2];
  feet[0].add(-10.,-4.,2.);
  assert_eq!(shop_support_correction(feet,Some(10.)),-4.);
  feet[1].add(10.,0.,3.);
  assert_eq!(shop_support_correction(feet,Some(-10.)),-4.);
  assert_eq!(shop_support_correction(feet,Some(0.)),-2.);
  assert_eq!(shop_support_correction(feet,Some(10.)),0.);
  assert_eq!(shop_support_correction([ShopFootContact::default();2],Some(0.)),0.);
  let nodes:Vec<_>=shop_foot_nodes().collect();
  assert!(nodes.iter().any(|&(_,side)|side==0));
  assert!(nodes.iter().any(|&(_,side)|side==1));
 }
 #[test]fn native_floor_lift_preserves_airborne_and_grounded_frames(){
  assert_eq!(shop_native_floor_lift(25.),0.);
  assert_eq!(shop_native_floor_lift(0.),0.);
  assert_eq!(shop_native_floor_lift(-3.),3.);
 }
 #[test]fn source_root_travel_preserves_direction_and_terminal_position(){
  let w=FrameWindow{first:1,end:4};
  let roots=[900.,100.,140.,80.,-500.];
  assert_eq!(shop_root_delta(&roots,w,0.),Some(0.));
  assert_eq!(shop_root_delta(&roots,w,0.5),Some(20.));
  assert_eq!(shop_root_delta(&roots,w,100.),Some(-20.));
 }
 #[test]fn projected_flight_exit_uses_the_release_origin(){
  let child=ShopChild{model:String::new(),birth:0,points:vec![vec![[0.,0.]],vec![[100.,0.]],vec![[200.,0.]],vec![[300.,0.]]],flight_start:Some(1),visuals:vec![],collision_only:false,sample_mid_frames:None,wind_flight:None};
  let w=FrameWindow{first:0,end:4};
  let c=ShopSceneFloor{clip:"test".into(),first:0,end:4,origin:0.,sole_offset:0.,
   contact_track:vec![Vec2::ZERO;4],duration:3./60.,terminal_ground:false};
  let base=Transform::default();
  let release=shop_event_fit_at(&c,100.,&[0.,0.,0.,0.],w,60.,0.,&base).unwrap();
  assert_eq!(shop_child_visible_frames(&child,&base),3);
  assert_eq!(shop_child_visible_frames(&child,&release),2);
  let visual=ShopChildVisual{sequence:String::new(),birth:0,stop:None,root:0,shift:[0.;2],scale:[1.;2],rate:1.,looped:true,follow:true,background:false};
  assert_eq!(shop_child_visual_interval(&visual,2,60.).unwrap().1,2./60.);
 }
 #[test]fn child_flight_projection_freezes_at_last_attached_sample(){
  let child=ShopChild{model:String::new(),birth:3,points:vec![],flight_start:Some(4),visuals:vec![],collision_only:false,sample_mid_frames:Some(1),wind_flight:None};
  assert!(shop_child_anchor_time(&child,2.,30.,false).is_none());
  assert_eq!(shop_child_anchor_time(&child,4.,30.,false),shop_child_anchor_time(&child,20.,30.,false));
  assert!((shop_child_anchor_time(&child,4.,30.,false).unwrap()-0.15).abs()<0.00001);
  assert!((shop_child_anchor_time(&child,2.,30.,true).unwrap()-(3./30.+2./60.)).abs()<0.00001);
  let fit=Transform::from_xyz(40.,-20.,0.).with_scale(Vec3::splat(2.));
  assert_eq!(shop_flex_scene_origin(&fit),Some(Vec3::new(20.,-10.,0.)));
 }
 #[test]fn terminal_grounding_is_signed_continuous_and_preserves_earlier_airborne_motion(){
  assert_eq!(shop_terminal_weight(0.5,1.,true),0.);
  assert_eq!(shop_terminal_weight(1.,1.,false),0.);
  assert_eq!(shop_terminal_weight(1.,1.,true),1.);
  assert_eq!(shop_terminal_weight(0.,0.,true),1.);
  for hz in [30.,60.,120.]{
   let mut previous=0.;
   for i in 0..=hz as usize{
    let weight=shop_terminal_weight(i as f32/hz,1.,true);
    assert!(weight>=previous&&weight<=1.);
    previous=weight;
   }
   assert_eq!(previous,1.);
  }
  assert_eq!(shop_terminal_lift(0.,-8.,0.),0.);
  assert_eq!(shop_terminal_lift(0.,-8.,0.5),-4.);
  assert_eq!(shop_terminal_lift(0.,-8.,1.),-8.);
  assert_eq!(shop_terminal_lift(3.,1.,1.),1.);
  assert_eq!(shop_terminal_lift(4.,4.,0.5),4.);
 }
 #[test]fn detached_effect_uses_event_projection_not_current_fighter_translation(){
  let w=FrameWindow{first:0,end:3};
  let c=ShopSceneFloor{clip:"test".into(),first:0,end:3,origin:10.,sole_offset:-2.,
   contact_track:vec![Vec2::ZERO,Vec2::new(-2.,3.),Vec2::new(-4.,0.)],duration:2./60.,terminal_ground:false};
  let roots=[100.,120.,160.];
  let current=Transform::from_xyz(90.,-200.,0.).with_scale(Vec3::splat(2.));
  let a=shop_event_fit(&c,5.,&roots,w,60.,1,&current).unwrap();
  assert_eq!(a.translation.x,41.);
  assert_eq!(a.translation.y,SHOP_GROUND_TARGET_Y-10.);
  let moved=Transform::from_xyz(190.,-100.,0.).with_scale(Vec3::splat(2.));
  assert_eq!(shop_event_fit(&c,5.,&roots,w,60.,1,&moved).unwrap().translation,a.translation);
  assert!(shop_event_fit(&c,5.,&roots,w,60.,-1,&current).is_none());
 }
 #[test]fn replay_anchors_to_displayed_pivot_even_during_a_blend(){
  let mut frame=Frame{page:0,rect:[0.;4],offset:[0.;2],size:[0.;2],points:vec![[0.,0.];75]};
  frame.points[18]=[4.,2.];
  let old=Transform::from_xyz(30.,-50.,0.).with_scale(Vec3::splat(2.));
  let new=Transform::from_xyz(80.,-70.,0.).with_scale(Vec3::splat(2.));
  let aligned=shop_pose_in_fit(&frame,&old,&new);
  assert_eq!(shop_display_root_x(&frame,&old),Some(38.));
  assert_eq!(shop_display_root_x(&aligned,&new),Some(38.));
  let mut target=Frame{points:vec![[0.,0.];75],..frame.clone()};
  blend_shop_pose(&aligned,&mut target,0.);
  assert_eq!(shop_display_root_x(&target,&new),Some(38.));
 }
 #[test]fn fitting_change_preserves_displayed_pose(){
  let frame=Frame{page:0,rect:[0.;4],offset:[0.;2],size:[0.;2],points:vec![[2.,4.],[-5.,-12.]]};
  let old=Transform::from_xyz(0.,-50.,0.).with_scale(Vec3::splat(2.));
  let new=Transform::from_xyz(0.,-70.,0.).with_scale(Vec3::splat(2.));
  let aligned=shop_pose_in_fit(&frame,&old,&new);
  for (a,b) in frame.points.iter().zip(aligned.points.iter()){
   let a=old.transform_point(Vec3::new(a[0],a[1],0.));
   let b=new.transform_point(Vec3::new(b[0],b[1],0.));
   assert!((a-b).length()<0.0001);
  }
 }
}
''')

# Keep the persistent scenery and its original textures; do not touch Forge,
# Home, or the battle scene. The floor is one continuous source-color strip,
# aligned to the screenshot baseline, rather than multiple tiled quads.
edit("src/original_dojo.rs",[],r'''
pub(crate) const SHOP_FLOOR_Y:f32=380./450.;
pub(crate) const SHOP_CANVAS_HEIGHT:f32=360.;
pub(crate) const SHOP_CANVAS_WIDTH:f32=2730.*SHOP_CANVAS_HEIGHT/1536.;
pub(crate) const SHOP_TARGET_SIZE:f32=512.;
pub(crate) const SHOP_GROUND_TARGET_Y:f32=-248.;
pub(crate) fn shop_preview_bottom_percent(height:f32)->f32{
 SHOP_FLOOR_Y*100.+height*(0.5+SHOP_GROUND_TARGET_Y/SHOP_TARGET_SIZE)
}
pub(crate) fn shop_floor_center_offset()->f32{
 (SHOP_FLOOR_Y-0.5)*SHOP_CANVAS_HEIGHT
}
fn shop_dimmed_data()->&'static Dojo{
 static D:OnceLock<Dojo>=OnceLock::new();
 D.get_or_init(||serde_json::from_str(include_str!("../assets/data/shop_reference_dimmed.json")).expect("dimmed original shop manifest"))
}
pub(crate) fn shop_reference_floor_color()->Color{
 Color::srgb(40./255.,20./255.,11./255.)
}
pub(crate) fn shop_reference_preview_tint()->Color{
 Color::srgb(0.76,0.76,0.76)
}
pub(crate) fn shop_background_fixed(c:&mut Commands,root:Entity,server:&AssetServer){
 scene(c,root,server,shop_dimmed_data(),None);
 // A single continuous floor extends to the bottom of the real
 // viewport, including the area outside the centered UI reference band.
 let floor=c.spawn((Node{position_type:PositionType::Absolute,
  top:Val::Percent(50.),margin:UiRect::top(Val::Px(shop_floor_center_offset())),
  left:Val::Px(0.),right:Val::Px(0.),bottom:Val::Px(0.),..default()},
  ZIndex(1),BackgroundColor(shop_reference_floor_color()),FocusPolicy::Pass)).id();
 attach(c,root,floor);
}
#[cfg(test)]mod shop_lighting_reference_tests{
 use super::*;
 #[test]fn floor_and_fighter_share_one_projection_at_all_viewport_sizes(){
  for viewport_height in [300.,360.,450.,720.,1080.]{
   let top=(viewport_height-SHOP_CANVAS_HEIGHT)*0.5;
   let floor=viewport_height*0.5+shop_floor_center_offset();
   for h in [72.,100.]{
    let bottom=top+shop_preview_bottom_percent(h)*SHOP_CANVAS_HEIGHT/100.;
    let foot=bottom-h*SHOP_CANVAS_HEIGHT/100.*(0.5+SHOP_GROUND_TARGET_Y/SHOP_TARGET_SIZE);
    assert!((foot-floor).abs()<0.001);
   }
  }
 }
 #[test]fn every_shop_layer_is_dimmed_without_alpha_changes(){
  let source=shop_data();
  let dim=shop_dimmed_data();
  assert_eq!(source.layers.len(),dim.layers.len());
  for (a,b) in source.layers.iter().zip(&dim.layers){
   for i in 0..3{assert!((b.tint[i]-a.tint[i]*0.76).abs()<0.00001);}
   assert_eq!(a.tint[3],b.tint[3]);
  }
  for i in 0..3{assert!((dim.color[i]-source.color[i]*0.76).abs()<0.00001);}
 }
}
''')
edit("src/menu.rs",[
    ('crate::original_dojo::shop_background(&mut cmd,background,&server);','crate::original_dojo::shop_background_fixed(&mut cmd,background,&server);'),
])
print("RF_SHOP_REFERENCE_FRAMING",json.dumps({"reference":[2048,921],"floor_y":380/450,"floor_rgb":[40,20,11],"scene_rgb_multiplier":SHOP_SCENE_LIGHT,"preview_rgb_multiplier":SHOP_SCENE_LIGHT,"floor_stack":"above scenery canvas, below shop UI","icon_max_logical_px":[164,76],"texture_dimensions":len(dimensions),"alpha_rects":len(visible_rects),"root":"source NPivot X travel, fixed clip floor, original Collisible independent nodes, native vertical boundary and penetration-dependent foot friction at 60 Hz, mass-weighted foot contacts and source COM support projection, 3D differential contact response using all 193 ordered source links, inactive macro endpoints and COM/macro post-pass, landing contact, previous resolved root and vertical lift history, interpolated 60 Hz contact track, continuous nonpenetration, signed terminal sole alignment over six physics ticks for held weapons, authored airborne motion before terminal settling, screen-space transition continuity, replay/idle NPivot handoff retained across fitting changes, event-time projection for detached effects, blended floor guard, terminal entry blend completion, no shop ShakeScreen","limitations":"reference-derived layout, device verification pending; no claim of decoded original floor mesh or recovered shop-specific muscle activation; contact-only standard rig adapter"}))


# Keep shop texture handles alive across the dirty MenuRoot rebuild.
# The scroll retains its original row count, selection and hit areas,
# but only the first screen and nearby rows request image decoding.
edit("src/menu_equipment.rs",[
    (
        'for &(i,it) in &list{let _chosen=selected==Some(i);',
        'for (shop_row,&(i,it)) in list.iter().enumerate(){let _chosen=selected==Some(i);'
    ),
    (
        'if let Some(path)=menu::item_icon(it){let mut image=ImageNode::new(server.load(path.clone()));let icon_node=if s.screen==Screen::Shop{shop_reference_icon_node(&path,&mut image)}else{shop_original_icon_node()};let icon=c.spawn((image,icon_node,bevy::ui::FocusPolicy::Pass)).id();attach(c,img_root,icon);if locked{c.entity(icon).insert(crate::original_ui_material::LockedItemGrayscale);}}',
        'if let Some(path)=menu::item_icon(it){let deferred=s.screen==Screen::Shop&&shop_row>=SHOP_EAGER_ROWS;let mut image=if deferred{ImageNode{color:Color::NONE,..default()}}else{ImageNode::new(server.load(path.clone()))};let icon_node=if s.screen==Screen::Shop{shop_reference_icon_node(&path,&mut image)}else{shop_original_icon_node()};let icon=c.spawn((image,icon_node,bevy::ui::FocusPolicy::Pass)).id();attach(c,img_root,icon);if deferred{c.entity(icon).insert(ShopDeferredIcon{path,row:e,locked});}else if locked{c.entity(icon).insert(crate::original_ui_material::LockedItemGrayscale);}}'
    ),
],r'''
const SHOP_EAGER_ROWS:usize=8;
const SHOP_WARM_BYTES:u64=32*1024*1024;
const SHOP_RECENT_BYTES:u64=16*1024*1024;
const SHOP_LOADS_PER_FRAME:usize=4;
#[derive(Resource,Default)]
pub(crate) struct ShopTextureCache{
 initialized:bool,
 queue:std::collections::VecDeque<String>,
 warm:std::collections::BTreeMap<String,Handle<Image>>,
 recent:std::collections::VecDeque<(String,Handle<Image>,u64)>,
 recent_bytes:u64,
}
fn shop_texture_dimensions()->&'static std::collections::BTreeMap<String,[u32;2]>{
 static D:std::sync::OnceLock<std::collections::BTreeMap<String,[u32;2]>>=std::sync::OnceLock::new();
 D.get_or_init(||serde_json::from_str(include_str!("../assets/data/shop_icon_dimensions.json")).expect("original item texture dimensions"))
}
fn shop_texture_bytes(path:&str)->u64{
 shop_texture_dimensions().get(path).map(|[w,h]|u64::from(*w)*u64::from(*h)*4).unwrap_or(1024*1024)
}
fn shop_common_art(path:&str)->bool{
 let Some(name)=path.strip_prefix("original_ui/")else{return false;};
 ["CommonButtons.BtnWhite","CommonButtons.BtnGreen","CommonButtons.BtnDark","CommonButtons.BtnGold","ShopButtons1.","ShopButtons2.","ShopPieces.","CommonScrolls.","TopPanel.","MiscSprites.notification_circle","MiscSprites.star","MiscSprites.wear","MiscSprites.jackdaw_green"].iter().any(|prefix|name.starts_with(*prefix))
}
impl ShopTextureCache{
 pub(crate) fn warm_step(&mut self,server:&AssetServer,content:&Content,p:&Profile){
  if !self.initialized{
   self.initialized=true;
   // Critical button textures first; retain the exact paths used by draw.
   let mut paths=vec!["original_ui/CommonButtons.BtnWhite.png".to_owned(),"original_ui/CommonButtons.BtnGreen.png".to_owned()];
   paths.extend(shop_texture_dimensions().keys().filter(|path|shop_common_art(path)).cloned());
   // First rows of every category, plus the equipped item and its neighbors.
   // Round-robin categories so a cold entry does not favor weapons only.
   let mut groups=Vec::new();
   for kind in ["Weapon","Armor","Helm","Ranged","Magic","Other"]{
    let items:Vec<_>=content.items.iter().filter(|it|val(&it.attrs,"ShopHide")==0&&(it.kind==kind||(kind=="Other"&&!["Weapon","Armor","Helm","Ranged","Magic"].contains(&it.kind.as_str())))).collect();
    let mut group:Vec<String>=items.iter().take(SHOP_EAGER_ROWS).filter_map(|it|menu::item_icon(it)).collect();
    if let Some(pos)=items.iter().position(|it|p.equipped.get(&it.kind)==Some(&it.id)){
     group.extend(items.iter().skip(pos.saturating_sub(2)).take(5).filter_map(|it|menu::item_icon(it)));
    }
    groups.push(group);
   }
   for i in 0..SHOP_EAGER_ROWS+5{
    for group in &groups{if let Some(path)=group.get(i){paths.push(path.clone());}}
   }
   let mut seen=std::collections::BTreeSet::new();
   let mut bytes=0u64;
   for path in paths{
    if !shop_texture_dimensions().contains_key(&path)||!seen.insert(path.clone()){continue;}
    let cost=shop_texture_bytes(&path);
    if bytes.saturating_add(cost)>SHOP_WARM_BYTES{continue;}
    bytes+=cost;
    self.queue.push_back(path);
   }
  }
  for _ in 0..SHOP_LOADS_PER_FRAME{
   let Some(path)=self.queue.pop_front()else{break;};
   let handle=server.load(path.clone());
   self.warm.insert(path,handle);
  }
 }
 fn visible_handle(&mut self,server:&AssetServer,path:&str)->Handle<Image>{
  if let Some(handle)=self.warm.get(path){return handle.clone();}
  if let Some(i)=self.recent.iter().position(|(key,_,_)|key==path){
   let entry=self.recent.remove(i).unwrap();
   let handle=entry.1.clone();
   self.recent.push_back(entry);
   return handle;
  }
  let handle=server.load(path.to_owned());
  let cost=shop_texture_bytes(path);
  if cost<=SHOP_RECENT_BYTES{
   while self.recent_bytes.saturating_add(cost)>SHOP_RECENT_BYTES{
    let Some((_,_,old))=self.recent.pop_front()else{break;};
    self.recent_bytes=self.recent_bytes.saturating_sub(old);
   }
   self.recent_bytes+=cost;
   self.recent.push_back((path.to_owned(),handle.clone(),cost));
  }
  handle
 }
}
#[derive(Component)]
pub(crate) struct ShopDeferredIcon{path:String,row:Entity,locked:bool}
fn shop_row_distance(size:Vec2,center:Vec2,clip:bevy::math::Rect)->Option<f32>{
 if size.x<=0.||size.y<=0.||clip.width()<=0.||clip.height()<=0.{return None;}
 let half=size*0.5;
 if center.x+half.x<clip.min.x||center.x-half.x>clip.max.x{return None;}
 let distance=(clip.min.y-(center.y+half.y)).max(center.y-half.y-clip.max.y).max(0.);
 (distance<=size.y*2.).then_some(distance)
}
pub(crate) fn shop_load_nearby_icons(
 mut commands:Commands,server:Res<AssetServer>,mut cache:ResMut<ShopTextureCache>,
 mut icons:Query<(Entity,&ShopDeferredIcon,&mut ImageNode)>,
 rows:Query<(&ComputedNode,&GlobalTransform,&bevy::ui::CalculatedClip)>,
){
 let mut ready=Vec::new();
 for (entity,pending,_) in &icons{
  let Ok((node,transform,clip))=rows.get(pending.row)else{continue;};
  if let Some(distance)=shop_row_distance(node.size(),transform.translation().truncate(),clip.clip){ready.push((distance,entity));}
 }
 // Visible rows precede the two-row prefetch margin; bound decoding work.
 ready.sort_by(|a,b|a.0.total_cmp(&b.0));
 for (_,entity) in ready.into_iter().take(SHOP_LOADS_PER_FRAME){
  let Ok((_,pending,mut image))=icons.get_mut(entity)else{continue;};
  image.image=cache.visible_handle(&server,&pending.path);
  image.color=Color::WHITE;
  let mut e=commands.entity(entity);
  e.remove::<ShopDeferredIcon>();
  if pending.locked{e.insert(crate::original_ui_material::LockedItemGrayscale);}
 }
}
#[cfg(test)]mod shop_tab_texture_tests{
 use super::*;
 #[test]fn shop_prefetch_only_visible_and_nearby_rows(){
  let clip=bevy::math::Rect::new(0.,0.,100.,200.);
  let size=Vec2::new(100.,50.);
  assert_eq!(shop_row_distance(size,Vec2::new(50.,100.),clip),Some(0.));
  assert_eq!(shop_row_distance(size,Vec2::new(50.,250.),clip),Some(25.));
  assert_eq!(shop_row_distance(size,Vec2::new(50.,400.),clip),None);
  assert_eq!(shop_row_distance(Vec2::ZERO,Vec2::ZERO,clip),None);
 }
 #[test]fn original_action_textures_are_warmed(){
  assert!(shop_common_art("original_ui/CommonButtons.BtnWhite.png"));
  assert!(shop_common_art("original_ui/CommonButtons.BtnGreen.png"));
  assert!(!shop_common_art("fight/dojo_bg.png"));
 }
}
''')
edit("src/menu.rs",[
    (
        'shop_backgrounds:Query<Entity,With<PersistentShopBackground>>,server:Res<AssetServer>',
        'shop_backgrounds:Query<Entity,With<PersistentShopBackground>>,mut shop_textures:ResMut<crate::menu_equipment::ShopTextureCache>,server:Res<AssetServer>'
    ),
    (
        'if !s.dirty{return}s.dirty=false;for e in &old{cmd.entity(e).despawn();}',
        'if matches!(s.screen,Screen::Home|Screen::Shop){shop_textures.warm_step(&server,&c,&p);}\n if !s.dirty{return}s.dirty=false;for e in &old{cmd.entity(e).despawn();}'
    ),
    (
        'Act::SetFilter(i)=>{s.filter=i;s.page=0;s.selected=usize::MAX;s.dirty=true;}',
        'Act::SetFilter(i)=>{if s.screen!=Screen::Shop||s.filter!=i{s.filter=i;s.page=0;s.selected=usize::MAX;s.dirty=true;}}'
    ),
])
edit("src/lib.rs",[
    (
        '.init_resource::<equipment_scroll::Scroll>()',
        '.init_resource::<equipment_scroll::Scroll>()\n        .init_resource::<menu_equipment::ShopTextureCache>()\n        .add_systems(Update,menu_equipment::shop_load_nearby_icons.after(equipment_scroll::sync).before(menu_preview::render))'
    ),
])
print("RF_SHOP_TAB_TEXTURE_CACHE",json.dumps({"eager_rows":8,"prefetch_rows":2,"loads_per_frame":4,"warm_budget_mib":32,"recent_budget_mib":16,"same_tab_rebuild":False,"original_textures":True,"limitations":"UI row entities remain retained by existing scroll; Android timing and GPU residency not yet measured"}))


# Keep the original bottom bar outside the disposable MenuRoot. Extract
# the existing category layout rather than reconstructing its positions,
# textures or actions. Only the active icon handle changes on a tab pick.
p=R/"src/menu_equipment.rs"
src=p.read_text(encoding="utf-8")
marker="// Source ShopBottomPanel height and SimpleScroll width; five offline equipment tabs."
assert src.count(marker)==1
start=src.index(marker)
end=src.index("\n}",start)
block=src[start:end]
assert "let tabs=" in block and "attach(c,tabs,e);" in block,block
assert block.count("attach(c,tabs,e);")==1
block=block.replace("attach(c,tabs,e);","attach(c,tabs,e);if s.screen==Screen::Shop{c.entity(e).insert(ShopTabIcon::default());}",1)
src=src[:start]+"""// Shop tabs live in their own persistent root; other screens retain the
 // same original category layout inside their regular root.
 if s.screen!=Screen::Shop{equipment_category_tabs(c,root,server,s);}
"""+src[end:]
src+="\nfn equipment_category_tabs(c:&mut Commands,root:Entity,server:&AssetServer,s:&Session){\n let [_,cat_h]=dimensions(\"category_bar\");\n let is_forge=s.screen==Screen::Forge;\n "+block+"\n}\n"
p.write_text(src,encoding="utf-8")
edit("src/menu_equipment.rs",[],r'''
#[derive(Component)]
pub(crate) struct PersistentShopTabs;
#[derive(Component,Default)]
pub(crate) struct ShopTabIcon{
 variants:Option<(Handle<Image>,Handle<Image>)>,
}
pub(crate) fn spawn_persistent_shop_tabs(c:&mut Commands,server:&AssetServer,s:&Session){
 // Mirror the original centered 2730:1536, 360-logical-pixel canvas.
 // No background or hit-catching overlay is added to the viewport.
 let root=c.spawn((PersistentShopTabs,Node{position_type:PositionType::Absolute,width:Val::Percent(100.),height:Val::Percent(100.),justify_content:JustifyContent::Center,align_items:AlignItems::Center,overflow:Overflow::clip(),..default()},GlobalZIndex(21),bevy::ui::FocusPolicy::Pass)).id();
 let band=c.spawn((Node{width:Val::Percent(100.),height:Val::Px(360.),flex_shrink:0.,justify_content:JustifyContent::Center,align_items:AlignItems::Center,..default()},bevy::ui::FocusPolicy::Pass)).id();
 attach(c,root,band);
 let canvas=c.spawn((Node{width:Val::Px(2730.*360./1536.),height:Val::Px(360.),flex_shrink:0.,..default()},bevy::ui::FocusPolicy::Pass)).id();
 attach(c,band,canvas);
 equipment_category_tabs(c,canvas,server,s);
}
fn shop_tab_variants(path:&str)->Option<(String,String)>{
 if !path.starts_with("original_ui/ShopButtons1.")&&!path.starts_with("original_ui/ShopButtons2."){return None;}
 let stem=path.strip_suffix(".png")?;
 let stem=stem.strip_suffix("_active").unwrap_or(stem);
 let normal=format!("{stem}.png");
 let active=format!("{stem}_active.png");
 let dims=shop_texture_dimensions();
 (dims.contains_key(&normal)&&dims.contains_key(&active)).then_some((normal,active))
}
pub(crate) fn sync_persistent_shop_tabs(
 server:&AssetServer,s:&Session,
 tabs:&mut Query<(&Act,&mut ImageNode,&mut ShopTabIcon)>,
){
 for (act,mut image,mut icon) in tabs.iter_mut(){
  let Act::SetFilter(index)=act else{continue;};
  if icon.variants.is_none(){
   let Some(path)=server.get_path(image.image.id())else{continue;};
   let Some(path)=path.path().to_str()else{continue;};
   let Some((normal,active))=shop_tab_variants(path)else{continue;};
   icon.variants=Some((server.load(normal),server.load(active)));
  }
  if let Some((normal,active))=&icon.variants{
   let wanted=if s.filter%7==*index{active}else{normal};
   if image.image!=*wanted{image.image=wanted.clone();}
  }
 }
}
#[cfg(test)]mod shop_persistent_tabs_tests{
 use super::*;
 #[test]fn source_tab_pairs_resolve_to_same_two_original_images(){
  let dims=shop_texture_dimensions();
  let pairs:Vec<_>=dims.keys().filter(|p|p.starts_with("original_ui/ShopButtons1.")||p.starts_with("original_ui/ShopButtons2.")).filter_map(|p|shop_tab_variants(p)).collect();
  assert!(pairs.len()>=10,"five source tab pairs required");
  for (normal,active) in pairs{
   assert_eq!(shop_tab_variants(&normal),shop_tab_variants(&active));
  }
 }
}
''')
edit("src/menu.rs",[
    (
        'mut shop_textures:ResMut<crate::menu_equipment::ShopTextureCache>,server:Res<AssetServer>',
        'mut shop_textures:ResMut<crate::menu_equipment::ShopTextureCache>,shop_tab_roots:Query<Entity,With<crate::menu_equipment::PersistentShopTabs>>,mut shop_tab_icons:Query<(&Act,&mut ImageNode,&mut crate::menu_equipment::ShopTabIcon)>,server:Res<AssetServer>'
    ),
    (
        'if matches!(s.screen,Screen::Home|Screen::Shop){shop_textures.warm_step(&server,&c,&p);}',
        '''if matches!(s.screen,Screen::Home|Screen::Shop){shop_textures.warm_step(&server,&c,&p);}
 if s.screen==Screen::Shop{
  if shop_tab_roots.is_empty(){crate::menu_equipment::spawn_persistent_shop_tabs(&mut cmd,&server,&s);}
  else{crate::menu_equipment::sync_persistent_shop_tabs(&server,&s,&mut shop_tab_icons);}
 }else{for e in &shop_tab_roots{cmd.entity(e).despawn();}}'''
    ),
])
print("RF_SHOP_PERSISTENT_TABS",json.dumps({"lifecycle":"independent root, create once on shop entry, remove on exit","layout":"existing original category block, same centered canvas","selection":"update image handle only","payment":"existing display-only sprite","device_verified":False}))


# Keep the fighter presentation inside the same persistent scene root
# as the backdrop and floor. Item/tab rebuilds only replace foreground UI.
edit("src/menu_equipment.rs",[
    ('shop_battle_size_preview(c,root,pv,left+pw*0.5);','// The persistent shop scene owns the fighter viewport.'),
],r'''
pub(crate) fn sync_shop_scene_view(
 mut c:Commands,pv:Res<Preview>,
 scenes:Query<Entity,Added<crate::menu::PersistentShopBackground>>,
){
 for scene in &scenes{
  let band=c.spawn((Node{position_type:PositionType::Absolute,
   top:Val::Percent(50.),margin:UiRect::top(Val::Px(-crate::original_dojo::SHOP_CANVAS_HEIGHT*0.5)),
   width:Val::Percent(100.),height:Val::Px(crate::original_dojo::SHOP_CANVAS_HEIGHT),
   justify_content:JustifyContent::Center,align_items:AlignItems::Center,..default()},
   ZIndex(2),bevy::ui::FocusPolicy::Pass)).id();
  attach(&mut c,scene,band);
  let canvas=c.spawn((Node{width:Val::Px(crate::original_dojo::SHOP_CANVAS_WIDTH),
   height:Val::Px(crate::original_dojo::SHOP_CANVAS_HEIGHT),flex_shrink:0.,..default()},
   bevy::ui::FocusPolicy::Pass)).id();
  attach(&mut c,band,canvas);
  let left=7.;
  let pw=shop_items_source_rect().0-left-1.;
  shop_battle_size_preview(&mut c,canvas,&pv,left+pw*0.5);
 }
}
''')
edit("src/lib.rs",[
    ('.add_systems(Update,menu_equipment::shop_load_nearby_icons.after(equipment_scroll::sync).before(menu_preview::render))',
     '.add_systems(Update,menu_equipment::shop_load_nearby_icons.after(equipment_scroll::sync).before(menu_preview::render))\n        .add_systems(Update,menu_equipment::sync_shop_scene_view.before(menu_preview::render))'),
])
print("RF_SHOP_SCENE_PROJECTION",json.dumps({"scene":"persistent original backdrop, one floor and fighter viewport under common root","projection":"shared 360 logical pixel band, 512 target, single floor coordinate","camera":"existing offscreen camera retained","device_verified":False}))
