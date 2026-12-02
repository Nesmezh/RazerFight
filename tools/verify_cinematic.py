#!/usr/bin/env python3
"""Verify source camera/stance data and a numerical reference; not compiled Rust or GPU tests."""
import argparse, collections, hashlib, json, math, pathlib, struct, zipfile
import xml.etree.ElementTree as ET
R=pathlib.Path(__file__).resolve().parents[1]
sha=lambda b:hashlib.sha256(b).hexdigest()
path=R/'assets/data/cinematic.json'
d=json.loads(path.read_bytes()); report=json.loads((R/'analysis/cinematic_report.json').read_text())
assert report['data_sha256']==sha(path.read_bytes())
cfg=ET.parse(R/'source_data/config/internalSettings.xml').getroot()
assert d['camera']==cfg.find('Camera/CameraSettings').attrib
assert d['hit_effects']=={e.get('Type'):e.attrib for e in cfg.find('HitEffects')}
assert d['slow_motion']==cfg.find('SlowMotion').attrib
nodes=[x.tag for x in ET.parse(R/'source_data/equipment/mdl_skeleton.xml').getroot().find('Nodes')]
assert len(nodes)==67 and nodes[54]==d['camera']['CameraNode']=='COM' and nodes[18]==d['camera']['BindingNode']=='NPivot'
clips=d['clips']; roots=d['root_tracks']; assert set(clips)==set(roots)==set(report['clips'])
assert len(clips)==46 and sum(map(len,clips.values()))==2998==report['frames']
for key,frames in clips.items():
 assert len(roots[key])==len(frames)==report['clips'][key]['frames']
 assert all(math.isfinite(x) and abs(x)<100000 for x in roots[key])
 for frame in frames:
  assert len(frame)==67 and frame[18][0]==0
  assert all(len(p)==2 and all(math.isfinite(x) and abs(x)<200000 for x in p) for p in frame)
# Independent source check: respect screen locks, authored frame bounds and weapon subtype.
moves={e.get('Name'):e for e in ET.parse(R/'source_data/config/animations/moves.xml').getroot().iter('Move')}
coverage=collections.Counter(); used=set(); cue_names=set()
for family,kinds in d['families'].items():
 for kind,c in kinds.items():
  m=moves[c['name']]; locks=m.find('Locks'); screens={x.get('Name') for x in locks.iter('Screen')} if locks is not None else set()
  assert not screens or 'Fight' in screens
  weapons={x.get('SubType') for x in locks.iter('Item') if x.get('Type')=='Weapon'} if locks is not None else set()
  assert family in weapons or family=='Fists' and c['name'].startswith('FistsStartStance')
  template=m.get('Template','').split('|');assert ('Win' in template if kind=='win' else 'StartStance' in template and ('StanceLeft' if kind=='left' else 'StanceRight') in template)
  assert pathlib.Path(m.get('FileName')).stem.lower()==c['clip']
  assert c['first']==int(m.get('FirstFrame','1')) and c['mid']==max(1,int(m.get('MidFrames','2')))
  assert c['end']==max(c['first'],min(int(m.get('EndFrame','0')) or len(clips[c['clip']]),len(clips[c['clip']])))
  assert 1<=c['first']<=c['end']<=len(clips[c['clip']]); coverage[kind]+=1;used.add(c['clip']);cue_names.add(c['name'])
assert len(d['families'])==76 and sum(coverage.values())==220==report['mappings'] and used==set(clips)
assert d['families']['CompositeSword']['left']['name']=='CompositeSwordStartStance-Left'
audio=json.loads((R/'assets/data/audio_index.json').read_text()); assert cue_names<=set(audio['moves'])
# Numerical reference of the controller equations, clipping constraints and 60/120 time invariance.
def clamp(v,l,h):return max(l,min(h,v))
def smooth(now,target,rate,dt):return now+(target-now)*(1-math.exp(-rate*dt))
def weight(t):t=clamp(t,0,1);return t*t*t*(10+t*(-15+6*t))
def target(lo,hi,top,aspect,focus,close):
 aspect=clamp(aspect,.5,4);width=min(max(hi-lo+200,680 if close else 760,max(top+84,350 if close else 400)*aspect),1100)*1.10;h=width/aspect
 mid=(hi+lo)/2;slack=max((width-(hi-lo))*.5-24,0);center=clamp(clamp(focus,mid-slack,mid+slack),-520,520)
 y=clamp(top-174+45-h/2,0,max(h/2-174-16,0));return center,h,y
checks=0
for asp in (1.33333,1.6,16/9,2,2.1,2.4,2.8):
 for sep in (0,25,100,200,400,600,840):
  for off in (-300,-150,0,150,300):
   for top in (100,200,250,300,450,700):
    for close in (False,True):
     lo,hi=off-sep/2,off+sep/2;x,h,y=target(lo,hi,top,asp,off,close)
     original=min(max(sep+200,680 if close else 760,max(top+84,350 if close else 400)*asp),1100)
     assert math.isclose(h*asp,original*1.10,rel_tol=1e-12)
     assert all(map(math.isfinite,(x,h,y))) and h>0 and h*asp<=1210+1e-8 and abs(x-off)<1e-8
     if sep+48<=h*asp: assert lo>=x-h*asp/2+24-1e-8 and hi<=x+h*asp/2-24+1e-8
     checks+=1
for fps in (60,120):
 x=0
 for _ in range(fps):x=smooth(x,150,9,1/fps)
 assert math.isclose(x,150*(1-math.exp(-9)),abs_tol=1e-8);checks+=1
 for kind,p in d['hit_effects'].items():
  duration=float(p['EffectTime'])/60;pause=float(p['PauseTime'])/60
  for frame in range(fps+1):
   age=frame/fps;decay=clamp(1-age/duration,0,1);s=.55+.45*weight(age/pause) if pause and age<pause else 1
   assert 0<=decay<=1 and .55<=s<=1
   checks+=1
# Staged sampling honors frame bounds and the same elapsed time in each FPS mode.
for kinds in d['families'].values():
 for c in kinds.values():
  stride=2*c['mid'];length=(c['end']-c['first']+1)*stride
  for age in (0,1,2,16,length-1,length,length+16):
   p=c['first']-1+max(age,0)/stride;i=min(math.floor(p),c['end']-1);j=min(i+1,c['end']-1);w=p-math.floor(p)
   assert c['first']-1<=i<=j<c['end'] and 0<=w<1
   checks+=1
# All world draw paths use the shared rig; the menu preview is excluded from camera queries.
read=lambda n:(R/n).read_text()
for n in ('src/rendering.rs','src/live_arenas.rs','src/vfx.rs'):
 s=read(n);assert 'rig.center' in s and 'physics::render_camera' not in s
s=read('src/cinematic.rs');assert 'const BATTLE_VIEW_SCALE:f32=1.10;' in s and '.min(max_width)*BATTLE_VIEW_SCALE' in s and '.min(max_width*BATTLE_VIEW_SCALE/aspect)' in s
assert 'Without<crate::menu_preview::PreviewCamera>' in s and 'clock.set_relative_speed' in s and 'cue.take()' in s
s=read('src/core.rs');assert s.index('cinematic::intro_step')<s.index('f.physics_ticks+=1');assert 'cinematic::victory_step' in s and 'Impact::Final' in s
s=read('src/lib.rs');assert s.index('cinematic::update')<s.index('rendering::render,')<s.index('rendering::render_shadows') and 'Time::<Fixed>::from_hz(physics::fps())' in s
assert 'pub const HZ: u32 = 120' in read('src/transition.rs') and 'normalize(profile.fps_limit)' in read('src/frame_limit.rs')
assert 'verify_cinematic.py' in read('.github/workflows/build.yml') and 'assets/data/cinematic.json' in read('tools/verify_apk.py')
# Optional original APK verification: independently re-read every exact TextAsset and compare the normalized pose and root track.
args=argparse.ArgumentParser();args.add_argument('--apk',type=pathlib.Path);a=args.parse_args()
if a.apk:
 from probe import unpack
 from serial import objects
 from import_apk import text
 by_entry=collections.defaultdict(dict)
 for k,v in report['clips'].items():by_entry[v['entry']][(v['cab'],v['path_id'])]=k
 seen=set()
 with zipfile.ZipFile(a.apk) as z:
  for entry,wanted in by_entry.items():
   blob=z.read(entry);files=unpack(blob) if blob.startswith(b'UnityFS\0') else [(b'',blob)]
   for cab,buf in files:
    if len(buf)<48 or struct.unpack_from('>I',buf,8)[0]!=22:continue
    for pid,cl,rawobj in objects(buf):
     k=wanted.get((cab.decode(),pid))
     if cl!=49 or k is None:continue
     name,raw=text(rawobj);assert name.lower()==k and sha(raw)==report['clips'][k]['sha256']
     n,=struct.unpack_from('<I',raw);assert n==len(clips[k]);p=4
     for i in range(n):
      _,cnt=struct.unpack_from('<BI',raw,p);p+=5
      pts=[struct.unpack_from('<fff',raw,p+12*j) for j in range(67)];p+=cnt*12
      assert roots[k][i]==pts[18][0] and clips[k][i]==[[q[0]-pts[18][0],q[1]] for q in pts]
     seen.add(k)
 assert seen==set(clips);print('Original APK: all 46 raw TextAssets, SHA-256, 2998 poses and root tracks verified.')
print(f'Cinematic: {len(clips)} clips, {report["frames"]} frames, {len(d["families"])} weapon-family mappings ({dict(coverage)}), {len(cue_names)} move names, {checks} numerical reference checks. Static wiring only; Rust compilation and Android rendering not tested.')
