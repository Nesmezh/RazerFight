//! Source-authored Effect/StopEffect/StopFollowEffect scheduling. The 60 Hz
//! gameplay clock selects events; their visuals age on the fixed 120 Hz clock.
//! Child players use original local rig tracks projected onto the existing shot center.
use bevy::prelude::*;
use serde::Deserialize;
use std::{collections::BTreeMap,sync::OnceLock};
use crate::{assets::Library,core::Actor,animation::Move,transition::Pose,vfx::MagicVisualProfile};
const MAX_ACTIVE:usize=64;
#[derive(Debug,Deserialize)]struct MotionPath{start:u32,step:u32,values:Vec<[f32;2]>}
impl MotionPath{fn sample(&self,age:f32)->Vec2{let Some(last)=self.values.len().checked_sub(1)else{return Vec2::ZERO;};let f=((age-self.start as f32).max(0.)/self.step.max(1) as f32).min(last as f32);let a=f.floor() as usize;let b=(a+1).min(last);Vec2::from_array(self.values[a]).lerp(Vec2::from_array(self.values[b]),f.fract())}}

#[derive(Debug,Deserialize)]pub(crate) struct Command{
 pub(crate) name:String,kind:String,event:String,frame:Option<u32>,
 #[serde(default)]item_subtype:Option<String>,pub(crate) profile:Option<MagicVisualProfile>,#[serde(default)]ttl:u64,
 #[serde(default)]anchor:usize,#[serde(default)]part:String,#[serde(default)]player:String,#[serde(default)]shift:[f32;2],
 #[serde(default)]scope:String,#[serde(default)]origin_mode:String,#[serde(default)]motion:Option<MotionPath>,
 #[serde(default)]follow:bool,#[serde(default)]pub(crate) background:bool,#[serde(default)]pub(crate) rotation:f32,
}
const fn default_frame_step()->u32{2}
const LOCAL_COUNT:usize=7;
#[derive(Debug,Deserialize)]pub(crate) struct Timeline{pub(crate) first:u32,#[serde(default)]pub(crate) duration:u32,#[serde(default="default_frame_step")]frame_step:u32,#[serde(default)]terminal:bool,#[serde(default)]points:Vec<[Option<[f32;3]>;LOCAL_COUNT]>,commands:Vec<Command>}
impl Timeline{fn frame(&self,age:u32)->u32{self.first.saturating_add(age.min(self.duration.saturating_sub(1)).checked_div(self.frame_step.max(1)).unwrap_or(0))}fn frame_at(&self,age:u32)->u32{if self.duration==0{self.first.saturating_add(age/self.frame_step.max(1))}else{self.frame(age)}}}
#[derive(Debug,Deserialize)]struct Child{repeat_from:usize,#[serde(default)]spawn_delay:Option<u32>,stages:Vec<Timeline>}
#[derive(Deserialize)]struct Db{actor:BTreeMap<String,Timeline>,child:BTreeMap<String,Child>}
fn db()->&'static Db{static DB:OnceLock<Db>=OnceLock::new();DB.get_or_init(||serde_json::from_str(include_str!("../assets/data/magic_controller_preview32.json")).expect("source magic effect controller"))}
fn extended()->&'static Db{static DB:OnceLock<Db>=OnceLock::new();DB.get_or_init(||serde_json::from_str(include_str!("../assets/data/magic_graphs_preview34.json")).expect("extended source magic graphs"))}
fn latest()->&'static Db{static DB:OnceLock<Db>=OnceLock::new();DB.get_or_init(||serde_json::from_str(include_str!("../assets/data/magic_graphs_preview35.json")).expect("source magic nested graphs"))}
pub(crate) fn actor(sub:&str)->Option<&'static Timeline>{extended().actor.get(sub).or_else(||db().actor.get(sub))}
fn graph(sub:&str)->Option<&'static Child>{latest().child.get(sub).or_else(||extended().child.get(sub)).or_else(||db().child.get(sub))}
pub(crate) fn extended_graph(sub:&str)->bool{latest().child.contains_key(sub)||extended().child.contains_key(sub)}
pub(crate) fn child_age(sub:&str,age:u32,initial_delay:u32,delay:u32)->Option<u32>{let c=graph(sub)?;if let Some(spawn)=c.spawn_delay{initial_delay.saturating_sub(delay).saturating_add(age).checked_sub(spawn)}else if delay==0{Some(age)}else{None}}
pub(crate) fn finite_duration(sub:&str)->Option<u32>{let c=latest().child.get(sub).or_else(||extended().child.get(sub))?;if c.repeat_from<c.stages.len(){return None;}Some(c.stages.iter().map(|t|t.duration).sum())}
pub(crate) fn child(sub:&str,age:u32)->Option<(&'static Timeline,u32)>{
 let c=graph(sub)?;let total:u32=c.stages.iter().map(|t|t.duration).sum();let prefix:u32=c.stages.iter().take(c.repeat_from).map(|t|t.duration).sum();
 let mut local=if age>=total{if c.repeat_from<c.stages.len(){prefix+(age-prefix)%(total-prefix).max(1)}else{let t=c.stages.last()?;return Some((t,t.duration));}}else{age};
 for t in &c.stages{if local<t.duration{return Some((t,local));}local=local.saturating_sub(t.duration);}
 None
}

#[derive(Deserialize)]struct NodeTrack{points:Vec<[Option<[f32;3]>;4]>}
fn local_nodes(sub:&str,age:u32,fraction:f32)->[Option<Vec3>;LOCAL_COUNT]{
 static NODES:OnceLock<BTreeMap<String,Vec<NodeTrack>>>=OnceLock::new();
 let db=NODES.get_or_init(||serde_json::from_str(include_str!("../assets/data/magic_nodes_preview33.json")).expect("source magic node tracks"));
 let Some((t,local_age))=child(sub,age)else{return [None;LOCAL_COUNT];};
 if !t.points.is_empty(){let frame=(local_age as f32+fraction.clamp(0.,1.))/t.frame_step.max(1) as f32;let last=t.points.len()-1;let a=(frame.floor() as usize).min(last);let b=(a+1).min(last);return std::array::from_fn(|i|match(t.points[a][i],t.points[b][i]){(Some(x),Some(y))=>Some(Vec3::from_array(x).lerp(Vec3::from_array(y),frame.fract())),_=>None});}
 let Some(c)=self::db().child.get(sub)else{return [None;LOCAL_COUNT];};
 let Some(index)=c.stages.iter().position(|p|std::ptr::eq(p,t))else{return [None;LOCAL_COUNT];};
 let Some(track)=db.get(sub).and_then(|v|v.get(index))else{return [None;LOCAL_COUNT];};
 let frame=(local_age as f32+fraction.clamp(0.,1.))*0.5;
 let Some(last)=track.points.len().checked_sub(1)else{return [None;LOCAL_COUNT];};
 let a=(frame.floor() as usize).min(last);let b=(a+1).min(last);
 std::array::from_fn(|i|match (track.points[a].get(i).copied().flatten(),track.points[b].get(i).copied().flatten()){(Some(x),Some(y))=>Some(Vec3::from_array(x).lerp(Vec3::from_array(y),frame.fract())),_=>None})
}
/// Two actor poses for exact source node indices, or a child projection adapter.
#[derive(Clone,Copy)]pub(crate) struct Context{me:Pose,enemy:Pose,origin:Option<Vec2>,graph_age:f32,has_enemy:bool,has_parent:bool,local:[Option<Vec3>;LOCAL_COUNT],previous_local:[Option<Vec3>;LOCAL_COUNT],pub(crate) facing:f32,pub(crate) size:f32}
impl Context{
 pub(crate) fn actors(me:&Actor,enemy:&Actor,lib:&Library,alpha:Option<f32>)->Self{
  let pose=|a:&Actor|if let Some(t)=alpha{crate::physics::presented(a,lib,t)}else{crate::physics::current_world(a,lib)};
  Self{me:pose(me),enemy:pose(enemy),origin:None,graph_age:0.,has_enemy:true,has_parent:false,local:[None;LOCAL_COUNT],previous_local:[None;LOCAL_COUNT],facing:me.facing,size:150.}
 }
 pub(crate) fn projectile(point:Vec2,facing:f32,size:f32)->Self{Self{me:[Vec3::ZERO;67],enemy:[Vec3::ZERO;67],origin:Some(point),graph_age:0.,has_enemy:false,has_parent:false,local:[None;LOCAL_COUNT],previous_local:[None;LOCAL_COUNT],facing,size}}
 pub(crate) fn preview_actor(frame:&crate::assets::Frame)->Self{
  let me=std::array::from_fn(|i|frame.points.get(i).map(|p|Vec3::new(p[0],p[1],0.)).unwrap_or(Vec3::ZERO));
  Self{me,enemy:[Vec3::ZERO;67],origin:None,graph_age:0.,has_enemy:false,has_parent:false,local:[None;LOCAL_COUNT],previous_local:[None;LOCAL_COUNT],facing:1.,size:150.}
 }
 pub(crate) fn projectile_at(sub:&str,age:u32,fraction:f32,point:Vec2,facing:f32,size:f32)->Self{
  let mut ctx=Self::projectile(point,facing,size);ctx.graph_age=age as f32+fraction.clamp(0.,1.);ctx.local=local_nodes(sub,age,fraction);ctx.previous_local=if age>0{local_nodes(sub,age-1,1.)}else{ctx.local};ctx
 }
 pub(crate) fn with_actors(mut self,me:&Actor,enemy:&Actor,lib:&Library,alpha:Option<f32>)->Self{let a=Self::actors(me,enemy,lib,alpha);self.me=a.me;self.enemy=a.enemy;self.has_parent=true;self.has_enemy=true;self}
 fn position_at(&self,c:&Command,anchor_x:Option<f32>)->Vec2{if let Some(path)=&c.motion{let offset=path.sample(self.graph_age);let x=anchor_x.unwrap_or_else(||match c.origin_mode.as_str(){"parent_birth_x"=>self.me[18].x,"enemy_x"|"enemy_birth_x"=>self.enemy[18].x,_=>self.origin.unwrap_or(Vec2::ZERO).x});return Vec2::new(x+(offset.x+c.shift[0])*self.facing,offset.y+c.shift[1]);}let base=if c.player=="Enemy"{self.enemy[c.anchor.min(66)].truncate()}else if c.player=="Parent"{self.me[c.anchor.min(66)].truncate()}else if let Some(origin)=self.origin{
  let k=match c.part.as_str(){"Magic-Node2_1"=>Some(0),"Magic-Node3_1"=>Some(1),"Fireball-MacroNode2"=>Some(2),"MassBomb-MacroNode1"=>Some(3),"FirePillar-MacroNode1"=>Some(4),"MAGIC_ASTEROID-Node2"=>Some(5),"MAGIC_ASTEROID-Node4"=>Some(6),_=>None};
  let p=k.and_then(|i|self.local[i]).unwrap_or(Vec3::ZERO);origin+Vec2::new(p.x*self.facing,p.y)
 }else if c.player=="Enemy"{self.enemy[c.anchor.min(66)].truncate()}else{self.me[c.anchor.min(66)].truncate()};base+Vec2::new(c.shift[0]*self.facing,c.shift[1])}
 fn position(&self,c:&Command)->Vec2{self.position_at(c,None)}

}
#[derive(Clone,Debug)]pub(crate) struct Instance{pub(crate) command:&'static Command,pub(crate) born:u64,at:Vec2,pub(crate) facing:f32,pub(crate) size:f32,follow:bool,anchor_x:Option<f32>}
impl Instance{
 pub(crate) fn position(&self,ctx:Option<&Context>)->Vec2{if self.follow{ctx.map(|c|c.position_at(self.command,self.anchor_x)).unwrap_or(self.at)}else{self.at}}
 pub(crate) fn alive(&self,now:u64)->bool{self.command.profile.as_ref().is_some_and(|p|p.looped||now.saturating_sub(self.born)<self.command.ttl)}
 fn looped(&self)->bool{self.command.profile.as_ref().is_some_and(|p|p.looped)}
}
#[derive(Clone,Copy,Debug)]struct Track{timeline:&'static Timeline,age:u32,duration:u32}
#[derive(Clone,Debug,Default)]pub(crate) struct Runtime{shop_subtype:Option<&'static str>,track:Option<Track>,birth_x:Option<f32>,birth_enemy_x:Option<f32>,pub(crate) instances:Vec<Instance>}
impl Runtime{
 pub(crate) fn controlled(&self)->bool{self.track.is_some()}
 pub(crate) fn prune(&mut self,now:u64){self.instances.retain(|i|i.alive(now));}
 fn apply(&mut self,c:&'static Command,now:u64,ctx:&Context)->bool{
  if c.item_subtype.as_deref().is_some_and(|required|Some(required)!=self.shop_subtype){return false;}
  match c.kind.as_str(){
   "StopEffect"=>{self.instances.retain(|i|!(i.command.name==c.name||(!c.scope.is_empty()&&c.name.is_empty()&&i.command.scope==c.scope)));false},
   "StopFollowEffect"=>{for i in &mut self.instances{if (i.command.name==c.name||(!c.scope.is_empty()&&c.name.is_empty()&&i.command.scope==c.scope))&&i.follow{i.at=ctx.position_at(i.command,i.anchor_x);i.follow=false;}}false},
   "Effect"=>{let Some(_)=c.profile.as_ref()else{return false;};if c.player=="Enemy"&&!ctx.has_enemy{return false;}if c.player=="Parent"&&!ctx.has_parent{return false;}let anchor_x=match c.origin_mode.as_str(){"parent_birth_x"=>self.birth_x,"enemy_birth_x"=>self.birth_enemy_x,"enemy_x" if ctx.has_enemy=>Some(ctx.enemy[18].x),"shot_x"=>ctx.origin.map(|p|p.x),_=>None};let at=ctx.position_at(c,anchor_x);if !at.is_finite(){return false;}
    self.instances.retain(|i|i.command.name!=c.name);if self.instances.len()>=MAX_ACTIVE{self.instances.remove(0);}
    self.instances.push(Instance{command:c,born:now,at,facing:ctx.facing,size:ctx.size,follow:c.follow,anchor_x});true},
   _=>false,
  }
 }
 fn dispatch(&mut self,t:&'static Timeline,event:&str,now:u64,ctx:&Context)->bool{let mut created=false;for c in &t.commands{if c.event==event{created|=self.apply(c,now,ctx);}}created}
 // Combined Frame+AnimationEnd: reconstructed OR with natural-end fallback,
 // never run twice if the authored frame was already reached.
 fn end(&mut self,t:Track,now:u64,ctx:&Context){if t.timeline.terminal&&t.age>=t.duration{return;}let frame=t.timeline.frame_at(t.age);for c in &t.timeline.commands{if c.event=="AnimationEnd"&&c.frame.is_none_or(|f|f>frame){self.apply(c,now,ctx);}}}
 fn freeze(&mut self,ctx:&Context){for i in &mut self.instances{if i.follow{i.at=ctx.position_at(i.command,i.anchor_x);i.follow=false;}}self.instances.retain(|i|!i.looped());}
 pub(crate) fn event(&mut self,event:&str,now:u64,ctx:&Context)->bool{if let Some(t)=self.track{if t.timeline.terminal&&t.age>=t.duration{return false;}self.dispatch(t.timeline,event,now,ctx)}else{false}}
 /// Trigger each authored frame exactly once per animation instance. A new stage
 /// (or a wrap of its local age) closes the old animation before starting the next.
 /// Interruption does not masquerade as AnimationEnd. Child loops survive stages
 /// until the source StopEffect or child destruction; caster loops are scoped.
 pub(crate) fn sync(&mut self,next:Option<&'static Timeline>,age:u32,duration:u32,now:u64,ctx:&Context,child:bool){
  self.prune(now);
  if child&&self.birth_x.is_none()&&ctx.has_parent{self.birth_x=Some(ctx.me[18].x);}
  if child&&self.birth_enemy_x.is_none()&&ctx.has_enemy{self.birth_enemy_x=Some(ctx.enemy[18].x);}
  for i in &mut self.instances{if i.follow{i.at=ctx.position_at(i.command,i.anchor_x);}}
  let same=self.track.is_some_and(|t|next.is_some_and(|n|std::ptr::eq(t.timeline,n))&&age>=t.age);
  let old=if same{self.track}else{None};
  if !same{if let Some(t)=self.track.take(){let natural=t.age.saturating_add(2)>=t.duration;if natural{let mut end_ctx=*ctx;if child{end_ctx.local=ctx.previous_local;}self.end(t,now,&end_ctx);}if !child{self.instances.retain(|i|!i.looped());}}
   if let Some(t)=next{self.dispatch(t,"AnimationStart",now,ctx);}
  }
  if let Some(t)=next{let frame=t.frame_at(age);let prev=old.map(|o|t.frame_at(o.age));
   for c in &t.commands{if (c.event=="Frame"||c.event=="AnimationEnd")&&c.frame.is_some_and(|f|f>=t.first&&f<=frame&&prev.is_none_or(|p|f>p)){self.apply(c,now,ctx);}}
   if t.terminal&&age>=duration&&old.is_none_or(|o|o.age<duration){let end_age=duration.saturating_sub(1);self.end(Track{timeline:t,age:end_age,duration},now,ctx);self.freeze(ctx);}
   self.track=Some(Track{timeline:t,age,duration:duration.max(1)});
  }
 }
 /// Preserve only detached, non-looping effects after a child is destroyed.
 pub(crate) fn release(&mut self,now:u64,out:&mut Vec<Instance>){self.prune(now);self.track=None;self.birth_x=None;self.birth_enemy_x=None;out.extend(self.instances.drain(..).filter(|i|!i.follow&&!i.looped()));}
}
/// Source shop-specific child graph. No gameplay actor, target or damage.
#[derive(Deserialize)]struct ShopGraph{spawn_delay:u32,pose_offset:u32,trial_ticks:u32,weapon_subtype:String,timeline:Timeline}
#[derive(Deserialize)]struct ShopDb{shop:BTreeMap<String,ShopGraph>}
fn shop_graph(sub:&str)->Option<(&'static str,&'static ShopGraph)>{
 static SHOP:OnceLock<ShopDb>=OnceLock::new();let d=SHOP.get_or_init(||serde_json::from_str(include_str!("../assets/data/magic_shop_preview36_fix.json")).expect("source shop child graphs"));d.shop.get_key_value(sub).map(|(k,v)|(k.as_str(),v))
}
pub(crate) fn shop_duration(sub:&str)->Option<f32>{shop_graph(sub).map(|(_,g)|g.trial_ticks as f32/60.)}
pub(crate) fn shop_pose_offset(sub:&str)->f32{shop_graph(sub).map(|(_,g)|g.pose_offset as f32/60.).unwrap_or(0.)}
#[derive(Default)]pub(crate) struct ShopPreview{pub(crate) runtime:Runtime,selected:Option<&'static str>,birth:Option<Vec2>,last:Option<u32>}
impl ShopPreview{
 pub(crate) fn supported(sub:&str)->bool{shop_graph(sub).is_some()}
 fn context(g:&ShopGraph,age:f32,birth:Vec2)->Context{
  let mut ctx=Context::projectile(birth,1.,100.);let points=&g.timeline.points;let last=points.len().saturating_sub(1);let a=age.floor().max(0.) as usize;let a=a.min(last);let b=(a+1).min(last);ctx.local=std::array::from_fn(|i|match(points.get(a).and_then(|p|p[i]),points.get(b).and_then(|p|p[i])){(Some(x),Some(y))=>Some(Vec3::from_array(x).lerp(Vec3::from_array(y),age.fract())),_=>None});ctx
 }
 /// Dispatch skipped 60 Hz ticks at their authored time and interpolate only
 /// presentation. The copy of the selected magic is isolated from other trials.
 #[cfg(test)]
 pub(crate) fn sync(&mut self,sub:&str,elapsed:f32,frame:&crate::assets::Frame)->Option<Context>{self.sync_sampled(sub,elapsed,|_|frame.clone())}
 pub(crate) fn sync_sampled(&mut self,sub:&str,elapsed:f32,mut sample:impl FnMut(f32)->crate::assets::Frame)->Option<Context>{
  let (key,g)=shop_graph(sub)?;if self.selected!=Some(key){*self=Self::default();self.selected=Some(key);self.runtime.shop_subtype=Some(g.weapon_subtype.as_str());}
  let clock=elapsed.max(0.)*60.;let global=clock.floor() as u32;let age=global.checked_sub(g.spawn_delay)?;
  let birth=*self.birth.get_or_insert_with(||{let f=sample((g.spawn_delay+g.pose_offset) as f32/60.);Vec2::new(f.points.get(9).map(|p|p[0]).unwrap_or(0.),0.)});let end=age.min(g.timeline.duration);let first=self.last.map(|a|a.saturating_add(1)).unwrap_or(0);
  let context=|local:f32,f:&crate::assets::Frame|{let mut ctx=Self::context(g,local,birth);ctx.me=Context::preview_actor(f).me;ctx.has_parent=true;ctx};
  for tick in first..=end{let f=sample((g.spawn_delay+g.pose_offset+tick) as f32/60.);let ctx=context(tick as f32,&f);self.runtime.sync(Some(&g.timeline),tick,g.timeline.duration,u64::from(g.spawn_delay+tick)*2,&ctx,true);}
  self.last=Some(end);self.runtime.prune(u64::from(global)*2);let f=sample(elapsed+g.pose_offset as f32/60.);Some(context((age as f32+clock.fract()).min(g.timeline.duration as f32),&f))
 }
}
pub(crate) fn actor_track(a:&Actor,lib:&Library)->(Option<&'static Timeline>,u32,u32){
 if a.anim.action!=Move::Cast||a.hp<=0.||a.motion.ragdoll.is_some(){return (None,0,1);}
 let sub=if a.status.extra.cast_subtype.is_empty(){crate::enchant::magic(crate::enchant::cast_magic_id(a)).map(|m|m.subtype.as_str()).unwrap_or("")}else{a.status.extra.cast_subtype.as_str()};
 let Some(t)=actor(sub)else{return (None,0,1);};let duration=lib.db.clips.get(a.clip()).map(|c|c.frames.len().saturating_mul(2) as u32).unwrap_or(1);
 (Some(t),a.anim.tick,duration)
}
#[cfg(test)]mod tests{use super::*;
 #[test]fn frame_and_stop_are_once_and_per_instance(){let t=actor("Cards").or_else(||db().actor.values().find(|t|t.commands.iter().any(|c|c.kind=="StopEffect"&&c.event=="Frame"))).unwrap();let ctx=Context::projectile(Vec2::ZERO,1.,100.);let mut r=Runtime::default();for age in 0..100{r.sync(Some(t),age,120,age as u64,&ctx,false);let n=r.instances.len();r.sync(Some(t),age,120,age as u64,&ctx,false);assert_eq!(n,r.instances.len());}r.sync(None,0,1,100,&ctx,false);assert!(!r.controlled());assert!(r.instances.iter().all(|i|!i.looped()));}
 #[test]fn source_local_node_tracks(){let a=local_nodes("MagicWave",0,0.);assert_eq!(a[0],Some(Vec3::ZERO));assert!(a[1].unwrap().x>49.);let p=Context::projectile_at("FireBall",0,0.,Vec2::new(10.,20.),1.,100.);let q=Context::projectile_at("FireBall",0,0.,Vec2::new(10.,20.),-1.,100.);let (t,_)=child("FireBall",0).unwrap();let c=t.commands.iter().find(|c|c.kind=="Effect").unwrap();assert!((p.position(c).x+q.position(c).x-20.).abs()<0.001);assert!((p.position(c).y-q.position(c).y).abs()<0.001);}
 #[test]fn source_stage_and_combo_separation(){let (a,age)=child("FireBall",0).unwrap();assert_eq!(age,0);assert_eq!(a.first,2);let (b,age)=child("FireBall",a.duration).unwrap();assert_eq!(age,0);assert!(!std::ptr::eq(a,b));assert!(actor("ComboSphere3").is_none());assert!(actor("Sphere3").is_some());}
 #[test]fn child_strike_detaches_one_shots(){let (t,_)=child("EnergyBall",0).unwrap();let ctx=Context::projectile(Vec2::new(12.,34.),1.,100.);let mut r=Runtime::default();r.sync(Some(t),0,t.duration,0,&ctx,true);assert!(r.event("Strike",5,&ctx));let mut detached=vec![];r.release(5,&mut detached);assert!(detached.len()>=2);assert!(detached.iter().all(|i|!i.follow&&!i.looped()));}
 #[test]fn extended_terminal_and_birth(){let sub="RootStun";let g=graph(sub).unwrap();assert_eq!(g.stages.len(),3);let duration=finite_duration(sub).unwrap();let (last,age)=child(sub,duration+100).unwrap();assert!(last.terminal);assert_eq!(age,last.duration);let delay=g.spawn_delay.unwrap();assert_eq!(child_age(sub,delay,0,0),Some(0));if delay>0{assert_eq!(child_age(sub,delay-1,0,0),None);}}
 #[test]fn extended_parent_enemy_anchors(){let mut ctx=Context::projectile(Vec2::new(20.,40.),-1.,100.);ctx.has_parent=true;ctx.has_enemy=true;ctx.me.fill(Vec3::new(100.,50.,0.));ctx.enemy.fill(Vec3::new(-100.,70.,0.));let a=graph("MagicFireAura").unwrap().stages.iter().flat_map(|t|t.commands.iter()).find(|c|c.player=="Parent").unwrap();let e=graph("MassBombSeedOfCreation").unwrap().stages.iter().flat_map(|t|t.commands.iter()).find(|c|c.player=="Enemy").unwrap();assert_eq!(ctx.position(a),Vec2::new(100.-a.shift[0],50.+a.shift[1]));assert_eq!(ctx.position(e),Vec2::new(-100.-e.shift[0],70.+e.shift[1]));}

 #[test]fn nested_visual_graphs_are_finite_and_scoped(){for sub in ["BossLightningChain","FearRay","MagicVolcano","Mushroom"]{let duration=finite_duration(sub).unwrap();let mut r=Runtime::default();for age in 0..=duration{let (t,local)=child(sub,age).unwrap();let mut ctx=Context::projectile_at(sub,age,0.,Vec2::new(40.,24.),1.,100.);ctx.has_parent=true;ctx.has_enemy=true;ctx.me[18]=Vec3::new(30.,100.,0.);ctx.enemy[18]=Vec3::new(70.,100.,0.);r.sync(Some(t),local,t.duration,age as u64*2,&ctx,true);let n=r.instances.len();r.sync(Some(t),local,t.duration,age as u64*2,&ctx,true);assert_eq!(n,r.instances.len());assert!(r.instances.iter().all(|i|i.position(Some(&ctx)).is_finite()));}assert!(r.instances.iter().all(|i|!i.looped()));}}

 #[test]fn shop_source_graph_and_item_guard(){
  let (key,g)=shop_graph("FireBall").unwrap();assert_eq!(key,"FireBall");let command=g.timeline.commands.iter().find(|c|c.item_subtype.as_deref()==Some(key)).unwrap();let ctx=ShopPreview::context(g,0.,Vec2::ZERO);let mut r=Runtime::default();r.shop_subtype=Some("IceBall");assert!(!r.apply(command,0,&ctx));r.shop_subtype=Some(key);assert!(r.apply(command,0,&ctx));assert!(shop_graph("ComboSphere3").is_none());
 }
 #[test]fn shop_source_graph_isolated_and_finite(){let frame=crate::assets::Frame{page:0,rect:[0.;4],offset:[0.;2],size:[0.;2],points:vec![[0.,0.];67]};let mut a=ShopPreview::default();let mut b=ShopPreview::default();let (_,g)=shop_graph("MassBomb").unwrap();for tick in 0..=g.trial_ticks{a.sync("MassBomb",tick as f32/60.,&frame);b.sync("MassBomb",tick as f32/60.,&frame);assert_eq!(a.runtime.instances.len(),b.runtime.instances.len());}assert!(a.runtime.instances.iter().all(|i|!i.looped()));assert!(shop_graph("IceBall").is_some());}

 #[test]fn shop_implicit_birth_and_fixed_child(){for sub in ["MagicAsteroid","MagicDeathRay","MagicCyberDragonRay","LagoonBall","EnergyBall","PinkBall","FuturistChestRayMagic"]{assert!(ShopPreview::supported(sub));}let (_,g)=shop_graph("FuturistChestRayMagic").unwrap();assert_eq!(g.weapon_subtype,"FearRay");let frame=crate::assets::Frame{page:0,rect:[0.;4],offset:[0.;2],size:[0.;2],points:vec![[100.,200.];67]};let mut preview=ShopPreview::default();let ctx=preview.sync("FuturistChestRayMagic",(g.spawn_delay as f32+0.01)/60.,&frame).unwrap();assert!(ctx.has_parent);assert_eq!(preview.runtime.shop_subtype,Some("FearRay"));assert!(preview.runtime.instances.iter().any(|i|i.command.player=="Parent"));}

}
