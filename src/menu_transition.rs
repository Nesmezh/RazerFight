//! Two-stage, real-time screen transition. The Unity animator curves are not recovered.
use bevy::{prelude::*,time::Real,window::PrimaryWindow};
use crate::campaign::{Screen,Session};
#[derive(Component)]pub struct Curtain;
#[derive(Clone,Copy)]struct Destination{screen:Screen,selection:Option<(usize,usize,usize)>}
#[derive(Resource)]pub struct Transition{screen:Option<Screen>,elapsed:f32,pending:Option<Destination>}
const OUT:f32=0.16;
const IN:f32=0.22;
impl Default for Transition{fn default()->Self{Self{screen:None,elapsed:1.,pending:None}}}
impl Transition{
 pub fn blocks(&self,screen:Screen)->bool{self.screen!=Some(screen)||self.pending.is_some()||self.elapsed<IN}
 /// A pending screen is committed exactly once, at the fully covered midpoint.
 pub fn request(&mut self,from:Screen,screen:Screen,selection:Option<(usize,usize,usize)>){if from==screen||self.blocks(from){return;}self.pending=Some(Destination{screen,selection});self.elapsed=0.;}
 fn advance(&mut self,s:&mut Session,dt:f32)->f32{
  if self.screen!=Some(s.screen){self.screen=Some(s.screen);self.pending=None;self.elapsed=0.;}
  self.elapsed+=dt.max(0.);
  if let Some(next)=self.pending{
   if self.elapsed<OUT{return smooth(self.elapsed/OUT);}
   self.pending=None;s.go(next.screen);if let Some((filter,selected,page))=next.selection{s.filter=filter;s.selected=selected;s.page=page;}
   self.screen=Some(s.screen);self.elapsed=(self.elapsed-OUT).max(0.);return 1.-smooth(self.elapsed/IN);
  }
  1.-smooth(self.elapsed/IN)
 }
}
fn smooth(t:f32)->f32{let t=t.clamp(0.,1.);t*t*(3.-2.*t)}
pub fn setup(mut c:Commands){c.spawn((Curtain,Node{position_type:PositionType::Absolute,width:Val::Percent(100.),height:Val::Percent(100.),..default()},BackgroundColor(Color::NONE),GlobalZIndex(100),bevy::ui::FocusPolicy::Pass,Visibility::Hidden));}
pub fn update(mut s:ResMut<Session>,time:Res<Time<Real>>,mut tr:ResMut<Transition>,mut curtain:Query<(&mut BackgroundColor,&mut Visibility),With<Curtain>>){
 // Only touch Session on an actual screen commit: other UI systems use change detection.
 let alpha=if tr.pending.is_some()&&tr.screen==Some(s.screen)&&tr.elapsed+time.delta_secs()>=OUT{tr.advance(&mut s,time.delta_secs())}else{
  if tr.screen!=Some(s.screen){tr.screen=Some(s.screen);tr.pending=None;tr.elapsed=0.;}tr.elapsed+=time.delta_secs();if tr.pending.is_some(){smooth(tr.elapsed/OUT)}else{1.-smooth(tr.elapsed/IN)}
 };
 for (mut bg,mut vis) in &mut curtain{bg.0=Color::srgba(0.025,0.012,0.006,alpha);*vis=if alpha>0.001{Visibility::Visible}else{Visibility::Hidden};}
}
/// Keep pixel-sized labels/buttons proportional to the reference 360-high UI.
pub fn scale(w:Query<&Window,With<PrimaryWindow>>,mut scale:ResMut<UiScale>){if let Ok(w)=w.single(){let v=(w.height()/360.).min(w.width()/640.).clamp(0.65,4.);if (scale.0-v).abs()>0.001{scale.0=v;}}}
#[cfg(test)]mod tests{use super::*;
 #[test]fn commits_once_and_blocks_reentry(){let mut s=Session::default();let mut t=Transition::default();t.advance(&mut s,IN);assert!(!t.blocks(s.screen));t.request(s.screen,Screen::Shop,None);assert!(t.blocks(s.screen));assert!(t.advance(&mut s,OUT/2.)>0.);assert_eq!(s.screen,Screen::Home);t.request(s.screen,Screen::Settings,None);assert_eq!(t.advance(&mut s,OUT/2.),1.);assert_eq!(s.screen,Screen::Shop);assert!(t.blocks(s.screen));assert_eq!(t.advance(&mut s,IN),0.);assert!(!t.blocks(s.screen));}
 #[test]fn long_frame_preserves_elapsed(){let mut s=Session::default();let mut t=Transition::default();t.advance(&mut s,IN);t.request(s.screen,Screen::Shop,None);let alpha=t.advance(&mut s,OUT+IN/2.);assert!((alpha-0.5).abs()<0.00001);assert_eq!(s.screen,Screen::Shop);}
 #[test]fn selection_survives_fade(){let mut s=Session::default();let mut t=Transition::default();t.advance(&mut s,IN);t.request(s.screen,Screen::Forge,Some((2,12,1)));t.advance(&mut s,OUT);assert_eq!((s.filter,s.selected,s.page),(2,12,1));}
}
