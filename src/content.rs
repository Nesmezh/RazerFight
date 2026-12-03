use bevy::prelude::*;
use serde::{Deserialize,Serialize};
use std::collections::BTreeMap;
pub type Attr=BTreeMap<String,String>;
pub fn val(a:&Attr,k:&str)->i64 {a.get(k).and_then(|s|s.parse().ok()).unwrap_or(0)}
pub fn text<'a>(a:&'a Attr,k:&str)->&'a str{a.get(k).map(String::as_str).unwrap_or("")}
#[derive(Clone,Deserialize,Serialize,Debug)]pub struct Item{pub id:String,pub kind:String,pub attrs:Attr,pub upgrades:Vec<Attr>,pub perks:Vec<String>}
#[derive(Clone,Deserialize,Debug)]pub struct Warrior{pub attrs:Attr,pub items:Vec<String>}
#[derive(Clone,Deserialize,Debug)]pub struct Stage{pub id:String,pub zone:String,pub battle:String,pub kind:String,pub title:String,pub location:String,pub music:String,pub attrs:Attr,pub battle_attrs:Attr,pub warriors:Vec<Warrior>,pub reward:Attr,pub reward_items:Vec<String>,pub source:String}
#[derive(Clone,Deserialize,Debug)]pub struct Line{pub speaker:String,pub text:String}
#[derive(Clone,Deserialize,Debug)]pub struct Quest{pub id:String,pub fight:String,pub result:String,pub lines:Vec<Line>,pub source:String}
#[derive(Clone,Deserialize,Debug)]pub struct Initial{pub attrs:Attr,pub owned:BTreeMap<String,i64>,pub equipped:BTreeMap<String,String>}
#[derive(Clone,Deserialize,Debug)]pub struct Recipe{pub id:String,pub perks:Vec<String>}
#[derive(Clone,Deserialize,Debug)]pub struct Achievement{pub counter:String,pub attrs:Attr}
#[derive(Clone,Deserialize,Debug)]pub struct Named{pub id:String}
#[derive(Resource,Deserialize)]pub struct Content{pub items:Vec<Item>,pub fights:Vec<Stage>,pub quests:Vec<Quest>,pub profile:Initial,pub localization:BTreeMap<String,BTreeMap<String,String>>,pub thresholds:BTreeMap<String,i64>,pub recipes:Vec<Recipe>,pub perks:Vec<Named>,pub achievements:Vec<Achievement>,pub locations:Vec<Named>}
impl Content{pub fn load()->Self{serde_json::from_str(include_str!("../assets/data/content.json")).expect("invalid imported content")}pub fn item(&self,id:&str)->Option<&Item>{self.items.iter().find(|x|x.id==id)} pub fn tr(&self,id:&str)->String{self.localization.get("eng").and_then(|m|m.get(id)).cloned().unwrap_or_else(||id.to_string())}}
