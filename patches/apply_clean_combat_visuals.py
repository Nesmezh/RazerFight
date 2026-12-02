#!/usr/bin/env python3
"""Disable generic hit decoration and untextured weapon ribbons, not combat or magic."""
import json,os
from pathlib import Path
R=Path(os.environ.get("PROJECT_DIR",".")).resolve()
p=R/"src/vfx.rs";s=p.read_text(encoding="utf-8")
def replace(old,new):
 global s
 assert s.count(old)==1,(old[:120],s.count(old))
 s=s.replace(old,new,1)
a=s.index(" pub fn impact(");b=s.index(" pub fn expire(",a)
assert 'event("block")' in s[a:b] and 'event("hit")' in s[a:b]
s=s[:a]+''' // No generic hit, block, critical or ranged-contact decoration.
 // Only an authored magic end phase is allowed, and never on a block.
 pub fn impact(&mut self,now:u64,point:Vec2,blocked:bool,_critical:bool,sub:Option<&str>,_ranged:bool,direction:f32){
  if blocked{return;}
  if let Some(sub)=sub{if let Some(key)=phase(sub,"end"){self.push_profile(key,point,Vec2::ZERO,now,120.,direction,false,magic_visual_profile(sub,"end",key));}}
 }
'''+s[b:]
a=s.index(" pub fn track_tip(");b=s.index(" pub fn observe(",a)
assert "t.push(Trail" in s[a:b]
s=s[:a]+''' // The old ribbon was an untextured, rotated solid-color rectangle.
 // Retain the call boundary; do not generate or retain any ribbon segments.
 pub fn track_tip(&mut self,i:usize,_now:u64,_tip:Option<Vec2>){self.last_tip[i]=None;self.trails[i].clear();}
'''+s[b:]
a=s.index(" // Local, short-lived ribbon");b=s.index(" for b in &f.vfx.bursts",a)
assert "Sprite{color:" in s[a:b] and "custom_size:Some" in s[a:b]
s=s[:a]+s[b:]
replace('for key in ["hit","block","critical","ranged"]{if let Some(seq)=event(key){cache.keep_layers(server,seq);}}','')
replace('server:Res<AssetServer>,lib:Option<Res<Library>>,rig:Res<crate::cinematic::Rig>','server:Res<AssetServer>,images:Res<Assets<Image>>,lib:Option<Res<Library>>,rig:Res<crate::cinematic::Rig>')
replace(' let mut draws=out.into_iter();for (mut sprite,mut transform,mut visible) in &mut pool',' // Never show an untextured or unresolved placeholder quad. Skip until the exact image is loaded.\n out.retain(|d|images.get(&d.sprite.image).is_some_and(|im|{let size=im.size();size.x>0&&size.y>0&&d.sprite.rect.is_none_or(|r|r.min.is_finite()&&r.max.is_finite()&&r.min.x>=0.&&r.min.y>=0.&&r.max.x<=size.x as f32&&r.max.y<=size.y as f32&&r.size().min_element()>0.)}));\n let mut draws=out.into_iter();for (mut sprite,mut transform,mut visible) in &mut pool')
# Keep the existing capacity/expiry test, adapting only its ribbon expectation.
replace('assert_eq!(s.trails[0].len(),1);s.track_tip(0,3,None);s.track_tip(0,4,Some(Vec2::X*50.));assert_eq!(s.trails[0].len(),1);','assert!(s.trails[0].is_empty());s.track_tip(0,3,None);s.track_tip(0,4,Some(Vec2::X*50.));assert!(s.trails[0].is_empty());')
replace('#[cfg(test)]mod tests{use super::*;','''#[cfg(test)]mod tests{use super::*;
 #[test]fn ordinary_contact_never_creates_visual_bursts(){
  let mut s=State::default();
  for blocked in [false,true]{for critical in [false,true]{for ranged in [false,true]{s.impact(0,Vec2::ZERO,blocked,critical,None,ranged,1.);}}}
  assert!(s.bursts.is_empty());
  s.impact(0,Vec2::ZERO,true,false,Some("IceBall"),false,1.);assert!(s.bursts.is_empty());
  s.impact(0,Vec2::ZERO,false,false,Some("not_an_authored_magic"),false,1.);assert!(s.bursts.is_empty());
  s.impact(0,Vec2::ZERO,false,false,Some("IceBall"),false,1.);assert_eq!(s.bursts.len(),1);assert_eq!(s.bursts[0].key,phase("IceBall","end").unwrap());
 }
''')
p.write_text(s,encoding="utf-8")
(R/"analysis/clean_combat_visuals.json").write_text(json.dumps({"disabled":["generic_hit","generic_block","generic_critical","generic_ranged_hit","decorative_hit_sparks","untextured_weapon_ribbons"],"missing_texture_policy":"skip unresolved textures and invalid atlas rectangles","preserved":["damage","collision","block_logic","critical_logic","reaction_animation","audio","authored_magic_phases","magic_controllers","enchantments","cinematic_camera"],"source":"src/vfx.rs","device_review":"not performed"},indent=2),encoding="utf-8")
print("Generic hit flashes, sparks and untextured weapon ribbons disabled; original magic retained.")
