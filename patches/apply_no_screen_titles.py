#!/usr/bin/env python3
"""Remove standalone screen headings, not game content or control labels."""
import json
import re
from pathlib import Path
R=Path.cwd()
def replace(s,a,b):
    if s.count(a)!=1:raise RuntimeError(f"Expected one anchor, found {s.count(a)}: {a[:160]}")
    return s.replace(a,b,1)
removed=[]
p=R/"src/menu_fidelity.rs"
s=p.read_text(encoding="utf-8")
old=''' if !matches!(s,Screen::Shop|Screen::Inventory|Screen::Forge){
  let [x,_,w,_]=rect("scene_title");let title=group(c,bar,[x,0.0,w,1.]);art(c,title,server,"TopPanel.plank",[0.,0.,1.,0.844]);
  let [tx,ty,tw,th]=rect("scene_title_text");text(c,title,[tx+0.12,ty*0.844,tw-0.24,th*0.844],screen_title(s),14.,Color::WHITE);
  let back=c.spawn((Button,OriginalIcon,Act::Go(Screen::Home),node([0.0,0.10,0.16,0.64]),ImageNode::new(server.load("original_ui/MenuButtons.Dojo_normal.png")))).id();attach(c,title,back);
 }'''
# Keep the existing Home action and its hit area on auxiliary screens.
new=''' if !matches!(s,Screen::Shop|Screen::Inventory|Screen::Forge){
  let [x,_,w,_]=rect("scene_title");let back_area=group(c,bar,[x,0.0,w,1.]);
  let back=c.spawn((Button,OriginalIcon,Act::Go(Screen::Home),node([0.0,0.10,0.16,0.64]),ImageNode::new(server.load("original_ui/MenuButtons.Dojo_normal.png")))).id();attach(c,back_area,back);
 }'''
s=replace(s,old,new)
s,n=re.subn(r"(?m)^fn screen_title\(s:Screen\)->[^\n]+\n","",s)
assert n==1 and "screen_title(s)" not in s and 'TopPanel.plank' not in s
p.write_text(s,encoding="utf-8")
removed.append("scene title text and plank on auxiliary screens")
p=R/"src/menu.rs";s=p.read_text(encoding="utf-8")
# The title helper is used exclusively for standalone screen headings.
# Remove its calls rather than blanking text and leaving a layout gap.
s=replace(s,'let mut header=crate::ui_layout::node("settings_header");header.justify_content=JustifyContent::Center;let h=cmd.spawn(header).id();cmd.entity(root).add_child(h);title(&mut cmd,h,"SETTINGS");','')
removed.append("advanced settings heading container")
s,n=re.subn(r'title\(&mut cmd,root,"[^"\n]*"\);',"",s)
assert n>=5,n
removed.append(f"{n} literal screen headings")
editor='title(&mut cmd,root,match s.screen{Screen::Inventory=>"INVENTORY",Screen::Shop=>"SHOP",Screen::Forge=>"FORGE / FREE LOCAL TESTING (not original prices)",_=>"MOD EDITOR / LOCAL STAT OVERRIDES"});'
s=replace(s,editor,'')
s=replace(s,'fn title(c:&mut Commands,p:Entity,s:&str){label(c,p,s,24.);}\n','')
assert 'title(&mut cmd,' not in s
p.write_text(s,encoding="utf-8")
removed.append("editor screen heading")
# The map's zone name is a screen heading; leave stage labels, the selected
# opponent's card and all map navigation untouched.
p=R/"src/original_map.rs";s=p.read_text(encoding="utf-8")
s=replace(s,'label(c,footer,"location",tr(content,&page.zone));','')
p.write_text(s,encoding="utf-8")
removed.append("map zone heading")
# Remove only identified standalone heading labels from the original settings
# layout, never interactive controls or their captions.
p=R/"assets/data/original_ui3_plans.json";plans=json.loads(p.read_text(encoding="utf-8"))
heading_values={"settings","настройки","options","опции"}
def is_heading(row):
    if row.get("action") or not row.get("label") or row.get("image"):return False
    label=row["label"]
    translations=label.get("translations",{})
    values=[v for v in translations.values() if isinstance(v,str)] if isinstance(translations,dict) else []
    values += [label[k] for k in ("text","value") if isinstance(label.get(k),str)]
    return any(v.strip().casefold() in heading_values for v in values)
settings=plans["settings"]
ids=[row["id"] for row in settings if is_heading(row)]
if ids:
    plans["settings"]=[row for row in settings if row["id"] not in ids]
    p.write_text(json.dumps(plans,ensure_ascii=False,indent=2),encoding="utf-8")
    removed.append(f"settings title source nodes {ids}")
report={"removed":removed,"preserved":["navigation and buttons","currency and level","item names and attributes","fighter names","combat messages","dialogue and result data"],"limitations":["Uninspected standalone headings in other archived Rust modules require separate verification; no global text suppression."]}
(R/"analysis/no_screen_titles_report.json").write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
print("Decorative screen headings removed:",removed)
