#!/usr/bin/env python3
"""Install the opt-in game frame counter after all original source overlays."""
import os
from pathlib import Path
R=Path(os.environ.get("PROJECT_DIR",".")).resolve()
def replace(s, old, new):
    if s.count(old)!=1:
        raise RuntimeError(f"FPS overlay anchor mismatch: {old!r} ({s.count(old)})")
    return s.replace(old,new,1)
def edit(path, replacements):
    p=R/path
    s=p.read_text(encoding="utf-8")
    for old,new in replacements:
        s=replace(s,old,new)
    p.write_text(s,encoding="utf-8")
def main():
    edit("src/profile.rs",[
        ("pub owned:BTreeMap<String,i64>,","#[serde(default)] pub show_fps:bool,pub owned:BTreeMap<String,i64>,"),
        ("owned:default(),acquired_order:default(),","show_fps:false,owned:default(),acquired_order:default(),"),
    ])
    edit("src/menu.rs",[
        ("SettingsAdvanced(bool),","SettingsAdvanced(bool),ToggleFpsOverlay,"),
        ("Act::Fps(hz)=>{","Act::ToggleFpsOverlay=>{forge_before=Some((*p).clone());p.show_fps=!p.show_fps;changed=true;},Act::Fps(hz)=>{"),
    ])
    edit("src/menu_fidelity.rs",[
        ('node([0.375,0.615,0.2344,0.105])','node([0.26,0.615,0.2344,0.105])'),
        (' // Motion Blur controls are a native settings extension, below Bloom.',
         ''' let counter=c.spawn((Button,OriginalIcon,Act::ToggleFpsOverlay,node([0.51,0.615,0.2344,0.105]),crate::menu_source::skin(s,if profile.show_fps{"CommonButtons.BtnGreen"}else{"CommonButtons.BtnDark"}))).id();attach(c,p,counter);
 text(c,counter,[0.,0.,1.,1.],if profile.show_fps{"Счётчик: ВКЛ."}else{"Счётчик: ВЫКЛ."},13.,Color::WHITE);
 // Motion Blur controls are a native settings extension, below Bloom.'''),
    ])
    edit("src/lib.rs",[
        ("mod frame_limit;","mod frame_limit;\nmod fps_sample;\nmod fps_overlay;\nmod input_latency;"),
        ("        .run();","        .add_systems(Startup, fps_overlay::setup)\n        .add_systems(Update, fps_overlay::update.after(menu::handle))\n        .run();"),
    ])
    # Instrument the actual generated game source after the complete joystick overlay.
    edit("src/input.rs",[
        ("let Some(id)=pick(event.position/scale)else{continue};",
         """let Some(id)=pick(event.position/scale)else{continue};
    if id==Id::Punch{crate::input_latency::raw(9);}
    else if id==Id::Kick{crate::input_latency::raw(10);}"""),
        ("c.combat_button_edges.sample_gated(&mut c.stick_history,&gate,down,|_|true)",
         """let events=c.combat_button_edges.sample_gated(&mut c.stick_history,&gate,down,|_|true);
 for e in &events{
  if e.kind==crate::original_key_buffer::KeyEventKind::Pressed&&matches!(e.key,9|10){crate::input_latency::accepted(e.key);}
 }
 events"""),
    ])
    edit("src/core.rs",[
        ("fn player_control_gameplay(c:&mut Controls,a:&Actor,b:Option<&Actor>,lib:&Library)->Move{",
         """fn player_control_gameplay(c:&mut Controls,a:&Actor,b:Option<&Actor>,lib:&Library)->Move{
 let desired=player_control_gameplay_inner(c,a,b,lib);
 if crate::input_latency::enabled(){
  let blocked=source_movement_state_blocked(a);
  let lock=if blocked{"STATE"}else if !c.native_physical_commands_allowed(){"GATE"}
   else if c.native_directional_attack_wait.is_some(){"BUFFER"}
   else if let Some(s)=physics::source_live_local_animation(a){
    if s.tags.contains(&"Physical"){"PHYSICAL"}else if s.uninterrupt{"UNINT"}else if s.semi_uninterrupt{"SEMI"}else{"OPEN"}
   }else{"UNKNOWN"};
  let mut presses=[false;2];
  for e in &c.native_physical_batch{
   if e.route.code==2&&!e.route.event_flag&&matches!(e.edge.key,9|10){presses[usize::from(e.edge.key==10)]=true;}
  }
  crate::input_latency::select(a.anim.action,desired,lock,c.native_selected_attack_entry.is_some(),presses);
 }
 desired
}
fn player_control_gameplay_inner(c:&mut Controls,a:&Actor,b:Option<&Actor>,lib:&Library)->Move{"""),
        ("animate_with_transition_context(a,desired,lib,None,ordinary_selected,entry);",
         """let (before,before_tick)=(a.anim.action,a.anim.tick);
 animate_with_transition_context(a,desired,lib,None,ordinary_selected,entry);
 acknowledge_movement_attack(c,a,before,before_tick);
 if crate::input_latency::enabled(){crate::input_latency::animation(desired,before,before_tick,a.anim.action,a.anim.tick,a.clip());}"""),
        ("animate_with_transition_context(a,pa,&lib,reaction_b,ordinary_selected,selected_entry);",
         """let (before,before_tick)=(a.anim.action,a.anim.tick);
  animate_with_transition_context(a,pa,&lib,reaction_b,ordinary_selected,selected_entry);
  acknowledge_movement_attack(&mut c,a,before,before_tick);
 if crate::input_latency::enabled(){crate::input_latency::animation(pa,before,before_tick,a.anim.action,a.anim.tick,a.clip());}"""),
    ])
    for name in ("fps_sample.rs","fps_overlay.rs","input_latency.rs"):
        (R/"src"/name).write_text(Path(__file__).with_name(name).read_text(encoding="utf-8"),encoding="utf-8")
    print("Installed opt-in DPI-scaled game frame counter; fixed physics untouched.")
if __name__=="__main__":
    main()
