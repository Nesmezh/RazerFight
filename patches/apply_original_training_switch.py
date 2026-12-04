#!/usr/bin/env python3
"""Home target toggle with real existing combat/AI; no hidden second actor.

Experimental adapter: original bag/silhouette models and authored weapon
IDs are used. Exact native toggle asset, placement, RNG and target
constructor still need direct evidence. No synthetic second icon.
"""
import os,sys,ast,json
from pathlib import Path
from apply_original_training_home import rep

def core(s):
 s=rep(s,"pub home_player_active:bool,","pub home_player_active:bool,pub home_target:crate::original_training_tick::HomeTarget,pub home_toggle_requested:bool,pub home_last_weapon:String,")
 s=rep(s,"home_player_active:false,","home_player_active:false,home_target:Default::default(),home_toggle_requested:false,home_last_weapon:String::new(),")
 start=" if session.screen==crate::campaign::Screen::Home{\n"
 end=" let endless=f.actors.iter().all(|a|a.training_immortal);"
 if s.count(start)!=1 or s.count(end)!=1:raise RuntimeError("Home fixed dispatch anchor missing")
 a=s.index(start);b=s.index(end,a)
 s=s[:a]+''' let home=session.screen==crate::campaign::Screen::Home;
 if home{
  let Some(content)=content else{return;};
  let switch=std::mem::take(&mut f.home_toggle_requested);
  if !f.home_player_active||switch{
   let target=if switch{f.home_target.toggled()}else{crate::original_training_tick::HomeTarget::Bag};
   reset_home_target(&mut f,&mut c,&profile,&content,&lib,target);
  }
  if session.menu_open{*c=default();return;}
  if f.home_target==crate::original_training_tick::HomeTarget::Bag{
   tick_home_player(&mut f,&mut c,&lib);return;
  }
  // Opponent mode shares the ordinary live two-participant simulation
  // below. Both actors are immortal and no round result is generated.
 }else{
  f.home_player_active=false;f.home_bag=None;
  f.home_target=Default::default();f.home_toggle_requested=false;
  if !session.active(){return}
 }
'''+s[b:]
 return s+r'''
fn reset_home_target(f:&mut Fight,c:&mut Controls,p:&crate::profile::Profile,
 content:&crate::content::Content,lib:&Library,mut target:crate::original_training_tick::HomeTarget){
 use crate::original_training_tick::{HomeTarget,next_weapon};
 let mut rng=f.rng;
 let mut last=std::mem::take(&mut f.home_last_weapon);
 let player_x=if f.home_player_active{f.actors[0].x}else{crate::original_dojo::home_spawn_x()};
 let weapon=if target==HomeTarget::Rival{
  let pool:Vec<&str>=content.items.iter().filter(|item|item.kind=="Weapon"&&
   crate::equipment::item(&item.id).is_some_and(|e|e.renderable&&e.kind=="Weapon"&&e.subtype!="Fists"&&!e.subtype.is_empty()))
   .map(|item|item.id.as_str()).collect();
  next_weapon(&pool,&last,&mut rng).map(str::to_owned)
 }else{None};
 if target==HomeTarget::Rival&&weapon.is_none(){target=HomeTarget::Bag;}
 // Reset transient attack/throw/projectile state with the same round
 // initializer, but only on a temporary session: never save a win or
 // navigate out of Home. Preserve the player's horizontal position.
 let mut local=crate::campaign::Session::default();
 local.mode="Training".into();local.stage=None;local.training=true;
 crate::campaign::round(&mut local,p,content,f,c);
 f.rng=rng;f.home_player_active=true;f.home_target=target;
 let x=crate::original_dojo::home_bag_spawn_x();
 f.actors[0].x=if player_x.is_finite(){player_x}else{crate::original_dojo::home_spawn_x()};
 f.actors[0].facing=if x>=f.actors[0].x{1.}else{-1.};
 f.actors[1].x=x;f.actors[1].facing=-f.actors[0].facing;
 f.actors[1].dummy=target==HomeTarget::Bag;
 if let Some(weapon)=weapon{
  last=weapon.clone();
  // Original default equipment IDs in internalSettings.xml.
  crate::equipment::equip(&mut f.actors[1],weapon,"Body".into(),"Head".into(),"NoRanged".into());
  crate::enchant::init_round(&mut f.actors[1]);crate::damage::start(&mut f.actors[1]);
 }
 f.home_last_weapon=last;
 for a in &mut f.actors{
  a.training_immortal=true;a.keep_training_alive();
  physics::set_physical_arena(a,"autumn");physics::capture(a,lib);
 }
 if target==HomeTarget::Bag{
  f.home_bag=crate::original_physical_arena::bounds("autumn").and_then(|bounds|crate::original_training_bag::Bag::new(x,bounds,0.4,0.2,2));
 }
}
'''
def menu(s):
 return rep(s,'Act::Practice(m)=>campaign::begin(&mut s,&p,&c,&mut f,&mut ctr,None,m),',
 '''Act::Practice(m)=>{
    if s.screen==Screen::Home&&m=="Training"{f.home_toggle_requested=true;}
    else{campaign::begin(&mut s,&p,&c,&mut f,&mut ctr,None,m);}
 },''')
def input_(s):
 s=rep(s,"if home&&!matches!(id,Id::Joystick|Id::Punch|Id::Kick){continue;}",
 '''if home&&!matches!(id,Id::Joystick|Id::Punch|Id::Kick)&&
          !(fight.home_target==crate::original_training_tick::HomeTarget::Rival&&matches!(id,Id::Magic|Id::Ranged)){continue;}''')
 return s
def ui(s):
 return rep(s,"let home_control=stick.is_some()||control.is_some_and(|p|matches!(p.0,ControlId::Joystick|ControlId::Punch|ControlId::Kick)&&!p.1);",
 '''let home_control=stick.is_some()||control.is_some_and(|p|
    matches!(p.0,ControlId::Joystick|ControlId::Punch|ControlId::Kick)&&!p.1||
    f.home_target==crate::original_training_tick::HomeTarget::Rival&&
    matches!(p.0,ControlId::Magic|ControlId::Ranged)&&!p.1);''')
def preview(s):
 s=rep(s,"pub bag_image:Handle<Image>,","pub bag_image:Handle<Image>,pub(crate) home_target_offset:f32,pub(crate) home_target_visible:bool,")
 s=rep(s,"Preview{image,bag_image,","Preview{image,bag_image,home_target_offset:0.,home_target_visible:false,")
 a=s.index("pub(crate) fn render_home_bag(")
 # This function is appended by the preceding overlay and ends the file.
 if s[a:].count("pub(crate) fn render_home_bag(")!=1:raise RuntimeError("target renderer not unique")
 return s[:a]+r'''pub(crate) fn render_home_bag(s:Res<Session>,f:Res<crate::core::Fight>,lib:Option<Res<Library>>,
 mut preview:ResMut<Preview>,mut camera:Query<&mut Camera,With<HomeBagCamera>>,
 mut q:Query<(&Mesh2d,&mut Transform,&mut Visibility),With<HomeBagMesh>>,mut meshes:ResMut<Assets<Mesh>>){
 let home=s.screen==Screen::Home&&f.home_player_active&&f.ready;
 let rival=home&&f.home_target==crate::original_training_tick::HomeTarget::Rival&&lib.is_some();
 let geometry=if home&&!rival{f.home_bag.as_ref().and_then(|b|b.geometry())}else{None};
 preview.home_target_offset=0.;preview.home_target_visible=rival||geometry.is_some();
 for mut c in &mut camera{c.is_active=preview.home_target_visible;}
 for (h,mut t,mut v) in &mut q{
  if rival{
   if let Some(lib)=lib.as_ref(){
    let x=crate::rendering::render_home_actor(&mut meshes,h,&mut t,&f.actors[1],lib);
    preview.home_target_offset=x-crate::original_dojo::home_bag_spawn_x();
    *v=Visibility::Visible;
   }
  }else if let Some(g)=geometry.as_ref(){
   *t=Transform::from_xyz(0.,-210.,0.);
   crate::rendering::render_home_bag(&mut meshes,h,g);*v=Visibility::Visible;
  }else{*v=Visibility::Hidden;}
 }
}
'''
def dojo(s):
 s=rep(s,"struct HomePlayerLayer;","struct HomePlayerLayer;\n#[derive(Component)]struct HomeTargetLayer;")
 s=rep(s,"ImageNode::new(preview.bag_image.clone()),node(rect),FocusPolicy::Pass,","HomeTargetLayer,ImageNode::new(preview.bag_image.clone()),node(rect),FocusPolicy::Pass,")
 s=rep(s,"mut layers:Query<(&HomeLayer,&mut Node,Option<&HomePlayerLayer>),Without<DojoCanvas>>",
   "mut layers:Query<(&HomeLayer,&mut Node,Option<&HomePlayerLayer>,Option<&HomeTargetLayer>,Option<&mut Visibility>),Without<DojoCanvas>>")
 s=rep(s,"for (layer,mut n,actor) in &mut layers{",
   "for (layer,mut n,actor,target,visibility) in &mut layers{\n if target.is_some(){if let Some(mut v)=visibility{*v=if preview.home_target_visible{Visibility::Inherited}else{Visibility::Hidden};}}")
 s=rep(s,"preview.home_player_offset)}else{layer.rect};",
   "preview.home_player_offset)}else if target.is_some(){crate::original_training_tick::home_actor_rect(layer.rect,data().world[0],preview.home_target_offset)}else{layer.rect};")
 return s
PATCH={"src/core.rs":core,"src/menu.rs":menu,"src/input.rs":input_,"src/ui.rs":ui,"src/menu_preview.rs":preview,"src/original_dojo.rs":dojo}
def apply(root):
 out={name:fn((root/name).read_text(encoding="utf-8")) for name,fn in PATCH.items()}
 for name,value in out.items():(root/name).write_text(value,encoding="utf-8")
 print("Experimental Home target switch wired to existing combat AI and source weapon pool")
def preflight():
 from apply_original_training_live import core as endless_core,ui as endless_ui
 from apply_original_training_home import core as home_core,input_patch,ui as home_ui
 from apply_original_training_bag import core as bag_core
 root=Path(__file__).parent;t=ast.parse((root/"apply_vs_boss.py").read_text(encoding="utf-8"))
 data=next(json.loads(ast.literal_eval(n.value.args[0])) for n in t.body if isinstance(n,ast.Assign) and any(isinstance(v,ast.Name) and v.id=="PATCHES" for v in n.targets))
 assert "reset_home_target" in core(bag_core(home_core(endless_core(data["src/core.rs"]["content"]))))
 assert "HomeTarget::Rival" in input_(input_patch(data["src/input.rs"]["content"]))
 assert "HomeTarget::Rival" in ui(home_ui(endless_ui(data["src/ui.rs"]["content"])))
 print("Home target core/input/HUD preflight passed; full game compile not verified")
if __name__=="__main__":
 if "--preflight" in sys.argv:preflight()
 else:apply(Path(os.environ.get("PROJECT_DIR",".")).resolve())
