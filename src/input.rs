use bevy::prelude::*;
use bevy::time::Real;
use bevy::window::PrimaryWindow;
use crate::animation::Move;
#[derive(Resource,Default)]pub struct Controls {pub touch_targets:std::collections::BTreeMap<u64,crate::control_layout::ControlId>,pub joystick_touch:Option<u64>,pub joystick:Vec2,pub left:bool,pub right:bool,pub up:bool,pub down:bool,pub punch:bool,pub kick:bool,pub restart:bool,pub switch:bool,pub roll:bool,pub ranged:bool,pub magic:bool,pub exit:bool,pub grab:bool,pub double:bool,pub super_attack:bool,pub last_punch:bool,pub has_punched:bool,pub since_punch:f32}
/// Layout capture uses the original joystick_touch and pause_touch targets via ControlLayout.
/// Each touch owns a single control until release/cancel, including when dragged off it.
pub fn read(real:Res<Time<Real>>,keys:Res<ButtonInput<KeyCode>>,touches:Res<Touches>,windows:Query<&Window,With<PrimaryWindow>>,mut c:ResMut<Controls>,session:Res<crate::campaign::Session>,profile:Res<crate::profile::Profile>,fight:Res<crate::core::Fight>){
    use crate::control_layout::{self as l,ControlId as Id};
    if !session.active()||!fight.ready{*c=default();return;}
    c.left=keys.pressed(KeyCode::KeyA)||keys.pressed(KeyCode::ArrowLeft);c.right=keys.pressed(KeyCode::KeyD)||keys.pressed(KeyCode::ArrowRight);c.up=keys.pressed(KeyCode::KeyW)||keys.pressed(KeyCode::ArrowUp);c.down=keys.pressed(KeyCode::KeyS)||keys.pressed(KeyCode::ArrowDown);c.punch=keys.pressed(KeyCode::KeyJ);c.kick=keys.pressed(KeyCode::KeyK);c.roll=keys.pressed(KeyCode::Space);
    c.grab|=keys.just_pressed(KeyCode::KeyG);c.ranged|=keys.just_pressed(KeyCode::KeyU);c.magic|=keys.just_pressed(KeyCode::KeyI);
    c.double|=keys.just_pressed(KeyCode::KeyL);c.super_attack|=keys.just_pressed(KeyCode::KeyO);
    c.restart|=keys.just_pressed(KeyCode::KeyR);c.switch|=keys.just_pressed(KeyCode::KeyQ);
    c.joystick=Vec2::ZERO;c.joystick_touch=None;
    c.touch_targets.retain(|id,_|touches.iter().any(|t|t.id()==*id));
    if let Ok(w)=windows.single(){let scale=Vec2::new(w.width(),w.height());if scale.min_element()>0.{
      let layout=&profile.control_layout;
      for t in touches.iter_just_pressed(){if let Some(id)=layout.pick(t.position()/scale){
        if id==Id::Joystick&&c.touch_targets.values().any(|v|*v==Id::Joystick){continue;}
        c.touch_targets.insert(t.id(),id);
        match id{Id::Pause=>c.exit=true,Id::Ranged=>c.ranged=true,Id::Magic=>c.magic=true,Id::Grab=>c.grab=true,Id::Punch=>c.punch=true,Id::Kick=>c.kick=true,Id::Roll=>c.roll=true,_=>{}}
      }}
      for t in touches.iter(){let Some(id)=c.touch_targets.get(&t.id()).copied()else{continue};match id{
        Id::Joystick=>{c.joystick_touch=Some(t.id());let r=layout.rect(id);let d=(t.position()/scale-l::center(r))/Vec2::new(r[2]*0.5,r[3]*0.5);c.joystick=d.clamp_length_max(1.);if d.x.abs()>0.3{if d.x<0.{c.left=true}else{c.right=true}}if d.y< -0.3{c.up=true}if d.y>0.3{c.down=true}},
        Id::Punch=>c.punch=true,Id::Kick=>c.kick=true,Id::Roll=>c.roll=true,_=>{}
      }}
    }}
    c.since_punch=(c.since_punch+real.delta_secs()).min(1.);if c.punch&&!c.last_punch{if c.has_punched&&c.since_punch<0.3{c.double=true;}c.has_punched=true;c.since_punch=0.;}c.last_punch=c.punch;
}
impl Controls {pub fn action(&self,facing:f32)->Move {let forward=(self.right&&facing>0.)||(self.left&&facing<0.);let back=(self.left&&facing>0.)||(self.right&&facing<0.);if self.super_attack{Move::Super}else if self.double{if forward{Move::Super}else{Move::Double}}else if self.punch {if self.up{Move::Upper}else if self.down{Move::Low}else if back{Move::Spin}else if forward{Move::Heavy}else{Move::Punch}}else if self.kick{if self.up{Move::JumpKick}else if self.down{Move::LowKick}else if back{Move::HighKick}else{Move::Kick}}else if self.roll{if back{Move::BackRoll}else{Move::Roll}}else if self.up{Move::Jump}else if self.down{Move::Block}else if forward{Move::Forward}else if back{Move::Back}else{Move::Idle}}}
