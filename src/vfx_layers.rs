//! Cosmetic layer and emitter recipes based on related original atlas artwork.
//! Timing, placement, material tint and motion are reconstructed, not Unity data.
//! A deterministic analytic clock means no accumulating particles or gameplay RNG.
use serde::Deserialize;
use std::{collections::BTreeMap,sync::OnceLock};

#[derive(Clone,Copy,Debug,Deserialize,PartialEq,Eq)]
#[serde(rename_all="snake_case")]
pub(crate) enum Mode { Overlay, Emitter }
#[derive(Debug,Deserialize)]
pub(crate) struct Layer {
    pub sequence:String, pub mode:Mode, pub scale:f32, pub z:f32,
    pub opacity:f32, pub offset:[f32;2], pub tint:[f32;3],
    pub count:usize, pub period:f32, pub life:f32, pub spread:[f32;2],
    pub velocity:[f32;2], pub gravity:f32, pub growth:[f32;2],
}
#[derive(Clone,Copy,Debug,PartialEq)]
pub(crate) struct Sample { pub ticks:f32, pub repeat:bool, pub offset:[f32;2], pub scale:f32, pub opacity:f32 }

pub(crate) fn recipes()->&'static BTreeMap<String,Vec<Layer>> {
    static DB:OnceLock<BTreeMap<String,Vec<Layer>>>=OnceLock::new();
    DB.get_or_init(|| serde_json::from_str(include_str!("../assets/data/vfx_layers_preview19.json")).expect("layered VFX recipes"))
}
fn noise(mut n:u32)->f32 {
    n=n.wrapping_add(0x9e3779b9);n^=n>>16;n=n.wrapping_mul(0x7feb352d);n^=n>>15;n=n.wrapping_mul(0x846ca68b);n^=n>>16;
    (n>>8) as f32 / 16777216.
}
/// All velocities and offsets are expressed relative to the primary visual size.
/// The result is independent of render FPS and never persists between frames.
pub(crate) fn evaluate(layer:&Layer,index:usize,ticks:f32,repeat:bool,parent_ticks:f32,child_ticks:f32)->Option<Sample>{
    if !ticks.is_finite()||ticks<0.||parent_ticks<=0.||child_ticks<=0.||index>=layer.count.min(12){return None;}
    if layer.mode==Mode::Overlay {
        let t=if repeat{ticks}else{(ticks/parent_ticks).clamp(0.,1.)*child_ticks};
        return Some(Sample{ticks:t,repeat,offset:layer.offset,scale:layer.scale,opacity:layer.opacity.clamp(0.,1.)});
    }
    let period=layer.period.max(1.);let life=layer.life.clamp(1.,period);
    let first=period*index as f32/layer.count.max(1) as f32;
    let elapsed=ticks-first;
    if elapsed<0.{return None;}
    let cycle=if repeat{(elapsed/period).floor()}else{0.};
    let age=elapsed-cycle*period;
    if age>=life{return None;}
    let seed=(index as u32).wrapping_mul(131).wrapping_add((cycle as u32).wrapping_mul(977));
    let x=noise(seed)-0.5;let y=noise(seed.wrapping_add(19))-0.5;
    let seconds=age/120.;let p=(age/life).clamp(0.,1.);
    let fade=(p*8.).min(1.)*((1.-p)*4.).min(1.);
    Some(Sample{ticks:p*child_ticks,repeat:false,
        offset:[layer.offset[0]+x*layer.spread[0]+(layer.velocity[0]+x*0.18)*seconds,
            layer.offset[1]+y*layer.spread[1]+layer.velocity[1]*seconds+0.5*layer.gravity*seconds*seconds],
        scale:layer.scale*(layer.growth[0]+(layer.growth[1]-layer.growth[0])*p),opacity:(layer.opacity*fade).clamp(0.,1.)})
}
#[cfg(test)]
mod tests {
    use super::*;
    #[test]fn exact_source_recipe_counts(){
        let db=recipes();assert_eq!(db.len(),11);assert_eq!(db.values().flatten().filter(|l|l.mode==Mode::Emitter).count(),3);
        assert_eq!(db.values().flatten().filter(|l|l.mode==Mode::Overlay).count(),9);
    }
    #[test]fn emitter_has_finite_lifetime_and_is_deterministic(){
        let layer=&recipes()["mgc_death_aura_idle"][0];
        assert!(evaluate(layer,1,0.,true,60.,48.).is_none());
        assert!(evaluate(layer,0,85.,false,120.,48.).is_none());
        assert!(evaluate(layer,0,96.,true,120.,48.).is_some());
        for t in 0..480 { for i in 0..layer.count {
            let a=evaluate(layer,i,t as f32,true,60.,48.);
            let b=evaluate(layer,i,t as f32,true,60.,48.);assert_eq!(a,b);
            if let Some(s)=a {assert!(s.offset.iter().all(|n|n.is_finite()));assert!((0. ..=1.).contains(&s.opacity));assert!(s.scale>0.);}
        }}
        assert!(evaluate(layer,0,f32::NAN,true,60.,48.).is_none());
    }
    #[test]fn one_shot_layers_finish_together(){
        let layer=&recipes()["mgc_magic_energy_ball1_end"][0];
        assert_eq!(evaluate(layer,0,30.,false,60.,56.).unwrap().ticks,28.);
        assert_eq!(evaluate(layer,0,80.,false,60.,56.).unwrap().ticks,56.);
        assert_eq!(evaluate(layer,0,80.,true,60.,56.).unwrap().ticks,80.);
    }
}
