//! Source constants from the mod's internalSettings.xml and CharacterProgress.xml.
//! Native scalar damage scaling and converter field recovered in Preview 13.
//! WarriorPower/attribute alignment, full event order and rating aggregation remain hypotheses.
use std::{collections::BTreeMap,sync::OnceLock};
use serde::Deserialize;
use crate::{core::Actor,enchant::Source,content::{Content,Warrior,val},profile::Profile};
#[derive(Deserialize)]struct Rules{rating:Vec<RatingRule>,starting:BTreeMap<String,f32>,gain:BTreeMap<String,f32>,doubling:f32,resistance_doubling:f32,base:f32,combo_min:u32,combo_time:u32,announcement:u32,style_gain:f32,style_decay:f32,style_penalty:f32,styles:Vec<BTreeMap<String,String>>,difficulty:Vec<f32>,shock_threshold:f32,shock_decay:f32,shock_delay:u32}
#[derive(Deserialize)]struct RatingRule{source:String,base:f32,cancel:String,terms:Vec<crate::physics::DamageTerm>,defenses:Vec<RatingDefense>}
#[derive(Deserialize)]struct RatingDefense{attribute:String,weight:f32}
fn rules()->&'static Rules{static DB:OnceLock<Rules>=OnceLock::new();DB.get_or_init(||serde_json::from_str(include_str!("../assets/data/combat_rules_preview11.json")).expect("combat rules"))}
const STATS:[(&str,&str);6]=[("WeaponDamage","Weapon"),("UnarmedDamage","Armor"),("BodyDefense","Armor"),("HeadDefense","Helm"),("RangedDamage","Ranged"),("MagicDamage","Magic")];
#[derive(Clone,Debug,Default)]pub struct Stats{attrs:BTreeMap<String,f32>,alignment:Option<crate::native_battle_context::Binding>,native_hit:crate::native_damage_math::NativeHitContext}
impl Stats{fn get(&self,k:&str)->f32{self.attrs.get(k).copied().unwrap_or(0.)} fn has(&self,k:&str)->bool{self.attrs.contains_key(k)} fn set(&mut self,k:&str,v:f32){if v.is_finite(){self.attrs.insert(k.into(),v);}}}
#[derive(Clone,Debug,Default)]pub struct State{pub combo:u32,pub combo_left:u32,pub style:f32,pub shock:f32,pub loosen:u32,pub disarmed:bool,charge_fraction:f32,pub last_critical:bool,pub last_blocked:bool}
pub fn player(p:&Profile,c:&Content)->Stats{let r=rules();let mut s=Stats{attrs:r.starting.clone(),alignment:None,native_hit:Default::default()};for (k,slot) in STATS{let v=s.get(k)+r.gain.get(k).copied().unwrap_or(0.)*(p.level.clamp(1,52)-1) as f32+p.stat(c,slot,k) as f32;s.set(k,v);}s}
pub fn enemy(w:&Warrior,c:&Content)->Option<Stats>{let mut s=Stats{attrs:rules().starting.clone(),alignment:None,native_hit:Default::default()};let power=w.attrs.get("WarriorPower").and_then(|v|v.parse::<f32>().ok()).filter(|v|v.is_finite());for(k,slot)in STATS{let base=w.attrs.get(k).and_then(|v|v.parse::<f32>().ok()).unwrap_or(s.get(k));let gear=w.items.iter().filter_map(|id|c.item(id)).filter(|i|i.kind==slot).map(|i|val(&i.attrs,k) as f32).last().unwrap_or(0.);s.set(k,base+power.unwrap_or(gear));}for k in ["CriticalChance","CriticalDamage","BlockDamageFactor","MagicInitialCharge","InitialMagicCharge","MagicPainRecharge","MagicDamageRecharge","ShockCriticalHitChance","ShockHeadHitChance","DamageFactor","EnchantmentResistance","RangedQuantity","DamageConverter"]{if let Some(v)=w.attrs.get(k).and_then(|v|v.parse().ok()){s.set(k,v);}}if w.attrs.contains_key("NotAI")&&val(&w.attrs,"NotAI")!=0{return None;}Some(s)}
fn attribute(s:Source)->&'static str{match s{Source::Weapon=>"WeaponDamage",Source::Unarmed=>"UnarmedDamage",Source::Ranged=>"RangedDamage",Source::Magic=>"MagicDamage"}}
// Legacy rating estimator only; the native RatingEvaluation is not reconstructed.
fn exp(v:f32)->f32{v.clamp(-6.,6.).exp2()}
fn coefficient(s:&Stats,k:&str)->f32{crate::native_damage_math::attribute_factor(s.get(k),rules().base,true)}
/// The actor parameter (not a global damage formula). Helpers inherit their parent Stats.
pub fn converter(a:&Actor)->f32{crate::native_damage_math::validated_converter(a.damage_stats.as_ref().and_then(|s|s.attrs.get("DamageConverter").copied()))}
/// Round context is assigned explicitly by campaign::round; reset on every new round.
/// No alignment for unbound or unsupported stages. Child actors clone the parent Stats.
pub fn bind_round(actors:&mut [Actor;2],stage:&crate::content::Stage){
 let [a,b]=actors;
 if let Some(stats)=a.damage_stats.as_mut(){stats.alignment=None;stats.native_hit=Default::default();}
 if let Some(stats)=b.damage_stats.as_mut(){stats.alignment=None;stats.native_hit=Default::default();}
 let Some((pa,pb))=crate::native_battle_context::pair(stage) else{return;};
 if let (Some(aa),Some(bb))=(&mut a.damage_stats,&mut b.damage_stats){aa.alignment=Some(pa);bb.alignment=Some(pb);}
}
fn aligned_ratio(a:&Stats,b:&Stats,source:Source,rule:Option<&crate::physics::Attack>,defense:&str)->Option<f32>{
 let (ca,cb)=(a.alignment?,b.alignment?);
 let terms:Vec<(&str,f32,f32)>=match rule{
  Some(r) if !r.damage_types.is_empty()=>r.damage_types.iter().map(|t|(t.attribute.as_str(),a.get(&t.attribute),t.shift)).collect(),
  Some(_)=>return None, // no authored type; don't invent a native list
  None=>vec![(attribute(source),a.get(attribute(source)),0.)], // inferred source for AI/basic direct attacks
 };
 if !b.has(defense)||terms.iter().any(|(key,_,_)|!a.has(key)){return None;}
 let delta=crate::native_battle_context::delta(ca,cb,&terms,defense,b.get(defense),rules().doubling)?;
 let factor=crate::native_damage_math::damage_scale(delta,rules().doubling);
 factor.is_finite().then_some(factor)
}
fn default_stats()->Stats{Stats{attrs:rules().starting.clone(),alignment:None,native_hit:Default::default()}}
fn fallback_stats()->&'static Stats{static DB:OnceLock<Stats>=OnceLock::new();DB.get_or_init(default_stats)}
/// Damage already expressed as percent of 100 HP, before enchantments.
/// Native exponent has no +/-6 clamp. Final finite cap is a port safety policy only.
pub fn convert(a:&Actor,b:&Actor,base:f32,source:Source,blocked:bool,head:bool,critical:bool)->f32{convert_authored(a,b,base,source,blocked,head,critical,None)}
fn convert_authored(a:&Actor,b:&Actor,base:f32,source:Source,blocked:bool,head:bool,critical:bool,rule:Option<&crate::physics::Attack>)->f32{
 convert_with_extra(a,b,base,source,blocked,head,critical,rule,0.,0)
}
fn convert_with_extra(a:&Actor,b:&Actor,base:f32,source:Source,blocked:bool,head:bool,critical:bool,rule:Option<&crate::physics::Attack>,extra_base:f32,attribute_shift:i32)->f32{
 if !base.is_finite()||base<=0.{return 0.;}
 let fallback=fallback_stats();let aa=a.damage_stats.as_ref().unwrap_or(fallback);let bb=b.damage_stats.as_ref().unwrap_or(fallback);
 // 0x339d8fc: authored first defense key precedes block and body-part defense.
 // Source internalSettings.xml uses BodyDefense for both BlockDefense and fallback.
 let defense=crate::native_damage_math::defense_key(rule.and_then(|r|r.defense_types.first()).map(|t|t.attribute.as_str()),blocked,Some(if head{"HeadDefense"}else{"BodyDefense"}),"BodyDefense","BodyDefense");
 let defense_value=bb.get(defense);
 let ratio=match (&a.damage_stats,&b.damage_stats){(Some(_),Some(_))=>{let attack=rule.and_then(|r|r.damage_types.iter().filter(|t|aa.has(&t.attribute)).map(|t|aa.get(&t.attribute)+t.shift).max_by(f32::total_cmp)).unwrap_or_else(||aa.get(attribute(source)));aligned_ratio(aa,bb,source,rule,defense).unwrap_or_else(||crate::native_damage_math::damage_scale(attack-defense_value,rules().doubling))},_=>{let power=match source{Source::Ranged=>a.ranged_power,Source::Magic=>a.magic_power,_=>a.power};power*(1.-if defense=="HeadDefense"{b.head_armor}else{b.armor})}};
 // Native multiplication by the converter occurs after the hit factors (0x33a087c).
 // The remaining inputs to those factors are still reconstructed in this port.
 let value=crate::native_damage_math::ordered_hit(crate::native_damage_math::HitFactors {
  base, extra_base, ratio, block:if blocked{coefficient(bb,"BlockDamageFactor")}else{1.},
  critical:if critical&&!blocked{coefficient(aa,"CriticalDamage")}else{1.},
  attribute:crate::native_damage_math::damage_attribute_factor((aa.get("DamageFactor") as i32).saturating_add(attribute_shift),rules().base,20_000.0), model_factor:aa.native_hit.model, fists_factor:(source==Source::Unarmed&&!a.weapon.armed()).then_some(aa.native_hit.fists),
  role_factor:aa.native_hit.role, actor_factor:aa.native_hit.actor, converter:converter(a),
 });
 if value.is_nan(){0.}else{value.clamp(0.,100000.)}
}
pub fn critical(a:&Actor,blocked:bool,allowed:bool,seed:&mut u64)->bool{if blocked||!allowed{return false;}let s=a.damage_stats.as_ref().unwrap_or_else(||fallback_stats());crate::enchant::rand(seed)<(s.get("CriticalChance")*rules().base).clamp(0.,1.)}
pub fn resistance(b:&Actor)->f32{b.damage_stats.as_ref().map(|s|s.get("EnchantmentResistance")).unwrap_or(0.)}
pub fn start(a:&mut Actor){a.damage_state=State::default();if let Some(s)=&a.damage_stats{if a.magic{let v=if s.has("MagicInitialCharge"){s.get("MagicInitialCharge")}else{s.get("InitialMagicCharge")};a.charge=(360.*(v*rules().base).clamp(0.,1.)).round() as u32;}if s.has("RangedQuantity"){a.ammo=s.get("RangedQuantity").clamp(0.,100.) as u32;}}}
fn charge(a:&mut Actor,amount:f32,key:&str){if !crate::special::can_cast(a)||a.hp<=0.{return;}let Some(s)=&a.damage_stats else{return};let n=(a.damage_state.charge_fraction+amount*3.6*coefficient(s,key)).min(360.);let whole=n.floor().max(0.);a.charge=a.charge.saturating_add(whole as u32).min(360);a.damage_state.charge_fraction=if a.charge==360{0.}else{n-whole};}
pub fn on_damage(a:&mut Actor,b:&mut Actor,actual:f32,source:Source,blocked:bool,head:bool,critical:bool,seed:&mut u64){if actual<=0.{return;}if source!=Source::Magic{charge(a,actual,"MagicDamageRecharge");}charge(b,actual,"MagicPainRecharge");if blocked{return;}let r=rules();a.damage_state.combo=a.damage_state.combo.saturating_add(1);a.damage_state.combo_left=r.combo_time;a.damage_state.style=(a.damage_state.style+r.style_gain).min((r.styles.len()-1) as f32);b.damage_state.combo=0;b.damage_state.combo_left=0;b.damage_state.style=(b.damage_state.style-r.style_penalty).max(0.);
 // Source threshold and delay, reconstructed accumulation. No shock for invulnerable/unarmed/dead fighters.
 if b.hp>0.&&b.weapon.armed()&&!b.damage_state.disarmed&&b.damage_state.loosen==0&&!b.dummy&&(head||critical){let s=a.damage_stats.as_ref().unwrap_or_else(||fallback_stats());let chance=((if head{s.get("ShockHeadHitChance")}else{0.})+(if critical{s.get("ShockCriticalHitChance")}else{0.}))*r.base;if crate::enchant::rand(seed)<chance.clamp(0.,1.){b.damage_state.shock+=r.shock_threshold;if b.damage_state.shock>=r.shock_threshold{b.damage_state.loosen=r.shock_delay.max(1);}}}}
pub fn tick(a:&mut Actor)->bool{let r=rules();let s=&mut a.damage_state;s.combo_left=s.combo_left.saturating_sub(1);if s.combo_left==0{s.combo=0;}s.style=(s.style-r.style_decay/60.).max(0.);s.shock=(s.shock-r.shock_decay).max(0.);if s.loosen>0{s.loosen-=1;if s.loosen==0&&a.weapon.armed()&&a.hp>0.{s.disarmed=true;return true;}}false}
pub fn style_index(a:&Actor)->usize{(a.damage_state.style.floor() as usize).min(rules().styles.len()-1)}
pub fn style_image(a:&Actor)->&'static str{rules().styles[style_index(a)].get("BarImage").map(String::as_str).unwrap_or("FightUI.CrazyBar_0_Start")}
pub fn style_name(a:&Actor)->&'static str{rules().styles[style_index(a)].get("TextImage").map(String::as_str).unwrap_or("")}
pub fn combo(a:&Actor)->Option<u32>{(a.damage_state.combo>=rules().combo_min).then_some(a.damage_state.combo)}
pub fn announcement()->u32{rules().announcement}
/// Source weights retained; approximate damage-ratio score for future UI use.
pub fn difficulty(ratio:f32)->usize{rules().difficulty.iter().rposition(|v|ratio>=*v).unwrap_or(0)}
#[cfg(test)]mod tests{use super::*;use crate::{core::Fight,inventory::Weapon};#[test]fn source_multipliers(){let r=rules();assert_eq!(r.doubling,10.);let s=default_stats();assert!((coefficient(&s,"BlockDamageFactor")-0.2).abs()<0.0001);assert!((coefficient(&s,"CriticalDamage")-1.5).abs()<0.001);assert_eq!(r.combo_time,90);assert_eq!(r.combo_min,3);}#[test]fn doubling_and_block(){let mut f=Fight::default();let [a,b]=&mut f.actors;let mut s=default_stats();s.set("WeaponDamage",10.);a.damage_stats=Some(s.clone());s.set("BodyDefense",0.);b.damage_stats=Some(s);assert!((convert(a,b,10.,Source::Weapon,false,false,false)-20.).abs()<0.001);assert!((convert(a,b,10.,Source::Weapon,true,false,true)-4.).abs()<0.001);}#[test]fn combo_and_shock(){let mut f=Fight::default();let[a,b]=&mut f.actors;b.weapon=Weapon::Katana;let mut s=default_stats();s.set("ShockHeadHitChance",10000.);a.damage_stats=Some(s);for _ in 0..3{on_damage(a,b,1.,Source::Weapon,false,true,false,&mut f.rng);}assert_eq!(combo(a),Some(3));for _ in 0..11{assert!(!tick(b));}assert!(tick(b));for _ in 0..90{tick(a);}assert_eq!(combo(a),None);}#[test]fn native_converter_in_direct_pipeline(){let mut f=Fight::default();let [a,b]=&mut f.actors;let mut s=default_stats();s.set("WeaponDamage",10.);s.set("DamageConverter",2.);a.damage_stats=Some(s.clone());s.set("BodyDefense",0.);s.set("DamageConverter",1.);b.damage_stats=Some(s);assert_eq!(converter(a),2.);assert!((convert(a,b,10.,Source::Weapon,false,false,false)-40.).abs()<0.001);assert!((crate::native_damage_math::normalize_hit(40.,converter(a))-0.2).abs()<0.00001);}#[test]fn difficulty_thresholds(){assert_eq!(difficulty(0.81),0);assert_eq!(difficulty(1.3),2);assert_eq!(difficulty(5.2),4);}}
/// All confirmed direct attacks (melee, projectile, grab and child) enter one pipeline.
pub fn resolve(a:&mut Actor,b:&mut Actor,base:f32,source:Source,blocked:bool,head:bool,critical:bool,legs:bool,seed:&mut u64)->f32{resolve_authored(a,b,base,source,blocked,head,critical,legs,None,seed)}
pub fn resolve_authored(a:&mut Actor,b:&mut Actor,base:f32,source:Source,blocked:bool,head:bool,critical:bool,legs:bool,rule:Option<&crate::physics::Attack>,seed:&mut u64)->f32{
 resolve_authored_permission(a,b,base,source,blocked,head,critical,legs,rule,true,seed)
}
pub fn resolve_authored_permission(a:&mut Actor,b:&mut Actor,base:f32,source:Source,blocked:bool,head:bool,critical:bool,legs:bool,rule:Option<&crate::physics::Attack>,allow_critical:bool,seed:&mut u64)->f32{
 resolve_phases(a,b,base,source,blocked,head,Some(critical),legs,rule,allow_critical,seed)
}
/// Live confirmed contact: perform the native pre-crit and post-crit phases before scalar conversion.
pub fn resolve_contact(a:&mut Actor,b:&mut Actor,base:f32,source:Source,blocked:bool,head:bool,legs:bool,rule:Option<&crate::physics::Attack>,allow_critical:bool,seed:&mut u64)->f32{
 resolve_phases(a,b,base,source,blocked,head,None,legs,rule,allow_critical,seed)
}
fn resolve_phases(a:&mut Actor,b:&mut Actor,base:f32,source:Source,blocked:bool,head:bool,forced_critical:Option<bool>,legs:bool,rule:Option<&crate::physics::Attack>,allow_critical:bool,seed:&mut u64)->f32{
 a.damage_state.last_critical=false;a.damage_state.last_blocked=blocked;
 if b.hp<=0.||!base.is_finite()||base<=0.{return 0.;}
 // Resolve source-authored additions before the scalar chain, not as flat HP afterward.
 crate::enchant::ensure_round(a);crate::enchant::ensure_round(b);
 let mut plan=crate::enchant::additional_precrit(a,b,source,blocked);
 plan.native_phases=forced_critical.is_none();
 if plan.native_phases{crate::mythic_extra::magma_pre_hit(a,blocked);}
 let pre_blocked=blocked&&!plan.pre_unblock;
 let pre_defense=crate::native_damage_math::defense_key(rule.and_then(|r|r.defense_types.first()).map(|t|t.attribute.as_str()),blocked,Some(if head{"HeadDefense"}else{"BodyDefense"}),"BodyDefense","BodyDefense");
 if plan.native_phases{plan.attribute_shift=crate::enchant::absorption_precrit(a,b,base,pre_defense,seed);}
 let allow_critical=allow_critical&&!rule.is_some_and(|r|r.no_critical)&&!pre_blocked&&!plan.no_critical;
 // A block broken during PreCrit is eligible; one broken only during PostCrit is not rerolled.
 let mut critical=allow_critical&&forced_critical.unwrap_or_else(||{let s=a.damage_stats.as_ref().unwrap_or_else(||fallback_stats());let shift=crate::mythic_extra::magma_critical_shift(a,b);crate::enchant::rand(seed)<((s.get("CriticalChance")+shift)*rules().base).clamp(0.,1.)});
 crate::enchant::additional_postcrit(a,b,&mut plan);
 if plan.native_phases{if plan.hunger{a.status.extra.hunger.ready=false;}crate::mythic_extra::hunger_post_crit(a,b);}
 let blocked=pre_blocked&&!plan.post_unblock;
 if plan.native_phases{if let Some(shift)=crate::enchant::precision_postcrit(a,b,base,source,blocked,critical,allow_critical,seed){plan.attribute_shift=plan.attribute_shift.saturating_add(shift);critical=true;}}
 let d=convert_with_extra(a,b,base,source,blocked,head,critical,rule,plan.extra_hp,plan.attribute_shift);
 a.damage_state.last_blocked=blocked;
 let defense_head=!blocked&&rule.and_then(|r|r.defense_types.first()).map(|r|r.attribute=="HeadDefense").unwrap_or(head);
 let result=crate::enchant::confirmed_body_hit(a,b,d,base,source,blocked,defense_head,legs,critical,allow_critical,plan,seed);
 if plan.native_phases{crate::mythic_extra::magma_post_hit(a,b);}
 let critical=a.damage_state.last_critical;
 let before=a.damage_state.style;on_damage(a,b,result,source,blocked,head,critical,seed);if result>0.&&!blocked{if let Some(r)=rule{a.damage_state.style=(before+rules().style_gain*r.style_factor.max(0.)).min((rules().styles.len()-1) as f32);}}result
}
pub fn clear_charge_fraction(a:&mut Actor){a.damage_state.charge_fraction=0.;}
/// Detached rigid weapon uses the exact rendered surface for floor, wall and swept fighter contacts.
/// The original multi-body chain/disarm controller remains unrecovered; no damage or pickup is invented.
#[derive(Clone,Debug)]pub struct Dropped{
 pub vertices:Vec<[f32;3]>,pub pos:bevy::math::Vec2,pub previous:bevy::math::Vec2,pub angle:f32,pub previous_angle:f32,
 velocity:bevy::math::Vec2,spin:f32,inverse_inertia:f32,radius:f32,age:u32,sleep:u16,settled:bool,owner_clear:bool,
}
impl Dropped{
 fn rotate(v:bevy::math::Vec2,angle:f32)->bevy::math::Vec2{let (sn,cs)=angle.sin_cos();bevy::math::Vec2::new(v.x*cs-v.y*sn,v.x*sn+v.y*cs)}
 fn local(p:&[f32;3])->bevy::math::Vec2{bevy::math::Vec2::new(p[0],p[1])}
 fn contact_impulse(&mut self,point:bevy::math::Vec2,n:bevy::math::Vec2,surface_velocity:bevy::math::Vec2,restitution:f32,friction:f32)->f32{
  let r=point-self.pos;let v=self.velocity+bevy::math::Vec2::new(-r.y,r.x)*self.spin-surface_velocity;let vn=v.dot(n);if vn>=0.{return 0.;}
  let lever=r.perp_dot(n);let j=(-(1.+restitution)*vn/(1.+lever*lever*self.inverse_inertia)).clamp(0.,1200.);
  self.velocity+=n*j;self.spin+=lever*j*self.inverse_inertia;
  let tangent=bevy::math::Vec2::new(-n.y,n.x);let rxt=r.perp_dot(tangent);let vt=(self.velocity+bevy::math::Vec2::new(-r.y,r.x)*self.spin-surface_velocity).dot(tangent);
  let jt=(-vt/(1.+rxt*rxt*self.inverse_inertia)).clamp(-j*friction,j*friction);self.velocity+=tangent*jt;self.spin+=rxt*jt*self.inverse_inertia;self.velocity=self.velocity.clamp_length_max(1600.);self.spin=self.spin.clamp(-30.,30.);j
 }
 fn boundaries(&mut self){use bevy::math::Vec2;let wall=crate::ragdoll::WALL;for n in [Vec2::Y,Vec2::X,Vec2::NEG_X]{
  let plane=if n==Vec2::Y{0.}else{-wall};let point=self.vertices.iter().map(|p|self.pos+Self::rotate(Self::local(p),self.angle)).min_by(|p,q|p.dot(n).total_cmp(&q.dot(n)));
  if let Some(point)=point{let depth=plane-point.dot(n);if depth>=-0.01{self.pos+=n*depth.max(0.);self.contact_impulse(point+n*depth.max(0.),n,Vec2::ZERO,if self.velocity.length()<45.{0.}else{0.15},0.55);}}
 }}
 pub fn step(&mut self){use bevy::math::Vec2;self.previous=self.pos;self.previous_angle=self.angle;self.age=self.age.saturating_add(1);if self.settled{return;}
  let dt=1./120.;self.velocity.y-=crate::ragdoll::source_gravity()*dt;self.velocity*=0.999;self.spin*=0.997;
  // Substep rotating long surfaces to prevent crossing the floor/walls between poses.
  let sub=((self.velocity.length()+self.spin.abs()*self.radius)*dt/6.).ceil().clamp(1.,8.) as usize;
  for _ in 0..sub{let h=dt/sub as f32;self.pos+=self.velocity*h;self.angle+=self.spin*h;for _ in 0..3{self.boundaries();}}
  let lowest=self.vertices.iter().map(|p|self.pos.y+Self::rotate(Self::local(p),self.angle).y).fold(f32::INFINITY,f32::min);
  if lowest<0.6&&self.velocity.length()<15.&&self.spin.abs()<0.45{self.sleep=self.sleep.saturating_add(1);}else{self.sleep=0;}
  if self.sleep>=24{self.settled=true;self.velocity=Vec2::ZERO;self.spin=0.;}
 }
 /// Use actual moving triangle surfaces versus the same hurt capsules as combat CCD.
 /// Reaction is bounded physical momentum only (not another hit or enchantment proc).
 pub fn interact(&mut self,owner:usize,actors:&mut [Actor;2],old:[&crate::combat::Snapshot;2],new:[&crate::combat::Snapshot;2]){
  use bevy::math::{Vec2,Vec3};use crate::combat_ccd::{self,Contact};
  for i in 0..2{
   let targets=old[i].targets.iter().zip(&new[i].targets);let lo=self.previous.min(self.pos)-Vec2::splat(self.radius+2.);let hi=self.previous.max(self.pos)+Vec2::splat(self.radius+2.);
   let mut best:Option<(Contact,Vec2,Vec2)>=None;
   for (a,b) in targets{let r=Vec2::splat(a.shape.radius.max(b.shape.radius));let l=a.shape.a.min(a.shape.b).min(b.shape.a).min(b.shape.b)-r;let h=a.shape.a.max(a.shape.b).max(b.shape.a).max(b.shape.b)+r;if !lo.cmple(h).all()||!l.cmple(hi).all(){continue;}
    for tri in self.vertices.chunks_exact(3){let x=std::array::from_fn(|j|self.previous+Self::rotate(Self::local(&tri[j]),self.previous_angle));let y=std::array::from_fn(|j|self.pos+Self::rotate(Self::local(&tri[j]),self.angle));if let Some(contact)=combat_ccd::surface(x,y,a.shape,b.shape){if best.is_none_or(|(c,_,_)|contact.t<c.t){let axis=a.shape.at(b.shape,contact.t);let ab=axis.b-axis.a;let t=((contact.point-axis.a).dot(ab)/ab.length_squared().max(1e-6)).clamp(0.,1.);let center=axis.a.lerp(axis.b,t);let vel=(b.shape.a.lerp(b.shape.b,t)-a.shape.a.lerp(a.shape.b,t))*120.;best=Some((contact,center,vel));}}}
   }
   // A released weapon initially overlaps the holder. Enable owner collisions only after separation.
   if i==owner&&!self.owner_clear{if best.is_none()&&self.age>=2{self.owner_clear=true;}continue;}
   if let Some((c,center,vel))=best{let at=self.previous.lerp(self.pos,c.t);let mut n=(at-center).normalize_or_zero();if n.length_squared()<0.01{n=(self.velocity-vel).normalize_or_zero()*-1.;}if n.length_squared()<0.01{n=Vec2::Y;}
    // On a swept entry use contact pose; when already touching only resolve approaching velocity.
    let approach=(self.velocity-vel).dot(n);if approach< -0.5{if c.t>1e-4{self.pos=at;self.angle=self.previous_angle+(self.angle-self.previous_angle)*c.t;}self.pos+=n*0.5;let j=self.contact_impulse(c.point,n,vel,0.12,0.3);if j>0.{self.sleep=0;self.settled=false;let impulse=-n*(j*0.15).min(60.);if let Some(r)=&mut actors[i].motion.ragdoll{r.kick(c.point,Vec3::new(impulse.x,impulse.y,0.),0.);}else{actors[i].push=(actors[i].push+impulse.x).clamp(-500.,500.);}}}
   }
  }
  self.boundaries();
 }
}
pub fn release(a:&mut Actor,lib:&crate::assets::Library)->Option<Dropped>{use bevy::math::Vec2;
 let surface=crate::equipment::weapon_surface(a,lib);let now=crate::physics::current_world(a,lib);let velocities=crate::physics::release_velocity(a,&now);
 // Both hands inherit animation/knockback velocity. Source release delay and gravity are retained;
 // the exact unit conversion for Shock/Impulse is not known.
 let hand_velocity=((velocities[6]+velocities[7])*0.5).truncate().clamp_length_max(900.);
 a.weapon=crate::inventory::Weapon::Fists;if let Some(s)=&mut a.damage_stats{s.set("WeaponDamage",0.);}if a.anim.action.weapon_attack(){a.react(crate::animation::Move::Idle,None);}a.motion.flex.weapon=None;
 let pts:Vec<_>=surface.into_iter().filter(|t|t.iter().all(|v|v.is_finite())).flatten().collect();if pts.is_empty(){return None;}
 // Triangle area weighting prevents dense capsule tessellation from shifting center of mass.
 let mut sum=Vec2::ZERO;let mut area=0.;for t in pts.chunks_exact(3){let w=(t[1]-t[0]).perp_dot(t[2]-t[0]).abs()*0.5;sum+=(t[0]+t[1]+t[2])*(w/3.);area+=w;}
 let center=if area>1e-4{sum/area}else{pts.iter().copied().sum::<Vec2>()/(pts.len() as f32)};
 let radius=pts.iter().map(|p|p.distance(center)).fold(0.,f32::max).max(1.);let moment=(pts.iter().map(|p|p.distance_squared(center)).sum::<f32>()/(pts.len() as f32)).max(4.);
 let vertices=pts.iter().map(|p|[p.x-center.x,p.y-center.y,0.]).collect();Some(Dropped{vertices,pos:center,previous:center,angle:0.,previous_angle:0.,velocity:hand_velocity+Vec2::new(-a.facing*45.,-30.),spin:-a.facing*3.,inverse_inertia:1./moment,radius,age:0,sleep:0,settled:false,owner_clear:false})
}
#[cfg(test)]mod dropped_tests{use super::*;use bevy::math::Vec2;
 fn test_weapon()->Dropped{Dropped{vertices:vec![[-50.,-2.,0.],[50.,-2.,0.],[50.,2.,0.],[-50.,-2.,0.],[50.,2.,0.],[-50.,2.,0.]],pos:Vec2::new(0.,200.),previous:Vec2::new(0.,200.),angle:0.,previous_angle:0.,velocity:Vec2::new(850.,-400.),spin:12.,inverse_inertia:1./833.,radius:51.,age:0,sleep:0,settled:false,owner_clear:true}}
 #[test]fn no_floor_or_wall_penetration(){let mut d=test_weapon();for _ in 0..1200{d.step();assert!(d.pos.is_finite()&&d.angle.is_finite());for p in &d.vertices{let v=d.pos+Dropped::rotate(Dropped::local(p),d.angle);assert!(v.y>=-0.02&&v.x.abs()<=crate::ragdoll::WALL+0.02);}}}
}

/// Reconstructed rating: expected source-weighted damage per side, not native RatingEvaluation.
fn rating(a:&Stats,b:&Stats,weapon:bool,ranged:bool,magic:bool)->f32{let mut value=0.;for rule in &rules().rating{if (rule.source=="Weapon"&&!weapon)||(rule.cancel=="NoRanged"&&!ranged)||(rule.cancel=="NoMagic"&&!magic){continue;}let attack=rule.terms.iter().filter(|t|a.has(&t.attribute)).map(|t|a.get(&t.attribute)+t.shift).max_by(f32::total_cmp).unwrap_or(0.);for d in &rule.defenses{value+=rule.base*d.weight*exp((attack-b.get(&d.attribute))/rules().doubling);}}value.max(0.00001)}
pub fn stage_difficulty(p:&Profile,c:&Content,st:&crate::content::Stage)->Option<usize>{let w=st.warriors.first()?;let b=enemy(w,c)?;let a=player(p,c);let available=|slot:&str,none:&str|p.equipped.get(slot).is_some_and(|v|v!=none);let foe=|slot:&str,none:&str|w.items.iter().rev().find(|id|c.item(id).is_some_and(|i|i.kind==slot)).is_some_and(|v|v!=none);let ours=rating(&a,&b,available("Weapon","Fists"),available("Ranged","NoRanged"),available("Magic","NoMagic"));let theirs=rating(&b,&a,foe("Weapon","Fists"),foe("Ranged","NoRanged"),foe("Magic","NoMagic"));Some(difficulty(theirs/ours))}

#[cfg(test)]
mod bound_round_tests {
 use super::*;
 use crate::core::Fight;
 #[test]
 fn live_convert_uses_bound_rules_and_clone_inherits_role() {
  let content=Content::load();
  let stage=content.fights.iter().find(|s|s.id=="Punchbag|Training|2").unwrap();
  let mut fight=Fight::default();
  let mut stats=default_stats();stats.set("WeaponDamage",40.);stats.set("BodyDefense",20.);
  fight.actors[0].damage_stats=Some(stats.clone());fight.actors[1].damage_stats=Some(stats);
  let value=|a:&Actor,b:&Actor|convert(a,b,10.,Source::Weapon,false,false,false);
  assert!((value(&fight.actors[0],&fight.actors[1])-40.).abs()<1e-4);
  bind_round(&mut fight.actors,stage);
  assert!((value(&fight.actors[0],&fight.actors[1])-20.).abs()<1e-4);
  assert!((value(&fight.actors[1],&fight.actors[0])-40.).abs()<1e-4);
  let child=fight.actors[1].clone();
  assert_eq!(value(&child,&fight.actors[0]),value(&fight.actors[1],&fight.actors[0]));
  let unsupported=content.fights.iter().find(|s|s.id=="ZONE_1|Challenger|1").unwrap();
  bind_round(&mut fight.actors,unsupported);
  assert!((value(&fight.actors[0],&fight.actors[1])-40.).abs()<1e-4);
 }
}

#[cfg(test)]
mod additional_event_tests {
 use super::*;
 use crate::{core::Fight,enchant::{self,Ref}};
 fn setup(id:&str)->Fight{
  let mut f=Fight::default();
  let [a,b]=&mut f.actors;
  let mut sa=default_stats();sa.set("WeaponDamage",5.);sa.set("CriticalChance",0.);
  let mut sb=default_stats();sb.set("BodyDefense",15.);
  a.damage_stats=Some(sa);b.damage_stats=Some(sb);
  a.mythic_slots=Some(std::array::from_fn(|_|id.to_owned()));
  a.enchants=vec![enchant::compile(&Ref{id:id.into(),params:Default::default()}).unwrap()];
  enchant::init_round(a);enchant::init_round(b);f
 }
 fn near(x:f32,y:f32){assert!((x-y).abs()<0.001,"{x} vs {y}");}
 #[test] fn monk_bonus_scales_once_and_suppresses_crit(){
  let mut f=setup("PERK_MONK_SET_WHIRL");let [a,b]=&mut f.actors;
  for _ in 0..3{near(resolve(a,b,20.,Source::Weapon,false,false,false,false,&mut f.rng),10.);b.hp=100.;}
  near(resolve(a,b,10.,Source::Weapon,false,false,true,false,&mut f.rng),27.5);
  assert!(!a.damage_state.last_critical);b.hp=100.;
  near(resolve(a,b,10.,Source::Weapon,false,false,false,false,&mut f.rng),5.);
 }
 #[test] fn magma_bonus_breaks_block_before_crit(){
  let mut f=setup("PERK_MAGMA_VOLCANO_SET");let [a,b]=&mut f.actors;
  a.status.extra.magma.ready=true;a.status.extra.magma.area_x=b.x;
  near(resolve(a,b,10.,Source::Weapon,true,false,false,false,&mut f.rng),10.);
  assert!(!a.damage_state.last_blocked);assert!(!a.damage_state.last_critical);
 }
 #[test] fn hunger_bonus_consumed_and_next_hit_is_blocked(){
  let mut f=setup("PERK_KARCER_HUNGER_SET");let [a,b]=&mut f.actors;
  a.status.extra.hunger.ready=true;
  near(resolve(a,b,10.,Source::Weapon,true,false,false,false,&mut f.rng),12.5);
  assert!(!a.damage_state.last_blocked);assert!(!a.status.extra.hunger.ready);
  near(resolve(a,b,10.,Source::Weapon,true,false,false,false,&mut f.rng),1.);
  assert!(a.damage_state.last_blocked);
 }
 #[test] fn gust_followup_waits_two_frames_and_consumes_flag(){
  let mut f=setup("PERK_GUST_SET_WIND_MAKER");let [a,b]=&mut f.actors;
  a.status.extra.gust_fly=true;a.status.extra.gust.pulse_wait=2;b.motion.elevation=25.;
  near(resolve(a,b,10.,Source::Weapon,false,false,false,false,&mut f.rng),5.);
  enchant::tick(a);assert_eq!(a.status.extra.gust.pulse_wait,1);enchant::tick(a);
  near(resolve(a,b,10.,Source::Weapon,true,false,true,false,&mut f.rng),4.);
  assert!(!a.status.extra.gust_fly);assert!(!a.damage_state.last_critical);
 }
 #[test] fn unused_revival_values(){assert_eq!([0,1,2,3,4].map(enchant::revival_additional_hp),[0.,17.5,22.5,27.5,0.]);}
}

#[cfg(test)]mod native_factor_integration_tests{
 use super::*;
 #[test]fn factors_reach_damage_path(){
  let mut f=crate::core::Fight::default();
  let [a,b]=&mut f.actors;
  a.damage_stats=Some(default_stats()); b.damage_stats=Some(default_stats());
  a.damage_stats.as_mut().unwrap().set("DamageFactor",0.);
  a.damage_stats.as_mut().unwrap().set("DamageConverter",1.);
  a.damage_stats.as_mut().unwrap().set("WeaponDamage",10.);
  b.damage_stats.as_mut().unwrap().set("BodyDefense",10.);
  let base=convert(a,b,1.,Source::Weapon,false,false,false);
  assert!(base>0.);
  let s=a.damage_stats.as_mut().unwrap();
  s.native_hit.model=2.;s.native_hit.role=3.;s.native_hit.actor=0.5;
  assert_eq!(convert(a,b,1.,Source::Weapon,false,false,false),base*3.);
  let inherited=a.clone();assert_eq!(convert(&inherited,b,1.,Source::Weapon,false,false,false),base*3.);
 }
}
