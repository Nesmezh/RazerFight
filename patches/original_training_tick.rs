//! Source-bound orchestration of DojoScene.FixedUpdate and CPPLNBDPBGM.MCHCIFLLNLO.
//! Does not implement unresolved downstream collision/constraint mathematics.

pub const FIXED_UPDATE_RVA: u32 = 0x3108844;
pub const CONTROLLER_TICK_RVA: u32 = 0x34ec2e4;
pub const FIRST_STAGE_RVA: u32 = 0x34f0d30;
pub const SECOND_STAGE_RVA: u32 = 0x34eee70;

// Opaque native fields are intentionally not given speculative gameplay meanings.
pub trait NativeTickStages {
    fn global_flag_328(&self) -> bool;
    fn pause_19(&self) -> bool;
    fn prefight_exists(&self) -> bool;
    fn set_prefight_pause(&mut self, paused: bool);
    fn first_stage(&mut self);
    fn second_stage(&mut self);
}

/// The original loads the global flag once, then checks the pause field each pass.
/// The two stages are both called even if the first stage changes the pause flag.
/// Returns completed stage pairs, not simulation ticks or render frames.
pub fn controller_tick(stages: &mut impl NativeTickStages) -> u8 {
    let count = if stages.global_flag_328() { 2 } else { 1 };
    let mut completed = 0;
    for _ in 0..count {
        if stages.prefight_exists() {
            let paused = stages.pause_19();
            stages.set_prefight_pause(paused);
        }
        if stages.pause_19() { break; }
        stages.first_stage();
        stages.second_stage();
        completed += 1;
    }
    completed
}

/// Scene field +0x80 guards access to controller at +0x90.
/// Native null controller branch returns without performing any update.
pub fn dojo_fixed_update<T: NativeTickStages>(enabled_80: bool, controller_90: Option<&mut T>) -> Result<u8, MissingController> {
    if !enabled_80 { return Ok(0); }
    Ok(controller_90.map(controller_tick).unwrap_or(0))
}

#[derive(Debug, PartialEq, Eq)]
pub struct MissingController;

#[cfg(test)]
mod tests {
    use super::*;
    #[derive(Default)]
    struct Probe {
        double: bool, pause: bool, prefight: bool, pause_in_first: bool,
        events: Vec<&'static str>,
    }
    impl NativeTickStages for Probe {
        fn global_flag_328(&self)->bool { self.double }
        fn pause_19(&self)->bool { self.pause }
        fn prefight_exists(&self)->bool { self.prefight }
        fn set_prefight_pause(&mut self, paused:bool) { self.events.push(if paused {"pause"} else {"resume"}); }
        fn first_stage(&mut self) { self.events.push("first"); if self.pause_in_first {self.pause=true;} }
        fn second_stage(&mut self) { self.events.push("second"); }
    }
    #[test]
    fn one_pair_by_default() {
        let mut p=Probe::default();
        assert_eq!(dojo_fixed_update(true,Some(&mut p)),Ok(1));
        assert_eq!(p.events,["first","second"]);
    }
    #[test]
    fn two_pairs_with_global_flag() {
        let mut p=Probe{double:true,prefight:true,..Default::default()};
        assert_eq!(controller_tick(&mut p),2);
        assert_eq!(p.events,["resume","first","second","resume","first","second"]);
    }
    #[test]
    fn paused_skips_both_stages() {
        let mut p=Probe{double:true,pause:true,prefight:true,..Default::default()};
        assert_eq!(controller_tick(&mut p),0);
        assert_eq!(p.events,["pause"]);
    }
    #[test]
    fn pause_change_does_not_skip_second_stage_but_stops_next_pair() {
        let mut p=Probe{double:true,prefight:true,pause_in_first:true,..Default::default()};
        assert_eq!(controller_tick(&mut p),1);
        assert_eq!(p.events,["resume","first","second","pause"]);
    }
    #[test]
    fn disabled_scene_never_updates_and_missing_controller_is_explicit() {
        let mut p=Probe::default();
        assert_eq!(dojo_fixed_update(false,Some(&mut p)),Ok(0));
        assert!(p.events.is_empty());
        assert_eq!(dojo_fixed_update::<Probe>(false,None),Ok(0));
        assert_eq!(dojo_fixed_update::<Probe>(true,None),Ok(0));
    }
}

// 0x34eee70: the flags are read in this order; A may change flag 61.
pub trait NativeSecondStage {
    fn flag_62(&self)->bool;
    fn flag_61(&self)->bool;
    fn stage_a(&mut self);
    fn stage_b(&mut self);
    fn counter_1c(&self)->u32;
    fn set_counter_1c(&mut self,value:u32);
}
pub fn second_stage(s:&mut impl NativeSecondStage){
    if s.flag_62(){s.stage_a();}
    if s.flag_61(){s.stage_b();}
    s.set_counter_1c(s.counter_1c().wrapping_add(1));
}

#[cfg(test)]
mod stage_tests{
    use super::*;
    struct Probe{a:bool,b:bool,flip_b:bool,count:u32,calls:Vec<char>}
    impl NativeSecondStage for Probe{
        fn flag_62(&self)->bool{self.a}
        fn flag_61(&self)->bool{self.b}
        fn stage_a(&mut self){self.calls.push('A');if self.flip_b{self.b=!self.b;}}
        fn stage_b(&mut self){self.calls.push('B');}
        fn counter_1c(&self)->u32{self.count}
        fn set_counter_1c(&mut self,value:u32){self.count=value;}
    }
    #[test]fn second_flag_is_read_after_first_callback(){
        let mut p=Probe{a:true,b:false,flip_b:true,count:u32::MAX,calls:vec![]};
        second_stage(&mut p);
        assert_eq!(p.calls,['A','B']);assert_eq!(p.count,0);
    }
    #[test]fn counter_advances_with_neither_flag(){
        let mut p=Probe{a:false,b:false,flip_b:false,count:9,calls:vec![]};
        second_stage(&mut p);
        assert!(p.calls.is_empty());assert_eq!(p.count,10);
    }
}

/// Port-side requested endless training rule. Original DojoScene's exact
/// damage/immortality dispatch is not yet resolved. Do not apply to a
/// campaign stage, Magic Lab, Survival, or Challenge.
pub fn endless_training(stage:Option<usize>,mode:&str)->bool{
    stage.is_none()&&mode=="Training"
}
/// Retain all nonlethal HP changes and physical reactions. Prevent a
/// lethal value from reaching the ordinary defeat controller.
pub fn keep_alive(immortal:bool,hp:f32)->f32{
    if immortal&&hp<=0.{1.}else{hp}
}
#[cfg(test)]
mod training_policy_tests{
    use super::*;
    #[test]fn endless_mode_is_explicit_and_not_other_practice(){
        assert!(endless_training(None,"Training"));
        assert!(!endless_training(Some(0),"Training"));
        for mode in ["Magic Lab","Survival","Challenge","Tournament","Arena","Duel"]{
            assert!(!endless_training(None,mode));
        }
    }
    #[test]fn preserve_nonlethal_health_and_ordinary_death(){
        assert_eq!(keep_alive(true,0.),1.);
        assert_eq!(keep_alive(true,-50.),1.);
        assert_eq!(keep_alive(true,0.5),0.5);
        assert_eq!(keep_alive(true,45.),45.);
        assert_eq!(keep_alive(false,0.),0.);
        assert_eq!(keep_alive(false,-50.),-50.);
    }
}

/// Convert the authored left-origin ModelsViewer anchor to the centered
/// arena coordinates used by the live fighter. No device-dependent scaling.
pub fn home_spawn_x(world_width:f32,player_x:f32)->f32{player_x-world_width*0.5}
pub fn home_actor_rect(mut rect:[f32;4],world_width:f32,offset:f32)->[f32;4]{
    if world_width.is_finite()&&world_width>0.&&offset.is_finite(){rect[0]+=offset/world_width;}
    rect
}
#[cfg(test)]
mod home_binding_tests{
    use super::*;
    #[test]fn source_autumn_spawn_and_motion_share_one_coordinate_space(){
        assert_eq!(home_spawn_x(1936.,868.),-100.);
        let r=[0.25,0.2,0.25,0.4];
        assert_eq!(home_actor_rect(r,1936.,484.),[0.5,0.2,0.25,0.4]);
        assert_eq!(home_actor_rect(r,1936.,-484.),[0.,0.2,0.25,0.4]);
    }
    #[test]fn invalid_projection_does_not_move_the_actor(){
        let r=[0.25,0.2,0.25,0.4];
        assert_eq!(home_actor_rect(r,0.,20.),r);
        assert_eq!(home_actor_rect(r,1936.,f32::NAN),r);
    }
}

/// Port-side target lifecycle. The original controller's exact selection
/// and inventory selection have not yet been fully decoded.
#[derive(Clone,Copy,Debug,Default,PartialEq,Eq)]
pub enum HomeTarget{#[default] Bag,Rival}
impl HomeTarget{
    pub fn toggled(self)->Self{match self{Self::Bag=>Self::Rival,Self::Rival=>Self::Bag}}
}
/// Original GBKACKOEGLB + GCIIPDNLCOL generator (ARM64).
/// The two stored words are current state (+0x10) and initial seed (+0x14).
#[derive(Clone,Copy,Debug,PartialEq,Eq)]
pub struct NativeTrainingRng{state:u32,seed:u32}
impl NativeTrainingRng{
 pub const fn new(seed:u32)->Self{Self{state:seed,seed}}
 pub fn reseed(&mut self,seed:u32){*self=Self::new(seed);}
 pub fn initial_seed(&self)->u32{self.seed}
 pub fn current_state(&self)->u32{self.state}
 /// 0x1cc2744 and 0x1cc2768.
 pub fn step_value(state:u32)->u32{state.wrapping_mul(1103515245).wrapping_add(12345)&0x7fffffff}
 pub fn next_u31(&mut self)->u32{self.state=Self::step_value(self.state);self.state}
 /// 0x1d26e60: DateTime.UtcNow.Ticks truncated to u32.
 pub fn from_utc_ticks(ticks:u64)->Self{Self::new(ticks as u32)}
 pub fn from_clock()->Self{
  let unix_ticks=std::time::SystemTime::now().duration_since(std::time::UNIX_EPOCH)
    .map(|d|d.as_secs().wrapping_mul(10_000_000).wrapping_add(u64::from(d.subsec_nanos()/100))).unwrap_or(0);
  Self::from_utc_ticks(621_355_968_000_000_000u64.wrapping_add(unix_ticks))
 }
 /// 0x1d26f34: two draws, separate f32 conversions/divisions/add.
 pub fn unit(&mut self)->f32{
  const D:f32=2147483648.0;
  let a=self.next_u31() as f32;
  let b=self.next_u31() as f32;
  a/D+(b/D)/D
 }
 /// 0x1d26fec: float multiplication and truncation, even for zero bound.
 pub fn below(&mut self,bound:u32)->u32{(self.unit()*bound as f32) as u32}
 /// 0x1d2715c: unsigned wrapping subtraction and addition.
 pub fn range(&mut self,min:u32,max:u32)->u32{min.wrapping_add(self.below(max.wrapping_sub(min)))}
}
/// Native selector 0x31d3d34 appends matching inventory entries in their
/// enumeration order, then samples once using the nonempty list count.
/// No sorting, deduplication, or previous-item exclusion occurs here.
/// Input is the port's eligible inventory adapter, not yet the verified
/// original inventory construction. Out-of-bounds float rounding is
/// handled safely at the Rust indexing boundary rather than inventing a draw.
pub fn next_weapon<'a>(ids:&[&'a str],_last:&str,rng:&mut NativeTrainingRng)->Option<&'a str>{
    let n=u32::try_from(ids.len()).ok()?;
    if n==0{return None;}
    ids.get(rng.below(n) as usize).copied()
}
#[cfg(test)]
mod home_target_tests{
 use super::*;
 #[test]fn target_switch_is_reversible_and_bag_is_default(){
    assert_eq!(HomeTarget::default(),HomeTarget::Bag);
    assert_eq!(HomeTarget::Bag.toggled(),HomeTarget::Rival);
    assert_eq!(HomeTarget::Rival.toggled(),HomeTarget::Bag);
 }
 #[test]fn native_rng_words_and_float_sequence(){
    let mut r=NativeTrainingRng::new(1);
    assert_eq!(r.next_u31(),1103527590);
    assert_eq!(r.next_u31(),377401575);
    assert_eq!(r.initial_seed(),1);
    assert_eq!(r.current_state(),377401575);
    r.reseed(1);
    assert_eq!(r.unit().to_bits(),0x3f038cfd);
    assert_eq!(r.below(100),30);
    assert_eq!(r.current_state(),1147902781);
    r.reseed(1);
    assert_eq!(r.range(10,110),61);
    assert_eq!(NativeTrainingRng::from_utc_ticks(0x123456789).initial_seed(),0x23456789);
 }
 #[test]fn zero_bound_still_consumes_two_source_draws(){
    let mut r=NativeTrainingRng::new(1);
    assert_eq!(r.below(0),0);
    assert_eq!(r.current_state(),377401575);
 }
 #[test]fn native_selector_preserves_order_duplicates_and_allows_repeats(){
    let mut r=NativeTrainingRng::new(1);
    // Seed 1: sample 0.51387006 -> index 2 of four. Sorting or
    // deduplicating the same candidates would change the selection.
    assert_eq!(next_weapon(&["B","A","B","C"],"B",&mut r),Some("B"));
    assert_eq!(r.current_state(),377401575);
    r.reseed(1);
    assert_eq!(next_weapon(&["C","A","B","B"],"B",&mut r),Some("B"));
    r.reseed(1);
    assert_eq!(next_weapon(&["B","A"],"A",&mut r),Some("A"));
    assert_eq!(r.current_state(),377401575);
 }
 #[test]fn empty_pool_and_single_weapon_follow_source_draw_count(){
    let mut r=NativeTrainingRng::new(1);
    assert_eq!(next_weapon(&[],"",&mut r),None);assert_eq!(r.current_state(),1);
    assert_eq!(next_weapon(&["A"],"A",&mut r),Some("A"));
    assert_eq!(r.current_state(),377401575);
 }

}

/// Two source-model camera coordinates, in the same world coordinate space.
/// Midpoint is the arithmetic recovered at Camera.primary_model_midpoint
/// (0x33a10f0); selecting the two live producers is a port-side binding.
#[derive(Clone,Copy,Debug,PartialEq)]
pub struct CameraPair{
 pub center:[f32;2],pub binding:[f32;2],pub distance:f32,
}
pub fn camera_pair(com:[[f32;2];2],pivot:[[f32;2];2])->Option<CameraPair>{
 if !com.iter().chain(&pivot).flatten().all(|v|v.is_finite()){return None;}
 let center=std::array::from_fn(|i|(com[0][i]+com[1][i])*0.5);
 let dx=com[0][0]-com[1][0];let dy=com[0][1]-com[1][1];
 let distance=(dx*dx+dy*dy).sqrt();
 if !center.iter().all(|v|v.is_finite())||!distance.is_finite(){return None;}
 Some(CameraPair{center,binding:[pivot[0][0],pivot[1][0]],distance})
}
#[cfg(test)]
mod camera_pair_tests{
 use super::*;
 #[test]fn midpoint_and_binding_are_separate_native_inputs(){
  let c=camera_pair([[100.,20.],[300.,170.]],[[110.,90.],[290.,75.]]).unwrap();
  assert_eq!(c.center,[200.,95.]);assert_eq!(c.binding,[110.,290.]);assert_eq!(c.distance,250.);
 }
 #[test]fn same_position_does_not_create_spurious_distance(){
  let c=camera_pair([[30.,40.];2],[[35.,45.];2]).unwrap();
  assert_eq!(c.distance,0.);assert_eq!(c.center,[30.,40.]);
 }
 #[test]fn invalid_sample_does_not_poison_follow_history(){
  assert!(camera_pair([[f32::NAN,0.],[1.,2.]],[[0.;2];2]).is_none());
  assert!(camera_pair([[0.;2];2],[[f32::INFINITY,0.],[1.,2.]]).is_none());
 }
}

/// MainMenu.UpdateDojoDiscipleButton 0x31d8d04 selects the alternative
/// target icon using the stored Disciple flag, not the current model image.
/// The save-key/scene transition integration is separate.
pub fn disciple_button_sprite(disciple:bool)->&'static str{
 if disciple{"MenuButtons.btn_punching_bag"}else{"MenuButtons.btn_disciple"}
}
#[cfg(test)]
mod disciple_sprite_tests{
 use super::*;
 #[test]fn original_icon_branch_presents_the_alternative_target(){
  assert_eq!(disciple_button_sprite(false),"MenuButtons.btn_disciple");
  assert_eq!(disciple_button_sprite(true),"MenuButtons.btn_punching_bag");
 }
}

/// Source factory 0x33cb788: if Disciple is false, keep supplied fight
/// descriptor. If true, select the last entry in its child list.
pub fn disciple_fight_descriptor<'a,T>(disciple:bool,base:&'a T,children:&'a [T])->Option<&'a T>{
 if disciple{children.last()}else{Some(base)}
}
#[cfg(test)]
mod disciple_factory_tests{
 use super::*;
 #[test]fn exact_factory_selects_last_source_descriptor(){
  let children=[11,22,33];
  assert_eq!(disciple_fight_descriptor(false,&7,&children),Some(&7));
  assert_eq!(disciple_fight_descriptor(true,&7,&children),Some(&33));
  assert_eq!(disciple_fight_descriptor(true,&7,&[]),None);
 }
}
