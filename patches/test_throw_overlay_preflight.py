#!/usr/bin/env python3
"""Regression test real source-generator transformations without APK downloads."""
import ast
import json
import re
from pathlib import Path

P=Path(__file__).resolve().parent

def selected_functions(filename,names):
    path=P/filename
    tree=ast.parse(path.read_text(encoding="utf-8"),filename=str(path))
    nodes=[n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name in names]
    assert {n.name for n in nodes}==set(names),(filename,names)
    env={"re":re}
    exec(compile(ast.Module(body=nodes,type_ignores=[]),str(path),"exec"),env)
    return env

def embedded_sources(filename):
    path=P/filename
    tree=ast.parse(path.read_text(encoding="utf-8"),filename=str(path))
    node=next(n for n in tree.body if isinstance(n,ast.Assign) and any(isinstance(t,ast.Name) and t.id=="PATCHES" for t in n.targets))
    return json.loads(ast.literal_eval(node.value.args[0]))

base=embedded_sources("apply_vs_boss.py")
physics60=embedded_sources("apply_physics60.py")
state=selected_functions("apply_source_physics_state_throw.py",{"rep","core"})
pair=selected_functions("apply_source_throw_pair.py",{"rep","core"})
complete=selected_functions("apply_native_complete_throw_controller.py",{"rep","replace_column_zero_block","core","throw_damage_patch","boss"})

core=state["core"](base["src/core.rs"]["content"])
core=pair["core"](core)
sentinel="\n#[cfg(test)]mod subsequent_overlay_sentinel{\n #[test]fn preserved(){assert!(true);}\n}\n"
core+=sentinel
before=core
after=complete["core"](core)
after=complete["throw_damage_patch"](after)
for marker in ["pub fn tick(","fn throw_damage(","mod source_throw_attack_tests{",
               "mod source_throw_pair_controller_tests{","crate::boss191::pair_tick(ff,&lib);",
               "let grab=if ga&&(!gb||t%2==0){Some(0)}else if gb{Some(1)}else{None};"]:
    assert before.count(marker)==after.count(marker)==1,marker
assert after.endswith(sentinel)
assert "let grab_direction=std::mem::take(&mut c.grab_direction);" in after
assert "begin_throw(x,y,if i==0{grab_direction}else{None},i==0,i+1)" in after
assert "start_titan(ff,i,if i==0{grab_direction}else{None},i==0,i+1)" in after

boss=complete["boss"](physics60["src/boss191.rs"]["content"])
for marker in ["pub fn start_titan(","pub fn start_kibo_pair(","pub fn pair_tick("]:
    assert boss.count(marker)==1,marker
print("Preflight passed: paired throw source transforms retain gameplay tick, arbitration, damage, unrelated tests and Kibo controller.")
