use bevy::prelude::*;
use serde::Deserialize;
use std::collections::BTreeMap;
#[derive(Clone,Deserialize,Debug)]
pub struct Frame { pub page:usize, pub rect:[f32;4], pub offset:[f32;2], pub size:[f32;2], pub points:Vec<[f32;2]> }
#[derive(Deserialize,Debug)]
pub struct Clip {pub fps:f32,pub frames:Vec<Frame>}
#[derive(Deserialize,Debug)]
pub struct ClipDb {pub pages:usize,pub clips:BTreeMap<String,Clip>}
#[derive(Resource)]
pub struct Library {pub db:ClipDb,pub pages:Vec<Handle<Image>>,pub bg:Handle<Image>,pub front:Handle<Image>}
impl Library {
    pub fn frame(&self, name:&str, frame:usize)->&Frame {let c=&self.db.clips[name]; &c.frames[frame.min(c.frames.len()-1)]}
    pub fn sample(&self,name:&str,tick:u32)->Frame {self.sample_at(name,tick as f32)}
    /// Tick is measured in the original 60 Hz clock, even on a 120 Hz simulation.
    pub fn sample_at(&self,name:&str,tick:f32)->Frame {let k=tick.max(0.)*self.db.clips[name].fps/60.;let i=k.floor() as usize;let w=k-i as f32;let a=self.frame(name,i);let mut f=a.clone();if w>0.{let b=self.frame(name,i+1);for (p,q) in f.points.iter_mut().zip(&b.points){p[0]+=(q[0]-p[0])*w;p[1]+=(q[1]-p[1])*w;}}f}
    pub fn len(&self,name:&str)->usize {self.db.clips[name].frames.len()}
}
pub fn load(mut commands:Commands,server:Res<AssetServer>) {
    let mut db:ClipDb=serde_json::from_str(include_str!("../assets/fight/clips.json")).expect("invalid imported clip database");
    assert!(db.clips.values().all(|c|!c.frames.is_empty() && c.frames.iter().all(|f|f.page<db.pages&&f.points.len()>=67)));
    crate::equipment::add_clips(&mut db);
    crate::ragdoll::add_clips(&mut db);
    crate::magic_casts::add_clips(&mut db);
    #[derive(Deserialize)]struct Reactions{clips:BTreeMap<String,Vec<Vec<[f32;2]>>>}
    let r:Reactions=serde_json::from_str(include_str!("../assets/equipment/reactions.json")).expect("original hit reactions");
    for (name,frames) in r.clips{let frames=frames.into_iter().map(|points|Frame{page:0,rect:[0.;4],offset:[0.;2],size:[0.;2],points}).collect();db.clips.insert(name,Clip{fps:30.,frames});}
    let pages=Vec::new(); // Dynamic original-geometry renderer no longer uploads baked atlases.
    commands.insert_resource(Library {db,pages,bg:server.load("fight/dojo_bg.png"),front:server.load("fight/dojo_front.png")});
    commands.spawn((Camera2d, Msaa::Off, bevy::ui::IsDefaultUiCamera, crate::motion_blur::GlobalMotionBlur::default()));
    commands.spawn((Sprite{image:server.load("fight/dojo_bg.png"),custom_size:Some(Vec2::new(1024.,512.)),..default()},Transform::from_xyz(0.,0.,-3.),crate::rendering::Backdrop(0.1)));
    commands.spawn((Sprite{image:server.load("fight/dojo_front.png"),custom_size:Some(Vec2::new(1536.,512.)),..default()},Transform::from_xyz(0.,0.,-2.),crate::rendering::Backdrop(0.7)));
}
