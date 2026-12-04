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
/// Missing controller is reported explicitly instead of inventing a fallback.
pub fn dojo_fixed_update<T: NativeTickStages>(enabled_80: bool, controller_90: Option<&mut T>) -> Result<u8, MissingController> {
    if !enabled_80 { return Ok(0); }
    controller_90.map(controller_tick).ok_or(MissingController)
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
        assert_eq!(dojo_fixed_update::<Probe>(true,None),Err(MissingController));
    }
}
