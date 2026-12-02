//! Scalar arithmetic recovered from the ARM64 IL2CPP of the supplied SF2 APK.
//! Addresses and opcode witnesses: analysis/native_damage_preview13.json.
//! Not a replacement for the still unresolved native attribute-alignment and event controllers.

/// Native 0x33c1444: fdiv, then exp2f (DamageDoublingRange).
#[inline]
pub fn damage_scale(delta: f32, range: f32) -> f32 {
    (delta / range).exp2()
}

/// Native 0x33a4f10: disabled => 1; enabled => exp2f(attribute * base).
#[inline]
pub fn attribute_factor(attribute: f32, base: f32, enabled: bool) -> f32 {
    if enabled { (attribute * base).exp2() } else { 1.0 }
}

/// Native 0x3018aac, including its asymmetric branches (not a logistic curve).
/// Original settings: range=108, limit=1.2, antilimit=0.
#[inline]
pub fn aspect(delta: f32, range: f32, limit: f32, antilimit: f32) -> f32 {
    if delta < 0.0 { antilimit + (delta / range).exp2() }
    else { limit - (limit - 1.0) * (-delta / range).exp2() }
}

/// Native actor constructor 0x339a160..0x339a188 initializes this field to 1.
/// The port rejects invalid custom configuration values; the native setter does not.
pub const DEFAULT_CONVERTER: f32 = 1.0;
#[inline]
pub fn validated_converter(value: Option<f32>) -> f32 {
    value.filter(|v| v.is_finite() && *v > 0.0).unwrap_or(DEFAULT_CONVERTER)
}

/// Native 0x33a0858..0x33a087c multiplies the direct hit by the actor's converter.
#[inline]
pub fn apply_converter(damage: f32, converter: f32) -> f32 { damage * converter }

/// Original perk expressions divide Hit.Damage by the converter of the attacking actor.
/// Port stores hit damage in percentage HP, so /100 converts it to the authored fraction.
#[inline]
pub fn normalize_hit(damage_percent: f32, converter: f32) -> f32 {
    (damage_percent / 100.0) / converter
}

/// Native ratio operation at 0x32728dc..0x32728e4, 0x34ed9e8..0x34ed9f4.
/// The caller must supply the actual numerator and denominator actors from the effect.
#[inline]
pub fn transfer_damage(damage: f32, coefficient: f32, numerator: f32, denominator: f32) -> f32 {
    (damage * coefficient) * (numerator / denominator)
}

#[cfg(test)]
mod tests {
    use super::*;
    fn close(a: f32, b: f32) { assert!((a-b).abs() <= 2e-6 * b.abs().max(1.0), "{a} != {b}"); }
    #[test] fn native_aspect_knots() {
        for (x,y) in [(-216.0,0.25),(-108.0,0.5),(0.0,1.0),(108.0,1.1),(216.0,1.15)] { close(aspect(x,108.0,1.2,0.0),y); }
        close(aspect(-0.0,108.0,1.2,0.0),1.0);
        // Negative branch adds Antilimit; do not silently substitute another curve.
        close(aspect(-108.0,108.0,1.2,0.1),0.6);
    }
    #[test] fn native_damage_scale_has_no_six_exponent_cap() {
        for (x,y) in [(-80.0,1.0/256.0),(-10.0,0.5),(0.0,1.0),(10.0,2.0),(80.0,256.0)] { close(damage_scale(x,10.0),y); }
        close(attribute_factor(-23219.0,0.0001,true),0.2000039);
        close(attribute_factor(5850.0,0.0001,true),1.500039);
        close(attribute_factor(999999.0,0.0001,false),1.0);
    }
    #[test] fn converter_round_trip() {
        for c in [0.25,1.0,2.0,10.0] { close(normalize_hit(apply_converter(12.5,c),c),0.125); }
        close(transfer_damage(12.0,0.5,2.0,4.0),3.0);
        assert_eq!(validated_converter(None),1.0);
        assert_eq!(validated_converter(Some(0.0)),1.0);
        assert_eq!(validated_converter(Some(f32::NAN)),1.0);
    }
}


// Preview 14: recovered native RandomAspect arithmetic, including f32 rounding.
/// 0x1cc2744: native 31-bit LCG state transition.
#[inline]
pub fn native_rng_next(state: &mut u32) -> u32 {
    *state = state.wrapping_mul(1_103_515_245).wrapping_add(12_345) & 0x7fff_ffff;
    *state
}
/// 0x1d26f34: two successive draws, three divisions and one addition.
/// IEEE-754 rounding can produce exactly 1.0; do not silently clamp it here.
#[inline]
pub fn native_rng_unit(state: &mut u32) -> f32 {
    let r1 = native_rng_next(state) as f32;
    let r2 = native_rng_next(state) as f32;
    const DENOM: f32 = 2_147_483_648.0;
    r1 / DENOM + (r2 / DENOM) / DENOM
}
/// 0x1d2715c and 0x301ccf0: inclusive authored integer bounds.
/// Valid original ranges are small; preserve the rare upper+1 rounding case.
#[inline]
pub fn native_random_inclusive(state: &mut u32, lo: i32, hi: i32) -> i32 {
    let width = hi.wrapping_add(1).wrapping_sub(lo) as u32;
    lo.wrapping_add((native_rng_unit(state) * width as f32) as u32 as i32)
}
/// 0x301cdc0: add the integer offset to the level-dependent AspectScale.
#[inline]
pub fn random_aspect(base: i32, lo: i32, hi: i32, state: &mut u32) -> i32 {
    base.wrapping_add(native_random_inclusive(state, lo, hi))
}
/// Recovered aggregation arithmetic. The experimental battle adapter binds it
/// for resolved local round rules; full native fight-state semantics remain unresolved.
pub fn alignment_candidate(raw: f32, aligned: f32, weight: f32, shift: f32, minimum_branch: bool) -> f32 {
    let blended = aligned * weight + raw * (1.0 - weight);
    if minimum_branch { blended - shift } else { blended + shift }
}
/// 0x33b9ce0..0x33b9d2c. Caller must establish native applicability independently.
/// Threshold and actor filtering must occur BEFORE this transformation.
pub fn modified_align_delta(candidate: f32, range: f32, multiplier: f32, net_damage: f32) -> f32 {
    let q = multiplier.powf(-candidate / range);
    let v = (1.0 - (1.0 - net_damage) * q) / net_damage;
    range * (((v as f64).ln() / 2.0_f64.ln()) as f32)
}

#[cfg(test)]
mod preview14_tests {
    use super::*;
    #[test] fn original_rng_sequence() {
        let mut s=1;
        assert_eq!(native_rng_next(&mut s),1103527590);
        assert_eq!(native_rng_next(&mut s),377401575);
        assert_eq!(native_rng_next(&mut s),662824084);
        assert_eq!(native_rng_next(&mut s),1147902781);
    }
    #[test] fn two_draws_per_aspect() {
        let mut s=1; let result=random_aspect(55,-30,30,&mut s);
        assert_eq!(result,56); assert_eq!(s,377401575);
    }
    #[test] fn alignment_arithmetic() {
        assert_eq!(alignment_candidate(12.,4.,0.25,2.,true),8.);
        assert_eq!(alignment_candidate(12.,4.,0.25,2.,false),12.);
        assert!(modified_align_delta(0.,10.,1.4,0.3).abs()<0.00001);
        assert!((damage_scale(modified_align_delta(10.,10.,1.4,0.3),10.)-1.6666667).abs()<0.00001);
    }
}

/// Decoded rule selector from 0x314d3a4, 0x314d484 and 0x33b9e7c.
/// The native XML parser maps Eclipse="0" to 1, Eclipse="1" to 0,
/// and a missing Eclipse attribute to 2. Context booleans must come from
/// the original-equivalent fight state, not inferred from actor index.
#[derive(Clone, Copy, Debug, serde::Deserialize)]
pub struct AlignRule { pub priority: i32, pub weight: f32, pub shift: f32, pub eclipse_enum: u32 }
#[derive(Clone, Copy, Debug)]
pub struct AlignContext { pub minimum_branch: bool, pub eclipse_flag: bool, pub override_flag: bool }
#[derive(Clone, Copy, Debug)]
pub struct ModifiedAlign { pub threshold: f32, pub apply_to_player: bool, pub range: f32, pub multiplier: f32, pub net_damage: f32 }
#[derive(Clone, Copy, Debug)]
pub struct AlignTerm { pub attack: i32, pub shift: f32, pub target_attack: f32, pub modified: Option<ModifiedAlign> }
/// Native 0x339d8fc: explicit first defense entry wins even against a block.
/// Block and fallback names are settings, not hardcoded native constants.
pub fn defense_key<'a>(explicit_first: Option<&'a str>, blocked: bool,
    part: Option<&'a str>, block_key: &'a str, fallback: &'a str) -> &'a str {
    if let Some(key) = explicit_first { return key; }
    if blocked { return block_key; }
    part.filter(|key| !key.is_empty()).unwrap_or(fallback)
}
/// Native 0x33b991c chooses the defender's group in the minimum branch.
pub fn alignment_side<'a>(minimum_branch: bool, attacker: &'a [AlignRule], defender: &'a [AlignRule]) -> &'a [AlignRule] {
    if minimum_branch { defender } else { attacker }
}
/// Native 0x3027f88: the first multiplier is selected ONLY for role 1.
pub fn role_multiplier(role: u32, first: f32, second: f32) -> f32 {
    if role == 1 { first } else { second }
}
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct AggregateTrace { pub delta: f32, pub aligned_delta: f32, pub last_weight: f32, pub last_shift: f32 }
/// Native 0x33b97b4: resolved inputs and all three output references.
/// The final weight/shift are the last improved inner candidate's values,
/// not necessarily those belonging to the maximum outer delta.
pub fn aggregate_trace(terms: &[AlignTerm], defense: i32, target_defense: f32,
                        rules: &[AlignRule], ctx: AlignContext) -> AggregateTrace {
    let priority = rules.iter().map(|r| r.priority).max().unwrap_or(i32::MIN);
    let mut trace = AggregateTrace { delta: -f32::MAX, aligned_delta: 0.0-target_defense, last_weight: 0., last_shift: 0. };
    for t in terms {
        let raw = (t.shift + t.attack as f32) - defense as f32;
        let aligned = t.target_attack - target_defense;
        let mut selected = if ctx.minimum_branch { f32::MAX } else { -f32::MAX };
        for r in rules {
            if r.priority != priority { continue; }
            if !(r.eclipse_enum == 2 || r.eclipse_enum == if ctx.eclipse_flag { 0 } else { 1 } || ctx.override_flag) { continue; }
            let candidate = alignment_candidate(raw, aligned, r.weight, r.shift, ctx.minimum_branch);
            if (ctx.minimum_branch && candidate < selected) || (!ctx.minimum_branch && candidate > selected) {
                selected = candidate; trace.last_weight = r.weight; trace.last_shift = r.shift;
            }
        }
        if let Some(m) = t.modified {
            if selected >= m.threshold && m.apply_to_player == ctx.minimum_branch {
                selected = modified_align_delta(selected, m.range, m.multiplier, m.net_damage);
            }
        }
        if selected > trace.delta { trace.delta = selected; trace.aligned_delta = aligned; }
    }
    trace
}
pub fn aggregate_native(terms: &[AlignTerm], defense: i32, target_defense: f32,
                        rules: &[AlignRule], ctx: AlignContext) -> f32 {
    aggregate_trace(terms, defense, target_defense, rules, ctx).delta
}

/// The original model and fists fields are initialized to 1 (0x316fe24..0x316fe5c),
/// both attack-role slots to 1 (0x30260e8..0x3026134), and actor field to 1.
/// The pair of actor factors below is from 0x31cca0c..0x31ccb60.
#[derive(Clone,Copy,Debug)]
pub struct NativeHitContext{pub model:f32,pub fists:f32,pub role:f32,pub actor:f32}
impl Default for NativeHitContext{fn default()->Self{Self{model:1.,fists:1.,role:1.,actor:1.}}}
/// Native resistance-deficit accumulator. Requirements must be source-bound before use.
/// Slot 1 is weakened and slot 2 strengthened for each positive deficit; no change above threshold.
pub fn resistance_pair(requirements:&[(i32,i32)],range:f32)->(f32,f32){
 let(mut first,mut second)=(1.0f32,1.0f32);
 for &(current,required) in requirements{if current<required{let delta=(current-required) as f32;first*= (delta/range).exp2();second*=(-delta/range).exp2();}}
 (first,second)
}
/// Ordered scalar chain in GetTotalDamage (0x33a07ac..0x33a087c).
/// Inputs for unbound native object fields are explicit, not guessed here.
#[derive(Clone, Copy, Debug)]
pub struct HitFactors {
    pub base: f32, pub extra_base: f32, pub ratio: f32, pub block: f32,
    pub critical: f32, pub attribute: f32, pub model_factor: f32,
    pub fists_factor: Option<f32>, pub role_factor: f32, pub actor_factor: f32,
    pub converter: f32,
}
pub fn ordered_hit(f: HitFactors) -> f32 {
    let mut v = f.base + f.extra_base;
    v = f.ratio * v;
    v = f.block * v;
    v = f.critical * v;
    v = f.attribute * v;
    v = (v * f.model_factor).max(0.0);
    if let Some(x) = f.fists_factor { v = x * v; }
    v *= f.role_factor;
    v *= f.actor_factor;
    v * f.converter
}

#[cfg(test)]
mod recovered_aggregation_tests {
    use super::*;
    #[test] fn priority_before_eclipse_filter() {
        let t = [AlignTerm { attack: 30, shift: 0., target_attack: 12., modified: None }];
        let r = [AlignRule { priority: 1, weight: 1., shift: 0., eclipse_enum: 1 }, AlignRule { priority: 0, weight: 0., shift: 0., eclipse_enum: 2 }];
        let ctx = AlignContext { minimum_branch: true, eclipse_flag: true, override_flag: false };
        assert_eq!(aggregate_native(&t, 10, 12., &r, ctx), f32::MAX);
        assert_eq!(aggregate_native(&t, 10, 12., &r, AlignContext { override_flag: true, ..ctx }), 0.);
    }
    #[test] fn native_max_of_per_term_minima() {
        let t = [AlignTerm { attack: 20, shift: 2., target_attack: 12., modified: None }, AlignTerm { attack: 25, shift: 0., target_attack: 0., modified: None }];
        let r = [AlignRule { priority: 0, weight: 0., shift: 0., eclipse_enum: 2 }, AlignRule { priority: 0, weight: 0.5, shift: 2., eclipse_enum: 2 }];
        let ctx = AlignContext { minimum_branch: true, eclipse_flag: false, override_flag: false };
        assert_eq!(aggregate_native(&t, 10, 12., &r, ctx), 4.);
        assert_eq!(aggregate_native(&t, 10, 12., &r, AlignContext { minimum_branch: false, ..ctx }), 15.);
    }
    #[test] fn native_ordered_product() {
        let f = HitFactors { base: 5., extra_base: 1., ratio: 2., block: 0.25, critical: 1.5, attribute: 2., model_factor: 1., fists_factor: Some(0.5), role_factor: 1., actor_factor: 1., converter: 2. };
        assert_eq!(ordered_hit(f), 9.);
    }
}

/// GetTotalDamage 0x33a06c8..0x33a06f0 and 0x33a077c..0x33a0784.
/// Unlike the other exponential attributes, DamageFactor has a signed maximum.
/// Parser 0x338c9f4 supplies 20000 when MaxValue is absent.
#[inline]
pub fn damage_attribute_factor(attribute: i32, base: f32, maximum: f32) -> f32 {
    // FCVTZS plus the explicit +infinity special case in the original.
    let max_i = if maximum == f32::INFINITY { i32::MIN } else { maximum as i32 };
    ((attribute.min(max_i) as f32) * base).exp2()
}

/// GetTotalDamage 0x33a0520..0x33a060c: early RaidChargeDamage branch.
/// Only call after verifying the native attack tag and warrior class predicate.
pub fn raid_charge_damage(value: i32, special_shift: Option<i32>) -> f32 {
    value.wrapping_add(special_shift.unwrap_or(0)) as f32
}

/// 0x33a0888..0x33a0980: special-mode clamp/add/clamp, after converter.
/// The original role predicate and mode flag must be resolved by the caller.
pub fn special_damage_adjust(value: f32, active: bool, lower: f32, shift: f32, upper: f32) -> f32 {
    if !active { return value; }
    let v = if value < lower { lower } else { value };
    let v = v + shift;
    if v > upper { upper } else { v }
}

#[cfg(test)]
mod additional_native_tests {
    use super::*;
    #[test] fn damage_factor_has_native_signed_cap() {
        assert_eq!(damage_attribute_factor(20000,0.0001,20000.),4.);
        assert_eq!(damage_attribute_factor(90000,0.0001,20000.),4.);
        assert_eq!(damage_attribute_factor(-10000,0.0001,20000.),0.5);
        assert_eq!(damage_attribute_factor(0,0.0001,f32::INFINITY),0.);
    }
    #[test] fn special_adjustment_order() {
        assert_eq!(special_damage_adjust(1.,true,5.,3.,100.),8.);
        assert_eq!(special_damage_adjust(99.,true,5.,3.,100.),100.);
        assert_eq!(special_damage_adjust(1.,false,5.,3.,100.),1.);
        assert_eq!(raid_charge_damage(i32::MAX,Some(1)),i32::MIN as f32);
        assert_eq!(raid_charge_damage(12,Some(3)),15.);
    }
}

#[cfg(test)]
mod deep_native_tests {
    use super::*;
    #[test] fn defense_order() {
        assert_eq!(defense_key(Some("HeadDefense"),true,Some("BodyDefense"),"BodyDefense","BodyDefense"),"HeadDefense");
        assert_eq!(defense_key(None,true,Some("HeadDefense"),"BodyDefense","BodyDefense"),"BodyDefense");
        assert_eq!(defense_key(None,false,Some("HeadDefense"),"BodyDefense","BodyDefense"),"HeadDefense");
        assert_eq!(defense_key(None,false,Some(""),"BodyDefense","BodyDefense"),"BodyDefense");
    }
    #[test] fn role_side() {
        let a=[AlignRule{priority:1,weight:0.,shift:0.,eclipse_enum:2}];
        let b=[AlignRule{priority:2,weight:1.,shift:0.,eclipse_enum:2}];
        assert_eq!(alignment_side(true,&a,&b)[0].priority,2);
        assert_eq!(alignment_side(false,&a,&b)[0].priority,1);
        assert_eq!(role_multiplier(1,2.,3.),2.); assert_eq!(role_multiplier(2,2.,3.),3.);
        assert_eq!(role_multiplier(0,2.,3.),3.);
    }
    #[test] fn trace_diagnostics_not_outer_winner() {
        let rules=[AlignRule{priority:1,weight:0.,shift:0.,eclipse_enum:2},AlignRule{priority:1,weight:1.,shift:0.,eclipse_enum:2}];
        let terms=[AlignTerm{attack:30,shift:0.,target_attack:5.,modified:None},AlignTerm{attack:1,shift:0.,target_attack:15.,modified:None}];
        let ctx=AlignContext{minimum_branch:false,eclipse_flag:false,override_flag:false};
        let t=aggregate_trace(&terms,0,0.,&rules,ctx);
        assert_eq!(t,AggregateTrace{delta:30.,aligned_delta:5.,last_weight:1.,last_shift:0.});
        assert_eq!(aggregate_trace(&[],0,5.,&rules,ctx),AggregateTrace{delta:-f32::MAX,aligned_delta:-5.,last_weight:0.,last_shift:0.});
    }
}

/// 0x33a0888..0x33a0980: special adjustment applies to the actor or its parent
/// in role 1, and only if the original mode flag is enabled.
pub fn special_adjustment_enabled(actor_role_one: bool, parent_role_one: bool, mode_enabled: bool) -> bool {
    (actor_role_one || parent_role_one) && mode_enabled
}
/// Native 0x33a0984..0x33a09f4: this is a diagnostic range check, NOT a clamp.
/// The original returns the stored value after the diagnostic call.
/// The port may retain its own explicitly separate safety policy.
pub fn damage_range_diagnostic(value: f32) -> bool {
    !(value >= 0.0 && value <= 100000.0)
}

#[cfg(test)]mod resistance_native_tests{use super::*;#[test]fn deficit_pair(){assert_eq!(resistance_pair(&[],500.),(1.,1.));assert_eq!(resistance_pair(&[(500,1000),(1000,1000),(1200,1000)],500.),(0.5,2.));assert_eq!(resistance_pair(&[(0,500),(0,500)],500.),(0.25,4.));}}

/// 0x342d8bc / 0x342ddb8: two guarded role-slot values. Reset clears both flags.
/// Tag-4 selector recovered; actual repeat consumer not yet bound.
#[derive(Clone,Copy,Debug)]
pub struct NativeRoleSlot{factor:f32,repeat:f32,factor_set:bool,repeat_set:bool}
impl Default for NativeRoleSlot{fn default()->Self{Self{factor:1.,repeat:1.,factor_set:false,repeat_set:false}}}
impl NativeRoleSlot{
 pub fn apply(&mut self,factor:f32,repeat:f32)->bool{if self.factor_set||self.repeat_set{return false;}self.factor=factor;self.repeat=repeat;self.factor_set=true;self.repeat_set=true;true}
 pub fn reset(&mut self){*self=Self::default();}
 pub fn values(&self)->(f32,f32){(self.factor,self.repeat)}
}
#[cfg(test)]mod phase_controller_tests{use super::*;#[test]fn guarded_role_slot(){let mut s=NativeRoleSlot::default();assert_eq!(s.values(),(1.,1.));assert!(s.apply(2.,0.5));assert!(!s.apply(3.,4.));assert_eq!(s.values(),(2.,0.5));s.reset();assert_eq!(s.values(),(1.,1.));assert!(s.apply(3.,4.));}}

/// 0x342da2c / 0x3027f88: only controller tag 4 selects a guarded
/// role slot. Original XML does not author these controllers in local fights.
/// Do not activate arbitrary modifiers for the offline port.
pub fn native_role_slot_index(role:i32)->usize{if role==1{0}else{1}}
pub fn guarded_controller_apply(tag:i32,role:i32,slots:&mut [NativeRoleSlot;2],factor:f32,repeat:f32)->bool{
 if tag!=4{return false;}slots[native_role_slot_index(role)].apply(factor,repeat)
}
#[cfg(test)]mod dynamic_condition_tests{use super::*;#[test]fn native_tag_and_slot(){let mut s=[NativeRoleSlot::default();2];assert!(!guarded_controller_apply(3,1,&mut s,2.,3.));assert!(guarded_controller_apply(4,1,&mut s,2.,3.));assert!(!guarded_controller_apply(4,1,&mut s,4.,5.));assert!(guarded_controller_apply(4,2,&mut s,4.,5.));assert_eq!(s[0].values(),(2.,3.));assert_eq!(s[1].values(),(4.,5.));s[0].reset();assert!(guarded_controller_apply(4,1,&mut s,6.,7.));}}

/// Reset only the selected, fully initialized pair; 0x342df78 guard.
pub fn guarded_controller_reset(role:i32,slots:&mut [NativeRoleSlot;2])->bool{
 let s=&mut slots[native_role_slot_index(role)];
 if !s.factor_set||!s.repeat_set{return false;}s.reset();true
}
#[cfg(test)]mod dynamic_reset_tests{use super::*;#[test]fn reset_guard(){let mut s=[NativeRoleSlot::default();2];assert!(!guarded_controller_reset(1,&mut s));assert!(guarded_controller_apply(4,1,&mut s,2.,3.));assert!(guarded_controller_apply(4,2,&mut s,4.,5.));assert!(guarded_controller_reset(1,&mut s));assert_eq!(s[1].values(),(4.,5.));assert!(!guarded_controller_reset(1,&mut s));}}
