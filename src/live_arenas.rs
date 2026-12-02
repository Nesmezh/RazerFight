//! Data-driven arena rendering. Original XML parameters/texture rectangles;
//! clock, easing, particle emissions and frame sequencing are reconstructed.
//! Shared cinematic camera; one arena's handles/entities live at a time.
use bevy::{prelude::*,render::view::NoFrustumCulling};
use serde::Deserialize;
use std::collections::BTreeMap;
use crate::{arena::Arenas, assets::Library, campaign::Session, content::Content, rendering::Backdrop};

#[derive(Deserialize, Debug)]
struct Curve { offset: f32, points: Vec<[f32; 3]> }
impl Curve {
    fn sample(&self, seconds: f32, default: f32) -> f32 {
        if self.points.is_empty() { return default; }
        let period: f32 = self.points.iter().map(|p| p[0].max(0.)).sum();
        if period <= 0.000001 { return self.points[0][1]; }
        // Period is interpreted as seconds and Offset as source 60Hz ticks.
        let mut t = (seconds + self.offset / 60.).rem_euclid(period);
        let mut prev = self.points.last().unwrap()[1];
        for &[duration, value, ease] in &self.points {
            if duration > 0. && t < duration {
                let a = (t / duration).clamp(0., 1.);
                let a = if ease < 0. { a*a } else if ease > 0. { 1.-(1.-a)*(1.-a) } else { a };
                return prev + (value-prev)*a;
            }
            t -= duration.max(0.);
            prev = value;
        }
        prev
    }
}
#[derive(Deserialize, Debug)]
struct Trigger { parent: usize, event: String }
#[derive(Deserialize, Debug)]
struct Object {
    name: String, tag: String, layer: usize, index: usize, factor: f32, front: bool,
    x: f32, y: f32, w: f32, h: f32, color: [f32; 3], flip_x: bool, flip_y: bool,
    file: Option<String>, frames: Vec<[f32;4]>,
    #[serde(default)] curves: BTreeMap<String, Curve>,
    #[serde(default)] velocity: [f32;2],
    #[serde(default)] wrap_x: Option<[f32;2]>,
    #[serde(default)] wrap_y: Option<[f32;2]>,
    #[serde(default="default_frame_speed")] frame_speed: f32,
    #[serde(default)] frame_offset: f32,
    #[serde(default)] pause: f32,
    #[serde(default)] hide_paused: bool,
    #[serde(default)] frame_start: usize,
    #[serde(default)] kind: Option<String>,
    #[serde(default)] standalone_overlay: bool,
    #[serde(default)] trigger: Option<Trigger>,
    #[serde(default)] masked_inside: bool,
    #[serde(default)] atlas_size: Option<[f32;2]>,
    #[serde(skip)] original_additive: bool,
    #[serde(skip)] controller: Option<ParticleController>,
}
fn default_frame_speed()->f32{3.}
impl Object {
    fn emitter(&self) -> bool { self.kind.is_some() }
    fn particle_count(&self)->usize { self.controller.as_ref().map_or_else(||count(self.kind.as_deref().unwrap_or("dust")), |p| ((p.rate*p.life[1]).ceil() as usize).min(p.max_particles).max(1)) }
    fn curve(&self, n: &str, seconds: f32, default: f32) -> f32 {
        self.curves.get(n).map_or(default, |c| c.sample(seconds, default))
    }
    fn depth(&self, count: usize, order: usize) -> f32 {
        // Entire backdrop before fighters (z=1,2), entire foreground after battle VFX.
        let fraction = order as f32 / (count.max(1) as f32 + 1.);
        if self.front { 6. + fraction } else { -8. + 4.*fraction }
    }
}
#[derive(Deserialize, Debug)]
struct Mask { x:f32,y:f32,w:f32,h:f32,factor:f32,size:[f32;2],rects:Vec<[f32;4]> }
#[derive(Deserialize, Debug)]
struct Arena { color: [f32;3], width: f32, height: f32, floor: f32, layered: bool, objects: Vec<Object>, #[serde(default)] nested_effects: Vec<Object>, #[serde(default)] mask: Option<Mask> }
#[derive(Resource)]
pub struct LiveArenas(BTreeMap<String,Arena>);
#[derive(Deserialize)]
struct OriginalParticleMaterial { mode: String, file: String, size: [f32;2], tint: [f32;4] }
#[derive(Deserialize,Debug,Clone)]
struct SourceCurve { mode:u8, max:f32, min:f32, max_keys:Vec<[f32;7]>, min_keys:Vec<[f32;7]> }
fn mix(a:f32,b:f32,t:f32)->f32{a+(b-a)*t}
fn range(v:[f32;2],t:f32)->f32{mix(v[0],v[1],t)}
impl SourceCurve {
    fn keys(keys:&[[f32;7]],t:f32)->f32 {
        let Some(first)=keys.first() else{return 1.}; if t<=first[0]{return first[1];}
        for k in keys.windows(2){let (a,b)=(k[0],k[1]);if t<=b[0]{let dt=b[0]-a[0];if dt<=0.{return b[1];}let x=(t-a[0])/dt;let x2=x*x;let x3=x2*x;return (2.*x3-3.*x2+1.)*a[1]+(x3-2.*x2+x)*dt*a[3]+(-2.*x3+3.*x2)*b[1]+(x3-x2)*dt*b[2];}}
        keys.last().unwrap()[1]
    }
    fn sample(&self,t:f32,r:f32)->f32{match self.mode{0=>self.max,1=>self.max*Self::keys(&self.max_keys,t),2=>mix(self.min*Self::keys(&self.min_keys,t),self.max*Self::keys(&self.max_keys,t),r),_=>mix(self.min,self.max,r)}}
    // Integral from normalized age zero to t; constant extrapolation and
    // exact cubic Hermite primitive for the recovered unweighted keys.
    fn keys_integral(keys:&[[f32;7]],t:f32)->f32 {
        let t=t.clamp(0.,1.);
        let Some(first)=keys.first() else{return t;};
        let mut sum=first[1]*t.min(first[0].max(0.));
        for k in keys.windows(2){
            let (a,b)=(k[0],k[1]);let dt=b[0]-a[0];
            if dt<=0.||t<=a[0]{continue;}
            let x=((t-a[0])/dt).clamp(0.,1.);let x2=x*x;let x3=x2*x;let x4=x3*x;
            sum+=dt*((0.5*x4-x3+x)*a[1]+(0.25*x4-2./3.*x3+0.5*x2)*dt*a[3]+(-0.5*x4+x3)*b[1]+(0.25*x4-x3/3.)*dt*b[2]);
        }
        let last=keys.last().unwrap();sum+last[1]*(t-last[0]).max(0.)
    }
    fn integral(&self,t:f32,r:f32)->f32{
        let t=t.clamp(0.,1.);
        match self.mode{0=>self.max*t,1=>self.max*Self::keys_integral(&self.max_keys,t),2=>mix(self.min*Self::keys_integral(&self.min_keys,t),self.max*Self::keys_integral(&self.max_keys,t),r),_=>mix(self.min,self.max,r)*t}
    }

}
#[derive(Deserialize,Debug,Clone)]
struct SourceGradient { mode:u8,rgb:Vec<[f32;4]>,alpha:Vec<[f32;2]> }
fn gradient_channel<const N:usize>(keys:&[[f32;N]],channel:usize,t:f32,fixed:bool)->f32{
    let Some(first)=keys.first() else{return 1.};if t<=first[0]{return first[channel];}
    for k in keys.windows(2){let (a,b)=(k[0],k[1]);if t<=b[0]{return if fixed||b[0]<=a[0]{b[channel]}else{mix(a[channel],b[channel],(t-a[0])/(b[0]-a[0]))};}}
    keys.last().unwrap()[channel]
}
impl SourceGradient { fn sample(&self,t:f32)->[f32;4]{let fixed=self.mode==1;[gradient_channel(&self.rgb,1,t,fixed),gradient_channel(&self.rgb,2,t,fixed),gradient_channel(&self.rgb,3,t,fixed),gradient_channel(&self.alpha,1,t,fixed)]} }
#[derive(Deserialize,Debug,Clone)]
struct SourceParticleMotion {
    velocity_enabled:bool,linear:[SourceCurve;3],size_enabled:bool,size_curve:SourceCurve,
    rotation_enabled:bool,rotation_curve:SourceCurve,start_speed:SourceCurve,start_size:SourceCurve,start_rotation:SourceCurve,gravity:SourceCurve,
}
// Spatial module fields recovered from the original stripped components.
// Value-noise and the Unity-to-2D projection are reconstructed, not native Shuriken.
#[derive(Deserialize,Debug,Clone)]
struct SourceNoise {
    enabled:bool,separate_axes:bool,frequency:f32,damping:bool,octaves:u32,multiplier:f32,scale_factor:f32,
    strength:[SourceCurve;3],scroll:SourceCurve,amounts:[SourceCurve;3],
}
#[derive(Deserialize,Debug,Clone)]
struct SourceSpatial {
    shape_type:u32,shape_position:[f32;3],shape_scale:[f32;3],force_enabled:bool,force:[SourceCurve;3],noise:SourceNoise,
}
fn smooth_noise(seed:u32,x:f32)->f32 {
    let cell=x.floor();let u=x-cell;let w=u*u*(3.-2.*u);
    let key=seed.wrapping_add((cell as i32 as u32).wrapping_mul(0x9e3779b9));
    mix(random(key)*2.-1.,random(key.wrapping_add(0x9e3779b9))*2.-1.,w)
}
impl SourceNoise {
    fn displacement(&self,age:f32,life:f32,seed:u32)->Vec3 {
        if !self.enabled{return Vec3::ZERO;}
        let t=(age/life).clamp(0.,1.);
        let r=|n:u32|random(seed.wrapping_add(n));
        let scroll=self.scroll.integral(t,r(211))*life;
        let mut out=[0.;3];
        for (axis,value) in out.iter_mut().enumerate(){
            let mut sum=0.;let mut weight=0.;let mut amp=1.;let mut freq=self.frequency.max(0.001);
            let channel=seed.wrapping_add((axis as u32+1).wrapping_mul(0x85ebca6b));
            for i in 0..self.octaves.clamp(1,4){
                let key=channel.wrapping_add(i.wrapping_mul(0xc2b2ae35));
                let origin=r(220+axis as u32)*64.;
                sum+=amp*(smooth_noise(key,origin+(age+scroll)*freq)-smooth_noise(key,origin));
                weight+=amp;freq*=self.scale_factor;amp*=self.multiplier;
            }
            let strength=self.strength[if self.separate_axes{axis}else{0}].sample(t,r(230+axis as u32));
            let damping=if self.damping{1./self.frequency.max(0.001)}else{1.};
            *value=sum/weight.max(0.001)*strength*damping*self.amounts[0].sample(t,r(240));
        }
        Vec3::from_array(out)
    }
}
impl SourceSpatial {
    fn birth(&self,seed:u32)->Vec3 {
        let r=|n:u32|random(seed.wrapping_add(n));
        let extent=Vec3::from_array(self.shape_scale);
        let mut unit=Vec3::new(r(31)-0.5,r(37)-0.5,r(38)-0.5);
        if self.shape_type==15{unit.z=0.;}
        Vec3::from_array(self.shape_position)+unit*extent
    }
    fn position(&self,m:&SourceParticleMotion,age:f32,life:f32,birth_phase:f32,seed:u32)->Vec3{
        let r=|n:u32|random(seed.wrapping_add(n));let phase=(age/life).clamp(0.,1.);
        // Box/rectangle use forward (+Z) start direction in the local model.
        // No guessed horizontal drift or sinusoidal sway on a disabled module.
        let mut pos=self.birth(seed)+Vec3::Z*m.start_speed.sample(birth_phase,r(17))*age;
        if m.velocity_enabled{
            pos+=Vec3::new(m.linear[0].integral(phase,r(81)),m.linear[1].integral(phase,r(82)),m.linear[2].integral(phase,r(83)))*life;
        }
        if self.force_enabled{
            // Every enabled source force has constant or two-constant mode.
            let a=Vec3::new(self.force[0].sample(phase,r(181)),self.force[1].sample(phase,r(182)),self.force[2].sample(phase,r(183)));
            pos+=a*(0.5*age*age);
        }
        pos.y-=0.5*m.gravity.sample(birth_phase,r(28))*9.81*age*age;
        pos+self.noise.displacement(age,life,seed)
    }
}
#[derive(Deserialize,Debug,Clone)]
struct ParticleController {
    #[serde(skip)] motion:Option<SourceParticleMotion>,
    #[serde(skip)] spatial:Option<SourceSpatial>,
    file:String,texture_size:[f32;2],additive:bool,life:[f32;2],size:[f32;2],speed:[f32;2],rotation:[f32;2],gravity:[f32;2],rate:f32,max_particles:usize,spread:[f32;2],lifetime_curve:SourceCurve,duration:f32,start_color:[f32;4],color_over:Option<SourceGradient>,angular_speed:[f32;2],size_over:Option<SourceCurve>,simulation_speed:f32,
}
impl LiveArenas {
    pub fn load()->Self{
        let mut arenas:BTreeMap<String,Arena>=serde_json::from_str(include_str!("../assets/data/live_arenas.json")).expect("live arena database");
        let profiles:BTreeMap<String,OriginalParticleMaterial>=serde_json::from_str(include_str!("../assets/data/materials_preview24.json")).expect("source particle materials");
        let controllers:BTreeMap<String,ParticleController>=serde_json::from_str(include_str!("../assets/data/particles_preview28.json")).expect("recovered particle controllers");
        let motions:BTreeMap<String,SourceParticleMotion>=serde_json::from_str(include_str!("../assets/data/particles_preview29.json")).expect("recovered lifetime motion curves");
        let spatial:BTreeMap<String,SourceSpatial>=serde_json::from_str(include_str!("../assets/data/particles_preview30.json")).expect("recovered spatial modules");
        for a in arenas.values_mut(){
            // Exact source XML class name, with pixel identity checked offline for
            // existing textures. Do not assign by broad categories such as ash.
            for o in &mut a.objects {
                if !o.emitter(){continue;}
                if let Some(p)=controllers.get(&o.name){
                    // Direct renderer -> material -> texture identity takes precedence over old name aliases.
                    o.file=Some(p.file.clone());o.frames=vec![[0.,0.,p.texture_size[0],p.texture_size[1]]];o.atlas_size=Some(p.texture_size);o.original_additive=p.additive;let mut p=p.clone();p.motion=motions.get(&o.name).cloned();p.spatial=spatial.get(&o.name).cloned();o.controller=Some(p);continue;
                }
                let Some(p)=profiles.get(&o.name) else{continue};
                // The two legacy materials have half tint on every channel;
                // original 2 * tint * vertex * texture equals standard alpha.
                if p.mode=="legacy_alpha" && p.tint!=[0.5;4]{continue;}
                if !matches!(p.mode.as_str(),"alpha"|"legacy_alpha"|"additive"){continue;}
                // Keep identical previously imported textures; recover spark art
                // directly from the material texture reference where missing.
                if o.file.is_none(){o.file=Some(p.file.clone());o.frames=vec![[0.,0.,p.size[0],p.size[1]]];o.atlas_size=Some(p.size);}
                o.original_additive=p.mode=="additive";
            }
            a.objects.append(&mut a.nested_effects);
        }
        Self(arenas)
    }
    fn get(&self, key:&str)->Option<&Arena>{self.0.get(key).or_else(||key.strip_suffix("_SE").and_then(|k|self.0.get(k)))}
    pub(crate) fn background_color(&self,key:&str)->Option<Color>{self.get(key).map(|a|Color::srgb(a.color[0],a.color[1],a.color[2]))}
}
#[derive(Component)]
pub struct LivePart { object: Option<usize>, particle: Option<usize>, particle_count:usize, blend: bool, z: f32 }
#[derive(Component)]
pub struct LiveMaskPart { last_camera: Option<f32> }
#[derive(Resource,Default)]
pub struct Scene { key: Option<String>, handles: BTreeMap<String,Handle<Image>>, entities:Vec<Entity>, elapsed:f64, ready:bool }
const PARTICLE_BUDGET:usize=512;
fn count(kind:&str)->usize{match kind{"rain"=>48,"snow"=>32,"leaf"=>18,"smoke"=>7,"ash"=>22,"dust"=>18,"spark"=>14,"star"=>14,_=>8}}
fn wrap(v:f32,range:Option<[f32;2]>)->f32{
    if let Some([a,b])=range{let lo=a.min(b);let hi=a.max(b);if hi-lo>0.00001{return lo+(v-lo).rem_euclid(hi-lo);}}
    v
}
fn seq(o:&Object,seconds:f32)->(usize,usize,f32,bool){
    if o.frames.len()<2{return(0,0,0.,true)}
    let delay=o.frame_speed.max(0.05);let start=o.frame_start.min(o.frames.len()-1);let length=(o.frames.len()-start) as f32*delay;
    let tick=(seconds*60.+o.frame_offset).rem_euclid(length+o.pause.max(0.));
    let paused=tick>=length;
    let f=(start+(tick/delay).floor() as usize).min(o.frames.len()-1);
    let next=if f+1<o.frames.len(){f+1}else if o.pause>0.{f}else{start};
    (f,next,if paused||next==f{0.}else{(tick/delay).fract()},!paused||!o.hide_paused)
}
// Trigger times are derived analytically from source XML instead of accumulating
// render frames. A nested chain never consumes gameplay RNG or changes hitboxes.
fn sequence_ticks(o:&Object)->f32{(o.frames.len().saturating_sub(o.frame_start.min(o.frames.len().saturating_sub(1)))) as f32*o.frame_speed.max(0.05)}
fn fall_ticks(o:&Object)->Option<f32>{let [a,b]=o.wrap_y?;let v=o.velocity[1];if v<0. && (b-a).abs()>0. {Some((b-a).abs()/(-v))}else{None}}
fn object_age(arena:&Arena,i:usize,seconds:f32)->Option<f32>{
    let o=arena.objects.get(i)?;let Some(tr)=&o.trigger else{return Some(seconds)};
    if tr.parent>=i{return None;} // Reject malformed cyclic references.
    let parent=arena.objects.get(tr.parent)?;let t=object_age(arena,tr.parent,seconds)?*60.;
    let ticks=match tr.event.as_str(){
      "end_animation"=>{let length=sequence_ticks(parent);let cycle=length+parent.pause.max(0.);let tick=t+parent.frame_offset;if length<=0.||cycle<=0.||tick<length{return None;}let phase=tick.rem_euclid(cycle);if phase<length{return None;}phase-length},
      "reappear_y"=>{let age=t-fall_ticks(parent)?;if age<0.{return None;}age},
      _=>return None
    };Some(ticks/60.)
}
fn nested_sample(o:&Object,t:f32)->(usize,usize,f32,bool){
    if o.frames.len()<2{return(0,0,0.,fall_ticks(o).is_some_and(|n|t*60.<n));}
    let start=o.frame_start.min(o.frames.len()-1);let delay=o.frame_speed.max(0.05);let tick=t*60.;let n=sequence_ticks(o);
    if tick>=n{return(o.frames.len()-1,o.frames.len()-1,0.,false);}
    let i=(start+(tick/delay).floor() as usize).min(o.frames.len()-1);let j=(i+1).min(o.frames.len()-1);
    (i,j,if i==j{0.}else{(tick/delay).fract()},true)
}
fn rect(o:&Object,index:usize)->Option<Rect>{o.frames.get(index).map(|[a,b,c,d]|Rect::new(*a,*b,*c,*d))}
fn random(seed:u32)->f32{let mut x=seed.wrapping_add(0x9e3779b9);x^=x>>16;x=x.wrapping_mul(0x7feb352d);x^=x>>15;x=x.wrapping_mul(0x846ca68b);x^=x>>16;(x>>8) as f32/16777216.}
fn art(o:&Object,handles:&BTreeMap<String,Handle<Image>>)->Sprite{
    let mut sprite=Sprite{color:Color::srgba(o.color[0],o.color[1],o.color[2],1.),custom_size:Some(Vec2::new(o.w.abs().max(0.01),o.h.abs().max(0.01))),flip_x:o.flip_x^(o.w<0.),flip_y:o.flip_y^(o.h<0.),rect:rect(o,0),..default()};
    if let Some(h)=o.file.as_ref().and_then(|f|handles.get(f)){sprite.image=h.clone();}
    sprite
}
fn move_object(o:&Object,t:f32,camera:f32,y_adjust:f32,z:f32,blend:bool,sprite:&mut Sprite,transform:&mut Transform)->bool{
    let (frame,next,mix,show)=if o.trigger.is_some(){nested_sample(o,t)}else{seq(o,t)};
    sprite.rect=rect(o,if blend{next}else{frame});
    let x=wrap(o.x+o.velocity[0]*t*60.,o.wrap_x)+o.curve("OscillationX",t,0.);
    // XML placement Y is downwards; Speed.Y and ReappearY are in world Y.
    // This convention makes the source -18 waterfall scroll downward.
    let y=if o.trigger.as_ref().is_some_and(|tr|tr.event=="end_animation") {if let Some([a,b])=o.wrap_y{a.max(b)+o.velocity[1]*t*60.}else{-o.y}}else{wrap(-o.y+o.velocity[1]*t*60.,o.wrap_y)}+o.curve("OscillationY",t,0.);
    // Source splash dimensions are fractional atlas-frame scales. Use the
    // largest authored frame as the canvas (including the 1-pixel blanks).
    if o.trigger.is_some() && o.w.abs()<=1. && o.h.abs()<=1. {let mut canvas=Vec2::ONE;for &[a,b,c,d] in &o.frames{canvas=canvas.max(Vec2::new(c-a,d-b));}sprite.custom_size=Some(Vec2::new(canvas.x*o.w.abs(),canvas.y*o.h.abs()));}
    let opacity=(o.curve("Transparency",t,100.)/100.).clamp(0.,1.)*if blend{mix}else{1.-mix};
    sprite.color=Color::srgba(o.color[0],o.color[1],o.color[2],opacity);
    // XML positions have a downward-positive Y axis. Preserve world geometry;
    // floor adjustment aligns the unchanged fighter plane (-174) to arena floor.
    transform.translation=Vec3::new(x-camera*o.factor,y+y_adjust,z);
    transform.rotation=Quat::from_rotation_z(-o.curve("Rotation",t,0.).to_radians());
    show && opacity>0.001
}
// Constant-rate, bounded deterministic slot scheduling. Source lifetimes, sizes,
// colors, and emission rates are recovered; spatial velocity and prewarm are
// reconstructed until the remaining Unity modules can be decoded.
fn particle_slot(p:&ParticleController,i:usize,n:usize,t:f32,seed:u32)->(f32,f32,u32){
    let t=t*p.simulation_speed;
    let rate=p.rate.min(n as f32/p.life[1].max(0.001)).max(0.001);
    let period=n.max(1) as f32/rate;
    let clock=t+period-i as f32/rate;
    let cycle=(clock/period).floor() as i64;
    let age=clock.rem_euclid(period);
    let seed=seed.wrapping_add((cycle as u32).wrapping_mul(0x9e3779b9));
    let phase=((t-age)/p.duration.max(0.001)).rem_euclid(1.);
    let life=p.lifetime_curve.sample(phase,random(seed)).clamp(0.001,p.life[1].max(0.001));
    (age,life,seed)
}
fn source_particle(o:&Object,p:&ParticleController,i:usize,n:usize,t:f32,camera:f32,y_adjust:f32,z:f32,sprite:&mut Sprite,transform:&mut Transform)->bool{
    let seed=(o.layer as u32).wrapping_mul(65537).wrapping_add((o.index as u32).wrapping_mul(257)).wrapping_add(i as u32);
    let (age,life,seed)=particle_slot(p,i,n,t,seed);if age>=life{return false;}
    let phase=age/life;
    let r=|offset:u32|random(seed.wrapping_add(offset));
    let kind=o.kind.as_deref().unwrap_or("dust");
    let drift=match kind{"rain"=>Vec2::new(-120.,0.),"snow"=>Vec2::new(-12.,-70.),"leaf"=>Vec2::new(26.,-25.),"smoke"=>Vec2::new(12.,32.),"ash"=>Vec2::new(24.,16.),"spark"=>Vec2::new(30.,70.),"star"=>Vec2::ZERO,_=>Vec2::new(18.,22.)};
    let birth_phase=((t*p.simulation_speed-age)/p.duration.max(0.001)).rem_euclid(1.);
    let speed=p.motion.as_ref().map_or_else(||range(p.speed,r(17)),|m|m.start_speed.sample(birth_phase,r(17)));
    let mut displacement=if o.name=="water_sparkles"||o.name=="stars"{Vec2::ZERO}else if speed>0.{drift.normalize_or_zero()*speed*age}else{drift*age};
    let mut sway=if kind=="rain"||o.name=="water_sparkles"||o.name=="stars"{0.}else{((age*1.7+r(49)*6.28).sin()-(r(49)*6.28).sin())*10.};
    let mut gravity=-range(p.gravity,r(28)).abs()*9.81;
    let mut angle=-range(p.rotation,r(42))-range(p.angular_speed,r(54))*age;
    let mut size=range(p.size,r(63))*p.size_over.as_ref().map_or(1.,|c|c.sample(phase,r(72))).max(0.);
    if let Some(m)=&p.motion{
        // XML source coordinates have downward-positive Y. This projection is
        // reconstructed for Bevy; Unity emitter orientation is not yet decoded.
        if m.velocity_enabled{
            let vx=m.linear[0].integral(phase,r(81))*life;
            let vy=m.linear[1].integral(phase,r(82))*life;
            displacement=drift.normalize_or_zero()*speed*age+Vec2::new(vx,-vy);
            sway=0.; // do not add invented noise to recovered velocity curves
        }
        gravity=m.gravity.sample(birth_phase,r(28))*9.81;
        angle=-m.start_rotation.sample(birth_phase,r(42));
        if m.rotation_enabled{angle-=m.rotation_curve.integral(phase,r(54))*life;}
        size=m.start_size.sample(birth_phase,r(63));
        if m.size_enabled{size*=m.size_curve.sample(phase,r(72)).max(0.);}
    }
    let (x,y)=if let (Some(spatial),Some(m))=(&p.spatial,&p.motion){
        let local=spatial.position(m,age,life,birth_phase,seed);
        // Keep authored XML layer order: local depth is not a render-layer index.
        (o.x+local.x-camera*o.factor,-o.y+y_adjust-local.y)
    }else{
        (o.x+(r(31)-0.5)*p.spread[0]+displacement.x+sway-camera*o.factor,
         -o.y+y_adjust+(r(37)-0.5)*p.spread[1]+displacement.y+0.5*gravity*age*age)
    };
    transform.translation=Vec3::new(x,y,z);
    transform.rotation=Quat::from_rotation_z(angle+if p.spatial.is_none()&&kind=="rain"{-0.24}else{0.});
    sprite.custom_size=Some(Vec2::splat(size.max(0.01)));sprite.rect=rect(o,0);
    let gradient=p.color_over.as_ref().map_or([1.,1.,1.,1.],|g|g.sample(phase));
    // Short reconstructed edge fade only for controllers without recovered color-over-life.
    let fade=if p.color_over.is_none(){(age/0.05).min(1.)*((life-age)/0.05).min(1.)}else{1.};
    let c=std::array::from_fn::<_,4,_>(|j|(p.start_color[j]*gradient[j]).clamp(0.,1.));
    sprite.color=Color::srgba(c[0],c[1],c[2],c[3]*fade);
    c[3]*fade>0.001&&size>0.
}
/// Analytic cosmetic particles. They do not consume combat RNG or allocate per frame.
/// Source emitter origin/layer/class and original textures are used where available;
/// size/lifetime/velocities below are deliberately local approximations.
fn particle(o:&Object,i:usize,n:usize,t:f32,camera:f32,y_adjust:f32,z:f32,sprite:&mut Sprite,transform:&mut Transform)->bool{
    if let Some(p)=&o.controller{return source_particle(o,p,i,n,t,camera,y_adjust,z,sprite,transform);}
    let kind=o.kind.as_deref().unwrap_or("dust");
    let seed=(o.layer as u32).wrapping_mul(65537).wrapping_add((o.index as u32).wrapping_mul(257)).wrapping_add(i as u32);
    let r=random(seed);let q=random(seed.wrapping_add(17));let s=random(seed.wrapping_add(49));
    let (life,spread,vx,vy,w,h,opacity,color)=match kind{
        "rain"=>(1.1,1400.,-180.,-690.,1.8,28.,0.38,[0.74,0.82,0.89]),
        "snow"=>(9.,1400.,-12.,-70.,3.+5.*q,3.+5.*q,0.75,[1.,1.,1.]),
        "leaf"=>(8.,1000.,26.,-57.,6.+8.*q,6.+8.*q,0.85,[1.,1.,1.]),
        "smoke"=>(8.,100.,12.,32.,60.+85.*q,60.+85.*q,0.25,[0.78,0.78,0.78]),
        "ash"=>(6.,1000.,24.,16.,3.+5.*q,3.+5.*q,0.55,[1.,0.75,0.48]),
        "spark"=>(2.5,110.,30.,70.,3.+4.*q,3.+4.*q,0.8,[1.,0.70,0.28]),
        "star"=>(4.,190.,0.,0.,2.+3.*q,2.+3.*q,0.65,[1.,1.,0.88]),
        _=>(5.,190.,18.,22.,3.+6.*q,3.+6.*q,0.45,[0.88,0.78,0.59])
    };
    let phase=(t/life+r).rem_euclid(1.);let age=phase*life;let fade=(phase*8.).min(1.)*((1.-phase)*5.).min(1.);
    let weather=matches!(kind,"rain"|"snow"|"leaf");let sway=if kind=="rain"{0.}else{(age*1.7+s*6.28).sin()*10.};
    let x=o.x+(q-0.5)*spread+vx*age+sway-camera*o.factor;
    let y=-o.y+y_adjust+vy*age+if weather{0.}else{(s-0.5)*50.};
    transform.translation=Vec3::new(x,y,z);transform.rotation=Quat::from_rotation_z(if kind=="rain"{-0.24}else if kind=="leaf"{age*1.3+s*6.28}else{0.});
    let growth=if kind=="smoke"{0.55+phase}else{1.};
    sprite.custom_size=Some(Vec2::new(w*growth,h*growth));
    if !o.frames.is_empty(){sprite.rect=rect(o,(i+(t*8.) as usize)%o.frames.len());}
    sprite.color=Color::srgba(color[0],color[1],color[2],opacity*fade);true
}

// Clip the textured quad to disjoint rectangles from the original mask alpha.
// This keeps the mask in its own parallax plane. No texture uploads per frame;
// geometry is rebuilt only when the camera center changes.
fn mask_geometry(o:&Object,m:&Mask,camera:f32,y_adjust:f32)->(Vec<[f32;3]>,Vec<[f32;2]>){
    let mut pos=Vec::new();let mut uv=Vec::new();
    let Some([tw,th])=o.atlas_size else{return(pos,uv)};
    let Some(&[ax,ay,bx,by])=o.frames.first() else{return(pos,uv)};
    let w=o.w.abs();let h=o.h.abs();if w<=0.||h<=0.||tw<=0.||th<=0.||m.size[0]<=0.||m.size[1]<=0.{return(pos,uv);}
    let cx=o.x-camera*o.factor;let cy=-o.y+y_adjust;
    let left=cx-w*0.5;let right=cx+w*0.5;let bottom=cy-h*0.5;let top=cy+h*0.5;
    let ml=m.x-camera*m.factor-m.w*0.5;let mt=-m.y+y_adjust+m.h*0.5;
    let flip_x=o.flip_x^(o.w<0.);let flip_y=o.flip_y^(o.h<0.);
    for &[x,y,r,b] in &m.rects{
        let l=left.max(ml+x/m.size[0]*m.w);let rr=right.min(ml+r/m.size[0]*m.w);
        let bot=bottom.max(mt-b/m.size[1]*m.h);let t=top.min(mt-y/m.size[1]*m.h);
        if rr<=l||t<=bot{continue;}
        for (px,py) in [(l,bot),(rr,bot),(rr,t),(l,bot),(rr,t),(l,t)]{
            let u=(px-left)/w;let v=(top-py)/h;
            let u=if flip_x{1.-u}else{u};let v=if flip_y{1.-v}else{v};
            pos.push([px,py,0.]);uv.push([(ax+(bx-ax)*u)/tw,(ay+(by-ay)*v)/th]);
        }
    }
    (pos,uv)
}
pub fn update(mut commands:Commands, mut scene:ResMut<Scene>, db:Res<LiveArenas>, old:Res<Arenas>, session:Res<Session>, content:Res<Content>, lib:Option<Res<Library>>, rig:Res<crate::cinematic::Rig>, time:Res<Time>, server:Res<AssetServer>, mut parts:Query<(&LivePart,&mut Sprite,&mut Transform,&mut Visibility),(Without<Backdrop>,Without<LiveMaskPart>)>, mut masked:Query<(&LivePart,&mut LiveMaskPart,&Mesh2d,&mut Visibility),Without<Backdrop>>, mut meshes:ResMut<Assets<Mesh>>,mut materials:ResMut<Assets<ColorMaterial>>, mut fallback:Query<(&Transform,&mut Visibility),(With<Backdrop>,Without<LivePart>)>){
    let requested=session.arena.as_deref().or_else(||session.stage.and_then(|i|content.fights.get(i)).map(|st|st.location.as_str())).unwrap_or("dojo");
    let key=if session.battle_visible(){Some(requested)}else{None};
    if scene.key.as_deref()!=key {
        for entity in scene.entities.drain(..){commands.entity(entity).despawn();}
        scene.handles.clear();scene.key=key.map(str::to_owned);scene.elapsed=0.;scene.ready=false;
        if let Some(arena)=key.and_then(|k|db.get(k)){
            // Legacy composite remains visible until every required image has loaded.
            // In incomplete arenas only independent emitters/sequences are added;
            // avoid duplicating local pictures already baked into the old background.
            if arena.layered{
                let color=Color::srgb(arena.color[0],arena.color[1],arena.color[2]);
                let entity=commands.spawn((LivePart{object:None,particle:None,particle_count:0,blend:false,z:-10.},crate::dynamic_lighting::EnvironmentReceiver(0.),Sprite{color,custom_size:Some(Vec2::new(arena.width.max(4096.),arena.height.max(2048.))),..default()},Transform::from_xyz(0.,0.,-10.),Visibility::Hidden)).id();scene.entities.push(entity);
            }
            let mut budget=PARTICLE_BUDGET;
            let requested_particles:usize=arena.objects.iter().filter(|o|o.emitter()).map(Object::particle_count).sum();
            for (i,o) in arena.objects.iter().enumerate(){
                if !arena.layered && !o.emitter() && !o.standalone_overlay && !(o.tag=="SimpleEffect" && o.frames.len()>1){continue;}
                if let Some(file)=&o.file{scene.handles.entry(file.clone()).or_insert_with(||server.load(file.clone()));}
                let mut root=i;while let Some(t)=arena.objects[root].trigger.as_ref(){if t.parent>=root{break;}root=t.parent;}
                let root_z=if !arena.layered&&!o.front{-1.+root as f32/(arena.objects.len()+1) as f32}else{o.depth(arena.objects.len(),root)};
                let z=root_z+if o.trigger.is_some(){0.0002+0.0002*(i-root) as f32/(arena.objects.len()+1) as f32}else{0.};
                if o.masked_inside && arena.mask.is_some(){
                    if let Some(texture)=o.file.as_ref().and_then(|f|scene.handles.get(f)){
                        let mesh=meshes.add(crate::rendering::mesh(vec![[0.,0.,0.];3]));
                        let material=materials.add(ColorMaterial{color:Color::srgb(o.color[0],o.color[1],o.color[2]),texture:Some(texture.clone()),..default()});
                        let entity=commands.spawn((LivePart{object:Some(i),particle:None,particle_count:0,blend:false,z},LiveMaskPart{last_camera:None},crate::dynamic_lighting::EnvironmentReceiver(o.factor),Mesh2d(mesh),MeshMaterial2d(material),Transform::from_xyz(0.,0.,z),Visibility::Hidden,NoFrustumCulling)).id();scene.entities.push(entity);
                    }
                    continue;
                }
                let n=if o.emitter(){let desired=o.particle_count();let n=(desired*PARTICLE_BUDGET/requested_particles.max(PARTICLE_BUDGET)).max(1).min(budget);budget-=n;n}else{1};
                for j in 0..n{
                    let entity=commands.spawn((LivePart{object:Some(i),particle:o.emitter().then_some(j),particle_count:n,blend:false,z},art(o,&scene.handles),Transform::from_xyz(0.,0.,z),Visibility::Hidden)).id();scene.entities.push(entity);
                    if o.tag=="Image"&&!o.original_additive{commands.entity(entity).insert(crate::dynamic_lighting::EnvironmentReceiver(o.factor));}
                    if o.original_additive {commands.entity(entity).insert(crate::vfx_materials::OriginalParticleAdditive);}
                    if !o.emitter() && o.frames.len()==1 {
                        if let Some(glow)=crate::vfx_materials::arena_glow(if db.0.contains_key(requested){requested}else{requested.strip_suffix("_SE").unwrap_or(requested)},o.layer,o.index){commands.entity(entity).insert(glow);}
                    }
                    if !o.emitter()&&o.frames.len()>1{let entity=commands.spawn((LivePart{object:Some(i),particle:None,particle_count:0,blend:true,z:z+0.0001},art(o,&scene.handles),Transform::from_xyz(0.,0.,z+0.0001),Visibility::Hidden)).id();scene.entities.push(entity);}
                }
            }
        }
        // New entities are deferred; render after next update. Despawned entities cannot be reused.
        return;
    }
    let Some(arena)=key.and_then(|k|db.get(k))else{return};
    if !scene.ready{scene.ready=scene.handles.values().all(|h|server.is_loaded_with_dependencies(h.id()));}
    if lib.is_none(){return;}
    let camera=rig.center;
    // Preserve scene across pause/resume, freeze cosmetic time while paused.
    if session.active() && scene.ready{scene.elapsed+=f64::from(time.delta_secs());}
    let seconds=scene.elapsed as f32;
    for (transform,mut vis) in &mut fallback{
        let front=transform.translation.z>-2.5;
        *vis=if scene.ready&&arena.layered || (front&&old.find(requested).is_some()){Visibility::Hidden}else{Visibility::Visible};
    }
    let y_adjust=82.-arena.floor;
    for (part,mut state,handle,mut vis) in &mut masked{
        if !scene.ready{*vis=Visibility::Hidden;state.last_camera=None;continue;}
        let (Some(i),Some(mask))=(part.object,arena.mask.as_ref())else{*vis=Visibility::Hidden;continue;};
        let Some(o)=arena.objects.get(i)else{*vis=Visibility::Hidden;continue;};
        if state.last_camera!=Some(camera){
            let (positions,uvs)=mask_geometry(o,mask,camera,y_adjust);
            let show=!positions.is_empty();
            if let Some(mesh)=meshes.get_mut(&handle.0){
                *mesh=crate::rendering::mesh(if show{positions}else{vec![[0.,0.,0.];3]});
                if show{mesh.insert_attribute(Mesh::ATTRIBUTE_UV_0,uvs);}
                *vis=if show{Visibility::Visible}else{Visibility::Hidden};
                state.last_camera=Some(camera);
            }
        }
    }
    let far_base=arena.objects.iter().position(|o|o.tag=="Image"&&!o.front&&o.factor<=0.2&&o.w.abs()>=900.&&o.h.abs()>=450.&&o.velocity==[0.,0.]&&o.file.is_some());
    for (part,mut sprite,mut transform,mut vis) in &mut parts{
        if !scene.ready{*vis=Visibility::Hidden;continue;}
        let show=if let Some(i)=part.object{
            if let (Some(o),Some(age))=(arena.objects.get(i),object_age(arena,i,seconds)){
                if let Some(j)=part.particle{particle(o,j,part.particle_count,age,camera,y_adjust,part.z,&mut sprite,&mut transform)}
                else{move_object(o,age,camera,y_adjust,part.z,part.blend,&mut sprite,&mut transform)}
            }else{false}
        }else{true};
        let scale=if part.object.is_some()&&part.object==far_base&&part.particle.is_none(){sprite.custom_size.map_or(1.,|size|rig.cover(transform.translation.truncate(),size))}else{1.};transform.scale=Vec3::new(scale,scale,1.);
        *vis=if show{Visibility::Visible}else{Visibility::Hidden};
    }
}

#[cfg(test)]
mod tests{
    use super::*;
    #[test]fn wrapping(){assert_eq!(wrap(-11.,Some([-10.,10.])),9.);assert_eq!(wrap(10.,Some([-10.,10.])),-10.);assert_eq!(wrap(5.,Some([4.,4.])),5.);}
    #[test]fn looping_curve(){let c=Curve{offset:0.,points:vec![[1.,10.,0.],[1.,0.,0.]]};assert!((c.sample(0.5,0.)-5.).abs()<1e-5);assert_eq!(c.sample(0.5,0.),c.sample(2.5,0.));}
    #[test]fn database(){let db=LiveArenas::load();assert_eq!(db.0.len(),96);for a in db.0.values(){assert!(a.width>0.&&a.height>0.);for o in &a.objects{assert!(o.factor.is_finite());for [x,y,r,b] in &o.frames{assert!(*x>=0.&&*y>=0.&&r>x&&b>y);}}}}
    #[test]fn cave_chains(){let db=LiveArenas::load();let a=db.get("cave").unwrap();let nested:Vec<_>=a.objects.iter().enumerate().filter(|(_,o)|o.trigger.is_some()).collect();assert_eq!(nested.len(),5);for (i,o) in nested{let tr=o.trigger.as_ref().unwrap();assert!(tr.parent<i);let root=if tr.event=="end_animation"{tr.parent}else{a.objects[tr.parent].trigger.as_ref().unwrap().parent};let p=&a.objects[root];let start=(sequence_ticks(p)-p.frame_offset)/60.;let delay=if tr.event=="reappear_y"{fall_ticks(&a.objects[tr.parent]).unwrap()/60.}else{0.};let t=start+delay+0.001;assert!(object_age(a,i,t).is_some_and(|age|age>=0.&&age<0.002));assert!(object_age(a,i,start+delay-0.01).is_none());assert!(nested_sample(o,0.001).3);}}
    #[test]fn original_mask_geometry(){let db=LiveArenas::load();let a=db.get("dojo_hw22").unwrap();let m=a.mask.as_ref().unwrap();assert_eq!(m.rects.len(),421);let objects:Vec<_>=a.objects.iter().filter(|o|o.masked_inside).collect();assert_eq!(objects.len(),6);for o in objects{for cam in [-520.,-100.,0.,100.,520.]{let (p,uv)=mask_geometry(o,m,cam,82.-a.floor);assert_eq!(p.len(),uv.len());assert_eq!(p.len()%6,0);assert!(p.len()<=m.rects.len()*6);for v in uv{assert!(v.iter().all(|x|x.is_finite()&&*x>=0.&&*x<=1.));}}}}
    #[test]fn source_controller_slots(){let db=LiveArenas::load();let mut bound=0;for a in db.0.values(){for o in &a.objects{if let Some(p)=&o.controller{bound+=1;assert!(o.particle_count()<=p.max_particles);for i in 0..o.particle_count().min(20){for t in [0.,0.125,1.,3.,100.]{let (age,life,_)=particle_slot(p,i,o.particle_count(),t,42);assert!(age.is_finite()&&age>=0.&&life>0.&&life<=p.life[1]+0.0001);}}}}}assert_eq!(bound,65);}
    #[test]fn source_motion_integral(){
        let c=SourceCurve{mode:1,max:2.,min:0.,max_keys:vec![[0.,0.,1.,1.,0.,0.,0.],[1.,1.,1.,1.,0.,0.,0.]],min_keys:vec![]};
        for i in 0..=100{let t=i as f32/100.;assert!((c.integral(t,0.5)-t*t).abs()<0.00001);}
        let db=LiveArenas::load();let mut count=0;
        for a in db.0.values(){for o in &a.objects{if let Some(m)=o.controller.as_ref().and_then(|p|p.motion.as_ref()){if m.velocity_enabled{count+=1;}}}}
        assert_eq!(count,44);
    }
    #[test]fn source_spatial_profiles(){
        let data:BTreeMap<String,SourceSpatial>=serde_json::from_str(include_str!("../assets/data/particles_preview30.json")).unwrap();
        let motion:BTreeMap<String,SourceParticleMotion>=serde_json::from_str(include_str!("../assets/data/particles_preview29.json")).unwrap();
        assert_eq!(data.len(),35);assert_eq!(data.values().filter(|p|p.noise.enabled).count(),2);
        assert_eq!(data.values().filter(|p|p.force_enabled).count(),6);
        for (name,p) in &data{let m=&motion[name];for seed in 0..32{
            let birth=p.birth(seed);assert!((p.position(m,0.,5.,0.2,seed)-birth).length()<0.00001);
            for k in 0..=120{let t=k as f32/120.*5.;let pos=p.position(m,t,5.,0.2,seed);assert!(pos.is_finite());}
            if !p.noise.enabled{assert_eq!(p.noise.displacement(2.,5.,seed),Vec3::ZERO);}
        }}
        let p=&data["rain4"];let birth=p.birth(42);let moved=p.position(&motion["rain4"],1.,1.5,0.2,42)-birth;
        assert!((moved.y-441.45).abs()<0.001&&moved.x.abs()<0.001);
    }
    #[test]fn deterministic_particles(){for i in 0..1000{assert!((0. ..1.).contains(&random(i)));}}
}
