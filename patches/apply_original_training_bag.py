#!/usr/bin/env python3
"""Experimental live anniversary bag. Applied after the live Home player."""
import os,sys
from pathlib import Path
from apply_original_training_home import rep
def core(s):
 s=rep(s,"pub home_player_active:bool,","pub home_player_active:bool,pub home_bag:Option<crate::original_training_bag::Bag>,")
 s=rep(s,"home_player_active:false,","home_player_active:false,home_bag:None,")
 s=rep(s,"   f.actors[1].dummy=true;\n   physics::set_physical_arena",'''   f.actors[1].dummy=true;
   f.home_bag=crate::original_physical_arena::bounds("autumn").and_then(|bounds|crate::original_training_bag::Bag::new(crate::original_dojo::home_bag_spawn_x(),bounds,0.4,0.2,2));
   physics::set_physical_arena''')
 s=rep(s," f.home_player_active=false;\n if !session.active()"," f.home_player_active=false;f.home_bag=None;\n if !session.active()")
 return rep(s," physics::advance_flex(a,lib);\n physics::capture(a,lib);\n}",''' physics::advance_flex(a,lib);
 if let Some(bag)=f.home_bag.as_mut(){combat::training_bag_contacts(a,bag,lib);let _=bag.step();}
 physics::capture(a,lib);
}''')
def preview(s):
 s=rep(s,"pub image:Handle<Image>,","pub image:Handle<Image>,pub bag_image:Handle<Image>,")
 s=rep(s,"Preview{image,home_camera_nodes:None,","Preview{image,bag_image,home_camera_nodes:None,")
 s=rep(s," c.insert_resource(Preview{",''' let mut target=Image::new_fill(Extent3d{width:512,height:512,depth_or_array_layers:1},TextureDimension::D2,&[0,0,0,0],TextureFormat::Bgra8UnormSrgb,RenderAssetUsages::default());
 target.texture_descriptor.usage=TextureUsages::TEXTURE_BINDING|TextureUsages::COPY_DST|TextureUsages::RENDER_ATTACHMENT;
 let bag_image=images.add(target);
 c.spawn((Camera2d,Camera{target:RenderTarget::Image(bag_image.clone().into()),order:-2,is_active:false,clear_color:Color::NONE.into(),..default()},
 Projection::Orthographic(OrthographicProjection{scaling_mode:ScalingMode::FixedVertical{viewport_height:512.},..OrthographicProjection::default_2d()}),
 Msaa::Off,RenderLayers::layer(27),PreviewCamera,HomeBagCamera));
 c.spawn((Mesh2d(meshes.add(crate::rendering::mesh(vec![[0.,0.,0.];3]))),
 MeshMaterial2d(materials.add(crate::silhouette_material::SilhouetteMaterial::new(Color::srgb(0.035,0.026,0.035)))),
 Transform::from_xyz(0.,-210.,0.),NoFrustumCulling,RenderLayers::layer(27),HomeBagMesh,Visibility::Hidden));
 c.insert_resource(Preview{''')
 s=rep(s,"mut cameras:Query<&mut Camera,With<PreviewCamera>>","mut cameras:Query<&mut Camera,(With<PreviewCamera>,Without<HomeBagCamera>)>")
 return s+r'''
#[derive(Component)]pub(crate) struct HomeBagCamera;
#[derive(Component)]pub(crate) struct HomeBagMesh;
pub(crate) fn render_home_bag(s:Res<Session>,f:Res<crate::core::Fight>,mut camera:Query<&mut Camera,With<HomeBagCamera>>,
 mut q:Query<(&Mesh2d,&mut Visibility),With<HomeBagMesh>>,mut meshes:ResMut<Assets<Mesh>>){
 let geometry=if s.screen==Screen::Home&&f.home_player_active&&f.ready{f.home_bag.as_ref().and_then(|b|b.geometry())}else{None};
 for mut c in &mut camera{c.is_active=geometry.is_some();}
 for (h,mut v) in &mut q{
  if let Some(g)=geometry.as_ref(){crate::rendering::render_home_bag(&mut meshes,h,g);*v=Visibility::Visible;}
  else{*v=Visibility::Hidden;}
 }
}
'''
def dojo(s):
 s=rep(s,"pub(crate) fn home_spawn_x()->f32{",'''pub(crate) fn home_bag_spawn_x()->f32{
 let d=data();crate::original_training_tick::home_spawn_x(d.world[0],d.viewer.enemy_x)
}
pub(crate) fn home_spawn_x()->f32{''')
 return rep(s,"attach(c,canvas,actor);c.entity(actor).insert(HomePlayerLayer);",'''attach(c,canvas,actor);
 let rect=[(d.viewer.enemy_x-size/2.)/w,(floor-bottom*size)/h,size/w,size/h];
 let bag=c.spawn((ImageNode::new(preview.bag_image.clone()),node(rect),FocusPolicy::Pass,
 HomeLayer{rect,layer:NativeLayer{factor:1.,scaling:true}})).id();
 attach(c,canvas,bag);
 c.entity(actor).insert(HomePlayerLayer);''')
def rendering(s):
 if "fn update_surface(" not in s:raise RuntimeError("live render surface missing")
 return s+r'''
pub(crate) fn render_home_bag(meshes:&mut Assets<Mesh>,h:&Mesh2d,g:&crate::original_training_bag::BagGeometry){
 let mut surface=crate::surface_normals::Surface::default();
 for tri in &g.triangles{
  let [a,b,c]=(*tri).map(Vec3::from_array);let n=(b-a).cross(c-a).normalize_or_zero().to_array();
  surface.positions.extend_from_slice(tri);surface.normals.extend([n;3]);
 }
 for c in &g.capsules{
  let a=Vec3::from_array(c.a);let b=Vec3::from_array(c.b);
  surface.capsule(a.lerp(b,c.margins[0]),b.lerp(a,c.margins[1]),c.radius[0],c.radius[1]);
 }
 surface.compress_depth();update_surface(meshes,h,surface);
}
'''
def lib(s):
 return rep(s,"        .run();","        .add_systems(Update, menu_preview::render_home_bag.after(menu_preview::render).before(original_dojo::fit))\n        .run();")
PATCH={"src/core.rs":core,"src/menu_preview.rs":preview,"src/original_dojo.rs":dojo,"src/rendering.rs":rendering,"src/lib.rs":lib}
def apply(root):
 out={name:fn((root/name).read_text(encoding="utf-8")) for name,fn in PATCH.items()}
 for name,value in out.items():(root/name).write_text(value,encoding="utf-8")
 print("Experimental anniversary bag mesh, suspension and verified named contacts connected to Home")
def preflight():
 import ast,json
 from apply_original_training_live import core as endless_core
 from apply_original_training_home import core as home_core
 root=Path(__file__).parent;t=ast.parse((root/"apply_vs_boss.py").read_text(encoding="utf-8"))
 data=next(json.loads(ast.literal_eval(n.value.args[0])) for n in t.body if isinstance(n,ast.Assign) and any(isinstance(v,ast.Name) and v.id=="PATCHES" for v in n.targets))
 assert "training_bag_contacts(a,bag,lib)" in core(home_core(endless_core(data["src/core.rs"]["content"])))
 print("Bag core anchor preflight passed; full game compile remains unverified")
if __name__=="__main__":
 if "--preflight" in sys.argv:preflight()
 else:apply(Path(os.environ.get("PROJECT_DIR",".")).resolve())
