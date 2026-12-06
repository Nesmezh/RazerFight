//! Verified subset of GFPBHHBHBMA, original ARM64 IL2CPP metadata v31.
//! 0x31d0248 constructs key records 1..=150.
//! 0x31d0cf8 accepts a new down, resets +0x38, appends to +0x28/+0x10,
//! and trims that list to two. 0x31d0498 clears the physical flag and
//! appends eligible held-key releases to snapshot +0x20.
//! 0x31d09f0 checks counters before incrementing them.
//! 0x31d07c4 / 0x328e430 copy the current snapshot into a separate read buffer.
//! 0x31d0e58 clears both snapshot transient fields, live recent keys and physical flags.
//! This is NOT a complete CMOEHGCMIHD snapshot or Move-condition evaluator.
//! Do not bind to a simulation frequency before verifying the native caller.

pub const GENERAL_RESET: u32 = 30;
pub const SEQUENCE_RESET: u32 = 15;
// GFPBHHBHBMA.PIDPFINMDOG, verified in metadata v31.
// Fifteen native ticks correspond to this declared interval; the
// existing Rust port advances combat on a 60 Hz fixed schedule.
pub const SOURCE_SEQUENCE_SECONDS: f32 = 0.25;
pub const KEY_COUNT: usize = 150;
pub const CONDITIONAL_DIRECTION_TABLE: [u8; 8] = [5,6,7,8,1,2,3,4];
/// DCDACBJIFGB/GLEOEJANKIC, 0x328e328/0x328e354.
/// Raw table at 0xd0d76c, SHA256 ef81efe63901d49b9b880d467f6991e6d6fd3a845a035518102442b886317311.
/// 0x77 excludes the fourth entry (key 5); do not apply that entry.
pub const SNAPSHOT_MIRROR_MASK:u8=0x77;
pub const SNAPSHOT_MIRROR_TABLE:[u8;7]=[8,7,6,8,4,3,2];
pub fn snapshot_direction(key:u8,negative:bool)->u8{
    if negative&&(2..=8).contains(&key){
        let i=usize::from(key-2);
        if SNAPSHOT_MIRROR_MASK&(1u8<<i)!=0{return SNAPSHOT_MIRROR_TABLE[i]}
    }
    key
}

#[derive(Debug, Default, PartialEq, Eq)]
pub struct Reset {
    /// Native call to CMOEHGCMIHD.BCDGMAJIHMI: clear held, released and mode.
    pub general: bool,
    pub sequence: bool,
}

/// CMOEHGCMIHD.JHNMJNMKHGE discriminants. The source recomputes
/// this on a newly accepted press, not on every held input.
#[derive(Clone,Copy,Debug,Default,PartialEq,Eq)]
pub enum SequenceMode { #[default] Both=0, Sequence=1 }
/// Native snapshot lists: ordered +0x10, held +0x18,
/// released +0x20 and mode +0x28. The condition interpreter and
/// event dispatch consumers still need a separate migration.
#[derive(Clone,Debug,Default,PartialEq,Eq)]
pub struct Snapshot {
    pub recent: Vec<u8>,
    pub held: Vec<u8>,
    pub released: Vec<u8>,
    pub mode: SequenceMode,
}
/// CMOEHGCMIHD.GIOMENHMNEH<int>, 0x1e2fa50, SHA256
/// ffe3d37e52a6e551c1aa5697b92bb12c42bc801d71e7047ebfb3af31ab2a5102.
/// The native algorithm checks the length then consumes a separate
/// unused matching index for each required element. Order is irrelevant,
/// multiplicity is not. Do not substitute set inclusion or vector equality.
pub fn native_list_contains(actual:&[u8],required:&[u8])->bool{
    if required.len()>actual.len(){return false}
    let mut consumed=vec![false;actual.len()];
    for wanted in required {
        let Some(i)=actual.iter().enumerate().position(|(i,k)|!consumed[i]&&k==wanted)else{return false};
        consumed[i]=true;
    }
    true
}
impl Snapshot {
    /// AIHNJDFAJMK (0x328ec08) invokes FKDPFFJKGBC three times.
    /// The wrapper swaps its two arguments before calling GIOMENHMNEH:
    /// the condition's required lists must be contained in the input.
    /// Mode is not compared by this specific native function.
    pub fn contains_required(&self,required:&Snapshot)->bool{
        native_list_contains(&self.recent,&required.recent)
        && native_list_contains(&self.held,&required.held)
        && native_list_contains(&self.released,&required.released)
    }
    /// LKGHJMAEKCL.HGMAFEPKKGB (0x330c0f4) condition variant:
    /// compare the three lists if the boolean argument is true;
    /// otherwise use true, then XOR with the condition's +0x24 flag.
    /// The XML constructor and other overload remain separate tasks.
    pub fn matches_condition(&self,required:&Snapshot,compare:bool,negated:bool)->bool{
        (!compare||self.contains_required(required))^negated
    }
    /// Restricted two-identical-key subset used by the existing live
    /// directional gestures. Other XML conditions use KeyCondition.
    pub fn has_double_recent(&self,key:u8)->bool{
        native_list_contains(&self.recent,&[key,key])
    }
    /// BCDGMAJIHMI (0x328dc38). The ordered recent list is retained.
    fn clear_transient(&mut self) {
        self.held.clear();
        self.released.clear();
        self.mode=SequenceMode::Both;
    }
    /// FMOBOOKJHGF, 0x328dca0: explicitly recompute mode from
    /// current recent/held lists. Not called on each fixed tick.
    pub fn classify(&mut self) {
        self.mode = if self.recent.len()==1 || self.recent.iter().any(|k|self.held.contains(k)) {
            SequenceMode::Both
        } else { SequenceMode::Sequence };
    }
    /// DCDACBJIFGB tests the sign bit of its integer argument.
    /// Preserve order, duplicates and mode; remap all three lists.
    pub fn oriented(&self,orientation:i32)->Self{
        let mut out=self.clone();
        if orientation<0{
            for list in [&mut out.held,&mut out.recent,&mut out.released]{
                for key in list{*key=snapshot_direction(*key,true);}
            }
        }
        out
    }
}
/// Three list destinations written by LKGHJMAEKCL (0x330c138).
/// Exact metadata v31 literals verified by audit 47560668168.
#[derive(Clone,Copy,Debug,PartialEq,Eq)]
pub enum KeyList { Recent, Held, Released }
impl KeyList {
    /// Unknown or missing PressType is ignored by the native constructor.
    pub fn from_xml(value:&str)->Option<Self>{
        match value {
            "Tap"=>Some(Self::Recent),
            "Hold"=>Some(Self::Held),
            "Release"=>Some(Self::Released),
            _=>None,
        }
    }
}
/// BLDKGFDPPIJ.CEPBMJEECNN (0x3337a58), dictionary writes
/// 0x33381b8..0x33383c0; KEY_TYPE lookup at 0x33385d4.
/// Audit 47560668168 resolved both string tokens and ARM64 w2 values.
/// The original lookup returns zero for unknown names, including "".
pub fn native_xml_key_id(name:&str)->u8{
    match name {
        "Up"=>1,"Up-Forward"=>2,"Forward"=>3,"Down-Forward"=>4,
        "Down"=>5,"Down-Back"=>6,"Back"=>7,"Up-Back"=>8,
        "Punch"=>9,"Kick"=>10,"Ranged"=>11,"Magic"=>12,
        "RaidCharge"=>13,"Super"=>14,
        _=>0,
    }
}
/// Constructor snapshots at condition offsets +0x28 and +0x30.
#[derive(Clone,Debug,PartialEq,Eq)]
pub struct KeyCondition {
    pub normal:Snapshot,
    pub mirrored:Snapshot,
    pub negated:bool,
}
impl KeyCondition {
    /// Parsed (Type, PressType) attributes, in source child order.
    /// Missing attributes are represented by the native default "".
    /// An unknown key name with a recognized PressType retains ID 0;
    /// an unknown PressType appends nothing. Do not normalize spellings.
    pub fn from_xml_keys(keys:&[(&str,&str)],negated:bool)->Self{
        let decoded:Vec<_>=keys.iter().filter_map(|&(name,press)|
            KeyList::from_xml(press).map(|list|(native_xml_key_id(name),list))).collect();
        Self::from_native_keys(&decoded,negated)
    }
    /// Build the native condition from decoded key/list pairs, preserving
    /// order and duplicates. 0x330c5ec recomputes mode and 0x330c650
    /// mirrors a clone with orientation -1.
    pub fn from_native_keys(keys:&[(u8,KeyList)],negated:bool)->Self{
        let mut normal=Snapshot::default();
        for &(key,list) in keys {
            match list{
                KeyList::Recent=>normal.recent.push(key),
                KeyList::Held=>normal.held.push(key),
                KeyList::Released=>normal.released.push(key),
            }
        }
        normal.classify();
        let mirrored=normal.oriented(-1);
        Self{normal,mirrored,negated}
    }
    /// HGMAFEPKKGB(HEJIMFJIGDE), 0x330c7e8:
    /// snapshot +0x2c set OR context +0xb4 positive selects +0x28;
    /// otherwise select the mirrored condition +0x30. Context +0xd8
    /// is the compare-enable flag; +0x24 negates the final result.
    /// Keep the native flags explicit rather than conflating them with
    /// a guessed touch-orientation or Tap/Hold setting.
    pub fn matches_context(&self,input:&Snapshot,input_flag_2c:bool,
        context_b4:i32,compare_d8:bool)->bool{
        let required=if input_flag_2c||context_b4>0{&self.normal}else{&self.mirrored};
        input.matches_condition(required,compare_d8,self.negated)
    }
}
/// GFPBHHBHBMA.DDONPBJDBIP / FFCKHMFCBFD call native event
/// dispatcher 0x2210fd4 with kind 0 / 1 and snapshot +0x28.
/// An owned Rust payload preserves the event-time state across callbacks.
#[derive(Clone,Copy,Debug,PartialEq,Eq)]
#[repr(u8)]
pub enum KeyEventKind { Pressed=0, Released=1 }
#[derive(Clone,Debug,PartialEq,Eq)]
pub struct KeyEvent {
    pub kind:KeyEventKind,
    pub key:u8,
    pub snapshot:Snapshot,
}
/// Key-only candidates verified against original moves.xml by audit
/// 47561431124. The exact equipment, perk and interval rules still
/// belong to the move selector, not to the physical key adapter.
#[derive(Clone,Copy,Debug,PartialEq,Eq)]
pub enum DirectionalAttack { Upper, Low, Spin, Heavy, FrontKick }
pub fn source_directional_attack(event:&KeyEvent,facing:i32)->Option<DirectionalAttack>{
    if event.kind!=KeyEventKind::Pressed||!matches!(facing,1|-1){return None}
    let candidates:&[(&str,DirectionalAttack)]=match event.key{
        9=>&[("Up",DirectionalAttack::Upper),("Down",DirectionalAttack::Low),
            ("Back",DirectionalAttack::Spin),("Forward",DirectionalAttack::Heavy)],
        10=>&[("Forward",DirectionalAttack::FrontKick)],
        _=>return None,
    };
    let button=if event.key==9{"Punch"}else{"Kick"};
    let mut matched=candidates.iter().filter(|(direction,_)|
        KeyCondition::from_xml_keys(&[(button,"Tap"),(*direction,"Hold")],false)
          .matches_context(&event.snapshot,false,facing,true));
    let (_,action)=matched.next()?;
    // Do not invent a tie-break for conflicting held directions.
    if matched.next().is_some(){None}else{Some(*action)}
}
#[derive(Clone,Copy,Debug,PartialEq,Eq)]
pub enum AdvancedAttack { DoubleSweep, DoubleJumpKick, TwoFootJumpKick, ElbowStrike, BackFlipKick }
impl AdvancedAttack {
    pub fn source_name(self)->&'static str{
        match self{
            Self::DoubleSweep=>"DoubleSweep",Self::DoubleJumpKick=>"DoubleJumpKick",
            Self::TwoFootJumpKick=>"TwoFootJumpKick",Self::ElbowStrike=>"ElbowStrike",
            Self::BackFlipKick=>"BackFlipKick",
        }
    }
    pub fn source_perk(self)->&'static str{
        match self{
            Self::DoubleSweep=>"PERK_DOUBLE_SWEEP",Self::DoubleJumpKick=>"PERK_DOUBLE_JUMP_KICK",
            Self::TwoFootJumpKick=>"PERK_TWO_FOOT_JUMP_KICK",Self::ElbowStrike=>"PERK_ELBOW_STRIKE",
            Self::BackFlipKick=>"PERK_BACK_FLIP_KICK",
        }
    }
    pub fn source_priority(self)->i32{
        if self==Self::ElbowStrike{120}else{130}
    }
    pub fn direction_template(self)->&'static str{
        match self{
            Self::DoubleSweep=>"Down",Self::DoubleJumpKick=>"Up",
            Self::TwoFootJumpKick=>"DownForward",Self::ElbowStrike=>"DownBack",
            Self::BackFlipKick=>"UpBack",
        }
    }
    /// Exact local Conditions/Locks from audit 47562331343, excluding
    /// Keys (evaluated separately) and any further template resolution.
    /// The caller must provide actual native-equivalent membership,
    /// ownership, skeleton, interval and modifier predicates.
    pub fn admits(self,c:&AdvancedAttackContext<'_>)->bool{
        let has=|name:&str|c.current_animation_tags.contains(&name);
        let same=c.current_move==self.source_name();
        c.owned_perks.contains(&self.source_perk())&&c.skeleton_is_source_type
            &&(self==Self::ElbowStrike||!c.gatekeeper)
            &&(has("1key")||(self!=Self::ElbowStrike&&has("2key"))||!c.semi_uninterrupt)
            &&(has(self.direction_template())||!c.semi_uninterrupt)
            &&!c.uninterrupt&&c.round_is_fight
            &&!(same&&c.semi_uninterrupt)&&!has("Physical")
            &&!c.mod_titan&&!c.mod_no_move
    }
}
/// Explicit predicate inputs, not guesses derived from the coarse Move
/// enum, timer, AI distance or a list of imported animation assets.
/// Live player ownership and complete template membership remain open.
pub struct AdvancedAttackContext<'a>{
    pub owned_perks:&'a [&'a str],
    pub skeleton_is_source_type:bool,
    pub gatekeeper:bool,
    pub current_animation_tags:&'a [&'a str],
    pub current_move:&'a str,
    pub semi_uninterrupt:bool,
    pub uninterrupt:bool,
    pub round_is_fight:bool,
    pub mod_titan:bool,
    pub mod_no_move:bool,
}
/// Refuse to manufacture an unlocked context from missing live evidence.
    /// Skeleton identity and the active round phase must be supplied by
    /// the original-equivalent actor/session binding, not assumed.
impl<'a> AdvancedAttackContext<'a>{
    pub fn from_verified_state(
        owned_perks:&'a [&'a str], skeleton:Option<bool>, gatekeeper:bool,
        tags:&'a [&'a str], current_move:&'a str, locks:Option<(bool,bool)>,
        round_is_fight:Option<bool>, mod_titan:bool, mod_no_move:bool,
    )->Option<Self>{
        let (semi_uninterrupt,uninterrupt)=locks?;
        Some(Self{owned_perks,skeleton_is_source_type:skeleton?,gatekeeper,
            current_animation_tags:tags,current_move,semi_uninterrupt,uninterrupt,
            round_is_fight:round_is_fight?,mod_titan,mod_no_move})
    }
}
/// Evaluate Keys then all recovered local predicates. Preserve every
/// highest-priority tie instead of inventing a native tie-break.
pub fn source_advanced_eligible(event:&KeyEvent,facing:i32,c:&AdvancedAttackContext<'_>)->Vec<AdvancedAttack>{
    let mut candidates=source_advanced_attack_candidates(event,facing);
    candidates.retain(|a|a.admits(c));
    candidates.sort_by_key(|a|std::cmp::Reverse(a.source_priority()));
    candidates
}
/// Source XML order and priorities from COMBAT_KEY_GROUP, audit
/// 47567879775. These are Keys candidates, not an eligibility ranking:
/// LowKick/TitanLowKick/SuckerKick can match a DoubleSweep snapshot too.
#[derive(Clone,Copy,Debug,PartialEq,Eq)]
pub enum DownKickCandidate { Sweep, DoubleSweep, LowKick, TitanLowKick, SuckerKick }
impl DownKickCandidate {
    pub fn source_name(self)->&'static str{
        match self{
            Self::Sweep=>"Sweep",Self::DoubleSweep=>"DoubleSweep",
            Self::LowKick=>"LowKick",Self::TitanLowKick=>"TitanLowKick",Self::SuckerKick=>"SuckerKick",
        }
    }
    /// All five authored rows omit NoAnimation; their named templates
    /// are empty declarations (audit 47580225405). Native loader defaults
    /// the missing attribute to false (0x33478bc -> 0x33478c4).
    pub fn source_no_animation(self)->bool{
        match self{
            Self::Sweep|Self::DoubleSweep|Self::LowKick|Self::TitanLowKick|Self::SuckerKick=>false,
        }
    }
    pub fn source_priority(self)->i32{
        match self{
            Self::Sweep=>120,Self::DoubleSweep=>130,Self::LowKick|Self::TitanLowKick=>160,
            Self::SuckerKick=>165,
        }
    }
}
/// Source Conditions and Locks for the five down-kick rows. Distances
/// are native X distances from Me/Pivot, not actor-to-actor distance.
/// Enemy membership and Titan weapon subtype are tri-state: missing
/// evidence must not become a negative predicate.
pub struct DownKickContext<'a>{
    pub local:AdvancedAttackContext<'a>,
    pub titan_giant_sword:Option<bool>,
    pub enemy_pivot_x:Option<f32>,
    pub enemy_nodes_x:[Option<f32>;6],
    pub enemy_fall_or_physical:Option<bool>,
}
fn source_and(a:Option<bool>,b:Option<bool>)->Option<bool>{
    match (a,b){(Some(false),_)|(_,Some(false))=>Some(false),
        (Some(true),Some(true))=>Some(true),_=>None}
}
fn source_any_distance(values:&[Option<f32>],limit:f32)->Option<bool>{
    let mut unknown=false;
    for value in values{
        match value.filter(|v|v.is_finite()&&*v>=0.){
            Some(v) if v<=limit=>return Some(true),
            Some(_)=>{},None=>unknown=true,
        }
    }
    if unknown{None}else{Some(false)}
}
impl DownKickCandidate{
    /// Exact direct predicates in the original five XML rows, excluding
    /// further inherited template rules and final runtime move admission.
    pub fn eligibility(self,c:&DownKickContext<'_>)->Option<bool>{
        use DownKickCandidate::*;
        let l=&c.local;
        if self==DoubleSweep{return Some(AdvancedAttack::DoubleSweep.admits(l))}
        let has=|name:&str|l.current_animation_tags.contains(&name);
        let shared=l.skeleton_is_source_type&&l.round_is_fight&&!l.uninterrupt
            &&!has("Physical")&&(!l.semi_uninterrupt||
                (has("1key")&&has("Down")&&l.current_move!=self.source_name()));
        if !shared{return Some(false)}
        // TitanLowKick has a distinct weapon lock and no MOD_TITAN,
        // MOD_NO_MOVE or Gatekeeper predicates in its direct row.
        if self==TitanLowKick{return c.titan_giant_sword}
        if l.gatekeeper||l.mod_titan||l.mod_no_move{return Some(false)}
        match self{
            Sweep=>Some(true),
            LowKick=>source_any_distance(&[c.enemy_pivot_x],100.),
            SuckerKick=>source_and(source_any_distance(&c.enemy_nodes_x,110.),
                                  c.enemy_fall_or_physical),
            _=>unreachable!(),
        }
    }
}
/// A unique winner is safe only when every unresolved competitor has
/// strictly lower priority. Equal priorities are deliberately unresolved.
#[derive(Clone,Copy,Debug,PartialEq,Eq)]
pub enum DownKickSelection{None,Unique(DownKickCandidate),Unresolved}
/// Verified native group insertion (0x34709d0, audit 47579080106):
/// compare against the first member, reject a lower value, clear on
/// a higher value, append on equality. Preserve insertion order.
/// XML Priority is stored at +0x34 by 0x3346df8 (audit 47579459399).
/// Final player tie choice remains unverified.
fn insert_native_max_group<T>(group:&mut Vec<(T,i32)>,candidate:T,value:i32){
    let previous=group.first().map_or(0,|(_,v)|*v);
    if value<previous{return}
    if value>previous{group.clear();}
    group.push((candidate,value));
}
/// The native dispatcher at 0x346ebd4..0x346ebe4 uses NoAnimation
/// (+0x9d) to select one of two independent maximum-priority lists.
/// This is only the grouping step, not the subsequent event-specific
/// side effects or random selection (audit 47579934709).
fn insert_native_partition<T>(groups:&mut [Vec<(T,i32)>;2],candidate:T,
                              priority:i32,no_animation:bool){
    insert_native_max_group(&mut groups[usize::from(no_animation)],candidate,priority);
}
/// Candidate collection at 0x346ea3c (audit 47580478257).
/// The third list is independent of the two maximum-priority groups.
/// A candidate can be present in both its maximum group and this list.
/// The event flag's gameplay meaning is deliberately left unnamed.
pub struct NativeCandidateGroups<T>{
    pub maxima:[Vec<(T,i32)>;2],
    additional:Vec<T>,
    additional_unresolved:bool,
}
impl<T:Copy> NativeCandidateGroups<T>{
    pub fn new()->Self{
        Self{maxima:[Vec::new(),Vec::new()],additional:Vec::new(),
             additional_unresolved:false}
    }
    /// None means the source event flag is not available in this context.
    /// The second pass bypasses the extra-list admission check.
    pub fn insert(&mut self,candidate:T,priority:i32,no_animation:bool,
                  event_flag:Option<bool>,second_pass:bool){
        if !second_pass&&!no_animation{
            match event_flag{
                Some(true)=>self.additional.push(candidate),
                Some(false)=>{},
                None=>self.additional_unresolved=true,
            }
        }
        insert_native_partition(&mut self.maxima,candidate,priority,no_animation);
    }
    /// 0x346ec78..0x346ed34: only a nonempty additional list reaches
    /// the next handler; append the selected animated candidate if any.
    /// Do not deduplicate: the original list append can repeat it.
    /// Unknown event flags must not be interpreted as false.
    pub fn additional_for_handler(mut self,selected_animated:Option<T>)->Option<Vec<T>>{
        if self.additional_unresolved{return None}
        if !self.additional.is_empty(){
            if let Some(selected)=selected_animated{self.additional.push(selected);}
        }
        Some(self.additional)
    }
}
/// First stage of 0x346f4a0. The dependency list at movement +0x160
/// excludes a candidate if any movement in the working list is found
/// in that dependency list (0x33f3068 compares pointer identity).
/// The original writes the retained prefix in-place, then truncates.
/// Later comparisons therefore see earlier prefix writes, not a snapshot.
/// The callback supplies the original membership predicate; unknown
/// evidence cannot be treated as an empty dependency list.
pub fn native_additional_dependency_filter<T:Copy>(
    mut candidates:Vec<T>,mut dependency_contains:impl FnMut(T,T)->Option<bool>,
)->Option<Vec<T>>{
    let mut write=0;
    for read in 0..candidates.len(){
        let candidate=candidates[read];
        let mut rejected=false;
        let mut unknown=false;
        for &other in &candidates{
            match dependency_contains(candidate,other){
                Some(true)=>{rejected=true;break;}
                Some(false)=>{},
                None=>unknown=true,
            }
        }
        if rejected{continue}
        if unknown{return None}
        candidates[write]=candidate;
        write+=1;
    }
    candidates.truncate(write);
    Some(candidates)
}
/// 0x346fab4 maps the signed result of 0x302b188 back to the
/// original candidate list. Negative/out-of-range indices return null.
/// The scoring function itself is not replaced with a Rust guess.
pub fn native_additional_selected_index<T:Copy>(candidates:&[T],index:i32)->Option<T>{
    usize::try_from(index).ok().and_then(|i|candidates.get(i)).copied()
}
/// Verified event producer 0x346d1bc, audit 47581306662.
/// KeyPressed has two distinct entry points with different flag values.
/// Do not infer which entry point the player uses merely from the code 2.
#[derive(Clone,Copy,Debug,PartialEq,Eq)]
pub enum NativeEventProducerPath{
    KeyPressedDefault,KeyPressedAlternate,KeyReleased,
    AnimationStart,AnimationEnd,AnimationInterrupted,
    IntervalStart,IntervalEnd,EveryFrame,
}
#[derive(Clone,Copy,Debug,PartialEq,Eq)]
pub struct NativeEventRoute{
    pub code:u8,
    pub event_flag:bool,
    pub interval_end_queue:bool,
}
impl NativeEventProducerPath{
    pub fn route(self)->NativeEventRoute{
        use NativeEventProducerPath::*;
        let (code,event_flag)=match self{
            KeyPressedDefault=>(2,false),KeyPressedAlternate=>(2,true),
            KeyReleased=>(3,false),AnimationStart=>(9,false),
            AnimationEnd=>(10,false),AnimationInterrupted=>(11,false),
            IntervalStart=>(12,false),IntervalEnd=>(13,false),EveryFrame=>(14,false),
        };
        NativeEventRoute{code,event_flag,interval_end_queue:code==13}
    }
}
/// Verified two-pass weight traversal at 0x3579c2c. The caller must
/// supply original score and draw semantics; None means missing evidence.
/// A missing candidate uses the original fallback when available.
/// The returned index counts effective non-null candidates, not null rows.
/// Some(-1) is the original no-selection return, distinct from unknown.
/// No clamping, sorting, normalization or substitute RNG is performed.
pub fn native_weighted_candidate_index<T:Copy>(
    candidates:&[Option<T>],fallback:Option<T>,
    mut score:impl FnMut(T)->Option<f32>,mut draw:impl FnMut(f32)->Option<f32>,
)->Option<i32>{
    let mut total=0.0_f32;
    for &candidate in candidates{
        if let Some(value)=candidate.or(fallback){total+=score(value)?;}
    }
    // ARM FCMP + B.LE also takes the unordered (NaN) branch.
    if !(total>0.0){return Some(-1)}
    let mut remaining=draw(total)?;
    let mut index=0_i32;
    for &candidate in candidates{
        if let Some(value)=candidate.or(fallback){
            remaining-=score(value)?;
            if remaining<0.0{return Some(index)}
            index=index.checked_add(1)?;
        }
    }
    Some(-1)
}
/// First matching score rule at 0x3578910 (audit 47581526360).
/// The empty string is the native unconditional/default rule, at its
/// original position in the rule list. Nonempty names are evaluated by
/// the original movement predicate (0x33f2be0), not by an invented tag
/// matcher. The chosen rule is evaluated by the 0x2ffb6d8 equivalent.
/// Missing predicate or evaluator evidence stays unresolved.
pub fn native_first_matching_score<T>(
    rules:&[(&str,T)],mut matches:impl FnMut(&str)->Option<bool>,
    mut evaluate:impl FnMut(&T)->Option<f32>,
)->Option<f32>{
    for (name,rule) in rules{
        if name.is_empty()||matches(name)?{
            return evaluate(rule)
        }
    }
    Some(0.0)
}
/// Verified arithmetic prefix of 0x2ffb6d8. Fields are named by
/// original offsets until their metadata and source values are recovered.
/// The original context has four floats, three signed ints, another
/// float, a signed int and a final float. Coefficients are decoded f32.
#[derive(Clone,Copy,Debug,PartialEq)]
pub struct NativeScoreFeatures{
    pub f10:f32,pub f14:f32,pub f18:f32,pub f1c:f32,
    pub i20:i32,pub i28:i32,pub i24:i32,pub f30:f32,
    pub i34:i32,pub f38:f32,
}
pub fn native_score_base(f:NativeScoreFeatures,c:[f32;10],bias:f32)->f32{
    let mut value=f.f10*c[0]+f.f14*c[1];
    value+=(1.0-f.f18)*c[2];
    value+=(1.0-f.f1c)*c[3];
    value+=f.i20 as f32*c[4];
    value+=f.i28 as f32*c[5];
    value+=f.i24 as f32*c[6];
    value+=f.f30*c[7];
    value+=f.i34 as f32*c[8];
    value+=f.f38*c[9];
    value+bias
}
/// Mode 1 at 0x2ffb23c, using decoded coefficients at +0x10,
/// +0xec and +0x100. ARM FMIN propagates NaN, unlike f32::min.
pub fn native_score_mode_one(value:f32,center:f32,positive:f32,negative:f32)->f32{
    let (magnitude,end)=if value<0.0{(-value,negative)}else{(value,positive)};
    let t=if magnitude.is_nan(){magnitude}else{magnitude.min(1.0)};
    center+t*(end-center)
}
/// Mode 0 at 0x2ffb12c. The external unary function at 0x3e1f1b0
/// has not yet been identified; require its result from native evidence.
pub fn native_score_mode_zero(value:f32,center:f32,positive:f32,negative:f32,
    unary:impl FnOnce(f32)->Option<f32>)->Option<f32>{
    let (arg,end)=if value<0.0{(value,negative)}else{(-value,positive)};
    Some(end+unary(arg)?*(center-end))
}
/// Exact multiplication at 0x1d27058. This is not a replacement RNG.
pub fn native_scale_weight_draw(total:f32,source_draw:f32)->f32{
    source_draw*total
}
/// Verified float composition at 0x1d26f34. Keep source call order
/// and unsigned conversions. The underlying RNG state is supplied by
/// the caller, not substituted with a different generator.
pub fn native_rng_fraction(
    mut word:impl FnMut()->Option<u32>,
    mut denominator:impl FnMut()->Option<u32>,
)->Option<f32>{
    let a=word()? as f32;
    let d1=denominator()? as f32;
    let b=word()? as f32;
    let d2=denominator()? as f32;
    let d3=denominator()? as f32;
    Some(a/d1+(b/d2)/d3)
}
/// Original 0x33f2be0 and 0x33f23d4 compare the primary movement
/// name and then each alias using exact string equality.
pub fn native_score_name_matches(name:&str,aliases:Option<&[&str]>,query:&str)->Option<bool>{
    if name==query{return Some(true)}
    Some(aliases?.iter().any(|alias|*alias==query))
}
/// First matching movement pointer at 0x2ffbd9c. T is a resolved
/// movement identity, not a display name or approximate animation tag.
/// Absent list evidence remains unresolved.
pub fn native_score_related_correction<T:PartialEq>(
    movement:&T,entries:Option<&[(T,f32)]>,
)->Option<f32>{
    Some(entries?.iter().find(|(id,_)|id==movement).map_or(0.0,|(_,v)|*v))
}
/// Verified accumulation order of 0x2ffb6d8 after its base calculation.
/// Each row holds three already-resolved context values and coefficients
/// at +0x24, +0x38, +0xb0. The optional final bonus is present only
/// if original membership has been established by the caller.
pub fn native_score_corrections(base:f32,rows:&[([f32;3],[f32;3])],
    related_first:f32,related_second:f32,bonus:Option<f32>)->f32{
    let mut total=base;
    for &(v,c) in rows{
        let correction=(v[0]*c[0]+v[1]*c[1])+v[2]*c[2];
        total+=correction;
    }
    total+=related_first;
    total+=related_second;
    if let Some(value)=bonus{total+=value;}
    total
}
/// Decoded original scoring data. The caller must establish the
/// feature values, correction rows, related values and bonus membership
/// before constructing a resolved input. No guessed defaults are used.
pub struct NativeResolvedScore<'a>{
    pub features:NativeScoreFeatures,
    pub coefficients:[f32;10],
    pub bias:f32,
    pub correction_rows:&'a [([f32;3],[f32;3])],
    pub related_first:f32,
    pub related_second:f32,
    pub bonus:Option<f32>,
    pub mode:i32,
    pub center:f32,
    pub positive:f32,
    pub negative:f32,
}
/// Compose the verified stages of 0x2ffb6d8 in their original order.
/// For an unsupported mode the original returns zero *after* accumulation.
/// The mode-zero unary operation still requires the source implementation.
pub fn native_evaluate_resolved_score(input:&NativeResolvedScore<'_>,
    unary:impl FnOnce(f32)->Option<f32>)->Option<f32>{
    let base=native_score_base(input.features,input.coefficients,input.bias);
    let value=native_score_corrections(base,input.correction_rows,
        input.related_first,input.related_second,input.bonus);
    match input.mode{
        0=>native_score_mode_zero(value,input.center,input.positive,input.negative,unary),
        1=>Some(native_score_mode_one(value,input.center,input.positive,input.negative)),
        _=>Some(0.0),
    }
}
/// Compose the additional candidate handler at 0x346f4a0. Callbacks
/// represent source dependency membership, rechecked conditions, weighted
/// selector index and the last condition-group comparison, respectively.
/// A missing result is not a rejection. A selected index outside the
/// source list produces no second pass (the original null return).
/// The final result is the ordered list to feed to 0x346ea3c, second pass.
pub fn native_additional_second_pass<T:Copy>(
    candidates:Vec<T>,
    dependency_contains:impl FnMut(T,T)->Option<bool>,
    mut recheck:impl FnMut(T)->Option<bool>,
    choose_index:impl FnOnce(&[T])->Option<i32>,
    mut compatible:impl FnMut(T,T)->Option<bool>,
)->Option<Vec<T>>{
    let filtered=native_additional_dependency_filter(candidates,dependency_contains)?;
    let mut eligible=Vec::new();
    for candidate in filtered{
        if recheck(candidate)?{eligible.push(candidate);}
    }
    if eligible.is_empty(){return Some(Vec::new())}
    let Some(selected)=native_additional_selected_index(&eligible,choose_index(&eligible)?) else{
        return Some(Vec::new())
    };
    let mut result=Vec::new();
    for candidate in eligible{
        if compatible(selected,candidate)?{result.push(candidate);}
    }
    Some(result)
}
/// Verified GBKACKOEGLB recurrence at 0x1cc2744 and denominator
/// at 0x1cc2714 (audit 47582198992). Construct only from a known
/// source state; seed lifecycle is not yet established.
#[derive(Clone,Copy,Debug,PartialEq,Eq)]
pub struct NativeScoreRng{state:u32,seed:Option<u32>}
impl NativeScoreRng{
    pub const DENOMINATOR:u32=0x80000000;
    /// A captured current state alone does not establish the saved seed.
    pub fn from_state(state:u32)->Self{Self{state,seed:None}}
    pub fn from_seed(seed:u32)->Self{Self{state:seed,seed:Some(seed)}}
    /// Restore both independently captured native fields (+0x10,+0x14).
    pub fn from_snapshot(state:u32,seed:u32)->Self{Self{state,seed:Some(seed)}}
    /// DateTime.UtcNow.Ticks is a signed 64-bit count of 100ns ticks
    /// since 0001-01-01. The constructor passes its low 32 bits.
    pub fn from_utc_ticks(ticks:i64)->Self{Self::from_seed(ticks as u32)}
    pub fn state(&self)->u32{self.state}
    pub fn seed(&self)->Option<u32>{self.seed}
    /// 0x1cc2704 stores the unmasked seed in both fields.
    pub fn reseed(&mut self,seed:u32){self.state=seed;self.seed=Some(seed);}
    pub fn reseed_utc_ticks(&mut self,ticks:i64)->u32{
        let seed=ticks as u32;
        self.reseed(seed);
        seed
    }
    pub fn next_word(&mut self)->u32{
        self.state=self.state.wrapping_mul(1103515245).wrapping_add(12345)&0x7fff_ffff;
        self.state
    }
    pub fn next_fraction(&mut self)->f32{
        native_rng_fraction(||Some(self.next_word()),||Some(Self::DENOMINATOR))
            .expect("native RNG always returns both words and its fixed denominator")
    }
    pub fn next_scaled(&mut self,total:f32)->f32{
        native_scale_weight_draw(total,self.next_fraction())
    }
    /// 0x1d26fec: original float-scaled unsigned draw. ARM FCVTZU
    /// saturates on positive overflow, including the rounded 2^32 bound.
    pub fn next_u32_below(&mut self,maximum:u32)->u32{
        self.next_scaled(maximum as f32) as u32
    }
    /// 0x1d2715c: subtraction and addition use wrapping u32 arithmetic.
    /// No replacement integer rejection sampling or range normalization.
    pub fn next_u32_range(&mut self,minimum:u32,maximum:u32)->u32{
        minimum.wrapping_add(self.next_u32_below(maximum.wrapping_sub(minimum)))
    }
    /// 0x1d27230: preserve native subtraction, multiplication and add.
    pub fn next_f32_range(&mut self,minimum:f32,maximum:f32)->f32{
        let delta=maximum-minimum;
        self.next_fraction()*delta+minimum
    }
    /// 0x1d27018 consumes a draw even for an impossible threshold.
    pub fn next_chance(&mut self,threshold:f32,maximum:f32)->bool{
        self.next_scaled(maximum)<threshold
    }
    /// Static wrapper 0x1d0fa60 skips the draw only for threshold > max.
    pub fn global_chance(&mut self,threshold:f32,maximum:f32)->bool{
        if threshold>maximum{true}else{self.next_chance(threshold,maximum)}
    }
    /// Both observed callers 0x31f2570 and 0x31f37b4 draw a seed
    /// with uint range (0,UINT_MAX), then overwrite both state fields.
    /// This operation is not an assertion about when gameplay calls it.
    pub fn reseed_from_draw(&mut self)->u32{
        let seed=self.next_u32_range(0,u32::MAX);
        self.reseed(seed);
        seed
    }
}
/// ELF relocation at 0x4115078 identifies exp2f for mode zero.
/// Rust exp2 has the same mathematical meaning; platform libm last-bit
/// parity must still be measured against the original Android binary.
pub fn native_evaluate_score(input:&NativeResolvedScore<'_>)->Option<f32>{
    native_evaluate_resolved_score(input,|x|Some(x.exp2()))
}
/// Compose the weighted traversal and the confirmed source RNG. A
/// caller must supply the original state and resolved score context.
pub fn native_weighted_index_with_rng<T:Copy>(
    candidates:&[Option<T>],fallback:Option<T>,score:impl FnMut(T)->Option<f32>,
    rng:&mut NativeScoreRng,
)->Option<i32>{
    native_weighted_candidate_index(candidates,fallback,score,|total|Some(rng.next_scaled(total)))
}
/// Actor-side gate from 0x33a72f8 (audit 47582987702).
/// These are decoded fields, not guessed joystick timing constants.
/// The context descriptor is assumed valid; the original null descriptor
/// follows an exception path, not a normal gate outcome.
#[derive(Clone,Copy,Debug,PartialEq,Eq)]
pub struct NativeAlternateKeyGate{
    pub counter:i32,
    pub one_shot:bool,
}
#[derive(Clone,Copy,Debug,PartialEq,Eq)]
pub enum NativeAlternateKeyEffect{
    NoChange,
    ClearContext{emit_alternate:bool},
}
/// Exact PFIODMAFNPM.DIMFCAKGMBO from audit 47584019733.
/// These are tactic modes, not player/AI identities.
#[derive(Clone,Copy,Debug,PartialEq,Eq)]
#[repr(i32)]
pub enum NativeTacticMode{
    TacticNone=0,
    TacticRandom=1,
    TacticTabular=2,
}
impl NativeTacticMode{
    /// 0x35787cc, exact Type string after XML inheritance has resolved.
    /// Missing Type on a derived profile is NOT evidence of TacticNone.
    pub fn from_xml_type(value:&str)->Self{
        match value{"Random"=>Self::TacticRandom,"Tabular"=>Self::TacticTabular,
            _=>Self::TacticNone}
    }
    pub fn from_raw(value:i32)->Option<Self>{
        match value{0=>Some(Self::TacticNone),1=>Some(Self::TacticRandom),
            2=>Some(Self::TacticTabular),_=>None}
    }
}
/// Decoded rule fields in 0x31ef93c. Keep source rule order and the
/// two bounds verbatim; this uses Unity Random.Range, not NativeScoreRng.
#[derive(Clone,Copy,Debug,PartialEq,Eq)]
pub struct NativeAlternateDelayRule<'a>{
    pub name:&'a str,
    pub min_inclusive:i32,
    pub max_exclusive:i32,
}
/// Iterate configured rules first, then current move names. The first
/// exact match draws once and returns the signed ARM add result.
/// No match returns zero without consuming Unity RNG.
pub fn native_alternate_delay(
    rules:&[NativeAlternateDelayRule<'_>],move_names:&[&str],
    mut unity_range:impl FnMut(i32,i32)->i32,
)->i32{
    for rule in rules{
        for name in move_names{
            if rule.name==*name{
                return unity_range(rule.min_inclusive,rule.max_exclusive).wrapping_add(1)
            }
        }
    }
    0
}
/// Original tacticSettings.xml / Random, audit 47584629612.
/// XML SHA256 5b73c8974d2ebd8ca8cffa83e747bfddc9a5bfbac21bc23d0d2c837463f2371c.
pub const SOURCE_RANDOM_TACTIC_INTERVALS:[&str;2]=["Uninterrupt","SelfUninterrupt"];
pub const SOURCE_RANDOM_TACTIC_DELAYS:[NativeAlternateDelayRule<'static>;4]=[
    NativeAlternateDelayRule{name:"Step",min_inclusive:0,max_exclusive:0},
    NativeAlternateDelayRule{name:"Controlled",min_inclusive:0,max_exclusive:10},
    NativeAlternateDelayRule{name:"SweepHit",min_inclusive:15,max_exclusive:20},
    NativeAlternateDelayRule{name:"MiddleHit",min_inclusive:5,max_exclusive:20},
];
pub const SOURCE_RANDOM_BEGINNER_THRESHOLD:f32=0.4;
impl Default for NativeAlternateKeyGate{
    fn default()->Self{
        // Constructor 0x33987c0: w27=-1 at 0x3399dec and
        // store at 0x3399f74; ObscuredBool(false) at 0x3399f60.
        Self{counter:-1,one_shot:false}
    }
}
/// Result of actor update 0x33a8c4c; tactic mode is not actor ownership.
/// A direct selection is not a physical KeyPressed event.
#[derive(Clone,Copy,Debug,PartialEq,Eq)]
pub enum NativeActorKeyRoute{
    NoChange,
    Alternate(NativeAlternateKeyEffect),
    DirectSelection,
}
impl NativeAlternateKeyGate{
    /// Counter-write branch of actor method 0x339aad8: check the
    /// descriptor name against configured intervals (0x31efc28),
    /// then require a present current move and use its source names.
    /// None denotes an unavailable move; an empty known list yields 0.
    /// Other effects of the actor method are deliberately not modeled.
    pub fn source_interval_changed(&mut self,interval:&str,move_names:Option<&[&str]>,
        unity_range:impl FnMut(i32,i32)->i32)->bool{
        if !SOURCE_RANDOM_TACTIC_INTERVALS.contains(&interval){return false}
        let Some(names)=move_names else{return false};
        self.set_counter(native_alternate_delay(&SOURCE_RANDOM_TACTIC_DELAYS,names,unity_range));
        true
    }
    /// Exact actor counter setter 0x339f07c; does not modify the bool.
    pub fn set_counter(&mut self,counter:i32){self.counter=counter;}
    /// Exact decoded flag clear from 0x33a6594 / 0x33a7b18.
    /// These stores do not themselves write the counter.
    pub fn clear_one_shot(&mut self){self.one_shot=false;}
    /// 0x33a8c4c: caller supplies decoded actor and descriptor fields.
    /// The actor descriptor is assumed valid (native null is exceptional).
    /// A missing mode object is a normal return, not mode zero.
    pub fn actor_update(&mut self,descriptor_flag:bool,global_flag:bool,
        actor_state:i32,mode:Option<i32>,controller_available:bool)->NativeActorKeyRoute{
        if !(descriptor_flag||global_flag)||actor_state!=2{
            return NativeActorKeyRoute::NoChange;
        }
        match mode.and_then(NativeTacticMode::from_raw){
            Some(NativeTacticMode::TacticRandom)=>NativeActorKeyRoute::Alternate(self.advance(true,controller_available)),
            Some(NativeTacticMode::TacticTabular)=>NativeActorKeyRoute::DirectSelection,
            _=>NativeActorKeyRoute::NoChange,
        }
    }
    pub fn advance(&mut self,checked:bool,controller_available:bool)->NativeAlternateKeyEffect{
        if checked{
            // SUBS/B.LT compares the signed counter against one,
            // including the ARM overflow flag, not a wrapped result.
            if self.counter>0{
                self.counter-=1;
                return NativeAlternateKeyEffect::NoChange
            }
            if self.counter==0{
                self.counter=-1;
                self.one_shot=true;
            }
            if !self.one_shot{return NativeAlternateKeyEffect::NoChange}
            self.one_shot=false;
        }
        // The native actor clears descriptor +0x20 before checking the
        // controller pointer. The unchecked path leaves the gate intact.
        NativeAlternateKeyEffect::ClearContext{emit_alternate:controller_available}
    }
}
/// Return the complete ordered animated maximum; None denotes unresolved
/// admission, not an empty list. A known tie remains available to the
/// native random selector instead of being lost as Unresolved.
pub fn source_down_kick_maxima(rows:&[(DownKickCandidate,Option<bool>)])->Option<Vec<(DownKickCandidate,i32)>>{
    let (group,pending)=source_down_kick_bounds(rows)?;
    if pending.is_some_and(|p|group.first().is_none_or(|(_,priority)|*priority<=p)){return None}
    Some(group)
}
/// Return the proven maximum and the highest unresolved animated priority
/// separately so a different physical event can establish a higher maximum.
pub fn source_down_kick_bounds(rows:&[(DownKickCandidate,Option<bool>)])->Option<(Vec<(DownKickCandidate,i32)>,Option<i32>)>{
    let mut groups=NativeCandidateGroups::new();
    let mut pending:Option<i32>=None;
    for &(candidate,ok) in rows{
        if candidate.source_no_animation()&&ok!=Some(false){return None}
        match ok{
            Some(true)=>groups.insert(candidate,candidate.source_priority(),false,None,false),
            Some(false)=>{},
            None=>{let p=candidate.source_priority();pending=Some(pending.map_or(p,|old|old.max(p)));}
        }
    }
    let [group,_]=groups.maxima;
    Some((group,pending))
}
/// Original libunity.so RandomRangeInt (0x399f70 -> 0x3abb94).
/// Audit 47658345065 confirms the 16-byte state and unsigned division
/// for both directions. The engine seed/global ownership is separate.
#[derive(Clone,Copy,Debug,PartialEq,Eq)]
pub struct NativeUnityIntRng{state:[u32;4]}
impl NativeUnityIntRng{
    pub const fn from_state(state:[u32;4])->Self{Self{state}}
    pub const fn state(&self)->[u32;4]{self.state}
    pub fn next_u32(&mut self)->u32{
        let [x,y,z,w]=self.state;
        let t=x^(x<<11);
        let next=t^(t>>8)^w^(w>>19);
        self.state=[y,z,w,next];
        next
    }
    /// libunity.so 0x399f04: low 23 bits, exact f32 scale,
    /// separate multiply/subtract/add (no FMA). Always advances,
    /// including equal or reversed bounds.
    pub fn range_float(&mut self,min:f32,max:f32)->f32{
        let t=((self.next_u32()&0x7fffff) as f32)*f32::from_bits(0x34000001);
        let left=t*min;
        let right=(1.0_f32-t)*max;
        left+right
    }
    pub fn range(&mut self,min:i32,max:i32)->i32{
        // Equal bounds return without advancing. Reversed bounds use
        // min - (next % (min-max)); differences use native W-register
        // wrapping arithmetic, not signed overflow or abs().
        if min==max{return min}
        let value=self.next_u32();
        if min<max{
            min.wrapping_add((value%(max.wrapping_sub(min) as u32)) as i32)
        }else{
            min.wrapping_sub((value%(min.wrapping_sub(max) as u32)) as i32)
        }
    }
}
/// The native allocator initializes this block before requesting entropy.
pub const NATIVE_UNITY_INITIAL_BLOCK:[u32;4]=[0,1,1812433254,1900727103];
/// Successful 0x5576fc branch copies exactly 16 entropy bytes verbatim
/// to the shared state on little-endian ARM64.
fn native_unity_entropy_state(bytes:[u8;16])->[u32;4]{
    std::array::from_fn(|i|u32::from_le_bytes(bytes[i*4..i*4+4].try_into().unwrap()))
}
fn native_unity_read_seed(mut source:impl std::io::Read)->Option<[u32;4]>{
    let mut bytes=[0u8;16];
    // Match the native single read and length comparison. Do not retry
    // partial reads or promote a partly overwritten block into a seed.
    if source.read(&mut bytes).ok()?!=bytes.len(){return None}
    Some(native_unity_entropy_state(bytes))
}
/// Exact short-message path of the original 128-bit hash (0xa994d0).
/// The long-message path is intentionally not substituted.
fn native_unity_short_hash(bytes:&[u8])->Option<[u64;2]>{
    if bytes.len()>=192{return None}
    const C:u64=0xdeadbeefdeadbeef;
    fn word(bytes:&[u8])->u64{
        let mut b=[0u8;8];b[..bytes.len()].copy_from_slice(bytes);u64::from_le_bytes(b)
    }
    fn mix(h:&mut [u64;4]){
        for (i,n) in [50,52,30,41,54,48,38,37,62,34,5,36].into_iter().enumerate(){
            let j=(i+2)%4;let k=(j+1)%4;let l=(j+2)%4;
            h[j]=h[j].rotate_left(n).wrapping_add(h[k]);h[l]^=h[j];
        }
    }
    let mut h=[0u64,0,C,C];
    let mut tail=bytes;
    while tail.len()>=32{
        h[2]=h[2].wrapping_add(word(&tail[..8]));
        h[3]=h[3].wrapping_add(word(&tail[8..16]));
        mix(&mut h);
        h[0]=h[0].wrapping_add(word(&tail[16..24]));
        h[1]=h[1].wrapping_add(word(&tail[24..32]));
        tail=&tail[32..];
    }
    if tail.len()>=16{
        h[2]=h[2].wrapping_add(word(&tail[..8]));
        h[3]=h[3].wrapping_add(word(&tail[8..16]));
        mix(&mut h);tail=&tail[16..];
    }
    h[3]=h[3].wrapping_add((bytes.len() as u64)<<56);
    if tail.is_empty(){
        h[2]=h[2].wrapping_add(C);h[3]=h[3].wrapping_add(C);
    }else{
        h[2]=h[2].wrapping_add(word(&tail[..tail.len().min(8)]));
        if tail.len()>8{h[3]=h[3].wrapping_add(word(&tail[8..]));}
    }
    for (i,n) in [15,52,26,51,28,9,47,54,32,25,63].into_iter().enumerate(){
        let j=(i+3)%4;let k=(j+3)%4;
        h[j]^=h[k];h[k]=h[k].rotate_left(n);h[j]=h[j].wrapping_add(h[k]);
    }
    Some([h[0],h[1]])
}
/// Original 0x4c159c fallback: two zero-seeded string hashes folded by
/// XOR, then six little-endian 64-bit words hashed with zero seeds.
/// Time inputs and the incremented process counter are supplied by the
/// native lifecycle adapter; unresolved strings are not invented.
pub fn native_unity_fallback_seed(wall_ticks:u64,monotonic_ns:u64,
    first:&[u8],counter:i32,pid:i32,second:&[u8])->Option<[u32;4]>{
    fn folded(s:&[u8])->Option<u64>{
        let s=s.split(|b|*b==0).next()?;
        let [a,b]=native_unity_short_hash(s)?;Some(a^b)
    }
    let words=[wall_ticks,monotonic_ns,folded(first)?,counter as i64 as u64,pid as i64 as u64,folded(second)?];
    let mut message=[0u8;48];
    for (i,w) in words.into_iter().enumerate(){message[i*8..i*8+8].copy_from_slice(&w.to_le_bytes());}
    let [a,b]=native_unity_short_hash(&message)?;
    Some([a as u32,(a>>32) as u32,b as u32,(b>>32) as u32])
}
/// The native seed builder reads gettimeofday then CLOCK_MONOTONIC.
/// Keep the original wrapping 64-bit arithmetic and microsecond units.
fn native_unity_wall_ticks(seconds:i64,micros:i64)->u64{
    (seconds as u64).wrapping_mul(10_000_000)
        .wrapping_add((micros as u64).wrapping_mul(10))
        .wrapping_add(0x089f7ff5f7b58000)
}
fn native_unity_monotonic_ns(seconds:i64,nanos:i64)->u64{
    (seconds as u64).wrapping_mul(1_000_000_000).wrapping_add(nanos as u64)
}
/// Entropy has precedence; do not evaluate clocks, UUID, or increment
/// the fallback counter when the native single read succeeds.
fn native_unity_seed_with(
    entropy:impl FnOnce()->Option<[u32;4]>,
    fallback:impl FnOnce()->Option<[u32;4]>,
)->Option<[u32;4]>{entropy().or_else(fallback)}
#[cfg(all(any(target_os="android",target_os="linux"),target_pointer_width="64"))]
fn native_unity_system_fallback(first:&[u8],second:&[u8])->Option<[u32;4]>{
    #[repr(C)]
    struct TimePair{seconds:i64,fraction:i64}
    extern "C"{
        fn gettimeofday(tv:*mut TimePair,tz:*mut std::ffi::c_void)->std::ffi::c_int;
        fn clock_gettime(clock:std::ffi::c_int,ts:*mut TimePair)->std::ffi::c_int;
    }
    static COUNTER:std::sync::atomic::AtomicI32=std::sync::atomic::AtomicI32::new(0);
    let mut wall=TimePair{seconds:0,fraction:0};
    let mut mono=TimePair{seconds:0,fraction:0};
    // SAFETY: both ABI structs have the 64-bit timeval/timespec layout
    // and point to writable stack storage; timezone is unused.
    if unsafe{gettimeofday(&mut wall,std::ptr::null_mut())}!=0{return None}
    if unsafe{clock_gettime(1,&mut mono)}!=0{return None}
    let counter=COUNTER.fetch_add(1,std::sync::atomic::Ordering::AcqRel).wrapping_add(1);
    native_unity_fallback_seed(native_unity_wall_ticks(wall.seconds,wall.fraction),
        native_unity_monotonic_ns(mono.seconds,mono.fraction),first,counter,std::process::id() as i32,second)
}
#[cfg(not(all(any(target_os="android",target_os="linux"),target_pointer_width="64")))]
fn native_unity_system_fallback(_first:&[u8],_second:&[u8])->Option<[u32;4]>{None}
#[cfg(any(target_os="android",target_os="linux"))]
fn native_unity_system_seed()->Option<[u32;4]>{
    use std::{fs::OpenOptions,os::unix::fs::OpenOptionsExt};
    // Android/Linux entropy-device adapter for the native open/read path.
    // The audit pins the original path literals and open flags separately.
    let source=OpenOptions::new().read(true).open("/dev/urandom")
        .or_else(|_|OpenOptions::new().read(true).custom_flags(0x800).open("/dev/random")).ok()?;
    native_unity_read_seed(source)
}
#[cfg(not(any(target_os="android",target_os="linux")))]
fn native_unity_system_seed()->Option<[u32;4]>{None}
/// Process-wide shared integer/float state. Fallback arithmetic is
/// ported for short messages; live string sources are not yet bound.
struct NativeUnityRngService{
    attempted:bool,
    rng:Option<NativeUnityIntRng>,
}
impl NativeUnityRngService{
    const fn new()->Self{Self{attempted:false,rng:None}}
    fn bind(&mut self,state:[u32;4]){
        self.attempted=true;
        self.rng=Some(NativeUnityIntRng::from_state(state));
    }
    fn ensure(&mut self,seed:impl FnOnce()->Option<[u32;4]>)->bool{
        if !self.attempted{
            self.attempted=true;
            if let Some(state)=seed(){self.bind(state);}
        }
        self.rng.is_some()
    }
    fn state(&self)->Option<[u32;4]>{self.rng.as_ref().map(NativeUnityIntRng::state)}
    fn integer(&mut self,min:i32,max:i32)->Option<i32>{Some(self.rng.as_mut()?.range(min,max))}
    fn float(&mut self,min:f32,max:f32)->Option<f32>{Some(self.rng.as_mut()?.range_float(min,max))}
}
static UNITY_INTEGER_RNG:std::sync::Mutex<NativeUnityRngService>=
    std::sync::Mutex::new(NativeUnityRngService::new());
pub fn bind_native_unity_rng_state(state:[u32;4]){
    if let Ok(mut rng)=UNITY_INTEGER_RNG.lock(){rng.bind(state);}
}
/// Optional source strings supplied by the platform initialization
/// layer before combat begins. Never substitute an arbitrary UUID or
/// read identifying platform data merely for the RNG.
static UNITY_FALLBACK_STRINGS:std::sync::OnceLock<(Vec<u8>,Vec<u8>)>=std::sync::OnceLock::new();
/// The first fallback source is the original Unity version literal,
/// confirmed by the RELATIVE relocation at 0x110c9b0 (audit 240).
pub const NATIVE_UNITY_VERSION:&[u8]=b"2022.3.62f2_7670c08855a9";
/// MD5 compression/finalization, confirmed by original libunity.so
/// 0xc22748 (constants d76aa478/e8c7b756/242070db) and 0xc23248
/// (0x80 padding, 64-byte blocks, little-endian bit length; audit 246).
/// Only hash bytes supplied by the platform adapter; never fetch or log
/// device identifiers here.
fn native_unity_uuid_digest(bytes:&[u8])->[u8;16]{
    const K:[u32;64]=[
        0xd76aa478,0xe8c7b756,0x242070db,0xc1bdceee,0xf57c0faf,0x4787c62a,0xa8304613,0xfd469501,
        0x698098d8,0x8b44f7af,0xffff5bb1,0x895cd7be,0x6b901122,0xfd987193,0xa679438e,0x49b40821,
        0xf61e2562,0xc040b340,0x265e5a51,0xe9b6c7aa,0xd62f105d,0x02441453,0xd8a1e681,0xe7d3fbc8,
        0x21e1cde6,0xc33707d6,0xf4d50d87,0x455a14ed,0xa9e3e905,0xfcefa3f8,0x676f02d9,0x8d2a4c8a,
        0xfffa3942,0x8771f681,0x6d9d6122,0xfde5380c,0xa4beea44,0x4bdecfa9,0xf6bb4b60,0xbebfbc70,
        0x289b7ec6,0xeaa127fa,0xd4ef3085,0x04881d05,0xd9d4d039,0xe6db99e5,0x1fa27cf8,0xc4ac5665,
        0xf4292244,0x432aff97,0xab9423a7,0xfc93a039,0x655b59c3,0x8f0ccc92,0xffeff47d,0x85845dd1,
        0x6fa87e4f,0xfe2ce6e0,0xa3014314,0x4e0811a1,0xf7537e82,0xbd3af235,0x2ad7d2bb,0xeb86d391];
    const S:[[u32;4];4]=[[7,12,17,22],[5,9,14,20],[4,11,16,23],[6,10,15,21]];
    fn block(state:&mut [u32;4],bytes:&[u8]){
        let m:[u32;16]=std::array::from_fn(|i|u32::from_le_bytes(bytes[i*4..i*4+4].try_into().unwrap()));
        let [mut a,mut b,mut c,mut d]=*state;
        for i in 0..64{
            let (f,g)=match i{
                0..=15=>((b&c)|(!b&d),i),
                16..=31=>((d&b)|(!d&c),(5*i+1)%16),
                32..=47=>(b^c^d,(3*i+5)%16),
                _=>(c^(b|!d),(7*i)%16),
            };
            let next=b.wrapping_add(a.wrapping_add(f).wrapping_add(K[i]).wrapping_add(m[g]).rotate_left(S[i/16][i%4]));
            a=d;d=c;c=b;b=next;
        }
        for (v,w) in state.iter_mut().zip([a,b,c,d]){*v=v.wrapping_add(w);}
    }
    let mut state=[0x67452301,0xefcdab89,0x98badcfe,0x10325476];
    let mut chunks=bytes.chunks_exact(64);
    for chunk in &mut chunks{block(&mut state,chunk);}
    let rem=chunks.remainder();
    let mut tail=[0u8;128];
    tail[..rem.len()].copy_from_slice(rem);tail[rem.len()]=0x80;
    let end=if rem.len()<56{64}else{128};
    tail[end-8..end].copy_from_slice(&(bytes.len() as u64).wrapping_mul(8).to_le_bytes());
    for chunk in tail[..end].chunks_exact(64){block(&mut state,chunk);}
    let mut out=[0u8;16];
    for (i,w) in state.into_iter().enumerate(){out[i*4..i*4+4].copy_from_slice(&w.to_le_bytes());}
    out
}
/// 0x64c39c..0x64c3c8 converts the platform's 16-byte digest to
/// lowercase hex, in byte order. None is the original unavailable
/// platform-source branch, not an arbitrary fabricated identifier.
/// The JNI acquisition belongs to the platform adapter; this function
/// never obtains Android identifiers itself.
pub fn native_unity_uuid_text(digest:Option<[u8;16]>)->Vec<u8>{
    let Some(digest)=digest else{return Vec::new()};
    const HEX:&[u8;16]=b"0123456789abcdef";
    let mut out=Vec::with_capacity(32);
    for b in digest{out.push(HEX[(b>>4) as usize]);out.push(HEX[(b&15) as usize]);}
    out
}
/// Platform adapter entry: missing source is distinct from a present
/// empty byte string. Raw source bytes are not retained by this service.
pub fn provide_native_unity_platform_source(source:Option<&[u8]>)->bool{
    provide_native_unity_platform_digest(source.map(native_unity_uuid_digest))
}
pub fn provide_native_unity_platform_digest(digest:Option<[u8;16]>)->bool{
    provide_native_unity_fallback_strings(NATIVE_UNITY_VERSION.to_vec(),native_unity_uuid_text(digest))
}
pub fn provide_native_unity_fallback_strings(first:Vec<u8>,second:Vec<u8>)->bool{
    // Do not register inputs that would require the unported long hash.
    if [&first,&second].into_iter().any(|s|s.split(|b|*b==0).next().is_some_and(|v|v.len()>=192)){return false}
    let Ok(rng)=UNITY_INTEGER_RNG.lock()else{return false};
    if rng.attempted{return false}
    UNITY_FALLBACK_STRINGS.set((first,second)).is_ok()
}
/// Read the original Android fallback source only when entropy failed.
/// The app-scoped ANDROID_ID is hashed locally, never logged, saved,
/// transmitted, or used as an account identifier.
#[cfg(target_os="android")]
fn native_unity_android_digest()->Option<[u8;16]>{
    use jni::{JavaVM,objects::{JObject,JString,JValue}};
    let context=ndk_context::android_context();
    if context.vm().is_null()||context.context().is_null(){return None}
    // SAFETY: Android's activity owns both handles for the lifetime
    // of this native game thread. The activity is a borrowed global ref.
    let vm=unsafe{JavaVM::from_raw(context.vm().cast())}.ok()?;
    let mut env=vm.attach_current_thread().ok()?;
    let activity=unsafe{JObject::from_raw(context.context().cast())};
    let result=env.with_local_frame(16,|env|->jni::errors::Result<Option<[u8;16]>>{
        let resolver=env.call_method(&activity,"getContentResolver","()Landroid/content/ContentResolver;",&[])?.l()?;
        if resolver.is_null(){return Ok(None)}
        let key=JObject::from(env.new_string("android_id")?);
        let value=env.call_static_method("android/provider/Settings$Secure","getString",
            "(Landroid/content/ContentResolver;Ljava/lang/String;)Ljava/lang/String;",
            &[JValue::Object(&resolver),JValue::Object(&key)])?.l()?;
        if value.is_null(){return Ok(None)}
        let value=JString::from(value);
        let raw=env.get_string(&value)?;
        Ok(Some(native_unity_uuid_digest(raw.to_bytes())))
    });
    if env.exception_check().unwrap_or(false){let _=env.exception_clear();return None}
    result.ok().flatten()
}
fn native_unity_platform_fallback()->Option<[u32;4]>{
    if let Some((first,second))=UNITY_FALLBACK_STRINGS.get(){
        return native_unity_system_fallback(first,second)
    }
    #[cfg(target_os="android")]
    {
        let second=native_unity_uuid_text(native_unity_android_digest());
        native_unity_system_fallback(NATIVE_UNITY_VERSION,&second)
    }
    #[cfg(not(target_os="android"))]
    {None}
}
/// One initialization attempt per process, not per input tick or round.
/// Entropy takes precedence over the Android JNI fallback.
pub fn ensure_native_unity_rng()->bool{
    UNITY_INTEGER_RNG.lock().ok().is_some_and(|mut rng|rng.ensure(||
        native_unity_seed_with(native_unity_system_seed,native_unity_platform_fallback)))
}
pub fn native_unity_float_range(min:f32,max:f32)->Option<f32>{
    UNITY_INTEGER_RNG.lock().ok()?.float(min,max)
}
pub fn native_unity_rng_state()->Option<[u32;4]>{
    UNITY_INTEGER_RNG.lock().ok()?.state()
}
pub fn native_unity_integer_range(min:i32,max:i32)->Option<i32>{
    UNITY_INTEGER_RNG.lock().ok()?.integer(min,max)
}
/// Index adapter for the observed Unity Random.Range(0,count) call.
/// The caller supplies the original RNG service; never substitute the
/// native AI score generator, modulo, or the first row. The callback
/// is called exactly once for a nonempty group when dispatch requests it.
/// An absent result or an invalid index cannot consume an action.
pub fn native_random_maximum<T:Copy>(
    group:&[(T,i32)],mut range:impl FnMut(i32,i32)->Option<i32>,
)->Option<T>{
    let count=i32::try_from(group.len()).ok()?;
    if count==0{return None}
    let index=usize::try_from(range(0,count)?).ok()?;
    group.get(index).map(|(candidate,_)|*candidate)
}
/// Native 0x346ec10 then 0x346ec4c: independent maxima, ordered draws.
/// Some(None) means an empty partition; an invalid RNG result is not
/// an empty partition. A singleton still consumes one random number.
/// The actual side-effect and additional-list handlers are separate.
pub fn native_random_partition_maxima<T:Copy>(
    animated:&[(T,i32)],non_animated:&[(T,i32)],
    mut range:impl FnMut(i32,i32)->Option<i32>,
)->Option<(Option<T>,Option<T>)>{
    let first=if animated.is_empty(){None}else{Some(native_random_maximum(animated,&mut range)?)};
    let second=if non_animated.is_empty(){None}else{Some(native_random_maximum(non_animated,&mut range)?)};
    Some((first,second))
}
/// The four explicit NoAnimation rows in the SHA256-pinned moves.xml
/// are PvP-only hint switches (audit 245). None denotes a missing
/// native predicate, not a false value.
#[derive(Clone,Copy,Debug,PartialEq,Eq)]
pub enum NativeSideMove{WaspOn,WaspOff,TeleportOn,TeleportOff}
#[derive(Clone,Copy,Debug,Default)]
pub struct NativeSideContext{
    pub fight_pvp:Option<bool>,pub boss_ability:Option<bool>,
    pub wasp_perk:Option<bool>,pub teleport_perk:Option<bool>,pub skeleton:Option<bool>,
    pub self_heel_back_x:Option<f32>,pub pivot_enemy_x:Option<f32>,pub enemy_heel_back_x:Option<f32>,
    pub enemy_direction:Option<bool>,pub round_fight:Option<bool>,
    pub semi_uninterrupt:Option<bool>,pub uninterrupt:Option<bool>,
    pub current_is_move:Option<bool>,pub physical:Option<bool>,
}
fn source_or(a:Option<bool>,b:Option<bool>)->Option<bool>{
    match (a,b){(Some(true),_)|(_,Some(true))=>Some(true),
        (Some(false),Some(false))=>Some(false),_=>None}
}
impl NativeSideMove{
    pub const ALL:[Self;4]=[Self::WaspOn,Self::WaspOff,Self::TeleportOn,Self::TeleportOff];
    pub fn source_name(self)->&'static str{match self{
        Self::WaspOn=>"WaspFlyHintsOn_PvP",Self::WaspOff=>"WaspFlyHintsOff_PvP",
        Self::TeleportOn=>"TeleportationHintOn_PvP",Self::TeleportOff=>"TeleportationHintOff_PvP",
    }}
    pub fn source_order(self)->usize{match self{Self::WaspOn=>1173,Self::WaspOff=>1174,Self::TeleportOn=>1179,Self::TeleportOff=>1180}}
    pub fn priority(self)->i32{110}
    pub fn enables(self)->bool{matches!(self,Self::WaspOn|Self::TeleportOn)}
    pub fn event_code(self,code:u8,interval_name:Option<&str>)->bool{
        match self{
            Self::WaspOn|Self::WaspOff=>code==14,
            Self::TeleportOn|Self::TeleportOff=>matches!(code,2|10|14)||(code==13&&interval_name==Some("Uninterrupt")),
        }
    }
    pub fn eligible(self,c:&NativeSideContext)->Option<bool>{
        let not=|x:Option<bool>|x.map(|v|!v);
        let ge=|x:Option<f32>,min:f32|x.filter(|v|v.is_finite()&&*v>=0.).map(|v|v>=min);
        let le=|x:Option<f32>,max:f32|x.filter(|v|v.is_finite()&&*v>=0.).map(|v|v<=max);
        let state=c.boss_ability.map(|v|v!=self.enables());
        let base=source_and(c.fight_pvp,state);
        let detail=match self{
            Self::WaspOn=>source_and(c.wasp_perk,le(c.self_heel_back_x,370.)),
            Self::WaspOff=>source_and(c.wasp_perk,ge(c.self_heel_back_x,370.)),
            Self::TeleportOn|Self::TeleportOff=>{
                let geometry=source_and(source_and(ge(c.pivot_enemy_x,150.),ge(c.enemy_heel_back_x,140.)),c.enemy_direction);
                let geometry=if self.enables(){geometry}else{
                    source_or(source_or(not(ge(c.pivot_enemy_x,150.)),not(ge(c.enemy_heel_back_x,140.))),not(c.enemy_direction))
                };
                [c.teleport_perk,c.skeleton,geometry,not(c.semi_uninterrupt),not(c.uninterrupt),
                 c.round_fight,not(source_and(c.current_is_move,c.semi_uninterrupt)),not(c.physical)]
                    .into_iter().fold(Some(true),source_and)
            }
        };
        source_and(base,detail)
    }
}
/// HPDIKFPFIEI::OOOLFBJDBFK (0x33971fc) stores a movement reference
/// at controller +0x110 -> +0x10. It is a single replacement slot,
/// not an immediate animation start or a FIFO of effects.
#[derive(Clone,Copy,Debug,Default,PartialEq,Eq)]
pub struct NativeSideSelectionSlot{selected:Option<NativeSideMove>}
impl NativeSideSelectionSlot{
    pub fn assign(&mut self,selected:NativeSideMove){self.selected=Some(selected);}
    pub fn selected(&self)->Option<NativeSideMove>{self.selected}
    /// The observed selected-action handler replaces the slot before
    /// animated dispatch; it does not apply the eventual hint effect.
    pub fn dispatch(&mut self,selected:NativeSideMove)->Option<()>{
        self.assign(selected);Some(())
    }
    /// HPDIKFPFIEI::IDNAOHJDLEP (0x339a9e4) calls the action handler
    /// with the stored movement, then clears the slot (0x33ab010).
    /// The effect callback must implement the actual original handler;
    /// absent runtime support is not successful consumption.
    pub fn consume(&mut self,execute:impl FnOnce(NativeSideMove)->Option<()>)->Option<bool>{
        let Some(selected)=self.selected else{return Some(false)};
        execute(selected)?;
        self.selected=None;
        Some(true)
    }
}
/// Select only the verified original side rows for this event. Unknown
/// equal-priority rows block the group; non-PvP rows are all rejected.
pub fn native_side_maxima(c:&NativeSideContext,code:u8,interval_name:Option<&str>)->Option<Vec<(NativeSideMove,i32)>>{
    let mut group=Vec::new();
    for row in NativeSideMove::ALL{
        if !row.event_code(code,interval_name){continue}
        if row.eligible(c)?{insert_native_max_group(&mut group,row,row.priority());}
    }
    Some(group)
}
/// Collect the independently ranked side movements over a fixed-tick
/// event batch. Retain the first admitted source identity: repeated
/// events do not give the same XML row extra weight in the RNG draw.
/// The context belongs to each event; an unknown predicate at priority
/// 110 can still tie a known winner and therefore blocks selection.
pub fn native_side_batch_maxima<'a>(
    events:impl IntoIterator<Item=(&'a NativeSideContext,u8,Option<&'a str>)>,
)->Option<Vec<(NativeSideMove,i32)>>{
    let mut group=Vec::new();
    for (context,code,interval) in events{
        for (row,priority) in native_side_maxima(context,code,interval)?{
            if group.iter().any(|(old,_)|*old==row){continue}
            insert_native_max_group(&mut group,row,priority);
        }
    }
    Some(group)
}
/// The animated host action and original side XML identity are different
/// types. Resolve both draws before replacing the native side slot;
/// a failed draw must not change the slot or start an animation.
pub fn native_dispatch_side_batch<T:Copy>(
    animated:&[(T,i32)],side:&[(NativeSideMove,i32)],
    mut range:impl FnMut(i32,i32)->Option<i32>,
    slot:&mut NativeSideSelectionSlot,
)->Option<Option<T>>{
    let first=if animated.is_empty(){None}else{Some(native_random_maximum(animated,&mut range)?)};
    let second=if side.is_empty(){None}else{Some(native_random_maximum(side,&mut range)?)};
    if let Some(selected)=second{slot.dispatch(selected)?;}
    Some(first)
}
/// After the two native draws, dispatch NoAnimation before handing
/// the animated winner to its continuation. Missing side-effect support
/// cannot be treated as a successful no-op. The callback must be bound
/// to the original movement's side-effect implementation.
pub fn native_dispatch_partition_maxima<T:Copy>(
    animated:&[(T,i32)],non_animated:&[(T,i32)],
    range:impl FnMut(i32,i32)->Option<i32>,
    mut execute_side:impl FnMut(T)->Option<()>,
)->Option<Option<T>>{
    let (first,second)=native_random_partition_maxima(animated,non_animated,range)?;
    if let Some(side)=second{execute_side(side)?;}
    Some(first)
}
pub fn source_down_kick_selection(rows:&[(DownKickCandidate,Option<bool>)])->DownKickSelection{
    let Some(group)=source_down_kick_maxima(rows)else{return DownKickSelection::Unresolved};
    let Some(&(winner,_))=group.first()else{return DownKickSelection::None};
    if group.iter().any(|(a,_)|*a!=winner){DownKickSelection::Unresolved}else{DownKickSelection::Unique(winner)}
}
#[cfg(test)]
mod native_random_maximum_tests{
    use super::*;
    #[test]
    fn original_platform_uuid_text_and_version(){
        assert_eq!(NATIVE_UNITY_VERSION,b"2022.3.62f2_7670c08855a9");
        assert_eq!(native_unity_uuid_text(Some([0,1,2,3,4,5,6,7,8,9,10,11,12,13,14,255])),
            b"000102030405060708090a0b0c0d0eff");
        assert!(native_unity_uuid_text(None).is_empty());
    }
    #[test]
    fn original_uuid_md5_vectors_and_padding(){
        for (source,expected) in [
            ("","d41d8cd98f00b204e9800998ecf8427e"),
            ("abc","900150983cd24fb0d6963f7d28e17f72"),
            ("abcdefghijklmnopqrstuvwxyz","c3fcd3d76192e4007dfb496cca67e13b"),
            ("ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789","d174ab98d277d9f5a5611c2c9f419d9f"),
            ("12345678901234567890123456789012345678901234567890123456789012345678901234567890","57edf4a22be3c955ac49da2e2107b67a"),
        ]{
            assert_eq!(native_unity_uuid_text(Some(native_unity_uuid_digest(source.as_bytes()))),expected.as_bytes());
        }
        assert_ne!(native_unity_uuid_text(None),native_unity_uuid_text(Some(native_unity_uuid_digest(b""))));
    }
    #[test]
    fn original_side_rows_pvp_conditions_and_slot(){
        use NativeSideMove::*;
        let offline=NativeSideContext{fight_pvp:Some(false),..Default::default()};
        assert_eq!(native_side_maxima(&offline,14,None),Some(vec![]));
        assert_eq!(native_side_maxima(&offline,2,None),Some(vec![]));
        assert_eq!(native_side_maxima(&NativeSideContext::default(),14,None),None);
        let mut c=NativeSideContext{fight_pvp:Some(true),boss_ability:Some(false),
            wasp_perk:Some(true),teleport_perk:Some(false),self_heel_back_x:Some(370.),..Default::default()};
        assert_eq!(native_side_maxima(&c,14,None),Some(vec![(WaspOn,110)]));
        c.boss_ability=Some(true);
        assert_eq!(native_side_maxima(&c,14,None),Some(vec![(WaspOff,110)]));
        c=NativeSideContext{fight_pvp:Some(true),boss_ability:Some(false),wasp_perk:Some(false),
            teleport_perk:Some(true),skeleton:Some(true),pivot_enemy_x:Some(150.),
            enemy_heel_back_x:Some(140.),enemy_direction:Some(true),round_fight:Some(true),
            semi_uninterrupt:Some(false),uninterrupt:Some(false),current_is_move:Some(false),
            physical:Some(false),..Default::default()};
        assert_eq!(native_side_maxima(&c,2,None),Some(vec![(TeleportOn,110)]));
        assert_eq!(native_side_maxima(&c,13,Some("Uninterrupt")),Some(vec![(TeleportOn,110)]));
        assert_eq!(native_side_maxima(&c,13,Some("Other")),Some(vec![]));
        c.boss_ability=Some(true);c.enemy_direction=Some(false);
        assert_eq!(native_side_maxima(&c,10,None),Some(vec![(TeleportOff,110)]));
        c.semi_uninterrupt=Some(true);
        assert_eq!(native_side_maxima(&c,10,None),Some(vec![]));
        let mut slot=NativeSideSelectionSlot::default();
        slot.assign(WaspOn);slot.assign(TeleportOff);
        assert_eq!(slot.selected(),Some(TeleportOff));
        assert_eq!(NativeSideMove::ALL.map(NativeSideMove::source_order),[1173,1174,1179,1180]);
    }
    #[test]
    fn original_unity_partition_dispatch_order(){
        use std::cell::RefCell;
        let trace=RefCell::new(Vec::new());
        let chosen=native_dispatch_partition_maxima(&[(1,100),(2,100)],&[(3,220)],|lo,hi|{
            trace.borrow_mut().push((0,lo,hi));Some(0)
        },|side|{trace.borrow_mut().push((1,side,0));Some(())});
        assert_eq!(chosen,Some(Some(1)));
        assert_eq!(trace.into_inner(),[(0,0,2),(0,0,1),(1,3,0)]);
        assert_eq!(native_dispatch_partition_maxima(&[],&[(3,220)],|_,_|Some(0),|_|None),None);
        assert_eq!(native_dispatch_partition_maxima::<i32>(&[],&[],|_,_|panic!("empty"),|_|panic!("empty")),Some(None));
    }
    #[test]
    fn original_selected_side_action_replaces_slot_before_animation(){
        use NativeSideMove::*;
        let mut slot=NativeSideSelectionSlot::default();
        slot.assign(WaspOn);
        let mut rng=NativeUnityIntRng::from_state([1,2,3,4]);
        let picked=native_dispatch_partition_maxima(&[(WaspOff,100)],&[(TeleportOff,110)],
            |lo,hi|Some(rng.range(lo,hi)),|side|slot.dispatch(side));
        assert_eq!(picked,Some(Some(WaspOff)));
        assert_eq!(slot.selected(),Some(TeleportOff));
        assert_eq!(rng.state(),[3,4,2061,6175]);
        assert_eq!(native_dispatch_partition_maxima(&[],&[],|_,_|panic!("empty"),|side|slot.dispatch(side)),Some(None));
        assert_eq!(slot.selected(),Some(TeleportOff));
    }
    #[test]
    fn original_side_batch_deduplicates_and_dispatches_distinct_types(){
        use NativeSideMove::*;
        let wasp=NativeSideContext{fight_pvp:Some(true),boss_ability:Some(false),
            wasp_perk:Some(true),teleport_perk:Some(false),self_heel_back_x:Some(370.),..Default::default()};
        let teleport=NativeSideContext{fight_pvp:Some(true),boss_ability:Some(false),
            wasp_perk:Some(false),teleport_perk:Some(true),skeleton:Some(true),pivot_enemy_x:Some(150.),
            enemy_heel_back_x:Some(140.),enemy_direction:Some(true),round_fight:Some(true),
            semi_uninterrupt:Some(false),uninterrupt:Some(false),current_is_move:Some(false),
            physical:Some(false),..Default::default()};
        let offline=NativeSideContext{fight_pvp:Some(false),..Default::default()};
        let group=native_side_batch_maxima([(&wasp,14,None),(&teleport,2,None),
            (&wasp,14,None),(&teleport,13,Some("Uninterrupt")),(&offline,14,None)]).unwrap();
        assert_eq!(group,vec![(WaspOn,110),(TeleportOn,110)]);
        let unknown=NativeSideContext::default();
        assert_eq!(native_side_batch_maxima([(&wasp,14,None),(&unknown,2,None)]),None);
        assert_eq!(native_side_batch_maxima([(&offline,2,None),(&offline,10,None),
            (&offline,13,Some("Uninterrupt")),(&offline,14,None)]),Some(vec![]));
        let mut slot=NativeSideSelectionSlot::default();
        slot.assign(WaspOff);
        let mut calls=Vec::new();
        assert_eq!(native_dispatch_side_batch(&[("punch",100),("kick",100)],&group,
            |lo,hi|{calls.push((lo,hi));Some(1)},&mut slot),Some(Some("kick")));
        assert_eq!(calls,[(0,2),(0,2)]);
        assert_eq!(slot.selected(),Some(TeleportOn));
        let mut draws=0;
        assert_eq!(native_dispatch_side_batch(&[("punch",100)],&group,|_,_|{
            draws+=1;if draws==1{Some(0)}else{None}
        },&mut slot),None);
        assert_eq!(slot.selected(),Some(TeleportOn));
        assert_eq!(native_dispatch_side_batch::<&str>(&[],&group[..1],|_,_|Some(0),&mut slot),Some(None));
        assert_eq!(slot.selected(),Some(WaspOn));
        assert_eq!(native_dispatch_side_batch::<&str>(&[],&[],|_,_|panic!("empty"),&mut slot),Some(None));
        assert_eq!(slot.selected(),Some(WaspOn));
    }
    #[test]
    fn original_side_consumer_clears_only_after_execution(){
        use NativeSideMove::*;
        let mut slot=NativeSideSelectionSlot::default();
        assert_eq!(slot.consume(|_|panic!("empty slot")),Some(false));
        slot.assign(WaspOn);slot.assign(TeleportOff);
        assert_eq!(slot.consume(|_|None),None);
        assert_eq!(slot.selected(),Some(TeleportOff));
        assert_eq!(slot.consume(|row|{assert_eq!(row,TeleportOff);Some(())}),Some(true));
        assert_eq!(slot.selected(),None);
        assert_eq!(slot.consume(|_|panic!("already consumed")),Some(false));
    }
    #[test]
    fn original_unity_partition_rng_order(){
        let mut groups=NativeCandidateGroups::new();
        groups.insert("low",120,false,Some(false),false);
        groups.insert("a",160,false,Some(false),false);
        groups.insert("b",160,false,Some(false),false);
        groups.insert("side",220,true,Some(false),false);
        let mut rng=NativeUnityIntRng::from_state([1,2,3,4]);
        let mut calls=Vec::new();
        assert_eq!(native_random_partition_maxima(&groups.maxima[0],&groups.maxima[1],|lo,hi|{
            calls.push((lo,hi));Some(rng.range(lo,hi))
        }),Some((Some("b"),Some("side"))));
        assert_eq!(calls,[(0,2),(0,1)]);
        assert_eq!(rng.state(),[3,4,2061,6175]);
        assert_eq!(native_random_partition_maxima::<u8>(&[],&[],|_,_|panic!("empty groups")),Some((None,None)));
        assert_eq!(native_random_partition_maxima(&[],&[(1,220)],|lo,hi|{
            assert_eq!((lo,hi),(0,1));Some(0)
        }),Some((None,Some(1))));
        assert_eq!(native_random_partition_maxima(&[(1,160)],&[(2,220)],|_,_|None),None);
    }
    #[test]
    fn original_unity_fallback_activation_and_clock_units(){
        use std::cell::Cell;
        assert_eq!(native_unity_wall_ticks(0,0),0x089f7ff5f7b58000);
        assert_eq!(native_unity_wall_ticks(1,2),0x089f7ff5f7b58000+10_000_020);
        assert_eq!(native_unity_monotonic_ns(3,4),3_000_000_004);
        let calls=Cell::new(0);
        let mut service=NativeUnityRngService::new();
        assert!(service.ensure(||native_unity_seed_with(||None,||{
            calls.set(calls.get()+1);
            native_unity_fallback_seed(123456789,987654321,b"abc",1,42,b"xyz")
        })));
        assert_eq!(calls.get(),1);
        assert_eq!(service.state(),Some([3829507213,3045032570,562335213,1751426443]));
        assert!(service.integer(0,2).is_some());
        assert!(service.ensure(||panic!("no second initialization")));
        assert_eq!(native_unity_seed_with(||Some([1,2,3,4]),||panic!("entropy succeeded")),Some([1,2,3,4]));
    }
    #[test]
    fn original_unity_short_hash_and_fallback_layout(){
        assert_eq!(native_unity_short_hash(b""),Some([0x232706fc6bf50919,0x8b72ee65b4e851c7]));
        let bytes:Vec<u8>=(0..48).collect();
        assert_eq!(native_unity_short_hash(&bytes),Some([0x99813df6e1aff986,0x318eb6f6552a98c2]));
        assert_eq!(native_unity_fallback_seed(123456789,987654321,b"abc",1,42,b"xyz"),Some([3829507213,3045032570,562335213,1751426443]));
        assert_eq!(native_unity_fallback_seed(123456789,987654321,b"abc\0ignored",1,42,b"xyz"),Some([3829507213,3045032570,562335213,1751426443]));
        assert!(native_unity_short_hash(&[0;192]).is_none());
    }
    #[test]
    fn original_unity_service_lifecycle_and_shared_calls(){
        let mut service=NativeUnityRngService::new();
        assert_eq!(service.integer(0,2),None);
        assert!(service.ensure(||Some([1,2,3,4])));
        assert!(service.ensure(||panic!("must not reseed at next round or tick")));
        assert_eq!(service.integer(0,1),Some(0));
        assert_eq!(service.state(),Some([2,3,4,2061]));
        assert_eq!(service.float(0.,1.).unwrap().to_bits(),0x3f7fcfc2);
        assert_eq!(service.state(),Some([3,4,2061,6175]));
        let group=[("a",130),("b",130),("c",130)];
        assert_eq!(native_random_maximum(&group,|lo,hi|service.integer(lo,hi)),Some("b"));
        assert_eq!(service.state(),Some([4,2061,6175,4]));
        assert_eq!(native_random_maximum::<u8>(&[],|lo,hi|service.integer(lo,hi)),None);
        assert_eq!(service.state(),Some([4,2061,6175,4]));
        let mut failed=NativeUnityRngService::new();
        assert!(!failed.ensure(||None));
        assert!(!failed.ensure(||panic!("must not retry failed initializer per tick")));
        assert_eq!(failed.float(0.,1.),None);
        failed.bind([1,2,3,4]);
        assert!(failed.ensure(||panic!("explicit snapshot already bound")));
    }
    #[test]
    fn original_unity_entropy_and_float_range(){
        let bytes=[1,0,0,0,2,0,0,0,3,0,0,0,4,0,0,0];
        assert_eq!(native_unity_read_seed(&bytes[..]),Some([1,2,3,4]));
        assert_eq!(native_unity_read_seed(&bytes[..15]),None);
        assert_eq!(NATIVE_UNITY_INITIAL_BLOCK,[0,1,1812433254,1900727103]);
        let mut rng=NativeUnityIntRng::from_state([1,2,3,4]);
        let t=(2061_f32)*f32::from_bits(0x34000001);
        assert_eq!(rng.range_float(-3.,7.).to_bits(),(t*(-3.)+(1.-t)*7.).to_bits());
        assert_eq!(rng.state(),[2,3,4,2061]);
        assert_eq!(rng.range(0,100),75);
        assert_eq!(rng.range_float(5.,5.),5.);
        assert_eq!(rng.state(),[4,2061,6175,4]);
        // Mask endpoints and reversed bounds use the same interpolation.
        let mut zero=NativeUnityIntRng::from_state([0,2,3,0]);
        assert_eq!(zero.range_float(9.,-2.),-2.);
        let mut one=NativeUnityIntRng::from_state([0,2,3,0x7ffff0]);
        assert_eq!(one.range_float(9.,-2.),9.);
    }
    #[test]
    fn original_unity_state_transition_and_signed_ranges(){
        let mut rng=NativeUnityIntRng::from_state([1,2,3,4]);
        let words=[2061,6175,4,8224,4194381,8396986];
        for expected in words{assert_eq!(rng.next_u32(),expected);}
        assert_eq!(rng.state(),[4,8224,4194381,8396986]);
        let mut rng=NativeUnityIntRng::from_state([1,2,3,4]);
        assert_eq!(rng.range(9,9),9);
        assert_eq!(rng.state(),[1,2,3,4]);
        assert_eq!(rng.range(0,1),0);
        assert_eq!(rng.state(),[2,3,4,words[0]]);
        assert_eq!(rng.range(-5,5),-5+(words[1]%10) as i32);
        assert_eq!(rng.range(5,-5),5-(words[2]%10) as i32);
        let mut rng=NativeUnityIntRng::from_state([1,2,3,4]);
        assert_eq!(rng.range(i32::MIN,i32::MAX),i32::MIN.wrapping_add(words[0] as i32));
        let group=[("a",130),("b",130)];
        let mut rng=NativeUnityIntRng::from_state([1,2,3,4]);
        assert_eq!(native_random_maximum(&group,|lo,hi|Some(rng.range(lo,hi))),
                   Some(group[(words[0]%2) as usize].0));
    }
    #[test]
    fn original_range_bounds_order_and_single_call(){
        let group=[("first",130),("second",130),("third",130)];
        for index in 0..3{
            let mut calls=0;
            let picked=native_random_maximum(&group,|lo,hi|{
                calls+=1;assert_eq!((lo,hi),(0,3));Some(index)
            });
            assert_eq!(picked,Some(group[index as usize].0));assert_eq!(calls,1);
        }
        assert_eq!(native_random_maximum(&group,|_,_|Some(-1)),None);
        assert_eq!(native_random_maximum(&group,|_,_|Some(3)),None);
        assert_eq!(native_random_maximum(&group,|_,_|None),None);
        assert_eq!(native_random_maximum::<u8>(&[],|_,_|panic!("empty group must not draw")),None);
        assert_eq!(native_random_maximum(&group[..1],|lo,hi|{
            assert_eq!((lo,hi),(0,1));Some(0)
        }),Some("first"));
    }
    #[test]
    fn down_kick_ties_are_distinct_from_unknown_admission(){
        use DownKickCandidate::*;
        let rows=[(Sweep,Some(true)),(LowKick,Some(true)),(TitanLowKick,Some(true))];
        let group=source_down_kick_maxima(&rows).unwrap();
        assert_eq!(group,vec![(LowKick,160),(TitanLowKick,160)]);
        assert_eq!(source_down_kick_selection(&rows),DownKickSelection::Unresolved);
        assert_eq!(native_random_maximum(&group,|_,_|Some(1)),Some(TitanLowKick));
        assert!(source_down_kick_maxima(&[(LowKick,Some(true)),(TitanLowKick,None)]).is_none());
        assert_eq!(source_down_kick_bounds(&[(Sweep,Some(true)),(SuckerKick,None)]),Some((vec![(Sweep,120)],Some(165))));
        assert_eq!(source_down_kick_bounds(&[(TitanLowKick,None)]),Some((vec![],Some(160))));
        assert_eq!(source_down_kick_bounds(&[(Sweep,Some(false))]),Some((vec![],None)));
        assert_eq!(source_down_kick_maxima(&[(LowKick,Some(true)),(Sweep,None)]),Some(vec![(LowKick,160)]));
        assert_eq!(source_down_kick_maxima(&[(Sweep,Some(false))]),Some(vec![]));
    }
}
#[cfg(test)]
mod down_kick_predicate_tests{
    use super::*;
    use DownKickCandidate::*;
    use DownKickSelection::{Unique,Unresolved};
    fn context<'a>(tags:&'a [&'a str],perks:&'a [&'a str])->DownKickContext<'a>{
        DownKickContext{local:AdvancedAttackContext{
            owned_perks:perks,skeleton_is_source_type:true,gatekeeper:false,
            current_animation_tags:tags,current_move:"Idle",semi_uninterrupt:false,
            uninterrupt:false,round_is_fight:true,mod_titan:false,mod_no_move:false},
            titan_giant_sword:Some(false),enemy_pivot_x:Some(101.),
            enemy_nodes_x:[Some(111.);6],enemy_fall_or_physical:None}
    }
    fn select(c:&DownKickContext<'_>,double:bool)->DownKickSelection{
        let rows=[Sweep,DoubleSweep,LowKick,TitanLowKick,SuckerKick];
        let evaluated:Vec<_>=rows.into_iter().filter(|a|double||*a!=DoubleSweep)
            .map(|a|(a,a.eligibility(c))).collect();
        source_down_kick_selection(&evaluated)
    }
    #[test]fn native_key_pressed_routes_preserve_distinct_flags(){
        use NativeEventProducerPath::*;
        assert_eq!(KeyPressedDefault.route(),NativeEventRoute{code:2,event_flag:false,interval_end_queue:false});
        assert_eq!(KeyPressedAlternate.route(),NativeEventRoute{code:2,event_flag:true,interval_end_queue:false});
        for path in [KeyReleased,AnimationStart,AnimationEnd,AnimationInterrupted,IntervalStart,EveryFrame]{
            assert!(!path.route().event_flag);
            assert!(!path.route().interval_end_queue);
        }
        assert_eq!(IntervalEnd.route(),NativeEventRoute{code:13,event_flag:false,interval_end_queue:true});
    }
    #[test]fn native_alternate_key_countdown_emits_only_after_zero(){
        use NativeAlternateKeyEffect::*;
        let mut gate=NativeAlternateKeyGate{counter:2,one_shot:false};
        assert_eq!(gate.advance(true,true),NoChange);
        assert_eq!(gate.counter,1);
        assert_eq!(gate.advance(true,true),NoChange);
        assert_eq!(gate.counter,0);
        assert_eq!(gate.advance(true,true),ClearContext{emit_alternate:true});
        assert_eq!(gate.counter,-1);
        assert!(!gate.one_shot);
        assert_eq!(gate.advance(true,true),NoChange);
    }
    #[test]fn native_alternate_key_unchecked_bypasses_gate(){
        use NativeAlternateKeyEffect::*;
        let mut gate=NativeAlternateKeyGate{counter:3,one_shot:true};
        let before=gate;
        assert_eq!(gate.advance(false,true),ClearContext{emit_alternate:true});
        assert_eq!(gate,before);
        assert_eq!(gate.advance(false,false),ClearContext{emit_alternate:false});
        assert_eq!(gate,before);
    }
    #[test]fn native_alternate_key_negative_counter_consumes_existing_flag(){
        use NativeAlternateKeyEffect::*;
        let mut gate=NativeAlternateKeyGate{counter:i32::MIN,one_shot:true};
        assert_eq!(gate.advance(true,true),ClearContext{emit_alternate:true});
        assert_eq!(gate.counter,i32::MIN);
        assert!(!gate.one_shot);
        assert_eq!(gate.advance(true,true),NoChange);
    }
    #[test]fn native_alternate_key_missing_controller_still_clears_context(){
        use NativeAlternateKeyEffect::*;
        let mut gate=NativeAlternateKeyGate{counter:0,one_shot:false};
        assert_eq!(gate.advance(true,false),ClearContext{emit_alternate:false});
        assert_eq!(gate.counter,-1);
        assert!(!gate.one_shot);
        assert_eq!(gate.advance(true,true),NoChange);
    }
    #[test]fn source_tactic_type_preserves_xml_spelling(){
        use NativeTacticMode::*;
        assert_eq!(NativeTacticMode::from_xml_type("Random"),TacticRandom);
        assert_eq!(NativeTacticMode::from_xml_type("Tabular"),TacticTabular);
        for unknown in ["","random","TacticRandom"," Tabular"]{
            assert_eq!(NativeTacticMode::from_xml_type(unknown),TacticNone);
        }
    }
    #[test]fn source_random_interval_writes_exact_ordered_delay(){
        let mut gate=NativeAlternateKeyGate{counter:-1,one_shot:true};
        assert!(gate.source_interval_changed("Uninterrupt",Some(&["MiddleHit","SweepHit"]),|lo,hi|{
            assert_eq!((lo,hi),(15,20));19
        }));
        assert_eq!(gate.counter,20);
        assert!(gate.one_shot);
        assert!(gate.source_interval_changed("SelfUninterrupt",Some(&["Step"]),|lo,hi|{
            assert_eq!((lo,hi),(0,0));0
        }));
        assert_eq!(gate.counter,1);
    }
    #[test]fn source_random_interval_distinguishes_missing_and_empty_move(){
        let mut gate=NativeAlternateKeyGate{counter:9,one_shot:true};
        assert!(!gate.source_interval_changed("uninterrupt",Some(&["Step"]),|_,_|panic!("draw")));
        assert!(!gate.source_interval_changed("Uninterrupt",None,|_,_|panic!("draw")));
        assert_eq!(gate.counter,9);
        assert!(gate.source_interval_changed("Uninterrupt",Some(&[]),|_,_|panic!("draw")));
        assert_eq!(gate.counter,0);
        assert!(gate.one_shot);
    }
    #[test]fn source_random_interval_countdown_reaches_alternate_once(){
        let mut gate=NativeAlternateKeyGate::default();
        assert!(gate.source_interval_changed("SelfUninterrupt",Some(&["Controlled"]),|lo,hi|{
            assert_eq!((lo,hi),(0,10));0
        }));
        assert_eq!(gate.advance(true,true),NativeAlternateKeyEffect::NoChange);
        assert_eq!(gate.advance(true,true),NativeAlternateKeyEffect::ClearContext{emit_alternate:true});
        assert_eq!(gate.advance(true,true),NativeAlternateKeyEffect::NoChange);
    }
    #[test]fn native_actor_gate_constructor_starts_inactive(){
        let mut gate=NativeAlternateKeyGate::default();
        assert_eq!(gate.counter,-1);
        assert!(!gate.one_shot);
        assert_eq!(gate.advance(true,true),NativeAlternateKeyEffect::NoChange);
    }
    #[test]fn native_tactic_mode_is_not_actor_identity(){
        use NativeTacticMode::*;
        assert_eq!(NativeTacticMode::from_raw(0),Some(TacticNone));
        assert_eq!(NativeTacticMode::from_raw(1),Some(TacticRandom));
        assert_eq!(NativeTacticMode::from_raw(2),Some(TacticTabular));
        assert_eq!(NativeTacticMode::from_raw(-1),None);
        assert_eq!(NativeTacticMode::from_raw(3),None);
    }
    #[test]fn native_alternate_delay_rule_order_precedes_move_name_order(){
        let rules=[
            NativeAlternateDelayRule{name:"first",min_inclusive:3,max_exclusive:7},
            NativeAlternateDelayRule{name:"second",min_inclusive:20,max_exclusive:30},
        ];
        let mut draws=0;
        let result=native_alternate_delay(&rules,&["second","first","first"],|min,max|{
            draws+=1;assert_eq!((min,max),(3,7));6
        });
        assert_eq!(result,7);
        assert_eq!(draws,1);
    }
    #[test]fn native_alternate_delay_no_match_does_not_draw(){
        let rules=[NativeAlternateDelayRule{name:"Exact",min_inclusive:1,max_exclusive:4}];
        assert_eq!(native_alternate_delay(&rules,&["exact"],|_,_|panic!("unexpected draw")),0);
        assert_eq!(native_alternate_delay(&[],&["Exact"],|_,_|panic!("unexpected draw")),0);
    }
    #[test]fn native_alternate_delay_uses_wrapping_arm_add(){
        let rules=[NativeAlternateDelayRule{name:"A",min_inclusive:i32::MAX,max_exclusive:i32::MAX}];
        assert_eq!(native_alternate_delay(&rules,&["A"],|lo,hi|{
            assert_eq!(lo,hi);lo
        }),i32::MIN);
    }
    #[test]fn native_actor_counter_setter_preserves_one_shot(){
        let mut gate=NativeAlternateKeyGate{counter:4,one_shot:true};
        for value in [-1,0,9,i32::MIN]{
            gate.set_counter(value);
            assert_eq!(gate.counter,value);
            assert!(gate.one_shot);
        }
        gate.clear_one_shot();
        assert_eq!(gate.counter,i32::MIN);
        assert!(!gate.one_shot);
    }
    #[test]fn native_actor_update_guards_do_not_consume_counter_or_flag(){
        let mut gate=NativeAlternateKeyGate{counter:0,one_shot:true};
        let before=gate;
        for (local,global,state,mode) in [
            (false,false,2,Some(1)),(true,false,1,Some(1)),
            (false,true,0,Some(1)),(true,true,2,None),
            (true,false,2,Some(0)),(true,true,2,Some(3))
        ]{
            assert_eq!(gate.actor_update(local,global,state,mode,true),NativeActorKeyRoute::NoChange);
            assert_eq!(gate,before);
        }
    }
    #[test]fn native_actor_update_mode_one_uses_checked_gate(){
        let mut gate=NativeAlternateKeyGate{counter:1,one_shot:false};
        assert_eq!(gate.actor_update(false,true,2,Some(1),true),
            NativeActorKeyRoute::Alternate(NativeAlternateKeyEffect::NoChange));
        assert_eq!(gate.counter,0);
        assert_eq!(gate.actor_update(true,false,2,Some(1),true),
            NativeActorKeyRoute::Alternate(NativeAlternateKeyEffect::ClearContext{emit_alternate:true}));
        assert_eq!(gate.counter,-1);
        assert!(!gate.one_shot);
    }
    #[test]fn native_actor_update_mode_two_does_not_consume_gate(){
        let mut gate=NativeAlternateKeyGate{counter:0,one_shot:true};
        let before=gate;
        for controller in [true,false]{
            assert_eq!(gate.actor_update(true,false,2,Some(2),controller),
                NativeActorKeyRoute::DirectSelection);
            assert_eq!(gate,before);
        }
    }
    #[test]fn native_rng_unsigned_range_preserves_float_conversion_and_wrapping(){
        let mut rng=NativeScoreRng::from_seed(1);
        assert_eq!(rng.next_u32_range(10,20),15);
        assert_eq!(rng.state(),377401575);
        let mut rng=NativeScoreRng::from_seed(1);
        assert_eq!(rng.next_u32_range(10,10),10);
        assert_eq!(rng.state(),377401575);
        let mut rng=NativeScoreRng::from_seed(1);
        let mut reference=rng;
        let delta=2_u32.wrapping_sub(10);
        assert_eq!(rng.next_u32_range(10,2),10_u32.wrapping_add((reference.next_fraction()*delta as f32) as u32));
    }
    #[test]fn native_rng_float_range_keeps_original_operation_order(){
        let mut rng=NativeScoreRng::from_seed(1);
        let mut reference=rng;
        assert_eq!(rng.next_f32_range(4.0,-2.0),reference.next_fraction()*(-6.0)+4.0);
        assert_eq!(rng.state(),reference.state());
    }
    #[test]fn native_rng_chance_shortcut_preserves_state_and_strict_boundary(){
        let mut rng=NativeScoreRng::from_seed(1);
        assert!(rng.global_chance(101.0,100.0));
        assert_eq!(rng.state(),1);
        assert!(!rng.global_chance(0.0,100.0));
        assert_eq!(rng.state(),377401575);
        let mut rng=NativeScoreRng::from_seed(1);
        let mut reference=rng;
        let boundary=reference.next_scaled(100.0);
        assert!(!rng.next_chance(boundary,100.0));
        assert_eq!(rng.state(),reference.state());
    }
    #[test]fn native_rng_reseed_from_draw_overwrites_both_fields(){
        let mut rng=NativeScoreRng::from_seed(1);
        let seed=rng.reseed_from_draw();
        assert_eq!(seed,2207055104);
        assert_eq!(rng.state(),seed);
        assert_eq!(rng.seed(),Some(seed));
        let mut reference=NativeScoreRng::from_seed(seed);
        assert_eq!(rng.next_word(),reference.next_word());
    }
    #[test]fn native_rng_seed_and_live_state_are_separate(){
        let mut rng=NativeScoreRng::from_seed(0xffff_ffff);
        assert_eq!(rng.seed(),Some(0xffff_ffff));
        assert_eq!(rng.state(),0xffff_ffff);
        rng.next_word();
        assert_ne!(rng.state(),0xffff_ffff);
        assert_eq!(rng.seed(),Some(0xffff_ffff));
        rng.reseed(1);
        assert_eq!(rng.seed(),Some(1));
        assert_eq!(rng.state(),1);
        assert_eq!(rng.next_word(),1103527590);
    }
    #[test]fn native_rng_ticks_seed_uses_low_32_bits_without_masking(){
        let ticks=0x08df_1234_fedc_ba98_i64;
        let mut rng=NativeScoreRng::from_utc_ticks(ticks);
        assert_eq!(rng.state(),0xfedc_ba98);
        assert_eq!(rng.seed(),Some(0xfedc_ba98));
        assert_eq!(rng.reseed_utc_ticks(0x08df_1235_0000_0001),1);
        assert_eq!(rng.next_word(),1103527590);
    }
    #[test]fn native_rng_state_snapshot_does_not_invent_saved_seed(){
        let mut captured=NativeScoreRng::from_state(377401575);
        let mut restored=NativeScoreRng::from_snapshot(377401575,1);
        assert_eq!(captured.seed(),None);
        assert_eq!(restored.seed(),Some(1));
        assert_eq!(captured.next_word(),restored.next_word());
        assert_eq!(restored.seed(),Some(1));
        captured.reseed(7);
        assert_eq!(captured.seed(),Some(7));
    }
    #[test]fn native_lcg_matches_original_unsigned_recurrence(){
        let mut rng=NativeScoreRng::from_state(1);
        for expected in [1103527590,377401575,662824084,1147902781,2035015474]{
            assert_eq!(rng.next_word(),expected);
            assert_eq!(rng.state(),expected);
        }
        let mut a=NativeScoreRng::from_state(0xffff_ffff);
        let mut b=NativeScoreRng::from_state(0x7fff_ffff);
        assert_eq!(a.next_word(),b.next_word());
    }
    #[test]fn native_lcg_fraction_consumes_exactly_two_words(){
        let mut rng=NativeScoreRng::from_state(1);
        assert_eq!(rng.next_fraction().to_bits(),0x3f038cfd);
        assert_eq!(rng.state(),377401575);
        assert_eq!(rng.next_word(),662824084);
    }
    #[test]fn native_weighted_rng_consumption_is_conditional(){
        let mut rng=NativeScoreRng::from_state(1);
        assert_eq!(native_weighted_index_with_rng(&[Some(0.0_f32)],None,Some,&mut rng),Some(-1));
        assert_eq!(rng.state(),1);
        assert_eq!(native_weighted_index_with_rng(&[Some(1.0_f32),Some(1.0)],None,Some,&mut rng),Some(1));
        assert_eq!(rng.state(),377401575);
    }
    #[test]fn native_score_exp2_uses_confirmed_mode_zero(){
        let mut input=NativeResolvedScore{
            features:NativeScoreFeatures{f10:0.0,f14:0.0,f18:0.0,f1c:0.0,
                i20:0,i28:0,i24:0,f30:0.0,i34:0,f38:0.0},
            coefficients:[0.0;10],bias:1.0,correction_rows:&[],
            related_first:0.0,related_second:0.0,bonus:None,
            mode:0,center:4.0,positive:8.0,negative:2.0,
        };
        assert_eq!(native_evaluate_score(&input),Some(6.0));
        input.bias=-1.0;
        assert_eq!(native_evaluate_score(&input),Some(3.0));
        input.bias=0.0;
        assert_eq!(native_evaluate_score(&input),Some(4.0));
    }
    #[test]fn native_resolved_score_composes_base_corrections_and_mode(){
        let mut input=NativeResolvedScore{
            features:NativeScoreFeatures{f10:0.0,f14:0.0,f18:0.0,f1c:0.0,
                i20:0,i28:0,i24:0,f30:0.0,i34:0,f38:0.0},
            coefficients:[0.0;10],bias:0.25,correction_rows:&[],
            related_first:0.125,related_second:0.0,bonus:Some(0.125),
            mode:1,center:4.0,positive:8.0,negative:2.0,
        };
        assert_eq!(native_evaluate_resolved_score(&input,|_|panic!("mode one")),Some(6.0));
        input.mode=0;
        assert_eq!(native_evaluate_resolved_score(&input,|x|{assert_eq!(x,-0.5);Some(0.25)}),Some(7.0));
        assert_eq!(native_evaluate_resolved_score(&input,|_|None),None);
        input.mode=2;
        assert_eq!(native_evaluate_resolved_score(&input,|_|panic!("unknown mode")),Some(0.0));
    }
    #[test]fn native_second_pass_filters_then_selects_and_preserves_duplicates(){
        let result=native_additional_second_pass(vec![1,2,3,2,4],
            |a,b|Some(a==1&&b==2),|a|Some(a!=3),
            |rows|{assert_eq!(rows,[2,2,4]);Some(0)},
            |selected,candidate|Some(selected==candidate));
        assert_eq!(result,Some(vec![2,2]));
    }
    #[test]fn native_second_pass_no_index_does_not_run_compatibility(){
        assert_eq!(native_additional_second_pass(vec![1,2],|_,_|Some(false),
            |_|Some(true),|_|Some(-1),|_,_|panic!("no selected candidate")),Some(vec![]));
        assert_eq!(native_additional_second_pass(vec![1],|_,_|Some(false),
            |_|Some(false),|_|panic!("empty selection"),|_,_|panic!("empty selection")),Some(vec![]));
    }
    #[test]fn native_second_pass_unknown_conditions_remain_unresolved(){
        assert_eq!(native_additional_second_pass(vec![1],|_,_|Some(false),
            |_|None,|_|panic!("unresolved eligibility"),|_,_|Some(true)),None);
        assert_eq!(native_additional_second_pass(vec![1],|_,_|Some(false),
            |_|Some(true),|_|None,|_,_|Some(true)),None);
        assert_eq!(native_additional_second_pass(vec![1],|_,_|Some(false),
            |_|Some(true),|_|Some(0),|_,_|None),None);
    }
    #[test]fn native_rng_fraction_preserves_two_words_three_denominators(){
        use std::cell::RefCell;
        let calls=RefCell::new(Vec::new());
        let mut words=[2_u32,3].into_iter();
        let mut denominators=[4_u32,8,2].into_iter();
        let value=native_rng_fraction(||{calls.borrow_mut().push('w');words.next()},
            ||{calls.borrow_mut().push('d');denominators.next()});
        assert_eq!(value,Some(0.6875));
        assert_eq!(*calls.borrow(),['w','d','w','d','d']);
        assert_eq!(native_rng_fraction(||None,||Some(4)),None);
    }
    #[test]fn native_rng_fraction_converts_words_as_unsigned(){
        let mut words=[u32::MAX,0].into_iter();
        assert_eq!(native_rng_fraction(||words.next(),||Some(u32::MAX)),Some(1.0));
    }
    #[test]fn native_score_name_matches_only_exact_name_or_alias(){
        assert_eq!(native_score_name_matches("LowKick",None,"LowKick"),Some(true));
        assert_eq!(native_score_name_matches("LowKick",Some(&["Kick"]),"Kick"),Some(true));
        assert_eq!(native_score_name_matches("LowKick",Some(&["Kick"]),"kick"),Some(false));
        assert_eq!(native_score_name_matches("LowKick",None,"Kick"),None);
    }
    #[test]fn native_related_score_uses_first_identity_and_zero_if_absent(){
        let entries=[(1,2.0),(1,3.0),(2,-1.0)];
        assert_eq!(native_score_related_correction(&1,Some(&entries)),Some(2.0));
        assert_eq!(native_score_related_correction(&2,Some(&entries)),Some(-1.0));
        assert_eq!(native_score_related_correction(&3,Some(&entries)),Some(0.0));
        assert_eq!(native_score_related_correction(&3,None),None);
    }
    #[test]fn native_score_corrections_preserve_native_accumulation_order(){
        let rows=[([1.0,2.0,3.0],[2.0,3.0,4.0]),([0.0,1.0,0.0],[0.0,-2.0,0.0])];
        assert_eq!(native_score_corrections(1.0,&rows,3.0,-1.0,Some(4.0)),25.0);
        assert_eq!(native_score_corrections(1.0,&[],3.0,-1.0,None),3.0);
        // Group the three terms before adding the row to the total.
        assert_eq!(native_score_corrections(1.0,&[([1.0;3],[1e20,-1e20,2.0])],0.0,0.0,None),3.0);
    }
    #[test]fn native_score_base_preserves_feature_order_and_complements(){
        let f=NativeScoreFeatures{f10:2.0,f14:3.0,f18:0.25,f1c:0.5,
            i20:4,i28:5,i24:6,f30:7.0,i34:8,f38:9.0};
        let expected=[2.0,3.0,0.75,0.5,4.0,5.0,6.0,7.0,8.0,9.0];
        for i in 0..10{
            let mut c=[0.0;10];c[i]=1.0;
            assert_eq!(native_score_base(f,c,0.0),expected[i]);
        }
        assert_eq!(native_score_base(f,[1.0;10],2.0),47.25);
    }
    #[test]fn native_score_mode_one_saturates_both_sides(){
        assert_eq!(native_score_mode_one(0.0,4.0,8.0,2.0),4.0);
        assert_eq!(native_score_mode_one(0.5,4.0,8.0,2.0),6.0);
        assert_eq!(native_score_mode_one(-0.5,4.0,8.0,2.0),3.0);
        assert_eq!(native_score_mode_one(2.0,4.0,8.0,2.0),8.0);
        assert_eq!(native_score_mode_one(-2.0,4.0,8.0,2.0),2.0);
        assert!(native_score_mode_one(f32::NAN,4.0,8.0,2.0).is_nan());
    }
    #[test]fn native_score_mode_zero_requires_original_unary_result(){
        assert_eq!(native_score_mode_zero(-0.5,4.0,8.0,2.0,|x|{assert_eq!(x,-0.5);Some(0.25)}),Some(2.5));
        assert_eq!(native_score_mode_zero(0.5,4.0,8.0,2.0,|x|{assert_eq!(x,-0.5);Some(0.25)}),Some(7.0));
        assert_eq!(native_score_mode_zero(0.5,4.0,8.0,2.0,|_|None),None);
    }
    #[test]fn native_weight_draw_scales_without_clamping(){
        assert_eq!(native_scale_weight_draw(6.0,0.25),1.5);
        assert_eq!(native_scale_weight_draw(6.0,1.0),6.0);
        assert_eq!(native_scale_weight_draw(6.0,1.5),9.0);
    }
    #[test]fn native_score_rule_returns_first_matching_weight_only(){
        let rules=[("a",2_f32),("b",3_f32),("",5_f32)];
        let mut evaluated=Vec::new();
        let value=native_first_matching_score(&rules,|_|Some(true),|v|{
            evaluated.push(*v);Some(*v)
        });
        assert_eq!(value,Some(2.0));
        assert_eq!(evaluated,[2.0]);
    }
    #[test]fn native_score_default_is_unconditional_in_original_position(){
        let rules=[("a",2_f32),("",5_f32),("b",3_f32)];
        let mut checked=Vec::new();
        let value=native_first_matching_score(&rules,|name|{
            checked.push(name.to_owned());Some(false)
        },|v|Some(*v));
        assert_eq!(value,Some(5.0));
        assert_eq!(checked,[String::from("a")]);
        assert_eq!(native_first_matching_score(&[("",7_f32)],|_|panic!("default predicate"),|v|Some(*v)),Some(7.0));
    }
    #[test]fn native_score_rule_returns_zero_when_no_rule_matches(){
        assert_eq!(native_first_matching_score(&[("a",2_f32)],|_|Some(false),|_|panic!("unmatched evaluator")),Some(0.0));
        assert_eq!(native_first_matching_score::<f32>(&[],|_|None,|_|None),Some(0.0));
    }
    #[test]fn native_score_rule_does_not_skip_unresolved_first_match(){
        let rules=[("a",2_f32),("",5_f32)];
        assert_eq!(native_first_matching_score(&rules,|_|None,|_|panic!("unresolved predicate")),None);
        assert_eq!(native_first_matching_score(&rules,|_|Some(true),|_|None),None);
    }
    #[test]fn native_weighted_selection_uses_strict_negative_remainder(){
        let candidates=[Some(1_f32),Some(2_f32),Some(3_f32)];
        let choose=|threshold|native_weighted_candidate_index(&candidates,None,Some,|sum|{
            assert_eq!(sum,6.0);Some(threshold)
        });
        assert_eq!(choose(0.0),Some(0));
        assert_eq!(choose(1.0),Some(1));
        assert_eq!(choose(3.0),Some(2));
        assert_eq!(choose(6.0),Some(-1));
    }
    #[test]fn native_weighted_selection_recomputes_weights_in_order(){
        let mut calls=Vec::new();
        let index=native_weighted_candidate_index(&[Some(1),Some(2),Some(3)],None,
            |n|{calls.push(n);Some(n as f32)},|_|Some(1.0));
        assert_eq!(index,Some(1));
        assert_eq!(calls,[1,2,3,1,2]);
    }
    #[test]fn native_weighted_selection_preserves_null_and_fallback_behavior(){
        let candidates=[None,Some(2_f32),None,Some(3_f32)];
        assert_eq!(native_weighted_candidate_index(&candidates,None,Some,|_|Some(2.0)),Some(1));
        assert_eq!(native_weighted_candidate_index(&candidates,Some(1.0),Some,|_|Some(3.0)),Some(2));
    }
    #[test]fn native_weighted_selection_distinguishes_unknown_and_no_selection(){
        let candidates=[Some(1_f32),Some(-1_f32)];
        assert_eq!(native_weighted_candidate_index(&candidates,None,Some,|_|panic!("nonpositive total")),Some(-1));
        assert_eq!(native_weighted_candidate_index(&[Some(f32::NAN)],None,Some,|_|panic!("unordered total")),Some(-1));
        assert_eq!(native_weighted_candidate_index(&[Some(1)],None,|_|None,|_|Some(0.0)),None);
        assert_eq!(native_weighted_candidate_index(&[Some(1.0)],None,Some,|_|None),None);
    }
    #[test]fn native_dependency_compaction_observes_overwritten_prefix(){
        let filtered=native_additional_dependency_filter(vec![1,2,3],|a,b|
            Some((a==1&&b==2)||(a==3&&b==1)));
        assert_eq!(filtered,Some(vec![2,3]));
    }
    #[test]fn native_dependency_compaction_preserves_order_and_duplicates(){
        let filtered=native_additional_dependency_filter(vec![3,1,3,2],|_,_|Some(false));
        assert_eq!(filtered,Some(vec![3,1,3,2]));
        assert_eq!(native_additional_dependency_filter(vec![1,2],|a,b|Some(a==b)),Some(vec![]));
    }
    #[test]fn native_dependency_compaction_rejects_unresolved_membership(){
        assert_eq!(native_additional_dependency_filter(vec![1,2],|_,_|None),None);
        assert_eq!(native_additional_dependency_filter(vec![1,2],|a,b|
            if a==b{Some(true)}else{None}),Some(vec![]));
    }
    #[test]fn native_additional_selector_index_is_signed_and_bounds_checked(){
        let candidates=[Sweep,LowKick,TitanLowKick];
        assert_eq!(native_additional_selected_index(&candidates,-1),None);
        assert_eq!(native_additional_selected_index(&candidates,0),Some(Sweep));
        assert_eq!(native_additional_selected_index(&candidates,2),Some(TitanLowKick));
        assert_eq!(native_additional_selected_index(&candidates,3),None);
        assert_eq!(native_additional_selected_index::<DownKickCandidate>(&[],0),None);
    }
    #[test]fn native_additional_group_keeps_lower_priority_and_duplicates_selected(){
        let mut groups=NativeCandidateGroups::new();
        groups.insert(Sweep,120,false,Some(true),false);
        groups.insert(LowKick,160,false,Some(true),false);
        groups.insert(DoubleSweep,130,false,Some(false),false);
        assert_eq!(groups.maxima[0],[(LowKick,160)]);
        assert_eq!(groups.additional_for_handler(Some(LowKick)),
                   Some(vec![Sweep,LowKick,LowKick]));
    }
    #[test]fn native_additional_group_skips_no_animation_and_second_pass(){
        let mut groups=NativeCandidateGroups::new();
        groups.insert(1,120,true,Some(true),false);
        groups.insert(2,160,false,Some(true),true);
        groups.insert(3,165,false,Some(false),false);
        assert_eq!(groups.maxima[0],[(3,165)]);
        assert_eq!(groups.maxima[1],[(1,120)]);
        assert_eq!(groups.additional_for_handler(Some(3)),Some(vec![]));
    }
    #[test]fn native_additional_group_does_not_invent_unknown_event_flag(){
        let mut groups=NativeCandidateGroups::new();
        groups.insert(Sweep,120,false,None,false);
        groups.insert(LowKick,160,false,Some(true),false);
        assert_eq!(groups.maxima[0],[(LowKick,160)]);
        assert_eq!(groups.additional_for_handler(Some(LowKick)),None);
    }
    #[test]fn native_additional_group_without_selected_animated_preserves_order(){
        let mut groups=NativeCandidateGroups::new();
        groups.insert(1,0,false,Some(true),false);
        groups.insert(2,0,false,Some(true),false);
        assert_eq!(groups.additional_for_handler(None),Some(vec![1,2]));
    }
    #[test]fn native_no_animation_partitions_have_independent_maxima(){
        // Synthetic candidate IDs exercise the native partition helper;
        // these are not claimed to be additional original move rows.
        let mut groups=[Vec::new(),Vec::new()];
        insert_native_partition(&mut groups,0,120,false);
        insert_native_partition(&mut groups,1,160,false);
        insert_native_partition(&mut groups,2,200,true);
        insert_native_partition(&mut groups,3,160,false);
        insert_native_partition(&mut groups,4,190,true);
        insert_native_partition(&mut groups,5,200,true);
        assert_eq!(groups[0],[(1,160),(3,160)]);
        assert_eq!(groups[1],[(2,200),(5,200)]);
        insert_native_partition(&mut groups,6,165,false);
        assert_eq!(groups[0],[(6,165)]);
        assert_eq!(groups[1],[(2,200),(5,200)]);
    }
    #[test]fn original_five_down_kicks_are_all_animated(){
        for candidate in [Sweep,DoubleSweep,LowKick,TitanLowKick,SuckerKick]{
            assert!(!candidate.source_no_animation(),"{candidate:?}");
        }
    }
    #[test]fn native_max_group_keeps_equal_values_and_replaces_lower_group(){
        let mut group=Vec::new();
        insert_native_max_group(&mut group,Sweep,120);
        insert_native_max_group(&mut group,DoubleSweep,130);
        insert_native_max_group(&mut group,LowKick,160);
        insert_native_max_group(&mut group,TitanLowKick,160);
        insert_native_max_group(&mut group,Sweep,120);
        assert_eq!(group,[(LowKick,160),(TitanLowKick,160)]);
        insert_native_max_group(&mut group,SuckerKick,165);
        assert_eq!(group,[(SuckerKick,165)]);
        insert_native_max_group(&mut group,TitanLowKick,160);
        assert_eq!(group,[(SuckerKick,165)]);
    }
    #[test]fn five_down_kick_competitors_keep_tie_unresolved_in_both_orders(){
        let mut rows=[(Sweep,Some(true)),(DoubleSweep,Some(true)),
            (LowKick,Some(true)),(TitanLowKick,Some(true)),(SuckerKick,Some(false))];
        assert_eq!(source_down_kick_selection(&rows),Unresolved);
        rows.reverse();
        assert_eq!(source_down_kick_selection(&rows),Unresolved);
        rows[0].1=None;
        assert_eq!(source_down_kick_selection(&rows),Unresolved);
        rows[0].1=Some(true);
        assert_eq!(source_down_kick_selection(&rows),Unique(SuckerKick));
        rows[0].1=Some(false);rows[1].1=Some(false);
        assert_eq!(source_down_kick_selection(&rows),Unique(LowKick));
    }
    #[test]fn down_kick_group_exhaustive_tristate_and_xml_order(){
        let candidates=[Sweep,DoubleSweep,LowKick,TitanLowKick,SuckerKick];
        let priorities=[120,130,160,160,165];
        let states=[Some(false),Some(true),None];
        // Independent expected result from the five original XML values.
        // Cover every predicate combination and every registration order.
        fn permute(rows:&mut [(DownKickCandidate,Option<bool>);5],i:usize,
                   expected:DownKickSelection){
            if i==rows.len(){
                assert_eq!(source_down_kick_selection(rows),expected,"{rows:?}");
                return
            }
            for j in i..rows.len(){
                rows.swap(i,j);
                permute(rows,i+1,expected);
                rows.swap(i,j);
            }
        }
        for code in 0..243usize{
            let mut n=code;
            let mut rows=candidates.map(|a|(a,Some(false)));
            for row in &mut rows{
                row.1=states[n%3];n/=3;
            }
            let best=(0..5).filter(|&i|rows[i].1==Some(true)).map(|i|priorities[i]).max();
            let expected=match best{
                None if rows.iter().all(|r|r.1==Some(false))=>DownKickSelection::None,
                None=>Unresolved,
                Some(p)=>{
                    let winners:Vec<_>=(0..5).filter(|&i|priorities[i]==p&&rows[i].1==Some(true)).collect();
                    if winners.len()!=1||(0..5).any(|i|priorities[i]>=p&&rows[i].1.is_none()){
                        Unresolved
                    }else{Unique(candidates[winners[0]])}
                }
            };
            permute(&mut rows,0,expected);
        }
    }
    #[test]fn native_down_kick_distance_priority_and_unknown_enemy_membership(){
        let mut c=context(&[],&["PERK_DOUBLE_SWEEP"]);
        assert_eq!(select(&c,false),Unique(Sweep));
        assert_eq!(select(&c,true),Unique(DoubleSweep));
        c.enemy_pivot_x=Some(100.);
        assert_eq!(select(&c,true),Unique(LowKick));
        c.enemy_nodes_x[4]=Some(110.);
        assert_eq!(select(&c,true),Unresolved);
        c.enemy_fall_or_physical=Some(true);
        assert_eq!(select(&c,true),Unique(SuckerKick));
        c.enemy_fall_or_physical=Some(false);
        assert_eq!(select(&c,true),Unique(LowKick));
        c.titan_giant_sword=Some(true);
        assert_eq!(select(&c,true),Unresolved);
        c.local.mod_titan=true;
        assert_eq!(select(&c,true),Unique(TitanLowKick));
        c.local.uninterrupt=true;
        assert_eq!(select(&c,true),DownKickSelection::None);
    }
    #[test]fn native_down_kick_early_sweep_conditions_and_owned_perk(){
        let mut c=context(&["1key","Down"],&["PERK_DOUBLE_SWEEP"]);
        c.local.current_move="Sweep";c.local.semi_uninterrupt=true;
        assert_eq!(Sweep.eligibility(&c),Some(false));
        assert_eq!(select(&c,true),Unique(DoubleSweep));
        c.enemy_pivot_x=Some(99.);
        assert_eq!(select(&c,true),Unique(LowKick));
        c.local.owned_perks=&[];
        c.enemy_pivot_x=None;
        assert_eq!(select(&c,true),Unresolved);
        c.enemy_pivot_x=Some(101.);
        assert_eq!(select(&c,true),DownKickSelection::None);
    }
}
/// Preserve every matched row in its original XML order. No assumed
/// condition/template inheritance and no resolution of priority ties.
pub fn source_down_kick_candidates(event:&KeyEvent,facing:i32)->Vec<DownKickCandidate>{
    use DownKickCandidate::*;
    if event.kind!=KeyEventKind::Pressed||event.key!=native_xml_key_id("Kick")||
        !matches!(facing,1|-1){return Vec::new()}
    let matches=|keys:&[(&str,&str)]|
        KeyCondition::from_xml_keys(keys,false).matches_context(&event.snapshot,false,facing,true);
    if !matches(&[("Kick","Tap"),("Down","Hold")]){return Vec::new()}
    let mut out=vec![Sweep];
    if matches(&[("Kick","Tap"),("Kick","Tap"),("Down","Hold")]){out.push(DoubleSweep);}
    out.extend([LowKick,TitanLowKick,SuckerKick]);
    out
}
/// These five original clips are imported already. Return every matching
/// key candidate; do not grant the perks or bypass native move locks.
pub fn source_advanced_attack_candidates(event:&KeyEvent,facing:i32)->Vec<AdvancedAttack>{
    if event.kind!=KeyEventKind::Pressed||!matches!(facing,1|-1){return Vec::new()}
    let rules:&[(u8,&[(&str,&str)],AdvancedAttack)]=&[
        (10,&[("Kick","Tap"),("Kick","Tap"),("Up","Hold")],AdvancedAttack::DoubleJumpKick),
        (10,&[("Kick","Tap"),("Kick","Tap"),("Down-Forward","Hold")],AdvancedAttack::TwoFootJumpKick),
        (9,&[("Punch","Tap"),("Down-Back","Hold")],AdvancedAttack::ElbowStrike),
        (10,&[("Kick","Tap"),("Kick","Tap"),("Up-Back","Hold")],AdvancedAttack::BackFlipKick),
    ];
    let mut out=Vec::new();
    if source_down_kick_candidates(event,facing).contains(&DownKickCandidate::DoubleSweep){
        out.push(AdvancedAttack::DoubleSweep);
    }
    out.extend(rules.iter().filter_map(|(key,keys,action)|
        (*key==event.key&&KeyCondition::from_xml_keys(keys,false)
            .matches_context(&event.snapshot,false,facing,true)).then_some(*action)));
    out
}
/// Source Keys for ordinary double slash and forward super slash,
/// verified by audit 47561431124. These are key candidates only;
/// the actor/weapon/interval selector is not replaced by this function.
#[derive(Clone,Copy,Debug,PartialEq,Eq)]
pub enum PunchSequence { Double, ForwardSuper }
pub fn source_punch_sequence(event:&KeyEvent,facing:i32)->Option<PunchSequence>{
    if event.kind!=KeyEventKind::Pressed||event.key!=native_xml_key_id("Punch")
        || !matches!(facing,1|-1){return None}
    let matches=|keys:&[(&str,&str)]|
        KeyCondition::from_xml_keys(keys,false).matches_context(&event.snapshot,false,facing,true);
    if !matches(&[("Punch","Tap"),("Punch","Tap")]){return None}
    if matches(&[("Punch","Tap"),("Punch","Tap"),("Forward","Hold")]){
        Some(PunchSequence::ForwardSuper)
    }else{Some(PunchSequence::Double)}
}
/// The original ThrowForward/ThrowThroughTheBack source XML contains
/// Punch Tap + Forward Hold and Punch Tap + Back Hold alternatives
/// (moves.xml SHA pinned in apply_original_stick.py). This is only
/// their shared key gate, not the native throw candidate selector,
/// interval checks, locks or priority ordering.
pub fn source_throw_key_gate(event:&KeyEvent,facing:i32)->bool{
    if event.kind!=KeyEventKind::Pressed||event.key!=native_xml_key_id("Punch")
        || !matches!(facing,1|-1){return false}
    ["Forward","Back"].into_iter().any(|direction|
        KeyCondition::from_xml_keys(&[("Punch","Tap"),(direction,"Hold")],false)
            .matches_context(&event.snapshot,false,facing,true))
}
/// Host input adapter for four verified original combat key IDs.
/// The native history receives edges, never repeated held samples.
/// Physical capture state is deliberately independent of the history's
/// clear/reset flags and of one-shot gameplay commands.
#[derive(Debug,Default)]
pub struct CombatButtonEdges {
    down:[bool;4],
}
impl CombatButtonEdges {
    pub const IDS:[u8;4]=[9,10,11,12];
    /// Samples are in Punch/Kick/Ranged/Magic order. The original
    /// order of simultaneous OS callbacks is not reconstructed here.
    /// Returned snapshots are observational, not the native command queue.
    pub fn sample(&mut self,history:&mut NativeKeyHistory,down:[bool;4])->Vec<KeyEvent>{
        // Existing live callers have not resolved the actor gate yet.
        // Preserve their current admission behavior during migration.
        self.sample_gated(history,&NativePhysicalInputGate::from_resolved_flag(true),down,|_|true)
    }
    /// Physical capture advances even when the actor rejects an edge.
    /// Enabling the actor buffer must not manufacture a fresh press for
    /// a button that was already held. Admission is per press, not release.
    pub fn sample_gated(&mut self,history:&mut NativeKeyHistory,gate:&NativePhysicalInputGate,
        down:[bool;4],mut key_admitted:impl FnMut(u8)->bool)->Vec<KeyEvent>{
        let mut events=Vec::new();
        for (i,key) in Self::IDS.into_iter().enumerate(){
            if self.down[i]==down[i]{continue}
            self.down[i]=down[i];
            let event=if down[i]{gate.press_event(history,key,key_admitted(key))}
                else{gate.release_event(history,key)};
            if let Some(event)=event{events.push(event);}
        }
        events
    }
}
#[derive(Debug)]
pub struct NativeKeyHistory {
    pressed: [bool; KEY_COUNT],
    snapshot: Snapshot,
    read_buffer: Snapshot,
    general_age: u32,
    sequence_age: u32,
}
impl Default for NativeKeyHistory {
    fn default() -> Self {
        Self { pressed: [false; KEY_COUNT], snapshot: Snapshot::default(),
            read_buffer: Snapshot::default(), general_age: 0, sequence_age: 0 }
    }
}
impl NativeKeyHistory {
    fn index(key: u8) -> Option<usize> {
        (key >= 1 && usize::from(key) <= KEY_COUNT).then(|| usize::from(key)-1)
    }
    /// True only when the original key-record down flag changes false->true.
    /// Input must already use the native key identity (not a guessed
    /// player-relative direction or an unmapped Unity touch).
    pub fn press(&mut self, key: u8) -> bool {
        let Some(i) = Self::index(key) else { return false };
        if self.pressed[i] { return false; }
        self.pressed[i] = true;
        self.sequence_age = 0;
        self.snapshot.recent.push(key);
        if self.snapshot.recent.len() > 2 { self.snapshot.recent.remove(0); }
        // GMCMNJPELLH calls BCDGMAJIHMI, EIOAPICFLPF and GMKGCBHJBHI.
        // Clear mode and rebuild the held list from records in ID order.
        self.snapshot.clear_transient();
        self.rebuild_held();
        self.snapshot.classify();
        true
    }
    /// DNMLBBIAHJK (0x31d0498). Run 47558467364 resolved the
    /// shared generic calls: 0x2648e14 Contains, 0x2649718 IndexOf,
    /// 0x2649f98 Remove. Recent keys bypass release-list bookkeeping;
    /// otherwise append a held key to +0x20 and remove it from +0x18.
    /// The caller still owns native event kind 1 dispatch (0x31d0774).
    pub fn release(&mut self,key:u8) {
        let _=self.release_record(key);
    }
    fn release_record(&mut self,key:u8)->bool {
        let Some(i)=Self::index(key) else { return false };
        self.pressed[i]=false;
        if self.snapshot.recent.contains(&key) { return false; }
        if let Some(pos)=self.snapshot.held.iter().position(|k|*k==key) {
            self.snapshot.released.push(key);
            self.snapshot.held.remove(pos);
            return true;
        }
        false
    }
    /// Event kind 0 is emitted only after the native press is accepted
    /// and the recent/held/mode fields have been populated.
    pub fn press_event(&mut self,key:u8)->Option<KeyEvent>{
        if !self.press(key){return None}
        Some(KeyEvent{kind:KeyEventKind::Pressed,key,snapshot:self.read_snapshot()})
    }
    /// Event kind 1 follows only the recorded held-key release branch.
    /// A release still in recent clears the flag without dispatching it.
    pub fn release_event(&mut self,key:u8)->Option<KeyEvent>{
        if !self.release_record(key){return None}
        Some(KeyEvent{kind:KeyEventKind::Released,key,snapshot:self.read_snapshot()})
    }
    pub fn is_pressed(&self, key: u8) -> bool {
        Self::index(key).is_some_and(|i| self.pressed[i])
    }
    /// Raw press identities, not a fully evaluated Tap/Hold sequence.
    pub fn recent(&self) -> &[u8] { &self.snapshot.recent }
    pub fn snapshot(&self) -> &Snapshot { &self.snapshot }
    /// GFPBHHBHBMA.LDMCIOHIGNF (0x31d07c4) invokes CFKLJJHPOEB
    /// (0x328e430): clear then copy the represented snapshot fields.
    /// Return an owned copy so later callbacks cannot mutate the decision.
    pub fn read_snapshot(&mut self) -> Snapshot {
        self.read_buffer.clone_from(&self.snapshot);
        self.read_buffer.clone()
    }
    /// APENGIDNBEM (0x31d0e58): both snapshots clear transient
    /// fields; only the live recent list is emptied. Physical record
    /// flags are cleared, not the general/sequence counter fields.
    /// This represents only recovered fields; no event emission.
    pub fn clear_native_records(&mut self) {
        self.read_buffer.clear_transient();
        self.snapshot.clear_transient();
        self.snapshot.recent.clear();
        self.pressed.fill(false);
    }
    fn rebuild_held(&mut self) {
        self.snapshot.held.clear();
        for (i,pressed) in self.pressed.iter().enumerate() {
            if *pressed { self.snapshot.held.push((i+1) as u8); }
        }
    }
    pub fn ages(&self) -> (u32,u32) { (self.general_age,self.sequence_age) }
    /// One invocation of 0x31d09f0, not elapsed milliseconds.
    /// Reset at equality for the general counter and >= for sequence.
    /// BCDGMAJIHMI clears +0x18/+0x20 and mode, but NOT +0x10.
    /// EIOAPICFLPF then rebuilds held records. Sequence expiry alone
    /// preserves +0x20; only transient clear or a new press clears it.
    pub fn advance(&mut self) -> Reset {
        let mut result = Reset::default();
        if self.general_age == GENERAL_RESET {
            result.general = true;
            self.snapshot.clear_transient();
            self.general_age = 0;
        }
        if self.sequence_age >= SEQUENCE_RESET {
            self.snapshot.recent.clear();
            self.sequence_age = 0;
            result.sequence = true;
        }
        self.rebuild_held();
        self.general_age += 1;
        self.sequence_age += 1;
        result
    }
}
/// Verified actor physical-input gate (HPDIKFPFIEI +0x160).
/// Audit 47615698186: 0x33a7134 writes the flag; when true it calls
/// 0x31d0e58 and zeros actor +0x2d0, including on repeated enable calls.
/// Audit 47622509929 confirms the actor receiver in constructor
/// 0x33987c0 (x19 = x0 at 0x33987f8, zero store at 0x3399e38).
/// The separate virtual reset has x19 = x0 at 0x33a7b28 and
/// a zero store at 0x33a7c5c. Its other reset effects are not modeled.
/// Round/controller call-site lifecycle remains a separate migration.
#[derive(Clone,Copy,Debug,PartialEq,Eq)]
pub struct NativePhysicalInputGate {
    enabled:bool,
}
impl NativePhysicalInputGate {
    /// Initial actor gate, independent of host touch capture.
    pub fn new_actor()->Self{Self{enabled:false}}
    pub fn from_resolved_flag(enabled:bool)->Self{Self{enabled}}
    pub fn enabled(&self)->bool{self.enabled}
    /// Only the recovered flag store of virtual reset 0x33a7b18.
    /// The caller must implement the rest of that actor reset separately.
    pub fn reset_actor_flag(&mut self){self.enabled=false;}
    /// Caller must provide the actual actor buffer and alternate gate.
    /// No clear on false; no synthetic releases or presses on either path.
    pub fn set_enabled(&mut self,enabled:bool,history:&mut NativeKeyHistory,
        alternate:&mut NativeAlternateKeyGate){
        self.enabled=enabled;
        if enabled{
            history.clear_native_records();
            alternate.set_counter(0);
        }
    }
    /// 0x33a6224: per-key admission precedes the +0x160 test.
    /// The caller supplies the decoded result of those separate checks.
    pub fn press_event(&self,history:&mut NativeKeyHistory,key:u8,
        key_admitted:bool)->Option<KeyEvent>{
        if !key_admitted||!self.enabled{return None}
        history.press_event(key)
    }
    /// 0x3397a10: release checks the flag without the press-specific gate.
    pub fn release_event(&self,history:&mut NativeKeyHistory,key:u8)->Option<KeyEvent>{
        if !self.enabled{return None}
        history.release_event(key)
    }
}

/// BOBOOHEAMNP.DKBILAKHNJD, verified by native audit 47623259927.
/// The stage write (0x34ebbf4) is not itself an actor gate broadcast.
#[repr(i32)]
#[derive(Clone,Copy,Debug,PartialEq,Eq)]
pub enum NativeFightStage {
    None=0, StartStance=1, Fight=2, EndStance=3,
    ShopStart=4, ShopPurchase=5, PeacefulRestore=6, ShopTryOn=7,
}
/// Resolved controller routes, not inferred from the current stage.
/// Both enable routes broadcast true even if already enabled.
#[derive(Clone,Copy,Debug,PartialEq,Eq)]
pub enum NativePhysicalEnableRoute {
    ControllerEnable,
    FightStart,
    ConditionalStop,
}
/// Inputs to the local stop branch in 0x34ef534, after the earlier
/// controller branches have been resolved. Descriptor +0x10e is not
/// the actor physical flag +0x160. Names intentionally retain offsets.
/// Unity Object.op_Inequality result is supplied, not pointer identity.
#[derive(Clone,Copy,Debug,PartialEq,Eq)]
pub struct NativePhysicalStopContext {
    pub controller_8a:bool,
    pub field_30_value_18_nonzero:bool,
    pub field_58_flag_20:bool,
    pub descriptor_98_flag_10e:bool,
    pub descriptor_a0_flag_10e:bool,
    pub auxiliary_d0_present:bool,
    pub prefight_unity_present:bool,
    pub prefight_timeout:bool,
}
impl NativePhysicalStopContext {
    /// Local predicate only; preceding dispatch and null-error branches
    /// must be handled by the caller before constructing this context.
    pub fn broadcasts_disable(self)->bool {
        !self.controller_8a && self.field_30_value_18_nonzero
            && self.field_58_flag_20
            && (self.descriptor_98_flag_10e || self.descriptor_a0_flag_10e
                || self.auxiliary_d0_present
                || (self.prefight_unity_present && self.prefight_timeout))
    }
}
/// Apply the actor portion of broadcaster 0x34e9f04 to one resolved
/// actor. A skipped stop branch must not mutate any actor state.
/// FightStart is called AFTER the STAGE_FIGHT write and optional
/// PreFight.ViewerPlay; the remaining controller effects are separate.
pub fn apply_native_physical_enable_route(
    route:NativePhysicalEnableRoute,stop:Option<NativePhysicalStopContext>,
    gate:&mut NativePhysicalInputGate,history:&mut NativeKeyHistory,
    alternate:&mut NativeAlternateKeyGate,
)->bool {
    let enabled=match route {
        NativePhysicalEnableRoute::ControllerEnable|NativePhysicalEnableRoute::FightStart=>true,
        NativePhysicalEnableRoute::ConditionalStop=>{
            if !stop.is_some_and(|context|context.broadcasts_disable()){return false}
            false
        }
    };
    gate.set_enabled(enabled,history,alternate);
    true
}

/// CPPLNBDPBGM +0x12e controls this rotation. Its relation to player
/// orientation/settings must be recovered independently; do not use
/// this as a left/right-facing mirror.
pub fn conditional_direction(key: u8, rotate: bool) -> u8 {
    if rotate && (1..=8).contains(&key) { CONDITIONAL_DIRECTION_TABLE[usize::from(key-1)] }
    else { key }
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn gated_combat_capture_does_not_replay_disabled_or_rejected_presses(){
        let mut h=NativeKeyHistory::default();
        let mut b=CombatButtonEdges::default();
        let mut g=NativePhysicalInputGate::from_resolved_flag(false);
        let mut alternate=NativeAlternateKeyGate::default();
        assert!(b.sample_gated(&mut h,&g,[true,false,false,false],|_|true).is_empty());
        assert!(!h.is_pressed(9));
        g.set_enabled(true,&mut h,&mut alternate);
        assert!(b.sample_gated(&mut h,&g,[true,false,false,false],|_|true).is_empty());
        assert!(b.sample_gated(&mut h,&g,[false;4],|_|panic!("release admission")).is_empty());
        assert!(b.sample_gated(&mut h,&g,[true,false,false,false],|_|false).is_empty());
        assert!(b.sample_gated(&mut h,&g,[true,false,false,false],|_|true).is_empty());
        b.sample_gated(&mut h,&g,[false;4],|_|true);
        let e=b.sample_gated(&mut h,&g,[true,false,false,false],|key|key==9);
        assert_eq!(e.len(),1);
        assert_eq!(e[0].key,9);
        for _ in 0..16{h.advance();}
        let e=b.sample_gated(&mut h,&g,[false;4],|_|panic!("release admission"));
        assert_eq!(e.len(),1);
        assert_eq!(e[0].kind,KeyEventKind::Released);
        assert_eq!(e[0].snapshot.released,vec![9]);
    }
    #[test]
    fn gated_combat_capture_preserves_order_and_disabled_release_flags(){
        let mut h=NativeKeyHistory::default();
        let mut b=CombatButtonEdges::default();
        let mut g=NativePhysicalInputGate::from_resolved_flag(true);
        let mut alternate=NativeAlternateKeyGate::default();
        let e=b.sample_gated(&mut h,&g,[true,true,false,true],|key|key!=10);
        assert_eq!(e.iter().map(|x|x.key).collect::<Vec<_>>(),vec![9,12]);
        assert!(!h.is_pressed(10));
        for _ in 0..16{h.advance();}
        g.set_enabled(false,&mut h,&mut alternate);
        assert!(b.sample_gated(&mut h,&g,[false;4],|_|true).is_empty());
        assert!(h.is_pressed(9)&&h.is_pressed(12));
        g.set_enabled(true,&mut h,&mut alternate);
        assert!(!h.is_pressed(9)&&!h.is_pressed(12));
        assert_eq!(b.sample_gated(&mut h,&g,[false,true,false,false],|_|true).len(),1);
    }
    #[test]
    fn native_stage_ids_are_not_implicit_gate_commands(){
        use NativeFightStage::*;
        assert_eq!([None,StartStance,Fight,EndStance,ShopStart,ShopPurchase,
            PeacefulRestore,ShopTryOn].map(|s|s as i32),[0,1,2,3,4,5,6,7]);
    }
    #[test]
    fn native_stop_branch_requires_prerequisites_and_one_disable_reason(){
        let base=NativePhysicalStopContext{
            controller_8a:false,field_30_value_18_nonzero:true,field_58_flag_20:true,
            descriptor_98_flag_10e:false,descriptor_a0_flag_10e:false,
            auxiliary_d0_present:false,prefight_unity_present:false,prefight_timeout:false,
        };
        assert!(!base.broadcasts_disable());
        for ctx in [
            NativePhysicalStopContext{descriptor_98_flag_10e:true,..base},
            NativePhysicalStopContext{descriptor_a0_flag_10e:true,..base},
            NativePhysicalStopContext{auxiliary_d0_present:true,..base},
            NativePhysicalStopContext{prefight_unity_present:true,prefight_timeout:true,..base},
        ] {assert!(ctx.broadcasts_disable());}
        assert!(!NativePhysicalStopContext{prefight_timeout:true,..base}.broadcasts_disable());
        assert!(!NativePhysicalStopContext{prefight_unity_present:true,..base}.broadcasts_disable());
        let active=NativePhysicalStopContext{auxiliary_d0_present:true,..base};
        for ctx in [
            NativePhysicalStopContext{controller_8a:true,..active},
            NativePhysicalStopContext{field_30_value_18_nonzero:false,..active},
            NativePhysicalStopContext{field_58_flag_20:false,..active},
        ] {assert!(!ctx.broadcasts_disable());}
    }
    #[test]
    fn resolved_controller_routes_preserve_enable_and_disable_side_effects(){
        use NativePhysicalEnableRoute::*;
        let mut g=NativePhysicalInputGate::new_actor();
        let mut h=NativeKeyHistory::default();
        let mut a=NativeAlternateKeyGate::default();
        assert!(apply_native_physical_enable_route(ControllerEnable,None,&mut g,&mut h,&mut a));
        assert!(g.press_event(&mut h,3,true).is_some());
        assert!(!apply_native_physical_enable_route(ConditionalStop,None,&mut g,&mut h,&mut a));
        assert!(g.enabled()&&h.is_pressed(3));
        assert!(apply_native_physical_enable_route(FightStart,None,&mut g,&mut h,&mut a));
        assert!(g.enabled()&&!h.is_pressed(3));
        assert!(g.press_event(&mut h,9,true).is_some());
        let stop=NativePhysicalStopContext{
            controller_8a:false,field_30_value_18_nonzero:true,field_58_flag_20:true,
            descriptor_98_flag_10e:false,descriptor_a0_flag_10e:false,
            auxiliary_d0_present:true,prefight_unity_present:false,prefight_timeout:false,
        };
        assert!(apply_native_physical_enable_route(ConditionalStop,Some(stop),&mut g,&mut h,&mut a));
        assert!(!g.enabled()&&h.is_pressed(9));
        assert!(g.press_event(&mut h,3,true).is_none());
    }
    #[test]
    fn actor_gate_constructor_and_virtual_reset_do_not_synthesize_events(){
        let mut h=NativeKeyHistory::default();
        let mut a=NativeAlternateKeyGate::default();
        let mut g=NativePhysicalInputGate::new_actor();
        assert!(!g.enabled());
        assert!(g.press_event(&mut h,3,true).is_none());
        assert_eq!(a.counter,-1);
        g.set_enabled(true,&mut h,&mut a);
        assert!(g.press_event(&mut h,3,true).is_some());
        let before=h.snapshot().clone();
        g.reset_actor_flag();
        assert!(!g.enabled());
        assert!(g.release_event(&mut h,3).is_none());
        assert_eq!(h.snapshot(),&before);
        // This method is just the flag store, not the complete virtual reset.
        assert_eq!(a.counter,0);
        g.set_enabled(true,&mut h,&mut a);
        assert!(h.snapshot().recent.is_empty());
        assert!(!h.is_pressed(3));
    }
    #[test]
    fn actor_physical_gate_blocks_edges_without_mutating_history(){
        let mut history=NativeKeyHistory::default();
        let mut gate=NativePhysicalInputGate::from_resolved_flag(true);
        let mut alternate=NativeAlternateKeyGate{counter:7,one_shot:true};
        assert!(gate.press_event(&mut history,3,true).is_some());
        for _ in 0..16{history.advance();}
        let before=history.snapshot().clone();
        let ages=history.ages();
        gate.set_enabled(false,&mut history,&mut alternate);
        assert!(!gate.enabled());
        assert!(gate.press_event(&mut history,9,true).is_none());
        assert!(gate.release_event(&mut history,3).is_none());
        assert!(history.is_pressed(3));
        assert_eq!(history.snapshot(),&before);
        assert_eq!(history.ages(),ages);
        assert_eq!(alternate.counter,7);
        assert!(alternate.one_shot);
        gate.set_enabled(true,&mut history,&mut alternate);
        assert!(gate.enabled());
        assert!(!history.is_pressed(3));
        assert_eq!(history.snapshot(),&Snapshot::default());
        assert_eq!(history.ages(),ages);
        assert_eq!(alternate.counter,0);
        assert!(alternate.one_shot);
        assert!(gate.release_event(&mut history,3).is_none());
        assert!(gate.press_event(&mut history,9,false).is_none());
        assert!(!history.is_pressed(9));
        assert!(gate.press_event(&mut history,9,true).is_some());
    }
    #[test]
    fn actor_physical_gate_repeated_enable_clears_and_release_has_own_path(){
        let mut history=NativeKeyHistory::default();
        let mut gate=NativePhysicalInputGate::from_resolved_flag(true);
        let mut alternate=NativeAlternateKeyGate{counter:-1,one_shot:false};
        gate.press_event(&mut history,9,true).unwrap();
        for _ in 0..16{history.advance();}
        // A release does not need the press-specific admission result.
        assert!(gate.press_event(&mut history,10,false).is_none());
        let release=gate.release_event(&mut history,9).unwrap();
        assert_eq!(release.kind,KeyEventKind::Released);
        assert_eq!(release.snapshot.released,vec![9]);
        gate.press_event(&mut history,7,true).unwrap();
        let ages=history.ages();
        gate.set_enabled(true,&mut history,&mut alternate);
        assert_eq!(alternate.counter,0);
        assert!(!alternate.one_shot);
        assert_eq!(history.ages(),ages);
        assert!(history.recent().is_empty());
        assert!(!history.is_pressed(7));
        assert_eq!(release.snapshot.released,vec![9]);
        alternate.counter=5;
        gate.set_enabled(true,&mut history,&mut alternate);
        assert_eq!(alternate.counter,0);
    }
    #[test]
    fn held_key_does_not_append_or_reset_age() {
        let mut b = NativeKeyHistory::default();
        assert!(b.press(3)); b.advance();
        assert!(!b.press(3));
        assert_eq!(b.recent(), &[3]);
        assert_eq!(b.ages(), (1,1));
        b.release(3);
        assert!(b.press(3));
        assert_eq!(b.recent(), &[3,3]);
        assert_eq!(b.ages(), (1,0));
    }
    #[test]
    fn only_two_latest_press_records_are_retained() {
        let mut b = NativeKeyHistory::default();
        for key in [3,7,3] { assert!(b.press(key)); b.release(key); }
        assert_eq!(b.recent(), &[7,3]);
        assert!(!b.press(0)); assert!(!b.press(151));
        assert!(b.press(150));
        assert_eq!(b.recent(), &[3,150]);
    }
    #[test]
    fn native_counter_boundaries_are_checked_before_increment() {
        let mut b = NativeKeyHistory::default();
        b.press(7);
        for _ in 0..15 { assert_eq!(b.advance(),Reset::default()); }
        assert_eq!(b.ages(), (15,15));
        assert_eq!(b.recent(), &[7]);
        assert_eq!(b.advance(), Reset { general:false, sequence:true });
        assert!(b.recent().is_empty());
        assert!(b.is_pressed(7)); // sequence clear is not a key release
        assert_eq!(b.ages(),(16,1));
        for _ in 0..14 { assert_eq!(b.advance(), Reset::default()); }
        assert_eq!(b.ages(),(30,15));
        assert_eq!(b.advance(), Reset { general:true, sequence:true });
        assert_eq!(b.ages(),(1,1));
    }
    #[test]
    fn source_snapshot_preserves_press_history_but_rebuilds_held_in_key_order() {
        let mut b=NativeKeyHistory::default();
        b.press(7);b.press(3);
        assert_eq!(b.snapshot().recent,&[7,3]);
        assert_eq!(b.snapshot().held,&[3,7]);
        assert_eq!(b.snapshot().mode,SequenceMode::Both);
        b.release(7);b.advance();
        assert_eq!(b.snapshot().held,&[3]);
        b.release(3);b.advance();
        assert!(b.snapshot().held.is_empty());
        assert_eq!(b.snapshot().recent,&[7,3]);
        assert_eq!(b.snapshot().mode,SequenceMode::Both);
        let mut snapshot=b.snapshot().clone();
        snapshot.classify();
        assert_eq!(snapshot.mode,SequenceMode::Sequence);
        b.press(3);
        assert_eq!(b.snapshot().recent,&[3,3]);
        assert_eq!(b.snapshot().mode,SequenceMode::Both);
    }
    #[test]
    fn general_clear_keeps_recent_when_sequence_counter_has_not_expired() {
        let mut b=NativeKeyHistory::default();
        for _ in 0..29 {b.advance();}
        assert!(b.press(7));b.advance();
        assert_eq!(b.ages(),(30,1));
        assert_eq!(b.advance(),Reset{general:true,sequence:false});
        assert_eq!(b.snapshot().recent,&[7]);
        assert_eq!(b.snapshot().held,&[7]);
        assert_eq!(b.ages(),(1,2));
    }
    #[test]
    fn native_event_kinds_capture_only_accepted_press_and_held_release(){
        let mut b=NativeKeyHistory::default();
        assert_eq!(KeyEventKind::Pressed as u8,0);
        assert_eq!(KeyEventKind::Released as u8,1);
        assert!(b.press_event(0).is_none());
        let first=b.press_event(3).unwrap();
        assert_eq!(first.kind,KeyEventKind::Pressed);
        assert_eq!(first.snapshot.recent,&[3]);
        assert!(b.press_event(3).is_none());
        assert!(b.release_event(3).is_none());
        let second=b.press_event(3).unwrap();
        assert_eq!(second.snapshot.recent,&[3,3]);
        for _ in 0..16 {b.advance();}
        let end=b.release_event(3).unwrap();
        assert_eq!(end.kind,KeyEventKind::Released);
        assert_eq!(end.key,3);
        assert_eq!(end.snapshot.released,&[3]);
        assert!(end.snapshot.held.is_empty());
        assert!(b.release_event(3).is_none());
        assert_eq!(first.snapshot.recent,&[3]);
        assert_eq!(second.snapshot.recent,&[3,3]);
    }
    #[test]
    fn release_of_recent_key_clears_flag_but_not_snapshot_lists_until_tick() {
        let mut b=NativeKeyHistory::default();
        b.press(7);
        let ages=b.ages();
        b.release(7);
        assert!(!b.is_pressed(7));
        assert_eq!(b.snapshot().recent,&[7]);
        assert_eq!(b.snapshot().held,&[7]);
        assert!(b.snapshot().released.is_empty());
        assert_eq!(b.ages(),ages);
        b.advance();
        assert!(b.snapshot().held.is_empty());
        assert!(b.snapshot().released.is_empty());
    }
    #[test]
    fn expired_recent_hold_releases_once_in_original_order() {
        let mut b=NativeKeyHistory::default();
        b.press(7);b.press(3);
        for _ in 0..16 {b.advance();}
        assert!(b.recent().is_empty());
        assert_eq!(b.snapshot().held,&[3,7]);
        let ages=b.ages();
        b.release(7);b.release(7);b.release(3);
        b.release(0);b.release(151);
        assert_eq!(b.ages(),ages);
        assert_eq!(b.snapshot().released,&[7,3]);
        assert!(b.snapshot().held.is_empty());
        let frozen=b.read_snapshot();
        b.advance();
        assert_eq!(b.snapshot().released,&[7,3]);
        b.press(1);
        assert!(b.snapshot().released.is_empty());
        assert_eq!(frozen.released,&[7,3]);
    }
    #[test]
    fn sequence_expiry_does_not_clear_release_list_but_general_clear_does() {
        let mut b=NativeKeyHistory::default();
        b.press(3);
        for _ in 0..16 {b.advance();}
        b.release(3);
        assert_eq!(b.snapshot().released,&[3]);
        // Advance to 30; the general reset happens on the next call.
        for _ in 0..14 {b.advance();}
        assert_eq!(b.snapshot().released,&[3]);
        let frozen=b.read_snapshot();
        assert_eq!(b.advance(),Reset{general:true,sequence:true});
        assert!(b.snapshot().released.is_empty());
        assert_eq!(frozen.released,&[3]);
    }
    #[test]
    fn native_read_snapshot_is_separate_from_mutable_key_records() {
        let mut b=NativeKeyHistory::default();
        b.press(7);b.release(7);b.press(7);
        let frozen=b.read_snapshot();
        assert_eq!(frozen.recent,&[7,7]);
        b.release(7);b.press(3);
        assert_eq!(frozen.recent,&[7,7]);
        assert_eq!(b.read_buffer.recent,&[7,7]);
        assert_eq!(b.read_snapshot().recent,&[7,3]);
        assert_eq!(frozen.held,&[7]);
    }
    #[test]
    fn native_clear_preserves_counters_and_read_recent_but_clears_live_records() {
        let mut b=NativeKeyHistory::default();
        b.press(3);b.advance();b.press(7);b.advance();
        let frozen=b.read_snapshot();
        let ages=b.ages();
        b.clear_native_records();
        assert_eq!(b.ages(),ages);
        assert!(b.recent().is_empty());
        assert!(b.snapshot().held.is_empty());
        assert_eq!(b.snapshot().mode,SequenceMode::Both);
        assert!(!b.is_pressed(3)&&!b.is_pressed(7));
        assert_eq!(b.read_buffer.recent,&[3,7]);
        assert!(b.read_buffer.held.is_empty());
        assert_eq!(frozen.held,&[3,7]);
        assert!(b.press(7));
        assert_eq!(b.read_snapshot().recent,&[7]);
    }
    #[test]
    fn directional_attack_uses_exact_held_sector_and_facing(){
        for (physical,facing,expected) in [
            (1,1,DirectionalAttack::Upper),(5,-1,DirectionalAttack::Low),
            (3,1,DirectionalAttack::Heavy),(7,-1,DirectionalAttack::Heavy),
            (7,1,DirectionalAttack::Spin),(3,-1,DirectionalAttack::Spin)]{
            let mut h=NativeKeyHistory::default();h.press_event(physical);
            let e=h.press_event(9).unwrap();
            assert_eq!(source_directional_attack(&e,facing),Some(expected));
        }
        let mut h=NativeKeyHistory::default();h.press_event(3);
        let e=h.press_event(10).unwrap();
        assert_eq!(source_directional_attack(&e,1),Some(DirectionalAttack::FrontKick));
        assert_eq!(source_directional_attack(&e,-1),None);
        let mut h=NativeKeyHistory::default();h.press_event(2);
        let e=h.press_event(9).unwrap();
        assert_eq!(source_directional_attack(&e,1),None);
        let e=KeyEvent{kind:KeyEventKind::Pressed,key:9,snapshot:Snapshot{recent:vec![9],held:vec![1,3],..Snapshot::default()}};
        assert_eq!(source_directional_attack(&e,1),None);
    }
    #[test]
    fn advanced_context_requires_all_verified_live_predicates(){
        use AdvancedAttack::*;
        let perks=["PERK_DOUBLE_SWEEP"];
        let tags=["1key","Down"];
        let context=|skeleton,locks,round|AdvancedAttackContext::from_verified_state(
            &perks,skeleton,false,&tags,"LowKick",locks,round,false,false);
        assert!(context(None,Some((false,false)),Some(true)).is_none());
        assert!(context(Some(true),None,Some(true)).is_none());
        assert!(context(Some(true),Some((false,false)),None).is_none());
        assert!(!DoubleSweep.admits(&context(Some(false),Some((false,false)),Some(true)).unwrap()));
        assert!(DoubleSweep.admits(&context(Some(true),Some((true,false)),Some(true)).unwrap()));
        assert!(!DoubleSweep.admits(&context(Some(true),Some((true,true)),Some(true)).unwrap()));
    }
    #[test]
    fn advanced_locks_require_exact_perk_skeleton_armor_and_round(){
        use AdvancedAttack::*;
        let mut c=AdvancedAttackContext{
            owned_perks:&["PERK_DOUBLE_SWEEP","PERK_ELBOW_STRIKE"],
            skeleton_is_source_type:true,gatekeeper:false,current_animation_tags:&[],
            current_move:"Idle",semi_uninterrupt:false,uninterrupt:false,
            round_is_fight:true,mod_titan:false,mod_no_move:false,
        };
        assert!(DoubleSweep.admits(&c)&&ElbowStrike.admits(&c));
        assert!(!DoubleJumpKick.admits(&c));
        c.gatekeeper=true;
        assert!(!DoubleSweep.admits(&c)&&ElbowStrike.admits(&c));
        c.gatekeeper=false;c.skeleton_is_source_type=false;
        assert!(!ElbowStrike.admits(&c));
        c.skeleton_is_source_type=true;c.round_is_fight=false;
        assert!(!DoubleSweep.admits(&c));
        c.round_is_fight=true;c.mod_titan=true;
        assert!(!DoubleSweep.admits(&c));
        c.mod_titan=false;c.mod_no_move=true;
        assert!(!ElbowStrike.admits(&c));
        c.mod_no_move=false;c.owned_perks=&[];
        assert!(!DoubleSweep.admits(&c));
    }
    #[test]
    fn advanced_conditions_preserve_nested_or_and_negated_self_transition(){
        use AdvancedAttack::*;
        let mut c=AdvancedAttackContext{
            owned_perks:&["PERK_DOUBLE_SWEEP","PERK_ELBOW_STRIKE"],
            skeleton_is_source_type:true,gatekeeper:false,current_animation_tags:&["2key","Down"],
            current_move:"LowKick",semi_uninterrupt:true,uninterrupt:false,
            round_is_fight:true,mod_titan:false,mod_no_move:false,
        };
        assert!(DoubleSweep.admits(&c));
        assert!(!ElbowStrike.admits(&c));
        c.current_animation_tags=&["2key"];
        assert!(!DoubleSweep.admits(&c)); // second Or requires Down or !Semi
        c.current_animation_tags=&["1key","DownBack"];
        assert!(ElbowStrike.admits(&c));
        c.current_move="ElbowStrike";
        assert!(!ElbowStrike.admits(&c));
        c.semi_uninterrupt=false;
        assert!(ElbowStrike.admits(&c));
        c.uninterrupt=true;
        assert!(!ElbowStrike.admits(&c));
        c.uninterrupt=false;c.current_animation_tags=&["Physical"];
        assert!(!ElbowStrike.admits(&c));
    }
    #[test]
    fn advanced_selector_filters_perks_and_preserves_source_priority_ties(){
        use AdvancedAttack::*;
        let e=KeyEvent{kind:KeyEventKind::Pressed,key:10,
            snapshot:Snapshot{recent:vec![10,10],held:vec![1,5],..Snapshot::default()}};
        let mut c=AdvancedAttackContext{
            owned_perks:&["PERK_DOUBLE_SWEEP","PERK_DOUBLE_JUMP_KICK"],
            skeleton_is_source_type:true,gatekeeper:false,current_animation_tags:&[],
            current_move:"Idle",semi_uninterrupt:false,uninterrupt:false,
            round_is_fight:true,mod_titan:false,mod_no_move:false,
        };
        let candidates=source_advanced_eligible(&e,1,&c);
        assert_eq!(candidates,[DoubleSweep,DoubleJumpKick]);
        assert_eq!(candidates[0].source_priority(),candidates[1].source_priority());
        c.owned_perks=&["PERK_DOUBLE_JUMP_KICK"];
        assert_eq!(source_advanced_eligible(&e,1,&c),[DoubleJumpKick]);
        c.owned_perks=&[];
        assert!(source_advanced_eligible(&e,1,&c).is_empty());
    }
    #[test]
    fn down_kick_source_candidates_keep_competing_rows_and_multiplicity(){
        use DownKickCandidate::*;
        for facing in [1,-1]{
            let mut h=NativeKeyHistory::default();
            h.press_event(5);
            let first=h.press_event(10).unwrap();
            assert_eq!(source_down_kick_candidates(&first,facing),[Sweep,LowKick,TitanLowKick,SuckerKick]);
            assert!(h.press_event(10).is_none());
            assert!(h.release_event(10).is_none());
            let second=h.press_event(10).unwrap();
            let rows=source_down_kick_candidates(&second,facing);
            assert_eq!(rows,[Sweep,DoubleSweep,LowKick,TitanLowKick,SuckerKick]);
            assert_eq!(rows.iter().map(|r|r.source_priority()).collect::<Vec<_>>(),[120,130,160,160,165]);
            assert_eq!(rows.iter().map(|r|r.source_name()).collect::<Vec<_>>(),
                ["Sweep","DoubleSweep","LowKick","TitanLowKick","SuckerKick"]);
            assert_eq!(source_advanced_attack_candidates(&second,facing),[AdvancedAttack::DoubleSweep]);
            let released=KeyEvent{kind:KeyEventKind::Released,..second.clone()};
            assert!(source_down_kick_candidates(&released,facing).is_empty());
            h.release_event(10);
            for _ in 0..=SEQUENCE_RESET{h.advance();}
            let late=h.press_event(10).unwrap();
            assert_eq!(source_down_kick_candidates(&late,facing),[Sweep,LowKick,TitanLowKick,SuckerKick]);
            assert!(!source_advanced_attack_candidates(&late,facing).contains(&AdvancedAttack::DoubleSweep));
        }
        let no_direction=KeyEvent{kind:KeyEventKind::Pressed,key:10,
            snapshot:Snapshot{recent:vec![10,10],..Snapshot::default()}};
        assert!(source_down_kick_candidates(&no_direction,1).is_empty());
        let up=KeyEvent{snapshot:Snapshot{recent:vec![10,10],held:vec![1],..Snapshot::default()},..no_direction};
        assert!(source_down_kick_candidates(&up,1).is_empty());
        assert_eq!(source_advanced_attack_candidates(&up,1),[AdvancedAttack::DoubleJumpKick]);
    }
    #[test]
    fn advanced_attack_keys_preserve_diagonals_and_double_taps(){
        for (direction,key,expected) in [(5,10,AdvancedAttack::DoubleSweep),
            (1,10,AdvancedAttack::DoubleJumpKick),(4,10,AdvancedAttack::TwoFootJumpKick),
            (6,9,AdvancedAttack::ElbowStrike),(8,10,AdvancedAttack::BackFlipKick)]{
            for facing in [1,-1]{
                let mut h=NativeKeyHistory::default();
                h.press_event(snapshot_direction(direction,facing<0));
                let first=h.press_event(key).unwrap();
                if key==9{
                    assert_eq!(source_advanced_attack_candidates(&first,facing),[expected]);
                }else{
                    assert!(source_advanced_attack_candidates(&first,facing).is_empty());
                    assert!(h.press_event(key).is_none());
                    h.release_event(key);
                    let second=h.press_event(key).unwrap();
                    assert_eq!(source_advanced_attack_candidates(&second,facing),[expected]);
                }
            }
        }
        let e=KeyEvent{kind:KeyEventKind::Released,key:10,snapshot:Snapshot{recent:vec![10,10],held:vec![5],..Snapshot::default()}};
        assert!(source_advanced_attack_candidates(&e,1).is_empty());
    }
    #[test]
    fn source_punch_sequence_requires_two_accepted_taps_and_forward_hold(){
        let mut h=NativeKeyHistory::default();
        h.press_event(3);
        let first=h.press_event(9).unwrap();
        assert_eq!(source_punch_sequence(&first,1),None);
        assert!(h.press_event(9).is_none());
        h.release_event(9);
        let second=h.press_event(9).unwrap();
        assert_eq!(source_punch_sequence(&second,1),Some(PunchSequence::ForwardSuper));
        assert_eq!(source_punch_sequence(&second,-1),Some(PunchSequence::Double));
        assert_eq!(source_punch_sequence(&second,0),None);
        h.release_event(3);
        assert_eq!(source_punch_sequence(&second,1),Some(PunchSequence::ForwardSuper));
        h.release_event(9);
        for _ in 0..16{h.advance();}
        let late=h.press_event(9).unwrap();
        assert_eq!(source_punch_sequence(&late,1),None);
    }
    #[test]
    fn source_punch_sequence_is_not_a_release_or_other_button(){
        let snapshot=Snapshot{recent:vec![9,9],held:vec![7],..Snapshot::default()};
        let mut e=KeyEvent{kind:KeyEventKind::Pressed,key:9,snapshot};
        assert_eq!(source_punch_sequence(&e,-1),Some(PunchSequence::ForwardSuper));
        assert_eq!(source_punch_sequence(&e,1),Some(PunchSequence::Double));
        e.kind=KeyEventKind::Released;
        assert_eq!(source_punch_sequence(&e,-1),None);
        e.kind=KeyEventKind::Pressed;e.key=10;
        assert_eq!(source_punch_sequence(&e,-1),None);
    }
    #[test]
    fn source_throw_gate_uses_event_time_punch_and_horizontal_hold(){
        let mut h=NativeKeyHistory::default();
        let mut b=CombatButtonEdges::default();
        h.press_event(3);
        for _ in 0..16{h.advance();}
        let events=b.sample(&mut h,[true,false,false,false]);
        let punch=&events[0];
        assert!(source_throw_key_gate(punch,1));
        assert!(source_throw_key_gate(punch,-1));
        assert!(!source_throw_key_gate(punch,0));
        assert!(b.sample(&mut h,[true,false,false,false]).is_empty());
        h.release_event(3);
        assert!(source_throw_key_gate(punch,1)); // event-time snapshot
        let mut h=NativeKeyHistory::default();
        h.press_event(1);
        let e=h.press_event(9).unwrap();
        assert!(!source_throw_key_gate(&e,1));
        let e=h.press_event(10).unwrap();
        assert!(!source_throw_key_gate(&e,1));
        let fake_release=KeyEvent{kind:KeyEventKind::Released,key:9,snapshot:punch.snapshot.clone()};
        assert!(!source_throw_key_gate(&fake_release,1));
        let e=KeyEvent{kind:KeyEventKind::Pressed,key:9,snapshot:Snapshot{recent:vec![9,3],..Snapshot::default()}};
        assert!(!source_throw_key_gate(&e,1)); // Tap alone is not Hold.
    }
    #[test]
    fn combat_buttons_feed_the_same_native_history_without_repeated_press(){
        for (i,key) in CombatButtonEdges::IDS.into_iter().enumerate(){
            let mut h=NativeKeyHistory::default();
            let mut b=CombatButtonEdges::default();
            let mut state=[false;4];state[i]=true;
            let events=b.sample(&mut h,state);
            assert_eq!(events.len(),1);
            assert_eq!((events[0].kind,events[0].key),(KeyEventKind::Pressed,key));
            assert!(h.is_pressed(key));
            assert!(b.sample(&mut h,state).is_empty());
            for _ in 0..16{h.advance();}
            let events=b.sample(&mut h,[false;4]);
            assert_eq!(events.len(),1);
            assert_eq!((events[0].kind,events[0].key),(KeyEventKind::Released,key));
            assert_eq!(events[0].snapshot.released,[key]);
            assert!(!h.is_pressed(key));
            assert!(b.sample(&mut h,[false;4]).is_empty());
        }
    }
    #[test]
    fn combat_buttons_and_stick_share_original_hold_tap_lists(){
        let mut h=NativeKeyHistory::default();
        let mut b=CombatButtonEdges::default();
        h.press_event(native_xml_key_id("Forward"));
        for _ in 0..16{h.advance();}
        let e=b.sample(&mut h,[true,false,false,false]);
        let rule=KeyCondition::from_xml_keys(&[("Forward","Hold"),("Punch","Tap")],false);
        assert!(rule.matches_context(&e[0].snapshot,false,1,true));
        assert_eq!(e[0].snapshot.held,[3,9]);
        assert_eq!(e[0].snapshot.recent,[9]);
        assert!(b.sample(&mut h,[true,false,false,false]).is_empty());
    }
    #[test]
    fn native_clear_does_not_turn_still_held_button_into_new_press(){
        let mut h=NativeKeyHistory::default();
        let mut b=CombatButtonEdges::default();
        b.sample(&mut h,[false,false,true,false]);
        h.clear_native_records();
        assert!(b.sample(&mut h,[false,false,true,false]).is_empty());
        assert!(!h.is_pressed(11));
        b.sample(&mut h,[false;4]);
        let e=b.sample(&mut h,[false,false,true,false]);
        assert_eq!(e.len(),1);
        assert_eq!(e[0].key,11);
    }
    #[test]
    fn xml_dictionary_and_press_types_match_original_literals(){
        let names=["Up","Up-Forward","Forward","Down-Forward","Down","Down-Back",
            "Back","Up-Back","Punch","Kick","Ranged","Magic","RaidCharge","Super"];
        for (i,name) in names.iter().enumerate(){assert_eq!(native_xml_key_id(name),(i+1) as u8);}
        for name in ["","forward","Ability","Low","Unknown"]{assert_eq!(native_xml_key_id(name),0);}
        assert_eq!(KeyList::from_xml("Tap"),Some(KeyList::Recent));
        assert_eq!(KeyList::from_xml("Hold"),Some(KeyList::Held));
        assert_eq!(KeyList::from_xml("Release"),Some(KeyList::Released));
        for value in ["","tap","Released"," TAP"]{assert_eq!(KeyList::from_xml(value),None);}
    }
    #[test]
    fn xml_condition_preserves_duplicates_and_unknown_branch_semantics(){
        let c=KeyCondition::from_xml_keys(&[("Forward","Tap"),("Forward","Tap"),
            ("Punch","Hold"),("Up-Back","Release"),("Kick","Unknown"),("","Tap")],false);
        assert_eq!(c.normal.recent,[3,3,0]);
        assert_eq!(c.normal.held,[9]);
        assert_eq!(c.normal.released,[8]);
        assert_eq!(c.mirrored.recent,[7,7,0]);
        assert_eq!(c.mirrored.held,[9]);
        assert_eq!(c.mirrored.released,[2]);
        assert!(!c.matches_context(&Snapshot{recent:vec![3,3],held:vec![9],released:vec![8],..Snapshot::default()},false,1,true));
    }
    #[test]
    fn xml_mixed_keys_match_real_press_and_release_snapshots(){
        let mut h=NativeKeyHistory::default();
        h.press_event(9);
        h.press_event(1);
        let e=h.press_event(3).unwrap();
        let held=KeyCondition::from_xml_keys(&[("Forward","Tap"),("Punch","Hold")],false);
        assert!(held.matches_context(&e.snapshot,false,1,true));
        let e=h.release_event(9).unwrap();
        let release=KeyCondition::from_xml_keys(&[("Forward","Tap"),("Punch","Release")],false);
        assert!(release.matches_context(&e.snapshot,false,1,true));
        assert!(!held.matches_context(&e.snapshot,false,1,true));
        assert!(!release.matches_context(&h.snapshot().clone(),false,-1,true));
    }
    #[test]
    fn native_constructor_builds_both_snapshots_with_all_list_destinations(){
        let condition=KeyCondition::from_native_keys(&[
            (3,KeyList::Recent),(3,KeyList::Recent),(20,KeyList::Held),
            (2,KeyList::Released),(5,KeyList::Released)
        ],false);
        assert_eq!(condition.normal.recent,&[3,3]);
        assert_eq!(condition.normal.held,&[20]);
        assert_eq!(condition.normal.released,&[2,5]);
        assert_eq!(condition.normal.mode,SequenceMode::Sequence);
        assert_eq!(condition.mirrored.recent,&[7,7]);
        assert_eq!(condition.mirrored.held,&[20]);
        assert_eq!(condition.mirrored.released,&[8,5]);
        assert_eq!(condition.mirrored.mode,condition.normal.mode);
    }
    #[test]
    fn native_context_overload_selects_normal_or_mirrored_and_negates(){
        let condition=KeyCondition::from_native_keys(&[(3,KeyList::Recent),(3,KeyList::Recent)],false);
        let right=Snapshot{recent:vec![3,3],..Snapshot::default()};
        let left=Snapshot{recent:vec![7,7],..Snapshot::default()};
        assert!(condition.matches_context(&right,false,1,true));
        assert!(condition.matches_context(&left,false,-1,true));
        assert!(condition.matches_context(&left,false,0,true));
        assert!(!condition.matches_context(&left,true,-1,true));
        assert!(condition.matches_context(&right,true,-1,true));
        assert!(condition.matches_context(&Snapshot::default(),false,-1,false));
        let negated=KeyCondition::from_native_keys(&[(3,KeyList::Recent),(3,KeyList::Recent)],true);
        assert!(!negated.matches_context(&right,false,1,true));
        assert!(negated.matches_context(&left,false,1,true));
        assert!(!negated.matches_context(&left,false,1,false));
    }
    #[test]
    fn native_multiset_comparison_preserves_multiplicity_not_order(){
        assert!(native_list_contains(&[3,7,3],&[3,3]));
        assert!(native_list_contains(&[3,7,3],&[7,3]));
        assert!(!native_list_contains(&[3,7],&[3,3]));
        assert!(!native_list_contains(&[3,3],&[3,3,3]));
        assert!(!native_list_contains(&[3,3],&[7]));
        assert!(native_list_contains(&[3],&[]));
        assert!(native_list_contains(&[],&[]));
        assert!(!native_list_contains(&[],&[3]));
    }
    #[test]
    fn native_condition_uses_three_lists_and_xor_flag_not_mode(){
        let actual=Snapshot{recent:vec![3,3],held:vec![20,3],released:vec![7],mode:SequenceMode::Both};
        let required=Snapshot{recent:vec![3,3],held:vec![20],released:vec![7],mode:SequenceMode::Sequence};
        assert!(actual.contains_required(&required));
        assert!(!required.contains_required(&actual));
        assert!(actual.has_double_recent(3));
        assert!(!actual.has_double_recent(7));
        assert!(actual.matches_condition(&required,true,false));
        assert!(!actual.matches_condition(&required,true,true));
        for (recent,held,released) in [(vec![3,7],vec![20],vec![7]),(vec![3,3],vec![21],vec![7]),(vec![3,3],vec![20],vec![8])]{
            let missing=Snapshot{recent,held,released,mode:SequenceMode::Both};
            assert!(!actual.contains_required(&missing));
            assert!(actual.matches_condition(&missing,true,true));
            assert!(actual.matches_condition(&missing,false,false));
            assert!(!actual.matches_condition(&missing,false,true));
        }
    }
    #[test]
    fn native_snapshot_mirror_respects_mask_and_preserves_non_direction_keys(){
        assert_eq!([1,2,3,4,5,6,7,8].map(|k|snapshot_direction(k,true)),[1,8,7,6,5,4,3,2]);
        for key in 0..=150{
            assert_eq!(snapshot_direction(key,false),key);
            assert_eq!(snapshot_direction(snapshot_direction(key,true),true),key);
            if key>8{assert_eq!(snapshot_direction(key,true),key);}
        }
    }
    #[test]
    fn native_snapshot_orientation_maps_all_lists_without_reclassifying(){
        let src=Snapshot{recent:vec![3,3],held:vec![2,5,20],released:vec![8,7,150],mode:SequenceMode::Sequence};
        let mirrored=src.oriented(-1);
        assert_eq!(mirrored.recent,&[7,7]);
        assert_eq!(mirrored.held,&[8,5,20]);
        assert_eq!(mirrored.released,&[2,3,150]);
        assert_eq!(mirrored.mode,SequenceMode::Sequence);
        assert_eq!(mirrored.oriented(-1),src);
        assert_eq!(src.oriented(0),src);
        assert_eq!(src.oriented(1),src);
        assert_eq!(src.recent,&[3,3]);
    }
    #[test]
    fn direction_table_is_the_actual_eight_entry_elf_table() {
        assert_eq!([1,2,3,4,5,6,7,8].map(|k|conditional_direction(k,true)),CONDITIONAL_DIRECTION_TABLE);
        for k in 0..=150 {
            assert_eq!(conditional_direction(k,false), k);
            assert_eq!(conditional_direction(conditional_direction(k,true),true),k);
        }
    }
}
