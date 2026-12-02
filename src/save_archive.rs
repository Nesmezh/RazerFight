//! Versioned, bounded, offline saves. No execution of imported content.
use crate::{content::Content,profile::Profile};
use serde::{Deserialize,Serialize};
use sha2::{Digest,Sha256};
use std::{fs,io::{Read,Write},path::{Path,PathBuf},time::{SystemTime,UNIX_EPOCH},sync::atomic::{AtomicU64,Ordering}};
pub const MAX_BYTES:usize=2*1024*1024;
const MAGIC:&str="RazerFight Rust Save";
const SCHEMA:u32=1;
#[derive(Serialize,Deserialize)]
#[serde(deny_unknown_fields)]
struct Envelope { format:String, schema:u32, game_version:String, created_unix:u64, payload:String, sha256:String }
fn digest(b:&[u8])->String{format!("{:x}",Sha256::digest(b))}
fn now()->u64{SystemTime::now().duration_since(UNIX_EPOCH).unwrap_or_default().as_secs()}
pub fn token()->String{static NEXT:AtomicU64=AtomicU64::new(0);let n=SystemTime::now().duration_since(UNIX_EPOCH).unwrap_or_default().as_nanos();format!("{:032x}",n ^ ((std::process::id() as u128)<<64) ^ (NEXT.fetch_add(1,Ordering::Relaxed) as u128))}
pub fn read_limited(path:&Path)->Result<Vec<u8>,String>{let f=fs::File::open(path).map_err(|e|e.to_string())?;let mut data=Vec::new();f.take(MAX_BYTES as u64+1).read_to_end(&mut data).map_err(|e|e.to_string())?;if data.len()>MAX_BYTES{return Err("Файл сохранения больше 2 МиБ".into());}Ok(data)}
/// Temp file in the same directory; rename commits the complete file or leaves old file intact.
pub fn atomic_write(path:&Path,data:&[u8])->Result<(),String>{
    let parent=path.parent().filter(|p|!p.as_os_str().is_empty()).unwrap_or(Path::new("."));
    fs::create_dir_all(parent).map_err(|e|e.to_string())?;
    let tmp=parent.join(format!(".rf-{}.tmp",token()));
    let result=(||->std::io::Result<()>{let mut f=fs::OpenOptions::new().create_new(true).write(true).open(&tmp)?;f.write_all(data)?;f.sync_all()?;drop(f);fs::rename(&tmp,path)?; // No fallible operation after the commit is reported as a failed write.
        #[cfg(unix)] {if let Ok(dir)=fs::File::open(parent){let _=dir.sync_all();}}
        Ok(())})();
    if result.is_err(){let _=fs::remove_file(&tmp);}result.map_err(|e|e.to_string())
}
pub fn local_dir()->PathBuf{crate::profile::path().with_file_name("saves")}
pub fn checkpoint()->PathBuf{local_dir().join("manual.rfsave")}
pub fn backup()->PathBuf{local_dir().join("before-import.rfsave")}
#[cfg(not(target_os="android"))]
pub fn desktop_export()->PathBuf{local_dir().join("export.rfsave")}
#[cfg(not(target_os="android"))]
pub fn desktop_import()->PathBuf{local_dir().join("import.rfsave")}
fn schema_keys(value:&serde_json::Value,legacy:bool)->Result<(),String>{
    let obj=value.as_object().ok_or("Профиль не является объектом JSON")?;
    let template=serde_json::to_value(Profile::default()).map_err(|e|e.to_string())?;
    let all=template.as_object().ok_or("Ошибка схемы")?;
    let required=["money","gems","xp","level","owned","equipped","completed","counters","claimed","enchantments","overrides","music","sound","fps_limit","tutorial_done"];
    if required.iter().any(|k|!obj.contains_key(*k)) || (!legacy && all.keys().any(|k|k!="bloom_mode"&&k!="motion_blur_percent"&&!obj.contains_key(k))) {return Err("Неполный профиль сохранения".into());}
    if obj.keys().any(|k|!all.contains_key(k)&&!(legacy&&k=="practice_tactic")){return Err("Неизвестные поля профиля; возможна несовместимая версия".into());}Ok(())
}
pub fn validate(p:&Profile,c:&Content)->Result<(),String>{
    let fail=|s:&str|Err(format!("Некорректное сохранение: {s}"));
    if p.total_round_wins.is_none(){return fail("счётчик побед отсутствует");}
    let max_level=c.thresholds.keys().filter_map(|k|k.parse::<i64>().ok()).max().unwrap_or(52);
    if !(1..=max_level).contains(&p.level)||p.money<0||p.gems<0||p.xp<0||p.forge_materials.iter().any(|&v|v<0)||p.counters.values().any(|&v|v<0){return fail("уровень, баланс или счётчики");}
    if p.bloom_mode>2||p.motion_blur_percent!=crate::motion_blur::normalize_intensity(p.motion_blur_percent)||!matches!(p.fps_limit,60|120)||p.control_layout.clone().normalized()!=p.control_layout{return fail("настройки управления/FPS");}
    if p.owned.len()>c.items.len()||p.equipped.len()>5||p.completed.len()>c.fights.len()||p.claimed.len()>c.achievements.len()||p.counters.len()>4096{return fail("размеры каталогов");}
    for (id,&n) in &p.owned{if c.item(id).is_none() || (n<0&&c.profile.owned.get(id)!=Some(&n)){return fail("неизвестный предмет или уровень улучшения");}}
    for (slot,id) in &p.equipped{if !crate::mythic_forge::SLOTS.contains(&slot.as_str())||!p.owned.contains_key(id)||!c.item(id).is_some_and(|i|i.kind==*slot){return fail("экипировка");}}
    if p.completed.iter().any(|id|!c.fights.iter().any(|f|f.id==*id))||p.claimed.iter().any(|id|!c.achievements.iter().any(|a|a.attrs.get("Name")==Some(id))){return fail("неизвестные достижения или бои");}
    for (id,e) in &p.enchantments{if !p.owned.contains_key(id)||!c.item(id).is_some_and(|i|crate::enchant::forge_options(&i.kind).contains(&e.as_str())){return fail("обычное зачарование");}}
    for (id,n) in &p.enchantment_aspects{if !p.enchantments.contains_key(id)||!(1..=1_000_000).contains(n){return fail("сила зачарования");}}
    for (id,e) in &p.mythic_enchantments{if !p.owned.contains_key(id)||!c.item(id).is_some_and(|i|(e==crate::enchant::REVIVAL_ID&&crate::mythic_forge::SLOTS.contains(&i.kind.as_str()))||crate::mythic_forge::groups().iter().any(|g|g.slots.contains(&i.kind)&&g.perks.contains(e))){return fail("мифическое зачарование");}}
    for (id,a) in &p.overrides{if c.item(id).is_none()||a.iter().any(|(k,v)|!matches!(k.as_str(),"WeaponDamage"|"UnarmedDamage"|"BodyDefense"|"HeadDefense"|"RangedDamage"|"MagicDamage")||!v.parse::<i64>().is_ok_and(|n|(0..=100000).contains(&n))){return fail("изменённые характеристики");}}
    Ok(())
}
pub fn encode(p:&Profile,c:&Content)->Result<Vec<u8>,String>{
    validate(p,c)?;let payload=serde_json::to_string(p).map_err(|e|e.to_string())?;
    let env=Envelope{format:MAGIC.into(),schema:SCHEMA,game_version:env!("CARGO_PKG_VERSION").into(),created_unix:now(),sha256:digest(payload.as_bytes()),payload};
    let data=serde_json::to_vec(&env).map_err(|e|e.to_string())?;if data.len()>MAX_BYTES{return Err("Сохранение больше 2 МиБ".into());}Ok(data)
}
pub struct Candidate{pub profile:Profile,pub version:String,pub legacy:bool}
pub fn decode(data:&[u8],c:&Content)->Result<Candidate,String>{
    if data.is_empty()||data.len()>MAX_BYTES{return Err("Недопустимый размер файла".into());}
    let root:serde_json::Value=serde_json::from_slice(data).map_err(|_|"Файл не является сохранением RazerFight Rust")?;
    let (value,version,legacy)=if root.get("format").is_some()||root.get("schema").is_some()||root.get("payload").is_some(){
        let env:Envelope=serde_json::from_slice(data).map_err(|_|"Повреждён заголовок сохранения")?;
        if env.format!=MAGIC||env.schema!=SCHEMA{return Err("Неподдерживаемый формат/версия сохранения".into());}
        if env.game_version.len()>64||digest(env.payload.as_bytes())!=env.sha256{return Err("Контрольная сумма сохранения не совпадает".into());}
        let value=serde_json::from_str(&env.payload).map_err(|_|"Повреждён профиль")?;(value,env.game_version,false)
    }else{(root,"Старый профиль JSON".into(),true)};
    schema_keys(&value,legacy)?;let mut p:Profile=serde_json::from_value(value).map_err(|_|"Поля профиля повреждены")?;
    if legacy{p.migrate(c);} // versioned profiles are validated without silently changing fields
    if p.total_round_wins.is_none()&&!legacy{return Err("Отсутствует счётчик побед".into());}
    if p.total_round_wins.is_none(){p.total_round_wins=Some(p.counters.get("FightWin").copied().unwrap_or(0).clamp(0,u32::MAX as i64) as u32);}
    validate(&p,c)?;Ok(Candidate{profile:p,version,legacy})
}
/// One profile file is authoritative. Write a verified rollback snapshot before replacing it.
pub fn apply_at(candidate:&Profile,current:&Profile,c:&Content,path:&Path,backup:&Path)->Result<(),String>{
    validate(candidate,c)?;let snapshot=encode(current,c)?;let next=serde_json::to_vec(candidate).map_err(|e|e.to_string())?;
    atomic_write(backup,&snapshot)?;atomic_write(path,&next)?;Ok(())
}
#[cfg(test)]mod tests{
 use super::*;
 fn initial(c:&Content)->Profile{Profile{money:1_001_650_000_000,gems:200,xp:88_000_000,level:52,owned:c.profile.owned.clone(),equipped:c.profile.equipped.clone(),total_round_wins:Some(21),fps_limit:120,..Default::default()}}
 #[test]fn complete_roundtrip(){let c=Content::load();let mut p=initial(&c);p.control_layout.fade(crate::control_layout::ControlId::Punch,-0.2);p.forge_materials=[20,30,40];p.forge_rng=78;let bytes=encode(&p,&c).unwrap();let q=decode(&bytes,&c).unwrap();assert!(!q.legacy);assert_eq!(serde_json::to_value(p).unwrap(),serde_json::to_value(q.profile).unwrap());}
 #[test]fn reject_corrupt_and_version(){let c=Content::load();let bytes=encode(&initial(&c),&c).unwrap();let mut e:Envelope=serde_json::from_slice(&bytes).unwrap();e.payload.push(' ');assert!(decode(&serde_json::to_vec(&e).unwrap(),&c).is_err());e.schema=99;assert!(decode(&serde_json::to_vec(&e).unwrap(),&c).is_err());assert!(decode(b"{}",&c).is_err());assert!(decode(&vec![0;MAX_BYTES+1],&c).is_err());}
 #[test]fn reject_invalid_values(){let c=Content::load();let mut p=initial(&c);p.money=-1;assert!(encode(&p,&c).is_err());p.money=0;p.equipped.insert("Armor".into(),"invalid".into());assert!(encode(&p,&c).is_err());}
 #[test]fn preview22_profile_defaults_bloom(){let c=Content::load();let bytes=encode(&initial(&c),&c).unwrap();let mut env:Envelope=serde_json::from_slice(&bytes).unwrap();let mut payload:serde_json::Value=serde_json::from_str(&env.payload).unwrap();payload.as_object_mut().unwrap().remove("bloom_mode");env.payload=serde_json::to_string(&payload).unwrap();env.sha256=digest(env.payload.as_bytes());let decoded=decode(&serde_json::to_vec(&env).unwrap(),&c).unwrap();assert_eq!(decoded.profile.bloom_mode,1);}
 #[test]fn preview26_motion_blur_default_and_roundtrip(){let c=Content::load();let mut p=initial(&c);let bytes=encode(&p,&c).unwrap();let mut env:Envelope=serde_json::from_slice(&bytes).unwrap();let mut payload:serde_json::Value=serde_json::from_str(&env.payload).unwrap();payload.as_object_mut().unwrap().remove("motion_blur_percent");env.payload=serde_json::to_string(&payload).unwrap();env.sha256=digest(env.payload.as_bytes());assert_eq!(decode(&serde_json::to_vec(&env).unwrap(),&c).unwrap().profile.motion_blur_percent,100);for value in (0..=200).step_by(10){p.motion_blur_percent=value;assert_eq!(decode(&encode(&p,&c).unwrap(),&c).unwrap().profile.motion_blur_percent,value);}for value in [1,201,65535]{p.motion_blur_percent=value;assert!(encode(&p,&c).is_err());}}
 #[test]fn legacy_migration(){let c=Content::load();let mut p=serde_json::to_value(initial(&c)).unwrap();let o=p.as_object_mut().unwrap();o.remove("total_round_wins");o.remove("control_layout");o.remove("forge_materials");let q=decode(&serde_json::to_vec(&p).unwrap(),&c).unwrap();assert!(q.legacy);assert_eq!(q.profile.control_layout,Default::default());}
 #[test]fn backup_restore_and_failure(){let c=Content::load();let dir=std::env::temp_dir().join(token());fs::create_dir(&dir).unwrap();let path=dir.join("active.json");let backup=dir.join("backup.rfsave");let old=initial(&c);let mut next=old.clone();next.money=15;atomic_write(&path,&serde_json::to_vec(&old).unwrap()).unwrap();assert!(apply_at(&next,&old,&c,&path,&dir).is_err());assert_eq!(serde_json::from_slice::<Profile>(&fs::read(&path).unwrap()).unwrap().money,old.money);apply_at(&next,&old,&c,&path,&backup).unwrap();assert_eq!(decode(&fs::read(&backup).unwrap(),&c).unwrap().profile.money,old.money);assert_eq!(serde_json::from_slice::<Profile>(&fs::read(&path).unwrap()).unwrap().money,15);fs::remove_dir_all(dir).unwrap();}
}
