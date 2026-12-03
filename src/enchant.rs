//! Original XML definitions + explicitly approximate offline effect evaluator.
use serde::{Deserialize,Serialize};
use std::{collections::BTreeMap,sync::OnceLock};
use crate::{content::Attr,core::Actor,animation::Move};
#[derive(Clone,Debug,Deserialize,Serialize)] pub struct Ref{pub id:String,pub params:Attr}
#[derive(Debug,Deserialize)] pub struct Def{pub base:String,pub params:Attr}
#[derive(Debug,Deserialize)] pub struct Magic{pub id:String,pub subtype:String,pub style:String}
#[derive(Debug,Deserialize)] pub struct Db{pub magic:Vec<Magic>,pub perks:BTreeMap<String,Def>,pub items:BTreeMap<String,Vec<Ref>>,pub profile:BTreeMap<String,Vec<Ref>>,pub options:BTreeMap<String,Vec<String>>,pub aspect_scale:Vec<Attr>}
pub fn db()->&'static Db{static DB:OnceLock<Db>=OnceLock::new();DB.get_or_init(||serde_json::from_str(include_str!("../assets/data/magic.json")).expect("magic database"))}
#[derive(Deserialize)]struct ExtraMagic{base_magic:Vec<Magic>}
fn extra_magic()->&'static ExtraMagic{static DATA:OnceLock<ExtraMagic>=OnceLock::new();DATA.get_or_init(||serde_json::from_str(include_str!("../assets/data/magic_extra.json")).expect("base magic data"))}
pub fn magic(id:&str)->Option<&'static Magic>{db().magic.iter().chain(extra_magic().base_magic.iter()).find(|m|m.id==id&&m.style!="disabled"&&m.style!="unsupported")}
#[derive(Clone,Copy,Debug,PartialEq,Eq)]pub enum Kind{Life,Bleed,Poison,Shield,Regen,Return,Precision,Recharge,PainRecharge,Stun,Frenzy,Overheat,Bomb,Weak,Absorb,Blood,Monk,Revival,Guardian,Titan,Sentinel,Warlock,TimeShift,Skanda,Fungus,Magma,Gust,Hunger,Arcane,Director,BossAbility,BossPassive,Unsupported}
fn kind(base:&str)->Kind{use Kind::*;match base{"PERK_MONK_SET_WHIRL"=>return Monk,REVIVAL_ID=>return Revival,"PERK_GUARDIAN_SET_PROTECTION"=>return Guardian,"PERK_TITANS_SHIELD"=>return Titan,"PERK_SENTINEL_SET_SUPER_RETURN"=>return Sentinel,"PERK_WARLOCK_SET_CURSE"=>return Warlock,"PERK_TIME_SHIFT_SET_TIME_SHIFTER"=>return TimeShift,"PERK_SKANDA_SET_KARMA"=>return Skanda,"PERK_CORDYCEPS_FUNGUS_SET"=>return Fungus,"PERK_MAGMA_VOLCANO_SET"=>return Magma,"PERK_GUST_SET_WIND_MAKER"=>return Gust,"PERK_KARCER_HUNGER_SET"=>return Hunger,"PERK_ARCANE_MARTIAL_ART_SET_NEO_WANDERER"=>return Arcane,"PERK_DIRECTOR_SET_PLOT_TWIST"=>return Director,_=>{}}match base.strip_prefix("PERK_ITEM_SPECIAL_").unwrap_or(""){"LIFESTEAL"=>Life,"BLEEDING"=>Bleed,"INTOXICATION"=>Poison,"SHIELDING"=>Shield,"REGENERATION"|"REJUVENATION"=>Regen,"DAMAGE_RETURN"=>Return,"PRECISION"=>Precision,"MAGIC_DAMAGE_RECHARGE"=>Recharge,"MAGIC_PAIN_RECHARGE"=>PainRecharge,"STUN"=>Stun,"FRENZY"|"FRENZY_DEFENSE"=>Frenzy,"OVERHEAT"|"OVERHEAT_DEFENSE"=>Overheat,"TIME_BOMB"=>Bomb,"ENFEEBLE"|"WEAKNESS"=>Weak,"DAMAGE_ABSORPTION_HEAD"|"DAMAGE_ABSORPTION_BODY"=>Absorb,"BLOODRAGE"=>Blood,_=>Unsupported}}
#[derive(Clone,Debug)]pub struct Effect{pub id:String,pub kind:Kind,pub params:Attr}
impl Effect{pub(crate) fn n(&self,k:&str,default:f32)->f32{self.params.get(k).and_then(|s|s.parse::<f32>().ok()).filter(|x|x.is_finite()).unwrap_or(default)}fn frames(&self)->u32{self.n("Frames",300.).clamp(1.,7200.) as u32}fn has(&self,k:&str,v:&str)->bool{self.params.get(k).is_some_and(|x|x==v)}fn chance(&self,authored:f32,converted:f32,opposing_resistance:f32,attacker_converter:f32)->f32{
 let base=(authored/100.).max(0.);let normalized=crate::native_damage_math::normalize_hit(converted,attacker_converter).max(0.);
 // Native converter normalization and Aspect scalar; adaptive state and the
 // full timing of the original event controller still need reverse engineering.
 let rule=definition(&self.id).and_then(|d|crate::combat_fidelity::chance_kind(&d.base));
 let probability=match rule{
  Some("adaptive")=>{let amp=self.n("ItemAmplification",1.);let increase=self.n("HitDamageIncrease",1.);let denominator=self.n("BaseDamage",0.1)*self.n("Frames",300.)*((increase-1.)/(amp-1.)-1.);if denominator.is_finite()&&denominator>0.{self.n("FramesBetweenHits",0.)/denominator*base}else{self.n("Chance",0.)}},
  Some("authored")=>self.n("ChanceFactor",0.)*base,
  Some("converted")=>self.n("ChanceFactor",0.)*normalized,
  Some("fixed")=>self.n("Chance",0.),
  _=>self.n("Chance",self.n("ChanceFactor",3.)*normalized),
 };
 // A nonnumeric RandomAspect declaration should be resolved by the item/forge path;
 // legacy unresolved values retain the existing fallback, explicitly not native parity.
 let aspect=self.n("Aspect",1000.);let factor=if rule.is_some(){crate::combat_fidelity::aspect_multiplier(aspect,opposing_resistance)}else{1.};(probability*factor).clamp(0.,1.)
 }}
fn effect_kind(id:&str,base:&str)->Kind{if base=="BOSS19_ACTIVE"||(base=="PERK_BOSS_ABILITY"&&crate::special::boss_spec(id).is_some()){Kind::BossAbility}else if base=="BOSS19_PASSIVE"{Kind::BossPassive}else{kind(base)}}
pub fn supported(id:&str)->bool{definition(id).is_some_and(|d|effect_kind(id,&d.base)!=Kind::Unsupported)}
fn definition(id:&str)->Option<&'static Def>{if id==REVIVAL_ID{return Some(&revival_data().definition);}crate::boss191::definition(id).or_else(||crate::boss::definition(id)).or_else(||db().perks.get(id))}
pub fn compile(r:&Ref)->Option<Effect>{let d=definition(&r.id)?;let k=effect_kind(&r.id,&d.base);if k==Kind::Unsupported{return None}let mut p=d.params.clone();p.extend(r.params.clone());Some(Effect{id:r.id.clone(),kind:k,params:p})}
pub fn for_item(id:&str,override_id:Option<&str>,player:bool)->Vec<Effect>{for_item_with_aspect(id,override_id,None,player)}
pub fn for_item_with_aspect(id:&str,override_id:Option<&str>,aspect:Option<i64>,player:bool)->Vec<Effect>{let d=db();let mut refs=if player{d.profile.get(id).or_else(||d.items.get(id))}else{d.items.get(id)}.cloned().unwrap_or_default();if let Some(o)=override_id.filter(|o|!crate::mythic_forge::is_mythic(o)){refs.retain(|r|!supported(&r.id)||definition(&r.id).is_some_and(|e|matches!(effect_kind(&r.id,&e.base),Kind::Monk|Kind::Revival|Kind::Guardian|Kind::Titan|Kind::Sentinel|Kind::Warlock|Kind::TimeShift|Kind::Skanda|Kind::Fungus|Kind::Magma|Kind::Gust|Kind::Hunger|Kind::Arcane|Kind::Director|Kind::BossAbility)));refs.push(Ref{id:o.into(),params:Attr::from([("Aspect".into(),aspect.unwrap_or(1000).max(1).to_string())])});}refs.extend_from_slice(crate::boss::items(id));refs.extend_from_slice(crate::boss191::items(id));refs.iter().filter_map(compile).collect()}
#[derive(Clone,Debug,Default)]pub struct Status{pub bleed:u32,pub poison:u32,pub regen:u32,pub shield:u32,pub frenzy:u32,pub overheat:u32,pub weak:u32,pub stun:u32,pub bomb:u32,pub bleed_rate:f32,pub bleed_phase:u32,pub bleed_lag:u32,pub stun_factor:f32,pub poison_rate:f32,pub regen_rate:f32,pub bomb_damage:f32,pub frenzy_factor:f32,pub overheat_factor:f32,pub shield_factor:f32,pub weak_factor:f32,pub mythic:MythicState,pub slow:u32,pub extra:crate::mythic_extra::Extra,pub boss:crate::boss::State}
#[derive(Clone,Debug,Default)]pub struct MythicState{pub age:u32,pub revival:RevivalState,monk:f32,sentinel:f32,guardian_shields:u8,guardian_buff:u8,titan_wait:u32,initialized:bool}
#[derive(Deserialize)]struct CoverageExtras{sets:BTreeMap<String,Vec<String>>,direct:BTreeMap<String,Vec<Ref>>}
fn extras()->&'static CoverageExtras{static DATA:OnceLock<CoverageExtras>=OnceLock::new();DATA.get_or_init(||serde_json::from_str(include_str!("../assets/data/coverage_extras.json")).expect("coverage extras"))}
pub fn add_boss_perks(a:&mut Actor,id:&str){if let Some(perks)=extras().direct.get(id){a.enchants.extend(perks.iter().filter_map(compile));}}
pub(crate) fn native_mythic(id:&str)->Option<&'static str>{extras().sets.iter().find(|(k,items)|crate::mythic_forge::is_mythic(k)&&items.iter().any(|i|i==id)).map(|(k,_)|k.as_str())}
fn complete_set(a:&Actor,id:&str)->bool{if crate::mythic_forge::is_mythic(id){if let Some(slots)=&a.mythic_slots{return slots.iter().all(|s|s==id);}}let id=if id==REVIVAL_ID{"PERK_MONK_SET_WHIRL"}else{id};let equipped=[a.weapon_id.as_str(),a.armor_id.as_str(),a.helm_id.as_str(),a.ranged_id.as_str(),a.magic_id.as_str()];extras().sets.get(id).is_some_and(|ids|!ids.is_empty()&&ids.iter().all(|i|equipped.contains(&i.as_str())))}
pub(crate) fn active(a:&Actor,k:Kind)->Option<&Effect>{if k==Kind::Monk&&a.enchants.iter().any(|e|e.kind==Kind::Revival&&complete_set(a,&e.id)){return None;}a.enchants.iter().find(|e|e.kind==k&&(matches!(k,Kind::Titan|Kind::BossAbility)||complete_set(a,&e.id)))}
pub fn init_round(a:&mut Actor){a.status=Status::default();let mut seen=std::collections::BTreeSet::new();a.enchants.reverse();a.enchants.retain(|p|!matches!(p.kind,Kind::BossAbility|Kind::BossPassive)||seen.insert(p.id.clone()));a.enchants.reverse();let mut sets=std::collections::BTreeSet::new();a.enchants.retain(|p|!crate::mythic_forge::is_mythic(&p.id)||sets.insert(p.id.clone()));crate::boss::init(a);for id in extras().sets.keys().map(String::as_str){if complete_set(a,id)&&!a.enchants.iter().any(|e|e.id==id){if let Some(e)=compile(&Ref{id:id.into(),params:Attr::new()}){a.enchants.push(e);}}}if a.mythic_slots.as_ref().is_some_and(|slots|slots.iter().all(|id|id==REVIVAL_ID))&&!a.enchants.iter().any(|e|e.id==REVIVAL_ID){if let Some(e)=compile(&Ref{id:REVIVAL_ID.into(),params:Attr::new()}){a.enchants.push(e);}}let guardian=active(a,Kind::Guardian).is_some();let titan_wait=active(a,Kind::Titan).map(|e|e.n("Cooldown",600.).clamp(1.,7200.) as u32).unwrap_or(0);a.status.mythic=MythicState{guardian_shields:if guardian{3}else{0},titan_wait,initialized:true,..Default::default()};crate::mythic_extra::initialize(a);}
pub(crate) fn titan_shield_ready(a:&Actor)->bool{active(a,Kind::Titan).is_some()&&a.status.mythic.titan_wait==0}
pub(crate) fn mythic_presentation(a:&Actor)->(f32,f32,u8){let m=&a.status.mythic;(m.monk,m.sentinel,m.guardian_shields)}
pub(crate) fn ensure_round(a:&mut Actor){if !a.status.mythic.initialized{init_round(a)}}
/// Reconstructed local subset of original triggers; five equipped references
/// from the original ItemSet list are required. No duplicate stacking per equipment piece.
fn mythic_damage(a:&mut Actor,b:&mut Actor,mut damage:f32,source:Source,blocked:bool,authored:Option<f32>)->f32{
 ensure_round(a);ensure_round(b);let melee=matches!(source,Source::Weapon|Source::Unarmed);
 let shield=active(b,Kind::Titan).map(|e|e.n("Cooldown",600.).clamp(1.,7200.) as u32);
 if let Some(wait)=shield{if b.status.mythic.titan_wait==0{b.status.mythic.titan_wait=wait;return 0.;}}
 if !blocked&&active(b,Kind::Guardian).is_some()&&b.status.mythic.guardian_shields>0{b.status.mythic.guardian_shields-=1;b.status.mythic.guardian_buff=3;return damage*0.2;}
 if melee&&a.status.mythic.guardian_buff>0{let f=active(a,Kind::Guardian).map(|e|e.n("DamageMtpr",1.5)).unwrap_or(1.);a.status.mythic.guardian_buff-=1;damage*=f;}
 if blocked{return damage;}
 let base=(damage/100.).clamp(0.,1.);let monk_base=(authored.unwrap_or(damage)/100.).clamp(0.,1.);
 if melee{if let Some(limit)=active(a,Kind::Monk).map(|e|e.n("Limit3",0.6)){if a.status.mythic.monk>=limit-1e-6{a.status.mythic.monk=0.;if authored.is_none(){damage+=45.;}}else{a.status.mythic.monk=(a.status.mythic.monk+monk_base).min(limit);}}
 if let Some(limit)=active(a,Kind::Sentinel).map(|e|e.n("Limit3",0.7)){a.status.mythic.sentinel=(a.status.mythic.sentinel+base).min(limit);}
 b.status.mythic.monk=(b.status.mythic.monk-monk_base).max(0.);}
 if let Some((limit,f))=active(b,Kind::Sentinel).map(|e|(e.n("Limit3",0.7),e.n("Base",-30000.).abs()/100000.)){if b.status.mythic.sentinel>=limit-1e-6{b.status.mythic.sentinel=0.;a.hp=(a.hp-damage*f).max(0.);}else if melee{b.status.mythic.sentinel=(b.status.mythic.sentinel-base).max(0.);}}
 damage
}
/// Per-contact adapter for ChangeAdditionalDamageValue (source values are fractions of HP).
/// The original flag engine is not available; the live port states approximate its conditions.
#[derive(Clone,Copy,Debug,Default)]pub(crate) struct AdditionalHit{pub extra_hp:f32,pub no_critical:bool,pub pre_unblock:bool,pub post_unblock:bool,pub gust:bool,pub hunger:bool,pub attribute_shift:i32,pub native_phases:bool}
pub(crate) fn additional_precrit(a:&Actor,b:&Actor,source:Source,blocked:bool)->AdditionalHit{
 let mut p=AdditionalHit::default();
 if titan_shield_ready(b){return p;}
 if source.melee()&&!blocked&&active(a,Kind::Revival).is_some(){p.extra_hp=revival_additional_hp(a.status.mythic.revival.step);}
 if source.melee()&&!blocked&&active(a,Kind::Monk).is_some_and(|e|a.status.mythic.monk>=e.n("Limit3",0.6)-1e-6){p.extra_hp=45.;p.no_critical=true;}
 // JustLaunched lasts two gameplay frames. A follow-up consumes FlyFlag; ground clears it.
 if source.melee()&&active(a,Kind::Gust).is_some()&&a.status.extra.gust_fly&&a.status.extra.gust.pulse_wait==0&&(b.motion.elevation>0.||b.motion.ragdoll.is_some()){p.extra_hp=30.;p.no_critical=true;p.gust=true;}
 if active(a,Kind::Magma).is_some()&&crate::mythic_extra::magma_contains(a,b){p.extra_hp=10.;p.pre_unblock=true;}
 p
}
/// HitPostCrit may change block or the critical flag without a second normal critical roll.
pub(crate) fn additional_postcrit(a:&Actor,b:&Actor,p:&mut AdditionalHit){
 if titan_shield_ready(b){return;}
 if let Some(e)=active(a,Kind::Hunger){if a.status.extra.hunger.ready&&a.status.extra.hunger.pulse_wait==0{p.extra_hp=e.n("AdditionalHungerDamage",0.15)*100.;p.post_unblock=true;p.hunger=true;}}
}
/// XML HitPreCrit: absorption sets a temporary DamageFactor -100000, not a hard zero.
/// Source trigger is keyed by the already selected defense, including blocked contacts.
pub(crate) fn absorption_precrit(a:&Actor,b:&Actor,base:f32,defense:&str,seed:&mut u64)->i32{
 let mut shift=0i32;
 for e in &b.enchants{if e.kind==Kind::Absorb&&e.has("Defense",defense)&&rand(seed)<e.chance(base,0.,crate::damage::resistance(a),crate::damage::converter(a)){shift=shift.saturating_sub(100000);}}
 shift
}
/// XML HitPostCrit: Precision sets both a critical flag and a one-frame DamageFactor.
/// No extra draw once the hit is already critical, blocked, or excluded by the attack.
pub(crate) fn precision_postcrit(a:&Actor,b:&Actor,base:f32,source:Source,blocked:bool,critical:bool,allowed:bool,seed:&mut u64)->Option<i32>{
 if blocked||critical||!allowed{return None;}
 for e in &a.enchants{if e.kind==Kind::Precision&&(e.has("Animation",source.name())||(source==Source::Ranged&&e.has("Animation","RangedMissile")))&&rand(seed)<e.chance(base,0.,crate::damage::resistance(b),crate::damage::converter(a)){return Some(e.n("DamageFactor",10000.) as i32);}}
 None
}
/// Original perk is defined but not referenced by any shipped item or forge recipe.
/// Explicit custom set assignment only. Its source steps are PostHit, ModExpires,
/// EveryFrame(10), HitPreCrit. Port stores HP as 0..100 and runs this at 60 Hz.
pub(crate) const REVIVAL_ID:&str="PERK_REVIVAL_SET_REGEN";
#[derive(Deserialize)]struct RevivalData{#[serde(flatten)]definition:Def,additional_damage:[f32;3],regen_base:f32,pulse_frames:u32}
fn revival_data()->&'static RevivalData{static DB:OnceLock<RevivalData>=OnceLock::new();DB.get_or_init(||serde_json::from_str(include_str!("../assets/data/revival_recovered.json")).expect("source Revival data"))}
#[derive(Clone,Debug,Default)]pub struct RevivalState{pub step:u32,pub left:u32,counter:f32,pulse_left:u32,rate:f32}
impl RevivalState{
 fn contact(&mut self,authored_hp:f32,limit:f32,frames:u32){
  if !authored_hp.is_finite()||authored_hp<=0.{return;}
  if self.step<3{self.counter+=authored_hp/100.;if self.counter>=limit{self.step+=1;self.counter=0.;}}
  if self.step>0{self.left=frames;}
 }
 fn tick(&mut self,age:u32,frames:u32,delta:f32)->f32{
  if self.left>0{self.left-=1;if self.left==0{self.step=self.step.saturating_sub(1);self.counter=0.;if self.step>0{self.left=frames;}}}
  // Source ModAttributes duration is 10 frames: hold the sampled rate until its expiry.
  if self.pulse_left>0{self.pulse_left-=1;if self.pulse_left==0{self.rate=0.;}}
  let period=revival_data().pulse_frames;
  if self.step>0&&age%period==0{self.rate=delta*self.step as f32*revival_data().regen_base*100.;self.pulse_left=period;}
  self.rate
 }
}
pub(crate) fn revival_additional_hp(step:u32)->f32{if (1..=3).contains(&step){revival_data().additional_damage[(step-1) as usize]*100.}else{0.}}
fn revival_post_hit(a:&mut Actor,authored:f32,source:Source,blocked:bool){
 if !source.melee()||blocked||a.hp<=0.{return;}
 let Some(e)=active(a,Kind::Revival)else{return;};let (limit,frames)=(e.n("DmgLimit",0.15),e.frames());
 a.status.mythic.revival.contact(authored,limit,frames);
}
fn revival_tick(a:&mut Actor)->f32{let Some(e)=active(a,Kind::Revival)else{a.status.mythic.revival=Default::default();return 0.;};let (frames,delta)=(e.frames(),e.n("HealDelta",1000.));let age=a.status.mythic.age;a.status.mythic.revival.tick(age,frames,delta)}
pub(crate) fn end_round(a:&mut Actor){a.status.mythic.revival=Default::default();}

fn dec(v:&mut u32){*v=v.saturating_sub(1)}
pub fn tick(a:&mut Actor){if a.hp<=0.{return}ensure_round(a);a.status.mythic.age=a.status.mythic.age.saturating_add(1);crate::mythic_extra::tick(a);crate::boss::tick(a);dec(&mut a.status.mythic.titan_wait);let heal=revival_tick(a);let s=&mut a.status;let mut hp=a.hp+heal;if s.bleed>0{if s.bleed_phase>=s.bleed_lag{hp-=s.bleed_rate;}s.bleed_phase=(s.bleed_phase+1)%(s.bleed_lag+10);}if s.poison>0{hp-=s.poison_rate;}if s.regen>0{hp+=s.regen_rate;}if s.bomb==1{hp-=s.bomb_damage;}for t in [&mut s.bleed,&mut s.poison,&mut s.regen,&mut s.shield,&mut s.frenzy,&mut s.overheat,&mut s.weak,&mut s.stun,&mut s.bomb]{dec(t)}if s.stun==0{s.stun_factor=0.;}a.hp=hp.clamp(0.,100.);}
#[derive(Clone,Copy,Debug,PartialEq,Eq)]pub enum Source{Weapon,Unarmed,Ranged,Magic}
impl Source{pub(crate) fn melee(self)->bool{matches!(self,Self::Weapon|Self::Unarmed)}fn name(self)->&'static str{match self{Self::Weapon=>"Weapon",Self::Unarmed=>"Unarmed",Self::Ranged=>"RangedMissilePerk",Self::Magic=>"MagicMissile"}}}
pub(crate) fn rand(seed:&mut u64)->f32{*seed=seed.wrapping_mul(6364136223846793005).wrapping_add(1442695040888963407);((*seed>>40) as f32)/16777216.}
/// Shared damage pipeline for melee, throws and missiles. XML coefficients interpreted locally;
/// Native scalar DamageConverter/Aspect recovered; complete event ordering is not.
pub fn hit(a:&mut Actor,b:&mut Actor,damage:f32,source:Source,blocked:bool,head:bool,seed:&mut u64)->f32{damage_impl(a,b,damage,damage,source,blocked,head,seed,false,false,false,true,None)}
/// Both directions are detected before either is applied. A hit already confirmed
/// in this physics step is not erased by the other fighter being processed first.
pub fn confirmed_hit(a:&mut Actor,b:&mut Actor,damage:f32,source:Source,blocked:bool,head:bool,seed:&mut u64)->f32{damage_impl(a,b,damage,damage,source,blocked,head,seed,true,false,false,true,None)}
pub(crate) fn confirmed_body_hit(a:&mut Actor,b:&mut Actor,damage:f32,base:f32,source:Source,blocked:bool,head:bool,legs:bool,critical:bool,allow_critical:bool,plan:AdditionalHit,seed:&mut u64)->f32{damage_impl(a,b,damage,base,source,blocked,head,seed,true,legs,critical,allow_critical,Some(plan))}
fn damage_impl(a:&mut Actor,b:&mut Actor,mut damage:f32,base_damage:f32,source:Source,blocked:bool,head:bool,seed:&mut u64,confirmed:bool,legs:bool,critical:bool,allow_critical:bool,plan:Option<AdditionalHit>)->f32{
 use Kind::*;
 a.damage_state.last_critical=false;a.damage_state.last_blocked=blocked;
 if (!confirmed&&a.hp<=0.)||b.hp<=0.||!damage.is_finite()||damage<=0.{return 0.;}
 ensure_round(a);ensure_round(b);
 // Keep original BaseDamage separate from the reconstructed converted damage.
 let raw_damage=damage;
 let attacker_converter=crate::damage::converter(a);
 damage=crate::boss::before(a,b,damage,source,blocked,seed);if damage<=0.{return 0.;}
 let was_dead=a.hp<=0.;let melee=source.melee();
 let mut outgoing=vec![];let mut incoming=vec![];
 if !blocked{
  for e in &b.enchants{
   if !plan.is_some_and(|p|p.native_phases)&&e.kind==Absorb&&e.has("Defense",if head{"HeadDefense"}else{"BodyDefense"})&&rand(seed)<e.chance(base_damage,raw_damage,crate::damage::resistance(a),attacker_converter){return 0.;}
  }
 }
 // XML HitPreCrit absorption and Titan shield precede outgoing effects.
 if titan_shield_ready(b){b.status.mythic.titan_wait=active(b,Titan).map(|e|e.n("Cooldown",600.).clamp(1.,7200.) as u32).unwrap_or(600);return 0.;}
 if !blocked{
  for e in &b.enchants{
   if !e.has("Defense",if head{"HeadDefense"}else{"BodyDefense"}){continue;}
   if e.kind==PainRecharge&&!melee||e.kind==Shield&&b.status.shield>0||e.kind==Frenzy&&b.status.frenzy>0||e.kind==Overheat&&b.status.overheat>0{continue;}
   if matches!(e.kind,Shield|Regen|Return|PainRecharge|Frenzy|Overheat|Blood)&&rand(seed)<e.chance(base_damage,raw_damage,crate::damage::resistance(a),attacker_converter){incoming.push(e.clone());}
  }
 }
 if !blocked{
  for e in &a.enchants{
   if !e.has("Animation",source.name())&&!(source==Source::Ranged&&e.has("Animation","RangedMissile")){continue;}
   // These source triggers only activate if their flag is absent. In particular
   // a second hit must not postpone an already planted time bomb.
   if match e.kind{Frenzy=>a.status.frenzy>0,Overheat=>a.status.overheat>0,Weak=>b.status.weak>0,Stun=>b.status.stun>0||active(b,Titan).is_some()||crate::boss::has(b,"PERK_TITAN"),Bomb=>b.status.bomb>0,Precision=>plan.is_some_and(|p|p.native_phases)||critical||!allow_critical||outgoing.iter().any(|e:&Effect|e.kind==Precision),_=>false}{continue;}
   if !matches!(e.kind,Life|Bleed|Poison|Frenzy|Overheat|Weak|Stun|Bomb|Precision|Recharge|Blood){continue;}
   // Original Bloodrage Less condition: the self-cost must be below current health.
   // Unit adaptation: both the hit and health are stored as percentage HP in this port.
   if e.kind==Blood&&crate::native_damage_math::transfer_damage(raw_damage,e.n("Base",-3000.).abs()*e.n("Factor",3.)*0.0001,crate::damage::converter(b),attacker_converter)>=a.hp{continue;}
   if rand(seed)<e.chance(base_damage,raw_damage,crate::damage::resistance(b),attacker_converter){outgoing.push(e.clone());}
  }
 }
 a.damage_state.last_critical=critical||outgoing.iter().any(|e|e.kind==Precision);
 // HitPostCrit activates shielding/frenzy before the current damage is applied.
 for e in &incoming{if e.kind==Shield{b.status.shield=e.frames();b.status.shield_factor=e.n("HitDamageIncrease",0.25).clamp(0.,1.);}}
 for e in &outgoing{if e.kind==Frenzy{a.status.frenzy=e.frames();a.status.frenzy_factor=e.n("HitDamageIncrease",2.5).max(0.);}}
 if a.status.weak>0{damage*=a.status.weak_factor;}
 if melee&&a.status.frenzy>0{damage*=a.status.frenzy_factor;}
 if melee&&a.status.overheat>0&&!blocked{damage*=a.status.overheat_factor;a.status.overheat=0;}
 if b.status.shield>0{damage*=b.status.shield_factor;}
 if b.status.stun>0&&!blocked&&b.status.stun_factor>0.&&matches!(b.reaction,Some((Move::Hit,_,"Stun"|"StunTransitionFromIdle"))){
  if matches!(b.reaction,Some((Move::Hit,_,"Stun"))){damage*=b.status.stun_factor;}
  b.status.stun=0;b.status.stun_factor=0.;
 }
 for e in &outgoing{match e.kind{Precision=>damage*= (e.n("DamageFactor",10000.)/10000.).clamp(-6.,6.).exp2(),Blood=>damage*=e.n("Factor",3.),_=>{}}}
 damage=crate::mythic_extra::before(a,b,damage,source,blocked,plan.is_some());damage=mythic_damage(a,b,damage,source,blocked,plan.map(|_|base_damage));
 if plan.is_some_and(|p|p.native_phases){revival_post_hit(a,base_damage,source,blocked);}
 let actual=damage.clamp(0.,100.).min(b.hp);b.hp=(b.hp-actual).max(0.);
 if actual>0.{
  for e in outgoing{let duration=e.frames();let base=e.n("Base",0.);match e.kind{
   Life=>a.hp=(a.hp+actual*(base/10000.).clamp(0.,2.5)).min(100.),
   Bleed=>{if b.status.bleed==0{b.status.bleed_phase=0;}b.status.bleed=duration;b.status.bleed_lag=e.n("LagFrames",50.).clamp(0.,7200.) as u32;b.status.bleed_rate=base.abs()/10000.;},
   Poison=>{b.status.poison=duration;b.status.poison_rate=base.abs()/10000.;},
   Recharge=>a.charge=(a.charge+(actual*base.max(0.)/10000.*3.6) as u32).min(360),
   Stun=>{b.status.stun=duration.min(150);b.status.stun_factor=1.+e.n("DamageFactor",15850.)/10000.;},
   Overheat=>{a.status.overheat=duration;a.status.overheat_factor=1.+base/10000.;},
   Bomb=>{if b.status.bomb==0{b.status.bomb=duration;b.status.bomb_damage=23.*attacker_converter*base.max(0.);}},
   Weak=>{b.status.weak=duration;b.status.weak_factor=e.n("HitDamageIncrease",0.25).clamp(0.,1.);},
   Blood=>a.hp=(a.hp-crate::native_damage_math::transfer_damage(actual,base.abs()/10000.,crate::damage::converter(b),attacker_converter)).max(1.),_=>{}
  }}
  for e in incoming{let duration=e.frames();let base=e.n("Base",0.);match e.kind{
   Regen=>{b.status.regen=duration;b.status.regen_rate=base.max(0.)/10000.;},
   Return=>a.hp=(a.hp-actual*base.abs()/10000.).max(0.),
   PainRecharge=>b.charge=(b.charge+(actual*base.max(0.)/10000.*3.6) as u32).min(360),
   Frenzy=>{b.status.frenzy=duration;b.status.frenzy_factor=e.n("HitDamageIncrease",2.5).max(0.);},
   Overheat=>{b.status.overheat=duration;b.status.overheat_factor=1.+base/10000.;},_=>{}
  }}
 }
 if actual>0.&&!plan.is_some_and(|p|p.native_phases){revival_post_hit(a,base_damage,source,blocked);}
 crate::boss::after(b,actual,source,blocked);
 if was_dead{a.hp=0.;}else{if actual>0.&&plan.is_some_and(|p|p.gust){a.status.extra.gust_fly=false;a.status.extra.gust.timer=0;}crate::mythic_extra::after(a,b,actual,source,blocked,seed,legs,plan.is_some_and(|p|p.native_phases));}
 actual
}
pub fn forge_options(slot:&str)->Vec<&'static str>{db().options.get(slot).into_iter().flatten().filter(|id|supported(id)&&!crate::mythic_forge::is_mythic(id)).map(String::as_str).collect()}
#[cfg(test)]mod tests{use super::*;#[test]fn catalog(){assert_eq!(db().magic.len(),85);assert_eq!(db().perks.len(),74);assert!(magic("NoMagic").is_none());assert!(magic("MAGIC_FIRE_BALL").is_some());assert!(supported("PERK_ITEM_SPECIAL_BLEEDING_MAGIC"));assert!(!supported("PERK_SHADOW_CLOAK"));assert!(forge_options("Magic").len()>3);}}

#[cfg(test)]mod effect_tests{use super::*;use crate::core::Fight;
fn guaranteed(id:&str)->Effect{compile(&Ref{id:id.into(),params:Attr::from([("Chance".into(),"1".into()),("ChanceFactor".into(),"100".into()),("Aspect".into(),"1000".into())])}).unwrap()}
#[test]fn magic_bleeds_and_ticks(){let mut f=Fight::default();let [a,b]=&mut f.actors;a.enchants=vec![guaranteed("PERK_ITEM_SPECIAL_BLEEDING_MAGIC")];hit(a,b,10.,Source::Magic,false,false,&mut f.rng);assert!(b.status.bleed>0);let hp=b.hp;for _ in 0..50{tick(b);}assert_eq!(b.hp,hp);tick(b);assert!(b.hp<hp);}
#[test]fn weapon_does_not_trigger_magic_perk(){let mut f=Fight::default();let [a,b]=&mut f.actors;a.enchants=vec![guaranteed("PERK_ITEM_SPECIAL_BLEEDING_MAGIC")];hit(a,b,10.,Source::Weapon,false,false,&mut f.rng);assert_eq!(b.status.bleed,0);}
#[test]fn body_absorption_and_block(){let mut f=Fight::default();let [a,b]=&mut f.actors;b.enchants=vec![guaranteed("PERK_ITEM_SPECIAL_DAMAGE_ABSORPTION_BODY_ARMOR")];assert_eq!(hit(a,b,20.,Source::Weapon,false,false,&mut f.rng),0.);assert_eq!(b.hp,100.);assert_eq!(hit(a,b,4.,Source::Weapon,true,false,&mut f.rng),4.);}}

#[cfg(test)]mod mythic_tests{use super::*;use crate::core::Fight;fn equip(a:&mut Actor,id:&str,n:usize){let e=compile(&Ref{id:id.into(),params:Attr::new()}).unwrap();a.enchants=vec![e;n];if n==5{if let Some(ids)=extras().sets.get(id){for i in ids{if let Some(item)=crate::equipment::item(i){match item.kind.as_str(){"Weapon"=>a.weapon_id=i.clone(),"Armor"=>a.armor_id=i.clone(),"Helm"=>a.helm_id=i.clone(),"Ranged"=>a.ranged_id=i.clone(),_=>{}}}else{a.magic_id=i.clone();}}}}init_round(a);}
#[test]fn titan_cooldown(){let mut f=Fight::default();let [a,b]=&mut f.actors;equip(b,"PERK_TITANS_SHIELD",1);for _ in 0..600{tick(b);}assert_eq!(hit(a,b,10.,Source::Weapon,false,false,&mut f.rng),0.);assert_eq!(hit(a,b,10.,Source::Weapon,false,false,&mut f.rng),10.);}
#[test]fn guardian_full_set_only(){let mut f=Fight::default();let [a,b]=&mut f.actors;equip(b,"PERK_GUARDIAN_SET_PROTECTION",1);assert_eq!(hit(a,b,10.,Source::Weapon,false,false,&mut f.rng),10.);equip(b,"PERK_GUARDIAN_SET_PROTECTION",5);for _ in 0..3{assert_eq!(hit(a,b,10.,Source::Weapon,false,false,&mut f.rng),2.);}assert_eq!(hit(a,b,10.,Source::Weapon,false,false,&mut f.rng),10.);assert_eq!(hit(b,a,10.,Source::Weapon,false,false,&mut f.rng),15.);}
#[test]fn monk_charge(){let mut f=Fight::default();let [a,b]=&mut f.actors;equip(a,"PERK_MONK_SET_WHIRL",5);for _ in 0..3{hit(a,b,20.,Source::Weapon,false,false,&mut f.rng);b.hp=100.;}assert_eq!(hit(a,b,10.,Source::Weapon,false,false,&mut f.rng),55.);}
#[test]fn sentinel_return(){let mut f=Fight::default();let [a,b]=&mut f.actors;equip(b,"PERK_SENTINEL_SET_SUPER_RETURN",5);for _ in 0..4{hit(b,a,20.,Source::Weapon,false,false,&mut f.rng);a.hp=100.;}hit(a,b,10.,Source::Weapon,false,false,&mut f.rng);assert!((a.hp-97.).abs()<1e-5);}}

pub fn cast_magic_id(a:&Actor)->&str{if a.status.extra.stolen_timer>0&&!a.status.extra.stolen.is_empty(){&a.status.extra.stolen}else{&a.magic_id}}

#[cfg(test)]mod coverage14_tests{use super::*;
#[test]fn dispatcher_inventory(){assert_eq!(db().perks.keys().filter(|x|supported(x)).count(),73);assert_eq!(db().magic.iter().chain(extra_magic().base_magic.iter()).filter(|x|magic(&x.id).is_some()).count(),86);}
#[test]fn boss_cooldowns_initialized(){let mut f=crate::core::Fight::default();let a=&mut f.actors[0];let id="PERK_EARTHQUAKE";a.enchants=vec![compile(&Ref{id:id.into(),params:Attr::new()}).unwrap()];init_round(a);let wait=a.status.extra.boss_wait[id];assert!(wait>0);tick(a);assert_eq!(a.status.extra.boss_wait[id],wait-1);}
}

#[cfg(test)]mod preview7_tests{use super::*;use crate::core::Fight;
fn perk(id:&str)->Effect{compile(&Ref{id:id.into(),params:Attr::from([("Chance".into(),"1".into()),("ChanceFactor".into(),"100".into()),("Aspect".into(),"1000".into())])}).unwrap()}
#[test]fn ranged_source_matches_original_perk(){let mut f=Fight::default();let [a,b]=&mut f.actors;a.enchants=vec![perk("PERK_ITEM_SPECIAL_LIFESTEAL_RANGED")];a.hp=50.;hit(a,b,10.,Source::Ranged,false,false,&mut f.rng);assert!(a.hp>50.);}
#[test]fn source_bleed_cycle(){let mut f=Fight::default();let [a,b]=&mut f.actors;a.enchants=vec![perk("PERK_ITEM_SPECIAL_BLEEDING_WEAPON")];hit(a,b,10.,Source::Weapon,false,false,&mut f.rng);let hp=b.hp;assert_eq!(b.status.bleed,300);for _ in 0..300{tick(b);}assert_eq!(b.status.bleed,0);assert!((hp-b.hp-30.).abs()<0.001);}
#[test]fn poison_and_regen_source_rates(){let mut f=Fight::default();let [a,b]=&mut f.actors;a.enchants=vec![perk("PERK_ITEM_SPECIAL_INTOXICATION_WEAPON")];hit(a,b,10.,Source::Weapon,false,false,&mut f.rng);let hp=b.hp;for _ in 0..300{tick(b);}assert!((hp-b.hp-15.).abs()<0.01);}
#[test]fn bomb_does_not_refresh(){let mut f=Fight::default();let [a,b]=&mut f.actors;a.enchants=vec![perk("PERK_ITEM_SPECIAL_TIME_BOMB_WEAPON")];hit(a,b,10.,Source::Weapon,false,false,&mut f.rng);assert_eq!(b.status.bomb,120);for _ in 0..30{tick(b);}hit(a,b,10.,Source::Weapon,false,false,&mut f.rng);assert_eq!(b.status.bomb,90);}
#[test]fn overheat_only_melee(){let mut f=Fight::default();let [a,b]=&mut f.actors;init_round(a);init_round(b);a.status.overheat=300;a.status.overheat_factor=2.;assert_eq!(hit(a,b,10.,Source::Magic,false,false,&mut f.rng),10.);assert_eq!(a.status.overheat,300);assert_eq!(hit(a,b,10.,Source::Unarmed,false,false,&mut f.rng),20.);assert_eq!(a.status.overheat,0);}
#[test]fn absorbed_hit_does_not_proc(){let mut f=Fight::default();let [a,b]=&mut f.actors;a.enchants=vec![perk("PERK_ITEM_SPECIAL_BLEEDING_WEAPON")];b.enchants=vec![perk("PERK_ITEM_SPECIAL_DAMAGE_ABSORPTION_BODY_ARMOR")];assert_eq!(hit(a,b,10.,Source::Weapon,false,false,&mut f.rng),0.);assert_eq!(b.status.bleed,0);}
#[test]fn round_clears_effects(){let mut a=Fight::default().actors[0].clone();init_round(&mut a);a.status.bleed=100;a.status.bomb=50;a.status.frenzy=300;init_round(&mut a);assert_eq!((a.status.bleed,a.status.bomb,a.status.frenzy),(0,0,0));}
}

#[cfg(test)]mod revival_native_tests{use super::*;
 #[test]fn source_steps_and_refresh(){let mut s=RevivalState::default();s.contact(7.5,0.15,300);assert_eq!(s.step,0);s.contact(7.5,0.15,300);assert_eq!(s.step,1);s.contact(15.,0.15,300);assert_eq!(s.step,2);s.contact(15.,0.15,300);assert_eq!(s.step,3);s.contact(90.,0.15,300);assert_eq!(s.step,3);assert_eq!(s.left,300);for i in 1..=300{s.tick(i,300,1000.);}assert_eq!((s.step,s.left),(2,300));for i in 301..=900{s.tick(i,300,1000.);}assert_eq!(s.step,0);}
 #[test]fn explicit_full_set_only(){let mut a=crate::core::Fight::default().actors[0].clone();a.mythic_slots=Some(std::array::from_fn(|_|REVIVAL_ID.into()));init_round(&mut a);assert!(active(&a,Kind::Revival).is_some());assert!(active(&a,Kind::Monk).is_none());a.mythic_slots.as_mut().unwrap()[0].clear();init_round(&mut a);assert!(active(&a,Kind::Revival).is_none());}
 #[test]fn native_contact_addition_and_healing(){let mut f=crate::core::Fight::default();let [a,b]=&mut f.actors;a.mythic_slots=Some(std::array::from_fn(|_|REVIVAL_ID.into()));init_round(a);init_round(b);a.hp=50.;let _=crate::damage::resolve(a,b,15.,Source::Weapon,false,false,false,false,&mut f.rng);assert_eq!(a.status.mythic.revival.step,1);assert!((additional_precrit(a,b,Source::Weapon,false).extra_hp-17.5).abs()<0.0001);assert_eq!(additional_precrit(a,b,Source::Magic,false).extra_hp,0.);assert_eq!(additional_precrit(a,b,Source::Weapon,true).extra_hp,0.);for _ in 0..10{tick(a);}assert!(a.hp>50.);end_round(a);assert_eq!(a.status.mythic.revival.step,0);}
}
