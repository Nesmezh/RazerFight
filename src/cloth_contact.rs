//! Source triangle topology, two-sided cloth contacts and edge/edge CCD. Thickness
//! and seam exemptions are port choices, not values recovered from IL2CPP.
use bevy::prelude::*;
use std::collections::{BTreeMap,BTreeSet};
use crate::collision3::{self as c,Bounds};
pub type Weights=Vec<(usize,f32)>;
const THICK:f32=0.8;
#[derive(Clone,Debug)]pub struct Topology{weights:Vec<Weights>,faces:Vec<[usize;3]>,edges:Vec<[usize;2]>,near:Vec<BTreeSet<usize>>,dynamic:Vec<bool>}
impl Topology{
 pub fn new(base:&[Weights],tri:&[[usize;3]],flex:&BTreeMap<usize,Weights>)->Self{
  let mut ids=BTreeMap::new();let mut weights=Vec::new();let mut dynamic=Vec::new();let mut faces=Vec::new();let mut seen=BTreeSet::new();
  for &f in tri{if !f.iter().any(|i|flex.contains_key(i)){continue;}let mut sorted=f;sorted.sort_unstable();if !seen.insert(sorted)||sorted[0]==sorted[1]||sorted[1]==sorted[2]{continue;}
   let v=f.map(|i|*ids.entry(i).or_insert_with(||{let j=weights.len();weights.push(flex.get(&i).unwrap_or(&base[i]).clone());dynamic.push(flex.contains_key(&i));j}));faces.push(v);
  }
  let mut near=vec![BTreeSet::new();weights.len()];let mut edge_set=BTreeSet::new();
  for &[a,b,d] in &faces{for (i,j) in [(a,b),(b,d),(d,a)]{near[i].insert(j);near[j].insert(i);edge_set.insert([i.min(j),i.max(j)]);}}
  // Duplicate vertices bound to the same free source node form a seam, not a collision.
  for i in 0..weights.len(){for j in i+1..weights.len(){if weights[i].iter().any(|&(n,w)|n>=67&&w.abs()>0.05&&weights[j].iter().any(|&(m,v)|m==n&&v.abs()>0.05)){near[i].insert(j);near[j].insert(i);}}}
  let edges=edge_set.into_iter().filter(|e|e.iter().any(|&i|dynamic[i])).collect();
  Self{weights,faces,edges,near,dynamic}
 }
 pub fn add_chain_edges(&mut self,links:&[[usize;2]]){
  let mut edges:BTreeSet<_>=self.edges.iter().copied().collect();
  for &[a,b] in links{let mut get=|i:usize|{let w=vec![(i,1.)];if let Some(j)=self.weights.iter().position(|v|*v==w){j}else{let j=self.weights.len();self.weights.push(w);self.dynamic.push(i>=67);self.near.push(BTreeSet::new());j}};let i=get(a);let j=get(b);if i!=j{edges.insert([i.min(j),i.max(j)]);self.near[i].insert(j);self.near[j].insert(i);}}
  self.edges=edges.into_iter().collect();
 }
 fn adjacent(&self,a:usize,b:usize)->bool{a==b||self.near[a].contains(&b)}
}
#[derive(Clone,Debug)]struct Vertex{w:Weights,slot:usize,id:usize,dynamic:bool}
#[derive(Clone,Copy)]struct Face{v:[usize;3],slot:usize}
#[derive(Clone,Copy)]struct Edge{v:[usize;2],slot:usize}
pub struct Part<'a>{pub topology:&'a Topology,pub p:&'a mut [Vec3],pub previous:&'a mut [Vec3],pub sweep_start:&'a [Vec3],pub inv:&'a [f32]}
fn eval(p:&[Vec3],w:&Weights)->Vec3{w.iter().fold(Vec3::ZERO,|a,&(i,c)|a+p[i]*c)}
// Sweep and prune on the widest axis; no candidate cap that silently drops contacts.
fn candidates(a:&[Bounds],b:&[Bounds])->Vec<(usize,usize)>{
 if a.is_empty()||b.is_empty(){return vec![];}let bounds=a.iter().chain(b).fold((Vec3::splat(f32::INFINITY),Vec3::splat(f32::NEG_INFINITY)),|(lo,hi),x|(lo.min(x.lo),hi.max(x.hi)));let span=bounds.1-bounds.0;let axis=if span.x>=span.y&&span.x>=span.z{0}else if span.y>=span.z{1}else{2};
 // Event order puts starts before ends at a coincident boundary.
 let mut events=Vec::with_capacity((a.len()+b.len())*2);for (side,list) in [(0,a),(1,b)]{for(i,q)in list.iter().enumerate(){events.push((q.lo[axis],false,side,i));events.push((q.hi[axis],true,side,i));}}
 events.sort_unstable_by(|x,y|x.0.total_cmp(&y.0).then(x.1.cmp(&y.1)).then(x.2.cmp(&y.2)).then(x.3.cmp(&y.3)));
 let mut active=[BTreeSet::new(),BTreeSet::new()];let mut out=Vec::new();for (_,end,s,i) in events{if end{active[s].remove(&i);continue;}for &j in &active[1-s]{let (i,j)=if s==0{(i,j)}else{(j,i)};if a[i].overlaps(b[j]){out.push((i,j));}}active[s].insert(i);}out
}
fn project(p:&mut [Vec3],old:&mut [Vec3],inv:&[f32],parts:&[(&Weights,f32)],n:Vec3,r:f32){
 let mut grad=BTreeMap::<usize,f32>::new();for &(w,s) in parts{for &(i,c) in w{*grad.entry(i).or_default()+=s*c;}}
 let den=grad.iter().map(|(&i,&w)|inv[i]*w*w).sum::<f32>();if den<=1e-10{return;}
 let gap=grad.iter().fold(Vec3::ZERO,|a,(&i,&w)|a+p[i]*w).dot(n);let depth=r-gap;if depth<=0.0005{return;}
 // Split positional correction from velocity; remove approaching normal velocity,
 // distributing equal and opposite impulses by the same sparse Jacobian.
 let v=grad.iter().fold(Vec3::ZERO,|a,(&i,&w)|a+(p[i]-old[i])*w).dot(n);let correction=depth/den;let impulse=(-v).max(0.)/den;
 for (&i,&w) in &grad{let k=inv[i]*w;let d=n*(k*correction);p[i]+=d;old[i]+=d-n*(k*impulse);}
}
fn radius(d:f32)->f32{THICK.min(d.max(0.))}
/// Joint pass across body, head and weapon surfaces. CCD follows the complete 120Hz
/// interval, even when both endpoint poses are separated. Two iterations recompute
/// the broad phase after correction. Intentional overlap in source meshes is retained.
pub fn solve(parts:&mut [Part<'_>]){
 let mut p=Vec::new();let mut old=Vec::new();let mut start=Vec::new();let mut inv=Vec::new();let mut vertices=Vec::new();let mut faces=Vec::new();let mut edges=Vec::new();
 for (slot,s) in parts.iter().enumerate(){let off=p.len();let vo=vertices.len();p.extend_from_slice(s.p);old.extend_from_slice(s.previous);start.extend_from_slice(s.sweep_start);inv.extend_from_slice(s.inv);
  vertices.extend(s.topology.weights.iter().enumerate().map(|(id,w)|Vertex{w:w.iter().map(|&(i,c)|(i+off,c)).collect(),slot,id,dynamic:s.topology.dynamic[id]}));faces.extend(s.topology.faces.iter().map(|v|Face{v:v.map(|i|i+vo),slot}));edges.extend(s.topology.edges.iter().map(|v|Edge{v:v.map(|i|i+vo),slot}));
 }
 if vertices.is_empty(){return;}let initial:Vec<_>=vertices.iter().map(|v|eval(&start,&v.w)).collect();let adjacent=|i:usize,j:usize|{let a=&vertices[i];let b=&vertices[j];a.slot==b.slot&&parts[a.slot].topology.adjacent(a.id,b.id)};
 for _ in 0..2{
  let now:Vec<_>=vertices.iter().map(|v|eval(&p,&v.w)).collect();
  let vb:Vec<_>=now.iter().zip(&initial).map(|(&a,&b)|Bounds::swept(&[b],&[a],THICK)).collect();let fb:Vec<_>=faces.iter().map(|f|Bounds::swept(&f.v.map(|i|initial[i]),&f.v.map(|i|now[i]),0.)).collect();
  for (i,j) in candidates(&vb,&fb){let f=faces[j];if !vertices[i].dynamic&&!f.v.iter().any(|&k|vertices[k].dynamic){continue;}if vertices[i].slot==f.slot&&f.v.iter().any(|&k|adjacent(i,k)){continue;}
   let a=initial[i];let b=eval(&p,&vertices[i].w);let t0=f.v.map(|k|initial[k]);let t1=f.v.map(|k|eval(&p,&vertices[k].w));let w0=c::triangle_weights(a,t0);let r=radius(a.distance(c::triangle_point(t0,w0)));if r<0.002{continue;}
   if let Some(h)=c::swept_triangle(a,b,t0,t1,r){let w=h.feature;project(&mut p,&mut old,&inv,&[(&vertices[i].w,1.),(&vertices[f.v[0]].w,-w[0]),(&vertices[f.v[1]].w,-w[1]),(&vertices[f.v[2]].w,-w[2])],h.normal,r);}
  }
  let now:Vec<_>=vertices.iter().map(|v|eval(&p,&v.w)).collect();let eb:Vec<_>=edges.iter().map(|e|Bounds::swept(&e.v.map(|i|initial[i]),&e.v.map(|i|now[i]),THICK)).collect();
  for (i,j) in candidates(&eb,&eb){if i>=j{continue;}let a=edges[i];let b=edges[j];if a.slot==b.slot&&a.v.iter().any(|&i|b.v.iter().any(|&j|adjacent(i,j))){continue;}
   let a0=a.v.map(|i|initial[i]);let b0=b.v.map(|i|initial[i]);let a1=a.v.map(|i|eval(&p,&vertices[i].w));let b1=b.v.map(|i|eval(&p,&vertices[i].w));let(t,u)=c::closest(a0[0],a0[1],b0[0],b0[1]);let r=radius(a0[0].lerp(a0[1],t).distance(b0[0].lerp(b0[1],u)));if r<0.002{continue;}
   if let Some(h)=c::swept_segments(a0,a1,b0,b1,r){let[t,u]=h.feature;project(&mut p,&mut old,&inv,&[(&vertices[a.v[0]].w,1.-t),(&vertices[a.v[1]].w,t),(&vertices[b.v[0]].w,u-1.),(&vertices[b.v[1]].w,-u)],h.normal,r);}
  }
 }
 // Finite guard and arena bounds; contact projections never modify fixed anchors.
 let mut offset=0;for s in parts{let n=s.p.len();for i in 67..n{let k=offset+i;if s.inv[i]>0.&&p[k].is_finite()&&old[k].is_finite()&&p[k].abs().max_element()<10000.{let mut q=p[k];q.x=q.x.clamp(-crate::ragdoll::WALL+0.75,crate::ragdoll::WALL-0.75);q.y=q.y.max(0.75);s.p[i]=q;s.previous[i]=old[k]+q-p[k];}}offset+=n;}
}
#[cfg(test)]mod tests{use super::*;
 #[test]fn projection_conserves_momentum(){let mut p=[Vec3::ZERO,Vec3::Y*0.1];let mut old=[Vec3::ZERO,Vec3::Y];let inv=[1.,0.5];let a=vec![(0,1.)];let b=vec![(1,1.)];let before=(p[0]-old[0])+(p[1]-old[1])*2.;project(&mut p,&mut old,&inv,&[(&b,1.),(&a,-1.)],Vec3::Y,1.);assert!((p[1].y-p[0].y-1.).abs()<1e-5);let after=(p[0]-old[0])+(p[1]-old[1])*2.;assert!(before.distance(after)<1e-5);}
 #[test]fn fast_vertex_cannot_cross_other_layer(){let base=vec![vec![(67,1.)],vec![(68,1.)],vec![(69,1.)]];let f=BTreeMap::from([(0,base[0].clone()),(1,base[1].clone()),(2,base[2].clone())]);let top=Topology::new(&base,&[[0,1,2]],&f);let mut a=vec![Vec3::ZERO;70];a[67]=Vec3::new(-2.,10.,-2.);a[68]=Vec3::new(2.,10.,-2.);a[69]=Vec3::new(0.,10.,2.);let mut b=a.clone();for p in &mut b[67..]{p.y=0.;}let start=a.clone();for p in &mut a[67..]{p.y=-10.;}let mut old=start.clone();let mut old_b=b.clone();let start_b=b.clone();let mut inv=vec![0.;70];inv[67..].fill(1.);let fixed=vec![0.;70];solve(&mut [Part{topology:&top,p:&mut a,previous:&mut old,sweep_start:&start,inv:&inv},Part{topology:&top,p:&mut b,previous:&mut old_b,sweep_start:&start_b,inv:&fixed}]);assert!(a[67..].iter().all(|p|p.y>=0.79));}
}
