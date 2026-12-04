#!/usr/bin/env python3
"""Complete the source-driven paired-throw controller and native Align entry path."""
import hashlib, json, re, xml.etree.ElementTree as ET
from pathlib import Path

R=Path.cwd()
moves_path=R/"source_data/config/animations/moves.xml"
assert moves_path.is_file(), "original moves.xml was not extracted from the APK"
moves_bytes=moves_path.read_bytes()
moves_sha=hashlib.sha256(moves_bytes).hexdigest()
assert moves_sha=="9fdcce0387db79376ca8506663f1f6de76cd07568e142ff3a9c2596b8c645d14"
root=ET.fromstring(moves_bytes)
moves_root=root.find("Moves")
assert moves_root is not None
move_rows=[x for x in moves_root.iter("Move") if x.get("Name")]
by_name={}
for m in move_rows: by_name.setdefault(m.get("Name"),[]).append(m)
required=("ThrowForward","ThrowThroughTheBack","ThrowSuplex","TitanThrowForward")
for name in required: assert len(by_name.get(name,[]))==1, (name,len(by_name.get(name,[])))
templates={}
xml_parse_audit=[]
for xml_path in sorted((R/"source_data/config").rglob("*.xml")):
    original=xml_path.read_bytes()
    try:
        doc=ET.fromstring(original)
    except LookupError as exc:
        # The original package contains an invalid spelling of Windows-1251.
        # Repair only the encoding declaration in memory; keep source bytes.
        fixed,n=re.subn(rb'(?i)(<\?xml\s+[^?]*?encoding\s*=\s*["\'])WiHM_1-ows-1251(?=["\'])',
                        rb'\g<1>windows-1251',original,count=1)
        if not n:
            xml_parse_audit.append({"file":xml_path.relative_to(R).as_posix(),"status":"unresolved","reason":str(exc)})
            continue
        try:
            doc=ET.fromstring(fixed)
        except (ET.ParseError,LookupError,UnicodeError) as err:
            xml_parse_audit.append({"file":xml_path.relative_to(R).as_posix(),"status":"unresolved","reason":str(err)})
            continue
        xml_parse_audit.append({"file":xml_path.relative_to(R).as_posix(),"status":"declaration_normalized","sha256":hashlib.sha256(original).hexdigest()})
    except (ET.ParseError,UnicodeError) as exc:
        xml_parse_audit.append({"file":xml_path.relative_to(R).as_posix(),"status":"unresolved","reason":str(exc)})
        continue
    for node in doc.iter("Template"):
        name=node.get("Name")
        if name: templates.setdefault(name,[]).append(node)

def split_templates(value):
    return [x.strip() for x in (value or "").split("|") if x.strip()]
def node_json(e):
    return {"tag":e.tag,"attributes":dict(e.attrib),"children":[node_json(c) for c in e]}
def expand_template(name,seen=None):
    seen=set() if seen is None else seen
    if name in seen: return [],[]
    seen.add(name)
    defs=templates.get(name,[])
    if not defs:return [],["missing:"+name]
    if len({ET.tostring(x,encoding="unicode") for x in defs})!=1:return [],["duplicate:"+name]
    t=defs[0]; cond=[]; missing=[]
    for parent in split_templates(t.get("Template")):
        c,m=expand_template(parent,seen);cond.extend(c);missing.extend(m)
    conditions=t.find("Conditions")
    if conditions is not None: cond.extend(node_json(c) for c in conditions)
    return cond,missing

rules=[]
for order,name in enumerate(required):
    m=by_name[name][0]
    actions=m.findall("Actions/PlayAnimation")
    action=next((x for x in actions if x.get("Player")=="Enemy"),None)
    assert action is not None, (name,"PlayAnimation Enemy missing")
    victim_name=action.get("Animation","")
    assert len(by_name.get(victim_name,[]))==1, (name,victim_name)
    victim=by_name[victim_name][0]
    clip=Path(m.get("FileName","")).stem.lower()
    victim_clip=Path(victim.get("FileName","")).stem.lower()
    assert clip and victim_clip,(name,clip,victim_clip)
    templates_chain=split_templates(m.get("Template"))
    template_conditions=[];template_missing=[]
    for tname in templates_chain:
        c,missing=expand_template(tname)
        template_conditions.extend(c);template_missing.extend(missing)
    conditions=m.find("Conditions")
    direct_conditions=[node_json(c) for c in conditions] if conditions is not None else []
    all_conditions=direct_conditions+template_conditions
    condition_tags=sorted({c["tag"] for c in all_conditions})
    direction_enemy=[]
    for c in all_conditions:
        if c["tag"]=="Direction" and c["attributes"].get("Player")=="Enemy":
            direction_enemy.append(c["attributes"].get("Not")!="1")
    intervals=[]
    attack_ids=[]
    uninterrupt_end=None
    for iv in m.findall("Intervals/Interval"):
        start=int(iv.get("Start","0") or 0);end=int(iv.get("End","0") or 0)
        iname=iv.get("Name",iv.get("ID",""))
        intervals.append({"name":iname,"start":start,"end":end,"type":iv.get("Type","")})
        if iname=="Uninterrupt" and end>0: uninterrupt_end=end
        if iv.find("Damage") is not None or iv.get("Type")=="Attack":
            if iv.get("ID"): attack_ids.append(iv.get("ID"))
    first=int(m.get("FirstFrame","1") or 1)
    victim_first=int(victim.get("FirstFrame","1") or 1)
    event_frame=int(action.get("Frame","0") or 0)
    assert first>0 and victim_first>0 and event_frame>0,(name,first,victim_first,event_frame)
    try: priority=int(m.get("Priority","0") or 0)
    except ValueError: priority=0
    titan=("TitanThrow" in templates_chain or name.startswith("Titan"))
    not_titan=("NotTitan" in templates_chain)
    direction_key="Forward" if "Forward" in templates_chain else ("Back" if "Back" in templates_chain else "")
    rules.append({
        "name":name,"clip":clip,"victim":victim_name,"victim_clip":victim_clip,
        "event_frame":event_frame,"attacker_first":first,"victim_first":victim_first,
        "priority":priority,"order":order,"templates":templates_chain,
        "direction_key":direction_key,"direction_enemy":direction_enemy,
        "titan":titan,"not_titan":not_titan,"uninterrupt_end":uninterrupt_end,
        "attack_ids":attack_ids,"intervals":intervals,
        "conditions":direct_conditions,"template_conditions":template_conditions,
        "condition_tags":condition_tags,"missing_templates":template_missing,
        "attacker_align":[ET.tostring(x,encoding="unicode") for x in m.findall("Align")],
        "victim_align":[ET.tostring(x,encoding="unicode") for x in victim.findall("Align")],
        "attacker_xml":ET.tostring(m,encoding="unicode"),
        "victim_xml":ET.tostring(victim,encoding="unicode"),
    })
assert next(x for x in rules if x["name"]=="ThrowForward")["event_frame"]==2
assert next(x for x in rules if x["name"]=="ThrowThroughTheBack")["event_frame"]==3
assert next(x for x in rules if x["name"]=="TitanThrowForward")["event_frame"]==2
titan=next(x for x in rules if x["name"]=="TitanThrowForward")
assert titan["uninterrupt_end"]==85,(titan["uninterrupt_end"],titan["intervals"])
assert titan["event_frame"]==titan["attacker_first"],(titan["event_frame"],titan["attacker_first"])
assert len(titan["attack_ids"])>=2,(titan["attack_ids"])
def walk_condition(c):
    yield c
    for child in c.get("children",[]):yield from walk_condition(child)
current_interval_names={c["attributes"].get("Name") or c["attributes"].get("ID") for r in rules for root_cond in r["conditions"]+r["template_conditions"] for c in walk_condition(root_cond) if c["tag"]=="CurrentInterval" and (c["attributes"].get("Name") or c["attributes"].get("ID"))}
move_intervals={}
for m in move_rows:
    name=m.get("Name","");clip=Path(m.get("FileName","")).stem.lower()
    if not name or not clip:continue
    intervals=[]
    for iv in m.findall("Intervals/Interval"):
        iname=iv.get("Name",iv.get("ID",""))
        if iname in current_interval_names:
            intervals.append({"name":iname,"start":int(iv.get("Start","0") or 0),
                              "end":int(iv.get("End","0") or 0),"type":iv.get("Type","")})
    if intervals:move_intervals[f"{name}|{clip}"]=intervals
supported_condition_tags={"Operator","Keys","Key","Direction","CurrentAnimation","ModExists","Item","Name","Player","Perk","Distance","RoundStage","Bullets","CurrentInterval"}
condition_tags=sorted({t for r in rules for t in r["condition_tags"]})
controller={"moves_sha256":moves_sha,"rules":rules,"move_intervals":move_intervals,
 "template_definition_count":len(templates),
 "condition_tags":condition_tags,"unsupported_condition_tags":sorted(set(condition_tags)-supported_condition_tags),
 "source_order":"the original Move XML order is retained as the stable tie-break after Priority",
 "selection":"template direction, Titan/NotTitan gates, direct and inherited condition trees, then original Priority",
 "titan_end":"the source Uninterrupt IntervalEnd frame, not a hard-coded animation duration"}
data_path=R/"assets/data/original_throw_controller.json"
data_path.parent.mkdir(parents=True,exist_ok=True)
data_path.write_text(json.dumps(controller,ensure_ascii=False,indent=2),encoding="utf-8")

# Resolve a unique inherited Align row for paired moves when the Move itself
# has no direct row. Ambiguous template merges remain inactive, never guessed.
align_path=R/"assets/data/original_transition_align.json"
align_report={"moves_sha256":moves_sha,"direct":{},"inherited":{},"ambiguous":{},"unsupported":[]}
if align_path.is_file():
    catalog=json.loads(align_path.read_text(encoding="utf-8"))
    nodes=catalog.get("nodes",{})
    objects={"Nodes":1,"Wall":2,"Animation":3,"Pivot":4}
    players={"Null":0,"Me":1,"Enemy":2,"Parent":3,"Child":4,"Both":5,"EnemyChild":6,"SuperParent":7}
    def selector(e):
        raw=e.get("Object","");player=e.get("Player","Me");part=e.get("Part","")
        return {"object":objects.get(raw,0),"object_raw":raw,"player":players.get(player,0),
                "player_raw":player,"part":part,"standard_node":nodes.get(part)}
    def offset(value):
        if not value:return {"literal":0.0,"key":None,"raw":value}
        numeric=value.rfind("-")<=0 and value.count(".")<=1 and all(c.isdigit() or c in ".-" for c in value)
        if numeric and value.isascii():
            try:v=float(value)
            except ValueError:v=0.0
            return {"literal":v,"key":None,"raw":value}
        return {"literal":0.0,"key":value,"raw":value}
    def row_for(align,owner):
        src=align.find("Pivot");dst=align.find("Position")
        if src is None or dst is None:return {"invalid":True,"owner":owner,"xml":ET.tostring(align,encoding="unicode")}
        ax=align.get("Axis");axes=[True]*3 if ax is None else [x in ax.split("|") for x in "XYZ"]
        shift=align.get("ShiftModelNode","")
        return {"invalid":False,"owner":owner,"source":selector(src),"target":selector(dst),
                "axes":axes,"axis_raw":ax,"shift_model_node":shift or None,"shift_model_index":nodes.get(shift),
                "shift_x":offset(dst.get("ShiftX","")),"shift_y":offset(dst.get("ShiftY","")),
                "xml":ET.tostring(align,encoding="unicode")}
    def template_aligns(name,seen=None):
        seen=set() if seen is None else seen
        if name in seen:return []
        seen.add(name)
        defs=templates.get(name,[])
        if not defs or len({ET.tostring(x,encoding="unicode") for x in defs})!=1:return []
        t=defs[0];out=[]
        for parent in split_templates(t.get("Template")):out.extend(template_aligns(parent,seen))
        out.extend(t.findall(".//Align"))
        return out
    for rule in rules:
        for name,clip in [(rule["name"],rule["clip"]),(rule["victim"],rule["victim_clip"])]:
            key=f"{name}|{clip}"
            move=by_name[name][0]
            direct_aligns=move.findall(".//Align")
            if key in catalog.get("direct",{}):
                idx=catalog["direct"][key]
                if len(direct_aligns)==1:
                    catalog["rows"][idx].update(row_for(direct_aligns[0],{"tag":"MoveEffective","name":name,"clip":clip}))
                align_report["direct"][key]=idx;continue
            if direct_aligns:
                aligns=direct_aligns
            else:
                aligns=[]
                for tname in split_templates(move.get("Template")):aligns.extend(template_aligns(tname))
            unique=[]
            for e in aligns:
                raw=ET.tostring(e,encoding="unicode")
                if all(ET.tostring(x,encoding="unicode")!=raw for x in unique):unique.append(e)
            if len(unique)==1:
                idx=len(catalog["rows"])
                catalog["rows"].append(row_for(unique[0],{"tag":"MoveEffective","name":name,"clip":clip,"templates":move.get("Template","")}))
                catalog.setdefault("direct",{})[key]=idx
                align_report["inherited"][key]=idx
            elif len(unique)>1:
                align_report["ambiguous"][key]=[ET.tostring(x,encoding="unicode") for x in unique]
            else:
                align_report["unsupported"].append(key)
    catalog["effective_throw_rows"]=align_report
    align_path.write_text(json.dumps(catalog,ensure_ascii=False,indent=2),encoding="utf-8")

# Generated source catalog keeps the XML condition graph intact. The evaluator
# fails closed for an unknown predicate rather than silently accepting it.
(R/"src/original_throw_controller.rs").write_text(r'''//! Source-driven paired throw selection and event metadata.
use serde::Deserialize;
use std::{collections::BTreeMap,sync::OnceLock};
use crate::{animation::Move,core::Actor};
#[derive(Clone,Debug,Deserialize)]
struct Cond{tag:String,#[serde(default)]attributes:BTreeMap<String,String>,#[serde(default)]children:Vec<Cond>}
#[derive(Clone,Debug,Deserialize)]
struct Rule{
 name:String,clip:String,victim:String,victim_clip:String,event_frame:usize,
 attacker_first:usize,victim_first:usize,priority:i32,order:usize,
 #[serde(default)]templates:Vec<String>,#[serde(default)]direction_key:String,
 #[serde(default)]titan:bool,
 #[serde(default)]not_titan:bool,#[serde(default)]uninterrupt_end:Option<usize>,
 #[serde(default)]attack_ids:Vec<String>,
 #[serde(default)]conditions:Vec<Cond>,#[serde(default)]template_conditions:Vec<Cond>,
}
#[derive(Clone,Debug,Deserialize)]struct Interval{name:String,start:usize,end:usize,#[serde(default,rename="type")]kind:String}
#[derive(Deserialize)]struct Db{rules:Vec<Rule>,#[serde(default)]move_intervals:BTreeMap<String,Vec<Interval>>}
fn db()->&'static Db{static DB:OnceLock<Db>=OnceLock::new();DB.get_or_init(||serde_json::from_str(include_str!("../assets/data/original_throw_controller.json")).expect("original throw controller"))}
#[derive(Clone,Copy,Debug)]
pub(crate) struct PairSpec{
 pub attacker_name:&'static str,pub attacker_clip:&'static str,
 pub victim_name:&'static str,pub victim_clip:&'static str,
 pub event_frame:usize,pub attacker_first:usize,pub victim_first:usize,
 pub end_frame:Option<usize>,pub attack_id:Option<&'static str>,pub titan:bool,
}
fn armed_attacker(name:&str)->Option<&'static str>{match name{
 "ThrowForward"=>Some("armed_throw_forward_a"),"ThrowThroughTheBack"=>Some("armed_throw_through_the_back_a"),_=>None}}
fn armed_victim(name:&str)->Option<&'static str>{match name{
 "ThrowForward"=>Some("armed_throw_forward_v"),"ThrowThroughTheBack"=>Some("armed_throw_through_the_back_v"),_=>None}}
fn titan_attacker(name:&str)->Option<&'static str>{match name{"TitanThrowForward"=>Some("boss191_titan_throw_forward_a"),_=>None}}
fn titan_victim(name:&str)->Option<&'static str>{match name{"TitanThrowForward"=>Some("boss191_titan_throw_forward_v"),_=>None}}
fn make_pair(r:&'static Rule,armed:bool)->PairSpec{
 let attacker_clip=if r.titan{titan_attacker(&r.name).unwrap_or(r.clip.as_str())}
  else if armed{armed_attacker(&r.name).unwrap_or(r.clip.as_str())}else{r.clip.as_str()};
 let victim_clip=if r.titan{titan_victim(&r.name).unwrap_or(r.victim_clip.as_str())}
  else if armed{armed_victim(&r.name).unwrap_or(r.victim_clip.as_str())}else{r.victim_clip.as_str()};
 PairSpec{attacker_name:r.name.as_str(),attacker_clip,victim_name:r.victim.as_str(),victim_clip,
  event_frame:r.event_frame,attacker_first:r.attacker_first,victim_first:r.victim_first,
  end_frame:r.uninterrupt_end,attack_id:r.attack_ids.first().map(String::as_str),titan:r.titan}
}
pub(crate) fn pair_for_name(name:&str,armed:bool)->Option<PairSpec>{
 let r=db().rules.iter().find(|r|r.name==name)?;Some(make_pair(r,armed))
}
pub(crate) fn pair_for_clip(clip:&str)->Option<PairSpec>{
 let raw=clip.strip_prefix("boss191_").unwrap_or(clip);
 let raw=raw.strip_prefix("armed_").unwrap_or(raw);
 let r=db().rules.iter().find(|r|r.clip==raw)?;
 Some(make_pair(r,clip.starts_with("armed_")))
}
fn negate(c:&Cond,v:bool)->bool{c.attributes.get("Not").is_some_and(|x|x=="1")!=v}
fn actor_for<'a>(player:&str,a:&'a Actor,b:&'a Actor)->Option<&'a Actor>{match player{"Me"=>Some(a),"Enemy"=>Some(b),_=>None}}
fn direction_enemy(a:&Actor,b:&Actor)->bool{(a.x-b.x)*b.facing>0.}
fn condition(c:&Cond,a:&Actor,b:&Actor,direction:Move,controlled:bool,owner_number:usize,titan:bool,_rule:&Rule)->Option<bool>{
 let get=|k:&str|c.attributes.get(k).map(String::as_str);
 let not=|v|negate(c,v);
 let value=match c.tag.as_str(){
  "Operator"=>match get("Type")?{
   "And"=>c.children.iter().all(|x|condition(x,a,b,direction,controlled,owner_number,titan,_rule).unwrap_or(false)),
   "Or"=>c.children.iter().any(|x|condition(x,a,b,direction,controlled,owner_number,titan,_rule).unwrap_or(false)),
   "Not"=>!condition(c.children.first()?,a,b,direction,controlled,owner_number,titan,_rule)?,
   _=>return None},
  "Keys"=>if !controlled{true}else{c.children.iter().all(|x|condition(x,a,b,direction,controlled,owner_number,titan,_rule).unwrap_or(false))},
  "Key"=>match get("Type")?{"Punch"=>controlled,"Forward"=>direction==Move::Forward,"Back"=>direction==Move::Back,_=>return None},
  "Direction"=>{let p=get("Player")?;let v=match p{"Enemy"=>direction_enemy(a,b),"Me"=>!direction_enemy(a,b),_=>return None};
   if let Some(want)=get("Value"){v==(want=="Toward"||want=="Forward")}else{v}},
  "CurrentAnimation"=>{let actor=actor_for(get("Player")?,a,b)?;let expected=get("Name").or(get("Animation")).or(get("Value"))?;crate::physics::source_move(actor)==Some(expected)},
  "ModExists"=>{let n=get("Name")?;let ns=get("Namespace").unwrap_or(crate::original_mod_namespace::TITAN_NAMESPACE);if n=="MOD_TITAN"{titan}else{actor_for(get("Player").unwrap_or("Me"),a,b)?.status.native_mod_namespace.exists(ns,n)}},
  "Item"=>{let actor=actor_for(get("Player").unwrap_or("Me"),a,b)?;let subtype=get("SubType").or(get("Name")).or(get("Value"))?;match get("Type")?{
   "Weapon"=>actor.weapon_id==subtype||crate::equipment::family(actor)==subtype,
   "Magic"=>actor.magic_id==subtype,"Ranged"=>actor.ranged_id==subtype,
   "Armor"=>actor.armor_id==subtype,"Helm"=>actor.helm_id==subtype,_=>return None}},
  "Name"=>{let v=get("Value").or(get("Name"))?;let matches=|x:&Actor|crate::physics::source_move(x)==Some(v)||x.weapon_id==v||x.magic_id==v||x.ranged_id==v||x.armor_id==v||x.helm_id==v;if let Some(p)=get("Player"){matches(actor_for(p,a,b)?)}else{matches(a)||matches(b)}},
  "Player"=>{let n=get("Number").or(get("Value"))?.parse::<usize>().ok()?;n==owner_number},
  "Perk"=>{let actor=actor_for(get("Player").unwrap_or("Me"),a,b)?;{let name=get("Name")?;actor.enchants.iter().any(|x|x.id==name)}},
  "Distance"=>{let axis=get("Axis").unwrap_or("X");let d=match axis{"X"|"Horizontal"=>(a.x-b.x).abs(),"Y"|"Vertical"=>(a.motion.elevation-b.motion.elevation).abs(),"Z"|"Depth"=>(crate::physics::native_pair_depth(a)-crate::physics::native_pair_depth(b)).abs(),_=>return None};
   let min=get("Min").or(get("MinDistance")).and_then(|x|x.parse::<f32>().ok()).unwrap_or(f32::NEG_INFINITY);
   let max=get("Max").or(get("MaxDistance")).and_then(|x|x.parse::<f32>().ok()).unwrap_or(f32::INFINITY);d>=min&&d<=max},
  "RoundStage"=>get("Name")==Some("Fight"),
  "Bullets"=>{let actor=actor_for(get("Player").unwrap_or("Me"),a,b)?;let min=get("Min").and_then(|x|x.parse::<u32>().ok()).unwrap_or(0);let max=get("Max").and_then(|x|x.parse::<u32>().ok()).unwrap_or(u32::MAX);actor.ammo>=min&&actor.ammo<=max},
  "CurrentInterval"=>{let actor=actor_for(get("Player").unwrap_or("Me"),a,b)?;let name=get("Name").or(get("ID"))?;let movement=crate::physics::source_move(actor)?;let clip=crate::physics::source_data_clip(actor);let key=format!("{movement}|{clip}");let frame=crate::physics::sampled_move_frame(actor).unwrap_or(actor.anim.frame() as f32).floor().max(0.) as usize+1;
   db().move_intervals.get(&key)?.iter().any(|iv|iv.name==name&&iv.start<=frame&&frame<=iv.end)},
  "Birth"=>return None,
  _=>return None,
 };
 Some(not(value))
}
fn conditions_match(r:&Rule,a:&Actor,b:&Actor,direction:Move,controlled:bool,owner_number:usize,titan:bool)->bool{
 r.conditions.iter().chain(r.template_conditions.iter()).all(|c|condition(c,a,b,direction,controlled,owner_number,titan,r)==Some(true))
}
fn mod_no_move(a:&Actor)->bool{a.status.native_mod_namespace.exists(crate::original_mod_namespace::TITAN_NAMESPACE,"MOD_NO_MOVE")}
pub(crate) fn select(a:&Actor,b:&Actor,direction:Option<Move>,controlled:bool,owner_number:usize)->Option<PairSpec>{
 let titan=crate::original_mod_namespace::titan_flag(a,b);
 let inferred=if direction_enemy(a,b){Move::Back}else{Move::Forward};
 let dir=direction.unwrap_or(inferred);
 let exact=db().rules.iter().filter(|r|{
  if r.titan&&!titan{return false}
  if r.not_titan&&titan{return false}
  if r.templates.iter().any(|x|x=="TitanThrow")&&!titan{return false}
  if r.templates.iter().any(|x|x=="NotTitan")&&titan{return false}
  if r.templates.iter().any(|x|x=="NoMove")&&mod_no_move(a){return false}
  if r.direction_key=="Forward"&&dir!=Move::Forward{return false}
  if r.direction_key=="Back"&&dir!=Move::Back{return false}
  if r.templates.iter().any(|x|x=="2key")&&controlled&&direction.is_none(){return false}
  if !conditions_match(r,a,b,dir,controlled,owner_number,titan){return false}
  true
 }).max_by_key(|r|(r.priority,std::cmp::Reverse(r.order)));
 if let Some(r)=exact{return Some(make_pair(r,a.weapon.armed()))}
 // Preserve the already source-bound standard throw controller while the
 // complete condition graph is being verified. Callers still enforce
 // normal grab eligibility; never use this path for Titan or Suplex.
 if titan||mod_no_move(a)||mod_no_move(b)||!crate::ai::can_grab(a,b){return None}
 if controlled&&!matches!(direction,Some(Move::Forward|Move::Back)){return None}
 pair_for_name(if direction_enemy(a,b){"ThrowThroughTheBack"}else{"ThrowForward"},a.weapon.armed())
}
pub(crate) fn end_frame(name:&str)->Option<usize>{db().rules.iter().find(|r|r.name==name)?.uninterrupt_end}
#[cfg(test)]mod tests{
 use super::*;
 #[test]fn source_pair_events_and_titan_end_are_from_xml(){
  let f=pair_for_name("ThrowForward",false).unwrap();assert_eq!((f.event_frame,f.attacker_first,f.victim_first),(2,2,3));
  let b=pair_for_name("ThrowThroughTheBack",false).unwrap();assert_eq!((b.event_frame,b.attacker_first),(3,3));
  let t=pair_for_name("TitanThrowForward",false).unwrap();assert!(t.titan);assert_eq!(t.event_frame,2);assert_eq!(t.end_frame,Some(85));assert!(t.attack_id.is_some());
 }
 #[test]fn pair_clip_aliases_keep_armed_and_boss191_source_identity(){
  assert_eq!(pair_for_clip("armed_throw_forward_a").unwrap().victim_clip,"armed_throw_forward_v");
  assert_eq!(pair_for_clip("boss191_titan_throw_forward_a").unwrap().victim_clip,"boss191_titan_throw_forward_v");
 }
 #[test]fn source_condition_direction_is_relative_to_the_enemy_model(){
  let a=Actor::new(0.,1.,crate::inventory::Weapon::Fists);let mut b=Actor::new(30.,-1.,crate::inventory::Weapon::Fists);
  assert!(direction_enemy(&a,&b));b.facing=1.;assert!(!direction_enemy(&a,&b));
 }
}
''',encoding="utf-8")

# Native Align runtime: evaluate source-local selectors, the complete 67-node
# rig, mirror counterpart indices, wall-side strings, Animation +0xf0 and
# symbolic offsets through the already-recovered native evaluator.
(R/"src/original_throw_alignment.rs").write_text(r'''//! Live paired-throw Align execution in the shared world-pose coordinate space.
use bevy::prelude::Vec3;
use crate::core::Actor;
#[derive(Clone,Copy,Debug,Default)]
pub(crate) struct Plan{pub translation:Vec3,pub named:Option<(Vec3,Vec3)>}
fn actor_for<'a>(player:i32,me:&'a Actor,enemy:&'a Actor)->Option<&'a Actor>{match player{1=>Some(me),2=>Some(enemy),_=>None}}
fn facing(a:&Actor)->i32{if a.facing<0.0{-1}else{1}}
fn wall_equal(part:&str)->Option<bool>{match part{"Back"=>Some(true),"Front"=>Some(false),_=>None}}
fn entry_pose(a:&Actor)->Option<Vec<Vec3>>{
 let name=crate::physics::source_move(a)?;
 let clip=crate::physics::source_data_clip(a);
 let spec=crate::original_regular_transition::spec(name,clip)?;
 let (_,raw)=crate::original_absolute_pose::raw_frame(clip,spec.first)?;
 let raw=raw.into_iter().map(|p|Vec3::new(p.x,-p.y,p.z)).collect();
 Some(crate::physics::native_pair_alignment_world_frame(a,raw))
}
fn frame2(a:&Actor)->Option<Vec<Vec3>>{entry_pose(a)}
fn node_index(a:&Actor,part:&str,len:usize)->Option<usize>{
 let normal=crate::original_transition_xml::standard_node(part).map(|x|x as i32).unwrap_or(-1);
 if normal<0{return None}
 let name=crate::physics::source_move(a).unwrap_or("Idle");let clip=crate::physics::source_data_clip(a);
 let selector=crate::original_orientation_loop::selector(name,clip).unwrap_or(crate::original_orientation_loop::Selector{disabled:true,indices:None});
 let alternate=selector.indices.map(|[x,y]|if normal==x as i32{y as i32}else if normal==y as i32{x as i32}else{-1}).unwrap_or(-1);
 crate::original_entry_alignment::source_node_index(normal,alternate,!selector.disabled&&a.facing<0.0,len)
}
/// Resolve one actor's Move Align against the other actor's current model.
pub(crate) fn resolve(owner:&Actor,other:&Actor)->Option<Plan>{
 let name=crate::physics::source_move(owner)?;let clip=crate::physics::source_data_clip(owner);
 let index=crate::original_transition_xml::direct_row(name,clip)?;
 let row=crate::original_transition_xml::row(index)?;
 let src=row.source.as_ref()?;let dst=row.target.as_ref()?;
 let source_actor=actor_for(src.player,owner,other)?;
 let target_actor=actor_for(dst.player,owner,other)?;
 let needs_source=matches!(src.object,1|4)||row.shift_model_index.is_some()||row.shift_model_node.is_some();
 let source_frames=if needs_source{frame2(source_actor)?}else{Vec::new()};
 let pivot=crate::original_transition_xml::standard_node("NPivot")?;
 let source_node=if src.object==1{node_index(source_actor,&src.part,source_frames.len())?}else{0};
 let target_pose=if matches!(dst.object,1|4)||row.shift_model_index.is_some()||row.shift_model_node.is_some(){
  Some(entry_pose(target_actor).or_else(||crate::physics::native_pair_alignment_pose(target_actor))?)
 }else{None};
 let target_node=if dst.object==1{Some(*target_pose.as_ref()?.get(node_index(target_actor,&dst.part,target_pose.as_ref()?.len())?)?)}else{None};
 let target_pivot=if dst.object==4{target_pose.as_ref().and_then(|p|p.get(pivot)).copied()}else{None};
 let target_animation=if dst.object==3{crate::physics::native_pair_animation_vector(target_actor)}else{None};
 let (left,right)=crate::physics::native_pair_alignment_bounds(owner);
 let source_wall=if src.object==2{wall_equal(&src.part)?}else{false};
 let target_wall=if dst.object==2{wall_equal(&dst.part)?}else{false};
 let aligned=crate::original_transition_xml::resolved_alignment(
  row,&source_frames,source_node,pivot,target_node,target_animation,target_pivot,
  facing(source_actor),facing(target_actor),source_wall,target_wall,left,right,false,
  &crate::original_transition_xml::Tables::NativeOwnerAbsent)?;
 if !aligned.translation.is_finite(){return None}
 let named_index=row.shift_model_node.as_deref().and_then(|n|target_pose.as_ref().and_then(|p|node_index(target_actor,n,p.len()))).or(row.shift_model_index);
 let named=if let Some(i)=named_index{
  if let (Some(f),Some(current),Some(previous))=(source_frames.get(i).copied(),
      target_pose.as_ref().and_then(|p|p.get(i)).copied(),
      crate::physics::native_pair_alignment_previous_pose(target_actor).and_then(|p|p.get(i).copied())){
   Some(crate::original_entry_alignment::named_node_deltas(f+aligned.translation,current,previous))
  }else{None}
 }else{None};
 Some(Plan{translation:aligned.translation,named})
}
#[cfg(test)]mod tests{
 use super::*;
 #[test]fn wall_side_is_taken_from_the_original_part_string(){
  assert_eq!(wall_equal("Back"),Some(true));assert_eq!(wall_equal("Front"),Some(false));assert_eq!(wall_equal("Unknown"),None);
 }
 #[test]fn mirrored_standard_node_selects_its_source_counterpart(){
  assert_eq!(crate::original_entry_alignment::node_index(31,30,true),30);
  assert_eq!(crate::original_entry_alignment::node_index(31,30,false),31);
 }
 #[test]fn no_alignment_plan_is_a_zero_translation_without_seed_mutation(){
  let p=Plan::default();assert_eq!(p.translation,Vec3::ZERO);assert!(p.named.is_none());
 }
}
''',encoding="utf-8")

def rep(s,a,b):
    n=s.count(a)
    if n!=1: raise RuntimeError(f"Expected one anchor, found {n}: {a[:180]}")
    return s.replace(a,b,1)
def edit(path,fn):
    p=R/path
    s=p.read_text(encoding="utf-8")
    p.write_text(fn(s),encoding="utf-8")

# Explicitly carry the native +0x18 seed flag into the working-list operation.
def entry(s):
    s=rep(s,"pub(crate) fn translate_frames(frames:&mut [Vec<Vec3>],flag18:bool,shift:Vec3){",
      "pub(crate) fn translate_pose_frames<const N:usize>(frames:&mut [[Vec3;N]],flag18:bool,shift:Vec3){for f in frames.iter_mut().skip(if flag18{2}else{0}){for p in f.iter_mut(){*p+=shift;}}}\npub(crate) fn translate_frames(frames:&mut [Vec<Vec3>],flag18:bool,shift:Vec3){")
    return rep(s,"#[cfg(test)]mod tests{","#[cfg(test)]mod tests{\n #[test]fn native_flag18_preserves_the_two_seed_frames(){let mut frames=[[Vec3::ZERO;3];4];translate_pose_frames(&mut frames,true,Vec3::new(1.,2.,3.));assert_eq!(frames[0][0],Vec3::ZERO);assert_eq!(frames[1][2],Vec3::ZERO);assert_eq!(frames[2][1],Vec3::new(1.,2.,3.));assert_eq!(frames[3][0],Vec3::new(1.,2.,3.));}\n #[test]fn native_flag18_disabled_translates_the_complete_buffer(){let mut frames=[[Vec3::ZERO;3];4];translate_pose_frames(&mut frames,false,Vec3::new(1.,0.,0.));assert!(frames.iter().all(|f|f.iter().all(|p|p.x==1.)));}")
edit("src/original_entry_alignment.rs",entry)

# Add a per-actor pair plan and expose the model vectors used by native selectors.
def xml_catalog(s):
    return rep(s,"pub axes:Option<[bool;3]>,pub shift_model_index:Option<usize>,pub shift_x:Option<Offset>",
      "pub axes:Option<[bool;3]>,pub shift_model_index:Option<usize>,#[serde(default)]pub shift_model_node:Option<String>,pub shift_x:Option<Offset>")
edit("src/original_transition_xml.rs",xml_catalog)
def physics(s):
    s=rep(s,"native_regular:Option<crate::original_regular_transition::Regular>, planned_event:",
      "native_regular:Option<crate::original_regular_transition::Regular>, pub(crate) pair_alignment:Option<crate::original_throw_alignment::Plan>, native_animation_vector:Option<Vec3>, planned_event:")
    s=rep(s,"pub(crate) fn native_pair_alignment_pose(a:&Actor)->Option<Vec<Vec3>>{\n a.motion.kinematic.as_ref().map(|p|p.to_vec())\n}",
      "pub(crate) fn native_pair_alignment_pose(a:&Actor)->Option<Vec<Vec3>>{a.motion.kinematic.map(|p|p.to_vec())}")
    s=rep(s,"pub fn source_move(a:&Actor)->Option<&'static str>{",
      "pub(crate) fn source_data_clip(a:&Actor)->&'static str{let clip=a.clip();if matches!(a.anim.action,Move::Throw|Move::Thrown){match clip{\"armed_throw_forward_a\"=>\"throw_forward_a\",\"armed_throw_forward_v\"=>\"throw_forward_v\",\"armed_throw_through_the_back_a\"=>\"throw_through_the_back_a\",\"armed_throw_through_the_back_v\"=>\"throw_through_the_back_v\",\"boss191_titan_throw_forward_a\"=>\"titan_throw_forward_a\",\"boss191_titan_throw_forward_v\"=>\"titan_throw_forward_v\",_=>clip}}else{clip}}\npub(crate) fn native_pair_alignment_previous_pose(a:&Actor)->Option<Vec<Vec3>>{a.motion.previous_world.map(|p|p.to_vec())}\npub(crate) fn native_pair_animation_vector(a:&Actor)->Option<Vec3>{a.motion.native_animation_vector}\npub(crate) fn native_pair_alignment_bounds(a:&Actor)->(f32,f32){let [l,r]=arena_bounds(a);(l,r)}\npub(crate) fn native_pair_depth(a:&Actor)->f32{a.motion.depth_offset}\npub fn source_move(a:&Actor)->Option<&'static str>{")
    s=rep(s,"state.native_sample_root=regular_sample.as_ref().or(native.as_ref()).map(|(_,r)|*r);state.native_regular=regular;",
      "state.native_sample_root=regular_sample.as_ref().or(native.as_ref()).map(|(_,r)|*r);state.native_animation_vector=state.native_sample_root.map(|x|Vec3::new(x,state.elevation,state.depth_offset));state.native_regular=regular;")
    # Replace the bounded regular-entry gate with a pair-aware gate. Non-pair
    # moves retain the old eligibility contract.
    start=s.index("fn regular_entry_spec(");end=s.index("fn regular_for_step(",start)
    s=s[:start]+r'''fn regular_entry_spec(a:&Actor,lib:&Library)->Option<(crate::original_regular_transition::Spec,usize)>{
  let pair=a.motion.pair_alignment.is_some()&&matches!(a.anim.action,Move::Throw|Move::Thrown);
  let freeze=crate::original_freeze_slow::selected(a);
  if !matches!(a.facing,1.0|-1.0)||(!pair&&!freeze&&a.reaction.is_some())||(a.status.slow!=0&&!a.status.native_clock.time_shift())||a.status.stun!=0||a.hp<=0.||
     a.motion.elevation!=0.||a.motion.vertical_speed!=0.||a.push!=0.||
     crate::boss::flight(a)||a.motion.ragdoll.is_some()||recovering(a)||
     !(pair||freeze||a.anim.action.free()||a.anim.action.attack()||matches!(a.anim.action,Move::Roll|Move::BackRoll)){return None}
  let runtime_clip=a.clip();let clip=source_data_clip(a);let name=source_move(a)?;
  let c=lib.db.clips.get(runtime_clip)?;
  if c.fps!=30.||crate::original_absolute_pose::frame_count(clip)?!=c.frames.len(){return None}
  let spec=crate::original_regular_transition::spec(name,clip)?;
  let clock=crate::original_ai_state::spec(name,clip)?;
  if spec.looped||
     i32::try_from(spec.first).ok()?!=clock.first_frame||
     i32::try_from(spec.midframes).ok()?!=clock.midframes||a.anim.source_clock().is_none(){return None}
  let anchor=if pair{
   crate::original_transition_xml::direct_row(name,clip).and_then(crate::original_transition_xml::row)
    .and_then(|r|r.source.as_ref()).and_then(|x|x.standard_node).unwrap_or(18)
  }else{
   let row=crate::original_transition_xml::row(crate::original_transition_xml::direct_row(name,clip)?)?;
   let src=row.source.as_ref()?;let dst=row.target.as_ref()?;
   if src.object!=1||src.player!=1||dst.object!=4||dst.player!=1||
      row.axes!=Some([true,false,true])||row.shift_model_index.is_some(){return None}
   for o in [row.shift_x.as_ref()?,row.shift_y.as_ref()?]{if o.key.is_some()||o.literal!=0.{return None}}
   crate::original_orientation_loop::selector(name,clip)?;
   src.standard_node?
  };
  Some((spec,anchor))
 }
 '''+s[end:]
    s=rep(s,"let (spec,anchor)=regular_entry_spec(a,lib)?;","let (spec,anchor)=regular_entry_spec(a,lib)?;")
    s=rep(s,"let selector=crate::original_orientation_loop::selector(source_move(a)?,a.clip())?;\n crate::original_regular_transition::Regular::prepare_oriented(a.clip(),spec,anchor,old,prev,a.facing as i32,selector)",
      "let pair=a.motion.pair_alignment;let sel=crate::original_orientation_loop::selector(source_move(a)?,source_data_clip(a));let selector=match (sel,pair){(Some(v),_)=>v,(None,Some(_))=>crate::original_orientation_loop::Selector{disabled:true,indices:None},_=>return None};\n crate::original_regular_transition::Regular::prepare_oriented(source_data_clip(a),spec,anchor,old,prev,a.facing as i32,selector,pair)")
    # Earlier orientation/clock overlays already preserve captured history for both facings.
    # Keep their admission and native-clock age checks intact.
    s=rep(s,"let native_align_row=source.and_then(|n|crate::original_transition_xml::direct_row(n,clip));",
      "let native_align_row=source.and_then(|n|crate::original_transition_xml::direct_row(n,source_data_clip(a)));")
    return s
edit("src/physics.rs",physics)

# Use the actual +0x18 flag to preserve the two physical seed poses while
# applying source Align to authored frames only.
def regular(s):
    s=rep(s,"pub(crate) struct Regular{","pub(crate) struct Regular{\n pub(crate) seed_flag18:bool,")
    s=rep(s,"facing:i32,selector:crate::original_orientation_loop::Selector)->Option<Self>{",
      "facing:i32,selector:crate::original_orientation_loop::Selector,pair:Option<crate::original_throw_alignment::Plan>)->Option<Self>{")
    # Preserve the existing NoInterpolationFrames and repeat-buffer implementation.
    s=rep(s,"Self::prepare_oriented(clip,s,anchor,current,previous,1,crate::original_orientation_loop::Selector{disabled:true,indices:None})",
      "Self::prepare_oriented(clip,s,anchor,current,previous,1,crate::original_orientation_loop::Selector{disabled:true,indices:None},None)")
    s=rep(s,"let shift=Vec3::new(diff.x,0.,diff.z);",
      "let mut shift=Vec3::new(diff.x,0.,diff.z);if let Some(plan)=pair{shift+=plan.translation;}")
    s=rep(s,"for p in &mut frames[crate::original_no_interpolation::alignment_start(!s.no_interpolation)..]{\n   for v in p{*v+=shift;}\n  }",
      "let seed_flag18=!s.no_interpolation;crate::original_entry_alignment::translate_pose_frames(&mut frames,seed_flag18,shift);\n  if let Some((a,b))=pair.and_then(|p|p.named){if let Some(f)=frames.get_mut(2){for v in f{*v+=a;}}if let Some(f)=frames.get_mut(3){for v in f{*v+=b;}}}")
    s=rep(s,"Some(Self{frames:Arc::new(frames),initial:current,interval,first,shift_x:shift.x,",
      "Some(Self{frames:Arc::new(frames),initial:current,interval,first,seed_flag18,shift_x:shift.x,")
    return s
edit("src/original_regular_transition.rs",regular)

# Paired throw and thrown reactions use their exact XML FirstFrame/MidFrames
# source clocks. The waiting victim is deliberately frozen until PlayAnimation.
def timing(s):
    s=rep(s,"fn spec_for(name:&str,clip:&str)->Option<Spec>{\n let db=db();\n db.moves.get(&format!(\"{name}|{clip}\"))\n  .or_else(||clip.strip_prefix(\"armed_\").and_then(|c|db.moves.get(&format!(\"{name}|{c}\")))).copied()\n}",
      "fn spec_for(name:&str,clip:&str)->Option<Spec>{\n let db=db();\n db.moves.get(&format!(\"{name}|{clip}\")).or_else(||clip.strip_prefix(\"armed_\").and_then(|c|db.moves.get(&format!(\"{name}|{c}\")))).or_else(||clip.strip_prefix(\"boss191_\").and_then(|c|db.moves.get(&format!(\"{name}|{c}\")))).copied()\n}")
    s=rep(s,"let exact=crate::original_ai_state::spec(name,clip)\n   .or_else(||clip.strip_prefix(\"armed_\").and_then(|c|crate::original_ai_state::spec(name,c)));",
      "let exact=crate::original_ai_state::spec(name,clip)\n   .or_else(||clip.strip_prefix(\"armed_\").and_then(|c|crate::original_ai_state::spec(name,c)))\n   .or_else(||clip.strip_prefix(\"boss191_\").and_then(|c|crate::original_ai_state::spec(name,c)));")
    anchor="if a.anim.action==Move::Hit{"
    s=rep(s,anchor,"""if matches!(a.anim.action,Move::Throw|Move::Thrown){
  let (_,clip,name)=a.reaction?;
  if name=="ThrowWait"{return None}
  let len=lib.db.clips.get(clip)?.frames.len();
  return native_window(spec_for(name,clip)?,name,clip,len);
 }
 """+anchor)
    return s
edit("src/combat_timing.rs",timing)

# Direction from the original horizontal joystick gesture is retained until
# the source Move condition graph chooses the paired throw.
def input_patch(s):
    s=rep(s,"pub grab:bool,pub double:bool,","pub grab:bool,pub grab_direction:Option<Move>,pub double:bool,")
    s=rep(s,"if !session.active()||!fight.ready||fight.vs_left>0||fight.cinematic.intro_age.is_some(){*c=default();return;}",
      "if !session.active()||!fight.ready||fight.vs_left>0||fight.cinematic.intro_age.is_some(){*c=default();return;}if !c.grab{c.grab_direction=None;}")
    s=rep(s,"if sector.horizontal()&&c.punch&&!c.last_punch&&crate::ai::can_grab(&fight.actors[0],&fight.actors[1]){c.grab=true;}",
      "if sector.horizontal()&&c.punch&&!c.last_punch&&crate::ai::can_grab(&fight.actors[0],&fight.actors[1]){c.grab=true;let (left,right,_,_)=sector.directions();let forward=(right&&fight.actors[0].facing>0.)||(left&&fight.actors[0].facing<0.);c.grab_direction=Some(if forward{Move::Forward}else{Move::Back});}")
    return s
edit("src/input.rs",input_patch)

# Replace the previous two-case hard-coded throw controller with source Move
# selection, exact PlayAnimation frame, and the same prepared pair Align plan.
def replace_column_zero_block(s,header,replacement):
    # The preceding source generator emits this function/module with its
    # closing brace alone at column zero; nested blocks are indented.
    # Refuse unexpected formatting rather than cut into the next function.
    pattern=re.compile(r"(?m)^"+re.escape(header)+r"[^\n]*\n[\s\S]*?^\}[ \t]*(?=\r?$)")
    matches=list(pattern.finditer(s))
    if len(matches)!=1:
        raise RuntimeError(f"Expected exactly one complete block for {header!r}, found {len(matches)}")
    match=matches[0]
    return s[:match.start()]+replacement.rstrip("\n")+s[match.end():]

def core(s):
    s=rep(s,"fn source_throw_pair(clip:&str)->Option<(&'static str,&'static str,usize,usize)>{\n match clip{\n  \"throw_forward_a\"=>Some((\"throw_forward_v\",\"ThrowForwardV\",3,2)),\n  \"armed_throw_forward_a\"=>Some((\"armed_throw_forward_v\",\"ThrowForwardV\",3,2)),\n  \"throw_through_the_back_a\"=>Some((\"throw_through_the_back_v\",\"ThrowThroughTheBackV\",7,3)),\n  \"armed_throw_through_the_back_a\"=>Some((\"armed_throw_through_the_back_v\",\"ThrowThroughTheBackV\",7,3)),\n  _=>None,\n }\n}",
      "fn source_throw_pair(clip:&str)->Option<crate::original_throw_controller::PairSpec>{crate::original_throw_controller::pair_for_clip(clip)}")
    start=s.index("fn begin_throw(");end=s.index("\nfn source_pair_event_due",start)
    s=s[:start]+r'''fn begin_throw(a:&mut Actor,b:&mut Actor,direction:Option<Move>,controlled:bool,owner_number:usize)->bool{
 let Some(pair)=crate::original_throw_controller::select(a,b,direction,controlled,owner_number).filter(|p|!p.titan)else{return false;};
 if (b.x-a.x).abs()>1.0{a.facing=(b.x-a.x).signum();}
 a.react(Move::Throw,Some((pair.attacker_clip,pair.attacker_name)));
 a.anim.tick=((pair.attacker_first-1)*2) as u32;
 b.react(Move::Thrown,Some((pair.victim_clip,"ThrowWait")));
 b.facing=-a.facing;
 throw_pair_trigger(a,b);
 let pa=crate::original_throw_alignment::resolve(a,b);
 let pb=crate::original_throw_alignment::resolve(b,a);
 a.motion.pair_alignment=Some(pa.unwrap_or_default());
 b.motion.pair_alignment=Some(pb.unwrap_or_default());
 if pa.is_none()&&pb.is_none(){b.x=(a.x+a.facing*45.).clamp(-crate::ragdoll::WALL,crate::ragdoll::WALL);}
 true
}'''+s[end:]
    # Replace the trigger body, retaining its exact event dispatcher.
    new=r'''fn throw_pair_trigger(a:&mut Actor,b:&mut Actor){
 if a.anim.action!=Move::Throw||b.anim.action!=Move::Thrown||
    !b.reaction.is_some_and(|(action,_,name)|action==Move::Thrown&&name=="ThrowWait"){return;}
 let Some(pair)=source_throw_pair(a.clip())else{return;};
 let source_index=a.anim.frame() as i32+1;
 if source_pair_event_due(source_index,pair.event_frame){
  b.react(Move::Thrown,Some((pair.victim_clip,pair.victim_name)));
  b.anim.tick=((pair.victim_first-1)*2) as u32;
  b.motion.pair_alignment=Some(crate::original_throw_alignment::resolve(b,a).unwrap_or_default());
 }
}'''
    s=replace_column_zero_block(s,"fn throw_pair_trigger(",new)
    new_tests=r'''#[cfg(test)]mod source_throw_pair_controller_tests{
 use super::*;
 #[test]fn play_animation_dispatch_is_exactly_one_based(){
  assert!(!source_pair_event_due(1,2));assert!(source_pair_event_due(2,2));
  assert!(!source_pair_event_due(3,2));assert!(source_pair_event_due(3,3));
 }
 #[test]fn forward_throw_uses_the_source_selected_pair_and_first_frames(){
  let mut f=Fight::default();let [a,b]=&mut f.actors;a.weapon=Weapon::Fists;a.x=0.;a.facing=1.;b.x=30.;b.facing=1.;
  let pair=crate::original_throw_controller::select(a,b,Some(Move::Forward),true,1).unwrap();
  assert!(!pair.titan);assert!(begin_throw(a,b,Some(Move::Forward),true,1));
  assert_eq!(a.clip(),pair.attacker_clip);assert_eq!(a.anim.tick,((pair.attacker_first-1)*2) as u32);
  assert!(pair.event_frame>=pair.attacker_first);
  if pair.event_frame>pair.attacker_first{assert_eq!(b.reaction.unwrap().2,"ThrowWait");a.anim.tick=((pair.event_frame-1)*2) as u32;throw_pair_trigger(a,b);}
  assert_eq!(b.clip(),pair.victim_clip);assert_eq!(b.anim.tick,((pair.victim_first-1)*2) as u32);
 }
 #[test]fn back_throw_uses_source_conditions_and_priority(){
  let mut f=Fight::default();let [a,b]=&mut f.actors;a.weapon=Weapon::Fists;a.x=0.;a.facing=1.;b.x=30.;b.facing=-1.;
  let pair=crate::original_throw_controller::select(a,b,Some(Move::Back),true,1).unwrap();
  assert!(!pair.titan);assert!(begin_throw(a,b,Some(Move::Back),true,1));
  assert_eq!(a.clip(),pair.attacker_clip);assert_eq!(a.anim.tick,((pair.attacker_first-1)*2) as u32);
  assert!(pair.event_frame>=pair.attacker_first);
  if pair.event_frame>pair.attacker_first{assert_eq!(b.reaction.unwrap().2,"ThrowWait");a.anim.tick=((pair.event_frame-1)*2) as u32;throw_pair_trigger(a,b);}
  assert_eq!(b.clip(),pair.victim_clip);assert_eq!(b.anim.tick,((pair.victim_first-1)*2) as u32);
 }
 #[test]fn armed_throw_clip_is_selected_only_when_the_source_rule_allows_it(){
  let mut f=Fight::default();let [a,b]=&mut f.actors;a.weapon=Weapon::Katana;a.x=0.;a.facing=1.;b.x=30.;b.facing=-1.;
  if let Some(pair)=crate::original_throw_controller::select(a,b,Some(Move::Back),true,1){
   assert!(begin_throw(a,b,Some(Move::Back),true,1));assert_eq!(a.clip(),pair.attacker_clip);
   if pair.event_frame>pair.attacker_first{assert_eq!(b.reaction.unwrap().2,"ThrowWait");a.anim.tick=((pair.event_frame-1)*2) as u32;throw_pair_trigger(a,b);}
   assert_eq!(b.clip(),pair.victim_clip);
  }
 }
}
'''
    s=replace_column_zero_block(s,"#[cfg(test)]mod source_throw_pair_controller_tests{",new_tests)
    # Preserve the source event dispatch on every fixed tick and do not
    # reapply any compatibility positioning after the Align plan is stored.
    # Keep the actual existing arbitration (including previous source/AI
    # overlays) intact. Attach direction at the unique ordinary throw
    # dispatch, not at a version-specific expression assigning grab.
    dispatch=r"if\s+let\s+Some\(i\)\s*=\s*grab\s*\{\s*let\s*\(x\s*,\s*y\)\s*="
    matches=list(re.finditer(dispatch,s))
    if len(matches)!=1:
        raise RuntimeError(f"Expected one ordinary grab dispatch, found {len(matches)}")
    at=matches[0].start()
    s=s[:at]+"let grab_direction=std::mem::take(&mut c.grab_direction);"+s[at:]
    s,n=re.subn(r"\bbegin_throw\(\s*x\s*,\s*y\s*\)\s*;", "let _=begin_throw(x,y,if i==0{grab_direction}else{None},i==0,i+1);",s)
    if n!=1: raise RuntimeError(f"Expected one ordinary begin_throw call, found {n}")
    s,n=re.subn(r"crate::boss191::start_titan\(\s*ff\s*,\s*i\s*\)", "crate::boss191::start_titan(ff,i,if i==0{grab_direction}else{None},i==0,i+1)",s)
    if n!=1: raise RuntimeError(f"Expected one Titan start call, found {n}")
    s=rep(s,"a.anim=Animator{action,tick:0,connected:false,hit_mask:0,clock:None};a.reaction=None;",
      "a.anim=Animator{action,tick:0,connected:false,hit_mask:0,clock:None};a.reaction=None;a.motion.pair_alignment=None;")
    if s.count("pub fn tick(")!=1 or s.count("fn throw_damage(")!=1:
        raise RuntimeError("Core transformation removed or duplicated a live gameplay function")
    if s.count("mod source_throw_pair_controller_tests{")!=1:
        raise RuntimeError("Core transformation removed or duplicated paired throw tests")
    return s
edit("src/core.rs",core)

# Standard throw damage now references the attack ID imported from the same
# Move record; Titan retains its two source-authored interval hits.
def throw_damage_patch(s):
    start=s.index("fn source_throw_attack(");end=s.index("\nfn throw_damage",start)
    s=s[:start]+r'''fn source_throw_attack(clip:&str)->Option<&'static crate::physics::Attack>{
  let pair=crate::original_throw_controller::pair_for_clip(clip)?;
  // Titan owns two authored strike intervals in boss191::pair_tick.
  if pair.titan{return None}
  crate::physics::named_attack(pair.attacker_name,pair.attack_id?)
 }'''+s[end:]
    return s
edit("src/core.rs",throw_damage_patch)

# Titan pair is driven by the original TitanThrowForward source record,
# uses native Align and ends on the source Uninterrupt IntervalEnd.
def boss(s):
    start=s.index("pub fn start_titan(");end=s.index("\npub fn start_kibo_pair",start)
    s=s[:start]+r'''pub fn start_titan(f:&mut Fight,owner:usize,direction:Option<Move>,controlled:bool,owner_number:usize){
 if f.boss191.pair.is_some(){return;}
 let (a,b)=if owner==0{let [a,b]=&mut f.actors;(a,b)}else{let [b,a]=&mut f.actors;(a,b)};
 let selected_direction=if controlled{direction}else{direction.or(Some(Move::Forward))};
 let Some(pair)=crate::original_throw_controller::select(a,b,selected_direction,controlled,owner_number).filter(|p|p.titan)else{return;};
 play(a,Move::Throw,pair.attacker_name);play(b,Move::Thrown,pair.victim_name);
 a.anim.tick=((pair.attacker_first-1)*2) as u32;b.anim.tick=((pair.victim_first-1)*2) as u32;
 b.facing=-a.facing;
 let pa=crate::original_throw_alignment::resolve(a,b);
 let pb=crate::original_throw_alignment::resolve(b,a);
 a.motion.pair_alignment=Some(pa.unwrap_or_default());b.motion.pair_alignment=Some(pb.unwrap_or_default());
 if pa.is_none()&&pb.is_none(){b.x=(a.x+a.facing*45.).clamp(-crate::ragdoll::WALL,crate::ragdoll::WALL);}
 f.boss191.pair=Some((owner,Pair::Titan));
}'''+s[end:]
    s=rep(s,"if a.hp<=0.||a.motion.ragdoll.is_some()||b.motion.ragdoll.is_some()||source(a)!=Some(expected)||b.anim.action!=Move::Thrown{f.boss191.pair=None;if b.anim.action==Move::Thrown{b.react(Move::Fall,None);}return;}",
      "if a.hp<=0.||a.motion.ragdoll.is_some()||b.motion.ragdoll.is_some()||source(a)!=Some(expected)||b.anim.action!=Move::Thrown{f.boss191.pair=None;a.motion.pair_alignment=None;b.motion.pair_alignment=None;if b.anim.action==Move::Thrown{b.react(Move::Fall,None);}return;}")
    s=rep(s,"let end=lib.len(a.clip()).min(if kind==Pair::Titan{85}else{90});",
      "let end=if kind==Pair::Titan{crate::original_throw_controller::end_frame(\"TitanThrowForward\").unwrap_or(lib.len(a.clip()))}else{lib.len(a.clip()).min(90)};")
    s=rep(s,"if frame+1>=end{f.boss191.pair=None;a.react(Move::Idle,None);",
      "if frame+1>=end{f.boss191.pair=None;a.motion.pair_alignment=None;b.motion.pair_alignment=None;a.react(Move::Idle,None);")
    return s
edit("src/boss191.rs",boss)

# Include generated source controller module after the pair alignment module.
p=R/"src/lib.rs";s=p.read_text(encoding="utf-8")
anchor="mod original_throw_alignment;"
if s.count(anchor)!=1: raise RuntimeError("original_throw_alignment module declaration not found exactly once")
if "mod original_throw_controller;" not in s:s=s.replace(anchor,anchor+"\nmod original_throw_controller;",1)
p.write_text(s,encoding="utf-8")

report={"moves_sha256":moves_sha,"rules":rules,"align":align_report,"xml_parse_audit":xml_parse_audit,
 "condition_tags":controller["condition_tags"],
 "unsupported_condition_tags":controller["unsupported_condition_tags"],
 "move_intervals_resolved":len(move_intervals),
 "changes":[
  "Source Move and inherited Template condition trees are serialized and evaluated in original Priority/source order",
  "ThrowForward, ThrowThroughTheBack and ThrowSuplex are selected from source direction, keys, modifiers and condition graph",
  "TitanThrowForward uses the source PlayAnimation frame, source attack intervals and Uninterrupt IntervalEnd",
  "Native Align resolves None, Nodes, Wall, Animation and Pivot for Me/Enemy pair models",
  "All 67 standard nodes and source mirror-pair alternate indices are resolved from the original rig",
  "Literal and symbolic ShiftX/ShiftY use the native offset evaluator and explicit NativeOwnerAbsent fallback",
  "The native +0x18 seed flag is carried into pose-buffer translation; the two captured seed poses are preserved",
  "Paired Throw/Thrown animations use source FirstFrame/MidFrames clocks rather than the compatibility tick"
 ],
 "limitations":[
  "Parent/Child/Both/SuperParent model references require the original child-model graph and remain fail-closed in the two-Actor pair bridge",
  "Nonstandard child-rig node names outside the original 67-node main rig remain fail-closed",
  "Offset tables owned by a non-null native child model are not fabricated; main-fighter pairs use the verified NativeOwnerAbsent branch",
  "Template definitions absent from the source config are recorded as missing and their conditions are not guessed",
  "Named ShiftModelNode correction requires a target pose history and is skipped when the source model has no matching standard node",
  "If the complete condition graph does not select a move, ordinary eligible non-Titan grabs retain the previously source-bound forward/back pair. Full condition parity is not established."
 ]}
(R/"analysis/native_complete_throw_controller_report.json").write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
print("Completed source-driven throw selection, paired Align bridge, +0x18 seed preservation and Titan interval-end controller.")
for rule in rules:
    print("Source throw condition evidence:",json.dumps({k:rule[k] for k in ("name","templates","conditions","template_conditions","missing_templates")},ensure_ascii=False,separators=(",",":")))
