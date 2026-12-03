#!/usr/bin/env python3
"""Resolve selected Unity RectTransforms from the retained original APK scene archive.
Coordinates use lower-left Unity space until converted to top-left normalized UI.
Runtime-driven zero-size layout groups are explicitly marked as adaptations.
"""
import json, math, hashlib, zipfile, struct
from pathlib import Path
R=Path(__file__).resolve().parents[1]
G=json.loads((R/'analysis/original_ui_scene_graph.json').read_text())
SC={s['source'].split('/')[-1]:s for s in G['scenes']}
SOURCES={'settings':'07851c4b523724daeac4af964d0b84df','cell':'c22211b9cbb2f4a33ac081fe52a48d9a','shop_bottom':'90663fbf9fbb4ac428a716c16b8364d9','shop_cell':'8767e7d39691f0d4eb45e83fd6698ad9','shop':'level4','map':'39f2e81dd1adc4a9bbb684ffac9f5e86','profile':'level7'}
CANVAS=[2730,1536]
def nodes(key):return {n['path_id']:n for n in SC[SOURCES[key]]['nodes']}
def resolve(ns,i,root,dim):
 if i==root:return (0.,0.,*dim)
 n=ns[i];p=n['parent'];assert p[0]==0 and p[1] in ns,(i,p)
 x,y,pw,ph=resolve(ns,p[1],root,dim);a,b,pos,sz,pv=[n[k] for k in ('anchor_min','anchor_max','anchored_position','size_delta','pivot')]
 w=pw*(b[0]-a[0])+sz[0];h=ph*(b[1]-a[1])+sz[1]
 return x+pw*(a[0]+(b[0]-a[0])*pv[0])+pos[0]-w*pv[0],y+ph*(a[1]+(b[1]-a[1])*pv[1])+pos[1]-h*pv[1],w,h
def binding(key,i,root,dim):
 ns=nodes(key);n=ns[i];x,y,w,h=resolve(ns,i,root,dim);W,H=dim
 return {'source':SC[SOURCES[key]]['source'],'source_sha256':SC[SOURCES[key]]['sha256'],'id':i,'root':root,'reference':dim,'name':n['name'],'rect':[x/W,(H-y-h)/H,w/W,h/H],'sprites':list(dict.fromkeys(r for c in n['components'] if c.get('enabled',True) for r in c.get('sprite_refs',[]))),'active':n['active_self']}
def build():
 b={}
 def add(key,group,i,root,dim):b[key]=binding(group,i,root,dim)
 for k,i in [('settings_roll',91),('settings_left',100),('settings_right',80),('settings_top',85),('settings_bottom',81),('settings_header',119),('music',112),('sound',83),('language',101),('credits',97),('user_id',89)]:add(k,'settings',i,107,CANVAS)
 for k,i,root in [('music_icon',113,112),('music_text',88,112),('sound_icon',108,83),('sound_text',94,83),('language_icon',118,101),('language_text',95,101),('credits_icon',115,97),('credits_text',84,97)]:add(k,'settings',i,root,[640,200])
 # The buttons are driven by a layout group with zero serialized extent.
 # Only their sizes are recovered; their positions are native layout choices.
 for k,i in [('more',99),('back',102)]:add(k,'settings',i,i,nodes('settings')[i]['size_delta'])
 for k,i in [('cell_level',51),('cell_equipped',42),('cell_owned',44),('cell_lock',39),('cell_perks',46),('cell_image',43)]:add(k,'cell',i,48,[800,400])
 for k,i in [('shop_scroll_paper',249),('shop_scroll_left',226),('shop_scroll_right',221),('shop_roll_top',193),('shop_roll_bottom',200),('shop_table',215)]:add(k,'shop',i,209,[850,1100])
 for k,i in [('shop_roll_top_center',198),('shop_roll_top_left',204),('shop_roll_top_right',180)]:add(k,'shop',i,193,[850,72])
 for k,i in [('shop_roll_bottom_center',239),('shop_roll_bottom_left',181),('shop_roll_bottom_right',196)]:add(k,'shop',i,200,[850,80])
 for k,i in [('map_panel',24),('map_lamps',15),('map_lamp',19),('map_location',17),('map_shadow',23)]:add(k,'map',i,20,CANVAS)
 for k,i in [('bottom_panel',88),('bottom_view',116)]:add(k,'shop_bottom',i,88,[2730,235])
 add('bottom_cell','shop_cell',4,5,[236,236]);add('cell','cell',48,48,[800,400])
 # Profile is audited but not yet bound to runtime: original profile is not an equipment inventory.
 profile=[binding('profile',i,294,CANVAS) for i in [246,222,282,253,259,295,215]]
 return {'schema':1,'canvas':CANVAS,'bindings':b,'cell_size':nodes('cell')[48]['size_delta'],'bottom_cell_size':nodes('shop_cell')[5]['size_delta'],'bottom_panel_size':nodes('shop_bottom')[88]['size_delta'],'map_panel_size':nodes('map')[24]['size_delta'],'profile_audit':profile,'adaptations':['Settings uses native horizontal layout for zero-size button group; cap sprite reference is missing, so use original common scroll cap.','Shop cell image has zero serialized width; fit item art by aspect ratio.','Shop rows use native UI logical width/height and source 2:1 aspect; shift bottom IconPanel up 15% to fit inside the clipped cell.','Map name and lamp are native bindings; map marker projection and current zone selection are not decoded Unity runtime.']}
if __name__=='__main__':
 out=build();p=R/'assets/data/original_ui2_layout.json';p.write_text(json.dumps(out,indent=2)+'\n');print('UI2 bindings',len(out['bindings']))
