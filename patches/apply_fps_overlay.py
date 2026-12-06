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
        ("mod frame_limit;","mod frame_limit;\nmod fps_sample;\nmod fps_overlay;"),
        ("        .run();","        .add_systems(Startup, fps_overlay::setup)\n        .add_systems(Update, fps_overlay::update.after(menu::handle))\n        .run();"),
    ])
    for name in ("fps_sample.rs","fps_overlay.rs"):
        (R/"src"/name).write_text(Path(__file__).with_name(name).read_text(encoding="utf-8"),encoding="utf-8")
    print("Installed opt-in DPI-scaled game frame counter; fixed physics untouched.")
if __name__=="__main__":
    main()
