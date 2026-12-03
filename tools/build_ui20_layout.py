import json, pathlib
G=json.load(open('analysis/original_rect_transforms.json')); groups={g['source'].split('/')[-1]:g['rect_transforms'] for g in G}
# Reference canvas height from original 1536-unit menu parent; width adapted to 16:9.
W,H=2730.,1536.
def rect(group,id):
 r={x['path_id']:x for x in groups[group]}; x=r[id]; parent=x['parent']; px,py,pw,ph=rect(group,parent[1]) if parent[0]==0 and parent[1] in r else (0,0,W,H)
 amin,amax=x['anchor_min'],x['anchor_max']; pos=x['anchored_position']; size=x['size_delta']; pivot=x['pivot']; w=pw*(amax[0]-amin[0])+size[0]; h=ph*(amax[1]-amin[1])+size[1]; ax=px+pw*(amin[0]+(amax[0]-amin[0])*pivot[0]); ay=py+ph*(amin[1]+(amax[1]-amin[1])*pivot[1]); left=ax+pos[0]-w*pivot[0]; bottom=ay+pos[1]-h*pivot[1]
 # The right health bar is mirrored about its pivot by Unity rotation.
 if x['name']=='PlayerLifeBar_right':left=ax+pos[0]-w
 return left,bottom,w,h
bindings={}
for group, ids in [('417ae4247a7074cffa8214cf1165bb6b',{'magic':44,'stick':46,'ranged':48,'joystick':49,'punch':55,'kick':57}),('b11ce08164ff9cc48bb528b55f14a4fa',{'health_left':78,'health_right':105,'name_left':90,'name_right':72,'timer':75,'pause':106}),('ce025dc403a264824958785cdd7f8955',{'nav_dojo':296,'nav_map':290,'nav_shop':268,'nav_profile':292,'nav_settings':298}),('07851c4b523724daeac4af964d0b84df',{'settings_music':112,'settings_sound':83,'settings_roll':92,'settings_header':119})]:
 for name,id in ids.items():
  x,y,w,h=rect(group,id);bindings[name]={'source':group,'path_id':id,'rect':[x/W,(H-y-h)/H,w/W,h/H]}
print({k:[round(v,3) for v in x['rect']] for k,x in bindings.items()});pathlib.Path('assets/data/ui20_layout.json').write_text(json.dumps({'canvas':[W,H],'bindings':bindings},indent=2))
