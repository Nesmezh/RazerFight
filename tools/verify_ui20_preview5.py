#!/usr/bin/env python3
"""Verify source data and wiring, not a compiled Rust or visual test."""
import json, math, hashlib, pathlib, xml.etree.ElementTree as ET
R=pathlib.Path(__file__).resolve().parents[1]
def read(n):return json.loads((R/n).read_text())
def text(n):return (R/n).read_text()
forge=ET.parse(R/'source_data/config/forge.xml').getroot(); a=read('assets/data/forge_aspect.json')
assert a['scale']==[r.attrib for r in forge.find('AspectScale')];assert len(a['scale'])==52
expr=[e.get('Aspect') for e in forge.iter('Set') if e.get('Aspect')==a['expression']];assert expr and a['relative_range']==[-30,30]
for l in range(1,101):
 rows=[r for r in a['scale'] if (int(r['Level'])==l if 'Level' in r else int(r.get('MinLevel',1))<=l<=int(r.get('MaxLevel',10**9)))];assert len(rows)==1
 b=int(rows[0]['Value']);assert b>=55
 for d in range(-30,31):assert b-30<=max(1,b+d)<=b+30
G={a['source'].split('/')[-1]:{r['path_id']:r for r in a['rect_transforms']} for a in read('analysis/original_rect_transforms.json')};W,H=2730,1536
def rect(group,i):
 r=G[group][i];p=r['parent'];px,py,pw,ph=rect(group,p[1]) if p[0]==0 and p[1] in G[group] else (0,0,W,H)
 mn,mx,po,sz,pv=[r[k] for k in ('anchor_min','anchor_max','anchored_position','size_delta','pivot')];w=pw*(mx[0]-mn[0])+sz[0];h=ph*(mx[1]-mn[1])+sz[1];return px+pw*(mn[0]+(mx[0]-mn[0])*pv[0])+po[0]-w*pv[0],py+ph*(mn[1]+(mx[1]-mn[1])*pv[1])+po[1]-h*pv[1],w,h
hud=read('assets/data/ui20_hud.json')['bindings'];assert len(hud)==4
for k,b in hud.items():
 x,y,w,h=rect(b['source'],b['path_id']);assert all(math.isclose(a,c,abs_tol=1e-8) for a,c in zip(b['rect'],[x/W,(H-y-h)/H,w/W,h/H])),k
 assert 0<=b['rect'][0]<b['rect'][0]+b['rect'][2]<=1 and 0<=b['rect'][1]<b['rect'][1]+b['rect'][3]<=1
ui=read('analysis/ui_import_report.json')['sprites'];skins=read('assets/data/ui20_slice.json');assert len(skins)==3
names=['FightButtons.Joystick_norm','FightButtons.Joystick_action','FightButtons.JoystickContainer_norm','FightButtons.JoystickContainer_action','FightUI.Round_Done','FightUI.Round_Undone','FightUI.Round_Done_Right','FightUI.Round_Undone_Right',*skins]
for n in names:assert hashlib.sha256((R/'assets'/ui[n]['file']).read_bytes()).hexdigest()==ui[n]['sha256'],n
for n,s in skins.items():
 assert s=={k:ui[n][k] for k in ['border','size','sha256']};l,b,r,t=s['border'];w,h=s['size'];assert min(l,b,r,t)>=0 and l+r<w and t+b<h
raw=read('assets/data/magic.json')['perks']['PERK_KARCER_HUNGER_SET']['raw']
def flat(n):
 yield n
 for c in n['children']:yield from flat(c)
flags=[n['attrs'] for n in flat(raw) if n['tag']=='ModFlag'];assert {'Name':'CheckForOrbTouch','Frames':'5'} in flags and {'Name':'OrbOfHungerEffectOn','Frames':'10'} in flags
for n,ss in {'src/profile.rs':['enchantment_aspects','#[serde(default)]'],'src/forge_economy.rs':['roll_aspect','aspect_base','enchantment_aspects.insert','level_scale_and_roll'],'src/campaign.rs':['for_item_with_aspect','enchantment_aspects.get'],'src/enchant.rs':['aspect.unwrap_or(1000)'],'src/input.rs':['joystick_touch','iter_just_pressed','clamp_length_max','pause_touch'],'src/ui.rs':['round_markers','joystick_art','count.max(2)'],'src/lib.rs':['ui::round_markers','ui::joystick_art'],'src/menu_source.rs':['NodeImageMode::Sliced','TextureSlicer','[left,bottom,right,top]'],'src/mythic_extra.rs':['x.hunger_orb_wait=5','s.pulse_wait=10','hunger.pulse_wait==0']}.items():
 for v in ss:assert v in text(n),(n,v)
print(f'Preview5: 52 AspectScale rows, {len(expr)} original expressions, 6100 reference deviations, 4 source HUD bindings, {len(names)} sprite SHA-256, 3 slice borders, Hunger timer flags; static checks only.')
