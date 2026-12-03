//! Declarative local overrides only. No native plugins, scripts or network access.
use std::{collections::BTreeMap,fs,path::PathBuf};
use crate::{content::{Attr,Content},profile::Profile};
pub fn load(c:&Content,p:&mut Profile)->Result<usize,String>{
 let file:PathBuf={#[cfg(target_os="android")]{PathBuf::from("/data/user/0/com.razerfight.rustport/files/mods/stats.json")}#[cfg(not(target_os="android"))]{PathBuf::from("mods/stats.json")}};
 if !file.exists(){return Ok(0)}let data=fs::read(&file).map_err(|e|e.to_string())?;if data.len()>1024*1024{return Err("stats.json exceeds 1 MiB".into())}let entries:BTreeMap<String,Attr>=serde_json::from_slice(&data).map_err(|e|e.to_string())?;
 for (id,a) in &entries{if c.item(id).is_none(){return Err(format!("Unknown item: {id}"))}for (key,v) in a{if !matches!(key.as_str(),"WeaponDamage"|"UnarmedDamage"|"BodyDefense"|"HeadDefense"|"RangedDamage"|"MagicDamage")||!v.parse::<i64>().is_ok_and(|n|(0..=100000).contains(&n)){return Err(format!("Invalid override: {id}/{key}"))}}}
 let n=entries.len();for (id,a) in entries{p.overrides.entry(id).or_default().extend(a);}Ok(n)
}
