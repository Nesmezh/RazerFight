use crate::inventory::Weapon;
#[derive(Clone,Copy,Debug,PartialEq,Eq)]
pub enum Move { Idle, Forward, Back, Punch, Heavy, Kick, LowKick, Jump, Roll, BackRoll, Block, Hit, Fall, Throw, Thrown, Cast, Ranged, HighKick, JumpKick, Upper, Low, Spin, Double, Super }
impl Move {
    pub fn free(self)->bool {matches!(self,Self::Idle|Self::Forward|Self::Back|Self::Block)}
    pub fn weapon_attack(self)->bool{matches!(self,Self::Punch|Self::Heavy|Self::Upper|Self::Low|Self::Spin|Self::Double|Self::Super)}
    pub fn attack(self)->bool {self.weapon_attack()||matches!(self,Self::Kick|Self::LowKick|Self::HighKick|Self::JumpKick)}
    pub fn clip(self, w:Weapon)->&'static str {
        use Move::*;match (self,w.armed()) {
            (Idle,false)=>"stance_idle",(Idle,true)=>"one_handed_sword_idle",
            (Forward,false)=>"step_forward",(Forward,true)=>"one_handed_sword_step_forward",
            (Back,false)=>"step_back",(Back,true)=>"one_handed_sword_step_back",
            (Punch,false)=>"high_punch",(Punch,true)=>"one_handed_sword_slash",
            (Upper|Low|Spin|Double|Super,false)=>"high_punch",(Upper|Low|Spin|Double|Super,true)=>"one_handed_sword_slash",(Heavy,false)=>"heavy_punch",(Heavy,true)=>"one_handed_sword_heavy_slash",
            (Kick,false)=>"front_kick",(Kick,true)=>"armed_front_kick",
            (LowKick,false)=>"low_kick",(LowKick,true)=>"armed_low_kick",
            (Jump,false)=>"jump",(Jump,true)=>"armed_jump",(Roll,false)=>"forward_roll",(Roll,true)=>"armed_forward_roll",
            (BackRoll,false)=>"back_roll",(BackRoll,true)=>"armed_back_roll",
            (Block,false)=>"middle_block",(Block,true)=>"armed_middle_block",
            (Throw,false)=>"throw_forward_a",(Throw,true)=>"armed_throw_forward_a",(Thrown,false)=>"throw_forward_v",(Thrown,true)=>"armed_throw_forward_v",(Cast,false)=>"magic_fire_aura",(Cast,true)=>"armed_magic_fire_aura",(Ranged,false)=>"ranged_light_player",(Ranged,true)=>"armed_ranged_light_player",(HighKick,false)=>"high_kick",(HighKick,true)=>"armed_high_kick",(JumpKick,false)=>"front_jump_kick",(JumpKick,true)=>"armed_front_jump_kick",
            (Hit,false)=>"middle_hit",(Hit,true)=>"armed_middle_hit",(Fall,false)=>"middle_hit_fall",(Fall,true)=>"armed_middle_hit_fall",
        }
    }
}
#[derive(Clone,Copy,Debug)]
pub struct Animator {pub action:Move,pub tick:u32,pub connected:bool,pub hit_mask:u64,pub(crate) clock:Option<crate::combat_timing::Clock>}
impl Default for Animator {fn default()->Self{Self{action:Move::Idle,tick:0,connected:false,hit_mask:0,clock:None}}}
impl Animator {
    pub fn set(&mut self,action:Move) {if self.action!=action{self.action=action;self.tick=0;self.connected=false;self.hit_mask=0;self.clock=None;}}
    pub fn frame(&self)->usize {(self.tick/2) as usize}
}

impl Animator{
 pub(crate) fn source_clock(&self)->Option<crate::combat_timing::Clock>{self.clock.filter(|c|c.tick()==self.tick)}
 pub(crate) fn begin_source(&mut self,w:crate::combat_timing::Window){let c=crate::combat_timing::Clock::new(w);self.tick=c.tick();self.clock=Some(c);}
 pub(crate) fn span(&self,first:bool)->(f32,f32){if let Some(c)=self.source_clock(){c.span(first)}else{let end=(self.tick as f32-if first{0.5}else{0.}).max(0.);((end-0.5).max(0.),end)}}
 pub(crate) fn pose_tick(&self,first:bool)->f32{self.source_clock().map(|c|c.pose_tick(first)).unwrap_or_else(||self.span(first).1)}
}
