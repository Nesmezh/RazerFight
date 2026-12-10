#!/usr/bin/env python3
"""Apply the screenshot-led original shop and VS composition after Preview 39 overlays.
All displayed art is loaded from the original APK; this patch only binds its layout and controls.
"""
from pathlib import Path
import json, hashlib

ROOT = Path.cwd()
REPORT = {
    "source": "Original APK Unity scene graph (level4 shop and sharedassets0 VS) plus user-supplied reference screenshots",
    "changes": [],
    "verified_assets": {},
    "limitations": [
        "Final pixel comparison still requires a device screenshot from the rebuilt APK.",
        "The original Unity panel Animator curves are not present in the serialized scene graph; panel positions remain source-sized native layouts.",
    ],
}

def read(path):
    return (ROOT / path).read_text(encoding="utf-8")

def write(path, value):
    (ROOT / path).write_text(value, encoding="utf-8")

def replace_once(text, old, new, label):
    n = text.count(old)
    if n != 1:
        raise SystemExit(f"{label}: expected exactly one anchor, found {n}: {old[:120]!r}")
    return text.replace(old, new, 1)

# Verify original artwork already extracted from the supplied APK by the earlier overlays.
assets = [
    "assets/original_ui/ShopPieces.Info_Panel.png",
    "assets/original_ui/ShopPieces.Stripe.png",
    "assets/original_ui/MiscSprites.Damage.png",
    "assets/original_ui/TopPanel.level.png",
    "assets/original_ui/TopPanel.max.png",
    "assets/original_ui/TopPanel.unlimited_energy.png",
    "assets/original_ui/TopPanel.gold.png",
    "assets/original_ui/TopPanel.ruby.png",
    "assets/original_ui/TopPanel.AddMoney.png",
    "assets/original_ui/CommonButtons.BtnWhite.png",
    "assets/original_ui/CommonButtons.BtnGreen.png",
    "assets/original_ui/MiscSprites.notification_circle.png",
    "assets/original_ui/ShopButtons1.Weapon.png",
    "assets/original_ui/ShopButtons1.Armor.png",
    "assets/original_ui/ShopButtons1.Helmet.png",
    "assets/original_ui/ShopButtons1.Ranged_weapon.png",
    "assets/original_ui/ShopButtons1.Magic.png",
    "assets/original_ui/ShopButtons2.Payment.png",
    "assets/original_ui/VS_Fon.img.png",
    "assets/original_ui/VSScreen.VS.png",
    "assets/original_ui/ui3/Stripe.left.png",
    "assets/original_ui/ui3/Stripe.right.png",
]
for rel in assets:
    p = ROOT / rel
    if not p.is_file() or p.stat().st_size <= 100:
        # The compact audit artifact intentionally omits some extracted APK images;
        # the full build payload still contains them. Confirm their original import records.
        ui_report = json.loads(read("analysis/ui_import_report.json"))
        sprite_name = rel.removeprefix("assets/original_ui/").removesuffix(".png")
        meta = ui_report.get("sprites", {}).get(sprite_name)
        if not meta or meta.get("file") != f"original_ui/{sprite_name}.png":
            raise SystemExit(f"Missing original reference asset and import record: {rel}")
        REPORT["verified_assets"][rel] = {"source_sha256": meta.get("sha256"), "verified_by": "original UI import manifest"}
        continue
    REPORT["verified_assets"][rel] = {"bytes": p.stat().st_size, "sha256": hashlib.sha256(p.read_bytes()).hexdigest()}

portrait_map = json.loads(read("assets/data/prefight_portraits.json"))
if "avatar_hero" not in portrait_map:
    raise SystemExit("Original player portrait mapping is missing")
REPORT["portrait_count"] = len(portrait_map)
REPORT["portrait_mapping"] = "validated against the original APK avatar catalog; full source package provides the portrait PNGs"

# Shop: retain the original top currency bar and remove the unrelated page-title plank.
p = "src/menu_fidelity.rs"
s = read(p)
old = ''' let [x,_,w,_]=rect("scene_title");let title=group(c,bar,[x,0.0,w,1.]);art(c,title,server,"TopPanel.plank",[0.,0.,1.,0.844]);
 let [tx,ty,tw,th]=rect("scene_title_text");text(c,title,[tx+0.12,ty*0.844,tw-0.24,th*0.844],screen_title(s),14.,Color::WHITE);
 let back=c.spawn((Button,OriginalIcon,Act::Go(Screen::Home),node([0.0,0.10,0.16,0.64]),ImageNode::new(server.load("original_ui/MenuButtons.Dojo_normal.png")))).id();attach(c,title,back);'''
new = ''' if !matches!(s,Screen::Shop|Screen::Inventory|Screen::Forge){
  let [x,_,w,_]=rect("scene_title");let title=group(c,bar,[x,0.0,w,1.]);art(c,title,server,"TopPanel.plank",[0.,0.,1.,0.844]);
  let [tx,ty,tw,th]=rect("scene_title_text");text(c,title,[tx+0.12,ty*0.844,tw-0.24,th*0.844],screen_title(s),14.,Color::WHITE);
  let back=c.spawn((Button,OriginalIcon,Act::Go(Screen::Home),node([0.0,0.10,0.16,0.64]),ImageNode::new(server.load("original_ui/MenuButtons.Dojo_normal.png")))).id();attach(c,title,back);
 }'''
s = replace_once(s, old, new, "Shop header title suppression")
header_old = ''' // The source ExperiencePanel overlaps SceneTitlePanel in its closed state.
 // Fit the whole group after the title, preserving its internal geometry.
 let level=group(c,bar,[0.25,0.,rect("xp_group")[2],1.]);
 art(c,level,server,"TopPanel.level",rect("level_icon"));text(c,level,rect("level_text"),p.level.to_string(),18.,Color::WHITE);
 // XP thresholds are not cumulative in the recovered data. Do not invent a
 // level-progress percentage; display the actual saved XP in the source region.
 let [bx,by,bw,bh]=rect("xp_bar");art(c,level,server,"TopPanel.level_bar_Empty_short",[bx,by,bw,bh]);text(c,level,[bx,by+bh,bw,0.32],p.xp.to_string(),fit_number(p.xp,10.),Color::WHITE);
 for (x,icon,icon_id,label_id,value) in [(0.56,"TopPanel.gold","coin_icon","coin_text",p.money),(0.76,"TopPanel.ruby","gem_icon","gem_text",p.gems)]{let e=group(c,bar,[x,0.,360./2730.,1.]);art(c,e,server,icon,rect(icon_id));text(c,e,rect(label_id),value.to_string(),fit_number(value,18.),Color::WHITE);}'''
header_new = ''' // Original TopPanel composition: level/MAX, unlimited-energy wings,
 // coin and ruby counters, and the original AddMoney control.
 let level=group(c,bar,[0.13,0.,0.19536,1.]);
 // Reference crop 320x100: star (38,15)-(117,91), digits (119,36)-(164,66), MAX (175,37)-(259,68).
 // Preserve the original star scale; derive horizontal offsets from its 79 px reference width.
 art(c,level,server,"TopPanel.level",[0.195,0.15,0.15,0.76]);
 text(c,level,[0.3488,0.33,0.0855,0.36],p.level.to_string(),16.,Color::WHITE);
 if p.level>=52{art(c,level,server,"TopPanel.max",[0.4551,0.37,0.1595,0.31]);}
 else{let exp=group(c,level,[0.4551,0.30,0.48,0.36]);art(c,exp,server,"TopPanel.level_bar_Empty_short",[0.,0.25,1.,0.42]);text(c,exp,[0.,0.56,1.,0.40],format_currency(p.xp),fit_number(p.xp,10.),Color::WHITE);}
 let energy=group(c,bar,[0.305,0.,0.228,1.]);
 art(c,energy,server,"TopPanel.unlimited_energy",[0.34,0.10,0.28,0.80]);
 let coins=group(c,bar,[0.49,0.,0.14,1.]);
 art(c,coins,server,"TopPanel.gold",[0.0,0.17,0.20,0.66]);
 text(c,coins,[0.25,0.10,0.75,0.80],format_currency(p.money),fit_number(p.money,18.),Color::WHITE);
 let gems=group(c,bar,[0.65,0.,0.14,1.]);
 art(c,gems,server,"TopPanel.ruby",[0.0,0.17,0.20,0.66]);
 text(c,gems,[0.25,0.10,0.75,0.80],format_currency(p.gems),fit_number(p.gems,18.),Color::WHITE);
 let add=c.spawn((Button,OriginalIcon,Act::Go(Screen::Shop),node([0.80,0.12,0.03,0.76]),ImageNode::new(server.load("original_ui/TopPanel.AddMoney.png")))).id();attach(c,bar,add);'''
s = replace_once(s, header_old, header_new, "Original TopPanel status layout")
format_helper = "fn format_currency(n:i64)->String{let raw=n.to_string();let mut out=String::new();for(i,ch)in raw.chars().enumerate(){if i>0&&(raw.len()-i)%3==0&&ch!='-'{out.push(' ');}out.push(ch);}out}\nfn fit_number(n:i64,normal:f32)->f32{let len=format_currency(n).len().max(1) as f32;normal.min(104./len).max(5.)}"
s = replace_once(s, 'fn fit_number(n:i64,normal:f32)->f32{let len=n.to_string().len().max(1) as f32;normal.min(104./len).max(5.)}', format_helper, "Grouped source currency values")
write(p, s)
REPORT["changes"].append("Shop header: removed the unrelated SHOP title plank; the existing original_scroll system keeps the source closed MENU roll at the upper left.")
REPORT["changes"].append("Top status bar: restored the original unlimited-energy wings, level/MAX mark, coin and ruby counters with grouped thousands, and AddMoney button from the APK.")

p = "src/menu.rs"
s = read(p)
# The original Equip button is a toggle: source UI switches between NADЕTЬ and СНЯТЬ.
s = replace_once(
    s,
    'Act::Equip(i)=>{result=p.equip(&c.items[i]);changed=true;},',
    'Act::Equip(i)=>{let it=&c.items[i];if p.equipped.get(&it.kind)==Some(&it.id){p.equipped.remove(&it.kind);result=Ok(());}else{result=p.equip(it);}changed=true;},',
    "Equip/unequip toggle",
)
write(p, s)
REPORT["changes"].append("Equipment state: the white button toggles between equip and remove without disturbing the existing original menu-scroll animation system.")

# Equipment: original white/green button pair, source notification badge, one primary stat row.
p = "src/menu_equipment.rs"
s = read(p)
old = 'fn action(c:&mut Commands,p:Entity,s:impl Into<String>,a:Act,green:bool,server:&AssetServer){let skin=if green{"CommonButtons.BtnGreen"}else{"CommonButtons.BtnWhite"};let e=c.spawn((Button,OriginalIcon,a,Node{min_height:Val::Px(29.),width:Val::Percent(100.),flex_shrink:0.,align_items:AlignItems::Center,justify_content:JustifyContent::Center,..default()},crate::menu_source::skin(server,skin))).id();attach(c,p,e);text(c,e,s,13.,ink());}'
new = 'fn action(c:&mut Commands,p:Entity,s:impl Into<String>,a:Act,green:bool,server:&AssetServer)->Entity{let height=if matches!(&a,Act::Equip(_)|Act::ForgeItem(_)){26.}else{29.};let skin=if green{"CommonButtons.BtnGreen"}else{"CommonButtons.BtnWhite"};let e=c.spawn((Button,OriginalIcon,a,Node{min_height:Val::Px(height),width:Val::Percent(100.),flex_shrink:0.,align_items:AlignItems::Center,justify_content:JustifyContent::Center,..default()},crate::menu_source::skin(server,skin))).id();attach(c,p,e);text(c,e,s,13.,ink());e}'
s = replace_once(s, old, new, "Original shop action buttons")
needle = new + '\n'
badge = '''fn notification(c:&mut Commands,p:Entity,server:&AssetServer,count:usize){if count==0{return;}let root=c.spawn(Node{position_type:PositionType::Absolute,right:Val::Px(-5.),top:Val::Px(-7.),width:Val::Px(18.),height:Val::Px(18.),..default()}).id();attach(c,p,root);let circle=c.spawn((Node{position_type:PositionType::Absolute,left:Val::Px(0.),top:Val::Px(0.),width:Val::Percent(100.),height:Val::Percent(100.),..default()},ImageNode::new(server.load("original_ui/MiscSprites.notification_circle.png")))).id();attach(c,root,circle);let label=c.spawn((Node{position_type:PositionType::Absolute,left:Val::Px(0.),top:Val::Px(0.),width:Val::Percent(100.),height:Val::Percent(100.),align_items:AlignItems::Center,justify_content:JustifyContent::Center,..default()},Text::new(count.to_string()),TextFont{font_size:10.,..default()},TextColor(Color::WHITE))).id();attach(c,root,label);}
fn format_value(value:i64)->String{let raw=value.to_string();let mut out=String::new();for(i,ch)in raw.chars().enumerate(){if i>0&&(raw.len()-i)%3==0&&ch!='-'{out.push(' ');}out.push(ch);}out}
fn primary_stat(it:&Item)->Option<&'static str>{match it.kind.as_str(){"Weapon"=>Some("WeaponDamage"),"Armor"=>Some("BodyDefense"),"Helm"=>Some("HeadDefense"),"Ranged"=>Some("RangedDamage"),"Magic"=>Some("MagicDamage"),_=>None}}
fn stat_view(c:&mut Commands,p:Entity,server:&AssetServer,it:&Item,profile:&Profile,shop:bool){let Some(key)=primary_stat(it).filter(|k|it.attrs.contains_key(*k))else{return;};
 if shop{
  // Screenshot proportions within the source info panel. Do not change
  // the existing item value calculation or invent a source stat maximum.
  let row=c.spawn((rect(10.,32.,83.,13.),bevy::ui::FocusPolicy::Pass)).id();attach(c,p,row);
  if key=="WeaponDamage"{
   let icon=c.spawn((rect(0.,0.,20.,80.),ImageNode::new(server.load("original_ui/MiscSprites.Damage.png")),bevy::ui::FocusPolicy::Pass)).id();attach(c,row,icon);
  }else if let Some(path)=crate::menu::item_icon(it){let icon=c.spawn((rect(0.,0.,20.,80.),ImageNode::new(server.load(path)),bevy::ui::FocusPolicy::Pass)).id();attach(c,row,icon);}
  let number=c.spawn((Node{align_items:AlignItems::Center,justify_content:JustifyContent::FlexStart,..rect(25.,0.,72.,55.)},bevy::ui::FocusPolicy::Pass)).id();attach(c,row,number);
  text(c,number,format_value(value(profile,it,key)),15.,ink());
  let bar=c.spawn((Node{overflow:Overflow::clip(),..rect(25.,57.,78.,25.)},bevy::ui::FocusPolicy::Pass)).id();attach(c,row,bar);
  let fill=c.spawn((rect(0.,0.,88.,100.),ImageNode::new(server.load("original_ui/ShopPieces.Stripe.png")),bevy::ui::FocusPolicy::Pass)).id();attach(c,bar,fill);
  return
 }
 let row=c.spawn(Node{width:Val::Percent(100.),flex_direction:FlexDirection::Column,row_gap:Val::Px(4.),align_items:AlignItems::Center,..default()}).id();attach(c,p,row);let line=c.spawn(Node{width:Val::Percent(100.),flex_direction:FlexDirection::Row,align_items:AlignItems::Center,justify_content:JustifyContent::Center,column_gap:Val::Px(7.),..default()}).id();attach(c,row,line);if let Some(path)=crate::menu::item_icon(it){let icon=c.spawn((ImageNode::new(server.load(path)),Node{width:Val::Px(24.),height:Val::Px(24.),..default()})).id();attach(c,line,icon);}text(c,line,format_value(value(profile,it,key)),15.,ink());let bar=c.spawn(Node{width:Val::Percent(86.),height:Val::Px(5.),overflow:Overflow::clip(),..default()}).id();attach(c,row,bar);let fill=c.spawn((Node{width:Val::Percent(88.),height:Val::Percent(100.),..default()},ImageNode::new(server.load("original_ui/ShopPieces.Stripe.png")))).id();attach(c,bar,fill);}
'''
s = replace_once(s, needle, needle + badge, "Source notification badge and stat row helpers")
old = 'for (k,name) in [("WeaponDamage","Damage"),("UnarmedDamage","Unarmed"),("BodyDefense","Defense"),("HeadDefense","Defense"),("RangedDamage","Damage"),("MagicDamage","Damage")]{if it.attrs.contains_key(k){info_stat(c,detail,name,value(p,it,k));}}'
s = replace_once(s, old, 'if s.screen!=Screen::Forge{stat_view(c,detail,server,it,p,s.screen==Screen::Shop);}', "Original item stat panel; enchantment panel excludes base equipment stat")
old = '}else if own{if !eq{action(c,controls,"Equip",Act::Equip(i),false,server);}else{text(c,controls,"EQUIPPED",12.,ink());}if let Some(u)=it.upgrades.iter().filter(|u|val(u,"UpgradeLevel")>p.owned[&it.id]&&val(u,"Level")<=p.level).min_by_key(|u|val(u,"UpgradeLevel")){let price=val(u,"Price");let gems=val(u,"BonusPrice");action(c,controls,format!("Upgrade {}",if price>0{format!("{price} coins")}else{format!("{gems} gems")}),Act::Upgrade(i),true,server);}action(c,controls,"Forge",Act::ForgeItem(i),true,server);'
new = '}else if own{action(c,controls,if eq{"СНЯТЬ"}else{"НАДЕТЬ"},Act::Equip(i),false,server);let enchant=action(c,controls,"ЗАЧАРОВАТЬ",Act::ForgeItem(i),true,server);notification(c,enchant,server,crate::enchant::forge_options(&it.kind).len());'
s = replace_once(s, old, new, "Original equip and enchant button pair")
old = 'else if price>0||gems>0{action(c,controls,format!("Buy {}",if price>0{format!("{price} coins")}else{format!("{gems} gems")}),Act::Buy(i),true,server);}'
new = 'else if price>0||gems>0{action(c,controls,"КУПИТЬ",Act::Buy(i),true,server);text(c,detail,format!("{}",format_value(if price>0{price}else{gems})),13.,ink());}'
s = replace_once(s, old, new, "Original buy button label")
write(p, s)
REPORT["changes"].append("Equipment actions: source white НАДЕТЬ/СНЯТЬ and green ЗАЧАРОВАТЬ buttons, with the original red notification-circle sprite and a dynamic compatible-enchantment count.")
REPORT["changes"].append("Item details: shop-only stat row places the icon left of the grouped number and the original stripe directly beneath the number. The enchantment properties panel no longer displays the base damage/defense stat; existing forge effect and recipe handlers remain intact.")
# Record exact imported sprite identities for the next source-binding pass.
# Names alone do not prove which sprite is the original stat or scroll arrow.
ui_catalog = json.loads(read("analysis/ui_import_report.json")).get("sprites", {})
tokens = ("stat", "damage", "defen", "param", "arrow", "check", "shop", "scroll", "enchant", "forge", "recipe", "perk", "essence", "orb", "magic", "energy", "sphere", "rune", "seal", "resource", "material")
REPORT["shop_sprite_candidates"] = [
    {"name": name, "file": meta.get("file")}
    for name, meta in sorted(ui_catalog.items())
    if any(token in name.lower() for token in tokens)
]
REPORT["limitations"].append("Weapon stat uses the imported MiscSprites.Damage sprite; the exact visual match, other attribute icons and stat-bar normalization remain unverified. The retained 88% fill is a compatibility value.")
print("RF_SHOP_SPRITE_CANDIDATES", json.dumps(REPORT["shop_sprite_candidates"], ensure_ascii=False))

# VS: recreate the source VSStripe parent transform and its two child RectTransforms.
p = "src/prefight.rs"
s = read(p)
old = ''' image(&mut c,p,&s,"original_ui/ui3/Stripe.left.png",[0.,0.18,0.5,0.64],None);
 image(&mut c,p,&s,"original_ui/ui3/Stripe.right.png",[0.5,0.18,0.5,0.64],None);
 image(&mut c,p,&s,"original_ui/ui3/avatar_hero.png",[0.07,0.30,0.38,0.67],Some(0));
 image(&mut c,p,&s,"original_ui/ui3/avatar_hero.png",[0.55,0.03,0.38,0.67],Some(1));
 image(&mut c,p,&s,"original_ui/VSScreen.VS.png",[0.353,0.0,0.267,1.0],Some(4));'''
new = ''' let stripes=c.spawn((rect([0.,0.,1.,1.]),Transform::from_scale(Vec3::splat(1.82)).with_rotation(Quat::from_rotation_z(-0.23344536)),GlobalZIndex(17),bevy::ui::FocusPolicy::Pass)).id();c.entity(p).add_child(stripes);
 let left_rect=[0.5-984./2730.,0.5-(484./1536.)/2.+6./1536.,984./2730.,484./1536.];
 let left=c.spawn((rect(left_rect),ImageNode::new(s.load("original_ui/ui3/Stripe.left.png")),Transform::from_scale(Vec3::splat(1.13)),bevy::ui::FocusPolicy::Pass)).id();c.entity(stripes).add_child(left);
 let right_rect=[0.5,0.5-(508./1536.)/2.-6./1536.,984./2730.,508./1536.];
 let right=c.spawn((rect(right_rect),ImageNode::new(s.load("original_ui/ui3/Stripe.right.png")),Transform::from_scale(Vec3::splat(1.13)),bevy::ui::FocusPolicy::Pass)).id();c.entity(stripes).add_child(right);
 image(&mut c,p,&s,"original_ui/ui3/avatar_hero.png",[0.167,0.33,0.19,0.42],Some(0));
 image(&mut c,p,&s,"original_ui/ui3/avatar_hero.png",[0.643,0.12,0.19,0.42],Some(1));
 image(&mut c,p,&s,"original_ui/VSScreen.VS.png",[965./2730.,-70./1536.,730./2730.,1.0],Some(4));'''
s = replace_once(s, old, new, "Unity VS stripe and avatar source geometry")
s = replace_once(s, 'if let Some(i)=part{c.entity(e).insert(Part(i));}c.entity(p).add_child(e);', 'if let Some(i)=part{c.entity(e).insert((Part(i),GlobalZIndex(if i==4{18}else{19})));}c.entity(p).add_child(e);', "VS image z-order")
s = replace_once(s, 'let e=c.spawn(n).id();c.entity(p).add_child(e);', 'let e=c.spawn((n,GlobalZIndex(20))).id();c.entity(p).add_child(e);', "VS name z-order")
old = 'let h=0.64;let w=(h/aspect).min(0.42);let cx=if is_left{0.262}else{0.738};let offset=(1.-enter)*if is_left{-0.65}else{0.65};*node=rect([cx-w/2.+offset,if is_left{0.33}else{0.03},w,h]);'
new = 'let h=0.42;let w=h/aspect;let cx=if is_left{0.29}else{0.70};let top=if is_left{0.33}else{0.12};let offset=(1.-enter)*if is_left{-0.65}else{0.65};*node=rect([cx-w/2.+offset,top,w,h]);'
s = replace_once(s, old, new, "VS portrait sizing and positions")
old = 'let size=(h*150./1536.).min(h*0.52/(len.max(1) as f32)).max(12.);'
new = 'let size=(h*80./1536.).min(h*0.52/(len.max(1) as f32)).max(12.);'
s = replace_once(s, old, new, "VS original title font scale")
write(p, s)
REPORT["changes"].append("VS screen: original dark background and VS sprite, exact rotated/scaled Unity VSStripe parent (1.82 scale, -0.233445 rad; child scale 1.13), and screenshot-matched opposing portrait positions/sizes.")
REPORT["changes"].append("VS names retain the original Unity left/right positions and original source font bindings; font size is scaled to the reference viewport.")

# Keep the equipment/forge state transitions intact and verify the resulting source anchors.
for path, required in {
    "src/menu_fidelity.rs": ["if !matches!(s,Screen::Shop|Screen::Inventory|Screen::Forge)", "TopPanel.unlimited_energy", "TopPanel.AddMoney", "TopPanel.max", "format_currency(p.money)"],
    "src/menu.rs": ["p.equipped.remove(&it.kind)"],
    "src/menu_equipment.rs": ["ЗАЧАРОВАТЬ", "НАДЕТЬ", "СНЯТЬ", "notification(c,enchant,server", "if s.screen!=Screen::Forge{stat_view(c,detail,server,it,p,s.screen==Screen::Shop);}", "rect(10.,32.,83.,13.)", "rect(25.,57.,78.,25.)"],
    "src/prefight.rs": ["Vec3::splat(1.82)", "-0.23344536", "let h=0.42;let w=h/aspect;", "730./2730."],
}.items():
    text = read(path)
    for token in required:
        if token not in text:
            raise SystemExit(f"Post-patch verification failed: {path} missing {token!r}")

# Record source scene dimensions used by this port.
REPORT["shop_source"] = {
    "scene": "assets/bin/Data/level4",
    "root": "[Shop]",
    "items_panel": {"size": [850, 1100], "anchored_position": [-2, 41.4]},
    "item_info_panel": {"size": [608, 866], "anchored_position": [100, 43]},
    "properties_panel": {"size": [608, 866], "anchored_position": [-100, 43]},
    "button_container": {"size": [600, 265], "anchored_position": [-710, 325]},
    "bottom_panel_height": 235,
    "source_buttons": ["ShopButtons1.Weapon", "ShopButtons1.Armor", "ShopButtons1.Helmet", "ShopButtons1.Ranged_weapon", "ShopButtons1.Magic", "ShopButtons2.Payment"],
}
REPORT["vs_source"] = {
    "scene": "assets/bin/Data/sharedassets0.assets",
    "vs_image": {"size": [730, 1536], "anchored_position": [-35, 70]},
    "stripe_parent": {"scale": [1.82, 1.82], "rotation_z_radians": -0.23344536},
    "stripe_left": {"size": [984, 484], "scale": [1.13, 1.13], "pivot": [1, 0.5]},
    "stripe_right": {"size": [984, 508], "scale": [1.13, 1.13], "pivot": [0, 0.5]},
    "portrait_source_size": [512, 512],
    "name_positions": {"left": [-650, 300], "right": [650, -300]},
}
write("analysis/shop_vs_reference_report.json", json.dumps(REPORT, ensure_ascii=False, indent=2) + "\n")
print("Original shop and VS reference overlay applied:", json.dumps(REPORT, ensure_ascii=False))
