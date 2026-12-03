//! Symmetric 120 Hz damage contact. Authored active windows and damage are kept;
//! the rendered weapon surface supplements named edges (including missing aliases).
use bevy::prelude::*;
use std::collections::BTreeMap;
use crate::{animation::Move,assets::Library,core::Actor,physics,combat_ccd::{self as ccd,Segment,Contact}};
#[derive(Clone,Copy,Debug)]pub struct Hit{pub damage:f32,pub rule:Option<&'static physics::Attack>,pub head:bool,pub critical:bool,pub legs:bool,pub blocked:bool,pub interval:usize,pub weapon:bool,pub impulse:[f32;3],pub reaction:&'static str,pub point:Vec2,pub time:f32,pub direction:f32}
#[derive(Clone,Copy)]pub struct Window{index:usize,lo:f32,hi:f32,attack:&'static physics::Attack,weapon:bool}
/// Authoring frames run at 30 Hz (the original gameplay tick is 60 Hz).
/// Clip the CCD interval itself, not just its end, to the authored inclusive frame range.
pub fn frame_span(a:&Actor,first:bool)->(f32,f32){let (start,end)=a.anim.span(first);let limit=a.anim.source_clock().map(|c|c.end_tick() as f32*0.5-0.0001).unwrap_or(f32::INFINITY);((start*0.5).min(limit),(end*0.5).min(limit))}
pub fn frame_at(a:&Actor,first:bool)->f32{frame_span(a,first).1}
pub fn frame_at_contact(a:&Actor,first:bool,t:f32)->f32{let (lo,hi)=frame_span(a,first);lo+(hi-lo)*t.clamp(0.,1.)}
fn active_slice(start:f32,end:f32,lo:f32,hi:f32)->Option<(f32,f32)>{
 if end<lo||start>=hi{return None;}if end<=start{return (start>=lo&&start<hi).then_some((0.,1.));}
 let span=end-start;let a=((lo-start)/span).clamp(0.,1.);let b=((hi-start)/span).clamp(0.,1.);
 // hi is exclusive; tiny subtraction also prevents a boundary-only phantom hit.
 let b=if end>=hi{(b-1e-6).max(0.)}else{b};(a<=b).then_some((a,b))
}
pub fn windows(a:&Actor,first:bool)->Vec<Window>{
 if a.hp<=0.||(!a.anim.action.attack()&&!crate::boss::flight(a)&&!crate::boss191::kibo_start(a)&&!crate::boss191::is_child_attack(a)&&!crate::boss_geometry::active(a))||a.motion.ragdoll.is_some()||physics::recovering(a){return vec![];}
 let (start,end)=frame_span(a,first);
 physics::attacks(a).iter().enumerate().take(64).filter_map(|(index,attack)|{
  if a.anim.hit_mask&(1u64<<index)!=0||attack.damage<=0.{return None;}
  let (lo,hi)=active_slice(start,end,attack.start as f32,(attack.end+1) as f32)?;
  let weapon=a.weapon.armed()&&attack.edges.iter().any(|n|physics::weapon_edge_name(n));
  Some(Window{index,lo,hi,attack,weapon})
 }).collect()
}
fn segment(c:physics::Capsule)->Segment{Segment{a:c.a,b:c.b,radius:c.radius}}
#[derive(Clone,Copy)]pub struct Target{pub shape:Segment,pub head:bool,pub legs:bool}
pub struct Snapshot{pub x:f32,pub targets:Vec<Target>,edges:BTreeMap<&'static str,(Segment,bool)>,surface:Vec<[Vec2;3]>}
impl Snapshot{pub(crate) fn trail_tip(&self,hand:Vec2)->Option<Vec2>{self.surface.iter().flatten().copied().filter(|v|v.is_finite()).max_by(|a,b|a.distance_squared(hand).total_cmp(&b.distance_squared(hand)))}}
pub fn snapshot(a:&Actor,lib:&Library,windows:&[Window])->Snapshot{
 let f=physics::pose(a,lib);let targets=physics::hurt_body_regions(a,&f).into_iter().map(|(c,legs)|Target{shape:segment(c),head:c.head,legs}).collect();let mut edges=BTreeMap::new();
 for w in windows{let attack: &'static physics::Attack=w.attack;for name in &attack.edges{if !edges.contains_key(name.as_str()){if let Some((c,weapon))=physics::attack_edge(a,&f,name){edges.insert(name.as_str(),(segment(c),weapon));}}}}
 let surface=if windows.iter().any(|w|w.weapon){crate::equipment::weapon_surface(a,lib)}else{vec![]};Snapshot{x:a.x,targets,edges,surface}
}
#[derive(Clone,Copy)]struct Candidate{contact:Contact,head:bool,legs:bool,weapon:bool,authored:bool}
fn pick(best:&mut Option<Candidate>,c:Candidate){if best.is_none_or(|b|c.contact.t<b.contact.t-1e-5||((c.contact.t-b.contact.t).abs()<=1e-5&&c.authored&&!b.authored)){*best=Some(c);}}
/// Sweep only the active portion; a zero-time opening boundary is tested as a pose,
/// not as a sweep through the inactive wind-up.
fn contact(w:&Window,a0:&Snapshot,a1:&Snapshot,b0:&Snapshot,b1:&Snapshot)->Option<Candidate>{
 let mut best=None;
 let targets:Vec<_>=b0.targets.iter().zip(&b1.targets).map(|(p,q)|(p.shape.at(q.shape,w.lo),p.shape.at(q.shape,w.hi),q.head,q.legs)).collect();
 // Authored edges first. Their source classification wins an exact tie.
 for &(q,r,head,legs) in &targets{for name in &w.attack.edges{let Some(&(e,weapon))=a1.edges.get(name.as_str())else{continue};let old=a0.edges.get(name.as_str()).map(|x|x.0).unwrap_or(e);
  if let Some(h)=ccd::sweep(old.at(e,w.lo),old.at(e,w.hi),q,r){pick(&mut best,Candidate{contact:h,head,legs,weapon,authored:true});}}
  if best.is_some_and(|b|b.contact.t==0.){break;}
 }
 // A broad-phase over whole swept weapon bounds discards distant fighters.
 // Precompute each triangle's active endpoints once, rather than per target.
 if w.weapon&&!best.is_some_and(|b|b.contact.t==0.)&&!a1.surface.is_empty(){
  let same=a0.surface.len()==a1.surface.len();
  let all_old=if same{&a0.surface}else{&a1.surface};
  let (min,max)=all_old.iter().chain(&a1.surface).flatten().copied().fold((Vec2::splat(f32::INFINITY),Vec2::splat(f32::NEG_INFINITY)),|(lo,hi),p|(lo.min(p),hi.max(p)));
  let targets:Vec<_>=targets.into_iter().filter(|(q,r,_,_)|{let radius=Vec2::splat(q.radius.max(r.radius)+0.02);let lo=q.a.min(q.b).min(r.a).min(r.b)-radius;let hi=q.a.max(q.b).max(r.a).max(r.b)+radius;min.cmple(hi).all()&&lo.cmple(max).all()}).collect();
  if !targets.is_empty(){'surfaces:for (i,&tri) in a1.surface.iter().enumerate(){let old=all_old[i];let t0=std::array::from_fn(|j|old[j].lerp(tri[j],w.lo));let t1=std::array::from_fn(|j|old[j].lerp(tri[j],w.hi));
   for &(q,r,head,legs) in &targets{if let Some(h)=ccd::surface(t0,t1,q,r){pick(&mut best,Candidate{contact:h,head,legs,weapon:true,authored:false});if best.is_some_and(|b|b.contact.t==0.){break 'surfaces;}}}
  }}
 }
 best.map(|mut c|{c.contact.t=w.lo+(w.hi-w.lo)*c.contact.t;c})
}
/// Pre-separation and corrected trajectories are both considered, so push-out
/// cannot erase a legitimate contact. Only the earliest one per interval counts.
pub fn detect(a:&Actor,b:&Actor,windows:&[Window],a0:&Snapshot,ap:&Snapshot,a1:&Snapshot,b0:&Snapshot,bp:&Snapshot,b1:&Snapshot,first:bool)->Vec<Hit>{
 if b.hp<=0.||a.hp<=0.||(physics::protected(b)&&!crate::boss::wasp(a)&&!(crate::boss::flight(a)&&!crate::boss::flight(b))){return vec![];}
 let mut hits=vec![];
 for w in windows{let mut best=contact(w,a0,ap,b0,bp);if let Some(c)=contact(w,a0,a1,b0,b1){pick(&mut best,c);}let Some(c)=best else{continue};let time=c.contact.t;
  let source_x=a0.x+(a1.x-a0.x)*time;let target_x=b0.x+(b1.x-b0.x)*time;let blocked=!w.attack.ignores_block&&!crate::boss::flight(a)&&!crate::boss191::unblockable(a)&&physics::guard_at(b,source_x,target_x,frame_at_contact(b,first,time));let damage=w.attack.damage;
  hits.push(Hit{damage,rule:Some(w.attack),head:match w.attack.body_part.as_str(){"Body"=>false,"Head"=>true,_=>c.head},critical:false,legs:c.legs,blocked,interval:w.index,weapon:c.weapon,impulse:w.attack.impulse,reaction:&w.attack.reaction,point:c.contact.point,time,direction:a.facing});
 }
 hits.sort_by(|a,b|a.time.total_cmp(&b.time).then(a.interval.cmp(&b.interval)));hits
}
/// Mark the interval before applying any reaction (including absorption/blocked hits).
pub fn register(a:&mut Actor,hit:&Hit){a.anim.hit_mask|=1u64<<hit.interval;a.anim.connected=true;}
pub fn apply(victim:&mut Actor,attacker:&mut Actor,hit:Hit,seed:&mut u64,lib:&Library){
 let source=if hit.weapon{crate::enchant::Source::Weapon}else{crate::enchant::Source::Unarmed};
 let actual=crate::damage::resolve_contact(attacker,victim,hit.damage,source,hit.blocked,hit.head,hit.legs,hit.rule,true,seed);
 if actual<=0.{return;}
 let hit=Hit{critical:attacker.damage_state.last_critical,blocked:attacker.damage_state.last_blocked,..hit};
 crate::boss::reveal(victim,hit.blocked,(hit.head||hit.critical)&&!hit.blocked);
 if physics::physical_hit(victim,lib,hit.direction,hit.impulse,Some(hit.point),hit.reaction,hit.blocked){return;}
 physics::impulse(victim,hit.direction,hit.impulse,hit.blocked);
 if victim.anim.action==Move::Thrown{return;}
 if victim.hp<=0.{victim.react(Move::Fall,physics::reaction(hit.reaction,false,true));}
 else if hit.reaction!="NoReaction"{
  let fall=if hit.critical&&!hit.blocked&&!crate::boss::no_fall(victim){physics::reaction(hit.reaction,false,true)}else{None};
  let reaction=fall.or_else(||physics::reaction(hit.reaction,hit.blocked,false));
  if !hit.blocked||reaction.is_some(){victim.react(if fall.is_some(){Move::Fall}else{Move::Hit},reaction);}
 }
}
#[cfg(test)]mod tests{
 use super::*;
 #[test]fn boundaries(){assert_eq!(active_slice(8.75,9.,9.,10.),Some((1.,1.)));assert!(active_slice(10.,10.25,9.,10.).is_none());assert!(active_slice(8.5,8.75,9.,10.).is_none());assert!(active_slice(9.75,10.,9.,10.).unwrap().1<1.);}
 #[test]fn mask_once_per_interval(){let mut f=crate::core::Fight::default();let a=&mut f.actors[0];a.anim.set(Move::Punch);a.anim.tick=18;let w=windows(a,false);assert!(!w.is_empty());let h=Hit{damage:8.,rule:None,head:false,critical:false,legs:false,blocked:false,interval:w[0].index,weapon:true,impulse:[0.;3],reaction:"",point:Vec2::ZERO,time:0.,direction:1.};register(a,&h);assert!(windows(a,false).iter().all(|w|w.index!=h.interval));}
}

#[cfg(test)]mod source_tests{
 use super::*;use crate::{core::Fight,assets::ClipDb,inventory::Weapon};
 fn library()->Library{let mut db:ClipDb=serde_json::from_str(include_str!("../assets/fight/clips.json")).unwrap();crate::equipment::add_clips(&mut db);crate::ragdoll::add_clips(&mut db);Library{db,pages:vec![],bg:Handle::default(),front:Handle::default()}}
 #[test]fn source_surfaces_at_close_range_both_directions(){let lib=library();for(id,action,frame,dist)in[("WEAPON_TITAN_GIANT_SWORD",Move::Punch,11,45.),("WEAPON_TWO_HANDED_SWORD",Move::Punch,15,45.),("WEAPON_NONNA",Move::Punch,11,60.),("WEAPON_ADMIRAL_SABERS",Move::Super,8,45.),("WEAPON_CHINESE_SWORDS",Move::Super,10,45.)]{for sign in [1.,-1.]{let mut f=Fight::default();let [a,b]=&mut f.actors;a.x=0.;a.facing=sign;a.weapon=Weapon::Other;a.weapon_id=id.into();a.anim.set(action);a.anim.tick=frame*2;b.x=dist*sign;b.facing=-sign;b.weapon=Weapon::Fists;let w=windows(a,false);let p=snapshot(a,&lib,&w);let q=snapshot(b,&lib,&[]);let hits=detect(a,b,&w,&p,&p,&p,&q,&q,&q,false);assert!(!hits.is_empty(),"{id} {sign}");assert!(hits.iter().all(|h|h.damage>0.));for h in &hits{register(a,h);}assert!(windows(a,false).iter().all(|w|!hits.iter().any(|h|h.interval==w.index)));}}}
 #[test]fn mutual_knockout_commits_both_confirmed_contacts(){let mut f=Fight::default();let [a,b]=&mut f.actors;a.hp=5.;b.hp=5.;let mut seed=0x1234;use crate::enchant::{confirmed_hit,Source};assert_eq!(confirmed_hit(a,b,10.,Source::Weapon,false,false,&mut seed),5.);assert_eq!(confirmed_hit(b,a,10.,Source::Weapon,false,false,&mut seed),5.);assert_eq!((a.hp,b.hp),(0.,0.));}
}
