#!/usr/bin/env python3
"""Source-bound battle layout: original RectTransforms, artwork and profile references.
Preserve profile serialization and the separate VS/FIGHT intro. No synthetic sprites."""
import hashlib, json, os, re, zipfile
from pathlib import Path
import xml.etree.ElementTree as ET
R=Path(os.environ.get("PROJECT_DIR",".")).resolve()
def edit(path,fn):
 p=R/path;s=p.read_text(encoding="utf-8");v=fn(s);assert v!=s,path;p.write_text(v,encoding="utf-8")
def rep(s,a,b):
 assert s.count(a)==1,(a[:150],s.count(a))
 return s.replace(a,b,1)
def line_remove(s,prefix):
 lines=s.splitlines(keepends=True)
 assert sum(x.startswith(prefix) for x in lines)==1,prefix
 return "".join(x for x in lines if not x.startswith(prefix))

def import_mod_vs_portraits(root, apk, sprites):
 # These two portraits are separate PNGs supplied by the RazerFight mod.
 # Use the APK bytes directly, so the build keeps the original alpha and color data.
 if apk.is_dir():
  apks=sorted(apk.glob("*.apk"))
  if len(apks)!=1: return {}
  apk=apks[0]
 if not apk.is_file(): return {}
 portraits=root/"assets/data/prefight_portraits.json"
 bindings=json.loads(portraits.read_text(encoding="utf-8"))
 imported={}
 with zipfile.ZipFile(apk) as source:
  for avatar in ("character_shadow","nightmare"):
   entry=sprites["mod.Users."+avatar]
   raw=source.read(entry["source"])
   sha=hashlib.sha256(raw).hexdigest()
   if sha!=entry["original_png_sha256"]:
    raise ValueError(f"Original mod portrait checksum mismatch: {entry['source']}")
   imported[avatar]=(entry["file"],sha,raw)
 for avatar,(file,_,raw) in imported.items():
  (root/"assets"/file).write_bytes(raw)
  bindings[avatar]=file
 portraits.write_text(json.dumps(bindings,sort_keys=True),encoding="utf-8")
 return {avatar:{"file":file,"sha256":sha} for avatar,(file,sha,_) in imported.items()}

# Exact source geometry retained from the APK's GameController and ViewerFight.
raw=json.loads((R/"analysis/original_rect_transforms.json").read_text())
groups={g["source"].split("/")[-1]:{x["path_id"]:x for x in g["rect_transforms"]} for g in raw}
control=groups["417ae4247a7074cffa8214cf1165bb6b"]
hud=groups["b11ce08164ff9cc48bb528b55f14a4fa"]
assert control[49]["size_delta"]==[620,620] and control[46]["size_delta"]==[300,300]
assert all(control[i]["size_delta"][0]==control[i]["size_delta"][1] for i in [44,48,55,57,60])
assert hud[85]["name"]=="Avatar_right" and hud[100]["name"]=="Avatar_left"
assert hud[75]["name"]=="RoundTimer" and hud[75]["size_delta"]==[200,300]
assert hud[75]["anchored_position"]==[0,-110]
assert hud[89]["name"]=="RoundsPanel_left" and hud[73]["name"]=="RoundsPanel_right"
assert hud[89]["size_delta"]==hud[73]["size_delta"]==[132,48]
assert hud[89]["pivot"]==hud[73]["pivot"]==[1,0.5]
assert hud[94]["name"]=="ActivePerkModel_left" and hud[77]["name"]=="ActivePerkModel_right"
assert hud[86]["name"]==hud[96]["name"]=="StyleBar"
assert hud[86]["size_delta"]==hud[96]["size_delta"]==[358,43]
assert hud[102]["size_delta"]==hud[103]["size_delta"]==[358,100]
W,H=2730.,1536.
def bounds(group,i):
 x=group[i];p=x["parent"]
 px,py,pw,ph=bounds(group,p[1]) if p[0]==0 and p[1] in group else (0.,0.,W,H)
 a,b=x["anchor_min"],x["anchor_max"];v=x["pivot"];o=x["anchored_position"];d=x["size_delta"]
 w=pw*(b[0]-a[0])+d[0];h=ph*(b[1]-a[1])+d[1]
 xx=px+pw*(a[0]+(b[0]-a[0])*v[0])+o[0]-w*v[0]
 yy=py+ph*(a[1]+(b[1]-a[1])*v[1])+o[1]-h*v[1]
 return xx,yy,w,h
def rect(group,i):
 x,y,w,h=bounds(group,i);return [x/W,(H-y-h)/H,w/W,h/H]
# The original user selection is a source XML record, not a hardcoded display name.
users=ET.parse(R/"source_data/config/usersDefault.xml")
player=next(e for e in users.iter("Warrior") if e.get("FirstName") and e.get("Avatar"))
report=json.loads((R/"analysis/ui_import_report.json").read_text())
sprites=report["sprites"]
mod_vs_portraits=import_mod_vs_portraits(R,Path(os.environ.get("RF_ORIGINAL_APK","")),sprites)
avatars={k[len("mod.Users."):]:v["file"] for k,v in sprites.items() if k.startswith("mod.Users.") and (R/"assets"/v["file"]).is_file()}
assert avatars and player.get("Avatar") in avatars
assets={"avatars":avatars,"player_name":player.get("FirstName"),"player_avatar":player.get("Avatar"),"portrait_rects":[rect(hud,100),rect(hud,85)],"timer_rect":rect(hud,75)}
(R/"assets/data/original_battle_hud.json").write_text(json.dumps(assets,ensure_ascii=False,indent=2),encoding="utf-8")
def geometry(s):
 s=rep(s,"pub const ALL: [Self; 8] = [Self::Joystick, Self::Punch, Self::Kick, Self::Ranged, Self::Magic, Self::Pause, Self::Roll, Self::Grab];","pub const ALL: [Self; 6] = [Self::Joystick, Self::Punch, Self::Kick, Self::Ranged, Self::Magic, Self::Pause];\n    const LEGACY: [Self; 8] = [Self::Joystick, Self::Punch, Self::Kick, Self::Ranged, Self::Magic, Self::Pause, Self::Roll, Self::Grab];")
 s=rep(s,"buttons:ControlId::ALL.map","buttons:ControlId::LEGACY.map")
 # Preserve old saved layout's eight entries; old roll/grab targets no longer participate.
 s=rep(s,"pub fn center(r:[f32;4])->Vec2",'''pub const SOURCE_ASPECT:f32=2730./1536.;
/// One uniform scale in pixels. Original anchors: joystick left/bottom,
/// attacks right/bottom, pause center/top. No independent X/Y stretching.
pub fn responsive([x,y,w,h]:[f32;4],aspect:f32,ax:f32,ay:f32)->[f32;4]{
 let aspect=if aspect.is_finite()&&aspect>0.{aspect}else{SOURCE_ASPECT};
 let sx=(SOURCE_ASPECT/aspect).min(1.);let sy=(aspect/SOURCE_ASPECT).min(1.);
 [ax+(x-ax)*sx,ay+(y-ay)*sy,w*sx,h*sy]
}
fn anchors(id:ControlId)->(f32,f32){match id{ControlId::Joystick=>(0.,1.),ControlId::Pause=>(0.5,0.),_=>(1.,1.)}}
pub fn adapt(id:ControlId,r:[f32;4],aspect:f32)->[f32;4]{let(a,b)=anchors(id);responsive(r,aspect,a,b)}
pub fn center(r:[f32;4])->Vec2''')
 s=rep(s,"    fn clean_one(&mut self,id:ControlId) {",'''    pub fn rect_for(&self,id:ControlId,aspect:f32)->[f32;4]{adapt(id,self.rect(id),aspect)}
    pub fn hit_for(&self,id:ControlId,aspect:f32)->[f32;4]{adapt(id,self.hit(id),aspect)}
    pub fn counter_for(&self,id:ControlId,aspect:f32)->[f32;4]{adapt(id,self.counter_rect(id),aspect)}
    pub fn stick_for(&self,dir:Vec2,aspect:f32)->[f32;4]{adapt(ControlId::Joystick,self.stick_at(dir),aspect)}
    pub fn pick_for(&self,p:Vec2,aspect:f32)->Option<ControlId>{
      ControlId::ALL.into_iter().filter(|id|contains(self.hit_for(*id,aspect),p)).min_by(|a,b|{
        let score=|id|{let r=self.hit_for(id,aspect);((p-center(r))/Vec2::new(r[2],r[3])).length_squared()};score(*a).total_cmp(&score(*b))
      })
    }
    fn clean_one(&mut self,id:ControlId) {''')
 s+=r'''
#[cfg(test)]mod original_battle_geometry_tests{
 use super::*;
 #[test]fn buttons_remain_round_and_touch_matches_at_phone_aspects(){
  let l=ControlLayout::default();
  for a in [4./3.,16./9.,19.5/9.,20./9.,21./9.]{
   for id in ControlId::ALL{
    let r=l.rect_for(id,a);
    assert!((r[2]*a-r[3]).abs()<0.001,"{id:?} {a} {r:?}");
    assert_eq!(l.pick_for(center(r),a),Some(id));
   }
   let r=l.stick_for(Vec2::ZERO,a);assert!((r[2]*a-r[3]).abs()<0.001);
  }
 }
 #[test]fn retired_buttons_are_not_touch_targets(){let l=ControlLayout::default();for id in [ControlId::Roll,ControlId::Grab]{assert_ne!(l.pick(center(l.rect(id))),Some(id));}}
}
'''
 return s
edit("src/control_layout.rs",geometry)
def pause_overlay(s):
 s=rep(s,'fn draw(c:&mut Commands,p:Entity,s:&AssetServer,key:&str,profile:&Profile,story:Option<(&str,&str,&str)>){',
'''fn pause_rect(rect:[f32;4],aspect:f32)->[f32;4]{
 if rect==[0.,0.,1.,1.]{return rect;}
 crate::control_layout::responsive(rect,aspect,0.5,0.5)
}
fn draw(c:&mut Commands,p:Entity,s:&AssetServer,key:&str,profile:&Profile,story:Option<(&str,&str,&str)>,pause_aspect:Option<f32>){''')
 s=rep(s,' let list=&plans()[key];',''' let list=&plans()[key];
 let layout=|rect|pause_aspect.map_or(rect,|aspect|pause_rect(rect,aspect));''')
 assert s.count('node(e.rect)')==4
 s=s.replace('node(e.rect)','node(layout(e.rect))')
 s=rep(s,'''pub fn pause(c:&mut Commands,p:Entity,s:&AssetServer,profile:&Profile){draw(c,p,s,&format!("pause_{}{}",profile.music as u8,profile.sound as u8),profile,None);}''',
'''pub fn pause(c:&mut Commands,p:Entity,s:&AssetServer,profile:&Profile,viewport:&crate::original_scroll::Viewport){
 let aspect=viewport.size.x/viewport.size.y;
 draw(c,p,s,&format!("pause_{}{}",profile.music as u8,profile.sound as u8),profile,None,Some(aspect));
}''')
 s=rep(s,'draw(c,root,s,"settings",profile,None);','draw(c,root,s,"settings",profile,None,None);')
 s=rep(s,'draw(c,p,s,"story",profile,Some((&title,&body,&button)));','draw(c,p,s,"story",profile,Some((&title,&body,&button)),None);')
 return s+r'''
#[cfg(test)]
mod pause_overlay_tests {
 use super::*;

 #[test]
 fn pause_buttons_keep_square_bounds_and_matching_hit_areas() {
  for key in ["pause_00","pause_01","pause_10","pause_11"] {
   let elements=&plans()[key];
   for action in ["home","music","sound","resume"] {
    let button=elements.iter().find(|e|e.action.as_deref()==Some(action)).unwrap();
    let art=elements.iter().find(|e|e.rect==button.rect&&e.image.as_ref().is_some_and(|i|i.file.is_some())).unwrap();
    for aspect in [4./3.,16./9.,2048./922.,21./9.] {
     let rect=pause_rect(button.rect,aspect);
     assert!((rect[2]*aspect-rect[3]).abs()<0.0001,"{key} {action} {aspect}");
     assert_eq!(rect,pause_rect(art.rect,aspect));
    }
   }
  }
 }

 #[test]
 fn pause_backdrop_still_fills_the_viewport() {
  let fullscreen=[0.,0.,1.,1.];
  assert_eq!(pause_rect(fullscreen,2048./922.),fullscreen);
 }
}
'''
edit("src/source_ui.rs",pause_overlay)
edit("src/menu.rs",lambda s:rep(s,'crate::source_ui::pause(&mut cmd,root,&server,&p);',
 'crate::source_ui::pause(&mut cmd,root,&server,&p,&viewport);'))
def input_patch(s):
 s=rep(s,"layout.pick(t.position()/scale)","layout.pick_for(t.position()/scale,scale.x/scale.y)")
 s=rep(s,"let r=layout.rect(id);","let r=layout.rect_for(id,scale.x/scale.y);")
 # Route the original movement pad into the existing port moves; no separate buttons.
 # Native gesture timing is not decoded: down-diagonal roll, toward+attack at grab range.
 s=rep(s,"    c.since_punch=",'''    if c.joystick_touch.is_some(){
      let d=c.joystick;
      let toward=d.x*fight.actors[0].facing>0.3;
      if toward&&c.punch&&!c.last_punch&&crate::ai::can_grab(&fight.actors[0],&fight.actors[1]){c.grab=true;}
      if d.y>0.3&&d.x.abs()>0.3&&!c.punch&&!c.kick{c.roll=true;}
    }
    c.since_punch=''')
 return s
edit("src/input.rs",input_patch)
def battle(s):
 s=rep(s,"use bevy::prelude::*;","use bevy::{prelude::*,window::PrimaryWindow};\nuse serde::Deserialize;\nuse std::{collections::BTreeMap,sync::OnceLock};")
 s=rep(s,"#[derive(Component)]pub struct Health",'''#[derive(Deserialize)]struct BattleSource{avatars:BTreeMap<String,String>,player_name:String,player_avatar:String,portrait_rects:[[f32;4];2],timer_rect:[f32;4]}
fn source()->&'static BattleSource{static D:OnceLock<BattleSource>=OnceLock::new();D.get_or_init(||serde_json::from_str(include_str!("../assets/data/original_battle_hud.json")).expect("original battle HUD source"))}
#[derive(Component)]pub struct HudRect([f32;4]);
#[derive(Component)]pub struct Portrait(usize,Option<String>);
#[derive(Component)]pub struct PlayerName;
#[derive(Component)]pub(crate) struct RoundTimerShadowOffset;
pub fn timer_metrics(w:Query<&Window,With<PrimaryWindow>>,mut text:Query<&mut TextFont,With<Timer>>,mut shadow:Query<&mut Node,With<RoundTimerShadowOffset>>){
 let Ok(window)=w.single() else{return};
 let scale=original_round_timer::canvas_scale(window.width(),window.height());
 let size=original_round_timer::SOURCE_FONT_SIZE*original_round_timer::LOCALE_SCALE*scale;
 for mut font in &mut text {if (font.font_size-size).abs()>0.001{font.font_size=size;}}
 for mut node in &mut shadow{
  let [x,y]=original_round_timer::shadow_offset(scale);
  node.left=Val::Px(x);node.top=Val::Px(y);
 }
}
#[derive(Component)]pub(crate) struct HealthRoot(usize,original_life_bar::LiveClock);
#[derive(Resource,Default)]pub(crate) struct HealthModeState(pub(crate) original_life_bar::BattleLifeClock);
#[derive(Component)]pub(crate) struct HealthArt(usize,u8);
#[derive(bevy::render::render_resource::AsBindGroup,Asset,bevy::reflect::TypePath,Debug,Clone)]
pub(crate) struct HealthMaterial {
 #[uniform(0)] params:Vec4,
 #[texture(1)]
 #[sampler(2)]
 art:Handle<Image>,
}
impl UiMaterial for HealthMaterial {
 fn fragment_shader()->bevy::render::render_resource::ShaderRef {
  "shaders/rf_health_skew.wgsl".into()
 }
}
fn aspect(w:&Query<&Window,With<PrimaryWindow>>)->f32{w.single().ok().filter(|w|w.height()>0.).map(|w|w.width()/w.height()).unwrap_or(cl::SOURCE_ASPECT)}
#[derive(Component)]pub(crate) struct StyleStrip(usize,usize);
#[derive(Component)]pub(crate) struct StyleLabel(usize,usize);
fn spawn_style(commands:&mut Commands,server:&AssetServer,materials:&mut Assets<HealthMaterial>,side:usize){
 let rect=original_style_bar::bounds(side);
 commands.spawn((FightUi,HudRect(rect),cl::node(rect),bevy::ui::FocusPolicy::Pass)).with_children(|p|{
  for (index,file) in std::iter::once(original_style_bar::BACKGROUND).chain(STYLE_ART.iter().map(|row|row.0)).enumerate(){
   let fill=if index==0 {1.}else{0.};
   let mat=materials.add(HealthMaterial{
    params:Vec4::new(fill,side as f32,original_style_bar::skew_ratio(),1.),
    art:server.load(format!("original_ui/{file}.png")),
   });
   let mut item=p.spawn((Node{position_type:PositionType::Absolute,left:Val::Px(0.),top:Val::Px(0.),width:Val::Percent(100.),height:Val::Percent(100.),..default()},MaterialNode(mat),bevy::ui::FocusPolicy::Pass));
   if index>0 {item.insert(StyleStrip(side,index-1));}
  }
 });
 for (rank,&(_,text,w,h)) in STYLE_ART.iter().enumerate(){
  if text.is_empty(){continue;}
  let r=original_style_bar::label(side,w,h);
  let mut node=cl::node(r);node.display=Display::None;
  commands.spawn((FightUi,HudRect(r),StyleLabel(side,rank),node,ImageNode::new(server.load(format!("original_ui/{text}.png"))),bevy::ui::FocusPolicy::Pass));
 }
}
pub fn style_update(f:Res<Fight>,strips:Query<(&StyleStrip,&MaterialNode<HealthMaterial>)>,mut labels:Query<(&StyleLabel,&mut Node)>,mut mats:ResMut<Assets<HealthMaterial>>){
 for (strip,handle) in &strips {
  let fill=f.actors[strip.0].damage_state.style_controller.fill(strip.1);
  if mats.get(&handle.0).is_some_and(|m|m.params.x!=fill) {
   if let Some(m)=mats.get_mut(&handle.0){m.params.x=fill;}
  }
 }
 for (label,mut node) in &mut labels {
  let rank=f.actors[label.0].damage_state.style_controller.rank();
  let display=if rank==label.1 {Display::Flex}else{Display::None};
  if node.display!=display{node.display=display;}
 }
}
pub fn responsive_hud(w:Query<&Window,With<PrimaryWindow>>,mut q:Query<(&HudRect,&mut Node)>){let a=aspect(&w);for (r,mut n) in &mut q{cl::apply(&mut n,cl::responsive(r.0,a,0.5,0.));}}
#[derive(Component)]pub struct Health''')
 s=rep(s,'commands.spawn((FightUi,n,ImageNode::new(server.load("original_ui/FightUI.HealthBar_Empty.png"))))','commands.spawn((FightUi,HudRect(original_life_bar::reference_rect(i)),{let mut n=n;cl::apply(&mut n,original_life_bar::reference_rect(i));n},ImageNode{flip_x:i==1,..ImageNode::new(server.load("original_ui/FightUI.HealthBar_Empty.png"))}))')
 s=rep(s,'ImageNode::new(server.load("original_ui/FightUI.HealthBar_Full.png")),Health(i)','ImageNode{flip_x:i==1,..ImageNode::new(server.load("original_ui/FightUI.HealthBar_Full.png"))},Health(i)')
 s=rep(s,'FightUi,RoundHud(i),layout::node(id)','FightUi,HudRect(original_round_markers::panel_rect(i,2)),RoundHud(i),cl::node(original_round_markers::panel_rect(i,2))')
 s=rep(s,'mut containers:Query<(&RoundHud,&mut Node),Without<RoundMarker>>','w:Query<&Window,With<PrimaryWindow>>,mut containers:Query<(&RoundHud,&mut HudRect,&mut Node),Without<RoundMarker>>')
 s=rep(s,'for (r,mut n) in &mut containers{n.flex_direction=if r.0==0{FlexDirection::RowReverse}else{FlexDirection::Row};}', 'for (r,mut rect,mut n) in &mut containers{rect.0=original_round_markers::panel_rect(r.0,count);cl::apply(&mut n,cl::responsive(rect.0,aspect(&w),0.5,0.));n.flex_direction=if r.0==0{FlexDirection::Row}else{FlexDirection::RowReverse};}')
 s=rep(s,'n.width=Val::Percent(100./count.max(2) as f32);','n.width=Val::Percent(original_round_markers::slot_width(count));')
 s=rep(s,'ImageNode::new(server.load(if i==0{"original_ui/FightUI.Round_Undone.png"}else{"original_ui/FightUI.Round_Undone_Right.png"}))','ImageNode{flip_x:i==1,..ImageNode::new(server.load("original_ui/FightUI.Round_Undone.png"))}')
 s=rep(s,'let name=match(m.0,m.1<(won as usize)){(0,true)=>"FightUI.Round_Done",(0,false)=>"FightUI.Round_Undone",(_,true)=>"FightUI.Round_Done_Right",(_,false)=>"FightUI.Round_Undone_Right"};', 'let name=original_round_markers::sprite_alias(m.0,m.1,won as usize,false);')
 # Keep existing bounded round pool and training visibility anchor until
 # native ResolutionImage dimensions and mode-17 mapping are resolved.
 s=line_remove(s,' for (i,id) in [(0,"health_left"),(1,"health_right")]{let [x,y,w,h]')
 s=rep(s,'commands.spawn((FightUi,StyleHud(i),ImageNode::new(server.load("original_ui/FightUI.CrazyBar_0_Start.png")),layout::node(&format!("style_{side}"))));commands.spawn((FightUi,StyleNameHud(i),ImageNode{color:Color::NONE,..ImageNode::new(server.load("original_ui/FightUI.Hard.png"))},layout::node(&format!("style_name_{side}"))));commands.spawn((FightUi,ComboHud(i),Text::new(""),TextFont{font_size:22.,..default()},TextColor(Color::WHITE),layout::node(&format!("combo_{side}"))));','spawn_style(&mut commands,&server,&mut health_materials,i);spawn_combo(&mut commands,&server,i);spawn_perks(&mut commands,&server,&mut health_materials,i);')
 s=line_remove(s,'pub fn combat_status(')
 s+=r'''
#[derive(Component)]pub(crate) struct PerkRow(usize,original_perks::Row,original_perks::Badges);
#[derive(Component)]pub(crate) struct PerkArt(usize,usize,bool);
#[derive(Component)]pub(crate) struct PerkCount(usize,usize);
#[derive(Component)]pub(crate) struct PerkValue(usize,usize);
#[derive(Component)]pub(crate) struct PerkBadges(usize,original_perks::Badges);
fn spawn_perks(commands:&mut Commands,server:&AssetServer,materials:&mut Assets<HealthMaterial>,side:usize){
 // The model must be removed with its visual entities when the fight UI is rebuilt.
 commands.spawn((FightUi,PerkRow(side,default(),default())));
 let mut panel=Node{
  display:Display::None,position_type:PositionType::Absolute,
  top:Val::Percent(original_perks::BADGE_TOP*100.),width:Val::Percent(original_perks::BADGE_WIDTH*100.),
  padding:UiRect::all(Val::Px(6.)),..default()
 };
 let margin=Val::Percent(original_perks::BADGE_MARGIN*100.);
 if side==0 {panel.left=margin;} else {panel.right=margin;}
 commands.spawn((
  FightUi,PerkBadges(side,default()),panel,Text::new(""),
  TextFont{font_size:14.,..default()},
  crate::fonts::SourceFont::new("b11ce08164ff9cc48bb528b55f14a4fa:90",None),
  TextColor(Color::srgb_u8(224,251,248)),
  BackgroundColor(Color::srgba(0.04,0.16,0.17,0.88)),
  bevy::ui::FocusPolicy::Pass,
  TextLayout::new_with_justify(if side==0 {JustifyText::Left}else{JustifyText::Right}),
 ));
 for (i,&file) in PERK_IMAGES.iter().enumerate(){
  if file.is_empty(){continue;}
  for expiration in [false,true] {
   let path=if expiration {PERK_EXPIRATION}else{file};
   let material=materials.add(HealthMaterial{params:Vec4::ZERO,art:server.load(path)});
   commands.spawn((FightUi,PerkArt(side,i,expiration),MaterialNode(material),
    Node{display:Display::None,position_type:PositionType::Absolute,..default()},bevy::ui::FocusPolicy::Pass));
  }
  if !original_perks::numbered(i){continue;}
  commands.spawn((FightUi,PerkCount(side,i),Node{
   display:Display::None,position_type:PositionType::Absolute,
   align_items:AlignItems::End,
   justify_content:if side==0 {JustifyContent::End}else{JustifyContent::Start},..default()
  },bevy::ui::FocusPolicy::Pass)).with_child((
   PerkValue(side,i),Text::new(""),TextFont::default(),
   crate::fonts::SourceFont::new("19577770dbb41a74f99d89a7eb404d15:12",None),
   TextLayout::new_with_justify(if side==0 {JustifyText::Right}else{JustifyText::Left}),TextColor(Color::BLACK),
   bevy::ui::FocusPolicy::Pass));
 }
}
pub fn perk_update(windows:Query<&Window,With<PrimaryWindow>>,rows:Query<&PerkRow>,
 mut nodes:Query<(&PerkArt,&MaterialNode<HealthMaterial>,&mut Node)>,mut mats:ResMut<Assets<HealthMaterial>>,
 mut counts:Query<(&PerkCount,&mut Node),Without<PerkArt>>,
 mut labels:Query<(&PerkValue,&mut Text,&mut TextFont,&mut TextColor)>,
 mut badges:Query<(&mut PerkBadges,&mut Node,&mut Text,&mut TextFont),(Without<PerkArt>,Without<PerkCount>,Without<PerkValue>)>,
 notices:Query<&ComboRow>){
 let a=aspect(&windows);
 for (art,handle,mut node) in &mut nodes {
  let Some(row)=rows.iter().find(|r|r.0==art.0) else{continue};
  let icon=row.1.icons[art.1];
  if !icon.visible() || (art.2 && !icon.expiration_visible(art.1)){
   if node.display!=Display::None {node.display=Display::None;}continue;
  }
  let rect=cl::responsive(icon.rect(art.0,art.2),a,0.5,0.);
  node.display=Display::Flex;cl::apply(&mut node,rect);
  let params=if art.2 {Vec4::new(icon.elapsed(),icon.alpha()*original_perks::EXPIRATION_OPACITY,0.,3.)}
             else {Vec4::new(1.,icon.alpha(),0.,2.)};
  if mats.get(&handle.0).is_some_and(|m|m.params!=params){
   if let Some(mat)=mats.get_mut(&handle.0){mat.params=params;}
  }
 }
 let Ok(window)=windows.single() else{return};
 let canvas=original_round_timer::canvas_scale(window.width(),window.height());
 let size=original_perks::FONT_SCALE*original_round_timer::LOCALE_SCALE*canvas;
 let mut orders=[[0u64;6];2];
 for row in &notices {orders[row.0][row.1]=row.2.order;}
 let mut blocked=[false;2];
 for row in &notices {
  blocked[row.0]|=original_perks::notice_crosses_badge_gutter(
   &row.2,row.1,&orders[row.0],window.width(),window.height(),canvas);
 }
 for (mut key,mut node,mut text,mut font) in &mut badges {
  let Some(row)=rows.iter().find(|row|row.0==key.0) else{continue};
  // Original animated notices take precedence over the optional port-only panel.
  if row.2.is_empty() || blocked[key.0]{
   if node.display!=Display::None {node.display=Display::None;}
   continue;
  }
  if node.display!=Display::Flex {node.display=Display::Flex;}
  if key.1!=row.2 {
   text.0=row.2.description();
   key.1=row.2;
  }
  let px=(36.*canvas).clamp(11.,22.);
  if font.font_size!=px {font.font_size=px;}
 }
 for (key,mut node) in &mut counts {
  let Some(row)=rows.iter().find(|r|r.0==key.0) else{continue};
  let icon=row.1.icons[key.1];
  if !icon.has_number(){if node.display!=Display::None{node.display=Display::None;}continue;}
  node.display=Display::Flex;
  cl::apply(&mut node,cl::responsive(icon.count_rect(key.0),a,0.5,0.));
 }
 for (key,mut text,mut font,mut color) in &mut labels {
  let Some(row)=rows.iter().find(|r|r.0==key.0) else{continue};
  let icon=row.1.icons[key.1];
  if !icon.has_number(){continue;}
  if text.0.parse::<u32>()!=Ok(icon.count){text.0=icon.count.to_string();}
  let px=size*icon.scale();
  if (font.font_size-px).abs()>0.001{font.font_size=px;}
  let tint=Color::srgba(0.,0.,0.,icon.alpha());
  if color.0!=tint {color.0=tint;}
 }
}
#[derive(Component)]pub(crate) struct ComboRow(usize,usize,original_combo::Motion);
fn spawn_combo(commands:&mut Commands,server:&AssetServer,side:usize){
 for kind in original_combo::TYPES {
  let (alias,w,h)=original_combo::sprite(kind);
  // Keep notices readable where a pulsing perk reaches the outer column.
  commands.spawn((FightUi,ComboRow(side,kind,default()),bevy::ui::ZIndex(1),Node{
   display:Display::None,position_type:PositionType::Absolute,
   align_items:AlignItems::Center,flex_direction:FlexDirection::Row,
   ..default()
  },bevy::ui::FocusPolicy::Pass)).with_children(|row|{
   row.spawn((ImageNode::new(server.load(format!("original_ui/{alias}.png"))),
    Node{height:Val::Percent(100.),aspect_ratio:Some(w/h),flex_shrink:0.,..default()},
    bevy::ui::FocusPolicy::Pass));
   if kind==original_combo::COMBO {
    row.spawn((ComboHud(side),Text::new(""),TextFont::default(),
     crate::fonts::SourceFont::new("e834d1c7452cdd44ca2058ee3605e4f1:9",None),
     TextColor(Color::srgb_u8(original_combo::LABEL_RGB[0],original_combo::LABEL_RGB[1],original_combo::LABEL_RGB[2])),Node{flex_shrink:0.,..default()},bevy::ui::FocusPolicy::Pass));
   }
  });
 }
}
pub fn combat_status(windows:Query<&Window,With<PrimaryWindow>>,
 mut rows:Query<(&ComboRow,&mut Node)>,mut labels:Query<(&ComboHud,&mut Text,&mut TextFont)>){
 let Ok(window)=windows.single() else{return};
 let scale=original_round_timer::canvas_scale(window.width(),window.height());
 let mut orders=[[0u64;6];2];let mut counts=[0u32;2];
 for (row,_) in rows.iter(){
  orders[row.0][row.1]=row.2.order;
  if row.1==original_combo::COMBO {counts[row.0]=row.2.count;}
 }
 for (row,mut node) in &mut rows{
  let item=&row.2;
  if item.order==0 {if node.display!=Display::None{node.display=Display::None;}continue;}
  let (_,_,height)=original_combo::sprite(row.1);
  let y=item.y.unwrap_or_else(||original_combo::center(&orders[row.0],row.1));
  node.display=Display::Flex;
  node.height=Val::Px(height*scale);
  node.column_gap=Val::Px(original_combo::GAP*scale);
  node.top=Val::Px(window.height()*0.5-(y+height*0.5)*scale);
  let edge=Val::Px(item.inset*scale);
  if row.0==0 {node.left=edge;} else {node.right=edge;}
 }
 for (label,mut text,mut font) in &mut labels{
  let n=counts[label.0];
  // Clear a completed notice's text as well as hiding its parent.
  // Otherwise the next series can inherit a stale measured layout.
  if n==0 {if !text.0.is_empty(){text.0.clear();}continue;}
  if text.0.parse::<u32>()!=Ok(n){text.0=n.to_string();}
  let size=original_combo::FONT_SIZE*original_round_timer::LOCALE_SCALE*scale;
  if (font.font_size-size).abs()>0.001{font.font_size=size;}
 }
}
'''
 s=rep(s,'label(&mut commands,"SHADOW","name_left",20.);','''let mut player_node=layout::node("name_left");player_node.justify_content=JustifyContent::Center;player_node.align_items=AlignItems::Center;
 commands.spawn((FightUi,HudRect(layout::rect("name_left")),player_node)).with_child((PlayerName,Text::new(""),TextFont{font_size:20.,..default()},crate::fonts::SourceFont::new("b11ce08164ff9cc48bb528b55f14a4fa:90",None),TextColor(Color::WHITE)));
 for (i,r) in source().portrait_rects.iter().copied().enumerate(){let mut n=cl::node(r);n.display=Display::None;commands.spawn((FightUi,HudRect(r),Portrait(i,None),n,ImageNode::default(),GlobalZIndex(2),bevy::ui::FocusPolicy::Pass));}''')
 s=rep(s,'commands.spawn((FightUi,name_node))','commands.spawn((FightUi,HudRect(layout::rect("name_right")),name_node))')
 s=rep(s,'commands.spawn((FightUi,timer_node))','{let r=source().timer_rect;let mut timer_node=timer_node;cl::apply(&mut timer_node,r);timer_node.justify_content=JustifyContent::Center;timer_node.align_items=AlignItems::Center;commands.spawn((FightUi,HudRect(r),timer_node))}')
 s=rep(s,'.with_child((Timer,Text::new("60"),TextFont{font_size:34.,..default()},crate::fonts::SourceFont::new("b11ce08164ff9cc48bb528b55f14a4fa:75",None),TextColor(Color::WHITE)))', '''.with_children(|p|{
  p.spawn((RoundTimerShadowOffset,Node{position_type:PositionType::Absolute,width:Val::Percent(100.),height:Val::Percent(100.),justify_content:JustifyContent::Center,align_items:AlignItems::Center,..default()},bevy::ui::FocusPolicy::Pass)).with_child((
   Timer,Text::new("60"),TextFont{font_size:34.,..default()},crate::fonts::SourceFont::new("b11ce08164ff9cc48bb528b55f14a4fa:75",None),TextColor(Color::srgba(0.,0.,0.,0.5)),TextLayout::new_with_justify(JustifyText::Center)));
  p.spawn((Timer,Text::new("60"),TextFont{font_size:34.,..default()},crate::fonts::SourceFont::new("b11ce08164ff9cc48bb528b55f14a4fa:75",None),TextColor(Color::srgb_u8(255,217,160)),TextLayout::new_with_justify(JustifyText::Center)));
 })''')
 s=line_remove(s,' commands.spawn((FightUi,Node{position_type:PositionType::Absolute,left:Val::Percent(35.)')
 s=line_remove(s,' for id in [ControlId::Roll,ControlId::Grab]')
 s=rep(s,'**text=if f.ended{f.message.clone()}else if f.ready{f.message.clone()}else{String::new()};','text.0.clear();')
 # Use the same warrior snapshot as VS, including round changes within a stage.
 old_note=next(line for line in s.splitlines() if line.startswith("pub fn arena_note("))
 assert old_note.endswith("}") and "With<Opponent>" in old_note
 s=rep(s,old_note,'''pub fn arena_note(f:Res<crate::core::Fight>,c:Res<crate::content::Content>,
 mut last:Local<Option<String>>,mut q:Query<&mut Text,With<Opponent>>){
 let key=original_identity_keys::name(f.cinematic.opponent_identity.as_ref().and_then(|w|w.first_name.as_deref()),"RIVAL");
 let changed=original_identity_keys::replace_key(&mut *last,Some(key)) || c.is_changed();
 for mut t in &mut q {
  if changed || t.is_added() {let name=c.tr(key);if t.0!=name {t.0=name;}}
 }
}''')
 # The original source includes actual player/boss avatars; do not choose a generic portrait when absent.
 s=rep(s,'pub fn control_art(','''pub fn original_identity(s:Res<crate::campaign::Session>,c:Res<crate::content::Content>,f:Res<crate::core::Fight>,server:Res<AssetServer>,mut names:Query<&mut Text,With<PlayerName>>,mut portraits:Query<(&mut Portrait,&mut ImageNode,&mut Node)>,mut health:Query<(&Health,&mut ImageNode),Without<Portrait>>){
 let data=source();
 let profile=&c.profile.attrs;
 for mut t in &mut names{
  if c.is_changed() || t.is_added(){
   let key=original_identity_keys::name(profile.get("FirstName").map(String::as_str),&data.player_name);
   let name=c.tr(key);if t.0!=name {t.0=name;}
  }
 }
 let stage=s.stage.and_then(|i|c.fights.get(i));
 let opponent=f.cinematic.opponent_identity.as_ref().and_then(|w|w.avatar.as_deref());
 let player=original_identity_keys::name(profile.get("Avatar").map(String::as_str),&data.player_avatar);
 let mut rebuilt=false;
 for (mut p,mut img,mut n) in &mut portraits{
  rebuilt|=p.is_added();
  let key=if p.0==0 {Some(player)}else{opponent.filter(|v|!v.trim().is_empty())};
  let file=key.and_then(|k|crate::prefight::portrait(k).or_else(||data.avatars.get(k).map(String::as_str)));
  if p.1.as_deref()==file {continue;}
  original_identity_keys::replace_key(&mut p.1,file);
  if let Some(path)=file {img.image=server.load(path.to_owned());n.display=Display::Flex;}
  else {img.image=default();n.display=Display::None;}
 }
 if !s.is_changed() && !c.is_changed() && !rebuilt {return;}
 for (h,mut img) in &mut health{let blue=h.0==1&&stage.is_some_and(|f|f.kind=="BOSSES_REPLAYABLE");let file=if blue{"original_ui/FightUI.HealthBarBlue_Full.png"}else{"original_ui/FightUI.HealthBar_Full.png"};img.image=server.load(file);}
}
pub fn control_art(''')
 s=rep(s,'pub fn joystick_art(c:Res<Controls>,','pub fn joystick_art(w:Query<&Window,With<PrimaryWindow>>,c:Res<Controls>,')
 s=rep(s,'p.control_layout.stick_at(c.joystick)','p.control_layout.stick_for(c.joystick,aspect(&w))')
 s=rep(s,'pub fn control_positions(p:Res<crate::profile::Profile>,','pub fn control_positions(w:Query<&Window,With<PrimaryWindow>>,p:Res<crate::profile::Profile>,')
 s=rep(s,' if !p.is_changed(){return;}let d=&p.control_layout;',' let a=aspect(&w);let d=&p.control_layout;')
 s=rep(s,'d.counter_rect(a.0)','d.counter_for(a.0,aspect(&w))')
 s=rep(s,'d.rect(a.0)','d.rect_for(a.0,aspect(&w))')
 # Do not show artificial charge percentages; the original assets supply the ready icon.
 s=rep(s,'**t=format!("{}%",f.actors[0].charge*100/360);','t.0.clear();')
 s=rep(s,'pub fn setup(mut commands:Commands,server:Res<AssetServer>){','pub fn setup(mut commands:Commands,server:Res<AssetServer>,mut health_materials:ResMut<Assets<HealthMaterial>>){')
 # Replace the exact live code from integration 797, not the reference kernel.
 s=rep(s,' for (i,id) in [(0,"health_left"),(1,"health_right")]{let mut n=layout::node(id);if i==1{n.justify_content=JustifyContent::End;}commands.spawn((FightUi,HudRect(original_life_bar::reference_rect(i)),{let mut n=n;cl::apply(&mut n,original_life_bar::reference_rect(i));n},ImageNode{flip_x:i==1,..ImageNode::new(server.load("original_ui/FightUI.HealthBar_Empty.png"))})).with_child((Node{width:Val::Percent(100.),height:Val::Percent(100.),..default()},ImageNode{flip_x:i==1,..ImageNode::new(server.load("original_ui/FightUI.HealthBar_Full.png"))},Health(i)));}', ''' for i in 0..2 {
  let r=original_life_bar::skewed_reference_rect(i);
  commands.spawn((FightUi,HudRect(r),HealthRoot(i,original_life_bar::LiveClock::new()),cl::node(r),bevy::ui::FocusPolicy::Pass)).with_children(|p|{
   for (layer,file) in [(0,"original_ui/FightUI.HealthBar_Empty.png"),(1,"original_ui/FightUI.HealthBar_Hit.png"),(2,"original_ui/FightUI.HealthBar_Full.png")] {
    let material=health_materials.add(HealthMaterial{params:Vec4::new(1.,i as f32,original_life_bar::skew_ratio(),0.),art:server.load(file)});
    let mut image=p.spawn((HealthArt(i,layer),Node{position_type:PositionType::Absolute,left:Val::Px(0.),top:Val::Px(0.),width:Val::Percent(100.),height:Val::Percent(100.),..default()},MaterialNode(material),bevy::ui::FocusPolicy::Pass));
    if layer==2 {image.insert(Health(i));}
   }
  });
 }''')
 s=rep(s,'mut health:Query<(&Health,&mut ImageNode),Without<Portrait>>','health:Query<(&HealthArt,&MaterialNode<HealthMaterial>)>,mut health_materials:ResMut<Assets<HealthMaterial>>')
 s=rep(s,'for (h,mut img) in &mut health{','for (h,img) in &health{')
 s=rep(s,'let file=if blue{"original_ui/FightUI.HealthBarBlue_Full.png"}else{"original_ui/FightUI.HealthBar_Full.png"};img.image=server.load(file);','let file=match (blue,h.1){(_,0)=>"original_ui/FightUI.HealthBar_Empty.png",(true,1)=>"original_ui/FightUI.HealthBarBlue_Hit.png",(true,_)=>"original_ui/FightUI.HealthBarBlue_Full.png",(false,1)=>"original_ui/FightUI.HealthBar_Hit.png",(false,_)=>"original_ui/FightUI.HealthBar_Full.png"};if let Some(mat)=health_materials.get_mut(&img.0){let art=server.load(file);if mat.art!=art{mat.art=art;}}')
 s=rep(s,'pub fn update(f:Res<Fight>,mut bars:Query<(&Health,&mut Node)>,mut labels:Query<&mut Text,With<Status>>,mut timer:Query<&mut Text,(With<Timer>,Without<Status>)>){for (h,mut node) in &mut bars{node.width=Val::Percent(f.actors[h.0].hp.clamp(0.,100.));}', '''pub fn health_fixed(s:Res<crate::campaign::Session>,f:Res<Fight>,mut mode:ResMut<HealthModeState>,mut roots:Query<&mut HealthRoot>,
 mut notices:Query<(&mut ComboRow,&ComputedNode)>,mut perks:Query<&mut PerkRow>,
 combo_labels:Query<(&ComboHud,&Text)>){
 for mut row in &mut perks {
  use crate::enchant::{active,Kind};
  use original_perks::{Effect,Mythic,COUNT};
  let actor=&f.actors[row.0];
  let st=&actor.status;
  let clock=actor.damage_state.notices.clock;
  let mut effects=[Effect::default();COUNT];
  let mut badges=original_perks::Badges::default();
  if actor.hp>0. {
   let x=&st.extra;
   let enemy=&f.actors[1-row.0];
   let incoming=&enemy.status.extra.warlock;
   let volcano=active(actor,Kind::Magma).is_some();
   let in_own_zone=volcano && crate::mythic_extra::magma_contains(actor,actor);
   let enemy_exposed=volcano && crate::mythic_extra::magma_contains(actor,enemy);
   let exposed=active(enemy,Kind::Magma).is_some() && crate::mythic_extra::magma_contains(enemy,actor);
   let (monk,sentinel,guardian)=crate::enchant::mythic_presentation(actor);
   badges=original_perks::Badges {
    shield:crate::enchant::titan_shield_ready(actor),
    guardian,
    monk_ready:active(actor,Kind::Monk).is_some_and(|effect|monk>=effect.n("Limit3",0.6)-1e-6),
    sentinel_ready:active(actor,Kind::Sentinel).is_some_and(|effect|sentinel>=effect.n("Limit3",0.7)-1e-6),
    revival:if st.mythic.revival.left>0 {st.mythic.revival.step}else{0},
    skanda_ready:x.skanda.ready,
    zone_guard:in_own_zone,
    zone_strike:enemy_exposed,
    zone_critical:crate::mythic_extra::magma_critical_shift(actor,enemy)>0.,
    zone_exposed:exposed,
   };
   effects[..9].copy_from_slice(&[st.bleed,st.poison,st.regen,st.shield,st.frenzy,st.overheat,st.weak,st.stun,st.bomb].map(Effect::timed));
   // Both registry names refer to the same slow state and timer.
   if ["IsSlowedDown","ItuCutSlowed"].into_iter().any(|name|st.native_clock.local_mod_exists(name)) {
    effects[9]=Effect::timed(st.slow);
   }
   if st.native_clock.local_mod_exists("SlowedCD"){effects[10]=Effect::timed(x.time.cooldown);}
   let limit=active(actor,Kind::Hunger).map_or(0,|e|e.n("HitsBeforBite",4.) as u32);
   let state=Mythic{
    arcane:(x.arcane.stacks,x.arcane.ready,x.arcane.timer,x.arcane.cooldown),
    curse:(incoming.stacks,incoming.timer),
    magma:(active(actor,Kind::Magma).is_some(),x.magma.stacks,x.magma.ready,x.magma.timer),
    hunger:(limit,x.hunger.stacks,x.hunger.orb),
    wind:(x.gust.stacks,x.gust.cooldown),
    director:(x.director.orb,x.director.ready,x.director.timer,x.director.cooldown),
    fungus:(active(actor,Kind::Fungus).is_some(),x.fungus.charge as u32,x.fungus.timer,x.fungus.cooldown,x.fungus.pulses),
   };
   effects[11..26].copy_from_slice(&state.icons());
   original_perks::register_zone(&mut effects,&mut badges,
      std::array::from_fn(|i|!PERK_IMAGES[26+i].is_empty()));
  }
  if row.1.last_sample()!=Some(clock) {
   row.1.sample_observed(clock,effects,&actor.damage_state.perk_arrivals);
   row.2=badges;
  }
 }

 // FixedUpdate precedes UI presentation. The ComputedNode belongs to the
 // previous completed layout, so associate its width with the text it drew.
 let mut displayed=[None;2];
 for (label,text) in &combo_labels {displayed[label.0]=text.0.parse::<u32>().ok();}
 let mut motions=[[original_combo::Motion::default();6];2];
 let mut widths=[0.;2];
 for (row,node) in &mut notices{
  let side=row.0;
  motions[side][row.1]=row.2;
  if row.1==original_combo::COMBO {
   // Keep width and height from the same completed layout across DPI changes.
   widths[side]=original_combo::source_layout_width(node.size().x,node.size().y);
  }
 }
 for side in 0..2 {
  original_combo::sample_rows(&mut motions[side],&f.actors[side].damage_state.notices,
                              displayed[side],widths[side]);
 }
 for (mut row,_) in &mut notices {let side=row.0;let kind=row.1;row.2=motions[side][kind];}
 let active=s.active()&&f.ready&&f.vs_left==0;
 let divisor=mode.0.begin_tick(active,f.physics_ticks,f.remaining);
 for mut root in &mut roots{
  let side=root.0;
  root.1.sample_round_with_divisor(active,f.physics_ticks,f.remaining,f.actors[side].hp,f.ended,divisor);
 }
 mode.0.finish_tick(active,f.physics_ticks);
}
pub fn update(f:Res<Fight>,roots:Query<&HealthRoot>,images:Query<(&HealthArt,&MaterialNode<HealthMaterial>)>,mut health_materials:ResMut<Assets<HealthMaterial>>,mut labels:Query<&mut Text,With<Status>>,mut timer:Query<&mut Text,(With<Timer>,Without<Status>)>){
 let mut fill=[[1.;2];2];
 for root in &roots{fill[root.0]=root.1.fractions();}
 for (h,material) in &images{
  let fraction=match h.1 {0=>1.,1=>fill[h.0][1],_=>fill[h.0][0]};
  if let Some(mat)=health_materials.get(&material.0){
   if mat.params.x==fraction {continue;}
  }
  if let Some(mat)=health_materials.get_mut(&material.0){mat.params.x=fraction;}
 }''')
 s=rep(s,'**t=format!("{:02}",f.remaining.div_ceil(60));','let next=original_round_timer::display(f.remaining);if t.0!=next{t.0=next;}')
 return s
edit("src/ui.rs",battle)
# Source audit 26: PlayerLifeBar independent value/hit channels.
# Live UI material reproduces source projected skew and UV clipping.
# Original Render cadence and on-device raster still require validation.
life_bar_kernel=r'''
mod original_identity_keys {
    pub fn name<'a>(key:Option<&'a str>,fallback:&'a str)->&'a str{
        key.filter(|s|!s.trim().is_empty()).unwrap_or(fallback)
    }
    pub fn replace_key(last:&mut Option<String>,key:Option<&str>)->bool {
        if last.as_deref()==key {return false;}
        *last=key.map(str::to_owned);
        true
    }
    #[test]
    fn same_stage_switch_and_round_reset_drop_stale_portraits(){
        let mut path=None;
        assert!(replace_key(&mut path,Some("a.png")));
        assert!(!replace_key(&mut path,Some("a.png")));
        assert!(replace_key(&mut path,Some("b.png")));
        assert!(replace_key(&mut path,None));
        assert!(path.is_none());
        assert!(!replace_key(&mut path,None));
        assert!(replace_key(&mut path,Some("a.png")));
    }
    #[test]
    fn missing_names_do_not_leak_the_previous_round(){
        let mut last=None;
        for (input,expected) in [(Some("A"),"A"),(Some("B"),"B"),(None,"RIVAL"),(Some("  "),"RIVAL")] {
            replace_key(&mut last,Some(name(input,"RIVAL")));
            assert_eq!(last.as_deref(),Some(expected));
        }
    }
}
#[allow(dead_code)]
mod original_life_bar {
    pub const SOURCE_SIZE: [f32;2] = [564.,43.];
    pub const SOURCE_PANEL_HEIGHT: f32 = 100.;
    pub const SOURCE_ANCHORED_POS: [[f32;2];2] = [[-670.,585.],[670.00183,585.]];
    pub const SOURCE_LOCAL_FILL_ORIGIN: u8 = 1;
    pub const SOURCE_SKEW_FIELD: f32 = 25.;
    pub const DAMAGE_VALUE_STEPS: i32 = 10;
    pub const DAMAGE_HIT_STEPS: i32 = 30;
    pub const EMPTY_SPRITE: &str = "FightUI.HealthBar_Empty";
    pub const VALUE_SPRITE: &str = "FightUI.HealthBar_Full";
    pub const HIT_SPRITE: &str = "FightUI.HealthBar_Hit";
    // Audit 28: original RectTransform 78/105; right is a Y-axis
    // quaternion, not an exact 180-degree horizontal mirror.
    pub const SOURCE_ROTATION_YW: [[f32;2];2] = [[0.,1.],[0.9999845623970032,0.005555470008403063]];
    pub const SOURCE_ROOT_Z: [f32;2] = [0.,-0.33332306146621704];
    // Serialized component ids in background, damage, current-health order.
    pub const SOURCE_LAYER_IDS: [[u32;3];2] = [[123,138,114],[147,111,127]];

    pub fn layer_position(side:usize, local:[f32;2])->[f32;3] {
        let [y,w]=SOURCE_ROTATION_YW[side];
        let [x0,y0]=SOURCE_ANCHORED_POS[side];
        [x0+(1.-2.*y*y)*local[0],y0+local[1],SOURCE_ROOT_Z[side]-2.*y*w*local[0]]
    }

    // RectTransform 78/105 (zero X pivot, centered anchors), in the
    // existing 2730x1536 ViewerFight reference canvas. Use the projected
    // source base rectangle in the live rectangular HUD; skewed mesh
    // rendering will replace this compatibility path separately.
    pub fn reference_rect(side:usize)->[f32;4] {
        let [w,h]=SOURCE_SIZE;
        let a=layer_position(side,[0.,-h/2.]);
        let b=layer_position(side,[w,h/2.]);
        [(1365.+a[0].min(b[0]))/2730.,(768.-a[1].max(b[1]))/1536.,
         (b[0]-a[0]).abs()/2730.,h/1536.]
    }

    // Full expanded quad bounds for the shader, from the exact source stream.
    pub fn skew_ratio()->f32 {
        SOURCE_SIZE[1]*SOURCE_SKEW_FIELD.to_radians().tan()/SOURCE_SIZE[0]
    }
    pub fn skewed_reference_rect(side:usize)->[f32;4] {
        let (points,_)=filled_layer_stream(side,1.).unwrap();
        let min=points.iter().map(|p|p[0]).fold(f32::INFINITY,f32::min);
        let max=points.iter().map(|p|p[0]).fold(f32::NEG_INFINITY,f32::max);
        let r=reference_rect(side);
        [(1365.+min)/2730.,r[1],(max-min)/2730.,r[3]]
    }
    // CPU reference of the shader's inverse parallelogram map. v is down
    // in the renderer; source Unity v runs from bottom to top.
    pub fn shader_source_uv(side:usize,uv:[f32;2])->[f32;2] {
        let x=if side==0{uv[0]}else{1.-uv[0]};
        let k=skew_ratio();
        [x*(1.+k)-k+k*uv[1],uv[1]]
    }

    // Unity Image horizontal/right filled quad, expressed in unrotated
    // source coordinates. Each entry carries a matching UV; clipping never
    // stretches the artwork. Apply the original skew to the triangle stream
    // before projecting through the root quaternion.
    pub fn filled_layer_stream(side:usize,fraction:f32)->Option<([[f32;3];6],[[f32;2];6])> {
        let [lo,hi]=source_fill_interval(fraction);
        // Unity Image skips almost empty Filled images; keep this helper
        // restricted to exact zero until the Image cutoff is verified.
        if hi==lo {return None;}
        let [width,height]=SOURCE_SIZE;
        let x0=lo*width;let x1=hi*width;let y0=-height/2.;let y1=height/2.;
        let mut p=[[x0,y0],[x0,y1],[x1,y1],[x1,y1],[x1,y0],[x0,y0]];
        let uv=[[lo,0.],[lo,1.],[hi,1.],[hi,1.],[hi,0.],[lo,0.]];
        skew_triangle_stream(&mut p,height,SOURCE_SKEW_FIELD*std::f32::consts::PI/180.);
        Some((p.map(|v|layer_position(side,v)),uv))
    }

    #[derive(Clone, Copy, Debug, PartialEq)]
    pub struct Channel {
        pub target: f32,
        pub displayed: f32,
        pub remaining: i32,
    }
    impl Channel {
        pub fn new(value:f32)->Self {
            Self{target:value,displayed:value,remaining:0}
        }
        // 0x30051f8 / 0x300520c: zero steps apply the target immediately.
        pub fn set(&mut self,target:f32,steps:i32) {
            self.target=target;
            self.remaining=steps;
            if steps==0 {self.displayed=target;}
        }
        // 0x3004b04: preserve native subtraction order for the value channel.
        pub fn value_step(&mut self) {
            if self.displayed==self.target{return;}
            self.displayed=if self.remaining>=1 {
                self.displayed-(self.displayed-self.target)/self.remaining as f32
            } else {self.target};
            self.remaining-=1;
        }
        // 0x30053bc: native addition order for the hit channel.
        pub fn hit_step(&mut self) {
            if self.displayed==self.target{return;}
            self.displayed=if self.remaining>=1 {
                self.displayed+(self.target-self.displayed)/self.remaining as f32
            } else {self.target};
            self.remaining-=1;
        }
    }

    // Native 0x3005058..0x30050b8: valid level count and maximum HP
    // determine the size of one layer; invalid metadata falls back to one
    // level whose size is max(initial life, 1). Keep HP in source units.
    #[derive(Clone, Copy, Debug, PartialEq)]
    pub struct HealthLevels {
        pub count: i32,
        pub maximum: i32,
        pub width: f32,
    }
    impl HealthLevels {
        pub fn from_source(count:i32,maximum:i32,initial_life:f32)->Self {
            if count>=1 && maximum>=1 {
                Self{count,maximum,width:maximum as f32/count as f32}
            } else {
                Self{count:1,maximum:1,width:initial_life.max(1.)}
            }
        }
        // Audit 61, 0x300496c: add one before truncation and subtract
        // one only for an exact, nonzero fmodf boundary.
        pub fn level_number(&self,life:f32)->i32 {
            if self.count<1 || self.maximum<1 || self.width<=0. {return 1;}
            let n=life/self.width+1.;
            let base=if n==f32::INFINITY {i32::MIN}else{n as i32};
            base.wrapping_sub(i32::from(life!=0. && life%self.width==0.)).clamp(1,self.count)
        }
        // 0x3004cc0..0x3004ce0 and 0x3005750..0x3005770.
        pub fn fill_at_level(&self,life:f32,level:i32)->f32 {
            (life-self.width*(level-1) as f32)/self.width
        }
        // 0x300540c: lower clamp at zero; upper clamp only for positive
        // original maximum HP. This uses the actor's actual max, not the
        // fallback bookkeeping value written by the initializer.
        pub fn clamp_displayed_life(life:f32,actor_max:i32)->f32 {
            let value=life.max(0.);
            if actor_max>=1 {value.min(actor_max as f32)} else {value}
        }
    }

    // Audit 72, CPPLNBDPBGM constructor tail 0x34e6268..0x34e62fc.
    // The branch at +0x198/+0x24 sets layer count to -1 and initializes
    // life from signed integer division of actor +0x21c by +0x23c.
    // The other branch calls 0x334c900 and preserves the actor count.
    // Both branches call the same actor life setter 0x3168b04.
    #[derive(Clone,Copy,Debug,PartialEq)]
    pub struct NativeLifeInit {
        pub layer_count:i32,
        pub maximum:i32,
        pub initial_life:f32,
    }
    impl NativeLifeInit {
        pub fn from_controller(disable_layers:bool,layer_count:i32,maximum:i32,
                               actor_23c:i32,normal_life:Option<f32>)->Option<Self>{
            if disable_layers {
                // AArch64 SDIV returns zero for a zero divisor and
                // wraps INT_MIN / -1. Preserve the integer stage.
                let life=if actor_23c==0{0}else{maximum.wrapping_div(actor_23c)};
                Some(Self{layer_count:-1,maximum,initial_life:life as f32})
            }else{
                Some(Self{layer_count,maximum,initial_life:normal_life?})
            }
        }
        pub fn levels(self)->HealthLevels{
            HealthLevels::from_source(self.layer_count,self.maximum,self.initial_life)
        }
    }

    // Audit 73, serialized PlayerLifeBar ids 131 and 154: both use
    // RGBA f32 bits 3f34b4b5,3f34b4b5,3f34b4b5,3f800000 at
    // the color field; the native layer transition tweens to white.
    pub const SOURCE_LAYER_BASE:[f32;4]=[f32::from_bits(0x3f34b4b5),
        f32::from_bits(0x3f34b4b5),f32::from_bits(0x3f34b4b5),1.];
    pub const SOURCE_LAYER_WHITE:[f32;4]=[1.;4];
    pub const SOURCE_LAYER_TWEEN_SECONDS:f32=1.;
    // The four aliases are in serialized field order. Native constructor
    // 0x3004d10 uses fight kind 17 and the positive layer-count predicate;
    // no port battle-mode mapping is inferred from the aliases.
    #[derive(Clone,Copy,Debug,PartialEq,Eq)]
    pub struct NativeLayerSprites {
        pub ordinary_value:&'static str,
        pub raid_value:&'static str,
        pub positive_count_value:&'static str,
        pub hit:&'static str,
    }
    pub fn native_layer_sprites(side:usize)->NativeLayerSprites{
        NativeLayerSprites{
            ordinary_value:"FightUI.HealthBar_Full",
            raid_value:"FightUI.Raid_HealthBar_Full",
            positive_count_value:if side==1{"FightUI.HealthBarBlue_Full"}else{"FightUI.HealthBar_Full"},
            hit:if side==1{"FightUI.HealthBarBlue_Hit"}else{"FightUI.HealthBar_Hit"},
        }
    }
    // Preserve the actual actor setter's upper bound at +0xf4,
    // separate from the HUD metadata maximum at +0x21c.
    // 0x3168b04: +0x24c selects the upper bound directly.
    pub fn native_actor_life_set(requested:f32,actor_f4:f32,force_bound:bool)->f32{
        if force_bound {actor_f4}
        else if requested<0. {0.}
        else if actor_f4<requested {actor_f4}
        else {requested}
    }

    // Audit 68, PlayerLifeBar 0x3004b54 / 0x30055e4:
    // each channel hides its previous current and underlay objects,
    // enables its new current and underlay, and applies the exact fill.
    // The current layer starts a white one-second color tween on a
    // level change; the underlay takes the native base color.
    #[derive(Clone,Copy,Debug,PartialEq)]
    pub struct LayerTransition {
        pub hide:[Option<i32>;2],
        pub current:i32,
        pub underlay:Option<i32>,
        pub fill:f32,
        pub tween_to_white:bool,
    }
    // One transition yields the original ordered rendering commands.
    // Explicit color commands avoid inventing a DOTween easing curve.
    #[derive(Clone,Copy,Debug,PartialEq)]
    pub enum LayerCommand {
        Hide(i32),
        SetColor(i32,[f32;4]),
        TweenColor(i32,[f32;4],f32),
        Show(i32),
        SetFill(i32,f32),
    }
    impl LayerTransition{
        pub fn commands(self)->Vec<LayerCommand>{
            let mut out=Vec::with_capacity(8);
            for index in self.hide.into_iter().flatten(){out.push(LayerCommand::Hide(index));}
            if self.tween_to_white{
                out.push(LayerCommand::SetColor(self.current,SOURCE_LAYER_BASE));
                out.push(LayerCommand::TweenColor(self.current,SOURCE_LAYER_WHITE,SOURCE_LAYER_TWEEN_SECONDS));
            }
            out.push(LayerCommand::Show(self.current));
            if let Some(index)=self.underlay{
                out.push(LayerCommand::SetColor(index,SOURCE_LAYER_BASE));
                out.push(LayerCommand::Show(index));
            }
            out.push(LayerCommand::SetFill(self.current,self.fill));
            out
        }
    }
    pub fn layer_transition(levels:HealthLevels,previous:f32,life:f32,actor_max:i32,value_channel:bool)->LayerTransition{
        let life=HealthLevels::clamp_displayed_life(life,actor_max);
        let old=levels.level_number(previous);
        let new=levels.level_number(life);
        let offset=if value_channel{1}else{2};
        let index=|level:i32|level*2-offset;
        LayerTransition{
            hide:[Some(index(old)),(old>=2).then(||index(old-1))],
            current:index(new),
            underlay:(new>=2).then(||index(new-1)),
            fill:levels.fill_at_level(life,new).clamp(0.,1.),
            tween_to_white:old!=new,
        }
    }

    // Audit 27: 0x3005350 and 0x30052a0. Keep native HP units;
    // 0.01 is a source threshold, not 1% of the Rust actor's maximum HP.
    pub const DAMAGE_THRESHOLD: f32 = 0.01;
    pub const SHORT_DELAY: f32 = 1.;
    pub const LONG_DELAY: f32 = 60.;
    // Audit 32, ELF literal 0xc67218 and battle setter 0x33c4a68.
    pub const INITIAL_RENDER_DIVISOR: u32 = 1;
    pub const ALTERNATE_RENDER_DIVISOR: u32 = 10;
    // Audit 69/70: original ELF literal 0xc66e7c, and static
    // initializer 0x33c736c..0x33c73b0 (+0x15c).
    pub const NATIVE_TIMEOUT_STEP:f32=f32::from_bits(0x3c888889);
    pub const NATIVE_TIMEOUT_LIMIT:f32=100.;
    pub const INTERVAL_ATTACK:i32=4;
    // 0x33c73b8 / 0x33c73e8, consumed by 0x34f6728.
    pub const ELIGIBILITY_DELAY_170:f32=4.;
    pub const ELIGIBILITY_DELAY_184:f32=2.;

    // CPPLNBDPBGM 0x34e7408: +141 current, +148 hold, +149 pending.
    #[derive(Clone,Copy,Debug,Default,PartialEq)]
    pub struct LifeMode {
        pub alternate:bool,
        pub hold:bool,
        pub pending:bool,
        pub elapsed:f32,
    }
    // Audit 67, 0x34eb120: the pending flag is set only after every
    // native gate passes. Unknown runtime predicates stay unknown; do
    // not substitute perk slowdown or normalized actor HP for them.
    #[derive(Clone,Copy,Debug,Default,PartialEq)]
    pub struct PendingLifeModeInput {
        pub controller_58_20:Option<bool>,
        pub fight_kind:Option<i32>,
        pub excluded_move:Option<bool>,
        pub fighter_3397e00:Option<bool>,
        pub move_kind:Option<i32>,
        pub target_life:Option<f32>,
        pub predicted_damage:Option<f32>,
        pub override_flag_1a:Option<bool>,
    }
    impl LifeMode {
        pub fn queue_from_native_hit(&mut self,input:PendingLifeModeInput)->bool{
            if input.controller_58_20!=Some(true)
                || !input.fight_kind.is_some_and(|kind|kind!=0)
                || input.excluded_move!=Some(false)
                || self.alternate || self.pending
                || input.fighter_3397e00!=Some(true)
                || input.move_kind!=Some(INTERVAL_ATTACK) {return false;}
            let (Some(life),Some(damage))=(input.target_life,input.predicted_damage) else{return false;};
            // FCMP; B.LS admits ordered life <= damage. Otherwise
            // the source checks the explicit override byte.
            if !(life<=damage) && input.override_flag_1a!=Some(true){return false;}
            self.pending=true;
            true
        }
        // 0x34eaf60: when alternate mode is active, end of a
        // kind-4 move requests normal mode, respecting the hold flag.
        pub fn finish_native_move(&mut self,move_kind:i32){
            if self.alternate && move_kind==INTERVAL_ATTACK {self.request(false,false);}
        }
        pub fn request(&mut self,enabled:bool,force:bool){
            if self.alternate==enabled {return;}
            self.alternate=enabled || (self.hold && !force);
            if self.alternate {self.pending=false;}
            self.elapsed=0.;
        }
        // Audit 68, 0x34ef388..0x34ef3f8: after the controller's
        // render phase, advance the alternate-mode timer, force normal
        // at the original threshold (even while held), or clear elapsed
        // in normal mode. Source literal and configured limit are inputs.
        pub fn advance_native_timeout(&mut self,step:f32,limit:f32){
            if !self.alternate {self.elapsed=0.;return;}
            self.elapsed+=step;
            if self.elapsed>=limit {self.request(false,true);}
        }
        // 0x34edec4 clears hold directly, then requests normal mode.
        pub fn clear_hold_and_request_normal(&mut self){
            self.hold=false;
            self.request(false,false);
        }
        // Audit 66, 0x34f0d0c: compare +0x148, store only on change,
        // then tail-call the mode setter with force=false.
        pub fn set_hold(&mut self,enabled:bool){
            if self.hold==enabled {return;}
            self.hold=enabled;
            self.request(enabled,false);
        }
        pub fn apply_pending(&mut self){
            if self.pending {self.request(true,false);}
        }
        pub fn divisor(self)->u32 {
            if self.alternate {ALTERNATE_RENDER_DIVISOR} else {INITIAL_RENDER_DIVISOR}
        }
    }

    // The eligibility coroutine has its own unscaled frame clock.
    // 0x34f67bc yields before counting; 0x34f6830 checks the threshold
    // before accumulation, and 0x34f6840/48 suspend accumulation.
    // Keep this separate from the 60 Hz render-controller timeout.
    #[derive(Clone,Copy,Debug,PartialEq)]
    pub struct EligibilityRecovery {
        pub elapsed:f32,
        pub duration:f32,
        first_resume:bool,
        pub complete:bool,
    }
    impl EligibilityRecovery {
        pub fn from_native_class(matches_170:bool)->Self{
            Self{elapsed:0.,duration:if matches_170{ELIGIBILITY_DELAY_170}else{ELIGIBILITY_DELAY_184},
                first_resume:true,complete:false}
        }
        // Returns true exactly once when the source would restore the
        // fighter's +0x308 eligibility flag and clear the coroutine.
        pub fn resume(&mut self,unscaled_delta:f32,controller_19:bool,alternate:bool)->bool{
            if self.complete{return false;}
            if self.first_resume {self.first_resume=false;return false;}
            if self.elapsed>=self.duration {
                self.complete=true;
                return true;
            }
            if !controller_19 && !alternate {self.elapsed+=unscaled_delta;}
            false
        }
    }

    #[derive(Clone, Copy, Debug, PartialEq)]
    pub struct LifeBar {
        pub value: Channel,
        pub hit: Channel,
        pub delay: f32,
    }
    impl LifeBar {
        pub fn new(health:f32)->Self {
            Self{value:Channel::new(health),hit:Channel::new(health),delay:0.}
        }
        // MAAMINLIICH compares against the previous target, not the
        // displayed value. Healing updates both targets and preserves delay.
        pub fn accept_life(&mut self,health:f32) {
            let change=health-self.value.target;
            if change>0. {
                self.value.set(health,DAMAGE_VALUE_STEPS);
                self.hit.set(health,DAMAGE_HIT_STEPS);
            } else if change<0. {
                self.value.set(health,DAMAGE_VALUE_STEPS);
                self.delay=if change.abs()<DAMAGE_THRESHOLD {SHORT_DELAY}else{LONG_DELAY};
            }
        }
        // Execute exactly one native Render invocation. The positive divisor
        // comes from the current battle mode (0x33c275c).
        // LockLifeUpdate stops sampling, not interpolation or countdown.
        pub fn render_step(&mut self,health:f32,locked:bool,divisor:u32) {
            assert!(divisor>0);
            if !locked {self.accept_life(health);}
            self.value.value_step();
            self.hit.hit_step();
            if self.delay>0. {
                self.delay+=-1./divisor as f32;
                if self.delay<=0. {
                    self.hit.set(self.value.target,DAMAGE_HIT_STEPS);
                }
            }
        }
    }

    // The original controller sets one shared static divisor (0x33c4a68);
    // neither PlayerLifeBar owns its own alternate-mode flags. Keep the
    // mode and round epoch at fight scope, even if a UI entity is replaced.
    #[derive(Clone,Copy,Debug,PartialEq)]
    pub struct BattleLifeClock {
        pub mode:LifeMode,
        last:Option<(u64,u32)>,
        last_finished:Option<u64>,
        // Source round initializer 0x34eba3c / 0x34ebb30 enables
        // both actor flags. These flags concern the cinematic eligibility,
        // never the ordinary attack-input admission.
        pub eligibility:[bool;2],
        pub recovery:Option<(usize,EligibilityRecovery)>,
    }
    impl Default for BattleLifeClock{
        fn default()->Self{
            Self{mode:LifeMode::default(),last:None,last_finished:None,
                 eligibility:[true;2],recovery:None}
        }
    }
    impl BattleLifeClock {
        pub fn begin_tick(&mut self,active:bool,tick:u64,remaining:u32)->u32{
            if !active {
                *self=Self::default();
                return self.mode.divisor();
            }
            if self.last.is_some_and(|(old,old_remaining)|tick<old||remaining>old_remaining){
                *self=Self::default();
            }
            self.last=Some((tick,remaining));
            self.mode.divisor()
        }
        // 0x34eb120 clears the selected actor flag before setting pending
        // and replacing the single stored eligibility coroutine. All
        // external source predicates are still required at this boundary.
        pub fn queue_native_attack(&mut self,side:usize,mut hit:PendingLifeModeInput,
                                   matches_class_170:bool)->bool{
            if side>=2 || !self.eligibility[side]{return false;}
            if hit.fighter_3397e00!=Some(true){return false;}
            hit.fighter_3397e00=Some(self.eligibility[side]);
            if !self.mode.queue_from_native_hit(hit){return false;}
            self.eligibility[side]=false;
            let mut recovery=EligibilityRecovery::from_native_class(matches_class_170);
            // Initial MoveNext yields WaitForEndOfFrame immediately.
            recovery.resume(0.,false,self.mode.alternate);
            self.recovery=Some((side,recovery));
            true
        }
        // 0x34ef208 / 0x34ef500: separate from event admission.
        pub fn apply_pending_at_controller_phase(&mut self){self.mode.apply_pending();}
        // 0x34f6728 uses unscaled presentation-frame delta; never infer
        // that delta from the physics tick or a slowdown multiplier.
        pub fn resume_eligibility_at_frame_end(&mut self,delta:f32,controller_19:bool)->Option<usize>{
            let (side,recovery)=self.recovery.as_mut()?;
            if !recovery.resume(delta,controller_19,self.mode.alternate){return None;}
            let side=*side;
            self.eligibility[side]=true;
            self.recovery=None;
            Some(side)
        }
        // Native timeout follows both bars' render phase, not each bar.
        // Deduplicate repeated observations of the same physical tick.
        pub fn finish_tick(&mut self,active:bool,tick:u64){
            if !active || self.last.map(|(t,_)|t)!=Some(tick)
                || self.last_finished==Some(tick){return;}
            self.mode.advance_native_timeout(NATIVE_TIMEOUT_STEP,NATIVE_TIMEOUT_LIMIT);
            self.last_finished=Some(tick);
        }
    }

    // The port stores Actor.hp in 0..100. Use its observed fixed-tick clock
    // and source normal divisor, not render FPS. Original alternate-mode
    // trigger and native cadence remain unverified on Android.
    #[derive(Clone, Copy, Debug, PartialEq)]
    pub struct LiveClock {
        pub bar: LifeBar,
        pub locked: bool,
        last: Option<(u64,u32)>,
        last_divisor:u32,
        source:Option<NativeLifeInit>,
    }
    impl LiveClock {
        pub fn new()->Self {Self{bar:LifeBar::new(100.),locked:false,last:None,last_divisor:INITIAL_RENDER_DIVISOR,source:None}}
        // Keep native samples in native units; a normalized actor sample
        // is not a valid substitute for actual source HP.
        pub fn from_native(source:NativeLifeInit)->Self{
            Self{bar:LifeBar::new(source.initial_life),source:Some(source),..Self::new()}
        }
        fn reset_observation(&mut self,hp:f32){
            let source=self.source;
            *self=Self::new();
            self.source=source;
            self.bar=LifeBar::new(hp);
        }
        fn clamp_sample(&self,hp:f32)->f32{
            match self.source{
                Some(source)=>HealthLevels::clamp_displayed_life(hp,source.maximum),
                None=>hp.clamp(0.,100.),
            }
        }
        pub fn sample(&mut self,active:bool,tick:u64,remaining:u32,hp:f32) {
            self.sample_with_divisor(active,tick,remaining,hp,INITIAL_RENDER_DIVISOR);
        }
        pub fn sample_with_divisor(&mut self,active:bool,tick:u64,remaining:u32,hp:f32,divisor:u32) {
            let hp=self.clamp_sample(hp);
            if !active {
                self.reset_observation(hp);
                return;
            }
            match self.last {
                None=>self.bar=LifeBar::new(hp),
                Some((old,old_remaining)) if tick<old||remaining>old_remaining=>{
                    self.reset_observation(hp);
                },
                Some((old,_)) if tick>old=>{
                    // Only the final tick has a new HP observation. Advance
                    // pending interpolation and delay without backdating damage
                    // or a newly observed mode change to unsampled ticks.
                    for _ in old+1..tick {
                        if self.bar.delay<=0. && self.bar.value.displayed==self.bar.value.target
                            && self.bar.hit.displayed==self.bar.hit.target {break;}
                        self.bar.render_step(hp,true,self.last_divisor);
                    }
                    self.bar.render_step(hp,self.locked,divisor);
                }
                _=>{}
            }
            self.last=Some((tick,remaining));
            self.last_divisor=divisor;
        }
        // Audit 67: 0x34f12f8 calls 0x34f2660(true) during result
        // handling. The port observes the result after core::tick, so
        // accept that tick's terminal HP before freezing new observations.
        // On a repeated tick, accept the final value without advancing
        // the render interpolation a second time.
        pub fn sample_round(&mut self,active:bool,tick:u64,remaining:u32,hp:f32,ended:bool){
            self.sample_round_with_divisor(active,tick,remaining,hp,ended,INITIAL_RENDER_DIVISOR);
        }
        pub fn sample_round_with_divisor(&mut self,active:bool,tick:u64,remaining:u32,hp:f32,ended:bool,divisor:u32){
            let same_tick=self.last.is_some_and(|(old,old_remaining)|old==tick && remaining<=old_remaining);
            self.sample_with_divisor(active,tick,remaining,hp,divisor);
            if active && ended && !self.locked {
                if same_tick {self.bar.accept_life(self.clamp_sample(hp));}
                self.set_life_lock(true);
            }
        }
        fn set_life_lock(&mut self,locked:bool){self.locked=locked;}
        pub fn layers(&self,levels:HealthLevels)->[(i32,f32);2] {
            [self.bar.value.displayed,self.bar.hit.displayed].map(|life|{
                let level=levels.level_number(life);
                (level,levels.fill_at_level(life,level).clamp(0.,1.))
            })
        }
        pub fn fractions(&self)->[f32;2] {
            // Live Actor.hp is normalized. Do not assign arbitrary layer
            // counts to fighters without original level metadata.
            let levels=self.source.map(NativeLifeInit::levels)
                .unwrap_or_else(||HealthLevels::from_source(1,100,100.));
            self.layers(levels).map(|(_,f)|f)
        }
    }
    // Audit 66: ViewerFight::SetLockLifeUpdate (0x315bb40) selects
    // the +0x58 screen on true and +0x60 on false. ScreenModel
    // (0x336c914) writes PlayerLifeBar+0xa8 if the bar exists.
    pub fn set_viewer_life_lock(bars:&mut [Option<&mut LiveClock>;2],first:bool,locked:bool){
        if let Some(bar)=bars[usize::from(!first)].as_deref_mut(){bar.set_life_lock(locked);}
    }
    // CPPLNBDPBGM 0x34f2660 dispatches true then false after its
    // PreFight and ViewerFight existence checks (audit 67). The guard
    // does not inspect the fight-kind discriminator.
    pub fn set_pair_life_lock(bars:&mut [Option<&mut LiveClock>;2],guard:bool,locked:bool){
        if !guard{return;}
        set_viewer_life_lock(bars,true,locked);
        set_viewer_life_lock(bars,false,locked);
    }

    // Outer clip shrinks but the nested image's screen width stays constant.
    // Avoid division by zero for a hidden empty layer.
    pub fn clip_widths(f:f32)->(f32,f32) {
        let f=f.clamp(0.,1.);
        if f<=0. {(0.,100.)}else{(100.*f,100./f)}
    }

    // 0x34fe840: the native method modifies stream vertices 0,4,5 only.
    // Unity-space coordinates; no mesh change for a stream of fewer than 6.
    // Angle is supplied in radians so the native degree conversion can be
    // byte-verified independently. UVs, colors and all other vertices stay.
    pub fn skew_triangle_stream(positions:&mut [[f32;2]],height:f32,radians:f32) {
        if positions.len()<6 {return;}
        let offset=height*radians.tan();
        for i in [0,4,5] {positions[i][0]-=offset;}
    }

    // Local horizontal Image fill with origin Right. This is the unclipped
    // image's normalized interval, not a rescaled texture or a skew mesh.
    // The right-side controller's own rotation is applied later by rendering.
    pub fn source_fill_interval(fraction:f32)->[f32;2] {
        [1.-fraction.clamp(0.,1.),1.]
    }

    #[cfg(test)]
    mod tests {
        use super::*;
        #[test]
        fn source_fill_checkpoints_keep_right_edge_and_original_width() {
            for (f,width) in [(0.,0.),(0.25,141.),(0.5,282.),(0.75,423.),(1.,564.)] {
                let [lo,hi]=source_fill_interval(f);
                assert_eq!(hi,1.);
                assert_eq!((hi-lo)*SOURCE_SIZE[0],width);
            }
        }
        #[test]
        fn native_damage_value_and_hit_are_separate_channels() {
            let mut value=Channel::new(1.);
            let mut hit=Channel::new(1.);
            value.set(0.5,DAMAGE_VALUE_STEPS);
            for _ in 0..DAMAGE_VALUE_STEPS {value.value_step();}
            assert_eq!(value.displayed,0.5);
            assert_eq!(hit.displayed,1.);
            hit.set(value.target,DAMAGE_HIT_STEPS);
            for _ in 0..DAMAGE_HIT_STEPS {hit.hit_step();}
            assert_eq!(hit.displayed,0.5);
        }
        #[test]
        fn level_boundaries_keep_full_segment_and_split_damage_channels(){
            let levels=HealthLevels::from_source(4,1000,1000.);
            for (hp,n) in [(0.,1),(249.99,1),(250.,1),(250.01,2),(500.,2),
                           (500.01,3),(750.,3),(750.01,4),(1000.,4),(1010.,4)] {
                assert_eq!(levels.level_number(hp),n);
            }
            let mut clock=LiveClock::new();
            clock.bar=LifeBar::new(750.);
            clock.bar.render_step(125.,false,1);
            for _ in 1..10 {clock.bar.render_step(0.,true,1);}
            assert_eq!(clock.layers(levels),[(1,0.5),(3,1.)]);
            for _ in 10..90 {clock.bar.render_step(0.,true,1);}
            assert_eq!(clock.layers(levels),[(1,0.5),(1,0.5)]);
            let fractional=HealthLevels::from_source(4,101,101.);
            assert_eq!(fractional.level_number(50.5),2);
            assert_eq!(fractional.level_number(50.51),3);
        }
        #[test]
        fn native_health_level_width_and_fallback() {
            let v=HealthLevels::from_source(4,1000,1000.);
            assert_eq!(v.width,250.);
            assert_eq!(v.fill_at_level(625.,3),0.5);
            assert_eq!(v.fill_at_level(750.,3),1.);
            assert_eq!(v.fill_at_level(0.,1),0.);
            let fallback=HealthLevels::from_source(0,0,120.);
            assert_eq!(fallback,HealthLevels{count:1,maximum:1,width:120.});
            assert_eq!(HealthLevels::from_source(-1,20,0.).width,1.);
        }
        #[test]
        fn native_health_display_clamp_uses_actor_maximum() {
            for (life,max,expected) in [(-3.,100,0.),(130.,100,100.),(50.,100,50.),(130.,0,130.)] {
                assert_eq!(HealthLevels::clamp_displayed_life(life,max),expected);
            }
        }
        #[test]
        fn source_live_base_rects_preserve_centered_anchor_and_zero_pivot() {
            let left=reference_rect(0);
            let right=reference_rect(1);
            assert!((left[0]*2730.-695.).abs()<0.001);
            assert!((left[1]*1536.-161.5).abs()<0.001);
            assert!((left[2]*2730.-564.).abs()<0.001);
            assert!((right[0]*2730.+right[2]*2730.-2035.0018).abs()<0.001);
            assert!((right[1]*1536.-161.5).abs()<0.001);
            assert!((right[3]*1536.-43.).abs()<0.001);
            assert!(right[2]<left[2]);
        }
        #[test]
        fn shader_inverse_matches_all_native_stream_vertices() {
            for side in 0..2 {
                let r=skewed_reference_rect(side);
                for f in [0.01,0.25,0.5,0.75,1.] {
                    let (p,uv)=filled_layer_stream(side,f).unwrap();
                    for i in 0..6 {
                        let x=((p[i][0]+1365.)/2730.-r[0])/r[2];
                        let y=((768.-p[i][1])/1536.-r[1])/r[3];
                        let recovered=shader_source_uv(side,[x,y]);
                        assert!((recovered[0]-uv[i][0]).abs()<2e-5,"{side} {f} {i}");
                        assert!((recovered[1]-(1.-uv[i][1])).abs()<2e-5);
                    }
                }
            }
        }
        #[test]
        fn source_projected_fill_preserves_pivot_and_uvs() {
            assert_eq!(layer_position(0,[0.,0.]),[-670.,585.,0.]);
            assert_eq!(layer_position(1,[0.,0.]),[670.00183,585.,SOURCE_ROOT_Z[1]]);
            for side in 0..2 {
                assert!(filled_layer_stream(side,0.).is_none());
                for f in [0.25,0.5,0.75,1.] {
                    let (p,uv)=filled_layer_stream(side,f).unwrap();
                    assert_eq!(uv[0],[1.-f,0.]);
                    assert_eq!(uv[2],[1.,1.]);
                    assert!(p.iter().flatten().all(|v|v.is_finite()));
                    assert_eq!(p[1][1]-p[0][1],43.);
                }
            }
            assert!(layer_position(1,[564.,0.])[2].abs()>6.);
        }
        #[test]
        fn live_clock_is_independent_of_presentation_rate() {
            let simulate=|fps:u32|{
                let mut live=LiveClock::new();
                live.sample(true,0,3600,100.);
                let mut trace=Vec::new();
                for tick in 1..=120_u64 {
                    let hp=if tick<10{100.}else if tick<30{65.}else{40.};
                    live.sample(true,tick,3600-tick as u32,hp);
                    // Extra presentation calls cannot advance the controller.
                    for _ in 0..(fps/60) {let _=live.fractions();}
                    if tick%2==0 {trace.push(live.fractions());}
                }
                trace
            };
            assert_eq!(simulate(30),simulate(60));
            assert_eq!(simulate(60),simulate(120));
            let trace=simulate(60);
            assert!(trace.iter().any(|f|f[0]<f[1]));
            assert_eq!(*trace.last().unwrap(),[0.4,0.4]);
        }
        #[test]
        fn mode_switch_hold_and_lock_keep_the_two_channels_independent(){
            let mut clock=LiveClock::new();
            let mut battle=BattleLifeClock::default();
            clock.sample_with_divisor(true,0,3600,100.,battle.begin_tick(true,0,3600));
            battle.mode.pending=true;
            battle.mode.apply_pending();
            assert!(!battle.mode.pending);
            assert_eq!(battle.mode.divisor(),10);
            clock.sample_with_divisor(true,1,3599,70.,battle.begin_tick(true,1,3599));
            assert_eq!(clock.bar.delay,60.-0.1);
            clock.locked=true;
            battle.mode.hold=true;
            battle.mode.request(false,false);
            assert_eq!(battle.mode.divisor(),10);
            clock.sample_with_divisor(true,10,3590,25.,battle.begin_tick(true,10,3590));
            assert_eq!(clock.bar.value.displayed,70.);
            assert_eq!(clock.bar.hit.displayed,100.);
            assert!((clock.bar.delay-59.).abs()<0.001);
            battle.mode.request(false,true);
            assert_eq!(battle.mode.divisor(),1);
            clock.sample_with_divisor(true,11,3589,25.,battle.begin_tick(true,11,3589));
            assert!((clock.bar.delay-58.).abs()<0.001);
            clock.locked=false;
            clock.sample_with_divisor(true,12,3588,25.,battle.begin_tick(true,12,3588));
            assert_eq!(clock.bar.value.target,25.);
            assert_eq!(clock.bar.delay,59.);
            battle.mode.request(true,false);
            clock.locked=true;
            clock.sample_with_divisor(true,0,3600,100.,battle.begin_tick(true,0,3600));
            assert_eq!(battle.mode,LifeMode::default());
            assert!(!clock.locked);
        }
        #[test]
        fn shared_battle_divisor_synchronizes_both_bars_and_resets_once(){
            let mut battle=BattleLifeClock::default();
            let mut bars=[LiveClock::new(),LiveClock::new()];
            let divisor=battle.begin_tick(true,0,3600);
            for bar in &mut bars{bar.sample_round_with_divisor(true,0,3600,100.,false,divisor);}
            battle.mode.request(true,false);
            let divisor=battle.begin_tick(true,1,3599);
            assert_eq!(divisor,10);
            bars[0].sample_round_with_divisor(true,1,3599,70.,false,divisor);
            bars[1].sample_round_with_divisor(true,1,3599,80.,false,divisor);
            assert_eq!(bars[0].bar.delay,bars[1].bar.delay);
            assert_eq!(bars[0].bar.delay,59.9);
            bars[0].locked=true;
            let divisor=battle.begin_tick(true,2,3598);
            bars[0].sample_round_with_divisor(true,2,3598,50.,false,divisor);
            bars[1].sample_round_with_divisor(true,2,3598,50.,false,divisor);
            assert_eq!(bars[0].bar.value.target,70.);
            assert_eq!(bars[1].bar.value.target,50.);
            let divisor=battle.begin_tick(true,3,3600);
            assert_eq!(divisor,1);
            for bar in &mut bars{
                bar.sample_round_with_divisor(true,3,3600,100.,false,divisor);
                assert!(!bar.locked);
                assert_eq!(bar.fractions(),[1.,1.]);
            }
            assert_eq!(battle.mode,LifeMode::default());
            battle.mode.set_hold(true);
            assert_eq!(battle.begin_tick(false,3,3600),1);
            assert_eq!(battle.mode,LifeMode::default());
        }
        #[test]
        fn native_layer_color_commands_follow_source_order(){
            let levels=HealthLevels::from_source(3,300,300.);
            let commands=layer_transition(levels,300.,175.,300,true).commands();
            assert_eq!(commands,vec![
                LayerCommand::Hide(5),LayerCommand::Hide(3),
                LayerCommand::SetColor(3,SOURCE_LAYER_BASE),
                LayerCommand::TweenColor(3,[1.;4],1.),
                LayerCommand::Show(3),LayerCommand::SetColor(1,SOURCE_LAYER_BASE),
                LayerCommand::Show(1),LayerCommand::SetFill(3,0.75)]);
            assert_eq!(SOURCE_LAYER_BASE[0].to_bits(),0x3f34b4b5);
            let unchanged=layer_transition(levels,175.,160.,300,true).commands();
            assert!(!unchanged.iter().any(|c|matches!(c,LayerCommand::TweenColor(..))));
            assert_eq!(native_layer_sprites(0).hit,"FightUI.HealthBar_Hit");
            assert_eq!(native_layer_sprites(1).positive_count_value,"FightUI.HealthBarBlue_Full");
        }
        #[test]
        fn native_actor_setter_distinguishes_bound_from_hud_max(){
            assert_eq!(native_actor_life_set(500.,300.,false),300.);
            assert_eq!(native_actor_life_set(-1.,300.,false),0.);
            assert_eq!(native_actor_life_set(175.,300.,false),175.);
            assert_eq!(native_actor_life_set(175.,300.,true),300.);
        }
        #[test]
        fn native_constructor_preserves_integer_division_and_layer_disable(){
            let init=NativeLifeInit::from_controller(true,4,1001,4,None).unwrap();
            assert_eq!(init.layer_count,-1);
            assert_eq!(init.initial_life,250.);
            assert_eq!(init.levels().count,1);
            assert_eq!(init.levels().width,250.);
            assert_eq!(NativeLifeInit::from_controller(true,4,1001,0,None).unwrap().initial_life,0.);
            let normal=NativeLifeInit::from_controller(false,4,1001,4,Some(900.)).unwrap();
            assert_eq!(normal.layer_count,4);
            assert_eq!(normal.levels().width,250.25);
            assert!(NativeLifeInit::from_controller(false,4,1001,4,None).is_none());
        }
        #[test]
        fn native_clock_keeps_absolute_hp_and_metadata_through_round_reset(){
            let init=NativeLifeInit::from_controller(false,3,300,1,Some(300.)).unwrap();
            let mut clock=LiveClock::from_native(init);
            clock.sample_round(true,0,3600,300.,false);
            clock.sample_round(true,1,3599,175.,false);
            assert_eq!(clock.bar.value.target,175.);
            assert_eq!(clock.layers(init.levels()),[(3,0.875),(3,1.)]);
            // Native value channel interpolates for ten Render calls.
            for tick in 2..=10 {clock.sample_round(true,tick,3600-tick as u32,175.,false);}
            assert_eq!(clock.layers(init.levels()),[(2,0.75),(3,1.)]);
            clock.sample_round(true,10,3590,150.,true);
            assert_eq!(clock.bar.value.target,150.);
            assert!(clock.locked);
            clock.sample_round(true,11,3600,300.,false);
            assert!(!clock.locked);
            assert_eq!(clock.source,Some(init));
            assert_eq!(clock.bar.value.target,300.);
            assert_eq!(clock.fractions(),[1.,1.]);
        }
        #[test]
        fn source_event_controller_separates_admission_activation_and_recovery(){
            let mut battle=BattleLifeClock::default();
            battle.begin_tick(true,0,3600);
            let hit=PendingLifeModeInput{controller_58_20:Some(true),fight_kind:Some(2),
                excluded_move:Some(false),fighter_3397e00:Some(true),move_kind:Some(INTERVAL_ATTACK),
                target_life:Some(40.),predicted_damage:Some(50.),override_flag_1a:Some(false)};
            assert!(!battle.queue_native_attack(2,hit,false));
            assert!(battle.queue_native_attack(0,hit,false));
            assert_eq!(battle.eligibility,[false,true]);
            assert!(battle.mode.pending && !battle.mode.alternate);
            assert!(!battle.queue_native_attack(1,hit,true));
            battle.apply_pending_at_controller_phase();
            assert_eq!(battle.mode.divisor(),10);
            assert_eq!(battle.resume_eligibility_at_frame_end(10.,false),None);
            battle.mode.finish_native_move(INTERVAL_ATTACK);
            assert_eq!(battle.mode.divisor(),1);
            assert!(!battle.queue_native_attack(0,hit,false));
            assert_eq!(battle.resume_eligibility_at_frame_end(2.,true),None);
            assert_eq!(battle.resume_eligibility_at_frame_end(2.,false),None);
            assert_eq!(battle.resume_eligibility_at_frame_end(0.,false),Some(0));
            assert_eq!(battle.eligibility,[true,true]);
            assert!(battle.recovery.is_none());
            assert!(battle.queue_native_attack(1,hit,true));
            battle.begin_tick(true,1,3600);
            battle.begin_tick(true,2,3599);
            battle.begin_tick(true,3,3600);
            assert_eq!(battle.eligibility,[true,true]);
            assert!(battle.recovery.is_none() && !battle.mode.pending);
        }
        #[test]
        fn sparse_clock_does_not_backdate_new_divisor_to_unsampled_ticks(){
            let mut dense=LiveClock::new();
            let mut sparse=LiveClock::new();
            for bar in [&mut dense,&mut sparse]{
                bar.sample_with_divisor(true,0,3600,100.,1);
                bar.sample_with_divisor(true,1,3599,70.,1);
            }
            for tick in 2..10 {dense.sample_with_divisor(true,tick,3600-tick as u32,70.,1);}
            dense.sample_with_divisor(true,10,3590,70.,10);
            sparse.sample_with_divisor(true,10,3590,70.,10);
            assert_eq!(dense,sparse);
            assert!((sparse.bar.delay-50.9).abs()<0.001);
        }
        #[test]
        fn shared_timeout_advances_once_after_both_bars_and_preserves_hold(){
            let mut battle=BattleLifeClock::default();
            battle.begin_tick(true,0,3600);
            battle.mode.set_hold(true);
            battle.mode.elapsed=99.99;
            assert_eq!(battle.begin_tick(true,1,3599),10);
            battle.finish_tick(true,1);
            assert_eq!(battle.mode.divisor(),1);
            assert!(battle.mode.hold);
            assert_eq!(battle.mode.elapsed,0.);
            battle.mode.request(true,false);
            battle.finish_tick(true,1);
            assert_eq!(battle.mode.elapsed,0.);
            battle.begin_tick(true,2,3598);
            battle.finish_tick(true,2);
            assert_eq!(battle.mode.elapsed,NATIVE_TIMEOUT_STEP);
            battle.finish_tick(true,2);
            assert_eq!(battle.mode.elapsed,NATIVE_TIMEOUT_STEP);
            battle.begin_tick(true,3,3600);
            battle.finish_tick(true,3);
            assert_eq!(battle.mode,LifeMode::default());
        }
        #[test]
        fn native_eligibility_coroutine_waits_and_pauses_in_both_source_states(){
            for (class,duration) in [(true,4.),(false,2.)]{
                let mut recovery=EligibilityRecovery::from_native_class(class);
                assert_eq!(recovery.duration,duration);
                assert!(!recovery.resume(1.,false,false));
                assert_eq!(recovery.elapsed,0.);
                assert!(!recovery.resume(1.,true,false));
                assert!(!recovery.resume(1.,false,true));
                assert_eq!(recovery.elapsed,0.);
                assert!(!recovery.resume(duration,false,false));
                assert_eq!(recovery.elapsed,duration);
                assert!(recovery.resume(0.,false,false));
                assert!(recovery.complete);
                assert!(!recovery.resume(10.,false,false));
            }
        }
        #[test]
        fn native_timeout_forces_normal_even_when_hold_is_set(){
            let mut mode=LifeMode::default();
            mode.set_hold(true);
            mode.advance_native_timeout(0.25,0.5);
            assert_eq!(mode.elapsed,0.25);
            mode.request(true,false);
            assert_eq!(mode.elapsed,0.25);
            mode.advance_native_timeout(0.25,0.5);
            assert!(!mode.alternate && mode.hold);
            assert_eq!(mode.divisor(),1);
            assert_eq!(mode.elapsed,0.);
            mode.clear_hold_and_request_normal();
            assert!(!mode.hold);
        }
        #[test]
        fn native_timeout_resets_on_mode_setter_path_but_not_early_return(){
            let mut mode=LifeMode::default();
            mode.set_hold(true);
            mode.advance_native_timeout(0.25,1.);
            mode.request(false,false);
            assert!(mode.alternate && mode.hold);
            assert_eq!(mode.elapsed,0.);
            mode.advance_native_timeout(0.25,1.);
            mode.clear_hold_and_request_normal();
            assert!(!mode.alternate && !mode.hold);
            assert_eq!(mode.elapsed,0.);
        }
        #[test]
        fn native_multi_level_channels_select_distinct_indices_and_underlay(){
            let levels=HealthLevels::from_source(3,300,300.);
            let value=layer_transition(levels,300.,175.,300,true);
            assert_eq!(value.hide,[Some(5),Some(3)]);
            assert_eq!(value.current,3);
            assert_eq!(value.underlay,Some(1));
            assert_eq!(value.fill,0.75);
            assert!(value.tween_to_white);
            let hit=layer_transition(levels,300.,175.,300,false);
            assert_eq!(hit.hide,[Some(4),Some(2)]);
            assert_eq!(hit.current,2);
            assert_eq!(hit.underlay,Some(0));
            assert_eq!(hit.fill,0.75);
            let boundary=layer_transition(levels,175.,100.,300,true);
            assert_eq!(boundary.current,1);
            assert_eq!(boundary.underlay,None);
            assert_eq!(boundary.fill,1.);
            assert!(boundary.tween_to_white);
            let same=layer_transition(levels,100.,0.,300,true);
            assert_eq!(same.hide,[Some(1),None]);
            assert_eq!(same.current,1);
            assert_eq!(same.fill,0.);
            assert!(!same.tween_to_white);
            let heal=layer_transition(levels,0.,400.,300,false);
            assert_eq!(heal.current,4);
            assert_eq!(heal.fill,1.);
            assert!(heal.tween_to_white);
        }
        #[test]
        fn native_pending_hit_requires_all_gates_and_preserves_deferred_activation(){
            let valid=PendingLifeModeInput{controller_58_20:Some(true),fight_kind:Some(2),
                excluded_move:Some(false),fighter_3397e00:Some(true),move_kind:Some(4),
                target_life:Some(40.),predicted_damage:Some(40.),override_flag_1a:Some(false)};
            let rejected=[
                PendingLifeModeInput{controller_58_20:None,..valid},
                PendingLifeModeInput{controller_58_20:Some(false),..valid},
                PendingLifeModeInput{fight_kind:Some(0),..valid},
                PendingLifeModeInput{excluded_move:Some(true),..valid},
                PendingLifeModeInput{fighter_3397e00:Some(false),..valid},
                PendingLifeModeInput{move_kind:Some(3),..valid},
                PendingLifeModeInput{target_life:None,..valid},
                PendingLifeModeInput{predicted_damage:Some(39.),..valid},
                PendingLifeModeInput{predicted_damage:Some(f32::NAN),..valid},
            ];
            let mut mode=LifeMode::default();
            for hit in rejected{assert!(!mode.queue_from_native_hit(hit));assert!(!mode.pending);}
            assert!(mode.queue_from_native_hit(valid));
            assert!(mode.pending && !mode.alternate);
            assert_eq!(mode.divisor(),1);
            assert!(!mode.queue_from_native_hit(valid));
            mode.apply_pending();
            assert!(mode.alternate && !mode.pending);
            assert_eq!(mode.divisor(),10);
            assert!(!mode.queue_from_native_hit(valid));
            mode.finish_native_move(3);
            assert!(mode.alternate);
            mode.finish_native_move(4);
            assert_eq!(mode.divisor(),1);
        }
        #[test]
        fn native_pending_override_and_move_end_respect_hold(){
            let mut mode=LifeMode::default();
            let input=PendingLifeModeInput{controller_58_20:Some(true),fight_kind:Some(10),
                excluded_move:Some(false),fighter_3397e00:Some(true),move_kind:Some(4),
                target_life:Some(90.),predicted_damage:Some(10.),override_flag_1a:Some(true)};
            assert!(mode.queue_from_native_hit(input));
            mode.apply_pending();
            mode.set_hold(true);
            mode.finish_native_move(4);
            assert!(mode.alternate && mode.hold);
            mode.set_hold(false);
            assert!(!mode.alternate && !mode.hold);
        }
        #[test]
        fn native_hold_setter_changes_mode_only_on_edge(){
            let mut mode=LifeMode::default();
            mode.pending=true;
            mode.set_hold(false);
            assert!(mode.pending);
            assert_eq!(mode.divisor(),1);
            mode.set_hold(true);
            assert!(mode.hold && mode.alternate && !mode.pending);
            assert_eq!(mode.divisor(),10);
            mode.request(false,false);
            assert_eq!(mode.divisor(),10);
            mode.set_hold(false);
            assert!(!mode.hold && !mode.alternate);
            assert_eq!(mode.divisor(),1);
        }
        #[test]
        fn native_hold_repeat_does_not_override_forced_mode(){
            let mut mode=LifeMode::default();
            mode.set_hold(true);
            mode.request(false,true);
            assert!(mode.hold && !mode.alternate);
            mode.pending=true;
            mode.set_hold(true);
            assert!(mode.hold && !mode.alternate && mode.pending);
            mode.set_hold(false);
            assert!(!mode.hold && !mode.alternate && mode.pending);
            mode.apply_pending();
            assert!(mode.alternate && !mode.pending);
        }
        #[test]
        fn native_viewer_lock_routes_to_selected_side_and_skips_missing_bar(){
            let mut first=LiveClock::new();
            let mut second=LiveClock::new();
            set_viewer_life_lock(&mut [Some(&mut first),Some(&mut second)],true,true);
            assert!(first.locked && !second.locked);
            set_viewer_life_lock(&mut [Some(&mut first),Some(&mut second)],false,true);
            assert!(first.locked && second.locked);
            set_viewer_life_lock(&mut [Some(&mut first),None],false,false);
            assert!(first.locked);
            set_viewer_life_lock(&mut [Some(&mut first),None],true,false);
            assert!(!first.locked && second.locked);
        }
        #[test]
        fn native_pair_lock_obeys_guard_and_preserves_channel_animation(){
            let mut first=LiveClock::new();
            let mut second=LiveClock::new();
            first.sample(true,0,3600,100.);
            second.sample(true,0,3600,100.);
            first.sample(true,1,3599,70.);
            second.sample(true,1,3599,80.);
            set_pair_life_lock(&mut [Some(&mut first),Some(&mut second)],false,true);
            assert!(!first.locked && !second.locked);
            set_pair_life_lock(&mut [Some(&mut first),Some(&mut second)],true,true);
            assert!(first.locked && second.locked);
            first.sample(true,10,3590,20.);
            second.sample(true,10,3590,30.);
            assert_eq!(first.bar.value.displayed,70.);
            assert_eq!(second.bar.value.displayed,80.);
            assert_eq!(first.bar.delay,50.);
            assert_eq!(second.bar.delay,50.);
            set_pair_life_lock(&mut [Some(&mut first),Some(&mut second)],false,false);
            assert!(first.locked && second.locked);
            set_pair_life_lock(&mut [Some(&mut first),Some(&mut second)],true,false);
            first.sample(true,11,3589,20.);
            second.sample(true,11,3589,30.);
            assert_eq!(first.bar.value.target,20.);
            assert_eq!(second.bar.value.target,30.);
        }
        #[test]
        fn live_round_result_accepts_terminal_hp_then_locks_until_reset(){
            let mut first=LiveClock::new();
            let mut second=LiveClock::new();
            first.sample_round(true,0,3600,100.,false);
            second.sample_round(true,0,3600,100.,false);
            first.sample_round(true,1,3599,70.,false);
            second.sample_round(true,1,3599,90.,false);
            first.sample_round(true,2,3598,0.,true);
            second.sample_round(true,2,3598,90.,true);
            assert!(first.locked && second.locked);
            assert_eq!(first.bar.value.target,0.);
            assert_eq!(second.bar.value.target,90.);
            first.sample_round(true,20,3598,100.,true);
            second.sample_round(true,20,3598,100.,true);
            assert_eq!(first.bar.value.displayed,0.);
            assert_eq!(second.bar.value.displayed,90.);
            assert!(first.bar.delay<59.);
            first.sample_round(true,21,3600,100.,false);
            second.sample_round(true,21,3600,100.,false);
            assert!(!first.locked && !second.locked);
            assert_eq!(first.fractions(),[1.,1.]);
            assert_eq!(second.fractions(),[1.,1.]);
        }
        #[test]
        fn live_round_result_on_same_tick_preserves_final_damage_without_double_step(){
            let mut live=LiveClock::new();
            live.sample_round(true,0,3600,100.,false);
            live.sample_round(true,1,3599,80.,false);
            let displayed=live.bar.value.displayed;
            live.sample_round(true,1,3599,0.,true);
            assert!(live.locked);
            assert_eq!(live.bar.value.target,0.);
            assert_eq!(live.bar.value.displayed,displayed);
            assert_eq!(live.bar.delay,LONG_DELAY);
            let snapshot=live;
            live.sample_round(true,1,3599,50.,true);
            assert_eq!(live,snapshot);
            live.sample_round(false,1,3599,0.,true);
            assert!(!live.locked);
        }
        #[test]
        fn live_clock_catches_up_without_backdating_new_damage() {
            let mut reference=LiveClock::new();
            let mut sparse=LiveClock::new();
            for tick in 0..=210u64 {
                let hp=match tick {0=>100.,1..=64=>70.,65..=90=>45.,_=>63.};
                let remaining=3600-tick as u32;
                reference.sample(true,tick,remaining,hp);
                if [0,1,3,10,59,61,65,68,90,91,117,125,155,210].contains(&tick){
                    sparse.sample(true,tick,remaining,hp);
                    assert_eq!(sparse,reference,"tick={tick}");
                    sparse.sample(true,tick,remaining,hp);
                    assert_eq!(sparse,reference);
                }
            }
            sparse.sample(true,1_000_000,1,20.);
            assert_eq!(sparse.bar.delay,LONG_DELAY-1.);
            assert_eq!(sparse.bar.value.remaining,DAMAGE_VALUE_STEPS-1);
        }
        #[test]
        fn live_clock_deduplicates_ticks_and_resets_rounds() {
            let mut live=LiveClock::new();
            live.sample(true,0,3600,100.);
            live.sample(true,1,3599,50.);
            let first=live;
            live.sample(true,1,3599,50.);
            assert_eq!(live,first);
            live.sample(true,2,3600,100.);
            assert_eq!(live.fractions(),[1.,1.]);
            live.sample(false,2,3600,0.);
            live.sample(true,0,3600,100.);
            assert_eq!(live.fractions(),[1.,1.]);
        }
        #[test]
        fn clipped_image_stays_at_full_original_width() {
            for f in [0.25,0.5,0.75,1.] {
                let (outer,inner)=clip_widths(f);
                assert!((outer*inner/100.-100.).abs()<1e-4);
            }
            assert_eq!(clip_widths(0.),(0.,100.));
        }
        #[test]
        fn source_clock_modes_count_down_without_changing_channel_steps() {
            for divisor in [INITIAL_RENDER_DIVISOR,ALTERNATE_RENDER_DIVISOR] {
                let mut b=LifeBar::new(1.);
                b.accept_life(0.5);
                b.render_step(0.5,true,divisor);
                assert!((b.delay-(LONG_DELAY-1./divisor as f32)).abs()<1e-5);
                for _ in 1..DAMAGE_VALUE_STEPS {b.render_step(0.5,true,divisor);}
                assert_eq!(b.value.displayed,0.5);
                assert_eq!(b.hit.displayed,1.);
                let mut calls=DAMAGE_VALUE_STEPS;
                while b.delay>0. {
                    b.render_step(0.5,true,divisor);
                    calls+=1;
                    assert!(calls<=60*divisor as i32+1);
                }
                // Native uses float accumulation; allow its one-step drift.
                assert!((calls-60*divisor as i32).abs()<=1);
                assert_eq!(b.hit.remaining,DAMAGE_HIT_STEPS);
                for _ in 0..DAMAGE_HIT_STEPS {b.render_step(0.5,true,divisor);}
                assert_eq!(b.hit.displayed,0.5);
            }
        }
        #[test]
        fn native_delay_selects_by_damage_not_displayed_life() {
            let mut b=LifeBar::new(1.);
            b.accept_life(0.995);
            assert_eq!(b.delay,SHORT_DELAY);
            b.accept_life(0.9);
            assert_eq!(b.delay,LONG_DELAY);
            assert_eq!(b.hit.target,1.);
            assert_eq!(b.value.target,0.9);
        }
        #[test]
        fn native_expiry_schedules_hit_after_interpolation() {
            let mut b=LifeBar::new(1.);
            b.accept_life(0.995);
            b.render_step(0.995,false,1);
            assert_eq!(b.delay,0.);
            assert_eq!(b.hit.displayed,1.);
            assert_eq!(b.hit.remaining,DAMAGE_HIT_STEPS);
            b.render_step(0.5,true,1);
            assert_eq!(b.value.target,0.995);
            assert!(b.hit.displayed<1.);
            assert_eq!(b.hit.remaining,29);
        }
        #[test]
        fn native_healing_and_repeated_damage_preserve_source_order() {
            let mut b=LifeBar::new(1.);
            b.render_step(0.5,false,60);
            b.render_step(0.3,false,60);
            assert_eq!(b.value.target,0.3);
            assert_eq!(b.hit.target,1.);
            let delay=b.delay;
            b.accept_life(0.8);
            assert_eq!(b.delay,delay);
            assert_eq!(b.value.target,0.8);
            assert_eq!(b.hit.target,0.8);
            assert_eq!(b.value.remaining,10);
            assert_eq!(b.hit.remaining,30);
        }
        #[test]
        fn skew_changes_only_source_triangle_stream_indices() {
            let mut verts=[[10.,20.];6];
            skew_triangle_stream(&mut verts,43.,25_f32.to_radians());
            for i in 0..6 {
                let x=if [0,4,5].contains(&i){10.-43.*25_f32.to_radians().tan()}else{10.};
                assert!((verts[i][0]-x).abs()<1e-5);
                assert_eq!(verts[i][1],20.);
            }
            let mut short=[[10.,20.];5];
            skew_triangle_stream(&mut short,43.,25_f32.to_radians());
            assert_eq!(short,[[10.,20.];5]);
        }
        #[test]
        fn native_retarget_uses_current_displayed_value() {
            let mut c=Channel::new(1.);
            c.set(0.5,10);
            c.value_step();
            assert!((c.displayed-0.95).abs()<1e-6);
            c.set(0.25,10);
            c.value_step();
            assert!((c.displayed-0.88).abs()<1e-6);
            for _ in 0..9{c.value_step();}
            assert_eq!(c.displayed,0.25);
            c.set(1.,0);
            assert_eq!(c.displayed,1.);
        }
    }
}

pub(crate) mod original_perks {
    // Audits 39–43. RectTransforms 94/77, ActivePerkItemContainer scale .5.
    pub const COUNT:usize=30;
    // PERK_MAGMA_VOLCANO_SET: AreaEnter(Me) lists armor, damage, crit;
    // AreaEnter(Enemy) owns the vulnerability icon. Preserve the combat
    // predicates and fall back per missing sprite, without double labels.
    pub fn register_zone(effects:&mut [Effect;COUNT],badges:&mut Badges,available:[bool;4]){
        let flags=[&mut badges.zone_guard,&mut badges.zone_strike,
                   &mut badges.zone_critical,&mut badges.zone_exposed];
        for (i,flag) in flags.into_iter().enumerate(){
            effects[26+i]=Effect::persistent(available[i] && *flag);
            if available[i] {*flag=false;}
        }
    }
    // Only aliases targeted by ApplyModEffect Type=Stack need a text entity.
    pub fn numbered(index:usize)->bool {matches!(index,11|14|15|17|18|23)}
    // Audit 45: ShowExpiration on the actual ModIcon definitions used by
    // these combat states, not unrelated effects sharing an atlas alias.
    const SHOW_EXPIRATION:[bool;COUNT]=[
        true,true,true,true,true,true,true,true,true,true,true,
        true,false,true,true,true,true,true,false,true,true,true,false,false,true,true,
        false,false,false,false,
    ];
    // Audit 45, internalSettings.xml/PerkIcons: RowCapacity=5,
    // Spacing X=60 Y=60. Native model uses Stack containers (audit 44).
    // RowCapacity is serialized, but 0x35330c0..0x3533164 advances a
    // single X cursor. 0x301550c preserves local Y during movement.
    const CAPACITY:usize=5;
    const SPACING_X:f32=60.;
    const SPACING_Y:f32=60.;
    const PITCH:f32=SPACING_X+190.*0.5*0.5;
    const ROW_PITCH:f32=SPACING_Y+190.*0.5*0.5;
    const FADE_IN:u8=60;
    const FADE_OUT:u8=30;
    const PULSE_IN:u8=15;
    const PULSE_OUT:u8=30;
    const PULSE_EXTRA:f32=1.75-1.;
    const PULSE_ACCEL_IN:f32=1.;
    const PULSE_ACCEL_OUT:f32=0.;
    pub const EXPIRATION_OPACITY:f32=0.5;
    pub const FONT_SCALE:f32=50.;
    // 0x30154a0: move the container in local X before rendering its items.
    // 0x3532ff8: after deletion, compute next targets from actual rect width
    // times local scale times .5, plus the model's X spacing.
    fn native_container_step(x:f32,target:f32)->f32 {
        if x==target {return x;}
        let next=x+if target<x {-10.}else{10.};
        if (target<x)!=(target>=next) {next}else{target}
    }
    #[cfg(test)]
    #[test]
    fn original_xml_perk_config_matches_live_constants(){
        assert_eq!((CAPACITY,SPACING_X,SPACING_Y),(5,60.,60.));
        assert_eq!((FADE_IN,FADE_OUT,PULSE_IN,PULSE_OUT),(60,30,15,30));
        assert_eq!((PULSE_EXTRA,EXPIRATION_OPACITY,FONT_SCALE),(0.75,0.5,50.));
        assert_eq!((PITCH,ROW_PITCH),(107.5,107.5));
    }
    // ActivePerkItem.CompareTo 0x2fe2a78/0x2fe2a98:
    // load the descriptor's current and total frame fields as signed i32.
    // ARM64 SUB w uses wrapping 32-bit arithmetic.
    fn native_remaining(current:i32,total:i32)->i32 {
        total.wrapping_sub(current)
    }
    mod native_container {
        #[derive(Debug)]
        pub struct Member {
            pub id:usize,pub current:i32,pub total:i32,pub pulse:super::Pulse,
        }
        #[derive(Debug,Default)]
        pub struct Container {
            pub key:String,pub items:Vec<Member>,pub x:f32,pub target:f32,
            pub rect_width:f32,pub local_scale:f32,
        }
        #[derive(Debug,Default)]
        pub struct Model {pub containers:Vec<Container>}
        impl Model {
            // 0x353262c: only a nonempty Stack string searches the existing
            // list. Otherwise append a new container. Width is supplied by
            // the actual item RectTransform as in 0x301586c.
            pub fn add(&mut self,key:&str,id:usize,remaining:i32,width:f32,scale:f32){
                let found=if key.is_empty(){None}else{
                    self.containers.iter().position(|c|c.key==key)
                };
                let idx=found.unwrap_or_else(||{
                    self.containers.push(Container{key:key.to_owned(),local_scale:scale,..Default::default()});
                    self.containers.len()-1
                });
                let c=&mut self.containers[idx];
                // 0x3015914 resets the new item's PulseCount. CompareTo
                // (0x2fe2a08) compares total minus current frames. Sort
                // on insertion, then 0x30159c0 increments the last member.
                // Equal-key ordering in the original List.Sort is unverified.
                c.items.push(Member{id,current:0,total:remaining,pulse:super::Pulse::default()});
                c.items.sort_by_key(|item|super::native_remaining(item.current,item.total));
                if let Some(last)=c.items.last_mut(){
                    last.pulse.pending=last.pulse.pending.saturating_add(1);
                }
                c.rect_width=width;
            }
            // Descriptors remain mutable throughout the effect lifetime.
            // CompareTo rereads those fields on insertion; do not cache the
            // remaining duration or reorder the list merely on a timer update.
            pub fn update_timer(&mut self,id:usize,current:i32,total:i32)->bool {
                for c in &mut self.containers {
                    if let Some(item)=c.items.iter_mut().find(|i|i.id==id) {
                        item.current=current;item.total=total;
                        return true;
                    }
                }
                false
            }
            // 0x3533220: render containers, remove deleted items/empty
            // containers, then recompute FinishPosX for the next render.
            pub fn render(&mut self,deleted:&[usize],spacing:f32){
                for c in &mut self.containers {
                    c.x=super::native_container_step(c.x,c.target);
                    for item in &mut c.items {item.pulse.advance(0);}
                    c.items.retain(|item|!deleted.contains(&item.id));
                }
                self.containers.retain(|c|!c.items.is_empty());
                let mut x=0.;
                for c in &mut self.containers {
                    c.target=x;
                    x+=spacing;
                    x+=c.rect_width*c.local_scale*0.5;
                }
            }
        }
        #[test]
        fn add_sorts_by_remaining_and_pulses_only_the_last_member(){
            let mut m=Model::default();
            m.add("shared",1,300,190.,0.5);
            m.add("shared",2,60,190.,0.5);
            m.add("shared",3,180,190.,0.5);
            m.add("other",4,600,190.,0.5);
            let c=&m.containers[0];
            assert_eq!(c.items.iter().map(|i|i.id).collect::<Vec<_>>(),[2,3,1]);
            assert_eq!(c.items.iter().map(|i|i.pulse.pending).collect::<Vec<_>>(),[0,0,3]);
            assert_eq!(m.containers[1].items[0].pulse.pending,1);
            m.render(&[],60.);
            assert_eq!(m.containers[0].items[2].pulse.extra,0.75);
            assert_eq!(m.containers[0].items[0].pulse.extra,0.);
            // Removing the final member does not enqueue a new pulse.
            m.render(&[1],60.);
            assert_eq!(m.containers[0].items.len(),2);
            assert!(m.containers[0].items.iter().all(|i|i.pulse.pending==0));
            m.add("shared",5,240,190.,0.5);
            assert_eq!(m.containers[0].items.last().unwrap().id,5);
            assert_eq!(m.containers[0].items.last().unwrap().pulse.pending,1);
        }
        #[test]
        fn insertion_reads_mutable_descriptor_timers_and_does_not_sort_on_refresh(){
            let mut m=Model::default();
            m.add("shared",1,100,190.,0.5);
            m.add("shared",2,300,190.,0.5);
            assert!(m.update_timer(2,290,300));
            assert!(m.update_timer(1,10,100));
            assert!(!m.update_timer(99,0,100));
            assert_eq!(m.containers[0].items.iter().map(|i|i.id).collect::<Vec<_>>(),[1,2]);
            m.add("shared",3,50,190.,0.5);
            let c=&m.containers[0];
            assert_eq!(c.items.iter().map(|i|i.id).collect::<Vec<_>>(),[2,3,1]);
            assert_eq!(c.items.iter().map(|i|i.pulse.pending).collect::<Vec<_>>(),[1,0,2]);
            assert_eq!(super::native_remaining(120,100),-20);
            assert_eq!(super::native_remaining(-1,0),1);
            assert_eq!(super::native_remaining(i32::MIN,i32::MAX),-1);
        }
        #[test]
        fn empty_keys_allocate_separate_containers_and_nonempty_keys_share(){
            let mut m=Model::default();
            m.add("",0,100,100.,0.5);m.add("a",1,100,100.,0.5);
            m.add("",2,100,100.,0.5);m.add("a",3,120,120.,0.5);
            assert_eq!(m.containers.len(),3);
            assert_eq!(m.containers[1].items.iter().map(|i|i.id).collect::<Vec<_>>(),[1,3]);
            m.render(&[],60.);
            assert_eq!(m.containers.iter().map(|c|c.target).collect::<Vec<_>>(),[0.,85.,175.]);
            for _ in 0..18 {m.render(&[],60.);}
            assert_eq!(m.containers[2].x,175.);
            m.render(&[1],60.);
            assert_eq!(m.containers[1].items.iter().map(|i|i.id).collect::<Vec<_>>(),[3]);
            m.render(&[3],60.);
            assert_eq!(m.containers.len(),2);
            assert_eq!((m.containers[1].x,m.containers[1].target),(175.,85.));
            m.render(&[],60.);
            assert_eq!(m.containers[1].x,165.);
            for _ in 0..10 {m.render(&[],60.);}
            assert_eq!(m.containers[1].x,85.);
        }
    }
    // Port-only text panel, not part of the source ActivePerkItemContainer.
    // Reserve the outer gutter; even a 1.75x pulse must stay clear of it.
    pub const BADGE_MARGIN:f32=0.03;
    pub const BADGE_WIDTH:f32=0.21;
    pub const BADGE_TOP:f32=0.32;
    // Same edge-relative coordinates as combat_status, for either fighter.
    // Reserve the entire gutter below BADGE_TOP, conservatively, since the
    // optional multiline text has no fixed height and may wrap on Android.
    pub fn notice_crosses_badge_gutter(item:&super::original_combo::Motion,kind:usize,
        orders:&[u64;6],w:f32,h:f32,scale:f32)->bool {
        if item.order==0 || w<=0. || h<=0. || scale<=0. {return false;}
        let (_,sprite_width,height)=super::original_combo::sprite(kind);
        let left=item.inset*scale;
        let right=left+item.width.max(sprite_width)*scale;
        let y=item.y.unwrap_or_else(||super::original_combo::center(orders,kind));
        let bottom=h*0.5-(y-height*0.5)*scale;
        left < (BADGE_MARGIN+BADGE_WIDTH)*w && right > BADGE_MARGIN*w && bottom > BADGE_TOP*h
    }
    // ActivePerkItem 0x2fe2764. A new item starts in the falling phase.
    // The endpoints belong to the phase; only the following tick flips it.
    #[derive(Default,Debug,Clone,Copy)]
    struct Pulse {pending:u32,tick:u8,rising:bool,extra:f32}
    impl Pulse {
        fn advance(&mut self,enqueue:u32) {
            self.pending=self.pending.saturating_add(enqueue);
            if self.pending==0 {return;}
            let end=if self.rising {PULSE_IN}else{PULSE_OUT};
            if self.tick>end {
                self.tick=0;
                self.rising=!self.rising;
            }
            let t=self.tick as f32;
            // 0x2fe2858..0x2fe28c8: preserve operation order in native f32,
            // including the linear/quadratic interpolation coefficients.
            let (duration,accel)=if self.rising {(PULSE_IN as f32,PULSE_ACCEL_IN)}
                else {(PULSE_OUT as f32,PULSE_ACCEL_OUT)};
            let weighted=(accel*(t*t))/duration+(1.-accel)*t;
            let delta=(PULSE_EXTRA/duration)*weighted;
            let scale=if self.rising {1.+delta}else{1.+PULSE_EXTRA-delta};
            self.extra=scale-1.;
            if !self.rising && scale<=1. {self.pending-=1;}
            self.tick+=1;
        }
    }

    // One snapshot per combat tick. A persistent icon has no expiration mask.
    // Only a descriptor-provided, nonempty Stack may group separate IDs.
    // Counts are absolute writes, never grouping keys or hit deltas.
    #[derive(Default,Debug,Clone,Copy)]
    pub struct Effect {stack:&'static str,left:u32,count:u32,persistent:bool,members:u32,pulse_on_change:bool,event_id:u32}
    impl Effect {
        pub fn timed(left:u32)->Self {
            Self{left,members:u32::from(left>0),..Self::default()}
        }
        pub fn persistent(show:bool)->Self {
            Self{persistent:show,members:u32::from(show),..Self::default()}
        }
        fn with_pulse(mut self)->Self {self.pulse_on_change=true;self}
        fn event(mut self,id:u32)->Self {self.event_id=id;self}
        pub fn number(mut self,n:u32)->Self {self.count=n;self}
        #[cfg(test)]
        fn join(&mut self,other:Self) {
            if other.members==0 {return;}
            let n=self.members.saturating_add(other.members);
            if self.members==0 || (!self.persistent && (other.persistent || other.left>self.left)) {
                *self=other;
            }
            self.members=n;
        }
    }
    #[derive(Debug,Clone,Copy,Default,PartialEq,Eq)]
    pub struct Badges {
        pub shield:bool,
        pub guardian:u8,
        pub monk_ready:bool,
        pub sentinel_ready:bool,
        pub revival:u32,
        pub skanda_ready:bool,
        pub zone_guard:bool,
        pub zone_strike:bool,
        pub zone_critical:bool,
        pub zone_exposed:bool,
    }
    impl Badges {
        pub fn is_empty(self)->bool { self==Self::default() }

        pub fn description(self)->String {
            let mut lines=Vec::new();
            for (show,label) in [
                (self.shield,"Щит готов"),
                (self.monk_ready,"Усиленный удар готов"),
                (self.sentinel_ready,"Ответный урон готов"),
                (self.skanda_ready,"Бонус серии готов"),
                (self.zone_guard,"Защита в зоне Вулкана"),
                (self.zone_strike,"Бонус урона по цели в зоне"),
                (self.zone_critical,"Повышен шанс критического удара"),
                (self.zone_exposed,"Уязвимость в зоне соперника"),
            ] {
                if show {lines.push(label.to_owned());}
            }
            if self.guardian>0 {lines.push(format!("Заряды защиты · {}",self.guardian));}
            if self.revival>0 {lines.push(format!("Восстановление · {}",self.revival));}
            lines.join("\n")
        }
    }
    // Source order matches the atlas table. Countdown and accumulation are
    // separate: Karcer writes HitsLeft, whereas Volcano writes StrikeCount.
    #[derive(Debug,Clone,Copy,Default)]
    pub struct Mythic {
        pub arcane:(u32,bool,u32,u32), // stacks, ready, timer, cooldown
        pub curse:(u32,u32),           // incoming stacks and remaining frames
        pub magma:(bool,u32,bool,u32),
        pub hunger:(u32,u32,bool),     // limit, contacts, orb
        pub wind:(u32,u32),
        pub director:(bool,bool,u32,u32),
        pub fungus:(bool,u32,u32,u32,u32),
    }
    impl Mythic {
        pub fn icons(self)->[Effect;15] {
            use Effect as E;
            let (stacks,ready,time,cd)=self.arcane;
            let (curse,duration)=self.curse;
            let (equipped,strikes,zone,reset)=self.magma;
            let (limit,contacts,orb)=self.hunger;
            let left=limit.saturating_sub(contacts);
            let (wind,wind_cd)=self.wind;
            let (armed,stolen,buff,steal_cd)=self.director;
            let (fungus,charge,active,recovery,pulses)=self.fungus;
            [
                E::timed(if stacks>0 && !ready && cd==0 {time}else{0}).number(stacks).with_pulse(),
                E::persistent(ready && cd==0),E::timed(cd),
                E::timed(if curse>0 {duration}else{0}).number(curse),
                if equipped && !zone && strikes>0 {E::timed(reset).number(strikes).with_pulse()}
                    else {E::persistent(equipped && !zone).with_pulse()},
                E::timed(if zone {reset}else{0}),
                E::persistent(!orb && left>0).number(left),
                E::persistent(wind>0).number(wind).with_pulse(),E::timed(wind_cd),
                E::timed(if stolen {buff}else{0}),E::timed(steal_cd),
                E::persistent(armed && !stolen && steal_cd==0),
                E::persistent(fungus && active==0 && recovery==0).number(charge),
                E::timed(active).event(pulses),
                // The combat state counts active and recovery time together.
                E::timed(if active==0 {recovery}else{0}),
            ]
        }
    }
    #[derive(Default,Debug,Clone,Copy)]
    pub struct Icon {
        pub left:u32,total:u32,order:u64,opacity:f32,pulse:Pulse,pub count:u32,members:u32,event_id:u32,x:f32,target_x:f32,y:f32,
    }
    impl Icon {
        pub fn visible(self)->bool {self.order!=0}
        pub fn alpha(self)->f32 {self.opacity}
        pub fn expiration_visible(self,index:usize)->bool {
            self.visible() && SHOW_EXPIRATION[index] && self.total>0
        }
        pub fn elapsed(self)->f32 {
            if self.total==0 {0.}else{(self.total-self.left) as f32/self.total as f32}
        }
        pub fn scale(self)->f32 {1.+self.pulse.extra}
        pub fn has_number(self)->bool {self.visible() && self.count>0}
        pub fn count_rect(self,side:usize)->[f32;4] {
            // StackCount, RectTransform 12. Offset -8 and size 180 at half scale.
            let r=self.rect(side,false);
            let scale=self.scale();
            let width=90.*scale/2730.;
            let offset=1.5*scale/2730.;
            let x=if side==0 {r[0]-offset}else{r[0]+r[2]-width+offset};
            [x,r[1],width,90.*scale/1536.]
        }
        pub fn rect(self,side:usize,expiration:bool)->[f32;4] {
            let sign=if side==0 {1.}else{-1.};
            let origin=if side==0 {-604.99994}else{605.006};
            let (dx,dy,size)=if expiration {(-0.45,1.1,97.)}else{(0.,0.,95.)};
            let scale=self.scale();
            let size=size*scale;
            let x=origin+sign*(self.x+dx*scale);
            [(1365.+x-size*0.5)/2730.,(768.-420.+self.y-dy*scale)/1536.,size/2730.,size/1536.]
        }
    }
    // Record first observations, not timer values as a proxy for priority.
    // Equal stamps retain atlas order when a contact changes multiple timers.
    #[derive(Default,Debug,Clone,Copy)]
    pub struct Arrivals {serial:u64,stamp:[u64;9]}
    impl Arrivals {
        pub fn observe(&mut self,timers:[u32;9]){
            let mut fresh=false;
            for (stamp,left) in self.stamp.iter_mut().zip(timers){
                if left==0 {*stamp=0;}
                else if *stamp==0 {
                    if !fresh {self.serial+=1;fresh=true;}
                    *stamp=self.serial;
                }
            }
        }
    }
    #[derive(Default,Debug)]
    pub struct Row {observed:u64,groups:native_container::Model,pub icons:[Icon;COUNT],sequence:u64,last:Option<u64>}
    impl Row {
        pub fn last_sample(&self)->Option<u64> {self.last}
        // Timers are snapshots after the combat tick. Repeated presentation
        // samples never advance the fade or re-register the same effect.
        #[cfg(test)]
        fn sample(&mut self,clock:u64,left:[u32;COUNT]) {
            self.sample_effects(clock,left.map(Effect::timed));
        }
        pub fn sample_observed(&mut self,clock:u64,effects:[Effect;COUNT],events:&Arrivals){
            if self.last==Some(clock){return;}
            let last=if self.last.is_some_and(|t|clock<t) || events.serial<self.observed {0}else{self.observed};
            let mut ids=[0usize;9];
            let mut n=0;
            if events.serial!=last {
                for (id,&stamp) in events.stamp.iter().enumerate(){
                    if stamp>last && effects[id].members>0 {ids[n]=id;n+=1;}
                }
                ids[..n].sort_unstable_by_key(|&id|(events.stamp[id],id));
            }
            self.sample_ordered(clock,effects,&ids[..n]);
            self.observed=events.serial;
        }
        pub fn sample_effects(&mut self,clock:u64,effects:[Effect;COUNT]) {
            self.sample_ordered(clock,effects,&[]);
        }
        // Explicit arrivals precede unsequenced snapshots. Repeated IDs
        // refresh the same live descriptor without allocating another slot.
        pub fn sample_ordered(&mut self,clock:u64,effects:[Effect;COUNT],arrivals:&[usize]){
            if self.last==Some(clock){return;}
            if self.last.is_some_and(|t|clock<t){*self=Self::default();}
            self.last=Some(clock);
            // Refresh every member before comparing it with any insertion.
            for c in &mut self.groups.containers {
                for m in &mut c.items {
                    m.total=effects[m.id].left as i32;
                    m.current=0;
                }
            }
            let mut inserted=[false;COUNT];
            for id in arrivals.iter().copied().chain(0..COUNT) {
                if id>=COUNT || self.icons[id].visible() || effects[id].members==0 {continue;}
                let e=effects[id];
                self.sequence+=1;
                self.icons[id].order=self.sequence;
                self.groups.add(e.stack,id,e.left as i32,190.,0.5);
                inserted[id]=true;
            }
            let mut extra=[0u32;COUNT];
            let mut deleted=[0usize;COUNT];
            let mut removed=0;
            for (id,(slot,e)) in self.icons.iter_mut().zip(effects).enumerate(){
                let n=e.left;
                if e.members>0 {
                    if e.persistent || n>slot.left {slot.total=n;}
                    let added=e.members>slot.members;
                    let changed=e.pulse_on_change && slot.count!=e.count;
                    // Neo Wanderer refreshes its timer even without a new stack.
                    // Its first Stack also issues an explicit Pulse after AddActivePerk.
                    let refresh=!e.pulse_on_change && n>slot.left && !added;
                    let periodic=!added && slot.event_id!=e.event_id;
                    let explicit=changed && (!added || (e.left>0 && e.count>0));
                    // Model::add already queued one pulse on the sorted tail.
                    extra[id]=u32::from(added && !inserted[id])+u32::from(explicit || refresh || periodic);
                    slot.count=e.count;slot.event_id=e.event_id;
                    // 0x2fe2c78: add the float32 reciprocal, then clamp.
                    slot.opacity=(slot.opacity+1./FADE_IN as f32).min(1.);
                } else {
                    // 0x2fe2d6c: native fade-out uses a negative reciprocal.
                    slot.opacity=(slot.opacity+(-1./FADE_OUT as f32)).max(0.);
                    if slot.opacity==0. && slot.visible(){
                        deleted[removed]=id;removed+=1;
                        *slot=Icon::default();
                    }
                }
                slot.left=n;slot.members=e.members;
            }
            for c in &mut self.groups.containers {
                for m in &mut c.items {
                    m.pulse.pending=m.pulse.pending.saturating_add(extra[m.id]);
                }
            }
            self.groups.render(&deleted[..removed],SPACING_X);
            for c in &self.groups.containers {
                for m in &c.items {
                    let slot=&mut self.icons[m.id];
                    slot.pulse=m.pulse;
                    slot.x=c.x;
                    slot.target_x=c.target;
                    // Keep the existing local Y while groups slide and compact.
                }
            }
        }
    }
    #[cfg(test)]
    mod tests {
        use super::*;
        #[test]
        fn native_pulse_operation_order_matches_f32_at_every_phase_tick(){
            let mut p=Pulse::default();
            for tick in 0..=77u32 {
                p.advance(if tick==0 {2}else{0});
                let (rising,t)=if tick<=30 {(false,tick as f32)}
                    else if tick<=46 {(true,(tick-31) as f32)}
                    else {(false,(tick-47) as f32)};
                let expected=if rising {
                    let quadratic=(t*t)/15f32;
                    (0.75f32/15f32)*quadratic+1f32
                } else {
                    1.75f32-(0.75f32/30f32)*t
                };
                assert_eq!((1.+p.extra).to_bits(),expected.to_bits(),"tick {tick}");
            }
            assert_eq!(p.pending,0);
        }
        #[test]
        fn first_pulse_falls_then_queued_pulse_rises_quadratically(){
            for repeats in [1,2,4] {
                let mut r=Row::default();
                for tick in 0..=77 {
                    let mut e=[Effect::default();COUNT];
                    e[0]=Effect::timed(if tick==0 {80}else{200-tick as u32});
                    for _ in 0..repeats {r.sample_effects(tick,e);}
                    let i=r.icons[0];
                    let expected=match tick {
                        0|46|47=>1.75,15=>1.375,30|31|77=>1.,36=>1.+0.75/9.,_=>continue,
                    };
                    assert!((i.scale()-expected).abs()<0.00001);
                    assert!((i.rect(0,false)[2]*2730.-95.*expected).abs()<0.001);
                    assert!((i.count_rect(1)[2]*2730.-90.*expected).abs()<0.001);
                }
                assert_eq!(r.icons[0].pulse.pending,0);
            }
        }
        #[test]
        fn equal_effects_take_one_slot_and_survive_shorter_source_exit(){
            let mut r=Row::default();
            let mut e=[Effect::default();COUNT];
            e[9]=Effect::timed(40);e[9].join(Effect::timed(120));
            r.sample_effects(0,e);
            assert_eq!(r.icons.iter().filter(|i|i.visible()).count(),1);
            assert_eq!(r.icons[9].left,120);
            assert!(!r.icons[9].has_number());
            e[9]=Effect::timed(119);r.sample_effects(1,e);
            assert_eq!(r.icons[9].order,1);
            assert_eq!(r.icons[9].pulse.pending,1);
            assert_eq!(r.icons[9].total,120);
        }
        #[test]
        fn absolute_stack_writes_include_one_hide_zero_and_reset_on_removal(){
            let mut r=Row::default();let mut e=[Effect::default();COUNT];
            for (tick,n) in [1,1,3,2,0,1].into_iter().enumerate() {
                e[15]=Effect::persistent(true).number(n);
                r.sample_effects(tick as u64,e);
                let i=r.icons[15];assert_eq!(i.has_number(),n>0);
                assert_eq!(i.count,n);assert_eq!(i.elapsed(),0.);
                assert_eq!(i.pulse.pending,1);
            }
            for t in 6..9 {r.sample(t,[0;COUNT]);}
            assert!(!r.icons[15].visible());assert_eq!(r.icons[15].count,0);
            assert_eq!(r.icons[15].scale(),1.);
        }
        #[test]
        fn optional_badges_yield_to_notice_entry_hold_and_exit(){
            use super::super::original_combo::{Board,Motion,COMBO,CRITICAL};
            for (w,h) in [(2730.,1536.),(1920.,1080.),(2400.,1080.),(1440.,1080.)] {
                let scale=super::super::original_round_timer::canvas_scale(w,h);
                let mut b=Board::default();let mut other=Board::default();
                b.hit(&mut other,false,true,false,true,60);
                b.combo(3,3,90);
                let mut crit=Motion::default();
                let mut combo=Motion::default();
                crit.sample(&b,CRITICAL,386.);combo.sample(&b,COMBO,380.);
                let mut orders=[0;6];orders[CRITICAL]=crit.order;orders[COMBO]=combo.order;
                assert!(!notice_crosses_badge_gutter(&crit,CRITICAL,&orders,w,h,scale));
                for _ in 0..30 {b.tick();crit.sample(&b,CRITICAL,386.);combo.sample(&b,COMBO,380.);}
                assert!(notice_crosses_badge_gutter(&crit,CRITICAL,&orders,w,h,scale));
                assert!(notice_crosses_badge_gutter(&combo,COMBO,&orders,w,h,scale));
                for _ in 0..120 {b.tick();crit.sample(&b,CRITICAL,386.);combo.sample(&b,COMBO,380.);}
                assert!(!notice_crosses_badge_gutter(&crit,CRITICAL,&orders,w,h,scale));
                assert!(!notice_crosses_badge_gutter(&combo,COMBO,&orders,w,h,scale));
                assert!(!notice_crosses_badge_gutter(&Motion::default(),COMBO,&orders,w,h,scale));
            }
        }
        #[test]
        fn badge_gutter_stays_outside_all_pulsing_icon_and_count_rects(){
            // Worst-case pulse, all 30 icons, both sides and common screen aspects.
            let outer=BADGE_MARGIN+BADGE_WIDTH;
            for aspect in [4./3.,16./9.,20./9.,21./9.] {
                let sx=(2730_f32/1536./aspect).min(1.);
                for side in 0..2 {
                    for i in 0..COUNT {
                        let icon=Icon{x:i as f32*PITCH,
                            y:0.,
                            pulse:Pulse{extra:0.75,..Default::default()},..Default::default()};
                        for r in [icon.rect(side,false),icon.rect(side,true),icon.count_rect(side)] {
                            let left=0.5+(r[0]-0.5)*sx;
                            let right=left+r[2]*sx;
                            if side==0 {assert!(left>outer,"{aspect} {i} {left}");}
                            else {assert!(right<1.-outer,"{aspect} {i} {right}");}
                        }
                    }
                }
            }
        }
        #[test]
        fn multiple_effects_and_volcano_badges_can_coexist() {
            let mut row=Row::default();
            let mut effects=[Effect::default();COUNT];
            effects[0]=Effect::timed(120);
            effects[9]=Effect::timed(30);
            effects[9].join(Effect::timed(60));
            row.sample_effects(1,effects);

            let mut badges=Badges{
                shield:true, guardian:2, revival:1, skanda_ready:true,
                zone_guard:true, zone_strike:true, zone_critical:true, zone_exposed:true,
                ..Badges::default()
            };
            let active=badges.description();
            assert_eq!(active.lines().count(),8);
            assert_eq!(row.icons.iter().filter(|icon|icon.visible()).count(),2);

            effects[0]=Effect::timed(119);
            effects[9]=Effect::timed(59);
            row.sample_effects(2,effects);
            badges.zone_guard=false;
            badges.zone_critical=false;
            let remaining=badges.description();
            assert_eq!(remaining.lines().count(),6);
            assert!(remaining.contains("Уязвимость"));
            assert!(remaining.contains("Щит готов"));
            assert_eq!(row.icons[9].left,59);
            assert!(Badges::default().is_empty());
        }
        #[test]
        fn reapplied_effect_and_new_round_do_not_leak_between_sides(){
            let (mut player,mut opponent)=(Row::default(),Row::default());
            let mut a=[Effect::default();COUNT];
            let mut b=[Effect::default();COUNT];
            a[0]=Effect::timed(120);
            a[15]=Effect::persistent(true).number(2);
            b[1]=Effect::timed(200);
            for tick in 1..=60 {
                player.sample_effects(tick,a);
                opponent.sample_effects(tick,b);
            }
            let order=player.icons[0].order;
            a[0]=Effect::default();
            for tick in 61..=70 {player.sample_effects(tick,a);}
            assert!(player.icons[0].visible());
            assert!(player.icons[0].alpha()<1.);
            a[0]=Effect::timed(240);
            player.sample_effects(71,a);
            assert_eq!(player.icons[0].order,order);
            assert_eq!(player.icons[0].elapsed(),0.);
            let alpha=player.icons[0].alpha();
            player.sample_effects(71,a);
            assert_eq!(player.icons[0].alpha(),alpha);
            assert!((opponent.icons[1].alpha()-1.).abs()<1e-6);
            assert!(!opponent.icons[0].visible());
            player.sample_effects(0,[Effect::default();COUNT]);
            assert!(player.icons.iter().all(|i|!i.visible()));
            assert_eq!(player.icons[15].count,0);
            assert!(opponent.icons[1].visible());
            opponent.sample_effects(0,[Effect::default();COUNT]);
            assert!(opponent.icons.iter().all(|i|!i.visible()));
        }
        #[test]
        fn full_row_compaction_and_reactivation_ignore_render_sampling_rate(){
            // Fixed combat snapshots are always 60 Hz. Simulate display
            // sampling at 30, 60 and 120 Hz without advancing the combat clock.
            fn run(fps:u32)->Vec<[(u64,u32,u32,u32,f32,f32,f32,f32);COUNT]> {
                let mut row=Row::default();
                let mut history=Vec::new();
                for tick in 0..420u64 {
                    let mut e=[Effect::timed(600-tick as u32);COUNT];
                    if tick>=60 {
                        for i in [0,3,8,12] {e[i]=Effect::default();}
                    }
                    if tick>=120 {e[3]=Effect::timed(600-tick as u32);}
                    row.sample_effects(tick,e);
                    let reads=match fps {30=>u32::from(tick%2==1),60=>1,120=>2,_=>unreachable!()};
                    for _ in 0..reads {row.sample_effects(tick,e);}
                    if tick==59 {
                        assert_eq!(row.icons.iter().filter(|i|i.visible()).count(),COUNT);
                        assert_eq!((row.icons[25].x,row.icons[25].y),(590.,0.));
                        assert_eq!(row.icons[25].target_x,25.*PITCH);
                    }
                    if tick==88 {assert!(row.icons[3].visible());assert_eq!(row.icons[5].y,0.);}
                    if tick==89 {
                        assert!(!row.icons[3].visible());
                        assert_eq!((row.icons[5].x,row.icons[5].y),(5.*PITCH,0.));
                        assert_eq!(row.icons[5].target_x,3.*PITCH);
                        assert_eq!(row.icons[25].target_x,21.*PITCH);
                    }
                    if tick==90 {assert_eq!(row.icons[5].x,5.*PITCH-10.);}
                    if tick==120 {
                        assert_eq!(row.icons[3].order,COUNT as u64+1);
                        assert_eq!(row.icons[3].elapsed(),0.);
                        assert_eq!(row.icons[3].target_x,26.*PITCH);
                    }
                    history.push(row.icons.map(|i|(i.order,i.left,i.total,i.count,
                        i.opacity,i.x,i.y,i.scale())));
                }
                assert_eq!((row.icons[5].x,row.icons[5].y),(3.*PITCH,0.));
                assert_eq!((row.icons[25].x,row.icons[25].y),(21.*PITCH,0.));
                assert_eq!((row.icons[3].x,row.icons[3].y),(26.*PITCH,0.));
                assert_eq!(row.icons.iter().filter(|i|i.visible()).count(),COUNT-3);
                history
            }
            let baseline=run(60);
            assert_eq!(run(30),baseline);
            assert_eq!(run(120),baseline);
        }
        #[test]
        fn source_show_expiration_and_persistent_icons_do_not_draw_extra_rings(){
            let mut r=Row::default();
            r.sample(0,[120;COUNT]);
            for i in 0..COUNT {
                assert_eq!(r.icons[i].expiration_visible(i),!matches!(i,12|18|22|23|26..=29));
            }
            let mut e=[Effect::default();COUNT];
            e[15]=Effect::persistent(true);
            e[17]=Effect::persistent(true).number(4);
            e[23]=Effect::persistent(true).number(90);
            e[16]=Effect::timed(120);
            for tick in 1..=60 {r.sample_effects(tick,e);}
            for i in [15,17,23] {
                assert!(r.icons[i].visible());
                assert!(!r.icons[i].expiration_visible(i));
            }
            assert!(r.icons[16].expiration_visible(16));
            e[16]=Effect::default();
            r.sample_effects(61,e);
            assert!(r.icons[16].expiration_visible(16));
            assert_eq!(r.icons[16].elapsed(),1.);
            for tick in 62..=90 {r.sample_effects(tick,e);}
            assert!(!r.icons[16].expiration_visible(16));
        }
        #[test]
        fn horizontal_target_is_consumed_on_next_render_not_current_sample(){
            let mut r=Row::default();
            let mut t=[0;COUNT];t[0]=100;t[1]=100;
            r.sample(0,t);
            assert_eq!((r.icons[1].x,r.icons[1].target_x),(0.,PITCH));
            r.sample(0,t);
            assert_eq!(r.icons[1].x,0.);
            r.sample(1,t);
            assert_eq!(r.icons[1].x,10.);
            for tick in 2..60 {r.sample(tick,t);}
            assert_eq!(r.icons[1].x,PITCH);
            t[0]=0;
            for tick in 60..90 {r.sample(tick,t);}
            assert!(!r.icons[0].visible());
            assert_eq!((r.icons[1].x,r.icons[1].target_x),(PITCH,0.));
            r.sample(89,t);assert_eq!(r.icons[1].x,PITCH);
            r.sample(90,t);assert_eq!(r.icons[1].x,PITCH-10.);
        }
        #[test]
        fn sixth_item_continues_horizontal_cursor_and_compacts_after_fade(){
            let mut r=Row::default();let mut t=[0;COUNT];t[..6].fill(200);
            for k in 0..60{r.sample(k,t);}
            t[2]=0;
            for k in 60..89{r.sample(k,t);}
            assert_eq!((r.icons[5].x,r.icons[5].y),(537.5,0.));
            for side in 0..2 {
                let fifth=r.icons[4].rect(side,false);
                let sixth=r.icons[5].rect(side,false);
                let delta=(sixth[0]-fifth[0])*2730.;
                assert!((delta-if side==0 {107.5}else{-107.5}).abs()<0.001);
                assert_eq!(fifth[1],sixth[1]);
            }
            for k in 89..135{r.sample(k,t);}
            assert_eq!(r.icons[5].y,0.);assert_eq!(r.icons[5].x,4.*PITCH);
            r.sample(0,t);assert_eq!(r.icons[5].order,5);assert_eq!(r.icons[5].scale(),1.75);
        }
        #[test]
        fn mythic_counters_follow_distinct_xml_actions(){
            let mut s=Mythic::default();
            assert!(s.icons().iter().all(|i|i.members==0));
            s.curse=(2,300);s.wind=(3,0);s.hunger=(4,1,false);
            s.magma=(true,1,false,600);s.fungus=(true,34,0,0,0);
            let e=s.icons();
            for (i,item) in e.iter().enumerate(){
                if item.count>0 {assert!(numbered(i+11));}
            }
            assert_eq!([e[3].count,e[4].count,e[6].count,e[7].count,e[12].count],[2,1,3,3,34]);
            assert!(!e[6].pulse_on_change && e[7].pulse_on_change);
            s.hunger=(4,4,true);s.magma=(true,0,true,450);s.wind=(0,300);
            let e=s.icons();
            assert_eq!(e[4].members+e[6].members+e[7].members,0);
            assert_eq!((e[5].left,e[8].left),(450,300));
        }
        #[test]
        fn arcane_pulses_on_stack_writes_but_not_timer_only_refreshes(){
            let mut r=Row::default();let mut e=[Effect::default();COUNT];
            for (tick,(n,t,queued)) in [(1,300,2),(1,299,2),(1,300,2),(2,300,3)].into_iter().enumerate(){
                let state=Mythic{arcane:(n,false,t,0),..Default::default()};
                e[11..26].copy_from_slice(&state.icons());
                r.sample_effects(tick as u64,e);
                assert_eq!(r.icons[11].pulse.pending,queued);
                assert_eq!(r.icons[11].count,n);
            }
        }
        #[test]
        fn active_and_cooldown_art_do_not_share_timers(){
            let mut s=Mythic::default();
            s.fungus=(true,0,250,550,4);s.arcane=(4,true,0,0);
            s.director=(false,true,120,0);
            let e=s.icons();
            assert_eq!(e[13].left,250);assert_eq!(e[14].members,0);
            assert!(e[1].persistent);assert_eq!(e[9].left,120);
            s.fungus=(true,0,0,300,0);s.arcane=(0,false,130,300);
            s.director=(false,false,0,600);
            let e=s.icons();
            assert_eq!(e[0].members+e[1].members+e[9].members+e[13].members,0);
            assert_eq!((e[2].left,e[10].left,e[14].left),(300,600,300));
        }
        #[test]
        fn expiry_uses_elapsed_fraction_and_reapplication_resets_it(){
            let mut r=Row::default();let mut t=[0;COUNT];t[0]=300;
            r.sample(1,t);assert_eq!(r.icons[0].elapsed(),0.);
            t[0]=150;r.sample(2,t);assert_eq!(r.icons[0].elapsed(),0.5);
            t[0]=300;r.sample(3,t);assert_eq!(r.icons[0].elapsed(),0.);
            assert_eq!(r.icons[0].order,1);
        }
        #[test]
        fn fade_uses_native_float32_accumulation_and_clamping(){
            let mut r=Row::default();
            let mut t=[0;COUNT];t[0]=300;
            let mut expected=0f32;
            for k in 1..=61 {
                expected=(expected+1f32/60f32).min(1.);
                r.sample(k,t);
                assert_eq!(r.icons[0].alpha().to_bits(),expected.to_bits());
                r.sample(k,t);
                assert_eq!(r.icons[0].alpha().to_bits(),expected.to_bits());
            }
            assert_eq!(r.icons[0].alpha(),1.);
            t[0]=0;
            for k in 62..=91 {
                expected=(expected+(-1f32/30f32)).max(0.);
                r.sample(k,t);
                assert_eq!(r.icons[0].alpha().to_bits(),expected.to_bits());
                assert_eq!(r.icons[0].visible(),expected>0.);
            }
            assert!(!r.icons[0].visible());
        }
        #[test]
        fn fade_and_expiry_are_fixed_tick_only(){
            for repeats in [1,2,4] {
                let mut r=Row::default();
                for tick in 1..=60 {for _ in 0..repeats {r.sample(tick,[301-tick as u32;COUNT]);}}
                assert!((r.icons[0].alpha()-1.).abs()<1e-6);
                for tick in 61..90 {r.sample(tick,[0;COUNT]);}
                assert!(r.icons[0].visible());assert_eq!(r.icons[0].elapsed(),1.);
                r.sample(90,[0;COUNT]);assert!(r.icons.iter().all(|i|!i.visible()));
            }
        }
        #[test]
        fn observed_contacts_preserve_order_without_stale_or_duplicate_slots(){
            let mut row=Row::default();
            let mut arrivals=Arrivals::default();
            let mut times=[0u32;9];
            times[8]=40;arrivals.observe(times);
            times[8]=80;times[4]=60;times[6]=10;arrivals.observe(times);
            times[0]=200;times[6]=0;arrivals.observe(times);
            let mut e=[Effect::default();COUNT];
            e[..9].copy_from_slice(&times.map(Effect::timed));
            row.sample_observed(1,e,&arrivals);
            assert_eq!(row.icons[8].order,1);
            assert_eq!(row.icons[4].order,2);
            assert_eq!(row.icons[0].order,3);
            assert!(!row.icons[6].visible());
            times[5]=20;times[2]=30;arrivals.observe(times);
            e[..9].copy_from_slice(&times.map(Effect::timed));
            row.sample_observed(1,e,&arrivals);
            assert_eq!(row.sequence,3);
            row.sample_observed(2,e,&arrivals);
            assert_eq!((row.icons[2].order,row.icons[5].order),(4,5));
            row.sample_observed(3,e,&arrivals);
            assert_eq!(row.sequence,5);
            row.sample_observed(0,[Effect::default();COUNT],&Arrivals::default());
            assert_eq!(row.sequence,0);
            assert_eq!(row.observed,0);
        }
        #[test]
        fn live_groups_sort_on_insertion_and_retire_together(){
            let mut row=Row::default();
            let mut e=[Effect::default();COUNT];
            let keyed=|n,key:&'static str|Effect{stack:key,..Effect::timed(n)};
            e[7]=keyed(90,"a");e[2]=keyed(20,"a");
            e[4]=keyed(40,"b");e[9]=keyed(80,"b");
            e[0]=Effect::timed(600);e[1]=Effect::timed(600);
            row.sample_ordered(1,e,&[7,4,2,9,7]);
            let ids=|row:&Row|row.groups.containers.iter().map(|c|
                c.items.iter().map(|m|m.id).collect::<Vec<_>>()).collect::<Vec<_>>();
            assert_eq!(ids(&row),vec![vec![2,7],vec![4,9],vec![0],vec![1]]);
            assert_eq!(row.icons[7].pulse.pending,2);
            assert_eq!(row.icons[2].pulse.pending,0);
            e[7].left=5;
            row.sample_effects(2,e);
            assert_eq!(ids(&row)[0],vec![2,7]);
            e[5]=keyed(10,"a");
            row.sample_effects(3,e);
            assert_eq!(ids(&row)[0],vec![7,5,2]);
            for tick in 4..=65 {row.sample_effects(tick,e);}
            assert_eq!(row.icons[9].x,PITCH);
            for id in [2,4,5,7,9] {e[id]=Effect::default();}
            for tick in 66..95 {row.sample_effects(tick,e);}
            assert_eq!(row.groups.containers.len(),4);
            row.sample_effects(95,e);
            assert_eq!(ids(&row),vec![vec![0],vec![1]]);
            assert_eq!((row.icons[0].x,row.icons[0].target_x),(2.*PITCH,0.));
            row.sample_effects(96,e);
            assert_eq!(row.icons[0].x,2.*PITCH-10.);
            row.sample_effects(0,[Effect::default();COUNT]);
            assert!(row.groups.containers.is_empty());
        }
        #[test]
        fn zone_registration_keeps_xml_order_and_deduplicates_refresh(){
            let mut row=Row::default();
            let mut effects=[Effect::default();COUNT];
            let source=Badges{zone_guard:true,zone_strike:true,zone_critical:true,..Default::default()};
            for tick in 0..60 {
                let mut badges=source;
                register_zone(&mut effects,&mut badges,[true;4]);
                assert!(badges.is_empty());
                row.sample_effects(tick,effects);
                assert_eq!(row.sequence,3);
                for i in 26..29 {
                    assert_eq!(row.icons[i].order,(i-25) as u64);
                    assert!(!row.icons[i].expiration_visible(i));
                }
                assert!(!row.icons[29].visible());
            }
            let mut enemy=Badges{zone_exposed:true,..Default::default()};
            register_zone(&mut effects,&mut enemy,[true;4]);
            assert_eq!(effects[29].members,1);
            assert!(effects[26..29].iter().all(|e|e.members==0));
            let mut fallback=source;
            register_zone(&mut effects,&mut fallback,[true,false,true,true]);
            assert!(fallback.zone_strike && !fallback.zone_guard && !fallback.zone_critical);
            assert_eq!(effects[27].members,0);
            register_zone(&mut effects,&mut Badges::default(),[true;4]);
            for tick in 60..90 {row.sample_effects(tick,effects);}
            assert!(row.icons.iter().all(|i|!i.visible()));
        }
        #[test]
        fn both_sides_mirror_every_perk_ring_and_stack_count(){
            for i in 0..COUNT {
                for extra in [0.,0.375,0.75] {
                    let icon=Icon{x:i as f32*PITCH,
                        y:0.,
                        pulse:Pulse{extra,..Default::default()},..Default::default()};
                    for (left,right) in [(icon.rect(0,false),icon.rect(1,false)),
                                         (icon.rect(0,true),icon.rect(1,true)),
                                         (icon.count_rect(0),icon.count_rect(1))] {
                        // Source pivots differ by 0.006 units.
                        assert!(((left[0]+right[0]+left[2]-1.)*2730.).abs()<0.01);
                        assert_eq!(left[1..],right[1..]);
                    }
                }
            }
        }
        #[test]
        fn first_strike_can_cross_the_perk_column_on_both_sides(){
            use super::super::original_combo::{sprite,FIRST,TARGET,CENTER_Y};
            let (_,width,height)=sprite(FIRST);
            for (w,h,expected) in [(2048.,1536.,false),(2730.,1536.,true),
                                  (3200.,1440.,false),(3360.,1440.,false)] {
                let scale=super::super::original_round_timer::canvas_scale(w,h);
                for side in 0..2 {
                    for extra in [0.,0.75] {
                        let mut intersects=false;
                        for i in 0..COUNT {
                            let icon=Icon{x:i as f32*PITCH,
                                y:0.,
                                pulse:Pulse{extra,..Default::default()},..Default::default()};
                            let [x,y,iw,ih]=icon.rect(side,false);
                            let left=w*0.5+(x-0.5)*2730.*scale;
                            let top=y*1536.*scale;
                            let nx=if side==0 {TARGET*scale}else{w-(TARGET+width)*scale};
                            let ny=h*0.5-(CENTER_Y+height*0.5)*scale;
                            intersects|=left<nx+width*scale && left+iw*2730.*scale>nx
                                && top<ny+height*scale && top+ih*1536.*scale>ny;
                        }
                        assert_eq!(intersects,expected && extra>0.,"w={w} side={side} extra={extra}");
                    }
                }
            }
        }
        #[test]
        fn mirrored_positions_and_ring_pivot(){
            let mut r=Row::default();
            for tick in 0..60 {r.sample(tick,[120;COUNT]);}
            let i=r.icons[1];assert_eq!(i.x,107.5);assert_eq!(r.icons[5].y,0.);
            let l=i.rect(0,false);let right=i.rect(1,false);
            assert!((l[0]+right[0]+l[2]-1.).abs()<0.00001);
            assert!((l[1]*1536.-348.).abs()<0.001);
            assert!((i.rect(0,true)[1]*1536.-346.9).abs()<0.001);
        }
        #[test]
        fn slots_follow_registration_and_compact_after_fade(){
            let mut r=Row::default();let mut t=[0;COUNT];t[8]=120;
            r.sample(1,t);t[0]=300;
            for k in 2..62 {r.sample(k,t);}
            assert_eq!(r.icons[8].x,0.);assert_eq!(r.icons[0].x,107.5);
            t[8]=0;for k in 62..92{r.sample(k,t);}
            assert_eq!(r.icons[0].x,107.5);
            assert_eq!(r.icons[0].target_x,0.);
            r.sample(92,t);assert_eq!(r.icons[0].x,97.5);
            r.sample(0,[0;COUNT]);assert!(!r.icons[0].visible());
        }
    }
}

pub(crate) mod original_combo {
    // ComboModel.ctor, MoveTo and Render. Work in source units per fixed step.
    pub const WIDTH:f32=275.;
    pub const HEIGHT:f32=68.;
    pub const GAP:f32=20.;
    // Audit 49: prefab e834d1c7452cdd44ca2058ee3605e4f1,
    // LabelAlias object 14 contains the original combo tint and size.
    // ComboItem object 15's #FFB739/120 override is HotGround only
    // (Init 0x353b724 checks type 4 before setting color and font).
    pub const FONT_SIZE:f32=90.;
    pub const LABEL_RGB:[u8;3]=[254,253,131];
    pub const START:f32=-600.;
    pub const TARGET:f32=245.;
    pub const STEP:f32=30.;
    // Edge anchors 84/107 at y=300, first item y=-40.
    pub const CENTER_Y:f32=300.-40.;
    // Native ComboItem numbers. Type 4 belongs to HotGround, outside this HUD.
    pub const FIRST:usize=0;
    pub const HEAD:usize=1;
    pub const CRITICAL:usize=2;
    pub const COMBO:usize=3;
    pub const SHOCK:usize=5;
    pub const TYPES:[usize;5]=[FIRST,HEAD,CRITICAL,COMBO,SHOCK];
    pub fn sprite(kind:usize)->(&'static str,f32,f32){
        match kind {
            FIRST=>("FightUI.First_Strike",470.,68.),
            HEAD=>("FightUI.Head_Hit",349.,68.),
            CRITICAL=>("FightUI.Critical",386.,68.),
            COMBO=>("FightUI.Combo",WIDTH,HEIGHT),
            SHOCK=>("FightUI.shock",270.,72.),
            _=>unreachable!(),
        }
    }
    #[derive(Debug,Clone,Copy,Default)]
    pub struct Signal {pub order:u64,pub left:u32,pub count:u32}
    #[derive(Debug,Clone,Default)]
    pub struct Board {
        pub slots:[Signal;6],pub clock:u64,sequence:u64,first_taken:bool,
        previous:[Signal;6],
    }
    impl Board {
        fn show(&mut self,kind:usize,time:u32,count:u32) {
            // Mailbox: each notification update has a new serial, even if
            // the requested count and duration are identical. Motion owns
            // the actual display timer and keeps its insertion order.
            self.sequence+=1;
            self.slots[kind]=Signal{order:self.sequence,left:time,count};
        }
        // ViewerFight.Strike (0x315c18c) orders shock and critical before
        // the block branch, then first strike and head hit on contact. Mark both actors
        // immediately, including when a second contact lands on this tick.
        pub fn hit(&mut self,other:&mut Self,head:bool,critical:bool,shock:bool,blocked:bool,time:u32){
            if shock {self.shock(time);}
            if critical {self.show(CRITICAL,time,0);}
            if blocked{return;}
            if !self.first_taken && !other.first_taken {self.show(FIRST,time,0);}
            self.first_taken=true;
            other.first_taken=true;
            if head {self.show(HEAD,time,0);}
            other.slots[COMBO].left=0;
        }
        pub fn shock(&mut self,time:u32){self.show(SHOCK,time,0);}
        pub fn combo(&mut self,count:u32,minimum:u32,time:u32){
            if count>=minimum {self.show(COMBO,time,count);}
        }
        pub fn tick(&mut self){
            // The combat combo timer is separate (damage_state.combo_left).
            // Display duration is consumed by Motion after reaching TARGET.
            self.previous=self.slots;
            self.clock+=1;
        }
    }
    // The combo row has an explicit source height of HEIGHT. The physical
    // layout width and height carry the same DPI/canvas multiplier.
    // Normalize against that measured height, not a newer window scale.
    pub fn source_layout_width(width:f32,height:f32)->f32 {
        if !width.is_finite() || !height.is_finite() || width<=0. || height<=0. {return 0.;}
        let result=width/height*HEIGHT;
        if result.is_finite(){result}else{0.}
    }
    // Bevy layout may lag behind a new combat count by a presentation frame.
    // On exit retain the last displayed number, even after the timer expires.
    pub fn matching_width(signal:Signal,previous_count:u32,displayed:Option<u32>,width:f32)->f32{
        let expected=if signal.left>0 {signal.count}else{previous_count};
        if expected>0 && displayed==Some(expected) && width.is_finite() && width>=WIDTH {
            width
        }else{0.}
    }
    // Rendering state stays outside the combat model. Only the combo label
    // needs a measured width, since it includes a changing number of digits.
    #[derive(Debug,Clone,Copy,Default)]
    pub struct Motion {
        pub inset:f32,pub count:u32,pub order:u64,pub width:f32,clock:u64,
        seen:u64,pub remaining:u32,pub y:Option<f32>,settled:bool,
    }
    impl Motion {
        pub fn sample(&mut self,b:&Board,kind:usize,measured:f32){
            let signal=b.slots[kind];
            // Audit 53: a dispatcher may execute two simulation steps.
            // Replay the first tick before applying the second tick's event.
            if b.clock.checked_sub(self.clock)==Some(2) {
                let prior=b.previous[kind];
                let width=if prior.count==signal.count {measured}else{0.};
                self.apply_signal(prior,b.clock-1,kind,width);
            }
            self.apply_signal(signal,b.clock,kind,measured);
        }
        fn apply_signal(&mut self,signal:Signal,clock:u64,kind:usize,measured:f32){
            if clock<self.clock {*self=Self::default();}
            if signal.order==0 {
                *self=Self{clock,..Default::default()};
                return;
            }
            // For a longer gap we cannot date a replacement within it.
            let elapsed=clock-self.clock;
            let changed=signal.order!=self.seen || (signal.left==0 && self.remaining>0);
            let steps=if changed {elapsed.min(1)}else{elapsed};
            self.clock=clock;
            if signal.order!=self.seen {
                self.seen=signal.order;
                self.remaining=signal.left;
                if signal.left>0 {
                    self.count=signal.count;
                    if self.order==0 {
                        self.order=signal.order;
                        self.width=sprite(kind).1;
                        self.inset=START;
                        self.y=None;self.settled=false;
                        return;
                    }
                }
            }
            // Existing explicit combat cancellation remains immediate.
            if signal.left==0 {self.remaining=0;}
            if self.order==0{return;}
            if kind==COMBO && measured.is_finite() && measured>=WIDTH {self.width=measured;}
            for _ in 0..steps {
                self.advance();
                if self.order==0 {break;}
            }
        }
        fn advance(&mut self){
            if self.remaining>0 {
                self.settled=false;
                self.inset=move_axis(self.inset,TARGET,STEP);
                // 0x333bcbc..0x333bcfc: decrease display duration only
                // after MoveTo reaches its destination; exit next step.
                if move_reached([self.inset,0.],[TARGET,0.]) {self.remaining-=1;self.settled=true;}
            } else {
                self.settled=false;
                self.inset=move_axis(self.inset,-self.width,STEP);
                if move_reached([self.inset,0.],[-self.width,0.]) {self.order=0;self.count=0;self.y=None;}
            }
        }
    }
    // Audit 50: exact ELF literal at 0xc66bd4, bytes fe e6 db 2e.
    // 0x333b6f0..0x333b71c computes squared distance after the
    // position update, with two multiplications and one addition.
    const MOVE_TOLERANCE_SQUARED:f32=f32::from_bits(0x2edbe6fe);
    fn move_reached(position:[f32;2],target:[f32;2])->bool{
        let dx=position[0]-target[0];
        let dy=position[1]-target[1];
        dx*dx+dy*dy<MOVE_TOLERANCE_SQUARED
    }
    // MoveTo 0x333b5e8: signed step toward destination; clamp on
    // overshoot. A zero step leaves the coordinate unchanged.
    fn move_axis(current:f32,target:f32,speed:f32)->f32{
        if current==target{return current;}
        if (target-current).abs()<=speed.abs() {return target;}
        current+if target>current {speed.abs()}else{-speed.abs()}
    }
    // Each simulation step moves all notices, then lays out the surviving
    // rows. A row inserted on step one retains its position even if the
    // preceding notice disappears on step two.
    pub fn sample_rows(rows:&mut [Motion;6],board:&Board,displayed:Option<u32>,measured:f32){
        let mut replayed=false;
        for kind in TYPES {
            let item=&mut rows[kind];
            if board.clock.checked_sub(item.clock)==Some(2) {
                let prior=board.previous[kind];
                let width=if kind==COMBO {matching_width(prior,item.count,displayed,measured)}else{0.};
                item.apply_signal(prior,board.clock-1,kind,width);
                replayed=true;
            }
        }
        if replayed {reflow(rows);}
        for kind in TYPES {
            let item=&mut rows[kind];
            let width=if kind==COMBO {
                matching_width(board.slots[kind],item.count,displayed,measured)
            }else{0.};
            item.sample(board,kind,width);
        }
        reflow(rows);
    }
    // ComboModel 0x333c0f0: new row starts below the last actual row
    // using both RectTransform half-heights and the source 40-unit gap.
    // 0x333b378: arrived rows request the running layout cursor at speed 0.
    // The native MoveTo leaves the coordinate unchanged at zero speed.
    // Entering/exiting rows instead contribute their current position.
    // Do not infer a snap or a positive speed from this call.
    // Work in local coordinates relative to the source anchor (300).
    pub fn reflow(rows:&mut [Motion;6]){
        let mut kinds=TYPES;
        kinds.sort_by_key(|&k|rows[k].order);
        let mut previous:Option<(f32,f32)>=None;
        for kind in kinds {
            let item=&mut rows[kind];
            if item.order==0 {continue;}
            let half=sprite(kind).2*0.5;
            if item.y.is_none(){
                item.y=Some(previous.map_or(CENTER_Y,|(y,h)|y-h-half-40.));
            }
            previous=Some((item.y.unwrap(),half));
        }
        let mut cursor=CENTER_Y-300.;
        for kind in kinds {
            let item=&mut rows[kind];
            if item.order==0 {continue;}
            let half=sprite(kind).2*0.5;
            if item.settled {
                if cursor!=0. {cursor-=half;}
                item.y=Some(move_axis(item.y.unwrap()-300.,cursor,0.)+300.);
            }else{
                cursor=item.y.unwrap()-300.;
            }
            cursor-=half+40.;
        }
    }
    // Preserve insertion order while an expired row slides out. Compact
    // only after it has actually cleared the viewport.
    pub fn center(orders:&[u64;6],kind:usize)->f32{
        let mut y=CENTER_Y;
        for i in TYPES {
            if orders[i]>0 && orders[i]<orders[kind] {y-=sprite(i).2+40.;}
        }
        y
    }
    #[cfg(test)]
    mod tests {
        use super::*;
        #[test]
        fn native_axis_and_vertical_pass_keep_unsettled_rows_at_actual_y(){
            assert_eq!(move_axis(-600.,245.,30.),-570.);
            assert_eq!(move_axis(240.,245.,30.),245.);
            assert_eq!(move_axis(245.,-402.,30.),215.);
            assert_eq!(move_axis(260.,224.,0.),260.);
            let mut rows=[Motion::default();6];
            rows[SHOCK]=Motion{order:1,..Default::default()};
            rows[COMBO]=Motion{order:2,..Default::default()};
            reflow(&mut rows);
            assert_eq!((rows[SHOCK].y,rows[COMBO].y),(Some(260.),Some(150.)));
            rows[SHOCK].settled=true;rows[COMBO].settled=true;
            reflow(&mut rows);
            assert_eq!((rows[SHOCK].y,rows[COMBO].y),(Some(260.),Some(150.)));
            rows[SHOCK].settled=false;
            reflow(&mut rows);
            assert_eq!(rows[COMBO].y,Some(150.));
            rows[SHOCK].order=0;
            reflow(&mut rows);
            assert_eq!(rows[COMBO].y,Some(150.));
            rows[HEAD]=Motion{order:3,..Default::default()};
            reflow(&mut rows);
            assert_eq!(rows[HEAD].y,Some(42.));
            rows[COMBO].order=0;
            reflow(&mut rows);
            assert_eq!(rows[HEAD].y,Some(42.));
            rows[HEAD].settled=true;
            reflow(&mut rows);
            assert_eq!(rows[HEAD].y,Some(42.));
        }
        #[test]
        fn move_to_uses_exact_native_squared_distance_and_strict_comparison(){
            assert_eq!(MOVE_TOLERANCE_SQUARED.to_bits(),0x2edbe6fe);
            assert!(move_reached([0.,0.],[0.,0.]));
            assert!(move_reached([0.000006,0.000006],[0.,0.]));
            assert!(!move_reached([0.000008,0.000008],[0.,0.]));
            assert!(!move_reached([0.000011,0.],[0.,0.]));
            assert!(!move_reached([f32::NAN,0.],[0.,0.]));
            assert!(!move_reached([f32::INFINITY,0.],[0.,0.]));
            // No tolerance-based premature removal at a visible distance.
            assert!(!move_reached([-450.,0.],[-402.,0.]));
            assert!(move_reached([move_axis(-420.,-402.,30.),0.],[-402.,0.]));
        }
        #[test]
        fn early_cancel_on_outer_side_moves_to_exit_target_before_removal(){
            let mut b=Board::default();let mut m=Motion::default();
            b.combo(3,3,90);m.sample(&b,COMBO,0.);
            b.tick();m.sample(&b,COMBO,402.);
            assert_eq!(m.inset,-570.);
            b.slots[COMBO].left=0;
            for expected in [-540.,-510.,-480.,-450.,-420.] {
                b.tick();m.sample(&b,COMBO,402.);
                assert_eq!(m.inset,expected);
                assert_ne!(m.order,0);
            }
            b.tick();m.sample(&b,COMBO,402.);
            assert_eq!((m.order,m.inset),(0,-402.));
        }
        #[test]
        fn combo_label_uses_prefab_label_alias_not_hotground_override(){
            let source=[0x3f7efeffu32,0x3f7dfdfe,0x3f038384];
            let rgb=source.map(|bits|(f32::from_bits(bits)*255.).round() as u8);
            assert_eq!(rgb,LABEL_RGB);
            assert_eq!(FONT_SIZE,90.);
            assert_ne!(LABEL_RGB,[255,183,57]);
        }
        #[test]
        fn strike_order_and_block_gate(){
            let (mut a,mut b)=(Board::default(),Board::default());
            b.combo(3,3,90);
            a.hit(&mut b,true,true,false,true,60);
            assert_eq!(a.slots[FIRST].left,0);
            assert_eq!(a.slots[HEAD].left,0);
            assert_eq!(a.slots[CRITICAL].left,60);
            assert_eq!(b.slots[COMBO].left,90);
            b.hit(&mut a,true,true,true,false,60);
            let orders=b.slots.map(|x|x.order);
            assert!(orders[SHOCK]<orders[CRITICAL] && orders[CRITICAL]<orders[FIRST] && orders[FIRST]<orders[HEAD]);
        }
        #[test]
        fn first_strike_once_for_both_sides_and_combined_hit(){
            let (mut a,mut b)=(Board::default(),Board::default());
            a.hit(&mut b,true,true,false,false,60);
            b.hit(&mut a,false,false,false,false,60);
            assert_eq!(a.slots[FIRST].left,60);
            assert_eq!(b.slots[FIRST].order,0);
            let orders=a.slots.map(|s|s.order);
            assert_eq!([center(&orders,FIRST),center(&orders,HEAD),center(&orders,CRITICAL)],[152.,44.,260.]);
            let original=a.slots[FIRST].order;
            let mut first=Motion::default();
            first.sample(&a,FIRST,0.);
            for _ in 0..120{a.tick();first.sample(&a,FIRST,0.);}
            assert_eq!(first.order,0);
            a.hit(&mut b,true,false,false,false,60);
            assert_eq!(a.slots[FIRST].order,original);
            assert_eq!(a.slots[HEAD].left,60);
        }
        #[test]
        fn third_hit_updates_existing_count_and_exits_by_actual_width(){
            for width in [340.,402.] {
                let mut a=Board::default();
                let mut m=Motion::default();
                for n in 1..3 {a.combo(n,3,90);assert_eq!(a.slots[COMBO].order,0);}
                a.combo(3,3,90);m.sample(&a,COMBO,0.);
                for _ in 0..28 {a.tick();m.sample(&a,COMBO,width);}
                assert_eq!(m.inset,240.);
                a.combo(4,3,90);m.sample(&a,COMBO,width);
                assert_eq!((m.count,m.inset),(4,240.));
                for _ in 0..89 {a.tick();m.sample(&a,COMBO,width);}
                assert_eq!(m.inset,TARGET);
                for _ in 0..30 {a.tick();m.sample(&a,COMBO,width);}
                assert_eq!((m.order,m.inset),(0,-width));
            }
        }
        #[test]
        fn combo_source_width_is_independent_of_completed_layout_scale(){
            for width in [340.,402.,470.] {
                for scale in [0.25,0.5,0.75,1.,1.5,2.,3.] {
                    let measured=source_layout_width(width*scale,HEIGHT*scale);
                    assert!((measured-width).abs()<0.001);
                    let signal=Signal{order:1,left:90,count:10};
                    assert_eq!(matching_width(signal,9,Some(9),measured),0.);
                    assert!((matching_width(signal,9,Some(10),measured)-width).abs()<0.001);
                }
            }
            for (w,h) in [(0.,0.),(340.,0.),(0.,68.),(340.,-1.),(f32::NAN,68.),(340.,f32::INFINITY)] {
                assert_eq!(source_layout_width(w,h),0.);
            }
            // Even while a new viewport is presented, keep the old layout
            // in source units until the next complete measurement arrives.
            let mut board=Board::default();let mut motion=Motion::default();
            board.combo(10,3,90);motion.sample(&board,COMBO,0.);
            board.tick();motion.sample(&board,COMBO,source_layout_width(201.,34.));
            assert_eq!(motion.width,402.);
            motion.sample(&board,COMBO,source_layout_width(804.,136.));
            assert_eq!(motion.width,402.);
        }
        #[test]
        fn combo_width_ignores_stale_layout_across_digit_boundaries(){
            let mut a=Board::default();let mut m=Motion::default();
            a.combo(9,3,90);m.sample(&a,COMBO,0.);
            a.tick();m.sample(&a,COMBO,matching_width(a.slots[COMBO],m.count,Some(9),340.));
            assert_eq!(m.width,340.);
            a.combo(10,3,90);
            for _ in 0..3 {
                a.tick();
                let width=matching_width(a.slots[COMBO],m.count,Some(9),340.);
                assert_eq!(width,0.);
                m.sample(&a,COMBO,width);
                assert_eq!((m.count,m.width),(10,340.));
            }
            // Layout for the new label arrives without advancing combat time.
            m.sample(&a,COMBO,matching_width(a.slots[COMBO],m.count,Some(10),402.));
            assert_eq!(m.width,402.);
            a.slots[COMBO].left=0;
            assert_eq!(matching_width(a.slots[COMBO],m.count,Some(10),402.),402.);
            assert_eq!(matching_width(a.slots[COMBO],m.count,Some(9),340.),0.);
            assert_eq!(matching_width(a.slots[COMBO],m.count,Some(10),f32::NAN),0.);
            for _ in 0..40 {a.tick();m.sample(&a,COMBO,0.);}
            assert_eq!((m.order,m.inset),(0,-402.));
        }
        #[test]
        fn shock_and_combo_interruption_are_independent(){
            let (mut a,mut b)=(Board::default(),Board::default());
            a.combo(3,3,90);
            let mut m=Motion::default();m.sample(&a,COMBO,0.);
            for _ in 0..30 {a.tick();m.sample(&a,COMBO,350.);}
            b.hit(&mut a,false,false,false,false,60);b.shock(60);
            a.tick();m.sample(&a,COMBO,350.);
            assert_eq!(m.inset,215.);
            a.combo(3,3,90);a.tick();m.sample(&a,COMBO,350.);
            assert_eq!(m.inset,TARGET);
            assert_eq!((a.slots[SHOCK].left,b.slots[SHOCK].left),(0,60));
            m.sample(&Board::default(),COMBO,350.);assert_eq!(m.order,0);
        }
        #[test]
        fn five_notices_compact_only_after_each_exit_at_all_presentation_rates(){
            // All notices are activated on the same combat tick; compare
            // snapshots under repeated presentation calls on a 60 Hz simulation.
            // This verifies the port's current compaction policy, not native
            // vertical interpolation (pending original ComboModel evidence).
            let mut reference=None;
            for samples in [1,2,4] {
                let (mut a,mut b)=(Board::default(),Board::default());
                a.hit(&mut b,true,true,true,false,60);
                a.combo(9,3,90);
                let mut motion=[Motion::default();6];
                let mut states=Vec::new();
                for tick in 0..=140 {
                    if tick>0 {a.tick();}
                    if tick==10 {a.combo(10,3,80);}
                    for _ in 0..samples {
                        for kind in TYPES {
                            let width=if kind==COMBO {if tick<10 {340.}else{402.}}else{0.};
                            motion[kind].sample(&a,kind,width);
                        }
                    }
                    let order=motion.map(|m|m.order);
                    let y=center(&order,COMBO);
                    match tick {
                        1|30|59|105=>assert_eq!(y,-176.),
                        106|107=>assert_eq!(y,-64.),
                        108|109=>assert_eq!(y,44.),
                        110|111=>assert_eq!(y,152.),
                        112|120=>assert_eq!(y,260.),
                        _=>{}
                    }
                    if tick==89 {assert_eq!(motion[COMBO].count,10);}
                    if tick==130 {assert_eq!((motion[COMBO].order,motion[COMBO].inset),(0,-402.));}
                    states.push((motion.map(|m|(m.order,m.inset,m.count)),y));
                }
                if let Some(expected)=&reference {assert_eq!(&states,expected);}
                else{reference=Some(states);}
                assert!(b.slots.iter().all(|slot|slot.order==0));
                assert!(motion.iter().all(|m|m.order==0));
                // A new round must not retain an old counter or order.
                for kind in TYPES {motion[kind].sample(&Board::default(),kind,0.);}
                assert!(motion.iter().all(|m|m.order==0 && m.count==0));
            }
        }
        #[test]
        fn paired_layout_keeps_first_step_positions_when_leading_notice_exits(){
            for insert in [1,2] {
                let mut board=Board::default();
                board.combo(3,3,90);
                let mut single=[Motion::default();6];
                sample_rows(&mut single,&board,Some(3),402.);
                for _ in 0..138 {
                    board.tick();
                    sample_rows(&mut single,&board,Some(3),402.);
                }
                assert_eq!(single[COMBO].inset,-355.);
                let mut paired=single;
                for step in 1..=2 {
                    board.tick();
                    if step==insert {
                        board.shock(60);
                        board.show(CRITICAL,60,0);
                        board.show(HEAD,60,0);
                    }
                    sample_rows(&mut single,&board,Some(3),402.);
                }
                sample_rows(&mut paired,&board,Some(3),402.);
                assert_eq!(paired[COMBO].order,0);
                let top=if insert==1 {150.}else{260.};
                assert_eq!(paired[SHOCK].y,Some(top));
                assert_eq!(paired[CRITICAL].y,Some(top-110.));
                assert_eq!(paired[HEAD].y,Some(top-218.));
                let state=|m:Motion|(m.order,m.y,m.inset,m.remaining,m.count);
                assert_eq!(single.map(state),paired.map(state));
                sample_rows(&mut paired,&board,Some(3),402.);
                assert_eq!(single.map(state),paired.map(state));
            }
        }
        #[test]
        fn paired_combo_events_match_each_tick_through_refresh_cancel_and_exit(){
            for event_tick in [1,2] {
                let mut a=Board::default();
                let mut b=Board::default();
                let mut single=Motion::default();
                let mut paired=Motion::default();
                let state=|m:Motion|(m.order,m.seen,m.count,m.inset.to_bits(),m.remaining,m.settled,m.width.to_bits());
                for pair in 0..130 {
                    for sub in 1..=2 {
                        a.tick();
                        if sub==event_tick {
                            match pair {
                                3=>a.combo(3,3,90),
                                6=>a.combo(4,3,90),
                                22=>a.combo(5,3,90),
                                24|31=>b.hit(&mut a,false,false,false,false,60),
                                26=>a.combo(6,3,90),
                                47=>a.combo(7,3,90),
                                _=>{}
                            }
                        }
                        single.sample(&a,COMBO,402.);
                    }
                    paired.sample(&a,COMBO,402.);
                    assert_eq!(state(single),state(paired),"event={event_tick} pair={pair}");
                    if pair==24 {assert_eq!(paired.remaining,0);}
                    if pair==26 {assert_eq!(paired.count,6);}
                    if pair==46 {assert_eq!(paired.order,0);}
                }
                assert_eq!(paired.order,0);
            }
        }
        #[test]
        fn paired_steps_and_pause_match_single_ticks_until_exit(){
            let mut board=Board::default();
            let mut single=Motion::default();
            let mut paired=Motion::default();
            board.combo(3,3,90);
            single.sample(&board,COMBO,402.);
            paired.sample(&board,COMBO,402.);
            let state=|m:Motion|(m.order,m.count,m.inset.to_bits(),m.remaining,m.settled);
            for _ in 0..80 {
                for _ in 0..2 {
                    board.tick();
                    single.sample(&board,COMBO,402.);
                }
                paired.sample(&board,COMBO,402.);
                assert_eq!(state(single),state(paired));
                let frozen=state(paired);
                for _ in 0..4 {paired.sample(&board,COMBO,402.);}
                assert_eq!(state(paired),frozen);
            }
            assert_eq!(paired.order,0);
            board.combo(4,3,90);
            paired.sample(&board,COMBO,402.);
            assert_eq!(paired.inset,START);
            paired.sample(&Board::default(),COMBO,402.);
            assert_eq!(paired.order,0);
        }
        #[test]
        fn live_notice_layout_matches_at_30_60_120_fps_on_fixed_60hz(){
            // Integer timebase of 120 units/sec: each fixed tick is 2,
            // each presentation frame is 4, 2 or 1. Compare snapshots at
            // common 30 Hz boundaries, including the live reflow pass.
            let mut reference=None;
            for fps in [30u32,60,120] {
                let mut boards=[Board::default(),Board::default()];
                let mut rows=[[Motion::default();6];2];
                let mut elapsed=0u32;
                let mut tick=0u32;
                let mut accumulator=0u32;
                let mut snapshots=Vec::new();
                let mut first_order=0;
                let mut second_order=0;
                for _ in 0..fps*4 {
                    let frame_units=120/fps;
                    accumulator+=frame_units;
                    elapsed+=frame_units;
                    while accumulator>=2 {
                        accumulator-=2;tick+=1;
                        for b in &mut boards {b.tick();}
                        let (left,right)=boards.split_at_mut(1);
                        let (a,b)=(&mut left[0],&mut right[0]);
                        match tick {
                            1=>{a.hit(b,true,true,true,false,60);a.combo(9,3,90);}
                            10=>a.combo(10,3,90),
                            40=>{b.hit(a,true,true,true,false,60);b.combo(3,3,90);}
                            45=>a.combo(11,3,90),
                            180=>a.combo(3,3,90),
                            _=>{}
                        }
                        if tick==220 {boards=[Board::default(),Board::default()];}
                        for side in 0..2 {
                            for kind in TYPES {
                                // Supply the same source-unit measurement on
                                // each fixed step to isolate animation timing.
                                let w=if kind==COMBO {402.}else{0.};
                                rows[side][kind].sample(&boards[side],kind,w);
                            }
                            reflow(&mut rows[side]);
                        }
                        if tick==1 {first_order=rows[0][COMBO].order;assert_ne!(first_order,0);}
                        if tick==45 {assert_eq!(rows[0][COMBO].order,first_order);}
                        if tick==180 {second_order=rows[0][COMBO].order;assert!(second_order>first_order);}
                        if tick==220 {assert!(rows.iter().flatten().all(|m|m.order==0 && m.count==0 && m.y.is_none()));}
                    }
                    if elapsed%4==0 {
                        snapshots.push(rows.map(|side|side.map(|m|(m.order,m.inset.to_bits(),m.count,m.remaining,m.y.map(f32::to_bits)))));
                    }
                }
                assert_eq!(tick,240);
                assert_eq!(snapshots.len(),120);
                assert!(second_order>first_order);
                if let Some(expected)=&reference {assert_eq!(&snapshots,expected,"fps={fps}");}
                else {reference=Some(snapshots);}
            }
        }
        #[test]
        fn native_hold_starts_at_target_and_repeated_events_refresh_without_reordering(){
            let mut b=Board::default();let mut m=Motion::default();
            b.combo(3,3,90);m.sample(&b,COMBO,0.);
            let first_order=m.order;
            for _ in 0..28 {b.tick();m.sample(&b,COMBO,402.);}
            assert_eq!((m.inset,m.remaining),(240.,90));
            b.tick();m.sample(&b,COMBO,402.);
            assert_eq!((m.inset,m.remaining),(TARGET,89));
            for _ in 0..5 {m.sample(&b,COMBO,402.);}
            assert_eq!(m.remaining,89);
            b.combo(3,3,90);m.sample(&b,COMBO,402.);
            assert_eq!((m.remaining,m.order),(90,first_order));
            for _ in 0..90 {b.tick();m.sample(&b,COMBO,402.);}
            assert_eq!((m.inset,m.remaining),(TARGET,0));
            b.tick();m.sample(&b,COMBO,402.);
            assert_eq!(m.inset,TARGET-STEP);
            for _ in 0..21 {b.tick();m.sample(&b,COMBO,402.);}
            assert_eq!((m.order,m.count),(0,0));
            b.tick();m.sample(&b,COMBO,402.);assert_eq!(m.order,0);
            b.combo(3,3,90);m.sample(&b,COMBO,402.);
            assert!(m.order>first_order);
            assert_eq!((m.inset,m.remaining),(START,90));
        }
        #[test]
        fn pause_reflow_and_sprite_only_exit(){
            let mut b=Board::default();b.shock(60);
            let mut m=Motion::default();m.sample(&b,SHOCK,0.);
            for _ in 0..30 {b.tick();m.sample(&b,SHOCK,0.);}
            for _ in 0..120 {m.sample(&b,SHOCK,0.);}
            assert_eq!((m.inset,m.remaining),(TARGET,58));
            b.combo(3,3,90);
            let mut orders=b.slots.map(|v|v.order);
            assert_eq!(center(&orders,COMBO),148.);
            for _ in 0..76 {b.tick();m.sample(&b,SHOCK,0.);}
            orders[SHOCK]=m.order;
            assert_eq!((m.inset,center(&orders,COMBO)),(-270.,CENTER_Y));
        }
    }
}

pub(crate) mod original_style_bar {
    pub const WIDTH:f32=358.;
    pub const HEIGHT:f32=43.;
    pub const SKEW_DEG:f32=25.;
    pub const BACKGROUND:&str="FightUI.HealthBar_Empty";
    // Source RectTransforms 86/96 nested within 102/103, pivot
    // of the parent is zero on X. Preserve right Y-axis projection.
    pub fn base_rect(side:usize)->[f32;4] {
        let qy=super::original_life_bar::SOURCE_ROTATION_YW[side][0];
        let pivot=super::original_life_bar::SOURCE_ANCHORED_POS[side][0];
        let other=pivot+(1.-2.*qy*qy)*WIDTH;
        [(1365.+pivot.min(other))/2730.,(768.-540.-HEIGHT/2.)/1536.,
          (other-pivot).abs()/2730.,HEIGHT/1536.]
    }
    // StyleBarStrip 0x345c894 / 0x345c8e4 / 0x345c904.
    // Preserve native subtraction order and <=0 immediate update.
    // The Image getter returns clamped fill, unlike raw internal fields.
    #[derive(Debug,Clone,Copy,PartialEq)]
    pub struct Strip {pub displayed:f32,pub target:f32,pub remaining:i32}
    impl Strip {
        pub fn new(value:f32)->Self {Self{displayed:value,target:value,remaining:0}}
        pub fn set(&mut self,value:f32,steps:i32) {
            self.target=value;self.remaining=steps;
            if steps<=0 {self.displayed=value;}
        }
        pub fn render(&mut self) {
            if self.displayed==self.target{return;}
            self.displayed=if self.remaining>=1 {
                self.displayed-(self.displayed-self.target)/self.remaining as f32
            }else{self.target};
            self.remaining-=1;
        }
        pub fn fill(&self)->f32 {self.displayed.clamp(0.,1.)}
    }
    // StylePanel 0x341d58c: for finite nonnegative style gains, add
    // the whole part to the current rank and retain the remainder.
    // At the last rank, saturate to one. Lower ranks fill immediately.
    // Keep greatest attained rank separately; ResetStyle preserves it.
    #[derive(Debug,Clone,PartialEq)]
    pub struct Panel {pub strips:Vec<Strip>,pub current:usize,pub maximum:usize}
    impl Panel {
        pub fn new(count:usize)->Self {
            assert!(count>0);Self{strips:vec![Strip::new(0.);count],current:0,maximum:0}
        }
        pub fn reset(&mut self){
            self.current=0;
            for strip in &mut self.strips {strip.set(0.,0);}
        }
        pub fn increase(&mut self,gain:f32) {
            assert!(gain.is_finite()&&gain>=0.);
            let total=self.strips[self.current].fill()+gain;
            let whole=total.trunc() as usize;
            let next=self.current.saturating_add(whole);
            let (rank,fraction)=if next>=self.strips.len(){(self.strips.len()-1,1.)}
                else{(next,total%1.)};
            if rank!=self.current {
                for strip in &mut self.strips[..rank]{strip.set(1.,0);}
                self.maximum=self.maximum.max(rank);
                self.current=rank;
            }
            self.strips[rank].set(fraction,0);
        }
        // StylePanel.Render 0x341d2f4: current strip only, never
        // demote a completed rank. Configured decay is per second.
        pub fn decay(&mut self,per_second:f32,divisor:u32) {
            assert!(divisor>0);
            let delta=(per_second/-60.)/divisor as f32;
            let strip=&mut self.strips[self.current];
            strip.set((strip.fill()+delta).max(0.),0);
        }
    }
    // 0x341d144: the first occurrence stores zero; repeats use -(old+1).
    pub fn repetition_exponent(previous:Option<i32>)->i32 {
        previous.filter(|n|*n>=0).map_or(0,|n|!n)
    }
    pub fn skew_ratio()->f32 { HEIGHT*SKEW_DEG.to_radians().tan()/WIDTH }
    pub fn bounds(side:usize)->[f32;4] {
        let mut r=base_rect(side);
        let extension=r[2]*skew_ratio();
        if side==0 { r[0]-=extension; }
        r[2]+=extension;
        r
    }
    pub fn label(side:usize,width:f32,height:f32)->[f32;4] {
        let w=if side==0 {width} else {width*(1.-2.*0.00555547_f32.powi(2))};
        let x=if side==0 {-637.99994} else {638.0039-w};
        [(1365.+x)/2730.,(768.-478.-height/2.)/1536.,w/2730.,height/1536.]
    }

    #[derive(Debug,Clone,Default)]
    pub struct Controller {
        panel:Option<Panel>,
        repeats:std::collections::BTreeMap<(String,String),i32>,
    }
    impl Controller {
        pub fn rank(&self)->usize { self.panel.as_ref().map_or(0,|p|p.current) }
        pub fn fill(&self,index:usize)->f32 {
            self.panel.as_ref().and_then(|p|p.strips.get(index)).map_or(0.,Strip::fill)
        }
        pub fn value(&self)->f32 { self.rank() as f32+self.fill(self.rank()) }
        pub fn tick(&mut self,decay:f32) {
            if let Some(p)=&mut self.panel {p.decay(decay,1);}
        }
        // 0x3e1f1d0 resolves to powf via the original ELF jump slot.
        // 0x341d144: global gain * current rank * repeat power * attack.
        pub fn hit(&mut self,count:usize,key:(&str,&str),base:f32,level:f32,penalty:f32,attack:f32) {
            if count==0 || !attack.is_finite() || attack<0. {return;}
            let n=self.repeats.entry((key.0.to_owned(),key.1.to_owned())).or_insert(-1);
            let exponent=repetition_exponent(Some(*n));
            *n=n.saturating_add(1);
            let power=if penalty>0. {penalty.powf(exponent as f32)} else {1.};
            let gain=base*level*power*attack;
            if gain.is_finite() && gain>0. {
                self.panel.get_or_insert_with(||Panel::new(count)).increase(gain);
            }
        }
    }
    #[cfg(test)]
    mod tests {
        use super::*;
        #[test]
        fn original_repeat_sequence_and_fixed_second() {
            let mut state=Controller::default();
            for expected in [0.5,0.75,0.875,0.9375] {
                state.hit(6,("a","x"),0.5,1.,2.,1.);
                assert_eq!(state.value(),expected);
            }
            for _ in 0..60 {state.tick(0.08);}
            assert!((state.value()-0.8575).abs()<0.00001);
            state.hit(6,("b","x"),0.5,1.,2.,1.);
            assert_eq!(state.rank(),1);
            assert!((state.fill(1)-0.3575).abs()<0.00001);
        }
        #[test]
        fn confirmed_hits_are_scoped_by_actor_move_and_attack() {
            let mut a=Controller::default();
            let b=Controller::default();
            for (key,expected) in [(("a","x"),0.5),(("a","x"),0.75),(("b","x"),1.25),(("a","y"),1.75)] {
                a.hit(3,key,0.5,0.5,2.,2.);
                assert_eq!(a.value(),expected);
            }
            assert_eq!(b.value(),0.);
            a.tick(60.);
            assert_eq!(a.value(),1.);
            assert_eq!([a.fill(0),a.fill(1),a.fill(2)],[1.,0.,0.]);
            a.hit(3,("a","x"),0.5,1.,2.,1.);
            assert_eq!(a.value(),1.125);
            a.hit(3,("a","z"),5.,1.,2.,1.);
            assert_eq!(a.rank(),2);
            assert_eq!(a.fill(2),1.);
        }
        #[test]
        fn style_bounds_keep_inner_edge_and_label_pivot() {
            for i in 0..2 {
                let b=base_rect(i);let r=bounds(i);
                assert!(((r[2]/b[2]-1.)-skew_ratio()).abs()<1e-6);
                assert!(((r[0]-b[0])+(r[2]-b[2])*(1-i) as f32).abs()<1e-6);
                let l=label(i,128.,48.);
                assert!((((l[0]+l[2]*i as f32)*2730.-1365.).abs()-638.).abs()<0.01);
            }
        }
        #[test]
        fn source_strip_interpolation_and_instant_set() {
            let mut s=Strip::new(0.);s.set(1.,4);
            for expected in [0.25,0.5,0.75,1.] {s.render();assert_eq!(s.fill(),expected);}
            s.set(0.25,-1);assert_eq!(s.fill(),0.25);
            s.set(1.5,0);assert_eq!(s.displayed,1.5);assert_eq!(s.fill(),1.);
        }
        #[test]
        fn native_rank_carry_saturates_and_reset_retains_peak() {
            let mut p=Panel::new(4);p.increase(0.75);p.increase(0.5);
            assert_eq!(p.current,1);assert_eq!(p.strips[0].fill(),1.);assert_eq!(p.strips[1].fill(),0.25);
            p.increase(10.);assert_eq!(p.current,3);assert!(p.strips.iter().all(|s|s.fill()==1.));
            p.reset();assert_eq!(p.current,0);assert_eq!(p.maximum,3);
            assert!(p.strips.iter().all(|s|s.fill()==0.));
        }
        #[test]
        fn native_decay_does_not_demote_and_repeats_are_negative() {
            let mut p=Panel::new(3);p.increase(1.25);
            p.decay(15.,1);assert_eq!(p.strips[1].fill(),0.);assert_eq!(p.current,1);
            assert_eq!(p.strips[0].fill(),1.);
            assert_eq!(repetition_exponent(None),0);
            assert_eq!(repetition_exponent(Some(0)),-1);
            assert_eq!(repetition_exponent(Some(1)),-2);
        }
        #[test]
        fn source_style_rect_is_separate_from_health() {
            let l=base_rect(0);let r=base_rect(1);
            assert!((l[0]*2730.-695.).abs()<0.001);
            assert!((l[1]*1536.-206.5).abs()<0.001);
            assert!((l[2]*2730.-358.).abs()<0.001);
            assert!(((r[0]+r[2])*2730.-2035.0018).abs()<0.001);
        }
    }
}

mod original_round_markers {
    // ViewerFight RectTransforms 89/73; right uses the same Y quaternion
    // as PlayerLifeBar. The serialized panel has pivot (1,.5).
    // Audit 33: each HD source Sprite 32/33/40 is 66x48;
    // SD is 33x24, and the SF3 remaster variants are also 66x48.
    // Init (0x341db04..0x341db18) sums widths and takes max height.
    pub const SLOT_SIZE:[f32;2]=[66.,48.];
    pub fn slot_width(count:usize)->f32 {if count==0{0.}else{100./count as f32}}
    pub fn panel_rect(side:usize,count:usize)->[f32;4] {
        let pivot=if side==0{-125.}else{125.0355224609375};
        let qy=super::original_life_bar::SOURCE_ROTATION_YW[side][0];
        let other=pivot-(1.-2.*qy*qy)*SLOT_SIZE[0]*count as f32;
        [(1365.+pivot.min(other))/2730.,(768.-540.-24.)/1536.,
         (other-pivot).abs()/2730.,if count==0{0.}else{SLOT_SIZE[1]/1536.}]
    }
    // Serialized RoundsPanel 142 (left), 135 (right). Same aliases
    // for both sides, with the original root projection applied separately.
    // The native mode==17 selects _pvpRoundDone; its port mapping is not
    // yet verified, so the current live caller explicitly requests story.
    pub fn sprite_alias(side:usize,index:usize,wins:usize,pvp:bool)->&'static str {
        if index>=wins {"FightUI.Round_Undone"}
        else if pvp&&side==0 {"FightUI.RoundBlue_Done"}
        else {"FightUI.Round_Done"}
    }
    #[cfg(test)]
    mod tests {
        use super::*;
        #[test]
        fn source_round_panels_keep_inner_pivot_and_projection() {
            let l=panel_rect(0,2);let r=panel_rect(1,2);
            assert!((l[0]*2730.-1108.).abs()<0.001);
            assert!(((l[0]+l[2])*2730.-1240.).abs()<0.001);
            assert!((r[0]*2730.-1490.0355).abs()<0.001);
            assert!((l[1]*1536.-204.).abs()<0.001);
            assert_eq!(l[1],r[1]);assert_eq!(l[3],r[3]);
            assert!(r[2]<l[2]);
        }
        #[test]
        fn dynamic_round_panels_keep_sprite_size_for_every_supported_count() {
            for side in 0..2 {
                let pivot=if side==0{1240.}else{1490.0355};
                let qy=super::super::original_life_bar::SOURCE_ROTATION_YW[side][0];
                let projected=(1.-2.*qy*qy).abs()*66.;
                for count in 0..=5 {
                    let r=panel_rect(side,count);
                    let edge=if side==0{r[0]+r[2]}else{r[0]};
                    assert!((edge*2730.-pivot).abs()<0.001);
                    if count==0 {assert_eq!(r[2],0.);assert_eq!(r[3],0.);}
                    else {
                        assert!((r[2]*2730.-projected*count as f32).abs()<0.001);
                        assert!((r[2]*2730.*slot_width(count)/100.-projected).abs()<0.001);
                        assert!((r[3]*1536.-48.).abs()<0.001);
                    }
                }
            }
        }
        #[test]
        fn source_round_victory_aliases_cover_counts_and_reset() {
            for side in 0..2 {
                for count in 0..=5 {
                    for wins in 0..=count+1 {
                        for i in 0..count {
                            assert_eq!(sprite_alias(side,i,wins,false),if i<wins{"FightUI.Round_Done"}else{"FightUI.Round_Undone"});
                        }
                    }
                    for i in 0..count {assert_eq!(sprite_alias(side,i,0,true),"FightUI.Round_Undone");}
                }
            }
            assert_eq!(sprite_alias(0,0,1,true),"FightUI.RoundBlue_Done");
            assert_eq!(sprite_alias(1,0,1,true),"FightUI.Round_Done");
        }
    }
}

// Source audit 32: ViewerFight::Reset at 0x315b450 initializes
// total_seconds*60+1, then invokes LOFDANPEJFB once. 0x315b578
// decrements the frame counter, divides by 60 (signed truncation),
// clamps displayed seconds at zero and prefixes one zero below ten.
// The Rust fight remains the authority for round expiration; this
// module never advances or changes its gameplay counter.
mod original_round_timer {
    pub const SOURCE_RECT:[f32;4]=[1265./2730.,-40./1536.,200./2730.,300./1536.];
    // RoundTimer LabelAlias 146, SHA256 452a87bd93c6aaf4530a3b08804c3239238a07896467eb56467a4e447c22c594:
    // serialized base size 200, RGBA (255,217,160,255), middle center.
    // Shadow 141, SHA256 8814d2a6f17a7d52d36d51a5210e3b4857ec312fa8d7a306aaad075d10f615e4:
    // black alpha .5, Unity offset (2,-3). Bevy Y increases downward.
    pub const SOURCE_FONT_SIZE:f32=200.;
    // Russian LabelAlias locale scale from the original localization.xml.
    pub const LOCALE_SCALE:f32=0.69;
    pub fn canvas_scale(w:f32,h:f32)->f32 {(w/2730.).min(h/1536.).max(0.)}
    pub fn shadow_offset(scale:f32)->[f32;2] {[2.*scale,3.*scale]}
    pub fn display(remaining:u32)->String {format!("{:02}",remaining/60)}
    #[cfg(test)]
    mod tests {
        use super::*;
        #[test]
        fn source_timer_metrics_follow_uniform_canvas_scale() {
            assert_eq!(canvas_scale(2730.,1536.),1.);
            assert_eq!(canvas_scale(1365.,768.),0.5);
            assert_eq!(canvas_scale(2000.,768.),0.5);
            assert_eq!(shadow_offset(0.5),[1.,1.5]);
            assert_eq!(shadow_offset(1.),[2.,3.]);
            assert!((SOURCE_FONT_SIZE*LOCALE_SCALE-138.).abs()<1e-5);
        }
        #[test]
        fn source_timer_boundary_checkpoints() {
            for (ticks,want) in [(0,"00"),(1,"00"),(59,"00"),(60,"01"),(61,"01"),
                (599,"09"),(600,"10"),(3599,"59"),(3600,"60"),(5940,"99"),(6000,"100")] {
                assert_eq!(display(ticks),want,"{ticks}");
            }
        }
        #[test]
        fn source_timer_reset_and_first_step() {
            for seconds in [1,9,10,60,99] {
                let initial=seconds*60+1;
                assert_eq!(display(initial-1),format!("{seconds:02}"));
                assert_eq!(display(initial-2),format!("{:02}",seconds-1));
            }
        }
    }
}
'''
edit("src/ui.rs",lambda s:s+life_bar_kernel)
# Bevy 0.16.1 UiMaterial: rasterize the native skewed quad by its inverse
# affine map. The original sprite stays unchanged; UV clipping is applied
# only after undoing the skew and right-side root projection.
shader=R/"assets/shaders/rf_health_skew.wgsl"
shader.parent.mkdir(parents=True,exist_ok=True)
shader.write_text(r'''
#import bevy_ui::ui_vertex_output::UiVertexOutput
@group(1) @binding(0) var<uniform> params: vec4<f32>;
@group(1) @binding(1) var art: texture_2d<f32>;
@group(1) @binding(2) var art_sampler: sampler;
@fragment
fn fragment(in: UiVertexOutput) -> @location(0) vec4<f32> {
    // Icon and radial expiration share the UI texture binding. Sample before
    // branching to keep implicit derivatives valid on mobile GPU backends.
    if params.w >= 2.0 {
        let texel = textureSampleLevel(art, art_sampler, in.uv, 0.0);
        let delta = in.uv - vec2<f32>(0.5);
        let turn = fract(atan2(delta.x, -delta.y + 0.0000001) / 6.28318530718 + 1.0);
        let covered = params.w < 3.0 || (params.x > 0.0 && turn <= params.x);
        return vec4<f32>(texel.rgb, select(0.0,texel.a * params.y,covered));
    }
    let x = select(in.uv.x, 1.0-in.uv.x, params.y > 0.5);
    let u = x*(1.0+params.z)-params.z+params.z*in.uv.y;
    let color = textureSample(art, art_sampler, vec2<f32>(clamp(u,0.0,1.0),in.uv.y));
    if params.x <= 0.0 || u < 1.0-params.x || u > 1.0 {
        return vec4<f32>(0.0);
    }
    return color;
}
''',encoding="utf-8")
def editor(s):
 s=rep(s,"e.draft.pick(local)","e.draft.pick_for(local,size.x*VIEW[2]/(size.y*VIEW[3]))")
 s=rep(s,"pub fn sync(s:Res<Session>","pub fn sync(w:Query<&Window,With<PrimaryWindow>>,s:Res<Session>")
 s=rep(s,"if s.screen!=Screen::ControlSettings||(!s.is_changed()&&!p.is_changed()&&!e.is_changed()){return;}let d=","if s.screen!=Screen::ControlSettings{return;}let aspect=w.single().ok().filter(|w|w.height()>0.).map(|w|w.width()*VIEW[2]/(w.height()*VIEW[3])).unwrap_or(l::SOURCE_ASPECT);let d=")
 s=rep(s,"if a.1{d.stick()}else{d.rect(a.0)}","if a.1{d.stick_for(Vec2::ZERO,aspect)}else{d.rect_for(a.0,aspect)}")
 s=rep(s,"d.hit(o.0)","d.hit_for(o.0,aspect)")
 s=rep(s,"d.counter_rect(a.0)","d.counter_for(a.0,aspect)")
 # Drag input is in displayed coordinates; undo the same anchor transform before saving.
 s=rep(s,"let offset=Vec2::from_array(e.draft.get(id).center)-local;","let offset=Vec2::from_array(e.draft.get(id).center)-l::unadapt_point(id,local,size.x*VIEW[2]/(size.y*VIEW[3]));")
 s=rep(s,"e.draft.move_to(id,to_view(pos)+offset)","e.draft.move_to(id,l::unadapt_point(id,to_view(pos),size.x*VIEW[2]/(size.y*VIEW[3]))+offset)")
 s=rep(s,'(ControlId::Magic,"100%")','(ControlId::Magic,"")')
 return s
edit("src/control_editor.rs",editor)
edit("src/control_layout.rs",lambda s:rep(s,"pub fn center(r:[f32;4])->Vec2",'''pub fn unadapt_point(id:ControlId,p:Vec2,aspect:f32)->Vec2{
 let aspect=if aspect.is_finite()&&aspect>0.{aspect}else{SOURCE_ASPECT};
 let (ax,ay)=anchors(id);let a=Vec2::new(ax,ay);
 a+(p-a)/Vec2::new((SOURCE_ASPECT/aspect).min(1.),(aspect/SOURCE_ASPECT).min(1.))
}
pub fn center(r:[f32;4])->Vec2'''))
def register_hud(s):
 s=rep(s,"ui::control_positions,ui::joystick_art","ui::control_positions,ui::joystick_art,ui::responsive_hud,ui::timer_metrics,ui::original_identity,ui::style_update,ui::perk_update")
 # Keep the original scheduler anchor for apply_autumn_dojo_leaf_camera.py
 # and other downstream overlays. Bevy's explicit dependency orders health
 # sampling after core::tick even when those overlays extend the chain.
 return rep(s,".add_systems(FixedUpdate, core::tick)",".add_plugins(UiMaterialPlugin::<ui::HealthMaterial>::default())\n        .init_resource::<ui::HealthModeState>()\n        .add_systems(FixedUpdate, core::tick)\n        .add_systems(FixedUpdate, ui::health_fixed.after(core::tick))")
edit("src/lib.rs",register_hud)
(R/"analysis/original_battle_hud_report.json").write_text(json.dumps({
 "source_controller":"417ae4247a7074cffa8214cf1165bb6b","source_hud":"b11ce08164ff9cc48bb528b55f14a4fa",
 "source_player":assets["player_name"],"source_avatar":assets["player_avatar"],"retained_avatar_count":len(avatars),
 "active_perks":{"additional_panel":"port-only text badges, reserved outer gutter; original name font; suppressed during intersecting original notices","rect_ids":[94,77],"icons":30,"optional_zone_slots":[26,27,28,29],"mythic_sets_added":7,"pulse_ticks":[15,30],"pulse_kernel":"native f32 interpolation order 0x2fe2858..0x2fe28c8","stack_label":12,"capacity":5,"capacity_source":"serialized PerkIcons.RowCapacity; native 0x3532ff8 uses continuous horizontal spacing","spacing":[60,60],"stack_shift":[-6,6],"expiration_visibility":"source ModIcon ShowExpiration plus finite active timer; audit 45","fade_ticks":[60,30],"fade_kernel":"native float32 reciprocal accumulation 0x2fe2c78/0x2fe2d6c","simultaneous_order":"first observed contact for nine timed effects; atlas fallback for ties and unsampled sources","native_container":{"step_address":"0x30154a0","step":10,"layout_address":"0x3532ff8","render_address":"0x3533220","group_address":"0x353262c","group_layout_live":True,"group_sort":"0x2fe2a08 rereads mutable signed descriptor fields +0x30/+0x34 on insert; increment last pulse at 0x30159c0; explicit keys only","live_step_phase":"previous target before item update; next target after deletion"},"runtime_verified":False},
 "notices":{"strike_order":["shock","Critical","First_Strike","Head_Hit"],"duration":60,"gap":40,"runtime_verified":False},
 "combo":{"rect_ids":[84,107],"sprite":"FightUI.Combo","size":[275,68],"min_hits":3,"time":90,"step":30,"width_binding":"only measured layout matching displayed combat count; normalize against same layout height; clear text on completed exit","joint_notice_test":"five kinds, exit compaction and repeated samples; native layout model 0x333b378/0x333c0f0 with source half-heights; literal zero-speed MoveTo leaves positions unchanged","label_source":{"prefab":"e834d1c7452cdd44ca2058ee3605e4f1","object":14,"rgb":[254,253,131],"font_size":90,"hotground_override_excluded":True},"native_timer":"0x333bbcbc..0x333bcfc: live Motion owns display duration, decrements after reaching horizontal target; combat combo timer separate; native squared-distance tolerance 0xc66bd4 = f32 bits 0x2edbe6fe, strict post-step comparison; live axis clamp and zero-speed vertical pass; audit 53: fixed dispatch path confirmed, paired ticks replay previous and current signals; runtime cadence and visual reflow unverified","fixed_fps_model":"30/60/120 presentation frames; 60 fixed ticks; both sides and live reflow; equal source-width input; no device claim","runtime_verified":False},
 "style_bar":{"rect_ids":[86,96],"panel_ids":[102,103],"background_ids":[130,132],"background":"FightUI.HealthBar_Empty","width":358,"height":43,"skew":25,"native_kernel":"StyleBarStrip/StylePanel","live_binding":"confirmed_hit_layers","label_ids":[76,104],"style_settings_verified":True,"style_scoring_verified":False},
 "round_markers":{"rect_ids":[89,73],"controller_ids":[142,135],"layout_ids":[145,115],"init":"0x341d938","update":"0x341d83c","source_aliases":["FightUI.Round_Undone","FightUI.Round_Done","FightUI.RoundBlue_Done"],"native_dynamic_dimensions_verified":True,"hd_sprite_size":[66,48],"sd_sprite_size":[33,24],"slot_limit_port":5,"layout_spacing":0,"device_verified":False,"pvp_mode_mapping_verified":False},
 "round_timer":{"rect_id":75,"label_id":146,"shadow_id":141,"rect":assets["timer_rect"],"native_update":"0x315b578","native_reset":"0x315b450","display_seconds_divisor":60,"font_size":200,"label_rgba":[255,217,160,255],"shadow_rgba":[0,0,0,0.5],"shadow_offset_unity":[2,-3],"special_mode_text_verified":False,"android_verified":False},
 "mod_vs_portraits":mod_vs_portraits,
 "changes":["original anchor-based uniform pixel scaling for artwork and touch targets","legacy roll/grab slots retained for old saves but not displayed or picked","legacy status/mythic-name overlays removed; separate port-only state panel retained","original name font bindings","original profile and opponent avatar references","preserve separate VS/FIGHT"],
 "limitations":["Native joystick gesture timing not recovered: diagonal down movement and close directional punch are port bindings","Avatar matching requires an exact source Avatar key","Raid charge action and native progress animations are not recovered in this overlay","No Android screenshot comparison yet"]
},ensure_ascii=False,indent=2),encoding="utf-8")
# Report actual packaged sprites without claiming missing assets exist.
health_art={}
for name in ("HealthBar_Empty","HealthBar_Full","HealthBar_Hit","HealthBarBlue_Full","HealthBarBlue_Hit","Raid_HealthBar_Full"):
    p=R/"assets"/"original_ui"/("FightUI."+name+".png")
    health_art[name]={"exists":p.is_file(),"sha256":hashlib.sha256(p.read_bytes()).hexdigest() if p.is_file() else None}
print("RF_HEALTH_PACKAGED_SPRITES "+json.dumps(health_art,sort_keys=True))
style_rules=json.loads((R/"assets/data/combat_rules_preview11.json").read_text(encoding="utf-8"))
style_rows=style_rules.get("styles",[])
style_art={}
for row in style_rows:
    for key in ("BarImage","TextImage"):
        alias=row.get(key)
        if alias:
            p=R/"assets/original_ui"/(alias+".png")
            style_art[alias]={"exists":p.is_file(),"sha256":hashlib.sha256(p.read_bytes()).hexdigest() if p.is_file() else None}
print("RF_STYLE_CONFIG "+json.dumps({"rows":style_rows,"factors":{k:v for k,v in style_rules.items() if k.startswith("style_")},"art":style_art},ensure_ascii=False,sort_keys=True))
# Expose the exact live code anchors needed to replace the existing renderer.
# The complete Rust sources are staged from the verified release by CI.
# Do not infer the live health/max fields, scheduler or Bevy ImageNode API
# from the pure reference kernel.
def health_runtime_windows(path,pattern,radius=5):
    lines=(R/path).read_text(encoding="utf-8").splitlines()
    hits=[i for i,line in enumerate(lines) if re.search(pattern,line)]
    indices=sorted({j for i in hits for j in range(max(0,i-radius),min(len(lines),i+radius+1))})
    return [{"line":i+1,"text":lines[i]} for i in indices]
runtime={
    "ui":health_runtime_windows("src/ui.rs",r"\bHealth\b|HealthBar_Empty|HealthBar_Full",5),
    "schedule":health_runtime_windows("src/lib.rs",r"ui::|FixedUpdate|Time::<Fixed>",3),
    "actor":health_runtime_windows("src/core.rs",r"\b(?:pub\s+)?(?:hp|max_hp|hp_max|maxhp|health|max_health)\s*:",3) if (R/"src/core.rs").is_file() else [],
    "manifest":health_runtime_windows("Cargo.toml",r"^bevy\s*=",1),
}
# Exclude appended pure reference module from the live source windows.
runtime["ui"]=[r for r in runtime["ui"] if r["line"] < (R/"src/ui.rs").read_text(encoding="utf-8").split("mod original_life_bar {",1)[0].count("\n")+1]
print("RF_HEALTH_RUNTIME_ANCHORS "+json.dumps(runtime,ensure_ascii=False))
print("Applied original battle HUD geometry, source portraits, and consolidated controls")

def style_damage(s):
 # Reuse the game's confirmed, unblocked combo count. Keep the HUD clock
 # in the same fixed tick as the hit window, including hitstop and pause.
 s=rep(s,"pub combo_left:u32,","pub combo_left:u32,pub(crate) notices:crate::ui::original_combo::Board,pub(crate) perk_arrivals:crate::ui::original_perks::Arrivals,")
 s=rep(s,"if s.combo_left==0{s.combo=0;}","if s.combo_left==0{s.combo=0;}s.notices.tick();")
 # Observe the actual transition into shock; do not roll chance a second time.
 signature="pub fn on_damage(a:&mut Actor,b:&mut Actor,actual:f32,source:Source,blocked:bool,head:bool,critical:bool,seed:&mut u64){"
 s=rep(s,signature,signature+'''
 // Observe both sides at contact boundaries. Combat remains the only writer of timers.
 fn observe_perks(actor:&mut Actor){
  let st=&actor.status;
  let timers=[st.bleed,st.poison,st.regen,st.shield,st.frenzy,st.overheat,st.weak,st.stun,st.bomb];
  actor.damage_state.perk_arrivals.observe(timers);
 }
 observe_perks(a);observe_perks(b);
 let was_loose=b.damage_state.loosen>0;
 apply_damage_state(a,b,actual,source,blocked,head,critical,seed);
 observe_perks(a);observe_perks(b);
 if actual>0. {
  let shock=!was_loose && b.damage_state.loosen>0;
  let cfg=rules();
  let state=&mut a.damage_state;
  state.notices.hit(&mut b.damage_state.notices,head,critical,shock,blocked,cfg.announcement);
  if !blocked {state.notices.combo(state.combo,cfg.combo_min,cfg.combo_time);}
 }
}
'''+signature.replace("pub fn on_damage","fn apply_damage_state"))
 s=rep(s,'pub style:f32,','pub style:f32,pub(crate) style_controller:crate::ui::original_style_bar::Controller,')
 s=rep(s,'s.style=(s.style-r.style_decay/60.).max(0.);','s.style_controller.tick(r.style_decay);s.style=s.style_controller.value();')
 s=rep(s,'(a.damage_state.style.floor() as usize).min(rules().styles.len()-1)','a.damage_state.style_controller.rank()')
 s=rep(s,'a.damage_state.style=(a.damage_state.style+r.style_gain).min((r.styles.len()-1) as f32);','')
 s=rep(s,'b.damage_state.style=(b.damage_state.style-r.style_penalty).max(0.);','')
 s=rep(s,'let before=a.damage_state.style;on_damage(a,b,result,source,blocked,head,critical,seed);if result>0.&&!blocked{if let Some(r)=rule{a.damage_state.style=(before+rules().style_gain*r.style_factor.max(0.)).min((rules().styles.len()-1) as f32);}}result',
 '''if result>0. && !blocked {
     let cfg=rules();
     let clip=a.clip();
     let (id,attack)=rule.map_or(("",1.),|r|(r.attack_id.as_str(),r.style_factor));
     let state=&mut a.damage_state;
     let level=STYLE_LEVEL_FACTORS[state.style_controller.rank()];
     state.style_controller.hit(cfg.styles.len(),(clip,id),cfg.style_gain,level,cfg.style_penalty,attack);
     state.style=state.style_controller.value();
 }
 on_damage(a,b,result,source,blocked,head,critical,seed);result''')
 return s+'\nconst STYLE_LEVEL_FACTORS:&[f32]=&'+json.dumps(style_factors)+';\n'
# Use the supplied level order and the actual sprite dimensions for each caption.
def style_assets(rows):
 import struct,math
 # Original HD Sprite rectangles on the 2730 x 1536 canvas. The packed
 # PNG can come from the SD atlas, so pixel dimensions are not layout units.
 labels={"":(0,0),"FightUI.Hard":(226,71),"FightUI.Brutal":(320,74),
         "FightUI.Aggressive":(531,77),"FightUI.Crazy":(350,92),"FightUI.Fantastic":(559,93)}
 assert [row.get("TextImage","") for row in rows]==list(labels),"style rank order changed"
 factors=[];art=[]
 for row in rows:
    bar=row["BarImage"];label=row.get("TextImage") or ""
    width,height=labels[label]
    for alias in (bar,label):
        if not alias:continue
        assert re.fullmatch(r"[\w.\-]+",alias),alias
        path=R/"assets/original_ui"/(alias+".png")
        with path.open("rb") as f:header=f.read(24)
        assert header[:8]==b"\x89PNG\r\n\x1a\n",path
        assert min(struct.unpack(">II",header[16:24]))>0,path
    art.append('('+json.dumps(bar)+','+json.dumps(label)+f',{width}.,{height}.)')
    # Audit 35: 0x30e1234 reads the StyleMultiplier float at row+0x28.
    # An absent field indicates a schema change, never assume a unit multiplier.
    factor=float(row["StyleMultiplier"])
    assert math.isfinite(factor) and factor>=0
    factors.append(factor)
 return factors,"\nconst STYLE_ART:&[(&str,&str,f32,f32)]=&["+','.join(art)+"];\n"
for alias in ("Combo","First_Strike","Head_Hit","Critical","shock"):
 assert (R/"assets/original_ui"/("FightUI."+alias+".png")).is_file(),alias
assert style_rules["announcement"]==60
style_factors,style_table=style_assets(style_rows)
# Reject drift between the packaged data and internalSettings.xml (audit 35).
assert [float(style_rules[k]) for k in ("style_gain","style_decay","style_penalty")]==[0.5,0.08,2.0]
assert (style_rules["combo_min"],style_rules["combo_time"])==(3,90)
assert style_factors==[1.0]*6
edit("src/damage.rs",style_damage)
# ModIcon names and atlas path verified by original fight-entry audit 40.
def perk_assets(root,apk):
 from PIL import Image
 aliases=["SkillsEnch01.Enchantment"+n for n in (
    "Bleeding_Red","Intoxication_Red","Regeneration_Blue","Shielding_Blue","Frenzy_Blue",
    "Overheat_Blue","Weakness_Red","Stun_Red","TimeBomb_Red")]
 aliases+=["SkillsEnch02.TimeShift_active","SkillsEnch02.TimeShift_Cooldown",
    "SkillsEnch02.NeoWanderer_Stack","SkillsEnch02.NeoWanderer_Active","SkillsEnch02.NeoWanderer_CD",
    "SkillsEnch01.EnchantmentWarlock_Full","SkillsEnch02.magma_base","SkillsEnch02.magma_active",
    "SkillsEnch02.EnchantmentKarcerHunger","SkillsEnch02.WindMaker_Effect","SkillsEnch02.WindMaker_Cooldown",
    "SkillsEnch02.PlotTwist_Stolen","SkillsEnch02.PlotTwist_CoolDown","SkillsEnch02.PlotTwist_Ready",
    "SkillsEnch01.enchantment_cordyceps_charging","SkillsEnch01.enchantment_cordyceps_active",
    "SkillsEnch01.enchantment_cd"]
 zone=["SkillsEnch01.IconAdamantiumArmor","SkillsEnch02.EmpoweredConterAttack",
       "SkillsEnch01.IconCriticalChance","Icons02.IconBlockBreaker"]
 aliases+=zone+["Icons01.IconExpiration"]
 assert len(set(aliases))==len(aliases)==31
 paths={n:"original_ui/"+n+".png" for n in aliases}
 def valid(n):
    path=root/"assets"/paths[n]
    if not path.is_file():return False
    with Image.open(path) as im:return im.size==(190,190)
 missing={n for n in aliases if not valid(n)}
 if missing and (missing-set(zone) or apk.is_file() or (apk/"SF2_mod.apk").is_file()):
    import UnityPy
    if apk.is_dir():apk=apk/"SF2_mod.apk"
    with zipfile.ZipFile(apk) as z:
        env=UnityPy.load(z.read("assets/sfml_data/gamedata/bundles/ZONES/ZONE_1"))
    for obj in env.objects:
        if obj.type.name!="Sprite":continue
        sprite=obj.read()
        n=sprite.m_Name
        if n not in missing or sprite.m_Rect.width!=190 or sprite.m_Rect.height!=190:continue
        # Do not replace a lower resolution file shared by other screens.
        paths[n]="original_ui/hud_"+n+".png"
        sprite.image.save(root/"assets"/paths[n])
        missing.remove(n)
        if not missing:break
 assert missing<=set(zone) and all(valid(n) for n in aliases if n not in missing),sorted(missing)
 print("RF_ZONE_ICONS "+json.dumps({n:n not in missing for n in zone}))
 for n in missing:paths[n]=""
 return ('\nconst PERK_IMAGES:[&str;original_perks::COUNT]='+json.dumps([paths[n] for n in aliases[:-1]])+
         ';\nconst PERK_EXPIRATION:&str='+json.dumps(paths[aliases[-1]])+';\n')
# Audit 45 recovered the complete PerkIcons block from the mod APK.
def verify_perk_config(apk):
 from audit_original_fight_entry import parse_xml
 if apk.is_dir():apk=apk/"SF2_mod.apk"
 if not apk.is_file():
    print("RF_PERK_CONFIG source unavailable; using audit 45 constants")
    return
 with zipfile.ZipFile(apk) as z:
    raw=z.read("assets/sfml_data/mod/gamedata/internalSettings.xml")
 root,_=parse_xml(raw)
 blocks=list(root.iter("PerkIcons"))
 assert len(blocks)==1,len(blocks)
 actual={e.tag:dict(e.attrib) for e in blocks[0]}
 expected={"FadeFrames":{"In":"60","Out":"30"},"PulseAmp":{"Value":"1.75"},
    "PulseAccel":{"In":"1","Out":"0"},"PulseFrames":{"In":"15","Out":"30"},
    "RowCapacity":{"Value":"5"},"Spacing":{"X":"60","Y":"60"},
    "ExpirationOpacity":{"Value":"0.5"},"StackShiftX":{"Value":"-6"},
    "StackShiftY":{"Value":"6"},"FontScale":{"Value":"50"}}
 assert actual==expected,actual
 print("RF_PERK_CONFIG "+json.dumps({"sha256":hashlib.sha256(raw).hexdigest(),"settings":actual},sort_keys=True))
verify_perk_config(Path(os.environ.get("RF_ORIGINAL_APK","")))
perk_table=perk_assets(R,Path(os.environ.get("RF_ORIGINAL_APK","")))
edit("src/ui.rs",lambda s:s+style_table+perk_table)
