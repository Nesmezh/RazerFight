#!/usr/bin/env python3
"""Bind a single live player to the existing autumn Home scene.

Reuse the source actor, fixed animation/physics clock, original silhouette
geometry, source camera and control art. The second model and special
dispatch are intentionally not activated until their native data is bound.
"""
import ast,json,os,re,sys
from pathlib import Path
from apply_original_training_live import core as endless_core, ui as endless_ui

def rep(s,a,b):
    if s.count(a)!=1:raise RuntimeError(f"Expected one anchor, found {s.count(a)}: {a[:160]}")
    return s.replace(a,b,1)

def core(s):
    s=rep(s,"pub struct Fight{","pub struct Fight{pub home_player_active:bool,")
    s=rep(s,"Self{drops:Default::default(),","Self{home_player_active:false,drops:Default::default(),")
    # The native ragdoll/arena overlay already adds Content to tick.
    # Older standalone fixtures do not have it. Never bind it twice.
    signature=s[s.index("pub fn tick("):s.index("){",s.index("pub fn tick("))]
    parameter="content:Option<Res<crate::content::Content>>"
    if parameter not in signature:
        s=rep(s,"mut profile:ResMut<crate::profile::Profile>){",
            "mut profile:ResMut<crate::profile::Profile>,"+parameter+"){")
    s=rep(s," if !session.active(){return}\n let endless=",
        """ if session.screen==crate::campaign::Screen::Home{
  let Some(content)=content.as_ref() else{return;};
  if !f.home_player_active{
   // Use the ordinary equipment, damage and perk initialization without
   // mutating the real menu session or recording a practice result.
   let mut local=crate::campaign::Session::default();
   local.mode="Training".into();local.stage=None;local.training=true;
   crate::campaign::round(&mut local,&profile,&content,&mut f,&mut c);
   f.home_player_active=true;
   f.actors[0].x=crate::original_dojo::home_spawn_x();
   f.actors[0].facing=1.;
   f.actors[1].dummy=true;
   physics::set_physical_arena(&mut f.actors[0],"autumn");
   physics::capture(&mut f.actors[0],&lib);
  }
  if session.menu_open{*c=default();}
  tick_home_player(&mut f,&mut c,&lib);
  return;
 }
 f.home_player_active=false;
 if !session.active(){return}
 let endless=""")
    s+=r'''
/// Single-model Home phase. The regular two-participant tick is untouched.
/// Only the source character's fixed movement and ordinary attack poses run.
fn tick_home_player(f:&mut Fight,c:&mut Controls,lib:&Library){
 f.fixed_steps+=1;f.physics_ticks+=crate::transition::VISUAL_TICKS_PER_STEP;f.ticks+=1;
 // No invisible target: grabs, ranged/magic events, damage, and result
 // handling remain disabled until a real training target is connected.
 c.grab=false;c.ranged=false;c.magic=false;c.switch=false;c.restart=false;c.exit=false;
 let a=&mut f.actors[0];a.keep_training_alive();
 let desired=c.action(a.facing);
 if a.anim.action.free(){c.double=false;c.super_attack=false;}
 animate(a,desired,lib);
 physics::prepare_event_step(a,lib);
 physics::advance(a,true,lib);
 physics::advance_flex(a,lib);
 physics::capture(a,lib);
}
'''
    return s

def input_patch(s):
    s=rep(s,"if !session.active()||!fight.ready||fight.vs_left>0||fight.cinematic.intro_age.is_some(){*c=default();return;}",
        """let home=session.screen==crate::campaign::Screen::Home&&fight.home_player_active;
    if !(session.active()||home)||!fight.ready||fight.vs_left>0||fight.cinematic.intro_age.is_some()||(home&&session.menu_open){*c=default();return;}""")
    # Keep Home touch capture limited to the controls that are displayed.
    # This leaves menu buttons and navigation free to receive their touches.
    # The HUD overlay changes pick to pick_for. Use the existing guard
    # shared by both versions, before joystick initialization or capture.
    needle="if id==Id::Joystick&&c.touch_targets.values().any(|v|*v==Id::Joystick){continue;}"
    return rep(s,needle,"if home&&!matches!(id,Id::Joystick|Id::Punch|Id::Kick){continue;}\n        "+needle)

    
def ui(s):
    s=rep(s,"mut q:Query<&mut Visibility,(With<FightUi>,Without<Loading>)>",
        "mut q:Query<(&mut Visibility,Option<&ControlPosition>,Option<&JoystickArt>,Option<&mut GlobalZIndex>),(With<FightUi>,Without<Loading>)>")
    s=rep(s,"for mut v in &mut q{*v=if s.active()&&f.ready&&f.vs_left==0{Visibility::Inherited}else{Visibility::Hidden};}",
        """let home=s.screen==crate::campaign::Screen::Home&&f.home_player_active;
 for (mut v,control,stick,z) in &mut q{
  let home_control=stick.is_some()||control.is_some_and(|p|matches!(p.0,ControlId::Joystick|ControlId::Punch|ControlId::Kick)&&!p.1);
  let round_control=stick.is_some()||control.is_some();
  *v=if (s.active()&&f.ready&&f.vs_left==0&&(!crate::cinematic::round_visible(&f)||round_control))||(home&&f.ready&&!s.menu_open&&home_control){Visibility::Inherited}else{Visibility::Hidden};
  // Original Home menu root is z=20. Only the reused joystick/punch/kick
  // are raised in Home; the original fight ordering is restored on exit.
  if home_control{if let Some(mut z)=z{
   z.0=if home{if stick.is_some_and(|j|j.0){26}else{25}}
       else if stick.is_some_and(|j|j.0){6}else{5};
  }}
 }""")
    return s

def preview(s):
    s=rep(s,"pub(crate) home_camera_nodes:Option<[Vec2;2]>,",
        "pub(crate) home_camera_nodes:Option<[Vec2;2]>,pub(crate) home_player_offset:f32,")
    s=rep(s,"home_camera_nodes:None,home_follow:None,",
        "home_camera_nodes:None,home_player_offset:0.,home_follow:None,")
    s=rep(s,"pub fn render(s:Res<Session>,","pub fn render(s:Res<Session>,fight:Res<crate::core::Fight>,")
    s=rep(s," if preview.fitting.is_none()||s.is_changed()||p.is_changed(){",
        """ if s.screen==Screen::Home&&fight.home_player_active&&fight.ready{
  preview.fitting=None;
  let a=&fight.actors[0];
  if let Ok((h,mut t,mut visible))=q.single_mut(){
   let x=crate::rendering::render_home_actor(&mut meshes,h,&mut t,a,&lib);
   preview.home_player_offset=x-crate::original_dojo::home_spawn_x();
   visible.set_if_neq(Visibility::Visible);
  }
  return;
 }
 if preview.fitting.is_none()||s.is_changed()||p.is_changed(){""")
    s=rep(s,"pub fn fixed_home_preview(s:Res<Session>,lib:Option<Res<Library>>,",
        "pub fn fixed_home_preview(s:Res<Session>,fight:Res<crate::core::Fight>,lib:Option<Res<Library>>,")
    s=rep(s," let p=&mut *preview;\n let Some(fit)=p.fitting.as_ref().filter(|f|f.selection.home)",
        """ let p=&mut *preview;
 if fight.home_player_active&&fight.ready{
  let a=&fight.actors[0];let world=crate::physics::current_world(a,&lib);
  let origin=Vec2::new(crate::original_dojo::home_spawn_x(),0.);
  let com=world[54].truncate()-origin;let pivot=world[18].truncate()-origin;
  p.home_camera_nodes=Some([com,pivot]);
  p.home_follow.get_or_insert_with(crate::original_dojo::HomeFollow::new).advance(com);
  p.home_player_offset=pivot.x;
  return;
 }
 p.home_player_offset=0.;
 let Some(fit)=p.fitting.as_ref().filter(|f|f.selection.home)""")
    return s

def dojo(s):
    s=rep(s,"pub struct HomeLayer{rect:[f32;4],layer:NativeLayer}",
        """pub struct HomeLayer{rect:[f32;4],layer:NativeLayer}
#[derive(Component)]struct HomePlayerLayer;
pub(crate) fn home_spawn_x()->f32{
 let d=data();crate::original_training_tick::home_spawn_x(d.world[0],d.player_x)
}""")
    s=rep(s,"attach(c,canvas,actor);c.entity(actor).insert(HomeLayer{",
        "attach(c,canvas,actor);c.entity(actor).insert(HomePlayerLayer);c.entity(actor).insert(HomeLayer{")
    s=rep(s,"mut layers:Query<(&HomeLayer,&mut Node),Without<DojoCanvas>>",
        "mut layers:Query<(&HomeLayer,&mut Node,Option<&HomePlayerLayer>),Without<DojoCanvas>>")
    s=rep(s,"for (layer,mut n) in &mut layers{set_rect(&mut n,layer_rect(layer.rect,data().world,projection,frame,layer.layer));}",
        """for (layer,mut n,actor) in &mut layers{
 let r=if actor.is_some(){crate::original_training_tick::home_actor_rect(layer.rect,data().world[0],preview.home_player_offset)}else{layer.rect};
 set_rect(&mut n,layer_rect(r,data().world,projection,frame,layer.layer));
}""")
    return s

def rendering(s):
    # Reuse the exact live actor surface, including depth and flexible gear.
    if "fn actor_surface(" not in s or "fn update_surface(" not in s:raise RuntimeError("Live actor mesh pipeline missing")
    # Home is installed after the entry geometry patch but before the Itu
    # overlay. Pass None for the optional entry geometry when present; the
    # downstream Itu overlay appends its own argument to all existing calls.
    sig=re.search(r"(?m)^\s*(?:pub(?:\([^)]*\))?\s+)?fn actor_surface\(([^\n)]*)\)",s)
    if sig is None:raise RuntimeError("Live actor surface signature missing")
    extra=",None" if "entry_weapon:Option" in sig.group(1) else ""
    home=r'''
pub(crate) fn render_home_actor(meshes:&mut Assets<Mesh>,h:&Mesh2d,t:&mut Transform,
 a:&crate::core::Actor,lib:&Library)->f32{
 let (frame,x)=crate::physics::render_pose(a,lib,1.);
 let pose=crate::physics::presented(a,lib,1.);
 update_surface(meshes,h,actor_surface(a,&pose,&frame,x,1.,false));
 // Match the existing Home 512-unit render target and floor anchor.
 // Root translation on X is handled by the HomeLayer, not duplicated here.
 *t=Transform::from_xyz(0.,-210.,0.).with_scale(Vec3::new(a.facing,1.,1.));
 x
}
'''
    home=rep(home,"actor_surface(a,&pose,&frame,x,1.,false)","actor_surface(a,&pose,&frame,x,1.,false"+extra+")")
    return s+home

PATCH={"src/core.rs":core,"src/input.rs":input_patch,"src/ui.rs":ui,
       "src/menu_preview.rs":preview,"src/original_dojo.rs":dojo,"src/rendering.rs":rendering}
def apply(root):
    out={name:fn((root/name).read_text(encoding="utf-8")) for name,fn in PATCH.items()}
    for name,value in out.items():(root/name).write_text(value,encoding="utf-8")
    print("Live single-player Home controller, source mesh and controls connected; target dispatch remains pending")

def preflight():
    # The full post-VS sources are retained in a checked overlay. Verify
    # actual core, input and HUD anchors there after the endless overlay.
    root=Path(__file__).parent
    t=ast.parse((root/"apply_vs_boss.py").read_text(encoding="utf-8"))
    data=next(json.loads(ast.literal_eval(n.value.args[0])) for n in t.body if isinstance(n,ast.Assign) and any(isinstance(v,ast.Name) and v.id=="PATCHES" for v in n.targets))
    base_core=endless_core(data["src/core.rs"]["content"])
    assert "tick_home_player" in core(base_core)
    # Exact parameter injection performed by the earlier arena overlay.
    arena_core=rep(base_core,"session:Res<crate::campaign::Session>,mut profile:ResMut<crate::profile::Profile>",
        "session:Res<crate::campaign::Session>,content:Option<Res<crate::content::Content>>,mut profile:ResMut<crate::profile::Profile>")
    live=core(arena_core)
    signature=live[live.index("pub fn tick("):live.index("){",live.index("pub fn tick("))]
    assert signature.count("content:Option<Res<crate::content::Content>>")==1
    assert "let Some(content)=content.as_ref()" in live
    original=data["src/input.rs"]["content"]
    assert "home_player_active" in input_patch(original)
    # Exact aspect-aware rewrite from the original battle HUD overlay.
    responsive=rep(original,"layout.pick(t.position()/scale)","layout.pick_for(t.position()/scale,scale.x/scale.y)")
    patched=input_patch(responsive)
    assert "layout.pick_for(t.position()/scale,scale.x/scale.y)" in patched
    assert patched.index("if home&&!matches!(id")<patched.index("c.touch_targets.insert(t.id(),id);")
    assert "home_control" in ui(endless_ui(data["src/ui.rs"]["content"]))
    # The post-VS snapshot contains core/input/UI. Exercise the renderer's
    # two supported signatures with a small fixture, without the source pack.
    for parameter, argument in (
        ("", ""),
        (",entry_weapon:Option<&'static equipment::Geometry>", ",None"),
    ):
        render_base = (
            "fn actor_surface(a:&Actor,pose:&Pose,frame:&Frame,x:f32,alpha:f32,"
            f"staged:bool{parameter}) -> Surface {{ todo!() }}\n"
            "fn update_surface() {}\n"
        )
        assert f"actor_surface(a,&pose,&frame,x,1.,false{argument})" in rendering(render_base)
    print("Home core/input/HUD anchor preflight passed against post-VS source; not a full Rust compile")

if __name__=="__main__":
    if "--preflight" in sys.argv:preflight()
    else:apply(Path(os.environ.get("PROJECT_DIR",".")).resolve())
