#!/usr/bin/env python3
"""Wire the requested endless sparring policy into the real combat loop.

This is a scoped user-requested gameplay rule, not a claim that the
original DojoScene death handler has been fully decoded. The current
Training action still enters the existing fight view. No bag substitution.
"""
import os,re,sys,ast,json
from pathlib import Path

def rep(s,a,b):
    if s.count(a)!=1:raise RuntimeError(f"Expected one anchor, found {s.count(a)}: {a[:150]}")
    return s.replace(a,b,1)

def core(s):
    s=rep(s,"pub dummy:bool,","pub dummy:bool,pub training_immortal:bool,")
    s=rep(s,"dummy:false,","dummy:false,training_immortal:false,")
    s=rep(s,"#[derive(Resource)]pub struct Fight{",
        """impl Actor{
    pub(crate) fn keep_training_alive(&mut self){
        self.hp=crate::original_training_tick::keep_alive(self.training_immortal,self.hp);
    }
}
#[derive(Resource)]pub struct Fight{""")
    s=rep(s,"fn ensure_ko(a:&mut Actor,lib:&Library){",
        "fn ensure_ko(a:&mut Actor,lib:&Library){\n a.keep_training_alive();")
    s=rep(s," if !session.active(){return}",
        """ if !session.active(){return}
 let endless=f.actors.iter().all(|a|a.training_immortal);
 for a in &mut f.actors{a.keep_training_alive();}""")
    s=rep(s,"f.remaining=f.remaining.saturating_sub(1);",
        "if !endless{f.remaining=f.remaining.saturating_sub(1);}")
    s=rep(s,"throw_damage(a,b,&mut seed);throw_damage(b,a,&mut seed);",
        "throw_damage(a,b,&mut seed);a.keep_training_alive();b.keep_training_alive();throw_damage(b,a,&mut seed);a.keep_training_alive();b.keep_training_alive();")
    s=rep(s,"crate::boss191::pair_tick(ff,&lib);",
        "crate::boss191::pair_tick(ff,&lib);for a in &mut ff.actors{a.keep_training_alive();}")
    # Reactions, damage modifiers and audio/VFX execute as before. A health
    # floor is also enforced at the other event boundaries and KO gate.
    s=rep(s,"let _=(a,b);if let Some(kind)=impact",
        "a.keep_training_alive();b.keep_training_alive();let _=(a,b);if let Some(kind)=impact")
    s=rep(s,"if !first{crate::special::tick(&mut f,&mut c,&lib);}",
        "for a in &mut f.actors{a.keep_training_alive();}if !first{crate::special::tick(&mut f,&mut c,&lib);}") if "if !first{crate::special::tick(&mut f,&mut c,&lib);}" in s else rep(s,"crate::special::tick(&mut f,&mut c,&lib);","for a in &mut f.actors{a.keep_training_alive();}crate::special::tick(&mut f,&mut c,&lib);")
    s=rep(s,"if ((ah<=0.||bh<=0.)&&f.boss191.pair.is_none())||f.remaining==0{",
        "if !endless&&(((ah<=0.||bh<=0.)&&f.boss191.pair.is_none())||f.remaining==0){")
    return s+r'''
#[cfg(test)]
mod endless_dojo_runtime_tests{
 use super::*;
 #[test]fn actor_health_floor_is_opt_in(){
    let mut f=Fight::default();
    assert!(f.actors.iter().all(|a|!a.training_immortal));
    f.actors[0].hp=0.;f.actors[0].keep_training_alive();
    assert_eq!(f.actors[0].hp,0.);
    for a in &mut f.actors{a.training_immortal=true;a.hp=0.;a.keep_training_alive();assert_eq!(a.hp,1.);}
    assert_eq!(f.actors[0].anim.action,Move::Idle);
 }
}
'''

def damage(s):
    # Anchor to the actual existing confirmed-hit dispatch, after it has
    # executed but before remaining downstream charge/style/reaction logic.
    pattern=r"(let result=crate::enchant::confirmed_body_hit\([^;\n]+\);)"
    s,n=re.subn(pattern,r"\1a.keep_training_alive();b.keep_training_alive();",s)
    if n!=1:raise RuntimeError(f"Expected one confirmed hit, found {n}")
    return s

def campaign(s):
    s=rep(s,"s.screen=Screen::Fight;s.dirty=true;s.notice=crate::equipment::note(&f.actors[0]);",
        """let endless=crate::original_training_tick::endless_training(s.stage,&s.mode);
    for a in &mut f.actors{a.training_immortal=endless;a.keep_training_alive();}
    if endless{f.actors[1].dummy=false;f.vs_left=0;f.start_banner=false;f.cinematic.intro_age=None;}
    s.screen=Screen::Fight;s.dirty=true;s.notice=crate::equipment::note(&f.actors[0]);""")
    s=rep(s,"if !s.active()||!f.ended||f.result_delay>0{return}",
        "if !s.active()||f.actors.iter().all(|a|a.training_immortal)||!f.ended||f.result_delay>0{return}")
    return s

def ui(s):
    native='let next=original_round_timer::display(f.remaining);if t.0!=next{t.0=next;}'
    if native in s:
        s=rep(s,native,'let next=if f.actors.iter().all(|a|a.training_immortal){String::new()}else{original_round_timer::display(f.remaining)};if t.0!=next{t.0=next;}')
    else:
        # Keep the older post-VS source preflight supported.
        s=rep(s,'**t=format!("{:02}",f.remaining.div_ceil(60));',
            '**t=if f.actors.iter().all(|a|a.training_immortal){String::new()}else{format!("{:02}",f.remaining.div_ceil(60))};')
    s=rep(s,"let visible=m.1<count;",
        "let visible=!crate::original_training_tick::endless_training(s.stage,&s.mode)&&m.1<count;")
    return s

PATCH={"src/core.rs":core,"src/damage.rs":damage,"src/campaign.rs":campaign,"src/ui.rs":ui}
def apply(root):
    # Validate all transformations before writing any file.
    out={name:fn((root/name).read_text(encoding="utf-8")) for name,fn in PATCH.items()}
    for name,value in out.items():(root/name).write_text(value,encoding="utf-8")
    print("Endless training policy wired to actual combat, damage, session and HUD")

def preflight():
    # The VS overlay contains the complete verified post-60Hz source files.
    # This checks the anchor transformations on that known intermediate
    # source, not a claim of full patched game compilation.
    path=Path(__file__).with_name("apply_vs_boss.py")
    tree=ast.parse(path.read_text(encoding="utf-8"))
    data=None
    for node in tree.body:
        if isinstance(node,ast.Assign) and any(isinstance(t,ast.Name) and t.id=="PATCHES" for t in node.targets):
            data=json.loads(ast.literal_eval(node.value.args[0]))
    assert data is not None
    for name,fn in PATCH.items():
        old=data[name]["content"];new=fn(old)
        assert old!=new,name
    print("Endless dojo anchor preflight passed against full post-VS source")

if __name__=="__main__":
    if "--preflight" in sys.argv:preflight()
    else:apply(Path(os.environ.get("PROJECT_DIR",".")).resolve())
