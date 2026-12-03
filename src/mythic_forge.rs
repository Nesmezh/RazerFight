//! Original complex recipe membership. Selection is an explicit offline test mode;
//! original shard economy, random rolls and unlock rules are not emulated.
use serde::Deserialize;
use std::sync::OnceLock;
use crate::{content::{Content,Item},profile::Profile};
pub const SLOTS:[&str;5]=["Weapon","Armor","Helm","Ranged","Magic"];
#[derive(Deserialize)]pub struct Group{pub id:String,pub alias:String,pub perks:Vec<String>,pub slots:Vec<String>}
#[derive(Deserialize)]pub struct Definition{pub id:String,pub name:String,pub description:String}
#[derive(Deserialize)]struct Catalog{groups:Vec<Group>,effects:Vec<Definition>}
fn catalog()->&'static Catalog{static D:OnceLock<Catalog>=OnceLock::new();D.get_or_init(||serde_json::from_str(include_str!("../assets/data/mythic_forge.json")).expect("source mythic forge recipes"))}
pub fn groups()->&'static [Group]{&catalog().groups}
pub fn definitions()->&'static [Definition]{&catalog().effects}
pub fn is_mythic(id:&str)->bool{id==crate::enchant::REVIVAL_ID||definitions().iter().any(|d|d.id==id)}
pub fn name(c:&Content,id:&str)->String{definitions().iter().find(|d|d.id==id).map(|d|c.tr(&d.name)).unwrap_or_else(||c.tr(id))}
pub fn item_effect<'a>(p:&'a Profile,id:&str)->Option<&'a str>{
 if let Some(v)=p.mythic_enchantments.get(id){return is_mythic(v).then_some(v.as_str());}
 if let Some(v)=p.enchantments.get(id).filter(|v|is_mythic(v)){return Some(v.as_str());}
 crate::enchant::native_mythic(id)
}
pub fn count(p:&Profile,id:&str)->usize{resolved(p).iter().filter(|v|v.as_str()==id).count()}
pub fn resolved(p:&Profile)->[String;5]{SLOTS.map(|slot|p.equipped.get(slot).filter(|item|p.owned.contains_key(*item)).and_then(|item|item_effect(p,item)).unwrap_or("").to_owned())}
pub fn apply(p:&mut Profile,item:&Item,index:usize)->Result<(),String>{
 let d=definitions().get(index).ok_or("Unknown mythic effect")?;
 if !p.owned.contains_key(&item.id){return Err("Requires owned item".into());}
 if !groups().iter().any(|g|g.slots.contains(&item.kind)&&g.perks.contains(&d.id))||!crate::enchant::supported(&d.id){return Err("Unavailable recipe".into());}
 p.mythic_enchantments.insert(item.id.clone(),d.id.clone());
 if p.enchantments.get(&item.id).is_some_and(|v|is_mythic(v)){p.enchantments.remove(&item.id);p.enchantment_aspects.remove(&item.id);}
 Ok(())
}
#[cfg(test)]mod tests{use super::*;
 #[test]fn all_recipes(){assert_eq!(groups().len(),3);assert_eq!(definitions().len(),12);for d in definitions(){assert!(crate::enchant::supported(&d.id));}}
 #[test]fn separate_slots_and_full_set(){let c=Content::load();let mut p=Profile::default();for slot in SLOTS{let i=c.items.iter().find(|i|i.kind==slot).unwrap();p.owned.insert(i.id.clone(),0);p.equipped.insert(slot.into(),i.id.clone());p.enchantments.insert(i.id.clone(),"ordinary".into());apply(&mut p,i,0).unwrap();assert_eq!(p.enchantments[&i.id],"ordinary");}let id=&definitions()[0].id;assert_eq!(count(&p,id),5);assert!(resolved(&p).iter().all(|v|v==id));let i=c.item(&p.equipped["Magic"]).unwrap();apply(&mut p,i,1).unwrap();assert_eq!(count(&p,id),4);let mut a=crate::core::Fight::default().actors[0].clone();a.mythic_slots=Some(resolved(&p));crate::enchant::init_round(&mut a);assert!(crate::enchant::active(&a,crate::enchant::Kind::Monk).is_none());apply(&mut p,i,0).unwrap();a.mythic_slots=Some(resolved(&p));crate::enchant::init_round(&mut a);assert!(crate::enchant::active(&a,crate::enchant::Kind::Monk).is_some());}
}
