#!/usr/bin/env python3
"""Reference geometry and integration audit. Does not execute Rust or Android UI."""
import hashlib,itertools,json,math,pathlib,re
R=pathlib.Path(__file__).resolve().parents[1]
def read(n):return (R/n).read_text()
source=read('src/control_layout.rs');editor=read('src/control_editor.rs')
base_data=json.loads(read('assets/data/ui20_layout.json'))['bindings'];hud=json.loads(read('assets/data/ui20_hud.json'))['bindings']
ids=['joystick','punch','kick','ranged','magic','pause','roll','grab']
base={k:base_data[k]['rect'] for k in ids[:6]}
base.update(roll=[.40,.82,.09,.10],grab=[.49,.82,.09,.10])
hit={**base,'joystick':hud['joystick_touch']['rect'],'pause':hud['pause_touch']['rect'],'roll':[.40,.80,.09,.20],'grab':[.49,.80,.09,.20]}
for key in ids[:6]:assert f'crate::ui_layout::rect("{key}")' in source
assert 'Self::Roll=>[0.40,0.82,0.09,0.10]' in source and 'Self::Grab=>[0.49,0.82,0.09,0.10]' in source
assert 'Self::Roll=>[0.40,0.80,0.09,0.20]' in source and 'Self::Grab=>[0.49,0.80,0.09,0.20]' in source
min_scale,max_scale,min_op=[float(re.search(rf'const {n}:f32=([0-9.]+);',source)[1]) for n in ('MIN_SCALE','MAX_SCALE','MIN_OPACITY')]
assert (min_scale,max_scale,min_op)==(.6,1.6,.3)
view=list(map(float,re.search(r'const VIEW:\[f32;4\]=\[([^\]]+)\]',editor)[1].split(',')))
def center(r):return [r[i]+r[i+2]/2 for i in range(2)]
def transform(k,rect,c,s):
 a=center(base[k]);return [c[0]+(rect[0]-a[0])*s,c[1]+(rect[1]-a[1])*s,rect[2]*s,rect[3]*s]
def clamp(k,c,s):
 a=center(base[k]);x=base[k];y=hit[k]
 return [min(max(c[i],-(min(x[i],y[i])-a[i])*s),1-(max(x[i]+x[i+2],y[i]+y[i+2])-a[i])*s) for i in range(2)]
def within(r):return all(r[i]>=-1e-8 and r[i]+r[i+2]<=1+1e-8 for i in range(2))
def contains(r,p):return all(r[i]-1e-10<=p[i]<=r[i]+r[i+2]+1e-10 for i in range(2))
def score(r,p):return sum(((p[i]-center(r)[i])/r[i+2])**2 for i in range(2))
def pick(hits,p):return min((k for k in ids if contains(hits[k],p)),key=lambda k:score(hits[k],p),default=None)
def overlap(a,b):
 return math.prod(max(0,min(a[i]+a[i+2],b[i]+b[i+2])-max(a[i],b[i])) for i in range(2))>.35*min(a[2]*a[3],b[2]*b[3])
for k in ids:
 a=center(base[k]);assert all(abs(x-y)<1e-9 for x,y in zip(transform(k,base[k],a,1),base[k]));assert pick(hit,a)==k
assert not any(overlap(hit[a],hit[b]) for a,b in itertools.combinations(ids,2))
checks=0
for k,s,x,y in itertools.product(ids,[.6,.7,1.,1.3,1.6],[-.5,0,.2,.5,.8,1,1.5],[-.5,0,.2,.5,.8,1,1.5]):
 c=clamp(k,[x,y],s);r=transform(k,base[k],c,s);h=transform(k,hit[k],c,s)
 assert within(r) and within(h) and contains(h,center(r));checks+=1
 if k in ['magic','ranged']:
  q=[r[0]+r[2]*.5,r[1]+r[3]*.63,r[2]*.5,r[3]*.35];assert contains(r,center(q)) and within(q)
 if k=='joystick':
  stick=transform(k,base_data['stick']['rect'],c,s)
  for dx,dy in [(-1,0),(1,0),(0,1),(0,-1)]:
   pos=[stick[0]+dx*(r[2]-stick[2])/2,stick[1]+dy*(r[3]-stick[3])/2,stick[2],stick[3]];assert within(pos)
 # The preview uses a uniform affine scale of the whole viewport. Check both axes at each resolution.
 for w,hpx in [(640,360),(800,360),(1280,720),(2400,1080)]:
  full=[(view[0]+c[0]*view[2])*w,(view[1]+c[1]*view[3])*hpx]
  got=[(full[0]/w-view[0])/view[2],(full[1]/hpx-view[1])/view[3]];assert max(abs(a-b) for a,b in zip(got,c))<1e-9
# Moving punch moves both artwork and hit zone; old location no longer triggers it.
custom={**hit,'punch':transform('punch',hit['punch'],[.91,.30],1.)}
assert pick(custom,[.91,.30])=='punch' and pick(custom,center(base['punch']))!='punch'
assert overlap(transform('punch',hit['punch'],center(base['kick']),1.),hit['kick'])
for needle in ['ControlSettings','control_editor::draw','menu_fidelity::settings_controls']:assert needle in read('src/menu.rs')
assert 'Настройка управления' in read('src/menu_fidelity.rs') and 'Act::Go(Screen::ControlSettings)' in read('src/menu_fidelity.rs')
for needle in ['pub control_layout:','control_layout:default()','p.control_layout.normalized()','#[serde(default)]']:assert needle in read('src/profile.rs')
for needle in ['profile.control_layout','layout.pick(','touch_targets.retain','iter_just_pressed','touch_targets.insert','!session.active()||!fight.ready']:assert needle in read('src/input.rs')
for needle in ['ControlPosition','control_positions','counter_rect','stick_at(c.joystick)','opacity']:assert needle in read('src/ui.rs')
for needle in ['control_editor::input','control_editor::sync','ui::control_positions','init_resource::<control_editor::Editor>()']:assert needle in read('src/lib.rs')
for needle in ['commit_layout','p.control_layout=old','Action::Reset','Action::Cancel','Action::Save','to_view(pos)+offset','iter_just_released','d.overlap()']:assert needle in editor
assert 'verify_control_editor.py' in read('.github/workflows/build.yml')
# Verify actual existing sprites, not substitute drawings.
art=['FightButtons.JoystickContainer_norm','FightButtons.Joystick_norm','FightButtons.btn_punch_normal','FightButtons.btn_kick_normal','FightButtons.btn_throw_normal','FightButtons.btn_magic_normal','FightButtons.FightPause','CommonButtons.BtnDark','CommonButtons.BtnGreen','FightUI.HealthBar_Full']
ui=json.loads(read('analysis/ui_import_report.json'))['sprites']
for name in art:
 assert hashlib.sha256((R/'assets'/ui[name]['file']).read_bytes()).hexdigest()==ui[name]['sha256'],name
print(f'Control editor: {len(ids)} control types, {checks} geometry cases, {checks*4} viewport mappings, {len(art)} source sprites verified; source/reference tests only.')
