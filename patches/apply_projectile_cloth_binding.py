#!/usr/bin/env python3
"""Bind original cloth topology to per-shot state, after the other overlays.

The attachment coordinates are evaluated from the named native pose buffer
when one exists. No rest-pose substitution or guessed cloth solver settings.
"""
from pathlib import Path
import re
import json

root = Path.cwd()
p = root / "src/special.rs"
s = p.read_text(encoding="utf-8")

def once(old, new):
    global s
    if s.count(old) != 1:
        raise RuntimeError("projectile cloth binding anchor mismatch: " + old)
    s = s.replace(old, new, 1)

once("pub(crate) home_named_projectile_entry:Option<HomeNamedProjectileEntry>,",
     "pub(crate) home_named_projectile_entry:Option<HomeNamedProjectileEntry>,projectile_cloth:Option<ProjectileClothBinding>,")
# Both original constructors and any additional struct literal carrying the
# existing native entry field must initialize the new per-shot state.
s, count = re.subn(r"home_named_projectile_entry:\s*None\s*,",
                    "home_named_projectile_entry:None,projectile_cloth:None,", s)
if count < 2:
    raise RuntimeError("missing projectile constructors")
once("next.home_named_projectile_entry=None;", "next.home_named_projectile_entry=None;next.projectile_cloth=None;")
once("s.x+=s.speed;}}if s.magic", "s.x+=s.speed;}}sync_projectile_cloth(s,now);if s.magic")

# Generate the common solver's immutable model directly from the imported XML
# attributes. The local order is an adapter index, never a native frame order.
graphs = json.loads((root / "assets/data/shop_ranged_cloth_graphs.json").read_text())
audits = json.loads((root / "assets/data/shop_ranged_axe_geometry_audit.json").read_text())
def lit(value):
    return json.dumps(value, ensure_ascii=False)
def element(name, attrs):
    return "crate::original_training_models::SourceElement{name:"+lit(name)+",attributes:&["+",".join("("+lit(k)+","+lit(v)+")" for k,v in attrs.items())+"]}"
def elements(rows):
    return "&["+",\n".join(element(n,a) for n,a in rows)+"]"
models=[]
for key,graph in sorted(graphs.items()):
    nodes={**graph["nodes"],**graph["anchors"]}
    order=graph["binding"]["local_order"]
    if len(order)!=len(nodes) or set(order)!=set(nodes):
        raise RuntimeError("cloth model order mismatch")
    edges=[(e["name"],e["attributes"]) for e in graph["edges"]]
    if any(a["End1"]!=a["Node1"] or a["End2"]!=a["Node2"] for _,a in edges):
        raise RuntimeError("cloth edge endpoints disagree")
    model=audits[key]
    models.append("("+lit(key)+",crate::original_training_models::SourceModel{name:"+lit(model["model"])+",sha256:"+lit(model["source_sha256"])+",nodes:"+elements((n,nodes[n]) for n in order)+",edges:"+elements(edges)+",figures:&[]})")
s += "\nstatic PROJECTILE_CLOTH_MODELS:&[(&str,crate::original_training_models::SourceModel)]=&[\n"+",\n".join(models)+"\n];\n"

s += r'''
// The topology belongs to the individual Shot, not to the render clock.
// The XML local indices are deliberately not called native frame indices.
#[derive(Debug,serde::Deserialize)]
struct ProjectileClothGraph{
 binding:ProjectileClothSlots,
}
#[derive(Debug,serde::Deserialize)]
struct ProjectileClothSlots{
 rig_order:Vec<String>,
 local_order:Vec<String>,
 anchor_terms:std::collections::BTreeMap<String,Vec<(usize,f32)>>,
 edge_slots:Vec<[usize;2]>,
 figure_slots:Vec<[usize;3]>,
}
#[derive(Clone,Debug)]
struct ProjectileClothBinding{
 graph:&'static ProjectileClothGraph,
 // Current and previous world XYZ, from the actual named native buffer.
 // None means the producer has not yet supplied a complete native pose.
 anchors:Option<std::collections::BTreeMap<String,([f32;3],[f32;3])>>,
 simulation:Option<ProjectileClothSimulation>,
 solved_tick:Option<u64>,
}
#[derive(Clone,Debug)]
struct ProjectileClothSimulation{
 body:crate::original_training_solver::BodyState,
 nodes:Vec<crate::original_training_solver::NodeRuntime>,
 links:Vec<bool>,
 settings:crate::original_training_solver::SolverRuntime,
}
fn projectile_cloth_model(id:&str)->Option<&'static crate::original_training_models::SourceModel>{
 PROJECTILE_CLOTH_MODELS.iter().find(|(key,_)|*key==id).map(|(_,model)|model)
}
impl ProjectileClothSimulation{
 // Resolve the original cloth figures from the solved local slots, never
 // from the four rigid missile channels. Interpolate only for rendering.
 fn figure_positions(&self,graph:&ProjectileClothGraph,alpha:f32)->Option<Vec<[[f32;3];3]>>{
  if !alpha.is_finite()||!(0.0..=1.0).contains(&alpha)||
   self.body.current.len()!=graph.binding.local_order.len()||
   self.body.previous.len()!=graph.binding.local_order.len(){return None;}
  let mut result=Vec::with_capacity(graph.binding.figure_slots.len());
  for slots in &graph.binding.figure_slots{
   let mut triangle=[[0.;3];3];
   for (vertex,&slot) in triangle.iter_mut().zip(slots){
    let a=self.body.previous.get(slot)?;let b=self.body.current.get(slot)?;
    for k in 0..3{vertex[k]=a[k]+(b[k]-a[k])*alpha;}
    if !vertex.iter().all(|v|v.is_finite()){return None;}
   }
   result.push(triangle);
  }
  Some(result)
 }
 // At installation only, resolve missing initial attenuation through the
 // original common model parser (0x31fe29c -> 0x30349a0, fields +0x80/+0x84).
 // Preserve any effective value already supplied by a native modifier.
 fn initialize_source_attenuation(&mut self,model:&crate::original_training_models::SourceModel)->Option<()>{
  if self.nodes.len()!=model.nodes.len(){return None;}
  for (node,source) in self.nodes.iter_mut().zip(model.nodes.iter()){
   if source.attr("Cloth")==Some("1"){
    if !node.flag_a4||!node.type_zero{return None;}
    if node.attenuation.is_none(){node.attenuation=Some(crate::original_training_bag::source_attenuation(source)?);}
    if !node.attenuation?.is_finite(){return None;}
   }
  }
  Some(())
 }
 // Accept only resolved native state and settings from the producer.
 // Missing attenuation after initialization remains a solver error.
 fn step(&mut self,model:&crate::original_training_models::SourceModel,
  anchors:&std::collections::BTreeMap<String,([f32;3],[f32;3])>
 )->Option<()>{
  if self.nodes.len()!=model.nodes.len()||self.body.current.len()!=model.nodes.len()||
   self.body.previous.len()!=model.nodes.len(){return None;}
  // 0x354ad14..0x354ad84: signed iteration count <=0 skips link passes,
  // but 0x354aae0 calls node integration before constraint solving.
  let mut next=self.body.clone();
  for (i,node) in model.nodes.iter().enumerate(){
   if node.attr("Type")==Some("MacroNode"){
    let (a,b)=*anchors.get(node.name)?;
    if self.nodes[i].integrates(self.settings)||self.nodes[i].active(self.settings){return None;}
    next.current[i]=a;next.previous[i]=b;
   }else if node.attr("Cloth")==Some("1"){
    let n=self.nodes[i];
    if !n.flag_a4||!n.type_zero||n.attenuation.is_none(){return None;}
   }else{return None;}
  }
  next.step(model,&self.nodes,&self.links,self.settings).ok()?;
  self.body=next;Some(())
 }
}
// Shop adapter: same solver as projectiles, but with a separate lifetime.
// The caller must supply verified world fields and runtime flags. No XML
// rest-pose fallback. Do not register the shop alias until birth is resolved.
#[allow(dead_code)]
pub(crate) struct ShopBeastAxesSolver{
 simulation:ProjectileClothSimulation,
 rigid:[([f32;3],[f32;3]);4],
 tick:u64,
}
#[allow(dead_code)]
impl ShopBeastAxesSolver{
 fn anchors(rigid:&[([f32;3],[f32;3]);4])->Option<std::collections::BTreeMap<String,([f32;3],[f32;3])>>{
  let graph=projectile_cloth_graph("RANGED_BEAST_AXES")?;
  if graph.binding.rig_order.len()!=4||!rigid.iter().all(|(a,b)|a.iter().chain(b).all(|v|v.is_finite())){return None;}
  projectile_cloth_anchors(graph,|name|rigid.get(graph.binding.rig_order.iter().position(|n|n==name)?).copied())
 }
 pub(crate) fn new(rigid:[([f32;3],[f32;3]);4],
  mut physical_fields:impl FnMut(&str)->Option<([f32;3],[f32;3])>,
  nodes:Vec<crate::original_training_solver::NodeRuntime>,links:Vec<bool>,
  settings:crate::original_training_solver::SolverRuntime)->Option<Self>{
  let model=projectile_cloth_model("RANGED_BEAST_AXES")?;
  let anchors=Self::anchors(&rigid)?;
  if model.nodes.len()!=10||anchors.len()!=2||nodes.len()!=10||links.len()!=model.edges.len(){return None;}
  let body=crate::original_training_solver::BodyState::from_named_native_fields(model,|name|{
   if let Some(fields)=anchors.get(name){Some(*fields)}else{physical_fields(name)}
  })?;
  let mut simulation=ProjectileClothSimulation{body,nodes,links,settings};
  simulation.initialize_source_attenuation(model)?;
  Some(Self{simulation,rigid,tick:0})
 }
 // Handoff for a model whose native world-space fields are already
 // initialized. Do not recenter a second time after the caller has run
 // the birth path. Require all twelve concrete named nodes together.
 pub(crate) fn new_from_world_model(
  fields:&std::collections::BTreeMap<String,([f32;3],[f32;3])>,
  nodes:Vec<crate::original_training_solver::NodeRuntime>,links:Vec<bool>,
  settings:crate::original_training_solver::SolverRuntime)->Option<Self>{
  let graph=projectile_cloth_graph("RANGED_BEAST_AXES")?;
  let model=projectile_cloth_model("RANGED_BEAST_AXES")?;
  if fields.len()!=12||!fields.values().all(|(a,b)|a.iter().chain(b).all(|v|v.is_finite())){return None;}
  let rigid:Vec<_>=graph.binding.rig_order.iter().map(|name|fields.get(name).copied()).collect::<Option<Vec<_>>>()?;
  for node in model.nodes.iter(){
   if node.attr("Cloth")==Some("1")&&!fields.contains_key(node.name){return None;}
  }
  Self::new(rigid.try_into().ok()?,|name|fields.get(name).copied(),nodes,links,settings)
 }
 // Original XML Shock -> A9, verified by the native metadata literal
 // at 0x40b4e88 and the parser store at 0x31fe504. This is the initial
 // value only; callers still must resolve later runtime overrides.
 pub(crate) fn source_initial_a9(name:&str)->Option<bool>{
  static SOURCE:std::sync::OnceLock<serde_json::Value>=std::sync::OnceLock::new();
  let src=SOURCE.get_or_init(||serde_json::from_str(include_str!("../assets/data/shop_beast_axes_preview_input.json")).expect("verified Beast Axes input"));
  let flags=src.get("native_skip_source")?;
  if flags["a9_attribute"].as_str()!=Some("Shock"){return None;}
  flags["nodes"].get(name)?.get("initial_a9")?.as_bool()
 }
 // Source-bound constructor: keep explicit native birth transforms
 // separate from the verified zero enqueue Velocity and from rendering.
 pub(crate) fn new_from_source(rigid:[([f32;3],[f32;3]);4],
  delta38:[f32;3],delta40:[f32;3],direction:i32,
  nodes:Vec<crate::original_training_solver::NodeRuntime>,links:Vec<bool>,
  settings:crate::original_training_solver::SolverRuntime)->Option<Self>{
  let fields=crate::menu_preview::shop_beast_axes_physical_fields(delta38,delta40,direction)?;
  Self::new(rigid,|name|fields.get(name).copied(),nodes,links,settings)
 }
 // Connect the native full-model recentering pass to the actual cloth
 // constructor. Caller supplies the resolved model coordinates and pivot;
 // no rest-pose defaults or implicit target are permitted here.
 pub(crate) fn new_from_recentered_model(
  raw:&std::collections::BTreeMap<String,([f32;3],[f32;3])>,
  pivot:([f32;3],[f32;3]),target:[f32;3],
  nodes:Vec<crate::original_training_solver::NodeRuntime>,links:Vec<bool>,
  settings:crate::original_training_solver::SolverRuntime)->Option<Self>{
  let fields=crate::menu_preview::beast_axes_recenter_complete_model(raw,pivot,target)?;
  Self::new_from_world_model(&fields,nodes,links,settings)
 }
 // Model-load finalization at 0x31ff138 selects the cached pivot
 // before the later actor recenter. Require the actual native list order
 // and caller-resolved target; never select from sorted map keys.
 pub(crate) fn new_from_native_model_order(
  raw:&std::collections::BTreeMap<String,([f32;3],[f32;3])>,
  native_order:&[String],cached:Option<&str>,target:[f32;3],
  nodes:Vec<crate::original_training_solver::NodeRuntime>,links:Vec<bool>,
  settings:crate::original_training_solver::SolverRuntime)->Option<Self>{
  let src:serde_json::Value=serde_json::from_str(include_str!("../assets/data/shop_beast_axes_preview_input.json")).ok()?;
  let configured=src["native_config_origin"]["pivot_name_origin"]["effective_name"].as_str()?;
  let fields=crate::menu_preview::beast_axes_recenter_from_native_inputs(raw,native_order,configured,cached,target)?;
  Self::new_from_world_model(&fields,nodes,links,settings)
 }
 // The caller schedules one step at 60 Hz. Reject duplicate and skipped
 // ticks, and leave the previous render sample intact on a solver error.
 pub(crate) fn advance(&mut self,tick:u64,rigid:[([f32;3],[f32;3]);4])->Option<()>{
  if self.tick.checked_add(1)?!=tick{return None;}
  let anchors=Self::anchors(&rigid)?;
  let model=projectile_cloth_model("RANGED_BEAST_AXES")?;
  self.simulation.step(model,&anchors)?;
  self.rigid=rigid;self.tick=tick;Some(())
 }
 // Fixed-clock catch-up seam for shop playback. A producer supplies both
 // native fields for each missed physical tick, never a repeated render
 // pose. Reject rewinds; the owner recreates the solver at a new birth.
 pub(crate) fn advance_to_tick(&mut self,target:u64,
  mut rigid_at:impl FnMut(u64)->Option<[([f32;3],[f32;3]);4]>,
  mut after_tick:impl FnMut(&Self)->Option<()>
 )->Option<()>{
  if target<self.tick{return None;}
  while self.tick<target{
   let next=self.tick.checked_add(1)?;
   self.advance(next,rigid_at(next)?)?;
   after_tick(self)?;
  }
  Some(())
 }
 // Pure rendering sample, in native coordinates. Projection is separate.
 pub(crate) fn sample(&self,alpha:f32)->Option<([[f32;3];4],Vec<[f32;3]>)>{
  if !alpha.is_finite()||!(0.0..=1.0).contains(&alpha){return None;}
  let lerp=|a:[f32;3],b:[f32;3]|std::array::from_fn(|k|b[k]+(a[k]-b[k])*alpha);
  let rigid=self.rigid.map(|(a,b)|lerp(a,b));
  let local:Vec<_>=self.simulation.body.current.iter().zip(&self.simulation.body.previous).map(|(a,b)|lerp(*a,*b)).collect();
  if local.len()!=10||!rigid.iter().chain(&local).flatten().all(|v|v.is_finite()){return None;}
  Some((rigid,local))
 }
 // Render without advancing simulation; the parent root must be sampled
 // on the same clock as the supplied interpolation factor.
 pub(crate) fn render_vertices(&self,alpha:f32,parent_root_x:f32)->Option<Vec<[f32;3]>>{
  let (rigid,local)=self.sample(alpha)?;
  crate::menu_preview::beast_axes_render_vertices(&rigid,&local,parent_root_x)
 }
}
// The peaceful shop uses a deterministic authored trajectory. Rebuild the
// eight free nodes in the birth rig basis, then solve once per 60 Hz tick.
// This is a source-geometry preview initialization, not a native runtime
// snapshot: the original factory's effective +0x88 target is not known.
// Cache the immutable trajectory so rendering/reselection never adds steps.
fn build_shop_beast_axes_preview(trial:bool)->Option<Vec<Vec<[f32;2]>>>{
 use crate::original_training_solver::{NodeRuntime,SolverRuntime};
 let src:serde_json::Value=serde_json::from_str(include_str!("../assets/data/shop_beast_axes_preview_input.json")).ok()?;
 let route=if trial{src.get("trial")?}else{&src};
 let track:Vec<[[f32;3];4]>=serde_json::from_value(route["rig_track_xyz"].clone()).ok()?;
 let roots:Vec<f32>=serde_json::from_value(route["parent_root_x"].clone()).ok()?;
 let rest:Vec<[f32;3]>=serde_json::from_value(src["rest_xyz"].clone()).ok()?;
 let mid=usize::try_from(route["mid_frames"].as_u64()?).ok()?;
 let graph=projectile_cloth_graph("RANGED_BEAST_AXES")?;
 let model=projectile_cloth_model("RANGED_BEAST_AXES")?;
 if track.is_empty()||roots.len()!=track.len()||mid!=(if trial{1}else{2})||rest.len()!=14||
    graph.binding.rig_order.len()!=4||graph.binding.local_order.len()!=10{return None;}
 let sub=|a:[f32;3],b:[f32;3]|-> [f32;3]{std::array::from_fn(|k|a[k]-b[k])};
 let dot=|a:[f32;3],b:[f32;3]|->f32{a[0]*b[0]+a[1]*b[1]+a[2]*b[2]};
 let cross=|a:[f32;3],b:[f32;3]|-> [f32;3]{[a[1]*b[2]-a[2]*b[1],a[2]*b[0]-a[0]*b[2],a[0]*b[1]-a[1]*b[0]]};
 let a=sub(rest[1],rest[0]);let b=sub(rest[2],rest[0]);let c=sub(rest[3],rest[0]);
 let det=dot(a,cross(b,c));
 if !det.is_finite()||det==0.{return None;}
 let birth=track[0];
 let axes=[sub(birth[1],birth[0]),sub(birth[2],birth[0]),sub(birth[3],birth[0])];
 let mut fields=std::collections::BTreeMap::new();
 for (name,p) in graph.binding.rig_order.iter().zip(birth){fields.insert(name.clone(),(p,p));}
 for (i,name) in graph.binding.local_order.iter().enumerate(){
  let node=model.nodes.iter().find(|n|n.name==name.as_str())?;
  if node.attr("Cloth")!=Some("1"){continue;}
  // Use the renderer/solver's up-positive XYZ convention, not the
  // negated Y encoding of the native constructor fields.
  let d=sub(rest[4+i],rest[0]);
  let w=[dot(d,cross(b,c))/det,dot(a,cross(d,c))/det,dot(a,cross(b,d))/det];
  let p=std::array::from_fn(|k|birth[0][k]+axes[0][k]*w[0]+axes[1][k]*w[1]+axes[2][k]*w[2]);
  fields.insert(name.clone(),(p,p));
 }
 let nodes:Vec<_>=model.nodes.iter().map(|n|{
  let cloth=n.attr("Cloth")==Some("1");
  let runtime=NodeRuntime{type_zero:cloth,flag_a4:cloth,flag_a5:!cloth,flag_a9:false,
   collisible:false,effective_mass:n.number("Mass")? as f32,attenuation:None};
  if !cloth{return Some(runtime);}
  let mut flags=crate::original_training_solver::OriginalNodeFlags::new_physical();
  flags.set_cloth(cloth);flags.save_source_cloth();flags.set_fixed(n.attr("Fixed")==Some("1"));
  flags.set_a9(ShopBeastAxesSolver::source_initial_a9(n.name)?);
  flags.apply_to(runtime)
 }).collect::<Option<Vec<_>>>()?;
 // Same original global physics constants as the shared cloth solver;
 // no arena contacts for this preview. Live original scene overrides
 // have not been recovered.
 let settings=SolverRuntime::from_original_physics(false,false,1,[0.,0.],None)?;
 let mut solver=ShopBeastAxesSolver::new_from_world_model(&fields,nodes,vec![false;model.edges.len()],settings)?;
 let pose=|tick:usize|->[[f32;3];4]{
  let i=(tick/mid).min(track.len()-1);let j=(i+1).min(track.len()-1);
  let alpha=(tick%mid) as f32/mid as f32;
  std::array::from_fn(|n|std::array::from_fn(|k|track[i][n][k]+(track[j][n][k]-track[i][n][k])*alpha))
 };
 let mut frames=Vec::with_capacity(track.len().checked_mul(mid)?);
 for tick in 0..track.len()*mid{
  if tick>0{
   let a=pose(tick);let b=pose(tick-1);
   solver.advance(tick as u64,std::array::from_fn(|i|(a[i],b[i])))?;
  }
  let (rigid,local)=solver.sample(1.)?;
  let i=(tick/mid).min(roots.len()-1);let j=(i+1).min(roots.len()-1);
  let root=roots[i]+(roots[j]-roots[i])*(tick%mid) as f32/mid as f32;
  let points:Vec<[f32;2]>=rigid.iter().chain(local.iter()).map(|p|[p[0]-root,p[1]]).collect();
  if points.len()!=14||!points.iter().flatten().all(|v|v.is_finite()){return None;}
  frames.push(points);
 }
 Some(frames)
}
pub(crate) fn shop_beast_axes_preview_points(source_frame:f32,trial:bool)->Option<Vec<[f32;2]>>{
 static FRAMES:std::sync::OnceLock<Option<Vec<Vec<[f32;2]>>>>=std::sync::OnceLock::new();
 static TRIAL_FRAMES:std::sync::OnceLock<Option<Vec<Vec<[f32;2]>>>>=std::sync::OnceLock::new();
 if !source_frame.is_finite()||source_frame<0.{return None;}
 let frames=if trial{&TRIAL_FRAMES}else{&FRAMES}.get_or_init(||build_shop_beast_axes_preview(trial)).as_ref()?;
 let t=source_frame*(if trial{1.}else{2.});
 let i=t.floor() as usize;
 let a=frames.get(i)?;let b=frames.get((i+1).min(frames.len()-1))?;
 Some(a.iter().zip(b).map(|(p,q)|std::array::from_fn(|k|p[k]+(q[k]-p[k])*t.fract())).collect())
}
impl Shot{
 // Native dispatcher must supply both seed fields for all local slots,
 // effective masses, flags and the runtime solver settings; initial attenuation
 // uses the common source parser unless an effective value was supplied.
 // Do not seed physical nodes from the XML rest pose in gameplay.
 #[allow(dead_code)]
 fn install_projectile_cloth_simulation(&mut self,
  sample:impl FnMut(&str)->Option<([f32;3],[f32;3])>,
  nodes:Vec<crate::original_training_solver::NodeRuntime>,links:Vec<bool>,
  previous:crate::original_training_solver::SolverRuntime,
  resolved_scene_friction:Option<f32>)->Option<()>{
  // Scene attributes must already be resolved by the original scene loader.
  // None represents an absent attribute, never an unresolved scene.
  let settings=crate::original_training_solver::SolverRuntime::from_original_physics(
   previous.flag_28,previous.model_flag_3c,previous.gravity_multiplier,
   [previous.left,previous.right],resolved_scene_friction)?;
  let model=projectile_cloth_model(&self.ranged_id)?;
  let binding=self.projectile_cloth.as_mut()?;
  if nodes.len()!=model.nodes.len()||links.len()!=model.edges.len(){return None;}
  let body=crate::original_training_solver::BodyState::from_named_native_fields(model,sample)?;
  let mut simulation=ProjectileClothSimulation{body,nodes,links,settings};
  simulation.initialize_source_attenuation(model)?;
  binding.simulation=Some(simulation);binding.solved_tick=None;Some(())
 }
}
fn projectile_cloth_graph(id:&str)->Option<&'static ProjectileClothGraph>{
 static DB:std::sync::OnceLock<std::collections::BTreeMap<String,ProjectileClothGraph>>=std::sync::OnceLock::new();
 DB.get_or_init(||serde_json::from_str(include_str!("../assets/data/shop_ranged_cloth_graphs.json")).expect("original projectile cloth graph")).get(id)
}
fn projectile_cloth_anchors(
 graph:&ProjectileClothGraph, mut sample:impl FnMut(&str)->Option<([f32;3],[f32;3])>,
)->Option<std::collections::BTreeMap<String,([f32;3],[f32;3])>>{
 let mut result=std::collections::BTreeMap::new();
 for (name,terms) in &graph.binding.anchor_terms{
  let mut current=[0.;3];let mut previous=[0.;3];
  for &(slot,w) in terms{
   let (a,b)=sample(graph.binding.rig_order.get(slot)?.as_str())?;
   if !w.is_finite()||!a.iter().chain(&b).all(|v|v.is_finite()){return None;}
   for k in 0..3{current[k]+=a[k]*w;previous[k]+=b[k]*w;}
  }
  if terms.is_empty()||!current.iter().chain(&previous).all(|v|v.is_finite()){return None;}
  result.insert(name.clone(),(current,previous));
 }
 Some(result)
}
fn sync_projectile_cloth(s:&mut Shot,now:u64){
 if s.magic||s.delay!=0{s.projectile_cloth=None;return;}
 let Some(graph)=projectile_cloth_graph(&s.ranged_id)else{s.projectile_cloth=None;return;};
 let anchors=s.home_native_interval.as_ref().and_then(|interval|{
  projectile_cloth_anchors(graph,|name|{
   let mut indices=interval.order.iter().enumerate().filter(|(_,n)|**n==name);
   let (i,_)=indices.next()?;
   if indices.next().is_some(){return None;}
   let node=interval.state().nodes.get(i)?;
   Some((node.current.to_array(),node.previous.to_array()))
  })
 });
 let binding=s.projectile_cloth.get_or_insert_with(||ProjectileClothBinding{graph,anchors:None,simulation:None,solved_tick:None});
 if !std::ptr::eq(binding.graph,graph){
  *binding=ProjectileClothBinding{graph,anchors:None,simulation:None,solved_tick:None};
 }
 binding.anchors=anchors;
 if binding.solved_tick==Some(now){return;}
 if let (Some(model),Some(anchors),Some(simulation))=(projectile_cloth_model(&s.ranged_id),binding.anchors.as_ref(),binding.simulation.as_mut()){
  if simulation.step(model,anchors).is_some(){binding.solved_tick=Some(now);}
 }
}
#[cfg(test)]
mod projectile_cloth_binding_tests{
 use super::*;
 #[test]fn beast_axes_anchors_use_both_native_fields_in_source_order(){
  let graph=projectile_cloth_graph("RANGED_BEAST_AXES").unwrap();
  assert_eq!(graph.binding.local_order.len(),10);
  assert_eq!(graph.binding.edge_slots.len(),99);
  assert_eq!(graph.binding.figure_slots.len(),8);
  let sample=|name:&str|{
   let i=graph.binding.rig_order.iter().position(|n|n==name)? as f32;
   Some(([i,2.*i,3.*i],[10.+i,-i,7.+i]))
  };
  let result=projectile_cloth_anchors(graph,sample).unwrap();
  assert_eq!(result.len(),2);
  for (name,terms) in &graph.binding.anchor_terms{
   let mut expected=([0.;3],[0.;3]);
   for &(i,w) in terms{
    let (a,b)=sample(&graph.binding.rig_order[i]).unwrap();
    for k in 0..3{expected.0[k]+=a[k]*w;expected.1[k]+=b[k]*w;}
   }
   assert_eq!(result[name],expected);
   assert_ne!(expected.0,expected.1);
  }
  assert!(projectile_cloth_anchors(graph,|_|None).is_none());
 }
 #[test]fn common_solver_moves_cloth_and_rejects_missing_attenuation_transactionally(){
  use crate::original_training_solver::{BodyState,NodeRuntime,SolverRuntime};
  let model=projectile_cloth_model("RANGED_BEAST_AXES").unwrap();
  assert_eq!(model.nodes.len(),10);assert_eq!(model.edges.len(),99);
  let body=BodyState::new(model).unwrap();
  // Geometry, multiplier and flags are a test fixture; XML constants are verified.
  let nodes=model.nodes.iter().map(|n|{
   let cloth=n.attr("Cloth")==Some("1");
   assert!(!cloth||n.attr("Attenuation").is_none());
   NodeRuntime{type_zero:cloth,flag_a4:cloth,flag_a5:!cloth,flag_a9:false,
    collisible:false,effective_mass:n.number("Mass").unwrap() as f32,
    attenuation:None}
  }).collect();
  let settings=SolverRuntime::from_original_physics(false,false,1,[0.,0.],None).unwrap();
  assert_eq!(settings.gravity_base,0.4);
  assert_eq!(settings.friction,0.2);
  assert_eq!(settings.iterations,2);
  let mut simulation=ProjectileClothSimulation{body,nodes,links:vec![false;99],settings};
  simulation.initialize_source_attenuation(model).unwrap();
  assert_eq!(simulation.nodes.iter().filter(|n|n.flag_a4&&n.attenuation==Some(0.)).count(),8);
  let first=simulation.nodes.iter().position(|n|n.flag_a4).unwrap();
  simulation.nodes[first].attenuation=Some(0.02); // explicit test modifier
  simulation.initialize_source_attenuation(model).unwrap();
  assert_eq!(simulation.nodes[first].attenuation,Some(0.02));
  let anchors=model.nodes.iter().enumerate().filter(|(_,n)|n.attr("Type")==Some("MacroNode"))
   .map(|(i,n)|{let p=simulation.body.current[i];let q=[p[0]+1.,p[1],p[2]];(n.name.to_string(),(q,p))}).collect();
  // Original signed +0x14 allows zero or negative iteration counts:
  // integrate the physical nodes once, but skip all ordered edge passes.
  let mut zero=simulation.clone();
  zero.settings.iterations=0;
  let mut negative=zero.clone();
  negative.settings.iterations=-1;
  let before_zero=zero.body.clone();
  zero.step(model,&anchors).unwrap();
  negative.step(model,&anchors).unwrap();
  assert_eq!(zero.body,negative.body);
  for (i,n) in model.nodes.iter().enumerate(){
   if n.attr("Cloth")==Some("1"){
    let mut expected=before_zero.current[i];
    expected[1]-=zero.settings.gravity_base;
    assert_eq!(zero.body.current[i],expected);
    assert_eq!(zero.body.previous[i],before_zero.current[i]);
   }else{
    let (a,b)=anchors[n.name];
    assert_eq!(zero.body.current[i],a);
    assert_eq!(zero.body.previous[i],b);
   }
  }
  let before=simulation.body.clone();
  simulation.step(model,&anchors).unwrap();
  assert_ne!(simulation.body.current,before.current);
  for (i,n) in model.nodes.iter().enumerate(){
   if let Some((a,b))=anchors.get(n.name){
    assert_eq!(simulation.body.current[i],*a);assert_eq!(simulation.body.previous[i],*b);
   }
  }
  let saved=simulation.body.clone();
  let i=simulation.nodes.iter().position(|n|n.flag_a4).unwrap();
  simulation.nodes[i].attenuation=None;
  assert!(simulation.step(model,&anchors).is_none());
  assert_eq!(simulation.body,saved);
 }
 // This is a solver regression on the verified cloth-bearing beast-axes
 // graph, NOT a native wind-kunai flight capture. Both A9 alternatives
 // must give identical results on branches where A4/A5 decide activation.
 #[test]fn cloth_graph_sixty_ticks_independent_of_a9_on_resolved_masks(){
  use crate::original_training_solver::{BodyState,NodeRuntime,SolverRuntime,OriginalNodeFlags};
  let model=projectile_cloth_model("RANGED_BEAST_AXES").unwrap();
  let body=BodyState::new(model).unwrap();
  let settings=SolverRuntime::from_original_physics(false,true,1,[0.,0.],None).unwrap();
  let make=|a9:bool|{
   let nodes=model.nodes.iter().map(|n|{
    let cloth=n.attr("Cloth")==Some("1");
    let mut flags=OriginalNodeFlags::new_physical();
    flags.set_kind(if cloth{0}else{1});
    flags.set_cloth(cloth);flags.save_source_cloth();flags.set_fixed(!cloth);
    let raw=NodeRuntime{type_zero:false,flag_a4:false,flag_a5:true,flag_a9:false,
      collisible:false,effective_mass:n.number("Mass").unwrap() as f32,attenuation:None};
    assert!(flags.apply_to(raw).is_none());
    flags.set_a9(a9);flags.apply_to(raw).unwrap()
   }).collect();
   let mut sim=ProjectileClothSimulation{body:body.clone(),nodes,links:vec![false;model.edges.len()],settings};
   sim.initialize_source_attenuation(model).unwrap();
   sim
  };
  let mut off=make(false);let mut on=make(true);
  let mut moving_ticks=0;
  for tick in 1..=60{
   let anchors=model.nodes.iter().enumerate().filter(|(_,n)|n.attr("Type")==Some("MacroNode"))
    .map(|(i,n)|{let p=body.current[i];let a=[p[0]+tick as f32,p[1],p[2]];
     let b=[p[0]+(tick-1) as f32,p[1],p[2]];(n.name.to_string(),(a,b))}).collect();
   let previous=off.body.clone();
   off.step(model,&anchors).unwrap();on.step(model,&anchors).unwrap();
   assert_eq!(off.body,on.body,"A9 changed resolved-mask result at tick {tick}");
   assert!(off.body.current.iter().chain(&off.body.previous).flatten().all(|v|v.is_finite()));
   let mut moved=false;
   for (i,n) in model.nodes.iter().enumerate(){
    if let Some((a,b))=anchors.get(n.name){
     assert_eq!(off.body.current[i],*a);assert_eq!(off.body.previous[i],*b);
    }else{
     assert_eq!(off.body.previous[i],previous.current[i]);
     moved|=off.body.current[i]!=previous.current[i];
    }
   }
   if moved{moving_ticks+=1;}
  }
  assert_eq!(moving_ticks,60);
  // Same original topology, masses and constraints at three render rates.
  // This is a fixed-clock solver/mesh probe with explicit fixture anchors,
  // not a capture of the live shop's unresolved native state producer.
  let graph=projectile_cloth_graph("RANGED_BEAST_AXES").unwrap();
  let reference=off.figure_positions(graph,1.).unwrap();
  assert_eq!(reference.len(),8);
  assert!(off.figure_positions(graph,f32::NAN).is_none());
  for (triangle,slots) in reference.iter().zip(&graph.binding.figure_slots){
   for (point,&slot) in triangle.iter().zip(slots){
    for k in 0..3{assert!((point[k]-off.body.current[slot][k]).abs()<0.001);}
   }
  }
  // Test the full source mesh rather than just the eight cloth triangles.
  // Rigid and local samples here share the existing XML-space fixture;
  // this does not assert native shop birth coordinates or Y conversion.
  let preview:serde_json::Value=serde_json::from_str(include_str!("../assets/data/shop_beast_axes_preview_input.json")).unwrap();
  let rest:Vec<[f32;3]>=serde_json::from_value(preview["rest_xyz"].clone()).unwrap();
  let rigid_rest:[[f32;3];4]=rest[..4].try_into().unwrap();
  assert_eq!(rest.len(),14);
  let mut final_mesh=None;
  for fps in [30usize,60,120]{
   let mut sim=make(false);
   let mut tick=0usize;
   let initial=sim.figure_positions(graph,1.).unwrap();
   for frame in 1..=fps{
    let target=frame*60/fps;
    while tick<target{
     tick+=1;
     let anchors=model.nodes.iter().enumerate().filter(|(_,n)|n.attr("Type")==Some("MacroNode"))
      .map(|(i,n)|{let p=body.current[i];
       (n.name.to_string(),([p[0]+tick as f32,p[1],p[2]],[p[0]+(tick-1) as f32,p[1],p[2]]))}).collect();
     sim.step(model,&anchors).unwrap();
    }
    let before=sim.body.clone();
    let alpha=(frame*60%fps) as f32/fps as f32;
    assert_eq!(sim.figure_positions(graph,alpha).unwrap().len(),8);
    let shift=if tick==0{0.}else{(tick-1) as f32+alpha};
    let rigid=rigid_rest.map(|p|[p[0]+shift,p[1],p[2]]);
    let local:Vec<[f32;3]>=sim.body.previous.iter().zip(&sim.body.current)
     .map(|(a,b)|std::array::from_fn(|k|a[k]+(b[k]-a[k])*alpha)).collect();
    let verts=crate::menu_preview::beast_axes_probe_vertices(&rigid,&local).unwrap();
    assert_eq!(verts.len(),214*3,"full mesh vertex count at {fps} FPS frame {frame}");
    assert!(verts.iter().flatten().all(|v|v.is_finite()));
    assert_eq!(sim.body,before,"render sampling must not advance solver");
   }
   assert_eq!(tick,60);
   assert_eq!(sim.body,off.body,"render FPS changed fixed-tick result");
   assert_eq!(sim.figure_positions(graph,1.).unwrap(),reference);
   assert_ne!(initial,reference);
   let rigid=rigid_rest.map(|p|[p[0]+60.,p[1],p[2]]);
   let verts=crate::menu_preview::beast_axes_probe_vertices(&rigid,&sim.body.current).unwrap();
   assert_eq!(verts.len(),214*3);
   if let Some(expected)=&final_mesh{assert_eq!(&verts,expected,"full mesh changed with render FPS");}
   else{final_mesh=Some(verts);}
  }
 }
 #[test]fn beast_axes_shop_adapter_uses_source_track_and_named_physical_fields(){
  use crate::original_training_solver::{NodeRuntime,SolverRuntime};
  let model=projectile_cloth_model("RANGED_BEAST_AXES").unwrap();
  let src:serde_json::Value=serde_json::from_str(include_str!("../assets/data/shop_beast_axes_preview_input.json")).unwrap();
  let track:Vec<[[f32;3];4]>=serde_json::from_value(src["rig_track_xyz"].clone()).unwrap();
  assert!(track.len()>1);
  let parent_root:Vec<f32>=serde_json::from_value(src["parent_root_x"].clone()).unwrap();
  assert_eq!(parent_root.len(),track.len());
  // Explicit fixture world translations. The source-bound constructor
  // now consumes the verified XML/Velocity path, not a local test closure.
  let offset=[11.,-7.,3.];
  let mid=src["mid_frames"].as_u64().unwrap() as usize;
  assert_eq!(mid,2,"original shop source clock");
  // Exercise the existing preview interpolation convention: source rows
  // are 30 Hz, solver ticks 60 Hz. Do not advance an entire row each tick.
  let pose=|tick:usize|->[[f32;3];4]{
   let i=(tick/mid).min(track.len()-1);
   let j=(i+1).min(track.len()-1);
   let alpha=(tick%mid) as f32/mid as f32;
   std::array::from_fn(|n|std::array::from_fn(|k|track[i][n][k]+(track[j][n][k]-track[i][n][k])*alpha))
  };
  assert_eq!(pose(0),track[0]);assert_eq!(pose(mid),track[1]);
  let rigid=|tick:usize|{
   let a=pose(tick);let b=pose(tick.saturating_sub(1));
   std::array::from_fn(|i|(a[i],b[i]))
  };
  // Audit 13: model reset calls restore_a4 on general nodes, while
  // entry preparation clears A4 on kind-zero nodes. Exercise the
  // shared lifecycle on the eight physical nodes, with fixture A9.
  let nodes:Vec<_>=model.nodes.iter().map(|n|{
   let cloth=n.attr("Cloth")==Some("1");
   let runtime=NodeRuntime{type_zero:cloth,flag_a4:cloth,flag_a5:!cloth,flag_a9:false,
    collisible:false,effective_mass:n.number("Mass").unwrap() as f32,attenuation:None};
   if !cloth{return runtime;}
   let mut flags=crate::original_training_solver::OriginalNodeFlags::new_physical();
   flags.set_cloth(cloth);flags.save_source_cloth();
   flags.set_fixed(n.attr("Fixed")==Some("1"));
   flags.clear_a4();assert!(!flags.a4);
   flags.restore_a4();assert!(flags.a4);
   assert!(flags.apply_to(runtime).is_none());
   let source_a9=ShopBeastAxesSolver::source_initial_a9(n.name).expect("native Shock source");
   assert_eq!(source_a9,n.attr("Shock")==Some("1"));
   assert!(!source_a9,"original Beast Axes initial Shock");
   flags.set_a9(source_a9);
   flags.apply_to(runtime).unwrap()
  }).collect();
  assert_eq!(nodes.iter().filter(|n|n.flag_a4&&n.type_zero).count(),8);
  let settings=SolverRuntime::from_original_physics(false,true,1,[0.,0.],None).unwrap();
  let links=vec![false;model.edges.len()];
  assert!(ShopBeastAxesSolver::new(rigid(0),|_|None,nodes.clone(),links.clone(),settings).is_none());
  // Explicit fixture, not a recovered shop-world target. Test the
  // full recenter -> actual solver -> complete mesh path.
  let mut raw=crate::menu_preview::shop_beast_axes_physical_fields([0.;3],[0.;3],1).unwrap();
  let graph=projectile_cloth_graph("RANGED_BEAST_AXES").unwrap();
  for (name,fields) in graph.binding.rig_order.iter().zip(rigid(0)){raw.insert(name.clone(),fields);}
  let pivot=rigid(0)[0];let target=[pivot.0[0]+offset[0],pivot.0[1]+offset[1],pivot.0[2]+offset[2]];
  let mut recentered=ShopBeastAxesSolver::new_from_recentered_model(&raw,pivot,target,nodes.clone(),links.clone(),settings).unwrap();
  // Native recenter performs separate f32 subtraction then addition
  // (0x2fa5f90 -> 0x2fa6c98). Cancellation need not reproduce the
  // target bit-for-bit when the selected pivot differs from the target.
  // Compare exact results of the native operation order, not an
  // algebraically simplified target and not an arbitrary epsilon.
  let expected_pivot=|p:([f32;3],[f32;3])|{
   let shift=|v:[f32;3]|std::array::from_fn(|k|v[k]+(target[k]-v[k]));
   (shift(p.0),shift(p.1))
  };
  assert_eq!(recentered.rigid[0],expected_pivot(pivot));
  assert_eq!(recentered.render_vertices(1.,parent_root[0]).unwrap().len(),214*3);
  assert!(ShopBeastAxesSolver::new_from_recentered_model(&raw,pivot,[f32::NAN,0.,0.],nodes.clone(),links.clone(),settings).is_none());
  let order:Vec<String>=serde_json::from_value(src["native_model_composition"]["xml_append_order"].clone()).unwrap();
  let selected=ShopBeastAxesSolver::new_from_native_model_order(&raw,&order,None,target,nodes.clone(),links.clone(),settings).unwrap();
  assert_eq!(selected.rigid,recentered.rigid);
  assert_eq!(selected.simulation.body,recentered.simulation.body);
  // A store-side producer can hand off the already centered fields.
  // This is a fixture exercising the handoff contract, not live APK data.
  let world=crate::menu_preview::beast_axes_recenter_complete_model(&raw,pivot,target).unwrap();
  let direct=ShopBeastAxesSolver::new_from_world_model(&world,nodes.clone(),links.clone(),settings).unwrap();
  assert_eq!(direct.rigid,selected.rigid);
  assert_eq!(direct.simulation.body,selected.simulation.body);
  assert_eq!(direct.render_vertices(1.,parent_root[0]),selected.render_vertices(1.,parent_root[0]));
  let mut incomplete=world.clone();
  incomplete.remove("BEAST_AXES-Node8");
  assert!(ShopBeastAxesSolver::new_from_world_model(&incomplete,nodes.clone(),links.clone(),settings).is_none());
  incomplete.insert("wrong-name".to_string(),([0.;3],[0.;3]));
  assert!(ShopBeastAxesSolver::new_from_world_model(&incomplete,nodes.clone(),links.clone(),settings).is_none());
  let mut invalid=world.clone();
  invalid.get_mut("BEAST_AXES-Node8").unwrap().1[2]=f32::NAN;
  assert!(ShopBeastAxesSolver::new_from_world_model(&invalid,nodes.clone(),links.clone(),settings).is_none());
  let retained=ShopBeastAxesSolver::new_from_native_model_order(&raw,&order,Some("Ranged-Node2_1"),target,nodes.clone(),links.clone(),settings).unwrap();
  assert_eq!(retained.rigid[1],expected_pivot(rigid(0)[1]));
  assert!(ShopBeastAxesSolver::new_from_native_model_order(&raw,&order[..11],None,target,nodes.clone(),links.clone(),settings).is_none());
  recentered.advance(1,recentered.rigid).unwrap();
  assert_eq!(recentered.render_vertices(1.,parent_root[0]).unwrap().len(),214*3);
  let mut reference=None;
  let mut tick_mesh_reference:Vec<Vec<[f32;3]>>=Vec::new();
  let root_at=|tick:usize|{
   let i=(tick/mid).min(parent_root.len()-1);let j=(i+1).min(parent_root.len()-1);
   parent_root[i]+(parent_root[j]-parent_root[i])*(tick%mid) as f32/mid as f32
  };
  for fps in [30usize,60,120]{
   // Use the complete model recenter constructor on every schedule.
   // Native target and cached-order inputs remain explicit fixtures.
   let mut sim=ShopBeastAxesSolver::new_from_world_model(&world,nodes.clone(),links.clone(),settings).unwrap();
   let initial_rigid=sim.rigid;
   let translated_rigid=|tick:usize|{
    let r=rigid(tick);let base=rigid(0);
    std::array::from_fn(|i| (
     std::array::from_fn(|k|r[i].0[k]+(initial_rigid[i].0[k]-base[i].0[k])),
     std::array::from_fn(|k|r[i].1[k]+(initial_rigid[i].1[k]-base[i].1[k]))
    ))
   };
   assert_eq!(sim.render_vertices(1.,root_at(0)).unwrap().len(),214*3);
   let initial=sim.simulation.body.clone();
   assert!(sim.advance(2,rigid(2)).is_none());
   assert!(sim.sample(f32::NAN).is_none());
   let mut tick=0usize;
   for frame in 1..=fps{
    let target=frame*60/fps;
    sim.advance_to_tick(target as u64,|t|Some(translated_rigid(t as usize)),|state|{
     let t=state.tick as usize;
     let vertices=state.render_vertices(1.,root_at(t))?;
     assert_eq!(vertices.len(),214*3);
     if fps==30{tick_mesh_reference.push(vertices);}
     else{assert_eq!(vertices,tick_mesh_reference[t-1],"mesh differs at physical tick {t}, {fps} FPS");}
     Some(())
    }).unwrap();
    tick=target;
    let before=sim.simulation.body.clone();
    let alpha=(frame*60%fps) as f32/fps as f32;
    let p=root_at(tick.saturating_sub(1));let q=root_at(tick);
    let verts=sim.render_vertices(alpha,p+(q-p)*alpha).unwrap();
    assert!(sim.render_vertices(alpha,f32::NAN).is_none());
    assert_eq!(verts.len(),214*3);
    assert!(verts.iter().flatten().all(|v|v.is_finite()));
    assert_eq!(sim.simulation.body,before);
    assert!(sim.advance(tick as u64,rigid(tick)).is_none());
   }
   assert_eq!(tick,60);
   assert_eq!(tick_mesh_reference.len(),60);
   assert!(sim.advance_to_tick(59,|_|panic!("rewind requested pose"),|_|panic!("rewind advanced solver")).is_none());
   assert!(sim.advance_to_tick(60,|_|panic!("same tick requested pose"),|_|panic!("same tick advanced solver")).is_some());
   assert_ne!(sim.simulation.body,initial);
   let root=parent_root[(60/mid).min(parent_root.len()-1)];
   let verts=sim.render_vertices(1.,root).unwrap();
   if let Some(expected)=&reference{assert_eq!(&verts,expected);}else{reference=Some(verts);}
  }
 }
 #[test]fn real_shot_owns_source_graph_without_inventing_native_pose(){
  let mut actor=crate::core::Actor::new(0.,1.,crate::inventory::Weapon::Fists);
  actor.ranged_id="RANGED_BEAST_AXES".into();
  let mut s=shot(0,&actor,0.,false,None);
  assert!(s.projectile_cloth.is_none());
  s.delay=0;
  sync_projectile_cloth(&mut s,1);
  let binding=s.projectile_cloth.as_ref().unwrap();
  assert_eq!(binding.graph.binding.edge_slots.len(),99);
  assert!(binding.anchors.is_none());
  // Exercise the real Shot install seam with an explicit test-only named
  // producer; the gameplay producer must still supply resolved runtime data.
  use crate::original_training_solver::{NodeRuntime,SolverRuntime};
  let model=projectile_cloth_model("RANGED_BEAST_AXES").unwrap();
  let nodes:Vec<_>=model.nodes.iter().map(|n|{
   let cloth=n.attr("Cloth")==Some("1");
   NodeRuntime{type_zero:cloth,flag_a4:cloth,flag_a5:!cloth,flag_a9:false,
    collisible:false,effective_mass:n.number("Mass").unwrap() as f32,attenuation:None}
  }).collect();
  let settings=SolverRuntime::from_original_physics(false,false,1,[0.,0.],None).unwrap();
  let sample=|name:&str|{
   let i=model.nodes.iter().position(|n|n.name==name)? as f32;
   Some(([i,10.,0.],[i-1.,10.,0.]))
  };
  assert!(s.install_projectile_cloth_simulation(|_|None,nodes.clone(),vec![false;99],settings,None).is_none());
  assert!(s.projectile_cloth.as_ref().unwrap().simulation.is_none());
  s.install_projectile_cloth_simulation(sample,nodes,vec![false;99],settings,None).unwrap();
  let simulation=s.projectile_cloth.as_ref().unwrap().simulation.as_ref().unwrap();
  assert_eq!(simulation.body.current[0],[0.,10.,0.]);
  assert_eq!(simulation.body.previous[0],[-1.,10.,0.]);
  s.magic=true;
  sync_projectile_cloth(&mut s,1);
  assert!(s.projectile_cloth.is_none());
 }
}
'''
p.write_text(s, encoding="utf-8")
print("RF_PROJECTILE_CLOTH_BINDING shared solver adapter installed; initial attenuation from common XML parser; native pose seeds, flags, multiplier and resolved scene friction required")
