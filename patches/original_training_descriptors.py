"""Preserve original training descriptors and rule trees, without inventing RNG."""
import hashlib,json
import xml.etree.ElementTree as ET
from pathlib import Path
STAGES="assets/sfml_data/mod/gamedata/stages.xml"
ITEMS="assets/sfml_data/mod/gamedata/list.xml"
STAGES_SHA="63c2382d89c83fc7e82444078300a6bd2dbaff5d475e04663ba0abcfeed1989c"
ITEMS_SHA="eb33d512189061b396068b286b33479b6dc1b30200cec235746cad31e92342b4"

def read(z,path,digest):
    raw=z.read(path)
    if hashlib.sha256(raw).hexdigest()!=digest:
        raise ValueError("Unexpected original source: "+path)
    return ET.fromstring(raw)

def record(e):
    return {"tag":e.tag,"attributes":dict(e.attrib),"text":e.text.strip() if e.text and e.text.strip() else "",
        "children":[record(c) for c in e]}

def extract(z):
    stages=read(z,STAGES,STAGES_SHA)
    items=read(z,ITEMS,ITEMS_SHA)
    zones=[n for n in stages.iter("Zone") if n.get("Name")=="Punchbag"]
    if len(zones)!=1:raise ValueError("Expected unique Punchbag zone")
    battles=[n for n in zones[0].iter("Battle") if n.get("Name")=="Training"]
    if len(battles)!=1:raise ValueError("Expected unique Training battle")
    battle=battles[0]
    fights=list(battle.iter("Fight"))
    if len(fights)<2:raise ValueError("Original training fight list is incomplete")
    # Native 0x33cb788 selects count-1 if Disciple is enabled. Keep the
    # full source ordering, not a catalog of guessed random weapons.
    rival=fights[-1]
    # Resolve template inheritance within the same authored template group.
    parent={c:p for p in stages.iter() for c in p}
    disciple=[n for n in stages.iter("Template") if n.get("Name")=="Dojo_Disciple"]
    if len(disciple)!=1:raise ValueError("Expected unique Dojo_Disciple")
    group=parent[disciple[0]]
    templates={n.get("Name"):n for n in group if n.tag=="Template" and n.get("Name")}
    chain=[];seen=set();node=disciple[0]
    while node is not None:
        name=node.get("Name")
        if name in seen:raise ValueError("Cyclic disciple template inheritance")
        seen.add(name);chain.append(record(node))
        base=node.get("Template")
        if base and base not in templates:raise ValueError("Missing source template "+base)
        node=templates.get(base) if base else None
    chain.reverse()
    progress=read(z,"assets/sfml_data/mod/gamedata/CharacterProgress.xml","224d92b8a8429ef611436e37047cca936915dc9522926cafba7e73f148925c9c")
    # Preserve the authored level groups separately from unlocked ownership.
    # PerkTree is not a grant event and absent entries are not synthesized.
    tree=progress.find("./PerkTree")
    if tree is None:raise ValueError("Missing original PerkTree")
    player_perk_levels=[record(level) for level in tree.findall("Level")]
    if not player_perk_levels:raise ValueError("Empty original PerkTree")
    ids={p["attributes"]["Name"] for t in chain for c in t["children"] if c["tag"]=="Perks" for p in c["children"] if p["tag"]=="Perk"}
    moves={}
    for p in progress.iter("Perk"):
        if p.get("Name") in ids and p.get("Move"):
            name=p.get("Name");move=p.get("Move")
            if name in moves and moves[name]!=move:raise ValueError("Conflicting perk move "+name)
            moves[name]=move
    if set(moves)!=ids:raise ValueError("Incomplete disciple move perk source")
    moves_tree=read(z,"assets/sfml_data/mod/gamedata/animations/moves.xml","9fdcce0387db79376ca8506663f1f6de76cd07568e142ff3a9c2596b8c645d14")
    # Keep direct authored animation tags and lock intervals indexed by
    # BOTH original Move name and byte clip. Shared clips are not aliases.
    # This is deliberately a local-row catalogue, not expanded templates.
    animation_context_rows=[]
    # Preserve named animation declarations verbatim; duplicates and
    # nontrivial declarations remain explicit, not flattened heuristically.
    animation_template_rows=[record(n) for n in moves_tree.iter("Template") if n.get("Name")]
    for move in moves_tree.findall("./Moves/Move"):
        name=move.get("Name")
        clip=Path(move.get("FileName","")).stem.lower()
        if not name or not clip:continue
        row={"tag":"Move","attributes":{"Name":name,"Clip":clip,
             "Template":move.get("Template","")},"text":"","children":[]}
        for iv in move.findall("./Intervals/Interval"):
            row["children"].append(record(iv))
        animation_context_rows.append(row)
    parents={c:p for p in moves_tree.iter() for c in p}
    definitions=[]
    for node in moves_tree.iter():
        # Keep the complete authored movement record, including each
        # condition, input variant and attack interval, in original order.
        if node.get("Name") not in moves.values():continue
        ancestors=[];p=parents.get(node)
        while p is not None:
            ancestors.append({"tag":p.tag,"attributes":dict(p.attrib)})
            p=parents.get(p)
        definitions.append({"ancestors":list(reversed(ancestors)),"record":record(node)})
    requirements=[]
    for node in moves_tree.iter("Perk"):
        if node.get("Name") not in ids:continue
        ancestors=[];p=parents.get(node)
        while p is not None:
            ancestors.append({"tag":p.tag,"attributes":dict(p.attrib)})
            p=parents.get(p)
        requirements.append({"perk":node.get("Name"),"ancestors":list(reversed(ancestors)),"record":record(node)})
    # Preserve the exact item types and model names, including BODY_KENJI.
    # An authored Body item can also be an Armor slot; do not infer layers
    # from ID prefixes or render an extra mesh without source slot evidence.
    referenced=set()
    for template in chain:
        for child in template["children"]:
            if child["tag"]=="Items":
                referenced.update(r["attributes"]["Name"] for r in child["children"] if r["tag"]=="Item")
    referenced.update(n.get("Name") for n in rival.iter("EquipItem") if n.get("Name"))
    visual_items=[record(n) for n in items.iter("Item") if n.get("Name") in referenced]
    weapon_items={}
    for n in items.iter("Item"):
        if n.get("Type")=="Weapon" and n.get("Name"):
            weapon_items[n.get("Name")]=dict(n.attrib)
    refs=[]
    for n in rival.iter():
        for key,val in n.attrib.items():
            if val in weapon_items:
                refs.append({"rule":n.tag,"attribute":key,"id":val,"source_item":weapon_items[val]})
    return {"stage_sha256":STAGES_SHA,"item_sha256":ITEMS_SHA,
            "zone":record(zones[0]),"battle_attributes":dict(battle.attrib),
            "fights":[record(f) for f in fights],"disciple_index":len(fights)-1,"disciple_templates":chain,"disciple_perk_moves":moves,"player_perk_levels":player_perk_levels,"disciple_move_definitions":definitions,"disciple_move_requirements":requirements,"animation_context_rows":animation_context_rows,"animation_template_rows":animation_template_rows,
            "explicit_weapon_references":refs,"disciple_source_items":visual_items,
            "limitations":["Weapon references alone do not prove eligibility or RNG. Preserve rule order, attributes, and nested branches."]}

def rust_string(s):
    # JSON's default escaped unicode is not Rust string syntax.
    return json.dumps(s,ensure_ascii=False)

def rust_node(n):
    attrs=",".join("("+rust_string(k)+","+rust_string(v)+")" for k,v in n["attributes"].items())
    children=",".join(rust_node(c) for c in n["children"])
    return "TrainingRule{tag:"+rust_string(n["tag"])+",attributes:&["+attrs+"],text:"+rust_string(n["text"])+",children:&["+children+"]}"

RUST=r'''
/// Authored XML tree, with child order and every attribute retained.
#[derive(Clone,Copy,Debug)]
pub struct TrainingRule{
    pub tag:&'static str,
    pub attributes:&'static [(&'static str,&'static str)],
    pub text:&'static str,
    pub children:&'static [TrainingRule],
}
impl TrainingRule{
    pub fn attr(&self,key:&str)->Option<&'static str>{
        self.attributes.iter().find(|(k,_)|*k==key).map(|(_,v)|*v)
    }
    pub fn walk(&self,visit:&mut impl FnMut(&TrainingRule)){
        visit(self);
        for child in self.children{child.walk(visit);}
    }
}
/// Source descriptor selection from 0x33cb788. The first supplied fight
/// is the existing bag descriptor; Disciple uses the last source fight.
/// Rule execution remains separate, not flattened into a uniform RNG.
pub fn source_training_fight(disciple:bool)->Option<&'static TrainingRule>{
    let base=TRAINING_FIGHTS.first()?;
    crate::original_training_tick::disciple_fight_descriptor(disciple,base,TRAINING_FIGHTS)
}
#[cfg(test)]
mod tests{
    use super::*;
    #[test]fn source_descriptor_order_and_factory_branch(){
        assert!(TRAINING_FIGHTS.len()>=2);
        assert!(TRAINING_FIGHTS.iter().all(|n|n.tag=="Fight"));
        assert!(std::ptr::eq(source_training_fight(false).unwrap(),TRAINING_FIGHTS.first().unwrap()));
        assert!(std::ptr::eq(source_training_fight(true).unwrap(),TRAINING_FIGHTS.last().unwrap()));
    }
    #[test]fn original_bag_rule_tree_retains_equipment_variants(){
        let mut ids=Vec::new();
        source_training_fight(false).unwrap().walk(&mut |n|{
            if matches!(n.tag,"Item"|"EquipItem"){if let Some(id)=n.attr("Name"){ids.push(id);}}
        });
        assert!(ids.contains(&"SkeletonPunchingBag"));
        assert!(ids.contains(&"PunchingBag"));
        assert!(ids.contains(&"Anniversary10ThSkeletonPunchingBag"));
        assert!(ids.contains(&"Anniversary10ThPunchingBag"));
    }
    #[test]fn authored_weapon_references_are_nonempty_and_preserve_rule_provenance(){
        for &(tag,attr,id) in TRAINING_WEAPON_REFERENCES{
            assert!(!tag.is_empty()&&!attr.is_empty()&&!id.is_empty());
            let mut found=false;
            source_training_fight(true).unwrap().walk(&mut |n|{
                if n.tag==tag&&n.attr(attr)==Some(id){found=true;}
            });
            assert!(found);
        }
    }
}

/// Native EquipItem side parser at 0x30ac1ec (field +0x64).
/// Player and unmatched/absent strings produce 1, Bot 2, All 3.
/// Keep exact case and do not infer a side from the equipment slot.
#[derive(Clone,Copy,Debug,PartialEq,Eq)]
#[repr(u8)]
pub enum EquipRuleSide{Player=1,Bot=2,All=3}
pub fn equip_rule_side(value:Option<&str>)->EquipRuleSide{
 match value{
  Some("Bot")=>EquipRuleSide::Bot,
  Some("All")=>EquipRuleSide::All,
  _=>EquipRuleSide::Player,
 }
}
impl EquipRuleSide{
 pub fn applies_to_bot(self)->bool{matches!(self,Self::Bot|Self::All)}
}
#[cfg(test)]
mod equipment_side_tests{
 use super::*;
 #[test]fn native_apply_to_values_and_default(){
  assert_eq!(equip_rule_side(Some("Player")) as u8,1);
  assert_eq!(equip_rule_side(Some("Bot")) as u8,2);
  assert_eq!(equip_rule_side(Some("All")) as u8,3);
  for value in [None,Some(""),Some("bot"),Some("unknown")]{
   assert_eq!(equip_rule_side(value),EquipRuleSide::Player);
   assert!(!equip_rule_side(value).applies_to_bot());
  }
  assert!(equip_rule_side(Some("Bot")).applies_to_bot());
  assert!(equip_rule_side(Some("All")).applies_to_bot());
 }
}
/// Fixed descriptor and mutable acquired slots. Source 0x34f8a68
/// constructs a random rule; 0x31cdd14 refreshes rule kind 2 before
/// participant equipment application (0x34ecde8).
#[derive(Debug,PartialEq,Eq)]
pub struct DiscipleEquipment{
 pub weapon:String,pub armor:String,pub helm:String,pub ranged:String,pub magic:String,
 pub no_perks:Vec<&'static str>,pub no_buttons:Vec<&'static str>,
}
impl DiscipleEquipment{
 fn set_slot(&mut self,kind:&str,id:String)->Option<()>{
  match kind{
   "Weapon"=>self.weapon=id,"Armor"=>self.armor=id,"Helm"=>self.helm=id,
   "Ranged"=>self.ranged=id,"Magic"=>self.magic=id,_=>return None,
  }
  Some(())
 }
}
/// Construct the fixed portion of the source dojo descriptor. Random
/// records are not materialized here by the port: their constructor
/// lifetime relative to scene setup is not yet established.
pub fn disciple_fixed_equipment(mut item_kind:impl FnMut(&str)->Option<&'static str>)->Option<DiscipleEquipment>{
 let fight=source_training_fight(true)?;
 let rules=fight.children.iter().find(|r|r.tag=="Rules")?;
 let mut out=DiscipleEquipment{weapon:"Fists".into(),armor:"Body".into(),helm:"Head".into(),ranged:"NoRanged".into(),magic:"NoMagic".into(),no_perks:vec![],no_buttons:vec![]};
 for rule in rules.children{
  match rule.tag{
   "EquipItem"=>{
    if !equip_rule_side(rule.attr("ApplyTo")).applies_to_bot(){continue;}
    let id=rule.attr("Name")?;
    out.set_slot(item_kind(id)?,id.to_owned())?;
   },
   "RandomAquiredItem"=>{},
   "NoPerks"=>out.no_perks.push(rule.attr("Name")?),
   "NoButton"=>out.no_buttons.push(rule.attr("Name")?),
   _=>return None,
  }
 }
 Some(out)
}
/// Mutable native rule results (+0x58), distinct from equipped slots.
#[derive(Debug,Default,PartialEq,Eq)]
pub struct AcquiredRuleSelections{
 pub weapon:Option<String>,pub ranged:Option<String>,pub magic:Option<String>,
}
/// 0x31cdd14 refreshes the source rules in order, and 0x34f8b5c
/// overwrites the cached result even when the acquired list is empty.
pub fn refresh_acquired_rules(
 mut item_kind:impl FnMut(&str)->Option<&'static str>,
 mut random_acquired:impl FnMut(&str)->Option<String>,
)->Option<AcquiredRuleSelections>{
 let fight=source_training_fight(true)?;
 let rules=fight.children.iter().find(|r|r.tag=="Rules")?;
 let mut out=AcquiredRuleSelections::default();
 for rule in rules.children{
  if rule.tag!="RandomAquiredItem"||!equip_rule_side(rule.attr("ApplyTo")).applies_to_bot(){continue;}
  let kind=rule.attr("Type")?;
  let id=random_acquired(kind);
  if let Some(ref id)=id{if item_kind(id)!=Some(kind){return None;}}
  match kind{"Weapon"=>out.weapon=id,"Ranged"=>out.ranged=id,"Magic"=>out.magic=id,_=>return None}
 }
 Some(out)
}
/// 0x316c4b0: a null rule item (+0x58) skips application, not the
/// existing equipment slot. A fresh template already contains defaults.
pub fn apply_acquired_rules(out:&mut DiscipleEquipment,selected:AcquiredRuleSelections){
 if let Some(id)=selected.weapon{out.weapon=id;}
 if let Some(id)=selected.ranged{out.ranged=id;}
 if let Some(id)=selected.magic{out.magic=id;}
}
pub fn refresh_disciple_equipment(out:&mut DiscipleEquipment,
 item_kind:impl FnMut(&str)->Option<&'static str>,
 random_acquired:impl FnMut(&str)->Option<String>,
)->Option<()>{
 let selected=refresh_acquired_rules(item_kind,random_acquired)?;
 apply_acquired_rules(out,selected);
 Some(())
}
/// Current Home adapter performs one refresh immediately before applying
/// the descriptor. Additional native construction-time RNG draws remain
/// unbound until the actual scene lifetime is established.
pub fn disciple_equipment(
 mut item_kind:impl FnMut(&str)->Option<&'static str>,
 random_acquired:impl FnMut(&str)->Option<String>,
)->Option<DiscipleEquipment>{
 let mut out=disciple_fixed_equipment(&mut item_kind)?;
 refresh_disciple_equipment(&mut out,&mut item_kind,random_acquired)?;
 Some(out)
}
/// Source inventory list mutation (0x31d3728, predicate 0x31d6154).
/// XML loading appends every record; an explicit replace operation finds
/// the first equal item name and writes that same position, or appends.
pub fn acquired_inventory_insert<T>(inventory:&mut Vec<T>,record:T,replace:bool,id:impl Fn(&T)->&str){
 if replace{
  if let Some(i)=inventory.iter().position(|old|id(old)==id(&record)){
   inventory[i]=record;return;
  }
 }
 inventory.push(record);
}
/// Reconcile a unique-ID Rust save adapter without reordering known entries.
/// Unknown legacy records are appended in the caller's supplied order.
/// This is migration policy, not an original native save format.
pub fn reconcile_acquired_order(order:&mut Vec<String>,owned:impl IntoIterator<Item=String>){
 let owned:Vec<String>=owned.into_iter().collect();
 let mut seen=std::collections::BTreeSet::new();
 order.retain(|id|owned.contains(id)&&seen.insert(id.clone()));
 for id in owned{
  if seen.insert(id.clone()){order.push(id);}
 }
}
#[cfg(test)]
mod acquired_inventory_order_tests{
 use super::*;
 #[test]fn native_append_and_replace_first_matching_name(){
  let mut records=vec![("A",1),("B",2),("A",3)];
  acquired_inventory_insert(&mut records,("A",4),true,|r|r.0);
  assert_eq!(records,[("A",4),("B",2),("A",3)]);
  acquired_inventory_insert(&mut records,("B",5),false,|r|r.0);
  acquired_inventory_insert(&mut records,("C",6),true,|r|r.0);
  assert_eq!(records,[("A",4),("B",2),("A",3),("B",5),("C",6)]);
 }
 #[test]fn legacy_migration_keeps_known_order_and_appends_new_records(){
  let mut order=vec!["B".into(),"A".into(),"B".into(),"gone".into()];
  reconcile_acquired_order(&mut order,["A","C","B","D"].into_iter().map(str::to_owned));
  assert_eq!(order,["B","A","C","D"]);
 }
}
/// Native list filtering at 0x31d3d34: skip records without a resolved
/// descriptor (+0x18), compare its Type (+0x30) exactly, append in order.
/// Do not deduplicate or apply an ownership/level/visual predicate here.
pub fn native_acquired_pool<'a>(kind:&str,inventory:impl IntoIterator<Item=Option<(&'a str,&'a str)>>)->Vec<&'a str>{
 inventory.into_iter().flatten().filter_map(|(id,ty)|(ty==kind).then_some(id)).collect()
}
/// Provisional Rust inventory adapter: acquired records with descriptors.
/// Original +0x28 is filled in XML order (0x31d39a4 -> 0x31d3728);
/// a Rust catalog traversal still cannot reconstruct that saved order.
/// Runtime support is deliberately NOT a sampling predicate.
pub fn acquired_pool<'a>(kind:&str,catalog:impl IntoIterator<Item=(&'a str,&'a str,bool,bool)>)->Vec<&'a str>{
 native_acquired_pool(kind,catalog.into_iter().map(|(id,ty,owned,_supported)|
  (owned&&!id.is_empty()).then_some((id,ty))))
}
/// A missing port asset is handled after the original sampling decision,
/// with no resampling; the caller retains the empty/default slot.
pub fn supported_acquired_result<'a>(selected:Option<&'a str>,supported:impl FnOnce(&str)->bool)->Option<&'a str>{
 selected.filter(|id|supported(id))
}
#[cfg(test)]
mod equipment_rules_tests{
 use super::*;
 fn kind(id:&str)->Option<&'static str>{
  match id{"HEAD_KENJI"=>Some("Helm"),"ARMOR_SENSEI_KENDO"=>Some("Armor"),
  "w"=>Some("Weapon"),"r"=>Some("Ranged"),"m"=>Some("Magic"),_=>None}
 }
 #[test]fn source_order_fixed_equipment_and_acquired_slots(){
  let mut order=Vec::new();
  let r=disciple_equipment(kind,|k|{order.push(k.to_owned());Some(match k{"Weapon"=>"w","Ranged"=>"r","Magic"=>"m",_=>panic!("unexpected rule")}.into())}).unwrap();
  assert_eq!(order,["Weapon","Ranged","Magic"]);
  assert_eq!((&*r.helm,&*r.armor),("HEAD_KENJI","ARMOR_SENSEI_KENDO"));
  assert_eq!((&*r.weapon,&*r.ranged,&*r.magic),("w","r","m"));
  assert_eq!(r.no_perks,["EndStanceClear"]);assert_eq!(r.no_buttons,["RaidCharge"]);
 }
 #[test]fn refresh_clears_cached_rule_results_but_null_application_keeps_equipped_slots(){
  let mut gear=disciple_fixed_equipment(kind).unwrap();
  let mut calls=Vec::new();
  let selected=refresh_acquired_rules(kind,|slot|{
   calls.push(slot.to_owned());Some(match slot{"Weapon"=>"w","Ranged"=>"r","Magic"=>"m",_=>unreachable!()}.into())
  }).unwrap();
  assert_eq!(calls,["Weapon","Ranged","Magic"]);
  apply_acquired_rules(&mut gear,selected);
  assert_eq!((&*gear.weapon,&*gear.ranged,&*gear.magic),("w","r","m"));
  calls.clear();
  let empty=refresh_acquired_rules(kind,|slot|{calls.push(slot.to_owned());None}).unwrap();
  assert_eq!(empty,AcquiredRuleSelections::default());
  assert_eq!(calls,["Weapon","Ranged","Magic"]);
  apply_acquired_rules(&mut gear,empty);
  assert_eq!((&*gear.weapon,&*gear.ranged,&*gear.magic),("w","r","m"));
  assert_eq!((&*gear.helm,&*gear.armor),("HEAD_KENJI","ARMOR_SENSEI_KENDO"));
  assert_eq!(gear.no_perks,["EndStanceClear"]);assert_eq!(gear.no_buttons,["RaidCharge"]);
 }
 #[test]fn empty_acquired_pool_keeps_default_slots(){
  let r=disciple_equipment(kind,|_|None).unwrap();
  assert_eq!((&*r.weapon,&*r.ranged,&*r.magic),("Fists","NoRanged","NoMagic"));
 }
 #[test]fn native_filter_preserves_duplicates_and_exact_type(){
  assert_eq!(native_acquired_pool("Weapon",[Some(("b","Weapon")),None,Some(("a","weapon")),
   Some(("c","Magic")),Some(("a","Weapon")),Some(("b","Weapon"))]),["b","a","b"]);
 }
 #[test]fn source_slots_use_one_bounded_sample_each_and_skip_empty_pool(){
  use crate::original_training_tick::{NativeTrainingRng,next_weapon};
  let mut rng=NativeTrainingRng::new(1);
  let inventory=[Some(("w","Weapon")),None,Some(("m","Magic")),Some(("w","Weapon"))];
  let mut calls=Vec::new();
  let gear=disciple_equipment(kind,|slot|{
    calls.push(slot.to_owned());
    let pool=native_acquired_pool(slot,inventory);
    next_weapon(&pool,"",&mut rng).map(str::to_owned)
  }).unwrap();
  assert_eq!(calls,["Weapon","Ranged","Magic"]);
  assert_eq!((&*gear.weapon,&*gear.ranged,&*gear.magic),("w","NoRanged","m"));
  assert_eq!(rng.current_state(),1147902781);
 }
 #[test]fn acquired_candidates_exclude_unowned_wrong_type_but_not_unsupported(){
  assert_eq!(acquired_pool("Weapon",[("a","Weapon",true,true),("b","Weapon",false,true),
  ("c","Magic",true,true),("d","Weapon",true,false),("e","Weapon",true,true)]),["a","d","e"]);
  assert!(disciple_equipment(kind,|_|Some("m".into())).is_none());
 }
 #[test]fn unsupported_selection_does_not_redraw(){
  use crate::original_training_tick::{NativeTrainingRng,next_weapon};
  let mut rng=NativeTrainingRng::new(1);
  let pool=acquired_pool("Weapon",[("a","Weapon",true,true),("b","Weapon",true,false)]);
  let picked=next_weapon(&pool,"",&mut rng);
  assert_eq!(picked,Some("b"));
  assert_eq!(supported_acquired_result(picked,|id|id!="b"),None);
  assert_eq!(rng.current_state(),377401575);
 }
}

/// Template inheritance: parent attributes first, local warrior overrides last.
/// Keep all source item records and alignment rules in order. Item replacement
/// and numeric alignment are distinct phases of the original battle loader.
#[derive(Debug)]
pub struct DiscipleTemplate{
 pub attrs:std::collections::BTreeMap<String,String>,
 pub items:Vec<String>,
 pub alignment:Vec<TrainingRule>,pub perks:Vec<String>,
}
pub fn disciple_template()->Option<DiscipleTemplate>{
 let fight=source_training_fight(true)?;
 let warriors=fight.children.iter().find(|r|r.tag=="Warriors")?;
 let warrior=warriors.children.iter().find(|r|r.tag=="Warrior")?;
 if warrior.attr("Template")!=DISCIPLE_TEMPLATES.last()?.attr("Name"){return None;}
 let mut out=DiscipleTemplate{attrs:Default::default(),items:vec![],alignment:vec![],perks:vec![]};
 for row in DISCIPLE_TEMPLATES.iter().chain(std::iter::once(warrior)){
  for &(k,v) in row.attributes{
   if !matches!(k,"Name"|"Template"){out.attrs.insert(k.into(),v.into());}
  }
  for child in row.children{
   match child.tag{
    // Native template merge 0x32a2eb4 removes an existing child block
    // before copying an explicitly present local Items, Perks or
    // AttributesAlign node. Missing blocks retain inherited content.
    "Items"=>{out.items.clear();for item in child.children{
     if item.tag=="Item"{out.items.push(item.attr("Name")?.into());}
    }},
    "Perks"=>{out.perks.clear();for perk in child.children{
     if perk.tag=="Perk"{out.perks.push(perk.attr("Name")?.into());}
    }},
    "AttributesAlign"=>{out.alignment.clear();out.alignment.extend_from_slice(child.children);},
    _=>{},
   }
  }
 }
 Some(out)
}
pub fn training_rule_disabled(disciple:bool,tag:&str,name:&str)->bool{
 let Some(fight)=source_training_fight(disciple)else{return false;};
 fight.children.iter().find(|n|n.tag=="Rules").is_some_and(|r|
  r.children.iter().any(|n|n.tag==tag&&n.attr("Name")==Some(name)))
}
#[cfg(test)]
mod template_tests{
 use super::*;
 #[test]fn inherited_disciple_attributes_and_body_are_source_authored(){
  let d=disciple_template().unwrap();
  for (k,v) in [("FirstName","NAME_KENJI"),("Avatar","character_disciple"),("Voice","Male"),
   ("Tactic","Standard"),("WeaponDamage","2"),("UnarmedDamage","2"),("BodyDefense","2"),
   ("HeadDefense","-3"),("CriticalChance","0")]{
    assert_eq!(d.attrs.get(k).map(String::as_str),Some(v));
  }
  for id in ["Fists","BODY_KENJI","ARMOR_KENDO","HEAD_DISCIPLE","Skeleton"]{
   assert!(d.items.iter().any(|v|v==id));
  }
 }
 #[test]fn source_alignment_values_remain_signed_and_ordered(){
  let d=disciple_template().unwrap();
  let rules=&d.alignment;
  assert!(rules.windows(2).any(|p|p[0].tag=="Delta"&&p[0].attr("Factor")==Some("0")&&
   p[0].attr("Shift")==Some("0")&&p[0].attr("Priority")==Some("1")&&
   p[1].tag=="Delta"&&p[1].attr("Factor")==Some("1")&&p[1].attr("Shift")==Some("-10")&&p[1].attr("Priority")==Some("1")));
 }
 #[test]fn both_targets_share_authored_training_restrictions(){
  for rival in [false,true]{
   assert!(training_rule_disabled(rival,"NoPerks","EndStanceClear"));
   assert!(training_rule_disabled(rival,"NoButton","RaidCharge"));
   assert!(!training_rule_disabled(rival,"NoPerks","Critical"));
  }
 }
}

/// Construct the existing Content stage key from the original fight Name.
pub fn training_stage_id(disciple:bool)->Option<String>{
 let fight=source_training_fight(disciple)?;
 Some(format!("Punchbag|Training|{}",fight.attr("Name")?))
}
/// Exact list.xml item record, independent of the source ID prefix.
pub fn disciple_source_item(id:&str)->Option<&'static TrainingRule>{
 let mut matching=DISCIPLE_SOURCE_ITEMS.iter().filter(|n|n.attr("Name")==Some(id));
 let item=matching.next()?;
 if matching.next().is_some(){return None;}
 Some(item)
}
#[cfg(test)]
mod native_merge_tests{
 use super::*;
 #[test]fn local_alignment_block_replaces_inherited_deltas(){
  let d=disciple_template().unwrap();
  assert_eq!(d.alignment.len(),2);
  assert_eq!(d.alignment[0].attr("Factor"),Some("0"));
  assert_eq!(d.alignment[1].attr("Factor"),Some("1"));
  assert_eq!(d.alignment[1].attr("Shift"),Some("-10"));
  assert!(d.alignment.iter().all(|n|n.attr("Priority")==Some("1")));
 }
 #[test]fn inherited_perks_and_local_items_are_preserved(){
  let d=disciple_template().unwrap();
  assert_eq!(d.items,["Fists","BODY_KENJI","ARMOR_KENDO","HEAD_DISCIPLE","Skeleton"]);
  assert_eq!(d.perks,["PERK_DOUBLE_SWEEP","PERK_DOUBLE_JUMP_KICK","PERK_TWO_FOOT_JUMP_KICK","PERK_ELBOW_STRIKE","PERK_BACK_FLIP_KICK"]);
  for id in ["BODY_KENJI","HEAD_KENJI","ARMOR_SENSEI_KENDO"]{
   let n=disciple_source_item(id).expect("original item record");
   assert!(n.attr("Type").is_some());assert!(n.attr("Model").is_some());
  }
 }
 #[test]fn exact_training_alignment_context_keys(){
  assert_eq!(training_stage_id(false).as_deref(),Some("Punchbag|Training|1"));
  assert_eq!(training_stage_id(true).as_deref(),Some("Punchbag|Training|2"));
 }
}

/// Reduce the template and equipment rule records to one item per slot.
/// The source catalog, not the item's ID prefix, determines its type.
/// Replacing a slot retains its original position in the participant list.
pub fn final_disciple_items(template:&DiscipleTemplate,gear:&DiscipleEquipment,
 mut kind:impl FnMut(&str)->Option<&'static str>)->Option<Vec<String>>{
 let mut slots:Vec<(&str,String)>=Vec::new();
 for id in template.items.iter().map(String::as_str).chain([
  gear.weapon.as_str(),gear.armor.as_str(),gear.helm.as_str(),
  gear.ranged.as_str(),gear.magic.as_str()
 ]){
  let ty=kind(id).or_else(||disciple_source_item(id)?.attr("Type"))?;
  if let Some((_,existing))=slots.iter_mut().find(|(k,_)|*k==ty){*existing=id.to_owned();}
  else{slots.push((ty,id.to_owned()));}
 }
 Some(slots.into_iter().map(|(_,id)|id).collect())
}
#[cfg(test)]
mod final_slot_tests{
 use super::*;
 #[test]fn source_armor_slot_replaces_both_old_body_and_armor(){
  let t=disciple_template().unwrap();
  let gear=disciple_equipment(|id|disciple_source_item(id)?.attr("Type"),|_|None).unwrap();
  let ids=final_disciple_items(&t,&gear,|id|disciple_source_item(id)?.attr("Type")).unwrap();
  assert!(ids.contains(&"ARMOR_SENSEI_KENDO".into()));
  assert!(ids.contains(&"HEAD_KENJI".into()));
  assert!(ids.contains(&"Skeleton".into()));
  for obsolete in ["BODY_KENJI","ARMOR_KENDO","HEAD_DISCIPLE"]{
   assert!(!ids.iter().any(|id|id==obsolete));
  }
  assert_eq!(ids.len(),6);
 }
 #[test]fn fixed_gear_uses_exact_catalog_models(){
  for (id,kind,model) in [("BODY_KENJI","Armor","mdl_body_kenji"),("ARMOR_SENSEI_KENDO","Armor","mdl_armor_kendo"),("HEAD_KENJI","Helm","mdl_head_kenji")]{
   let row=disciple_source_item(id).unwrap();
   assert_eq!(row.attr("Type"),Some(kind));assert_eq!(row.attr("Model"),Some(model));
  }
 }
}

/// CharacterProgress.xml links each inherited move perk to an exact source
/// move name. This table is not an animation scheduler.
pub fn disciple_perk_move(name:&str)->Option<&'static str>{
 DISCIPLE_PERK_MOVES.iter().find(|(id,_)|*id==name).map(|(_,m)|*m)
}
#[cfg(test)]
mod move_perk_source_tests{
 use super::*;
 #[test]fn all_inherited_move_perks_have_exact_source_moves(){
  let t=disciple_template().unwrap();
  assert_eq!(t.perks.len(),5);
  for (perk,source) in [("PERK_DOUBLE_SWEEP","DoubleSweep"),("PERK_DOUBLE_JUMP_KICK","DoubleJumpKick"),("PERK_TWO_FOOT_JUMP_KICK","TwoFootJumpKick"),("PERK_ELBOW_STRIKE","ElbowStrike"),("PERK_BACK_FLIP_KICK","BackFlipKick")]{
   assert!(t.perks.iter().any(|v|v==perk));
   assert_eq!(disciple_perk_move(perk),Some(source));
  }
  assert!(disciple_perk_move("UNKNOWN").is_none());
 }
}

/// A source move can be offered to the trainee only when its required
/// inherited perk is actually present. Keep the port's current
/// ordinary actions unchanged; no alias to a different movement.
pub fn enabled_disciple_moves<'a>(perks:impl IntoIterator<Item=&'a str>)->Vec<&'static str>{
 let mut out=Vec::new();
 for perk in perks{
  if training_rule_disabled(true,"NoPerks",perk){continue;}
  if let Some(name)=disciple_perk_move(perk){
   if !out.contains(&name){out.push(name);}
  }
 }
 out
}
pub fn disciple_move_enabled(perks:&[String],name:&str)->bool{
 enabled_disciple_moves(perks.iter().map(String::as_str)).contains(&name)
}
#[cfg(test)]
mod disciple_move_eligibility_tests{
 use super::*;
 #[test]fn inherited_perks_enable_only_original_named_moves(){
  let template=disciple_template().unwrap();
  let moves=enabled_disciple_moves(template.perks.iter().map(String::as_str));
  assert_eq!(moves,["DoubleSweep","DoubleJumpKick","TwoFootJumpKick","ElbowStrike","BackFlipKick"]);
  assert!(disciple_move_enabled(&template.perks,"ElbowStrike"));
  assert!(!disciple_move_enabled(&template.perks,"HeavyPunch"));
 }
 #[test]fn missing_or_duplicate_perks_do_not_create_extra_candidates(){
  assert!(enabled_disciple_moves(["EndStanceClear","unknown"]).is_empty());
  assert_eq!(enabled_disciple_moves(["PERK_DOUBLE_SWEEP","PERK_DOUBLE_SWEEP"]),["DoubleSweep"]);
  assert!(!disciple_move_enabled(&[],"DoubleSweep"));
 }
}

/// 0x332de50, SHA256 31ade898d8d408c7d52714e0208d5d06c111d3e96fa7c19354799381bb0affb2.
/// 0x332dcf8, SHA256 8b69ad8022b66107354f0fce10367e87a7e119114d9ce833af5c614dde04710b.
/// Iterate in insertion order; return the first record whose +0x18 i32
/// equals the argument. Names are NOT part of the duplicate check.
pub fn source_perk_choice_at(choices:&[(String,i32)],source_index:i32)->Option<&(String,i32)>{
 choices.iter().find(|(_,index)|*index==source_index)
}
/// Non-null string subset of 0x332de50: reject a used index or empty name,
/// preserve the exact integer, then append. No level is inferred here.
pub fn source_new_perk_choice(choices:&[(String,i32)],name:&str,source_index:i32)->Option<(String,i32)>{
 if source_perk_choice_at(choices,source_index).is_some()||name.is_empty(){return None}
 Some((name.to_owned(),source_index))
}
/// 0x3308234, SHA256 6503fcf263555090e49a15b5e6b3d8cdce3019473eb5eb50997cd2f54e52d525.
/// The next group is the first in the actual list with a strictly larger
/// integer field. Do not sort the list or compute current + 1.
pub fn source_next_perk_group<T>(groups:&[T],current:i32,index:impl Fn(&T)->i32)->Option<&T>{
 groups.iter().find(|row|index(row)>current)
}
/// 0x3307640 removes only the first matching name from the resolved list.
/// Callers supply the list; its owning subsystem is not assumed here.
pub fn source_remove_first_perk<T>(rows:&mut Vec<T>,selected:&str,name:impl Fn(&T)->&str)->bool{
 if let Some(i)=rows.iter().position(|row|name(row)==selected){rows.remove(i);true}else{false}
}
/// 0x3307914: collect exact group rows until the first greater index.
pub fn source_perk_rows_at<T>(rows:&[T],current:i32,index:impl Fn(&T)->i32)->Vec<&T>{
 rows.iter().take_while(|r|index(r)<=current).filter(|r|index(r)==current).collect()
}
/// 0x3308bbc: collect the first encountered greater-index group, stop
/// at the first row greater than the most recently collected index.
/// The native traversal does not sort or assume contiguous integers.
pub fn source_perk_rows_after<T>(rows:&[T],current:i32,index:impl Fn(&T)->i32)->Vec<&T>{
 let mut last=current;let mut result=Vec::new();
 for row in rows{
  let key=index(row);
  if last>current&&key>last{break}
  if key>current{result.push(row);last=key;}
 }
 result
}
/// 0x304ea28 and 0x304e928: the coroutine slot must be empty and
/// a selected record must exist before starting ImprovePerk.
pub fn source_can_start_perk_improve(selected:bool,coroutine_active:bool)->bool{
 selected&&!coroutine_active
}
/// 0x307abdc, SHA256 f591f21f70fb9cb8572704976082d7111cc169ee361bcd30909c4eabd2b5c193.
/// Preserve the explicit override and the absent-object zero branch.
/// The normal value must already be decoded from the verified profile
/// object; this function never substitutes XP or a guessed level.
pub fn source_perk_threshold(override_value:Option<i32>,decoded_owner_value:Option<i32>)->i32{
 override_value.or(decoded_owner_value).unwrap_or(0)
}
/// 0x31e5d8c: native get_IsAvailablePerk scans state +0x18 and
/// threshold +0x1c. The caller must supply the actual 0x307abdc result.
pub fn source_has_available_perk(rows:&[(i32,i32)],profile_threshold:i32)->bool{
 rows.iter().any(|&(state,index)|state==0&&profile_threshold>=index)
}
/// 0x33082d4: for the first resolved group, assign state 2 to the
/// selected name and 1 to all others; the second resolved group gets 0.
/// Group membership is supplied by the caller, not reconstructed here.
pub fn source_perk_group_states<'a>(selected:&str,group:&[&'a str],other:&[&'a str])->Vec<(&'a str,u8)>{
 group.iter().map(|&name|(name,if name==selected{2}else{1}))
  .chain(other.iter().map(|&name|(name,0))).collect()
}
#[cfg(test)]
mod original_perk_choice_record_tests{
 use super::*;
 #[test]fn native_record_preserves_name_index_and_rejects_existing_or_empty(){
  let mut records=vec![("FIRST".to_owned(),2),("SECOND".to_owned(),2)];
  assert_eq!(source_perk_choice_at(&records,2),records.first());
  assert!(source_perk_choice_at(&records,3).is_none());
  assert!(source_new_perk_choice(&records,"PERK_DOUBLE_SWEEP",2).is_none());
  assert!(source_new_perk_choice(&records,"",3).is_none());
  let record=source_new_perk_choice(&records,"FIRST",3).unwrap();
  assert_eq!(record,("FIRST".into(),3));records.push(record);
  assert_eq!(source_perk_choice_at(&records,3),records.last());
  assert_eq!(source_new_perk_choice(&records,"OTHER",-1),Some(("OTHER".into(),-1)));
 }
 #[test]fn next_group_is_first_strictly_greater_and_removal_is_first_exact_match(){
  assert_eq!(source_next_perk_group(&[2,9,4,10],2,|x|*x),Some(&9));
  assert_eq!(source_next_perk_group(&[2,2,4],2,|x|*x),Some(&4));
  assert_eq!(source_next_perk_group(&[2,9,4],9,|x|*x),None);
  let mut names=vec!["A","B","A","a"];
  assert!(source_remove_first_perk(&mut names,"A",|x|*x));
  assert_eq!(names,["B","A","a"]);
  assert!(!source_remove_first_perk(&mut names,"X",|x|*x));
 }
 #[test]fn native_group_scans_preserve_early_stop_and_gaps(){
  let rows=[(2,"A"),(2,"B"),(5,"C"),(5,"D"),(9,"E"),(2,"F")];
  assert_eq!(source_perk_rows_at(&rows,2,|x|x.0),[&rows[0],&rows[1]]);
  assert_eq!(source_perk_rows_after(&rows,2,|x|x.0),[&rows[2],&rows[3]]);
  assert!(source_perk_rows_after(&rows,9,|x|x.0).is_empty());
  let unordered=[(5,"A"),(3,"B"),(4,"C")];
  assert_eq!(source_perk_rows_after(&unordered,2,|x|x.0),[&unordered[0],&unordered[1]]);
 }
 #[test]fn native_threshold_prefers_override_even_zero_and_preserves_signed_values(){
  assert_eq!(source_perk_threshold(Some(0),Some(9)),0);
  assert_eq!(source_perk_threshold(Some(-2),Some(9)),-2);
  assert_eq!(source_perk_threshold(None,Some(9)),9);
  assert_eq!(source_perk_threshold(None,None),0);
 }
 #[test]fn improve_gate_and_availability_match_native_fields(){
  assert!(source_can_start_perk_improve(true,false));
  assert!(!source_can_start_perk_improve(false,false));
  assert!(!source_can_start_perk_improve(true,true));
  assert!(!source_has_available_perk(&[(0,2),(1,1),(2,0)],1));
  assert!(source_has_available_perk(&[(0,2),(1,1),(2,0)],2));
  assert!(!source_has_available_perk(&[(1,2),(2,3)],99));
  assert!(!source_has_available_perk(&[],99));
 }
 #[test]fn native_group_states_follow_exact_name_and_second_group_order(){
  assert_eq!(source_perk_group_states("A",&["B","A","A"],&["A","C"]),
    [("B",1),("A",2),("A",2),("A",0),("C",0)]);
 }
}
/// Exact level-group rows from CharacterProgress.xml. These are choices,
/// not owned perks; no implicit grant, threshold or purchase is inferred.
pub fn source_player_perk_level_rows(level:i32)->impl Iterator<Item=&'static TrainingRule>{
 SOURCE_PLAYER_PERK_LEVELS.iter().filter(move |r|r.attr("Value").and_then(|v|v.parse::<i32>().ok())==Some(level))
}
pub fn source_player_level_declares_perk(level:i32,id:&str)->bool{
 source_player_perk_level_rows(level).any(|r|r.children.iter().any(|p|p.tag=="Perk"&&p.attr("Name")==Some(id)))
}
#[cfg(test)]
mod original_player_perk_tree_tests{
 use super::*;
 #[test]fn level_two_declares_double_sweep_without_granting_ownership(){
  assert!(source_player_level_declares_perk(2,"PERK_DOUBLE_SWEEP"));
  assert!(!source_player_level_declares_perk(1,"PERK_DOUBLE_SWEEP"));
  assert!(!source_player_level_declares_perk(2,"DoubleSweep"));
  assert!(!source_player_level_declares_perk(2,"UNKNOWN"));
  assert!(!source_move_perk_owned(&[],"DoubleSweep"));
  assert_eq!(source_player_perk_level_rows(2).flat_map(|r|r.children.iter())
   .filter(|p|p.tag=="Perk").filter_map(|p|p.attr("Name")).collect::<Vec<_>>(),["PERK_DOUBLE_SWEEP"]);
 }
}
/// The original player and AI selectors require further template and
/// condition evaluation. This is only the shared perk admission gate;
/// never synthesize an owned perk from a move name or a key match.
pub fn source_move_perk_owned(perks:&[String],name:&str)->bool{
 DISCIPLE_PERK_MOVES.iter().any(|(perk,m)|*m==name&&perks.iter().any(|p|p.as_str()==*perk))
}
/// Return the authored priority of an explicitly owned, matched source
/// move. Do not rank missing, duplicate or unrecognized definitions.
pub fn owned_source_move_priority(perks:&[String],name:&str)->Option<i32>{
 if !source_move_perk_owned(perks,name){return None}
 disciple_source_move(name)?.attr("Priority")?.parse().ok()
}
/// Filter and sort Keys candidates by the exact authored priorities.
/// Equal priorities remain in the output, in input order. The native
/// tie-break and other conditions have not been verified.
pub fn rank_owned_source_keys<'a>(perks:&[String],keys:&[&'a str])->Vec<(&'a str,i32)>{
 let mut out=Vec::new();
 for &name in keys{
  if out.iter().any(|(n,_)|*n==name){continue}
  if let Some(priority)=owned_source_move_priority(perks,name){out.push((name,priority));}
 }
 out.sort_by(|a,b|b.1.cmp(&a.1));
 out
}
#[cfg(test)]
mod original_owned_key_priority_tests{
 use super::*;
 #[test]fn no_owned_perks_means_no_advanced_candidates(){
  assert!(rank_owned_source_keys(&[],&["DoubleSweep","ElbowStrike"]).is_empty());
  let owned=vec!["PERK_DOUBLE_SWEEP".into()];
  assert_eq!(rank_owned_source_keys(&owned,&["ElbowStrike","DoubleSweep","DoubleSweep","unknown"]),[("DoubleSweep",130)]);
 }
 #[test]fn original_priority_order_preserves_equal_priority_candidates(){
  let owned=disciple_template().unwrap().perks;
  assert_eq!(rank_owned_source_keys(&owned,&["ElbowStrike","BackFlipKick","DoubleJumpKick","DoubleSweep","TwoFootJumpKick"]),
    [("BackFlipKick",130),("DoubleJumpKick",130),("DoubleSweep",130),("TwoFootJumpKick",130),("ElbowStrike",120)]);
 }
}

/// The direct source animation row. Tags are the exact pipe-separated
/// Template attribute, not a reconstruction of inherited membership.
#[derive(Debug)]
pub struct SourceLocalAnimationState{
 pub name:&'static str,pub clip:&'static str,pub tags:Vec<&'static str>,
 pub semi_uninterrupt:bool,pub uninterrupt:bool,
}
/// A negative XML membership result is only supported for a fully
/// resolved set of flat named declarations. Positive direct membership
/// does not depend on resolving unrelated template names.
/// Nontrivial template bodies and duplicate declarations are deliberately
/// left unknown until native template expansion is recovered.
fn flat_template_membership(name:&str,tags:&[&str],wanted:&str,rows:&[TrainingRule])->Option<bool>{
 if name==wanted||tags.contains(&wanted){return Some(true)}
 for tag in tags{
  let mut matches=rows.iter().filter(|r|r.attr("Name")==Some(*tag));
  let row=matches.next()?;
  if matches.next().is_some()||row.attributes.iter().any(|(key,_)|*key!="Name")||
     !row.children.is_empty()||!row.text.is_empty(){return None}
 }
 Some(false)
}
/// Source XML membership only, not a proof of native CurrentAnimation
/// semantics or the identity of a currently physical actor.
pub fn source_flat_animation_membership(state:&SourceLocalAnimationState,wanted:&str)->Option<bool>{
 flat_template_membership(state.name,&state.tags,wanted,SOURCE_ANIMATION_TEMPLATE_ROWS)
}
fn source_animation_row(name:&str,clip:&str)->Option<&'static TrainingRule>{
 let mut rows=SOURCE_ANIMATION_CONTEXT_ROWS.iter()
   .filter(|r|r.attr("Name")==Some(name)&&r.attr("Clip")==Some(clip));
 let row=rows.next()?;
 // Duplicate source rows can carry distinct predicates even if the
 // presentation clip is identical. Never silently pick the first.
 if rows.next().is_some(){None}else{Some(row)}
}
/// CurrentAnimation membership is independent of frame lock intervals.
/// Callers must first verify the live sampled Move and clip identity.
pub fn source_animation_identity_membership(name:&str,clip:&str,wanted:&str)->Option<bool>{
 let row=source_animation_row(name,clip)?;
 let tags:Vec<_>=row.attr("Template")?.split('|').filter(|v|!v.is_empty()).collect();
 flat_template_membership(row.attr("Name")?,&tags,wanted,SOURCE_ANIMATION_TEMPLATE_ROWS)
}
/// For a unique original row with neither local lock interval, the
/// two interval predicates are invariant over its entire clip. An idle
/// sampler without a Regular cursor can use this only after verifying
/// the actual sampled movement/clip identity. Do not apply to locked rows.
pub fn source_local_animation_without_locks(name:&str,clip:&str)->Option<SourceLocalAnimationState>{
 let row=source_animation_row(name,clip)?;
 if row.children.iter().any(|r|["SemiUninterrupt","Uninterrupt"].iter().any(|&key|
    r.attr("Name")==Some(key)||r.attr("Type")==Some(key))){return None}
 Some(SourceLocalAnimationState{name:row.attr("Name")?,clip:row.attr("Clip")?,
    tags:row.attr("Template")?.split('|').filter(|v|!v.is_empty()).collect(),
    semi_uninterrupt:false,uninterrupt:false})
}
/// Explicit named interval in the exact original row. Missing or
/// unsupported interval declarations remain unknown; do not infer
/// a negated predicate from a missing inherited interval.
pub fn source_explicit_animation_interval(name:&str,clip:&str,key:&str,index:i32,first:i32,last:i32)->Option<bool>{
 if key.is_empty()||first>last||index<first||index>last{return None}
 let row=source_animation_row(name,clip)?;
 let mut found=false;
 let mut active=false;
 for iv in row.children{
  if iv.attr("Name")!=Some(key)&&iv.attr("Type")!=Some(key){continue}
  if iv.tag!="Interval"||!iv.children.is_empty()||!iv.text.is_empty()||
     iv.attributes.iter().any(|(k,_)|!matches!(*k,"Name"|"Type"|"Start"|"End")){return None}
  let start=match iv.attr("Start"){Some(v)=>v.parse::<i32>().ok()?,None=>first};
  let end=match iv.attr("End"){Some(v)=>v.parse::<i32>().ok()?,None=>last};
  found=true;
  active|=start.max(first)<=index&&index<=end.min(last);
 }
 found.then_some(active)
}
pub fn source_local_animation_state(name:&str,clip:&str,index:i32,first:i32,last:i32)->Option<SourceLocalAnimationState>{
 if first>last||index<first||index>last{return None}
 let row=source_animation_row(name,clip)?;
 let active=|key:&str|->Option<bool>{
  let mut found=false;
  for interval in row.children{
   if interval.attr("Name")!=Some(key)&&interval.attr("Type")!=Some(key){continue}
   let start=match interval.attr("Start"){Some(v)=>v.parse::<i32>().ok()?,None=>first};
   let end=match interval.attr("End"){Some(v)=>v.parse::<i32>().ok()?,None=>last};
   // An empty clamped range is inactive, not an unknown animation.
   // In particular WallDash starts at frame 5 with SemiUninterrupt ending at 4.
   // Exact Active branch of original_event_dispatch::membership.
   // Keep the source descriptor audit independently compilable:
   // this reader does not consume the separate Ended event.
   found|=start.max(first)<=index&&index<=end.min(last);
  }
  Some(found)
 };
 Some(SourceLocalAnimationState{name:row.attr("Name")?,clip:row.attr("Clip")?,
    tags:row.attr("Template")?.split('|').filter(|v|!v.is_empty()).collect(),
    semi_uninterrupt:active("SemiUninterrupt")?,uninterrupt:active("Uninterrupt")?})
}
#[cfg(test)]
mod local_animation_context_tests{
 use super::*;
 #[test]fn flat_source_membership_preserves_positive_and_unknown_results(){
  let state=source_local_animation_state("Sweep","sweep",2,2,23).unwrap();
  assert_eq!(source_flat_animation_membership(&state,"Sweep"),Some(true));
  assert_eq!(source_flat_animation_membership(&state,"Down"),Some(true));
  assert_eq!(flat_template_membership("Other",&["__missing_template__"],"Fall",SOURCE_ANIMATION_TEMPLATE_ROWS),None);
  assert_eq!(flat_template_membership("Other",&["__missing_template__","Physical"],"Physical",SOURCE_ANIMATION_TEMPLATE_ROWS),Some(true));
  assert_eq!(flat_template_membership("Other",&[],"Physical",SOURCE_ANIMATION_TEMPLATE_ROWS),Some(false));
 }
 #[test]fn reaction_membership_does_not_require_regular_frame_cursor(){
  assert_eq!(source_animation_identity_membership("HighHitFall","high_hit_fall","Fall"),Some(true));
  assert_eq!(source_animation_identity_membership("HighHitFall","middle_hit","Fall"),None);
  assert_eq!(source_animation_identity_membership("Missing","high_hit_fall","Fall"),None);
 }
 #[test]fn source_fall_physical_template_declarations_are_preserved(){
  for name in ["Fall","Physical"]{
   assert!(SOURCE_ANIMATION_TEMPLATE_ROWS.iter().any(|r|r.attr("Name")==Some(name))||
    SOURCE_ANIMATION_CONTEXT_ROWS.iter().any(|r|r.attr("Name")==Some(name)||
     r.attr("Template").is_some_and(|t|t.split('|').any(|v|v==name))),
    "missing original state {name}");
  }
 }
 #[test]fn explicit_interval_probe_keeps_unknown_distinct_from_inactive(){
  assert_eq!(source_explicit_animation_interval("Sweep","sweep","SemiUninterrupt",2,2,18),Some(true));
  assert_eq!(source_explicit_animation_interval("Sweep","sweep","SemiUninterrupt",6,2,18),Some(false));
  assert_eq!(source_explicit_animation_interval("Sweep","sweep","__missing__",2,2,18),None);
  assert_eq!(source_explicit_animation_interval("Sweep","wrong","SemiUninterrupt",2,2,18),None);
  assert_eq!(source_explicit_animation_interval("Sweep","sweep","SemiUninterrupt",1,2,18),None);
 }
 #[test]fn source_context_requires_exact_name_clip_and_valid_frame(){
  let state=source_local_animation_state("DoubleSweep","double_sweep",2,2,80).unwrap();
  assert!(state.tags.contains(&"3key")&&state.tags.contains(&"Down"));
  assert!(!state.tags.contains(&"Up"));
  assert!(source_local_animation_state("DoubleSweep","double_jump_kick",2,2,80).is_none());
  assert!(source_local_animation_state("DoubleSweep","double_sweep",1,2,80).is_none());
  assert!(source_local_animation_state("DoubleSweep","double_sweep",81,2,80).is_none());
 }
 #[test]fn cursorless_local_state_never_opens_a_locked_or_unknown_row(){
  assert!(source_local_animation_without_locks("DoubleSweep","double_sweep").is_none());
  assert!(source_local_animation_without_locks("LowKick","low_kick").is_none());
  assert!(source_local_animation_without_locks("Sweep","sweep").is_none());
  assert!(source_local_animation_without_locks("UNKNOWN","unknown").is_none());
  let mut count=0;
  for row in SOURCE_ANIMATION_CONTEXT_ROWS{
   let (Some(name),Some(clip))=(row.attr("Name"),row.attr("Clip"))else{continue};
   if let Some(state)=source_local_animation_without_locks(name,clip){
    assert_eq!((state.name,state.clip),(name,clip));
    assert!(!state.semi_uninterrupt&&!state.uninterrupt);
    count+=1;
   }
  }
  assert!(count>0);
 }
 #[test]fn sweep_and_low_kick_keep_distinct_original_lock_windows(){
  for i in 2..=18{
   let sweep=source_local_animation_state("Sweep","sweep",i,2,18).unwrap();
   let low=source_local_animation_state("LowKick","low_kick",i,2,18).unwrap();
   assert_eq!((sweep.semi_uninterrupt,sweep.uninterrupt),(i<=5,i>=6));
   assert_eq!((low.semi_uninterrupt,low.uninterrupt),(false,i<=12));
  }
  let m=disciple_source_move("DoubleSweep").unwrap();
  let group=m.children.iter().find(|r|r.tag=="Transitions").unwrap();
  let t=group.children.iter().find(|r|r.tag=="Transition").unwrap();
  assert_eq!(t.attr("FrameShift"),Some("0"));
  let cond=t.children.iter().find(|r|r.tag=="Conditions").unwrap();
  assert!(cond.children.iter().any(|r|r.tag=="CurrentAnimation"&&r.attr("Name")==Some("Sweep")));
  assert!(cond.children.iter().any(|r|r.tag=="CurrentInterval"&&r.attr("Name")==Some("SemiUninterrupt")));
 }
 #[test]fn shared_clip_wall_rows_keep_separate_identity_and_source_lock_ranges(){
  for (name,clip,first,end,last) in [("WallJump_50","wall_jump_4",3,33,40),
      ("WallDashForward_50","double_step_forward",5,13,20)]{
   for index in first..=last{
    let s=source_local_animation_state(name,clip,index,first,last).unwrap();
    assert_eq!(s.semi_uninterrupt,index<=4);
    assert_eq!(s.uninterrupt,(5..=end).contains(&index));
   }
  }
  let dash=source_local_animation_state("WallDashForward_50","double_step_forward",5,5,20).unwrap();
  assert!(!dash.semi_uninterrupt);
  assert!(dash.uninterrupt);
  assert!(source_local_animation_state("WallJump_50","wall_jump_2",3,3,40).is_none());
 }
}
/// NLMJICGKDMM +0x18/+0x1c, constructor 0x31c8c04 and parser
/// 0x334b714. These are native entry arguments, not a cursor index.
#[derive(Clone,Copy,Debug,PartialEq,Eq)]
pub struct SourceTransitionEntry{pub relative:bool,pub frame:i32}
/// Native launch 0x347e334 has two distinct frame values: the raw
/// argument later passed to 0x33f1bc8 and the upper-limited controller
/// field at +0x48. Do not silently substitute one for the other.
#[derive(Clone,Copy,Debug,PartialEq,Eq)]
pub struct SourceResolvedTransitionFrame{pub raw:i32,pub stored:i32}
impl SourceTransitionEntry{
 pub const ORDINARY:Self=Self{relative:false,frame:-1};
 /// 0x347e5bc..0x347e5e4: relative uses the old controller's
 /// NKPDMCEOGLD() value, not elapsed render ticks or the target FirstFrame.
 /// ARM64 W-register ADD/SUB use signed 32-bit wrapping arithmetic.
 /// 0x347e660..0x347e69c limits only the stored field to end-1.
 /// The raw value is still forwarded at 0x347e71c.
 pub fn resolve_frame(self,old_reported:Option<i32>,target_first:i32,target_end:i32)->Option<SourceResolvedTransitionFrame>{
  let raw=if self.relative{self.frame.wrapping_add(old_reported?).wrapping_add(1)}
   else if self.frame<0{target_first}else{self.frame};
  Some(SourceResolvedTransitionFrame{raw,stored:raw.min(target_end.wrapping_sub(1))})
 }
 fn from_row(row:&TrainingRule)->Option<Self>{
  // Constructor defaults (false,0). FirstFrame writes the absolute
  // value first; FrameShift, if present, overrides both fields.
  let mut out=Self{relative:false,frame:0};
  if let Some(value)=row.attr("FirstFrame"){out.frame=value.parse().ok()?;}
  if let Some(value)=row.attr("FrameShift"){out=Self{relative:true,frame:value.parse().ok()?};}
  Some(out)
 }
}
/// GDLFKAADEPJ.PJDBJJAICDC, 0x34707f4: iterate in authored
/// list order, stop at the first successful condition evaluation,
/// otherwise pass (false,-1) to HPDIKFPFIEI.OAJNPABCJMN.
fn first_transition_entry(rows:impl IntoIterator<Item=(bool,SourceTransitionEntry)>)->SourceTransitionEntry{
 rows.into_iter().find_map(|(matched,entry)|matched.then_some(entry)).unwrap_or(SourceTransitionEntry::ORDINARY)
}
/// Read the known DoubleSweep condition vocabulary. Unsupported rows
/// remain unresolved rather than being treated as failed conditions.
pub fn double_sweep_transition_entry(state:&SourceLocalAnimationState)->Option<SourceTransitionEntry>{
 let move_row=disciple_source_move("DoubleSweep")?;
 let mut groups=move_row.children.iter().filter(|n|n.tag=="Transitions");
 let group=groups.next()?;
 if groups.next().is_some()||group.children.len()!=1{return None}
 let transition=group.children.first()?;
 if transition.tag!="Transition"||transition.children.len()!=1{return None}
 let entry=SourceTransitionEntry::from_row(transition)?;
 let conditions=transition.children.first()?;
 if conditions.tag!="Conditions"||conditions.children.len()!=2{return None}
 let current=&conditions.children[0];
 let interval=&conditions.children[1];
 if current.tag!="CurrentAnimation"||current.attr("Name")!=Some("Sweep")||
    interval.tag!="CurrentInterval"||interval.attr("Name")!=Some("SemiUninterrupt")||
    current.attr("Not").is_some()||interval.attr("Not").is_some(){return None}
 Some(first_transition_entry([(state.name=="Sweep"&&state.semi_uninterrupt,entry)]))
}
/// Compatibility gate: only the authored FrameShift branch or the
/// ordinary no-match entry is supported by the existing caller.
pub fn double_sweep_transition_shift(state:&SourceLocalAnimationState)->Option<Option<i32>>{
 let entry=double_sweep_transition_entry(state)?;
 if entry==SourceTransitionEntry::ORDINARY{Some(None)}
 else if entry.relative{Some(Some(entry.frame))}
 else{None}
}
#[cfg(test)]
mod double_sweep_transition_tests{
 use super::*;
 #[test]fn source_transition_matches_sweep_semi_interval_not_low_kick_or_other_frames(){
  for i in 2..=19{
   let sweep=source_local_animation_state("Sweep","sweep",i,2,19).unwrap();
   let low=source_local_animation_state("LowKick","low_kick",i,2,19).unwrap();
   assert_eq!(double_sweep_transition_shift(&sweep),Some((i<=5).then_some(0)));
   assert_eq!(double_sweep_transition_shift(&low),Some(None));
   assert_eq!(double_sweep_transition_entry(&sweep),Some(if i<=5{
    SourceTransitionEntry{relative:true,frame:0}
   }else{SourceTransitionEntry::ORDINARY}));
   assert_eq!(double_sweep_transition_entry(&low),Some(SourceTransitionEntry::ORDINARY));
  }
 }
 #[test]fn native_launch_resolves_absolute_relative_and_stored_limit_separately(){
  let resolve=|relative,frame,old,first,end|SourceTransitionEntry{relative,frame}.resolve_frame(old,first,end);
  let result=|raw,stored|Some(SourceResolvedTransitionFrame{raw,stored});
  assert_eq!(resolve(false,-1,None,2,20),result(2,2));
  assert_eq!(resolve(false,-8,None,2,20),result(2,2));
  assert_eq!(resolve(false,0,None,2,20),result(0,0));
  assert_eq!(resolve(false,25,None,2,20),result(25,19));
  assert_eq!(resolve(true,0,Some(5),2,20),result(6,6));
  assert_eq!(resolve(true,3,Some(5),2,8),result(9,7));
  assert_eq!(resolve(true,-8,Some(5),2,20),result(-2,-2));
  assert_eq!(resolve(true,0,None,2,20),None);
  assert_eq!(resolve(true,0,Some(i32::MAX),2,20),result(i32::MIN,i32::MIN));
 }
 #[test]fn sweep_early_transition_uses_next_native_frame_not_target_first(){
  for i in 2..=5{
   let state=source_local_animation_state("Sweep","sweep",i,2,19).unwrap();
   let entry=double_sweep_transition_entry(&state).unwrap();
   assert_eq!(entry.resolve_frame(Some(i),2,20),
     Some(SourceResolvedTransitionFrame{raw:i+1,stored:i+1}));
  }
  let state=source_local_animation_state("Sweep","sweep",6,2,19).unwrap();
  assert_eq!(double_sweep_transition_entry(&state).unwrap().resolve_frame(Some(6),2,20),
   Some(SourceResolvedTransitionFrame{raw:2,stored:2}));
 }
 #[test]fn native_dispatch_keeps_first_match_and_signed_argument(){
  let absolute=SourceTransitionEntry{relative:false,frame:7};
  let zero_shift=SourceTransitionEntry{relative:true,frame:0};
  let negative=SourceTransitionEntry{relative:true,frame:-3};
  assert_eq!(first_transition_entry([(false,absolute),(true,zero_shift),(true,negative)]),zero_shift);
  assert_eq!(first_transition_entry([(true,absolute),(true,zero_shift)]),absolute);
  assert_eq!(first_transition_entry([(false,absolute),(true,negative)]),negative);
  assert_eq!(first_transition_entry([(false,zero_shift)]),SourceTransitionEntry::ORDINARY);
  assert_eq!(first_transition_entry([]),SourceTransitionEntry::ORDINARY);
 }
}
/// Authored attack interval data; values are in original XML units.
/// No guessed conversion of impulse signs, damage or animation indices.
#[derive(Debug,PartialEq)]
pub struct DiscipleAttack{
 pub id:&'static str,pub first:u32,pub last:u32,pub damage:f32,
 pub impulse:[f32;3],pub hit:&'static str,pub edges:Vec<&'static str>,
}
pub fn disciple_source_move(name:&str)->Option<&'static TrainingRule>{
 let mut matches=DISCIPLE_SOURCE_MOVES.iter().filter(|n|n.attr("Name")==Some(name));
 let result=matches.next()?;
 if matches.next().is_some(){return None;}
 Some(result)
}
pub fn disciple_attacks(name:&str)->Option<Vec<DiscipleAttack>>{
 let m=disciple_source_move(name)?;
 let group=m.children.iter().find(|r|r.tag=="Intervals")?;
 group.children.iter().filter(|r|r.attr("Type")==Some("Attack")).map(|r|{
  let find=|tag:&str|r.children.iter().find(|n|n.tag==tag);
  let impulse=find("Impulse")?;
  let damage=find("Damage")?;
  let first=r.attr("Start")?.parse::<u32>().ok()?;
  let last=r.attr("End")?.parse::<u32>().ok()?;
  let value=damage.attr("Value")?.parse::<f32>().ok()?;
  let xyz=[impulse.attr("X")?.parse::<f32>().ok()?,impulse.attr("Y")?.parse::<f32>().ok()?,impulse.attr("Z")?.parse::<f32>().ok()?];
  let edges=find("AttackingParts")?.children.iter().filter(|n|n.tag=="Edge").map(|n|n.attr("Name")).collect::<Option<Vec<_>>>()?;
  if last<first||!value.is_finite()||xyz.iter().any(|v|!v.is_finite())||edges.is_empty(){return None;}
  Some(DiscipleAttack{id:r.attr("ID")?,first,last,damage:value,impulse:xyz,hit:find("Hit")?.attr("Name")?,edges})
 }).collect()
}
#[cfg(test)]
mod source_attack_tests{
 use super::*;
 #[test]fn all_five_moves_keep_seven_original_attack_intervals(){
  let mut total=0;
  for (name,file,count) in [("DoubleSweep","double_sweep.bytes",2),("DoubleJumpKick","double_jump_kick.bytes",2),("TwoFootJumpKick","two_foot_jump_kick.bytes",1),("ElbowStrike","elbow_strike.bytes",1),("BackFlipKick","back_flip_kick.bytes",1)]{
   let m=disciple_source_move(name).unwrap();
   assert_eq!(m.attr("FileName"),Some(file));assert_eq!(m.attr("MidFrames"),Some("2"));
   let attacks=disciple_attacks(name).unwrap();assert_eq!(attacks.len(),count);
   total+=attacks.len();
  }
  assert_eq!(total,7);
 }
 #[test]fn multi_hit_intervals_keep_distinct_ids_and_signed_impulses(){
  let a=disciple_attacks("DoubleJumpKick").unwrap();
  assert_eq!((a[0].id,a[0].first,a[0].last),("5",15,16));
  assert_eq!((a[1].id,a[1].first,a[1].last),("6",24,26));
  assert_eq!(a[1].impulse,[525.,-175.,0.]);
  assert_eq!(a[1].damage,0.12);assert_eq!(a[1].hit,"High");
  let a=disciple_attacks("DoubleSweep").unwrap();
  assert_eq!((a[0].id,a[1].id),("12","13"));
  assert_eq!((a[0].damage,a[1].damage),(0.08,0.06));
 }
}

/// Read the exact authored AI horizontal-distance rule. Reject unknown
/// selector layouts instead of manufacturing a range.
pub fn disciple_attack_range(name:&str)->Option<(f32,f32)>{
 let row=disciple_source_move(name)?;
 let rule=row.children.iter().find(|r|r.tag=="Tactics")?.children.iter().find(|r|r.tag=="Conditions")?;
 if rule.children.len()!=1{return None;}
 let d=rule.children.first()?;
 if d.tag!="Distance"||d.attr("Axis")!=Some("X"){return None;}
 let from=d.children.iter().find(|r|r.tag=="From")?;
 let to=d.children.iter().find(|r|r.tag=="To")?;
 if from.attr("Player")!=Some("Me")||from.attr("Object")!=Some("Pivot")||
  to.attr("Player")!=Some("Enemy")||to.attr("Object")!=Some("Nodes")||to.attr("Part")!=Some("NPivot"){return None;}
 let lo=d.attr("Min")?.parse::<f32>().ok()?;
 let hi=d.attr("Max")?.parse::<f32>().ok()?;
 (lo.is_finite()&&hi.is_finite()&&lo<=hi).then_some((lo,hi))
}
#[cfg(test)]
mod move_range_tests{
 use super::*;
 #[test]fn ranges_are_exact_authored_pivot_conditions(){
  for (n,lo,hi) in [("DoubleSweep",100.,500.),("DoubleJumpKick",0.,400.),("TwoFootJumpKick",100.,450.),("ElbowStrike",0.,300.),("BackFlipKick",50.,350.)]{
   assert_eq!(disciple_attack_range(n),Some((lo,hi)));
  }
  assert!(disciple_attack_range("Unknown").is_none());
 }
}
'''
def write(z,dest,src=None):
    data=extract(z)
    dest=Path(dest);dest.mkdir(parents=True,exist_ok=True)
    (dest/"original_training_descriptors.json").write_text(json.dumps(data,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    if src is not None:
        text=RUST+"\npub static TRAINING_FIGHTS:&[TrainingRule]=&["+ ",\n".join(rust_node(n) for n in data["fights"])+"];\n"
        text+="pub static TRAINING_WEAPON_REFERENCES:&[(&str,&str,&str)]=&["+ ",".join("("+",".join(rust_string(r[k]) for k in ("rule","attribute","id"))+")" for r in data["explicit_weapon_references"])+"];\n"
        text+="pub static DISCIPLE_TEMPLATES:&[TrainingRule]=&["+ ",\n".join(rust_node(n) for n in data["disciple_templates"])+"];\n"
        text+="pub static DISCIPLE_SOURCE_ITEMS:&[TrainingRule]=&["+ ",\n".join(rust_node(n) for n in data["disciple_source_items"])+"];\n"
        text+="pub static DISCIPLE_PERK_MOVES:&[(&str,&str)]=&["+ ",".join("("+rust_string(k)+","+rust_string(v)+")" for k,v in data["disciple_perk_moves"].items())+"];\n"
        text+="pub static SOURCE_PLAYER_PERK_LEVELS:&[TrainingRule]=&["+ ",\n".join(rust_node(n) for n in data["player_perk_levels"])+"];\n"
        text+="pub static DISCIPLE_SOURCE_MOVES:&[TrainingRule]=&["+ ",\n".join(rust_node(n["record"]) for n in data["disciple_move_definitions"])+"];\n"
        text+="pub static SOURCE_ANIMATION_CONTEXT_ROWS:&[TrainingRule]=&["+ ",\n".join(rust_node(n) for n in data["animation_context_rows"])+"];\n"
        text+="pub static SOURCE_ANIMATION_TEMPLATE_ROWS:&[TrainingRule]=&["+ ",\n".join(rust_node(n) for n in data["animation_template_rows"])+"];\n"
        Path(src).write_text(text,encoding="utf-8")
    return data
