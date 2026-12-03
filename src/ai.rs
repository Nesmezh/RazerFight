//! Offline opponent controller using the original RazerFight tactic XML parameters.
//! Binary OutcomeTables are inventoried, not interpreted; scores/prediction are
//! local reconstructions. AI only proposes actions; the shared combat path deals damage.
use bevy::prelude::{Vec2};
use serde::Deserialize;
use std::{collections::BTreeMap,sync::OnceLock};
use crate::{core::Actor,animation::Move,assets::Library,physics,equipment,inventory::Weapon,special::Shot};
#[derive(Deserialize,Debug)]struct Node{tag:String,attrs:BTreeMap<String,String>,children:Vec<Node>}
impl Node{
 fn child(&self,tag:&str)->Option<&Self>{self.children.iter().find(|x|x.tag==tag)}
 fn named(&self,tag:&str,key:&str,name:&str)->Option<&Self>{self.children.iter().find(|x|x.tag==tag&&x.attrs.get(key).map(String::as_str).unwrap_or("")==name)}
 fn value(&self,k:&str)->Option<f32>{self.attrs.get(k).and_then(|v|v.parse::<f32>().ok()).filter(|v|v.is_finite())}
 fn n(&self,k:&str,d:f32)->f32{self.value(k).unwrap_or(d)}
}
#[derive(Deserialize)]struct Db{profiles:BTreeMap<String,Node>,move_rules:BTreeMap<String,Node>}
fn db()->&'static Db{static DB:OnceLock<Db>=OnceLock::new();DB.get_or_init(||serde_json::from_str(include_str!("../assets/data/ai_tactics.json")).expect("AI tactics XML import"))}
pub fn names()->impl Iterator<Item=&'static str>{db().profiles.keys().map(String::as_str)}
pub fn normalize(name:&str)->&'static str{db().profiles.get_key_value(name).map(|(n,_)|n.as_str()).unwrap_or("Standard")}
/// Pick the profile from the actual opponent's original stage record, never the
/// player's save or menu. Missing/unknown data falls back to Standard.
/// Preserve explicit mod assignments even if base-game bosses differ.
pub fn opponent_tactic(stage:Option<&crate::content::Stage>)->&'static str {
 stage.and_then(|s|s.warriors.first()).and_then(|w|w.attrs.get("Tactic"))
  .map(|name|normalize(name)).unwrap_or("Standard")
}
#[derive(Clone,Copy,Debug,PartialEq,Eq,Default)]pub enum Special{#[default] None,Ranged,Magic,Boss}
#[derive(Clone,Copy,Debug)]pub struct Decision{pub action:Move,pub special:Special}
impl Decision{fn movement(action:Move)->Self{Self{action,special:Special::None}}fn special(special:Special)->Self{Self{action:Move::Idle,special}}}
#[derive(Clone,Copy,Debug)]struct Sample{frame:usize,lo:Vec2,hi:Vec2,damage:f32}
#[derive(Debug,Default)]struct Cache{key:Option<(Weapon,String,String,String)>,attacks:Vec<(Move,Vec<Sample>)>,timings:BTreeMap<String,(f32,f32,f32)>,rules:BTreeMap<String,&'static Node>}
const ATTACKS:[Move;11]=[Move::Punch,Move::Heavy,Move::Double,Move::Upper,Move::Low,Move::Spin,Move::Super,Move::Kick,Move::LowKick,Move::HighKick,Move::JumpKick];
impl Cache{
 fn refresh(&mut self,a:&Actor,lib:&Library){
  if self.key.as_ref().is_some_and(|k|k.0==a.weapon&&k.1==a.weapon_id&&k.2==a.armor_id&&k.3==a.helm_id){return;}
  self.key=Some((a.weapon,a.weapon_id.clone(),a.armor_id.clone(),a.helm_id.clone()));self.attacks.clear();self.timings.clear();self.rules.clear();
  let mut ghost=Actor::new(0.,1.,a.weapon);ghost.weapon_id=a.weapon_id.clone();ghost.armor_id=a.armor_id.clone();ghost.helm_id=a.helm_id.clone();
  for action in ATTACKS{
   if equipment::resolve(&ghost,action)!=action{continue;}
   // Unarmed directional attacks can share a fallback high punch. Do not count
   // the same fallback as multiple distinct moves.
   if action.weapon_attack()&&!matches!(action,Move::Punch|Move::Heavy)&&equipment::motion(&ghost,action).is_none(){continue;}
   ghost.anim.set(action);let clip=ghost.clip();if let Some(name)=physics::source_move(&ghost){if let Some(rule)=db().move_rules.get(&format!("{}|{}",name,clip)){self.rules.insert(format!("{:?}",action),rule);}}let Some(c)=lib.db.clips.get(clip)else{continue;};if c.frames.is_empty(){continue;}
   let w=crate::combat_timing::window(&ghost,lib);let (begin,end,mid)=w.map(|w|(w.first,w.end,w.mid as f32)).unwrap_or((0,c.frames.len(),2.));self.timings.insert(format!("{:?}",action),(begin as f32,mid,physics::root_displacement(clip,begin as f32)));
   let mut samples=Vec::new();
   for attack in physics::attacks(&ghost).iter().filter(|x|x.damage>0.){
    let last=attack.end.min(end-1);let first=attack.start.max(begin);if first>last{continue;}
    let mut frames:Vec<_>=(first..=last).step_by(2).collect();if frames.last().copied()!=Some(last){frames.push(last);}
    let weapon=ghost.weapon.armed()&&attack.edges.iter().any(|e|physics::weapon_edge_name(e));
    for i in frames{let f=&c.frames[i];let mut lo=Vec2::splat(f32::INFINITY);let mut hi=Vec2::splat(f32::NEG_INFINITY);
     for e in &attack.edges{if let Some((cap,_))=physics::attack_edge(&ghost,f,e){let r=Vec2::splat(cap.radius);lo=lo.min(cap.a.min(cap.b)-r);hi=hi.max(cap.a.max(cap.b)+r);}}
     if weapon{if let Some((p,q))=equipment::weapon_model(&ghost).and_then(|m|m.local_bounds(f)){lo=lo.min(p);hi=hi.max(q);}}
     let x=Vec2::X*physics::root_displacement(clip,i as f32);lo+=x;hi+=x;
     if lo.is_finite()&&hi.is_finite()&&lo.cmple(hi).all(){samples.push(Sample{frame:i,lo,hi,damage:attack.damage});}
    }
   }
   if !samples.is_empty(){self.attacks.push((action,samples));}
  }
 }
 fn timing(&self,m:Move)->(f32,f32,f32){self.timings.get(&format!("{:?}",m)).copied().unwrap_or((0.,2.,0.))}
 fn rule(&self,m:Move)->Option<&'static Node>{self.rules.get(&format!("{:?}",m)).copied()}
 fn samples(&self,m:Move)->&[Sample]{self.attacks.iter().find(|(k,_)|*k==m).map(|(_,x)|x.as_slice()).unwrap_or(&[])}
}
#[derive(Clone,Copy)]struct Bounds{lo:Vec2,hi:Vec2}
fn bounds(a:&Actor,lib:&Library)->Bounds{let f=physics::pose(a,lib);let mut lo=Vec2::splat(f32::INFINITY);let mut hi=Vec2::splat(f32::NEG_INFINITY);for c in physics::hurt_body(a,&f){let r=Vec2::splat(c.radius);lo=lo.min(c.a.min(c.b)-r);hi=hi.max(c.a.max(c.b)+r);}if !lo.is_finite()||!hi.is_finite(){lo=Vec2::new(a.x-20.,a.motion.elevation);hi=Vec2::new(a.x+20.,a.motion.elevation+160.);}Bounds{lo,hi}}
fn separation(a:Bounds,b:Bounds)->f32{(a.lo-b.hi).max(b.lo-a.hi).max(Vec2::ZERO).length()}
fn world_bounds(s:&Sample,origin:f32,facing:f32,y:f32)->Bounds{let p=Vec2::new(origin+facing*s.lo.x,y+s.lo.y);let q=Vec2::new(origin+facing*s.hi.x,y+s.hi.y);Bounds{lo:p.min(q),hi:p.max(q)}}
#[derive(Clone,Copy,Debug)]struct Prediction{ticks:f32,gap:f32,damage:f32}
/// Predict a conservative envelope, never a guaranteed hit. Only combat::detect
/// can register an actual collision. Extrapolation is limited to 12 gameplay ticks.
fn predict(samples:&[Sample],origin:f32,facing:f32,y:f32,from:f32,root:f32,target:Bounds,velocity:f32,horizon:f32,mid:f32)->Option<Prediction>{
 let mut best:Option<Prediction>=None;
 for s in samples{let ticks=(s.frame as f32-from)*mid;if ticks< -1.||ticks>horizon{continue;}
  let offset=Vec2::X*(velocity*ticks.clamp(0.,12.)).clamp(-100.,100.);let target=Bounds{lo:target.lo+offset,hi:target.hi+offset};
  let gap=separation(world_bounds(s,origin-facing*root,facing,y),target);let p=Prediction{ticks:ticks.max(0.),gap,damage:s.damage};
  if best.is_none_or(|b|p.gap+0.20*p.ticks<b.gap+0.20*b.ticks){best=Some(p);}
 }best
}
/// Evaluate the source X-distance and animation predicates. Unsupported flag
/// queries remain unknown rather than being fabricated. Conditions guide choice,
/// not the actual hitbox or the player's available attacks.
struct RuleContext<'a>{me:&'a Actor,enemy:&'a Actor,mp:crate::transition::Pose,ep:crate::transition::Pose}
impl RuleContext<'_>{
 fn point(&self,n:&Node)->Option<f32>{let enemy=n.attrs.get("Player").is_some_and(|s|s=="Enemy");let (a,p)=if enemy{(self.enemy,&self.ep)}else{(self.me,&self.mp)};let part=n.attrs.get("Part").map(String::as_str).unwrap_or("");match n.attrs.get("Object").map(String::as_str).unwrap_or(""){
  "Pivot"=>Some(p[18].x),"Nodes"=>{let index=match part{"NPivot"=>18,"NHeel_1"=>31,"NHeel_2"=>30,"NToe_2"=>16,_=>return None};Some(p[index].x)},"Wall"=>Some(crate::ragdoll::WALL*a.facing*if part=="Back"{-1.}else{1.}),_=>None}}
 fn test(&self,n:&Node)->Option<bool>{let result=match n.tag.as_str(){
  "Distance"=>{let x=self.point(n.child("From")?)?;let y=self.point(n.child("To")?)?;let d=(x-y).abs();d>=n.n("Min",f32::NEG_INFINITY)&&d<=n.n("Max",f32::INFINITY)},
  "CurrentAnimation"=>{let a=if n.attrs.get("Player").is_some_and(|s|s=="Enemy"){self.enemy}else{self.me};match n.attrs.get("Name").map(String::as_str).unwrap_or(""){
   "Jump"=>matches!(a.anim.action,Move::Jump|Move::JumpKick),"Fall"=>matches!(a.anim.action,Move::Fall|Move::Thrown)||a.motion.ragdoll.is_some(),"Physical"=>a.motion.ragdoll.is_some(),"Kick"=>matches!(a.anim.action,Move::Kick|Move::HighKick|Move::LowKick|Move::JumpKick),"Punch"=>a.anim.action.weapon_attack()&&!a.weapon.armed(),"Weapon"=>a.anim.action.weapon_attack()&&a.weapon.armed(),_=>return None}},
  "Operator"|"Conditions"=>{let or=n.attrs.get("Type").is_some_and(|s|s=="Or");let mut unknown=false;for c in &n.children{match self.test(c){Some(v) if v==or=>return Some(or),None=>unknown=true,_=>{}}}if unknown{return None;}!or},_=>return None};Some(if n.n("Not",0.)!=0.{!result}else{result})}
}
#[derive(Clone,Copy,Default)]struct Context{distance:f32,health:f32,enemy_health:f32,hit:f32,damage:f32,counter:f32,frames:f32,child_frames:f32}
fn bounded(n:&Node,mut v:f32)->f32{let low=n.value("AntiLimit").or_else(||n.value("Antilimit"));let high=n.value("Limit");match(low,high){(Some(a),Some(b))=>v=v.clamp(a.min(b),a.max(b)),(Some(a),None)=>v=v.max(a),(None,Some(b))=>v=v.min(b),_=>{}}v.max(0.)}
fn factors(n:&Node,c:Context)->f32{n.n("CounterFactor",0.)*c.counter+n.n("HitFactor",0.)*c.hit+n.n("DamageFactor",0.)*c.damage+n.n("AnimationFramesFactor",0.)*c.frames+n.n("ChildFramesFactor",0.)*c.child_frames+n.n("DistanceFactor",0.)*c.distance+n.n("HealthFactor",0.)*c.health+n.n("EnemyHealthFactor",0.)*c.enemy_health}
fn chance(n:Option<&Node>,c:Context,kind:&str)->f32{let Some(n)=n else{return 0.;};let extra=n.named("AnimationFactors","Animation",kind).map(|x|factors(x,c)).unwrap_or(0.);bounded(n,n.n("Base",0.)+factors(n,c)+extra).clamp(0.,1.)}
fn weight(p:&Node,name:&str,c:Context,kind:&str)->f32{let Some(n)=p.child("AnimationWeights").and_then(|x|x.named("Animation","Name",name))else{return 0.;};let base=n.n("Base",0.);if base<=0.{return 0.;}let extra=n.named("AnimationFactors","Animation",kind).map(|x|factors(x,c)).unwrap_or(0.);bounded(n,base*(1.+factors(n,c)+extra+n.n("Shift",0.))).clamp(0.,100000.)}
fn random(seed:&mut u64)->f32{let mut x=(*seed).max(1);x^=x<<13;x^=x>>7;x^=x<<17;*seed=x;((x>>40) as f32)/16777216.}
fn weighted(seed:&mut u64,options:&[(Decision,f32)])->Decision{let sum: f32=options.iter().map(|(_,w)|w.max(0.)).sum();if sum<=0.||!sum.is_finite(){return Decision::movement(Move::Idle);}let mut r=random(seed)*sum;for &(m,w) in options{if w>0.{r-=w;if r<0.{return m;}}}options.iter().rev().find(|(_,w)|*w>0.).map(|(d,_)|*d).unwrap_or(Decision::movement(Move::Idle))}
fn add(o:&mut Vec<(Decision,f32)>,d:Decision,w:f32){if w.is_finite()&&w>0.{o.push((d,w));}}
fn ready(a:&Actor)->bool{a.hp>0.&&!a.dummy&&a.status.stun==0&&a.motion.ragdoll.is_none()&&!physics::recovering(a)&&a.anim.action.free()}
pub fn can_grab(a:&Actor,b:&Actor)->bool{crate::boss::can_throw(a,b)&&ready(a)&&b.hp>0.&&b.anim.action.free()&&b.motion.ragdoll.is_none()&&!physics::recovering(b)&&!physics::protected(b)&&(a.x-b.x).abs()<(if crate::boss191::titan(a){150.}else{70.})&&(a.motion.elevation-b.motion.elevation).abs()<24.}
/// Evaluate only visible/created projectiles. Does not read the player's input.
fn incoming(a:&Actor,shots:&[Shot],target:Bounds)->Option<(f32,bool,f32)>{
 let mut best:Option<(f32,bool,f32)>=None;
 for s in shots.iter().filter(|s|s.owner==0&&s.ttl>0){
  let t=match s.style.as_str(){"teleport"|"cloak"=>continue,"target"|"mind"|"ground"|"root"|"beam"|"aura"|"trap"|"melee"=>{if a.x< s.x-s.radius-25.||a.x>s.x+s.radius+25.{continue;}s.delay as f32},_=>{if target.hi.y<124.-s.radius||target.lo.y>124.+s.radius{continue;}let d=a.x-s.x;if d.abs()<=s.radius+25.{s.delay as f32}else{if s.speed.abs()<0.01||d*s.speed<=0.{continue;}(d.abs()-s.radius-25.)/s.speed.abs()+s.delay as f32}}};
  if t<=32.&&best.is_none_or(|b|t<b.0){best=Some((t,s.magic,s.damage));}
 }best
}
#[derive(Debug)]pub struct State{pub tactic:String,pub pending:Special,seed:u64,own:Cache,enemy:Cache,observed:Option<(Move,u32)>,seen:u64,previous_x:Option<f32>,velocity:f32,hold:Move,until:u64,threat_latch:bool,last_attacks:Vec<Move>,was_busy:bool,rest_until:u64}
impl Default for State{fn default()->Self{Self{tactic:"Standard".into(),pending:Special::None,seed:0x9b32f11d0323a2,own:Cache::default(),enemy:Cache::default(),observed:None,seen:0,previous_x:None,velocity:0.,hold:Move::Idle,until:0,threat_latch:false,last_attacks:vec![],was_busy:false,rest_until:0}}}
impl State{
 pub fn configure(&mut self,name:&str,salt:u64){*self=Self::default();self.tactic=normalize(name).into();self.seed^=salt.rotate_left(19);}
 fn commit(&mut self,d:Decision,tick:u64,p:&Node,c:Context){self.pending=d.special;self.hold=d.action;let wait=expected_wait(p,c);
  self.until=tick+if d.special!=Special::None{1}else if matches!(d.action,Move::Forward|Move::Back){6}else if d.action==Move::Block{5}else{wait.max(1)};
  if d.action.attack(){self.last_attacks.push(d.action);let n=p.child("Memory").map(|n|n.n("Strikes",3.)).unwrap_or(3.).clamp(0.,12.) as usize;while self.last_attacks.len()>n{self.last_attacks.remove(0);}}
 }
}
/// Use the imported per-tactic default wait. Step=1000 is a separate source
/// prediction category, not a 1000-tick idle delay. Tables remain reconstructed.
fn expected_wait(p:&Node,c:Context)->u64{p.child("ExpectedWait").and_then(|n|n.named("Animation","Name","")).map(|n|bounded(n,n.n("Base",0.)+factors(n,c))).unwrap_or(0.).ceil() as u64}
fn named_weight(p:&Node,a:&Actor,m:Move,c:Context)->f32{let category=if m.weapon_attack()&&a.weapon.armed(){"Weapon"}else{"ShortAttack"};let explicit=equipment::motion(a,m).map(|m|weight(p,&m.name,c,"")).unwrap_or(0.);let base=weight(p,category,c,"");if explicit>0.{explicit}else{base/if category=="Weapon"{7.}else{if a.weapon.armed(){4.}else{11.}}}}
/// 60 Hz decisions, independent of fixed 120 Hz physics and render FPS.
pub fn choose(state:&mut State,a:&Actor,b:&Actor,shots:&[Shot],tick:u64,lib:&Library)->Decision{
 state.pending=Special::None;
 if let Some(name)=crate::boss::tactic(a){if state.tactic!=name{state.tactic=name.into();state.until=0;state.hold=Move::Idle;state.rest_until=0;state.was_busy=false;}}
 if let Some(x)=state.previous_x{state.velocity=(state.velocity*0.65+(b.x-x).clamp(-18.,18.)*0.35).clamp(-18.,18.);}state.previous_x=Some(b.x);
 if state.observed.is_none_or(|(m,t)|m!=b.anim.action||b.anim.tick<t){state.seen=tick;state.threat_latch=false;}state.observed=Some((b.anim.action,b.anim.tick));
 if !ready(a)||b.hp<=0.{if a.hp>0.&&!a.dummy{state.was_busy=true;}state.until=0;state.hold=Move::Idle;return Decision::movement(Move::Idle);}
 let p=&db().profiles[normalize(&state.tactic)];state.own.refresh(a,lib);state.enemy.refresh(b,lib);
 let d=(a.x-b.x).abs();let mut c=Context{distance:d,health:a.hp/100.,enemy_health:b.hp/100.,..Default::default()};let ab=bounds(a,lib);let bb=bounds(b,lib);let conditions=RuleContext{me:a,enemy:b,mp:physics::current_world(a,lib),ep:physics::current_world(b,lib)};
 if std::mem::take(&mut state.was_busy){state.rest_until=tick+expected_wait(p,c);}
 let enemy_frame=b.anim.pose_tick(false)*0.5;let (_,enemy_mid,_)=state.enemy.timing(b.anim.action);let root=physics::root_displacement(b.clip(),enemy_frame);
 let threat=if b.anim.action.attack()&&b.motion.ragdoll.is_none(){predict(state.enemy.samples(b.anim.action),b.x,b.facing,b.motion.elevation,enemy_frame,root,ab,0.,30.,enemy_mid).filter(|x|x.gap<=18.)}else{None};
 if let Some(t)=threat{c.hit=1.;c.damage=(crate::damage::convert(b,a,t.damage,if b.weapon.armed()&&b.anim.action.weapon_attack(){crate::enchant::Source::Weapon}else{crate::enchant::Source::Unarmed},false,false,false)/100.).clamp(0.,1.);c.frames=t.ticks/2.;c.counter=1.;}
 let projectile=incoming(a,shots,ab);let danger=threat.is_some()||projectile.is_some()||b.anim.action==Move::Throw;
 if !danger{state.threat_latch=false;}
 let reaction_delay=p.child("ResponseDelay").and_then(|n|n.child("Min")).map(|n|n.n("Base",0.)).unwrap_or(0.).clamp(0.,60.) as u64;
 let away=(a.x-a.facing*80.).abs()<crate::ragdoll::WALL-10.;
 let best_defense=if danger&&!state.threat_latch&&tick>=state.seen+reaction_delay{
  state.threat_latch=true;let defense=p.child("UseDefense");let mut opts=Vec::new();
  if let Some((t,is_magic,damage))=projectile{let q=Context{child_frames:t/2.,hit:1.,damage:(damage/100.).clamp(0.,1.),..c};let name=if is_magic{"DodgeMagicChance"}else{"DodgeMissilesChance"};let kind=if is_magic{"MagicMissile"}else{"RangedMissile"};let roll=chance(p.child(name),q,kind);if random(&mut state.seed)<roll{if away{add(&mut opts,Decision::movement(Move::BackRoll),1.);}else{add(&mut opts,Decision::movement(Move::Jump),1.);}}}
  if b.anim.action==Move::Throw&&d<95.&&away{let q=p.child("Evades").and_then(|n|n.named("EvadeChance","Animation","Throw"));if random(&mut state.seed)<chance(q,c,"Throw"){add(&mut opts,Decision::movement(Move::BackRoll),1.);}}
  if threat.is_some()||projectile.is_some(){let block=chance(defense.and_then(|n|n.child("BlockChance")),c,"");let dodge=chance(defense.and_then(|n|n.child("DodgeChance")),c,"");if random(&mut state.seed)<block{add(&mut opts,Decision::movement(Move::Block),1.);}if away&&random(&mut state.seed)<dodge{add(&mut opts,Decision::movement(Move::BackRoll),1.);}}
  if !opts.is_empty(){Some(weighted(&mut state.seed,&opts))}else{None}
 }else{None};
 if let Some(x)=best_defense{state.commit(x,tick,p,c);if x.action==Move::Block{let until=threat.map(|t|t.ticks).unwrap_or(0.).max(projectile.map(|p|p.0).unwrap_or(0.)).clamp(0.,32.) as u64;state.until=tick+until+4;}return x;}
 if tick<state.until&&state.hold==Move::Block{return Decision::movement(Move::Block);}
 if tick<state.rest_until{return Decision::movement(Move::Idle);}
 if a.status.extra.boss_wait.get("BOSS_PERK_ADMIRAL_CANNONS")==Some(&0)&&a.cooldown<=1&&crate::special::can_boss(a,b){let x=Decision::special(Special::Boss);state.commit(x,tick,p,c);return x;}
 if tick<state.until&&state.hold.free(){return Decision::movement(state.hold);}
 let mut options=Vec::new();let mut reach=0.;let mut best_attack=0.;
 let counter_chance=chance(p.child("UseDefense").and_then(|n|n.child("CounterAttackChance")),c,"");let safe_chance=chance(p.child("UseSafeAttackChance"),c,"");
 for (m,samples) in &state.own.attacks{for s in samples{reach=f32::max(reach,s.hi.x);}if physics::protected(b){continue;}
  let (begin,mid,root)=state.own.timing(*m);
  let Some(hit)=predict(samples,a.x,a.facing,a.motion.elevation,begin,root,bb,state.velocity,150.,mid)else{continue;};
  if hit.gap>22.{continue;}
  let mut w=named_weight(p,a,*m,c)*(1.-hit.gap/24.).max(0.05)*(0.55+(hit.damage/20.).clamp(0.,2.))/(1.+hit.ticks/55.);
  if let Some(rule)=state.own.rule(*m){if rule.child("Conditions").and_then(|n|conditions.test(n))==Some(false){w*=0.12;}w*=rule.n("StyleFactor",1.).clamp(0.2,3.);}
  if !m.weapon_attack()||!a.weapon.armed(){let quick=p.child("QuickAttacks").and_then(|n|n.named("QuickAttackChance","Animation","ShortAttack"));if hit.ticks<20.{w*=1.+chance(quick,c,"ShortAttack");}}
  let repeat=state.last_attacks.iter().filter(|x|**x==*m).count() as f32;w/=1.+repeat*0.55;
  if let Some(t)=threat{if hit.ticks<t.ticks{w*=1.+counter_chance*2.;}else{w*=1.-safe_chance*0.7;}}
  if b.anim.action==Move::Block&&matches!(*m,Move::Low|Move::LowKick|Move::Super|Move::Heavy){w*=1.25;}
  best_attack=f32::max(best_attack,w);add(&mut options,Decision::movement(*m),w);
 }
 let ideal=(reach*0.62).clamp(55.,220.);let forward=weight(p,"ForwardStep",c,"");let retreat=weight(p,"BackStep",c,"")+weight(p,"Retreat",c,"");
 if d>ideal*0.8||(best_attack==0.&&d>65.&&!physics::protected(b)){let scale=if best_attack<=0.{2.0}else{(d/ideal-0.65).clamp(0.1,1.8)};add(&mut options,Decision::movement(Move::Forward),forward*scale);}
 if away&&d<ideal*1.35{let caution=chance(p.child("CautiousMovementsChance"),c,"");add(&mut options,Decision::movement(Move::Back),retreat*(0.15+caution+if danger{0.5}else{0.}));add(&mut options,Decision::movement(Move::BackRoll),weight(p,"BackHandflip",c,"")*(0.03+if danger{0.25}else{0.}));}
 if d>ideal*1.5&&best_attack==0.{add(&mut options,Decision::movement(Move::Roll),forward*0.10);}
 if d<ideal*1.4{add(&mut options,Decision::movement(Move::Jump),weight(p,"JumpUp",c,"")*0.25);}
 if can_grab(a,b){let q=p.child("QuickAttacks").and_then(|n|n.named("QuickAttackChance","Animation","Throw"));let w=weight(p,"TitanThrow",c,"")+chance(q,c,"Throw")*1000.;add(&mut options,Decision::movement(Move::Throw),w);}
 if a.cooldown<=1&&a.ranged&&a.ammo>0&&d>75.{add(&mut options,Decision::special(Special::Ranged),weight(p,"RangedPlayer",c,"RangedMissile")*(d/180.).clamp(0.3,1.5));}
 if a.cooldown<=1&&a.charge>=359&&crate::special::can_cast(a){let style=crate::enchant::magic(crate::enchant::cast_magic_id(a)).map(|m|m.style.as_str()).unwrap_or("");let in_range=match style{"aura"|"melee"=>d<110.,"beam"=>d<430.,_=>true};if in_range{add(&mut options,Decision::special(Special::Magic),weight(p,"MagicPlayer",c,""));}}
 if a.cooldown<=1&&crate::special::can_boss(a,b){add(&mut options,Decision::special(Special::Boss),weight(p,"BossAbility",c,"")*if d>300.{0.5}else{1.});}
 add(&mut options,Decision::movement(Move::Idle),weight(p,"",c,"")*if best_attack>0.{0.25}else{1.});
 let mut chosen=weighted(&mut state.seed,&options);
 // No move could reach: never freeze because a sparse tactic has no supported weight.
 if best_attack==0.&&d>ideal*1.2&&chosen.action==Move::Idle&&chosen.special==Special::None{chosen=Decision::movement(Move::Forward);}
 state.commit(chosen,tick,p,c);chosen
}
#[cfg(test)]mod tests{use super::*;
 #[test]fn source_post_action_waits(){let c=Context{health:1.,enemy_health:1.,..Default::default()};let p=&db().profiles;assert_eq!(expected_wait(&p["Standard"],c),5);assert_eq!(expected_wait(&p["Sensei"],c),30);assert_eq!(expected_wait(&p["Aggressive"],c),0);}
 #[test]fn all_original_profiles(){assert_eq!(names().count(),13);assert_eq!(normalize("unknown"),"Standard");let p=&db().profiles["Titan_Aggressive"];assert_eq!(p.child("AnimationWeights").unwrap().named("Animation","Name","ShortAttack").unwrap().n("Base",0.),400.);}
 #[test]fn tactics_differ(){let c=Context{distance:150.,..Default::default()};let db=db();assert!(weight(&db.profiles["Aggressive"],"ForwardStep",c,"")>weight(&db.profiles["Shogun"],"ForwardStep",c,""));assert_eq!(weight(&db.profiles["Lynx_Invisible"],"MagicPlayer",c,""),0.);}
 #[test]fn mirrored_reach_and_real_miss(){let sample=[Sample{frame:6,lo:Vec2::new(20.,50.),hi:Vec2::new(100.,100.),damage:10.}];let right=Bounds{lo:Vec2::new(90.,65.),hi:Vec2::new(110.,85.)};let left=Bounds{lo:Vec2::new(-110.,65.),hi:Vec2::new(-90.,85.)};let p=|f,b|predict(&sample,0.,f,0.,0.,0.,b,0.,30.,2.).unwrap();assert_eq!(p(1.,right).gap,0.);assert_eq!(p(-1.,left).gap,0.);assert!(p(-1.,right).gap>0.);assert!(predict(&sample,0.,1.,0.,8.,0.,right,0.,30.,2.).is_none());}
 #[test]fn weighted_seeded_and_zero(){let mut x=7;let mut y=7;let opts=[(Decision::movement(Move::Punch),100.),(Decision::movement(Move::Kick),10.)];for _ in 0..100{assert_eq!(weighted(&mut x,&opts).action,weighted(&mut y,&opts).action);}assert_eq!(weighted(&mut x,&[]).action,Move::Idle);}
 #[test]fn original_attack_cache_and_eligible_choices(){
  use crate::assets::{ClipDb,Library};use bevy::prelude::Handle;
  let mut db:ClipDb=serde_json::from_str(include_str!("../assets/fight/clips.json")).unwrap();crate::equipment::add_clips(&mut db);crate::ragdoll::add_clips(&mut db);crate::magic_casts::add_clips(&mut db);
  let lib=Library{db,pages:vec![],bg:Handle::default(),front:Handle::default()};
  let mut a=Actor::new(0.,1.,Weapon::Fists);let b=Actor::new(100.,-1.,Weapon::Fists);crate::equipment::equip(&mut a,"WEAPON_TITAN_GIANT_SWORD".into(),String::new(),String::new(),String::new());
  let mut state=State::default();state.configure("Titan_Aggressive",17);state.own.refresh(&a,&lib);assert!(!state.own.samples(Move::Punch).is_empty());assert!(state.own.rule(Move::Punch).is_some());
  for tick in 1..=120{let d=choose(&mut state,&a,&b,&[],tick,&lib);assert_eq!(d.special,Special::None);if d.action==Move::Throw{assert!(can_grab(&a,&b));}}
  a.status.stun=1;assert_eq!(choose(&mut state,&a,&b,&[],121,&lib).action,Move::Idle);assert_eq!(state.pending,Special::None);
 }
 #[test]fn throw_gate_symmetric(){let a=Actor::new(0.,1.,Weapon::Fists);let mut b=Actor::new(45.,-1.,Weapon::Fists);assert!(can_grab(&a,&b)&&can_grab(&b,&a));b.status.stun=1;assert!(!can_grab(&b,&a));b.status.stun=0;b.x=100.;assert!(!can_grab(&a,&b));}
}

#[cfg(test)]
mod auto_tactic_tests {
 use super::*;
 use crate::content::Content;
 #[test] fn original_assignments_and_free_fight(){
  let content=Content::load();
  assert_eq!(opponent_tactic(None),"Standard");
  let mut count=0;
  for stage in &content.fights {
   let expected=stage.warriors.first().and_then(|w|w.attrs.get("Tactic"));
   assert_eq!(opponent_tactic(Some(stage)),expected.map(String::as_str).unwrap_or("Standard"),"{}",stage.id);
   if expected.is_some(){count+=1;}
  }
  assert_eq!(count,58);
  let titan=content.fights.iter().find(|s|s.id.contains("C3_BOSS_TITAN_ECLIPSEMODE")).unwrap();
  assert_eq!(opponent_tactic(Some(titan)),"Titan_Aggressive");
 }
 #[test] fn missing_or_invalid_tactic(){
  let content=Content::load();let mut stage=content.fights.iter().find(|s|!s.warriors.is_empty()).unwrap().clone();
  stage.warriors[0].attrs.insert("Tactic".into(),"invalid".into());
  assert_eq!(opponent_tactic(Some(&stage)),"Standard");
  stage.warriors[0].attrs.remove("Tactic");
  assert_eq!(opponent_tactic(Some(&stage)),"Standard");
  stage.warriors.clear();assert_eq!(opponent_tactic(Some(&stage)),"Standard");
 }
}
