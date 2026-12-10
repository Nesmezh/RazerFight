#!/usr/bin/env python3
"""Regression test real source-generator transformations without APK downloads."""
import ast
import json
import re
from functools import lru_cache
from pathlib import Path

P=Path(__file__).resolve().parent

@lru_cache(maxsize=None)
def parsed_source(filename):
    path=P/filename
    return ast.parse(path.read_text(encoding="utf-8"),filename=str(path))

def selected_functions(filename,names):
    path=P/filename
    tree=parsed_source(filename)
    nodes=[n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name in names]
    assert {n.name for n in nodes}==set(names),(filename,names)
    env={"re":re}
    exec(compile(ast.Module(body=nodes,type_ignores=[]),str(path),"exec"),env)
    return env

def embedded_sources(filename):
    tree=parsed_source(filename)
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

# Compose the actual input overlays in the order used by integration.
# This catches the throw-anchor regression before any APK or source
# archive is downloaded. Load only pure transform functions.
def input_transform(filename,fn):
    env=selected_functions(filename,{fn})
    env["rep"]=complete["rep"]
    return env[fn]

source=base["src/input.rs"]["content"]
for filename,fn in [
    ("apply_original_battle_hud.py","input_patch"),
    ("apply_original_stick.py","input_"),
    ("apply_native_complete_throw_controller.py","input_patch"),
    ("apply_original_training_home.py","input_patch"),
    ("apply_original_training_switch.py","input_"),
    ("apply_original_training_switch.py","flip_input"),
]:
    source=input_transform(filename,fn)(source)
for marker in [
    "pub grab_direction:Option<Move>",
    "pub native_punch_sequence:Option<crate::original_key_buffer::PunchSequence>",
    "pub native_directional_attack:Option<Move>",
    "source_throw_key_gate(e,facing as i32)",
    "self.grab_direction=Some(if forward{Move::Forward}else{Move::Back});",
    "let sampled_combat_events=feed_combat_history(&mut c,combat_down);",
    "combat_events.extend(sampled_combat_events);",
    "raw_capture=replay_raw_physical_lifecycle(&mut c,&raw_touch_events,window,",
    "let mut raw_combat_capture=c.touch_targets.clone();",
    "fn replay_raw_physical_lifecycle(",
    "fn replay_raw_combat_capture(",
    "source_punch_sequence(&e.edge,facing as i32)",
    "pub(crate) fn resolve_fixed_tick_throw(",
    "self.native_advanced_events.throw_direction(facing)",
    "unique_source_throw_direction(self.main.iter()",
    "pub(crate) fn resolve_fixed_tick_projectiles(",
    "self.native_advanced_events.projectile_requests(facing)",
    "fn projectile_requests_use_accepted_tap_snapshots_and_one_fixed_batch(",
    "let previous_projectile_requests=(c.ranged,c.magic);",
]:
    assert source.count(marker)==1,(marker,source.count(marker))
assert "if event.key==11{c.ranged=true;}" not in source
assert "if event.key==12{c.magic=true;}" not in source
assert source.index("let previous_projectile_requests=")<source.index("raw_capture=replay_raw_physical_lifecycle")<source.index("c.ranged=previous_projectile_requests.0;")
assert source.index("raw_capture=replay_raw_physical_lifecycle") < source.index("let sampled_combat_events=feed_combat_history") < source.index("combat_events.extend(sampled_combat_events)") < source.index("source_throw_key_gate(e,facing as i32)")
# Verify the core insertion ahead of existing arbitration using the
# actual paired-throw overlay output and the bag selector anchor.
dash=input_transform("apply_original_training_switch.py","horizontal_dash_core")
probe=after+"\nlet desired=c.action(a.facing);\n // Consume the lower-diagonal tap"
projected=dash(probe)
marker="c.resolve_fixed_tick_throw(a.facing,ai::can_grab(a,b));let ga="
assert projected.count(marker)==1
assert projected.count("c.resolve_fixed_tick_projectiles(a.facing);")==2
assert projected.index("c.resolve_fixed_tick_projectiles(a.facing);")<projected.index(marker)
assert "c.resolve_fixed_tick_projectiles(a.facing);let desired=player_control_gameplay(c,a,None,lib);" in projected
assert projected.index(marker)<projected.index("let grab_direction=std::mem::take(&mut c.grab_direction);")
# Actual successful paired admission and Kibo cast share one consume path.
# Rejected normal pairs still reach the original ordinary selector.
assert projected.count("let mut paired_throw_started=false;")==1
assert projected.count("paired_throw_started=begin_throw(x,y,if i==0{grab_direction}else{None},i==0,i+1);")==1
assert projected.count("let pa=if kibo_cast||paired_throw_started{source_consume_special_attack_batch(&mut c,true);Move::Idle}else{player_control_gameplay(&mut c,a,Some(b),&lib)};")==1
titan_call="crate::boss191::start_titan(ff,i,if i==0{grab_direction}else{None},i==0,i+1)"
assert projected.count(titan_call)==1
assert projected.index(titan_call)<projected.index("let pa=if kibo_cast||paired_throw_started")
assert projected.count("paired_throw_started|=empty&&ff.boss191.pair.is_some();")==1
assert projected.count("let kibo_requested=kibo_pressed&&")==1
assert projected.count('let kibo_cast=kibo_requested&&c.native_physical_commands_allowed()&&source_kibo_ready(a,b)&&(home||!source_special_preempted(&mut c,a,b,&lib,"KiboAbilityStartPlayer",false))&&source_try_kibo(a,b);')==1
assert projected.count("home||!source_physical_throw_preempted(&mut c,a,b,&lib,!ff.boss191.kibo_input_held)")==1
assert projected.index("home||!source_physical_throw_preempted(&mut c,a,b,&lib,!ff.boss191.kibo_input_held)")<projected.index("paired_throw_started=begin_throw(")
assert projected.count("fn special_preemption_requires_strictly_higher_resolved_maximum()")==1
preempt=projected[projected.index("fn source_special_preempted("):projected.index("fn source_try_kibo(")]
assert "probe.native_advanced_events=c.native_advanced_events.clone();" in preempt
assert "source_joint_projectile_maxima(" in preempt
assert "c.source_lock_registry=probe.source_lock_registry.take();" in preempt
assert preempt.count("native_unity_integer_range")==2 # mutually exclusive return paths
assert "source_choose_early_special_tie(group.unwrap()" in preempt
assert "if let Some(((_,winner),_))=c.native_special_tie_choice" in preempt
assert "source_merge_two_early_specials(base.clone()" in preempt
assert "return winner.1!=SourceJointAttack::EarlySpecial(pair.1)" in preempt
assert projected.count("fn two_early_specials_share_ordinary_maximum_and_event_order()")==1
assert projected.count("fn early_special_tie_uses_one_draw_and_preserves_exact_winner()")==1
assert projected.count("let forced=c.native_special_tie_choice.take();")==1
assert "if !group.contains(&row){*pending=(false,false);return Move::Idle}" in projected
assert "pub(crate) native_special_tie_choice:Option<" in source
assert "take_main()" not in preempt
assert projected.count("fn stale_kibo_wait_entry_does_not_claim_ordinary_attack()")==1
kibo_start=projected.index("fn source_try_kibo(")
kibo_end=projected.index("fn player_control_with_pending_projectiles(",kibo_start)
kibo=projected[kibo_start:kibo_end]
assert kibo.index("crate::special::ready_boss(p,a,b)")<kibo.index("a.status.extra.boss_wait.insert(id,wait)")<kibo.index("crate::boss191::start_kibo(a)")

assert projected.count("fn pending_projectile_requests_do_not_disable_native_melee_ownership()")==1
assert projected.count("fn resolved_winner_authorizes_only_exact_projectile_request()")==1
assert "let ga=std::mem::take(&mut c.grab)&&c.native_physical_commands_allowed()" in projected
assert "*pending=source_selected_projectile_requests(combined,winner,c.native_selected_projectile.is_some());" in projected
projectile_start=projected.index("fn player_control_with_pending_projectiles(")
projectile_end=projected.index("fn source_take_projectile_requests(",projectile_start)
projectile=projected[projectile_start:projectile_end]
assert projectile.index("source_take_projectile_requests(c)")<projectile.index("source_consume_special_attack_batch(c,false);")<projectile.index("player_control_action_with_projectiles(c,a,Some(b),round,lib,")<projectile.index("source_restore_projectile_requests(c,pending)")
joint_start=projected.index("fn player_control_action_with_projectiles(")
joint=projected[joint_start:]
assert joint.index("source_joint_projectile_maxima(rows,")<joint.index("source_choose_live_attack(c,&group,&side,range)")<joint.index("source_dispatch_joint_winner(c,a,b,round_is_fight,lib,i,winner)")
assert "source_repeated_attack_conflict(c,a.facing as i32)" in joint
assert projected.count("fn unresolved_repeated_attack_batch_cannot_replay_held_button()")==1
assert projected.count("fn joint_projectile_and_melee_share_one_ordered_maximum_and_rng()")==1
assert projected.count("fn projectile_winner_preserves_exact_row_and_rejects_unresolved_maximum()")==1
assert "c.native_selected_projectile=source_projectile_selection(a,slot==0,name,order,lib);" in projected
assert "pub(crate) native_selected_projectile:Option<crate::core::SourceProjectileSelection>" in source
handoff=input_transform("apply_original_training_switch.py","special_projectile_handoff")(physics60["src/special.rs"]["content"])
assert handoff.count("let selected=c.native_selected_projectile.take();")==1
assert "cast&&selected.is_none()" in handoff
assert "crate::mythic_extra::observe_charge(a);if i==0&&!c.native_physical_commands_allowed(){continue}" in handoff
selected_gate="crate::core::source_projectile_selection_matches(row,a,normal,ranged,ability.as_ref().map(|p|p.id.as_str()))"
assert handoff.index(selected_gate)<handoff.index("a.ammo-=1;")
assert handoff.index(selected_gate)<handoff.index("a.charge=0;")
assert handoff.index("p.id==id&&ready_boss")<handoff.index(selected_gate)<handoff.index("a.status.extra.boss_wait.insert")
assert "let normal=selected_boss.is_none()&&cast&&can_cast(a)&&a.charge>=360;" in handoff
assert "let ranged=selected_boss.is_none()&&throw&&a.ranged&&a.ammo>0;" in handoff
assert projected.count("fn selected_boss_route_requires_exact_controller_and_perk()")==1
assert "crate::boss191::assistant_variant(id,name)?" in projected
assert "source!=name||style==\"summon\"" in projected
assistant=input_transform("apply_original_training_switch.py","assistant_variant_boss")(boss)
assert assistant.count("fn start_summon_named(")==1
assert assistant.count("fn named_assistants_match_their_exact_perk_and_controller()")==1
named=assistant[assistant.index("fn start_summon_named("):assistant.index("#[cfg(test)]\nmod selected_assistant_variant_tests")]
assert "f.rng" not in named
assert "assistant_variant(id,name)" in named and "start_summon_variant(f,owner,v)" in named
assert "if owner>=f.actors.len()||!can_summon(f,owner){return false}" in named
named_start=handoff.index("if crate::boss191::start_summon_named(f,i,&p.id,name)")
named_end=handoff.index("continue",named_start)
assert handoff.index(selected_gate)<named_start<handoff.index("a.status.extra.boss_wait.insert",named_start)<named_end
assert "a.cooldown=60" in handoff[named_start:named_end]
assert "let name=crate::core::source_selected_boss_move(row);" in handoff
assert projected.count("fn projectile_priority_ceiling_never_promotes_unknown_or_tied_rows()")==1
assert projected.count("fn projectile_index_retains_direct_and_inherited_exact_rows()")==1
assert projected.count("c.native_selected_attack_priority=group.first().map(|(_,priority)|*priority);")==1
assert "probe.registration_event_membership=registry.event_membership(order,event.route.code as i32);" in projected
assert "pub(crate) native_selected_attack_priority:Option<i32>" in source
assert projected.count("fn admitted_special_consumes_physical_press_and_release_without_legacy_replay()")==1
special_start=projected.index("fn source_consume_special_attack_batch(")
special_end=projected.index("fn source_owned_legacy_attack(",special_start)
special=projected[special_start:special_end]
assert special.count("c.native_advanced_events.take_main()")==1
assert "source_owned_attack_edge(&mut c.native_owned_attack_holds,event.edge.key,true,true)" in special
assert "source_owned_attack_edge(&mut c.native_owned_attack_holds,event.edge.key,false,false)" in special
assert "c.native_punch_sequence.take()" in special
assert "native_unity_integer_range" not in special
assert "c.grab=false;c.grab_direction=None;c.roll_tap=None;c.wall_tap=None;c.native_stick_gesture=None;" in special
# The apply-stage transformation must not treat early special cleanup as a third tick.
advance_history=input_transform("apply_original_training_switch.py","advance_fixed_tick_input_history")
special_reset="c.grab=false;c.grab_direction=None;c.roll_tap=None;c.wall_tap=None;c.native_stick_gesture=None;"
fixture="fn bag(){c.roll_tap=None;}\nfn fight(){c.roll_tap=None;}\nfn special(){"+special_reset+"}"
result=advance_history(fixture)
assert result.count("c.stick_history.advance()")==2
assert result.endswith("fn special(){"+special_reset+"}")
assert result.count("c.native_advanced_events.clear()")==2
print("RF_FIXED_TICK_HISTORY_PREFLIGHT_PASS")
print("RF_SPECIAL_ATTACK_BATCH_PREFLIGHT_PASS")
assert "c.native_advanced_events.punch_sequence(a.facing)" in projected
assert "source_punch_sequence(event,facing as i32)" not in source
assert "c.has_punched&&c.since_punch<0.3" not in source
assert "if sector.horizontal()&&c.punch&&!c.last_punch" not in source
assert "HomeTarget::Rival" in source
print("RF_INPUT_OVERLAY_COMPOSITION_PASS: HUD, Stick, throw direction, Home and native Keys input")

# The standalone key-buffer tests do not compile the generated core.
# Check that the actual composed Rust overlay contains the merged
# descriptor probes and that legacy ranking cannot consume an
# inherited row as verified while inheritance remains unresolved.
for marker in (
    "fn weapon_native_template_order",
    "fn weapon_merged_blocks(",
    "fn weapon_merged_condition_probe(",
    "fn weapon_native_predicate_list(",
    "fn weapon_registration_locks_probe(",
    "fn registration_lock_list_short_circuits_without_physical_key_context()",
    "fn weapon_merged_key_event_probe(",
    "fn weapon_direct_admission(",
    "fn merged_lock_probe_preserves_equipment_and_perk_unknowns_without_promoting_rows()",
    "fn direct_weapon_press_descriptor_cannot_admit_a_released_edge()",
):
    assert projected.count(marker)==1,(marker,projected.count(marker))
assert "weapon_registration_locks_probe(&b.locks,lock)" in projected
assert "weapon_registration_locks_probe(&n.children,lock)" in projected
assert "weapon_merged_condition_probe(&b.locks,event,facing,lock)" not in projected
assert "weapon_direct_admission(row,&declarations[0],event)" in projected
assert "if edge.kind!=crate::original_key_buffer::KeyEventKind::Pressed{return None}" in projected
assert "if !probe.inheritance_pending&&probe.unresolved_templates.is_empty()&&!probe.lock_registration_pending" in projected
print("RF_WEAPON_TEMPLATE_OVERLAY_COMPOSITION_PASS: merged block probes and conservative admission")


# Structural guard only: the full host suite proves actual Rust execution.
# Catch a removed physical-selector test or a bypass of the priority guard
# before allocating a runner for native APK analysis.
for marker in (
    "fn seven_ordinary_kicks_physical_selector_and_transition_coverage()",
    "RF_JOYSTICK_COVERAGE",
    "for (group,pending) in groups.maxima.iter().zip(pending_max)",
    "fn source_joint_attack_partitions_with_down_bounds(",
    "source_down_kick_bounds(&evaluated)",
    "let [animated,side]=source_mapped_weapon_partitions(rows)?;",
):
    assert projected.count(marker)==1,(marker,projected.count(marker))
# One local guard and one global guard are intentionally retained.
assert projected.count("if group.first().is_none_or(|(_,priority)|*priority<=pending){return None}")==2
# Scope repeated markers to the specific integration test rather than
# failing whenever another attack family exercises the same runtime API.
for start,end,extra in (
    ("fn seven_ordinary_kicks_physical_selector_and_transition_coverage()", "fn ordinary_punch_physical_combo_rng_coverage()", "held input consumed RNG twice: {selected:?}"),
    ("fn ordinary_punch_physical_combo_rng_coverage()", "fn armed_punch_physical_combo_coverage()", "held punch RNG replay"),
):
    block=projected[projected.index(start):projected.index(end)]
    for marker in ("let selected=player_control_action_with_rng(&mut c,&a,Some(&b),Some(true),&lib,",
                   "if c.native_selected_ordinary_attack==Some(selected)",
                   "animate_with_transition_context(&mut probe,selected,&lib,None,true,Some(entry));",extra):
        assert block.count(marker)==1,(start,marker,block.count(marker))
assert projected.count("fn armed_punch_physical_combo_coverage()")==1
assert projected.count("RF_ARMED_PUNCH_COVERAGE")==1
assert projected.count("fn source_armed_regular_interruptible(")==1
assert projected.count("RF_ARMED_CHAIN_COVERAGE")==1
assert projected.count("fn source_unshifted_transition_target(")==1
assert projected.count("fn conditional_transition_fallback_requires_every_override_to_be_false()")==1
assert projected.count("RF_PUNCH_TRANSITION_GAP")==1
assert projected.count("source_live_mapped_weapon_action_at(c,a,lib,i,action,order,b,round_is_fight)")==1
assert projected.count("fn source_armed_entry_with_context(")==1
assert projected.count("fn transition_context_preserves_unknown_enemy_and_round_predicates()")==1
assert projected.count("c.native_selected_attack_entry=Some((action,entry));")==4
down_entry=projected[projected.index("fn source_down_selected("):projected.index("fn source_titan_giant_sword(")]
assert "let [row]=source_weapon_template_table().moves.get(name)?.as_slice()else{return None};" in down_entry
assert "source_ordinary_entry_for_order(a,&mut target,lib,name,clip,b,round,row.order)?" in down_entry
assert "source_selected_down_regular_allowed(" in down_entry
assert "joint_selected&&round==Some(true)&&b.is_some()" in down_entry
assert "source_ordinary_regular_target(source_weapon_template_table(),name,clip)" in down_entry
assert "physics::weapon_shift_ready(&target,lib)" in down_entry
assert projected.count("fn selected_regular_down_entry_matches_original_interval_predicates()")==1
assert down_entry.index("c.native_selected_attack_entry=Some((action,entry));")<down_entry.index("c.native_selected_ordinary_attack=Some(action);")
assert "SourceJointAttack::Down(down)=>source_down_selected(c,a,b,round_is_fight,lib,down,true)" in projected
assert "selected Down transition handoff" in projected
perk_entry=projected[projected.index("fn source_player_other_advanced("):projected.index("fn source_player_sweep(")]
assert "source_ordinary_entry_for_order(a,&mut target,lib,name,clip,b,round,row.order)?" in perk_entry
assert "source_selected_perk_regular_allowed(" in perk_entry
assert "source_selected_perk_restart_allowed(selected,regular,admitted," in projected
assert "selected.is_some()&&round==Some(true)&&b.is_some()" in perk_entry
assert projected.count("fn selected_regular_perk_transition_matches_source_key_and_direction()")==1
assert "candidates.contains(&winner)" in perk_entry
assert "physics::weapon_shift_ready(&target,lib)" in perk_entry
assert projected.count("fn selected_regular_perk_repeat_follows_original_unlocked_predicate()")==1
assert "let [row]=source_weapon_template_table().moves.get(name)?.as_slice()else{return None};" in perk_entry
assert perk_entry.index("c.native_selected_attack_entry=Some((action,entry));")<perk_entry.index("c.native_selected_ordinary_attack=Some(action);")
assert "held perk input retained a stale transition" in projected
assert projected.count("c.native_selected_attack_entry=Some((Move::DoubleSweep,entry));")==1
assert projected.count("c.native_selected_attack_entry=None;")==3
shared=projected[projected.index("fn player_control_gameplay("):projected.index("fn shared_practice_attack_binding(")]
assert "c.native_selected_attack_entry=None;" in shared
assert "player_control_with_pending_projectiles(c,a,enemy,Some(true),lib)" in shared
assert projected.count("source_armed_entry_for_order(a,action,lib,b,round,Some(order),selected,local_semi)?")==1
assert projected.count("source_armed_entry_for_order(a,desired,lib,b,round,None,false,false)")==1
assert projected.count("fn selected_weapon_semi_chain_requires_distinct_identity_and_original_interval()")==1
assert "source_selected_weapon_regular_chain(verified,regular,same_source,local_semi,locks)" in projected
assert "let regular=entry.is_none()&&order.is_some_and(|order|" in projected
assert "source_selected_ordinary_transition_target(source_weapon_template_table(),&name,clip,order)" in projected
assert projected.count("fn selected_weapon_ordinary_entry_keeps_exact_order_and_inactive_override()")==1
assert "blocks.conditions.iter().any(source_condition_has_local_semi)" in projected
assert projected.count("fn selected_weapon_regular_repeat_requires_exact_admission_and_unlocked_state()")==1
assert ".find(|r|source_selected_animated_probe(r,order))" in projected
assert "selected&&order.is_some()&&round==Some(true)&&b.is_some()" in projected
assert "let entry=if source_weapon_transition_action(action)||!a.anim.action.free(){" in projected
assert "if !source_weapon_entry_allowed(a.anim.action.free(),repeated,locks,entry.is_some()){return None}" in projected
assert projected.count("fn weapon_entry_checks_native_intervals_even_when_host_action_is_free()")==1
assert projected.count("fn source_ordinary_entry_for_order(")==1
assert projected.count("source_ordinary_entry_for_order(a,&mut actor,lib,name,clip,b,round,order)?")==1
ordinary_selected=projected[projected.index("fn source_live_ordinary_attack_at("):projected.index("fn source_ordinary_entry_for_order(")]
assert "source_selected_weapon_regular_repeat(verified,regular,repeated,locks)" in ordinary_selected
assert "source_selected_weapon_regular_chain(verified,regular,same_source,local_semi,locks)" in ordinary_selected
assert "verified&&action!=Move::AxeKick" in ordinary_selected
assert "physics::weapon_shift_ready(&actor,lib)" in ordinary_selected
assert projected.count("fn repeated_ordinary_entry_cannot_restart_without_authored_window()")==1
ordinary_entry=projected[projected.index("fn source_ordinary_entry_for_order("):projected.index("fn source_live_mapped_weapon_action(",projected.index("fn source_ordinary_entry_for_order("))]
assert "source_weapon_transition_entry_for_order(source_weapon_template_table(),a,name,clip,b,round,Some(lib),Some(order))?" in ordinary_entry
assert ordinary_entry.index("source_weapon_entry_allowed(")<ordinary_entry.index("entry.resolve_frame(")<ordinary_entry.index("target.anim.begin_source(w)")<ordinary_entry.index("physics::weapon_shift_ready(target,lib)")

assert projected.count("fn selected_transition_order_disambiguates_same_name_rows()")==1
assert projected.count("RF_ARMED_SEQUENCE_MAX")==1
assert projected.count("Some(source_double_sweep_early_window(a,lib)?)")==1
double_entry=projected[projected.index("fn source_player_double_sweep_selected("):projected.index("fn source_other_advanced_regular_target(")]
assert "source_selected_double_sweep_regular(&state)" in double_entry
assert "physics::double_sweep_shift_ready(&target,lib)" in double_entry
assert "if target.anim.action==Move::DoubleSweep{target.anim.set(Move::Idle);}" in double_entry
assert projected.count("fn selected_double_sweep_regular_entry_matches_perk_and_transition()")==1
assert projected.count("held input retained stale transition")==1
assert "pub(crate) native_selected_attack_entry:Option<(Move,Option<crate::combat_timing::Window>)>" in source
print("RF_ORDINARY_KICK_PHYSICAL_SELECTOR_PREFLIGHT_PASS")

# itu_spin_core is not applied to the horizontal_dash_core fixture above.
# Exercise its actual transform independently with all three required anchors.
spin=input_transform("apply_original_training_switch.py","itu_spin_core")
spin_probe=spin("fn animate(a:&mut Actor,desired:Move,lib:&Library){\n"
    "animate(a,pa,&lib);animate(b,pb,&lib);\n"
    "let action=if a.anim.action.free(){desired}else{Move::Idle};")
assert spin_probe.count("let ordinary_selected=c.native_selected_ordinary_attack==Some(pa);")==1
assert "source_live_mixed_joint_maxima(&c,a,b" not in spin_probe
assert "source_live_ordinary_attack(&c,a,&lib)" not in spin_probe
assert spin_probe.count("c.native_selected_attack_entry.take()")==1
assert "animate_player_with_movement_ack(&mut c,a,pa,&lib,reaction_b,ordinary_selected,selected_entry)" in spin_probe
# Verify the shared wrapper actually delegates to the original animator,
# then acknowledges its result; never replace the runtime transition check.
ack_wrapper=projected[projected.index("fn animate_player_with_movement_ack("):projected.index("fn acknowledge_movement_attack(")]
assert ack_wrapper.count("animate_with_transition_context(a,desired,lib,enemy_reaction,ordinary_selected,entry);")==1
assert ack_wrapper.index("animate_with_transition_context(")<ack_wrapper.index("acknowledge_movement_attack(c,a,before,before_tick);")
assert "let before=a.anim.action;let before_tick=a.anim.tick;" in ack_wrapper
assert "animate_player_with_movement_ack(c,a,desired,lib,None,ordinary_selected,entry)" in (P/"apply_original_training_switch.py").read_text(encoding="utf-8")
# Inspect the actual animation transform: it consumes the winner, not XML.
wall=input_transform("apply_original_training_switch.py","wall_intervals_core")
# The transform has two melee detection anchors in addition to the animator.
wall_probe=wall("let desired=crate::equipment::resolve(a,desired);\n"
    "}else if a.anim.action.free()&&crate::combat_timing::may_change_free_move(a,desired){a.anim.set(desired);}\n"
    "let ab=combat::detect(a,b);\nlet ba=combat::detect(b,a);")
assert wall_probe.count("source_start_armed_entry(a,desired,entry);")==1
entry_reset=projected[projected.index("pub(crate) fn source_start_armed_entry("):projected.index("fn source_live_mapped_weapon_action_at(")]
assert entry_reset.count("physics::invalidate_weapon_restart(a);")==1
assert entry_reset.index("physics::invalidate_weapon_restart(a);")<entry_reset.index("a.anim=Animator{action:desired,tick:0,connected:false,hit_mask:0,clock:None};")<entry_reset.index("a.anim.begin_source(w);")
assert "if desired==a.anim.action&&entry.is_none(){return}" in entry_reset
assert "a.anim.set(Move::Idle)" not in entry_reset
for reevaluation in ("source_armed_entry_for_order(", "source_armed_entry_with_context(", "source_axe_entry(", "source_double_sweep_early_window(", "source_ordinary_interruptible(", "source_double_sweep_interruptible("):
    assert reevaluation not in wall_probe, reevaluation
assert "selected_entry.filter(|(action,_)|ordinary_selected&&*action==desired)" in wall_probe
print("RF_SELECTED_ACTION_HANDOFF_PREFLIGHT_PASS")
