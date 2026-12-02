//! Shared battle/editor geometry. Coordinates are normalized to the whole viewport.
use bevy::prelude::*;
use serde::{Deserialize, Serialize};

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum ControlId { Joystick, Punch, Kick, Ranged, Magic, Pause, Roll, Grab }
impl ControlId {
    pub const ALL: [Self; 8] = [Self::Joystick, Self::Punch, Self::Kick, Self::Ranged, Self::Magic, Self::Pause, Self::Roll, Self::Grab];
    pub fn index(self) -> usize { self as usize }
    pub fn name(self) -> &'static str { match self { Self::Joystick=>"Джойстик", Self::Punch=>"Рука", Self::Kick=>"Нога", Self::Ranged=>"Бросок", Self::Magic=>"Магия", Self::Pause=>"Пауза", Self::Roll=>"Кувырок", Self::Grab=>"Захват" } }
    pub fn art(self) -> &'static str { match self {
        Self::Joystick=>"FightButtons.JoystickContainer_norm", Self::Punch=>"FightButtons.btn_punch_normal", Self::Kick=>"FightButtons.btn_kick_normal", Self::Ranged=>"FightButtons.btn_throw_normal", Self::Magic=>"FightButtons.btn_magic_normal", Self::Pause=>"FightButtons.FightPause", Self::Roll|Self::Grab=>"CommonButtons.BtnDark",
    } }
    pub fn base(self) -> [f32;4] { match self {
        Self::Joystick=>crate::ui_layout::rect("joystick"), Self::Punch=>crate::ui_layout::rect("punch"), Self::Kick=>crate::ui_layout::rect("kick"), Self::Ranged=>crate::ui_layout::rect("ranged"), Self::Magic=>crate::ui_layout::rect("magic"), Self::Pause=>crate::ui_layout::rect("pause"),
        // These two are existing port extensions, not original Unity bindings.
        Self::Roll=>[0.40,0.82,0.09,0.10], Self::Grab=>[0.49,0.82,0.09,0.10],
    } }
    fn base_hit(self)->[f32;4] { match self { Self::Joystick=>crate::ui_layout::rect("joystick_touch"), Self::Pause=>crate::ui_layout::rect("pause_touch"), Self::Roll=>[0.40,0.80,0.09,0.20], Self::Grab=>[0.49,0.80,0.09,0.20], _=>self.base() } }
}
#[derive(Clone, Copy, Debug, PartialEq, Serialize, Deserialize)]
pub struct Placement { pub center:[f32;2], pub scale:f32, pub opacity:f32 }
#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
pub struct ControlLayout { pub buttons:[Placement;8] }
impl Default for ControlLayout {
    fn default()->Self { Self { buttons:ControlId::ALL.map(|id| Placement {center:center(id.base()).to_array(),scale:1.,opacity:1.}) } }
}
pub const MIN_SCALE:f32=0.60;
pub const MAX_SCALE:f32=1.60;
pub const MIN_OPACITY:f32=0.30;
pub fn center(r:[f32;4])->Vec2 { Vec2::new(r[0]+r[2]*0.5,r[1]+r[3]*0.5) }
pub fn contains(r:[f32;4],p:Vec2)->bool { p.x>=r[0]&&p.x<=r[0]+r[2]&&p.y>=r[1]&&p.y<=r[1]+r[3] }
pub fn node(r:[f32;4])->Node { let mut n=Node {position_type:PositionType::Absolute,..default()};apply(&mut n,r);n }
pub fn apply(n:&mut Node,[x,y,w,h]:[f32;4]) { n.left=Val::Percent(x*100.);n.top=Val::Percent(y*100.);n.width=Val::Percent(w*100.);n.height=Val::Percent(h*100.); }
impl ControlLayout {
    pub fn get(&self,id:ControlId)->Placement {self.buttons[id.index()]}
    pub fn transformed(&self,id:ControlId,base:[f32;4])->[f32;4] {
        let p=self.get(id); let anchor=center(id.base());
        [p.center[0]+(base[0]-anchor.x)*p.scale,p.center[1]+(base[1]-anchor.y)*p.scale,base[2]*p.scale,base[3]*p.scale]
    }
    pub fn rect(&self,id:ControlId)->[f32;4]{ self.transformed(id,id.base()) }
    pub fn hit(&self,id:ControlId)->[f32;4]{ self.transformed(id,id.base_hit()) }
    pub fn counter_rect(&self,id:ControlId)->[f32;4]{let r=self.rect(id);[r[0]+r[2]*0.50,r[1]+r[3]*0.63,r[2]*0.50,r[3]*0.35]}
    pub fn stick(&self)->[f32;4]{self.transformed(ControlId::Joystick,crate::ui_layout::rect("stick"))}
    pub fn stick_at(&self,dir:Vec2)->[f32;4]{let mut r=self.stick();let bg=self.rect(ControlId::Joystick);r[0]+=dir.x.clamp(-1.,1.)*(bg[2]-r[2])*0.5;r[1]+=dir.y.clamp(-1.,1.)*(bg[3]-r[3])*0.5;r}
    fn clean_one(&mut self,id:ControlId) {
        let i=id.index();let mut p=self.buttons[i];let anchor=center(id.base());
        if !p.scale.is_finite(){p.scale=1.;} p.scale=p.scale.clamp(MIN_SCALE,MAX_SCALE);
        if !p.opacity.is_finite(){p.opacity=1.;} p.opacity=p.opacity.clamp(MIN_OPACITY,1.);
        let base=id.base(); let hit=id.base_hit();
        // Clamp the union of artwork and touch target, including the larger pause target.
        for axis in 0..2 {
            let a=anchor[axis];let lo=(base[axis].min(hit[axis])-a)*p.scale;
            let hi=((base[axis]+base[axis+2]).max(hit[axis]+hit[axis+2])-a)*p.scale;
            if !p.center[axis].is_finite(){p.center[axis]=a;}
            p.center[axis]=p.center[axis].clamp(-lo,1.-hi);
        }
        self.buttons[i]=p;
    }
    pub fn move_to(&mut self,id:ControlId,p:Vec2){self.buttons[id.index()].center=p.to_array();self.clean_one(id);}
    pub fn resize(&mut self,id:ControlId,delta:f32){self.buttons[id.index()].scale+=delta;self.clean_one(id);}
    pub fn fade(&mut self,id:ControlId,delta:f32){self.buttons[id.index()].opacity+=delta;self.clean_one(id);}
    pub fn normalized(mut self)->Self{for id in ControlId::ALL{self.clean_one(id);}if self.overlap(){Self::default()}else{self}}
    /// Original neighboring rectangular targets slightly overlap. Reject only large overlaps.
    pub fn overlap(&self)->bool{
        for (i,a) in ControlId::ALL.iter().enumerate(){let x=self.hit(*a);for b in &ControlId::ALL[i+1..]{let y=self.hit(*b);let w=((x[0]+x[2]).min(y[0]+y[2])-x[0].max(y[0])).max(0.);let h=((x[1]+x[3]).min(y[1]+y[3])-x[1].max(y[1])).max(0.);if w*h>0.35*(x[2]*x[3]).min(y[2]*y[3]){return true;}}}false
    }
    /// Capture one target per pointer on press. Resolve minor overlap by distance to center.
    pub fn pick(&self,p:Vec2)->Option<ControlId>{
        ControlId::ALL.into_iter().filter(|id|contains(self.hit(*id),p)).min_by(|a,b|{
            let score=|id|{let r=self.hit(id);((p-center(r))/Vec2::new(r[2],r[3])).length_squared()};score(*a).total_cmp(&score(*b))
        })
    }
}
#[cfg(test)]mod tests{
 use super::*;
 #[test]fn defaults_match_source(){let l=ControlLayout::default();assert!(!l.overlap());for id in ControlId::ALL{for (a,b) in l.rect(id).into_iter().zip(id.base()){assert!((a-b).abs()<0.00001);}assert_eq!(l.pick(center(l.rect(id))),Some(id));}}
 #[test]fn custom_geometry_is_bounded_and_shared(){let mut l=ControlLayout::default();for id in ControlId::ALL{l.resize(id,10.);l.move_to(id,Vec2::new(-1.,2.));for r in [l.rect(id),l.hit(id)]{assert!(r[0]>=-0.00001&&r[1]>=-0.00001&&r[0]+r[2]<=1.00001&&r[1]+r[3]<=1.00001);}}}
 #[test]fn relocation_and_roundtrip(){let mut l=ControlLayout::default();let old=center(l.rect(ControlId::Punch));l.move_to(ControlId::Punch,Vec2::new(0.91,0.30));l.fade(ControlId::Punch,-0.4);assert_eq!(l.pick(Vec2::new(0.91,0.30)),Some(ControlId::Punch));assert_ne!(l.pick(old),Some(ControlId::Punch));assert!(!l.overlap());let copy:ControlLayout=serde_json::from_slice(&serde_json::to_vec(&l).unwrap()).unwrap();assert_eq!(copy,l);}
 #[test]fn legacy_profile_and_counters(){let p:crate::profile::Profile=serde_json::from_str("{\"money\":123,\"fps_limit\":120}").unwrap();assert_eq!(p.money,123);assert_eq!(p.fps_limit,120);assert_eq!(p.control_layout,ControlLayout::default());let mut d=p.control_layout;d.move_to(ControlId::Magic,Vec2::new(0.90,0.30));let r=d.rect(ControlId::Magic);let c=d.counter_rect(ControlId::Magic);assert!(contains(r,center(c)));assert!(c[0]+c[2]<=r[0]+r[2]+0.00001);}
 #[test]fn overlap_protection_and_invalid_values(){let mut l=ControlLayout::default();l.move_to(ControlId::Punch,center(l.rect(ControlId::Kick)));assert!(l.overlap());assert_eq!(l.normalized(),ControlLayout::default());let mut l=ControlLayout::default();l.buttons[0].scale=f32::NAN;l.buttons[0].opacity=-1.;let l=l.normalized();assert_eq!(l.buttons[0].scale,1.);assert_eq!(l.buttons[0].opacity,MIN_OPACITY);}
}
