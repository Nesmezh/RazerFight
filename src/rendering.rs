use bevy::{prelude::*,asset::RenderAssetUsages,render::{render_resource::PrimitiveTopology,view::NoFrustumCulling}};
use crate::{assets::Library,core::Fight,equipment,cinematic::Rig};
#[derive(Component)]pub struct FighterSprite(pub usize);
#[derive(Component)]pub struct AssistantSprite(pub usize);
#[derive(Component)]pub struct BossGeometrySprite(pub usize);
#[derive(Component)]pub struct MineSprite(pub usize);
#[derive(Component)]pub struct StaticProp(pub usize);
#[derive(Component)]pub struct Backdrop(pub f32);
#[derive(Component)]pub struct ShadowCaster(usize);
#[derive(Component)]pub struct DroppedWeapon(usize,Vec<[f32;3]>);
#[derive(Component,Default)]pub struct RenderKey{gear:String,points:Vec<[f32;2]>,depth:Vec<f32>,staged:bool}
pub(crate) fn mesh(v:Vec<[f32;3]>)->Mesh{let n=v.len();Mesh::new(PrimitiveTopology::TriangleList,RenderAssetUsages::default()).with_inserted_attribute(Mesh::ATTRIBUTE_POSITION,v).with_inserted_attribute(Mesh::ATTRIBUTE_UV_0,vec![[0.,0.];n]).with_inserted_attribute(Mesh::ATTRIBUTE_NORMAL,vec![[0.,0.,1.];n])}
/// Keep the legacy flat projection for staged or unverified depth tracks.
fn actor_surface(a:&crate::core::Actor,pose:&crate::transition::Pose,frame:&crate::assets::Frame,x:f32,alpha:f32,staged:bool)->crate::surface_normals::Surface{
 let mut surface=crate::surface_normals::Surface::default();
 let depth=pose.iter().take(19).any(|p|(p.z-pose[18].z).abs()>0.001);
 for (g,flex) in [(equipment::body_visible(a).then(||equipment::body_model(a)),a.motion.flex.body.as_ref()),(equipment::head_visible(a).then(||equipment::head_model(a)),a.motion.flex.head.as_ref()),(equipment::weapon_model(a),a.motion.flex.weapon.as_ref())]{
  let Some(g)=g else{continue};
  if !staged&&depth{g.append_surface(pose,&mut surface,flex,x,a.facing,alpha);}else{g.append_flex(frame,&mut surface.positions,flex.filter(|_|!staged),x,a.facing,alpha);}
 }
 if staged||!depth{surface.normals=vec![[0.,0.,1.];surface.positions.len()];}
 surface.compress_depth();surface
}
fn update_surface(meshes:&mut Assets<Mesh>,h:&Mesh2d,surface:crate::surface_normals::Surface){
 if let Some(m)=meshes.get_mut(&h.0){let v=surface.positions;let n=surface.normals;
  if m.count_vertices()==v.len(){m.insert_attribute(Mesh::ATTRIBUTE_POSITION,v);}else{*m=mesh(v);}
  m.insert_attribute(Mesh::ATTRIBUTE_NORMAL,n);
 }
}
pub fn setup(mut commands:Commands,mut meshes:ResMut<Assets<Mesh>>,mut materials:ResMut<Assets<ColorMaterial>>,mut silhouettes:ResMut<Assets<crate::silhouette_material::SilhouetteMaterial>>){for i in 0..2{let color=if i==0{Color::srgb(0.04,0.03,0.04)}else{Color::srgb(0.035,0.05,0.075)};commands.spawn((FighterSprite(i),ShadowCaster(i),RenderKey::default(),Mesh2d(meshes.add(mesh(vec![[0.,0.,0.];3]))),MeshMaterial2d(silhouettes.add(crate::silhouette_material::SilhouetteMaterial::new(color))),Transform::default(),Visibility::Hidden,NoFrustumCulling));commands.spawn((BossGeometrySprite(i),ShadowCaster(i+2),Mesh2d(meshes.add(mesh(vec![[0.,0.,0.];3]))),MeshMaterial2d(silhouettes.add(crate::silhouette_material::SilhouetteMaterial::new(color))),Transform::default(),Visibility::Hidden,NoFrustumCulling));commands.spawn((AssistantSprite(i),ShadowCaster(i+4),Mesh2d(meshes.add(mesh(vec![[0.,0.,0.];3]))),MeshMaterial2d(silhouettes.add(crate::silhouette_material::SilhouetteMaterial::new(color))),Transform::default(),Visibility::Hidden,NoFrustumCulling));commands.spawn((StaticProp(i),Sprite::default(),Transform::default(),Visibility::Hidden));}for i in 0..2{commands.spawn((DroppedWeapon(i,Vec::new()),ShadowCaster(i+6),Mesh2d(meshes.add(mesh(vec![[0.,0.,0.];3]))),MeshMaterial2d(silhouettes.add(crate::silhouette_material::SilhouetteMaterial::new(Color::srgb(0.04,0.03,0.04)))),Transform::default(),Visibility::Hidden,NoFrustumCulling));}for i in 0..8{commands.spawn((MineSprite(i),ShadowCaster(i+8),Mesh2d(meshes.add(mesh(vec![[0.,0.,0.];3]))),MeshMaterial2d(materials.add(ColorMaterial::from(Color::srgb(0.035,0.04,0.05)))),Transform::default(),Visibility::Hidden,NoFrustumCulling));}}
pub fn render(f:Res<Fight>,session:Res<crate::campaign::Session>,lib:Option<Res<Library>>,rig:Res<Rig>,mut meshes:ResMut<Assets<Mesh>>,mut fighters:Query<(&FighterSprite,&Mesh2d,&mut RenderKey,&mut Transform,&mut Visibility),Without<Backdrop>>,mut backgrounds:Query<(&Backdrop,&Sprite,&mut Transform),Without<FighterSprite>>){let Some(lib)=lib else{return};
 let alpha=rig.alpha;
 let camera=rig.center;for (b,sprite,mut t) in &mut backgrounds{t.translation.x=-camera*b.0;if t.translation.z< -2.5{let original_y=-174.+(t.translation.y+174.)/t.scale.y.max(0.001);let cover=sprite.custom_size.map_or(1.,|size|rig.cover_ground(Vec2::new(t.translation.x,original_y),size));t.translation.y=-174.+(original_y+174.)*cover;t.scale=Vec3::new(cover,cover,1.);}else{t.scale=Vec3::ONE;}}
 for (id,h,mut key,mut t,mut visible) in &mut fighters{
  let a=&f.actors[id.0];*visible=if f.ready&&session.battle_visible()&&equipment::static_model(&a.armor_id).is_none()&&!a.status.boss.invisible{Visibility::Visible}else{Visibility::Hidden};if !f.ready||!session.battle_visible(){*key=RenderKey::default();continue}
  let (frame,x,staged)=crate::cinematic::display_pose(&f,id.0,&lib,alpha);let gear=format!("{:?}|{}|{}|{}",a.weapon,a.weapon_id,a.armor_id,a.helm_id);
  // Depth changes can change normals even when the projected X/Y points are identical.
  let pose=crate::physics::presented(a,&lib,alpha);let depth:Vec<f32>=pose.iter().map(|p|p.z-pose[18].z).collect();
  if key.points!=frame.points||key.depth!=depth||key.gear!=gear||key.staged!=staged||a.motion.flex.active(){
   update_surface(&mut meshes,h,actor_surface(a,&pose,&frame,x,alpha,staged));
   key.points=frame.points;key.depth=depth;key.gear=gear;key.staged=staged;
  }
  t.translation=Vec3::new(x-camera,-174.,id.0 as f32+1.);t.scale.x=a.facing;
 }
}

/// Original static bag projections, separate from humanoid model. Collision is
/// still the existing fighter proxy, not the original bag suspension physics.
pub fn render_static(f:Res<Fight>,session:Res<crate::campaign::Session>,lib:Option<Res<Library>>,rig:Res<Rig>,server:Res<AssetServer>,mut props:Query<(&StaticProp,&mut Sprite,&mut Transform,&mut Visibility)>){let Some(lib)=lib else{return};let alpha=rig.alpha;let camera=rig.center;for (id,mut sprite,mut t,mut visible) in &mut props{let a=&f.actors[id.0];let Some(m)=equipment::static_model(&a.armor_id).filter(|_|f.ready&&session.battle_visible()&&!a.status.boss.invisible)else{*visible=Visibility::Hidden;continue};*visible=Visibility::Visible;let size=Vec2::from_array(m.size);sprite.image=server.load(m.file.clone());sprite.custom_size=Some(size);let (_,x)=crate::physics::render_pose(a,&lib,alpha);t.translation=Vec3::new(x-camera,-174.+size.y*0.5,id.0 as f32+1.);}}

/// Separate mesh slots for the two possible summon owners, with interpolated pose.
pub fn render_assistants(f:Res<Fight>,session:Res<crate::campaign::Session>,lib:Option<Res<Library>>,rig:Res<Rig>,mut meshes:ResMut<Assets<Mesh>>,mut q:Query<(&AssistantSprite,&Mesh2d,&mut Transform,&mut Visibility)>){let Some(lib)=lib else{return};let alpha=rig.alpha;let camera=rig.center;for (id,h,mut t,mut visible) in &mut q{let Some(child)=f.boss191.children[id.0].as_ref().filter(|_|f.ready&&session.battle_visible()&&!f.ended)else{*visible=Visibility::Hidden;continue};let a=&child.actor;let (frame,x)=crate::physics::render_pose(a,&lib,alpha);let pose=crate::physics::presented(a,&lib,alpha);update_surface(&mut meshes,h,actor_surface(a,&pose,&frame,x,alpha,false));t.translation=Vec3::new(x-camera,-174.,3.);t.scale.x=a.facing;*visible=Visibility::Visible;}}

fn update_geometry(meshes:&mut Assets<Mesh>,h:&Mesh2d,v:Vec<[f32;3]>){if let Some(m)=meshes.get_mut(&h.0){if m.count_vertices()==v.len(){m.insert_attribute(Mesh::ATTRIBUTE_POSITION,v);}else{*m=mesh(v);}}}
pub fn render_boss_geometry(f:Res<Fight>,s:Res<crate::campaign::Session>,lib:Option<Res<Library>>,rig:Res<Rig>,mut meshes:ResMut<Assets<Mesh>>,mut boss:Query<(&BossGeometrySprite,&Mesh2d,&mut Transform,&mut Visibility),Without<MineSprite>>,mut mines:Query<(&MineSprite,&Mesh2d,&mut Transform,&mut Visibility),Without<BossGeometrySprite>>){let Some(lib)=lib else{return};let alpha=rig.alpha;let camera=rig.center;let active=f.ready&&s.battle_visible()&&!f.ended;for (id,h,mut t,mut vis) in &mut boss{let a=&f.actors[id.0];if !active||!crate::boss_geometry::active(a)||a.status.boss.invisible{*vis=Visibility::Hidden;continue;}let (base,x)=crate::physics::render_pose(a,&lib,alpha);let mut v=vec![];let tick=(crate::physics::sample_tick(a)-0.5+0.5*alpha).max(0.);crate::boss_geometry::append(a,&base,tick,&mut v);update_geometry(&mut meshes,h,v);t.translation=Vec3::new(x-camera,-174.,3.);t.scale.x=a.facing;*vis=Visibility::Visible;}
let visible_mines:Vec<_>=f.shots.iter().filter(|p|p.style=="mine"&&p.delay==0).take(8).collect();for (id,h,mut t,mut vis) in &mut mines{let Some(p)=visible_mines.get(id.0).filter(|_|active)else{*vis=Visibility::Hidden;continue};let age=p.age as f32+crate::vfx_clock::gameplay_substep(f.physics_ticks,alpha)*0.5;update_geometry(&mut meshes,h,crate::boss_geometry::mine_mesh(age));t.translation=Vec3::new(p.x-camera,-174.,2.8);t.scale.x=p.facing;*vis=Visibility::Visible;}}

pub(crate) use crate::shadow_mask::render_shadows;

pub fn render_dropped(f:Res<Fight>,s:Res<crate::campaign::Session>,rig:Res<Rig>,mut meshes:ResMut<Assets<Mesh>>,mut q:Query<(&mut DroppedWeapon,&Mesh2d,&mut Transform,&mut Visibility)>){for (mut id,h,mut t,mut vis) in &mut q{let Some(d)=f.drops[id.0].as_ref().filter(|_|f.ready&&s.battle_visible())else{*vis=Visibility::Hidden;continue;};if id.1!=d.vertices{update_geometry(&mut meshes,h,d.vertices.clone());id.1=d.vertices.clone();}let alpha=rig.alpha;let p=d.previous.lerp(d.pos,alpha);t.translation=Vec3::new(p.x-rig.center,p.y-174.,0.7);t.rotation=Quat::from_rotation_z(d.previous_angle+(d.angle-d.previous_angle)*alpha);*vis=Visibility::Visible;}}
