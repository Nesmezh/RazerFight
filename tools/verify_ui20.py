import json,math,zipfile, pathlib,xml.etree.ElementTree as ET
R=pathlib.Path(__file__).resolve().parents[1]
d=json.loads((R/'assets/data/ui20_layout.json').read_text());g=json.loads((R/'analysis/original_rect_transforms.json').read_text()); groups={x['source'].split('/')[-1]:{r['path_id']:r for r in x['rect_transforms']} for x in g}
W,H=d['canvas']
def rect(group,id):
 r=groups[group]; x=r[id]; parent=x['parent']; px,py,pw,ph=rect(group,parent[1]) if parent[0]==0 and parent[1] in r else (0,0,W,H)
 amin,amax=x['anchor_min'],x['anchor_max']; pos=x['anchored_position']; size=x['size_delta']; pivot=x['pivot']; w=pw*(amax[0]-amin[0])+size[0]; h=ph*(amax[1]-amin[1])+size[1]; ax=px+pw*(amin[0]+(amax[0]-amin[0])*pivot[0]); ay=py+ph*(amin[1]+(amax[1]-amin[1])*pivot[1]); left=ax+pos[0]-w*pivot[0]; bottom=ay+pos[1]-h*pivot[1]
 if x['name']=='PlayerLifeBar_right':left=ax+pos[0]-w
 return left,bottom,w,h
for name,b in d['bindings'].items():
 x,y,w,h=rect(b['source'],b['path_id']); assert w>0 and h>0 and all(math.isclose(a,c,abs_tol=1e-8) for a,c in zip(b['rect'],[x/W,(H-y-h)/H,w/W,h/H])),name
for name in ['magic','ranged','kick','punch','joystick','pause']:
 x,y,w,h=d['bindings'][name]['rect'];assert 0<=x<x+w<=1 and 0<=y<y+h<=1
for name in ['FightButtons.FightPause','FightButtons.btn_punch_normal','FightButtons.btn_punch_action','FightButtons.btn_kick_normal','FightButtons.btn_kick_action','FightButtons.btn_throw_normal','FightButtons.btn_throw_action','FightButtons.btn_magic_normal','FightButtons.btn_magic_action','FightButtons.Joystick_norm','FightButtons.JoystickContainer_norm','FightUI.Label_Win','FightUI.Label_Lose','mod.Fullscreen.Preloader','DialogScroll.Background_Center','CommonScrolls.Roll_center']:
 assert (R/'assets/original_ui'/f'{name}.png').is_file(),name
print('UI20 source layout:',len(d['bindings']),'bindings;',sum(map(len,groups.values())),'source RectTransforms; asset presence verified. Not a screenshot parity test.')
