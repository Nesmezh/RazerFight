//! Unity RectTransform anchors resolved on a reference canvas. Canvas scaler and
//! animated layout controllers are not recovered; normalized layout adapts to viewport.
use bevy::prelude::*;
use serde::Deserialize;
use std::{collections::BTreeMap,sync::OnceLock};
#[derive(Deserialize)]struct Binding{rect:[f32;4]}
#[derive(Deserialize)]struct Layout{canvas:[f32;2],bindings:BTreeMap<String,Binding>}
fn data()->&'static Layout{static DB:OnceLock<Layout>=OnceLock::new();DB.get_or_init(||serde_json::from_str(include_str!("../assets/data/ui20_layout.json")).expect("source UI layout"))}
fn hud()->&'static Layout{static DB:OnceLock<Layout>=OnceLock::new();DB.get_or_init(||serde_json::from_str(include_str!("../assets/data/ui20_hud.json")).expect("source HUD layout"))}
fn combat_hud()->&'static Layout{static DB:OnceLock<Layout>=OnceLock::new();DB.get_or_init(||serde_json::from_str(include_str!("../assets/data/combat_hud_preview11.json")).expect("combat HUD"))}
pub fn rect(id:&str)->[f32;4]{data().bindings.get(id).or_else(||hud().bindings.get(id)).or_else(||combat_hud().bindings.get(id)).expect("known UI binding").rect}
pub fn node(id:&str)->Node{let [x,y,w,h]=rect(id);Node{position_type:PositionType::Absolute,left:Val::Percent(x*100.),top:Val::Percent(y*100.),width:Val::Percent(w*100.),height:Val::Percent(h*100.),..default()}}
pub fn contains(id:&str,p:Vec2)->bool{let [x,y,w,h]=rect(id);p.x>=x&&p.x<=x+w&&p.y>=y&&p.y<=y+h}
pub fn center(id:&str)->Vec2{let [x,y,w,h]=rect(id);Vec2::new(x+w/2.,y+h/2.)}
#[cfg(test)]mod tests{use super::*;#[test]fn controls_share_layout(){for id in ["punch","kick","magic","ranged","joystick","pause"]{assert!(contains(id,center(id)));}assert!(!contains("punch",center("kick")));assert_eq!(data().canvas,[2730.,1536.]);}}
