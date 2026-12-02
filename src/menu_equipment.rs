//! Equipment screen composition using the recovered panel dimensions and original art.
//! Closed Unity animation states and dynamic table layouts are not recovered.
use bevy::prelude::*;
use crate::{campaign::{Screen,Session},content::{Content,Item,val},profile::Profile,menu::{self,Act,OriginalIcon},menu_preview::{Preview,PreviewView}};
use serde::Deserialize;
use std::{collections::BTreeMap,sync::OnceLock};
#[derive(Deserialize)]struct Panel{size_delta:[f32;2]}
#[derive(Deserialize)]struct Panels{reference_canvas:[f32;2],panels:BTreeMap<String,Panel>}
fn dimensions(key:&str)->[f32;2]{static P:OnceLock<Panels>=OnceLock::new();let p=P.get_or_init(||serde_json::from_str(include_str!("../assets/data/ui20_panels.json")).expect("recovered panel dimensions"));let [w,h]=p.panels[key].size_delta;[100.*w/p.reference_canvas[0],100.*h/p.reference_canvas[1]]}
pub const PAGE_SIZE:usize=5;
fn ink()->Color{Color::srgb(0.13,0.07,0.035)}
fn attach(c:&mut Commands,p:Entity,e:Entity){c.entity(p).add_child(e);}
fn rect(x:f32,y:f32,w:f32,h:f32)->Node{Node{position_type:PositionType::Absolute,left:Val::Percent(x),top:Val::Percent(y),width:Val::Percent(w),height:Val::Percent(h),..default()}}
fn text(c:&mut Commands,p:Entity,s:impl Into<String>,size:f32,color:Color){let e=c.spawn((Text::new(s),TextFont{font_size:size,..default()},TextColor(color),Node{max_width:Val::Percent(100.),flex_shrink:1.,..default()})).id();attach(c,p,e);}
fn panel(c:&mut Commands,p:Entity,server:&AssetServer,name:&str,x:f32,y:f32,w:f32,h:f32)->Entity{let mut n=rect(x,y,w,h);n.flex_direction=FlexDirection::Column;n.padding=UiRect::all(Val::Px(7.));n.row_gap=Val::Px(3.);n.overflow=Overflow::clip();let e=c.spawn((n,crate::menu_source::skin(server,name))).id();attach(c,p,e);e}
fn action(c:&mut Commands,p:Entity,s:impl Into<String>,a:Act,green:bool,server:&AssetServer){let skin=if green{"CommonButtons.BtnGreen"}else{"CommonButtons.BtnDark"};let e=c.spawn((Button,OriginalIcon,a,Node{min_height:Val::Px(29.),width:Val::Percent(100.),flex_shrink:0.,align_items:AlignItems::Center,justify_content:JustifyContent::Center,..default()},crate::menu_source::skin(server,skin))).id();attach(c,p,e);text(c,e,s,13.,if green{ink()}else{Color::WHITE});}
fn spacer(c:&mut Commands,p:Entity){let e=c.spawn(Node{flex_grow:1.,..default()}).id();attach(c,p,e);}
fn info_stat(c:&mut Commands,p:Entity,label:&str,value:i64){text(c,p,format!("{label}: {value}"),13.,ink());}
pub(crate) fn recipe_options(c:&Content,it:&Item,tier:usize)->Vec<&'static str>{let Some(r)=c.recipes.get(tier)else{return vec![]};crate::enchant::forge_options(&it.kind).into_iter().filter(|id|r.perks.iter().any(|p|p.as_str()==*id)).collect()}
fn value(p:&Profile,it:&Item,key:&str)->i64{if let Some(v)=p.overrides.get(&it.id).and_then(|a|a.get(key)).and_then(|v|v.parse().ok()){return v;}let lvl=p.owned.get(&it.id).copied().unwrap_or(val(&it.attrs,"UpgradeLevel"));it.upgrades.iter().filter(|u|val(u,"UpgradeLevel")<=lvl&&u.contains_key(key)).max_by_key(|u|val(u,"UpgradeLevel")).map(|u|val(u,key)).unwrap_or_else(||val(&it.attrs,key))}
fn visual(c:&mut Commands,p:Entity,server:&AssetServer,it:&Item){if let Some(path)=menu::item_icon(it){let e=c.spawn((ImageNode::new(server.load(path)),Node{width:Val::Percent(94.),height:Val::Px(32.),flex_shrink:0.,align_self:AlignSelf::Center,..default()})).id();attach(c,p,e);}}
/// The square preview image is letterboxed by its parent; no screen-space combat entity is reused.
pub fn preview(c:&mut Commands,p:Entity,preview:&Preview,x:f32,y:f32,w:f32,h:f32){let mut n=rect(x,y,w,h);n.align_items=AlignItems::Center;n.justify_content=JustifyContent::Center;let container=c.spawn(n).id();attach(c,p,container);let e=c.spawn((PreviewView,ImageNode::new(preview.image.clone()),Node{width:Val::Percent(100.),max_height:Val::Percent(100.),aspect_ratio:Some(1.),..default()})).id();attach(c,container,e);}
pub fn draw(c:&mut Commands,root:Entity,server:&AssetServer,s:&Session,p:&Profile,content:&Content,pv:&Preview){
 if s.screen==Screen::Forge&&s.mythic_picker{draw_mythics(c,root,server,s,p,content);return;}let list=menu::list_items(content,p,s);let selected=menu::selected_item(content,p,s);let is_forge=s.screen==Screen::Forge;
 let [_,cat_h]=dimensions("category_bar");
 let [list_x,list_y,list_w,list_h]=crate::menu_source::percent_rect(if s.screen==Screen::Inventory{"profile_items"}else{"shop_items"});let list_y=list_y.max(13.);let list_h=list_h.min(100.-cat_h-list_y-1.);
 let cards=c.spawn((rect(list_x,list_y,list_w,list_h),bevy::ui::FocusPolicy::Pass)).id();attach(c,root,cards);crate::menu_fidelity::shop_paper(c,cards,server);
 let table=if s.screen==Screen::Inventory{crate::menu_source::table_rect(true)}else{crate::control_layout::node(crate::menu_fidelity::source_rect("shop_table"))};
 let viewport=c.spawn((crate::equipment_scroll::Viewport,Node{overflow:Overflow::clip(),..table})).id();attach(c,cards,viewport);
 let entries=c.spawn((crate::equipment_scroll::Entries,Node{position_type:PositionType::Absolute,top:Val::Px(0.),left:Val::Px(0.),width:Val::Percent(100.),flex_direction:FlexDirection::Column,row_gap:Val::Px(2.),..default()})).id();attach(c,viewport,entries);
 for &(i,it) in &list{let chosen=selected==Some(i);let own=p.owned.contains_key(&it.id);let eq=p.equipped.get(&it.kind)==Some(&it.id);let locked=s.screen==Screen::Shop&&!own&&val(&it.attrs,"Level")>p.level;
 let e=c.spawn((Button,OriginalIcon,Act::Pick(i),crate::equipment_scroll::Cell,Node{width:Val::Percent(100.),height:Val::Px(crate::equipment_scroll::ROW-2.),flex_shrink:0.,overflow:Overflow::clip(),..default()},BackgroundColor(if chosen{Color::srgba(1.,0.82,0.39,0.42)}else{Color::srgba(0.,0.,0.,0.)}))).id();attach(c,entries,e);
 // The source Image's serialized width is zero; use native intrinsic aspect.
 let mut image_rect=crate::menu_fidelity::source_rect("cell_image");image_rect[0]=0.05;image_rect[2]=0.90;let mut image_node=crate::control_layout::node(image_rect);image_node.align_items=AlignItems::Center;image_node.justify_content=JustifyContent::Center;let img_root=c.spawn((image_node,bevy::ui::FocusPolicy::Pass)).id();attach(c,e,img_root);
 if let Some(path)=menu::item_icon(it){let icon=c.spawn((ImageNode::new(server.load(path)),Node{height:Val::Percent(100.),max_width:Val::Percent(100.),..default()},bevy::ui::FocusPolicy::Pass)).id();attach(c,img_root,icon);if locked{c.entity(icon).insert(crate::original_ui_material::LockedItemGrayscale);}}
 let heading=c.spawn((rect(1.,0.,98.,23.),bevy::ui::FocusPolicy::Pass)).id();attach(c,e,heading);text(c,heading,content.tr(&it.id),12.,ink());
 let mut lr=crate::menu_fidelity::source_rect("cell_level");lr[1]-=0.15;let lvl=c.spawn((crate::control_layout::node(lr),bevy::ui::FocusPolicy::Pass)).id();attach(c,e,lvl);text(c,lvl,format!("Lv {}",val(&it.attrs,"Level")),12.,ink());
 if eq||own{let mut r=crate::menu_fidelity::source_rect(if eq{"cell_equipped"}else{"cell_owned"});r[1]-=0.15;let a=if eq{"MiscSprites.wear"}else{"MiscSprites.jackdaw_green"};let flag=c.spawn((crate::control_layout::node(r),ImageNode::new(server.load(format!("original_ui/{a}.png"))),bevy::ui::FocusPolicy::Pass)).id();attach(c,e,flag);}
 if locked{let flag=c.spawn((crate::control_layout::node(crate::menu_fidelity::source_rect("cell_lock")),ImageNode::new(server.load("original_ui/MiscSprites.lock.png")),bevy::ui::FocusPolicy::Pass)).id();attach(c,e,flag);}
 }
 if list.is_empty(){text(c,entries,"No items in this category",14.,ink());}
 
 let left=8.;let pw=list_x-left-1.;preview(c,root,pv,left,19.,pw,49.);
 let trial=c.spawn(Node{flex_direction:FlexDirection::Column,row_gap:Val::Px(3.),..rect(left,70.,pw,12.)}).id();attach(c,root,trial);action(c,trial,"Try item",Act::TryItem,false,server);
 let [detail_w,_]=dimensions(if is_forge{"forge"}else if s.screen==Screen::Inventory{"profile_info"}else{"info"});let [detail_x,detail_y,detail_w,source_h]=if is_forge{let [_,y,_,_]=crate::menu_source::percent_rect("profile_info");[100.-detail_w-1.,y.min(13.5),detail_w,67.]}else{crate::menu_source::percent_rect("profile_info")};let detail_x=detail_x.max(list_x+list_w+1.).min(99.-detail_w);let detail_y=detail_y.max(13.);let detail=panel(c,root,server,"ShopPieces.Info_Panel",detail_x,detail_y,detail_w,source_h.max(64.).min(100.-cat_h-detail_y-1.));
 if let Some(i)=selected{let it=&content.items[i];let own=p.owned.contains_key(&it.id);let eq=p.equipped.get(&it.kind)==Some(&it.id);text(c,detail,content.tr(&it.id),16.,ink());if is_forge&&own{action(c,detail,"Mythical recipes",Act::MythicPicker(true),false,server);}visual(c,detail,server,it);info_stat(c,detail,"Level",val(&it.attrs,"Level"));
 for (k,name) in [("WeaponDamage","Damage"),("UnarmedDamage","Unarmed"),("BodyDefense","Defense"),("HeadDefense","Defense"),("RangedDamage","Damage"),("MagicDamage","Damage")]{if it.attrs.contains_key(k){info_stat(c,detail,name,value(p,it,k));}}
 if let Some(e)=p.enchantments.get(&it.id).filter(|e|!crate::mythic_forge::is_mythic(e)){text(c,detail,format!("{} · {}",content.tr(e),p.enchantment_aspects.get(&it.id).copied().unwrap_or(1000)),11.,ink());}if let Some(id)=crate::mythic_forge::item_effect(p,&it.id){text(c,detail,format!("{} · {}/5",crate::mythic_forge::name(content,id),crate::mythic_forge::count(p,id)),11.,Color::srgb(0.35,0.12,0.5));}if let Some(g)=crate::equipment::item(&it.id){if !g.renderable&&!matches!(it.kind.as_str(),"Magic"|"Ranged"){text(c,detail,"Original model unavailable",10.,ink());}}
 spacer(c,detail);
 if is_forge{text(c,detail,format!("Materials: {} / {} / {}",p.forge_materials[0],p.forge_materials[1],p.forge_materials[2]),10.,ink());for (tier,recipe) in content.recipes.iter().enumerate().filter(|(_,r)|matches!(r.id.as_str(),"Simple"|"Medium")){let opts=recipe_options(content,it,tier);let name=recipe.id.as_str();let art=match name{"Simple"=>"MiscSprites.forge_green","Medium"=>"MiscSprites.forge_red",_=>"MiscSprites.forge_purple"};let row=c.spawn(Node{align_items:AlignItems::Center,column_gap:Val::Px(4.),width:Val::Percent(100.),flex_shrink:0.,..default()}).id();attach(c,detail,row);let img=c.spawn((ImageNode::new(server.load(format!("original_ui/{art}.png"))),Node{width:Val::Px(22.),height:Val::Px(22.),flex_shrink:0.,..default()})).id();attach(c,row,img);let body=c.spawn(Node{flex_direction:FlexDirection::Column,flex_grow:1.,min_width:Val::Px(0.),..default()}).id();attach(c,row,body);if own&&!opts.is_empty(){action(c,body,format!("{name} · {}",crate::forge_economy::label(p,it,name)),Act::EnchantTier(i,tier),true,server);}else{text(c,body,format!("{name} — unavailable"),10.,ink());}}action(c,detail,"Back",Act::Go(Screen::Shop),false,server);

 }else if own{if !eq{action(c,detail,"Equip",Act::Equip(i),true,server);}else{text(c,detail,"EQUIPPED",12.,ink());}if let Some(u)=it.upgrades.iter().filter(|u|val(u,"UpgradeLevel")>p.owned[&it.id]&&val(u,"Level")<=p.level).min_by_key(|u|val(u,"UpgradeLevel")){let price=val(u,"Price");let gems=val(u,"BonusPrice");action(c,detail,format!("Upgrade {}",if price>0{format!("{price} coins")}else{format!("{gems} gems")}),Act::Upgrade(i),true,server);}action(c,detail,"Forge",Act::ForgeItem(i),false,server);
 }else if s.screen==Screen::Shop{let price=val(&it.attrs,"Price");let gems=val(&it.attrs,"BonusPrice");if val(&it.attrs,"Level")>p.level{text(c,detail,"LOCKED",13.,ink());}else if price>0||gems>0{action(c,detail,format!("Buy {}",if price>0{format!("{price} coins")}else{format!("{gems} gems")}),Act::Buy(i),true,server);}else{text(c,detail,"Not for sale",12.,ink());}}
 }else{text(c,detail,"Select an item",14.,ink());}
 // Source ShopBottomPanel height and SimpleScroll width; five offline equipment tabs.
 if s.screen==Screen::Shop{let bg=c.spawn((rect(0.,100.-cat_h,100.,cat_h),crate::original_ui_material::ShopFader,bevy::ui::FocusPolicy::Pass)).id();attach(c,root,bg);}
 let [cat_w,_]=dimensions("categories");let mut n=rect(50.-cat_w/2.,100.-cat_h,cat_w,cat_h);n.justify_content=JustifyContent::SpaceEvenly;n.align_items=AlignItems::Center;
 let tabs=c.spawn(n).id();attach(c,root,tabs);
 for (i,name) in ["Weapon","Armor","Helmet","Ranged_weapon","Magic"].iter().enumerate(){let filter=i+1;let on=s.filter==filter;let n=format!("ShopButtons1.{name}{}",if on{"_active"}else{""});let e=c.spawn((Button,OriginalIcon,Act::SetFilter(filter),menu::IconSkin{normal:format!("ShopButtons1.{name}{}",if on{"_active"}else{""}),pressed:format!("ShopButtons1.{name}_pushed")},Node{height:Val::Percent(100.*crate::menu_fidelity::shop_tab_ratio().min(1.)),aspect_ratio:Some(1.),max_width:Val::Percent(19.),..default()},ImageNode::new(server.load(format!("original_ui/{n}.png"))))).id();attach(c,tabs,e);}
}

fn draw_mythics(c:&mut Commands,root:Entity,server:&AssetServer,s:&Session,p:&Profile,content:&Content){
 let Some(i)=menu::selected_item(content,p,s)else{return;};let it=&content.items[i];
 let bg=panel(c,root,server,"DialogScroll.Background_Center",8.,13.,90.,83.);c.entity(bg).insert(GlobalZIndex(40));
 text(c,bg,format!("{} — {}",content.tr(&it.id),"Mythical enchantments"),19.,ink());
 text(c,bg,format!("Materials: {} / {} / {} · 5 matching slots activate a set",p.forge_materials[0],p.forge_materials[1],p.forge_materials[2]),12.,ink());
 let cols=c.spawn(Node{width:Val::Percent(100.),flex_grow:1.,min_height:Val::Px(0.),column_gap:Val::Px(6.),..default()}).id();attach(c,bg,cols);
 for group in crate::mythic_forge::groups(){let col=c.spawn(Node{flex_basis:Val::Px(0.),flex_grow:1.,flex_direction:FlexDirection::Column,row_gap:Val::Px(4.),min_width:Val::Px(0.),..default()}).id();attach(c,cols,col);text(c,col,content.tr(&group.alias),15.,ink());text(c,col,crate::forge_economy::label(p,it,&group.id),11.,ink());
 for id in &group.perks{let Some(index)=crate::mythic_forge::definitions().iter().position(|d|&d.id==id)else{continue;};let current=crate::mythic_forge::item_effect(p,&it.id)==Some(id.as_str());let n=crate::mythic_forge::count(p,id);let label=format!("{}  {}/5{}",crate::mythic_forge::name(content,id),n,if current{" ✓"}else{""});action(c,col,label,Act::ApplyMythic(i,index),current,server);}
 }
 action(c,bg,"Back",Act::MythicPicker(false),false,server);
}
