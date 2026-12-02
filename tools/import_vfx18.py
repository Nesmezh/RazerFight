#!/usr/bin/env python3
"""Import actual Unity Sprite rects and atlases; timings/phase bindings are local approximations."""
import collections, hashlib, io, json, math, plistlib, re, struct, sys, zipfile
from PIL import Image
from pathlib import Path
from probe import unpack
from serial import objects
from import_apk import named
from import_ui import texture
R=Path(__file__).resolve().parents[1]; A=R/'assets'; OUT=A/'vfx'; OUT.mkdir(exist_ok=True)
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def natural(n):return tuple((0,int(x)) if x.isdigit() else (1,x.lower()) for x in re.split(r'(\d+)',n))
def base(n):return n.removesuffix('_low')
STATUS={'bleed':'mgc_ninja_group_blood_1','poison':'mgc_poison_cloud_idle_vfx','regen':'effect_heal_loop','shield':'mgc_magic_shield_middle','frenzy':'effect_rage_back_loop','overheat':'mgc_effect_fire_fists_loop','weak':'mgc_smoke_loop','stun':'mgc_ice_stun_loop','bomb':'effect_time_bomb_green','slow':'mgc_magic_root_stun_middle_1'}
EVENT={'hit':'mgc_sparks_explosion','block':'effect_shield_hex_hit','critical':'mgc_flash_lightning','ranged':'effect_bullet_hit','teleport':'itu_teleport_sparkle','bomb_end':'mgc_effect_bomb','dust':'mgc_smoke_start'}
PHASES={'start':('start','throw','cast','begin'),'loop':('middle','loop','idle','fly'),'end':('end','hit','explosion','finish')}
cat=json.loads((R/'analysis/bundle_catalog.json').read_text());available={t for b in cat for t in b.get('textures',[])}; bases={base(n) for n in available}
legacy=json.loads((A/'data/magic_fx.json').read_text()); maps={}
for subtype,p in legacy.items():
 n=base(Path(p).stem.removesuffix('_preview')); phases={'loop':n}
 for phase,tokens in PHASES.items():
  candidates=[]
  for token in sum(PHASES.values(),()):
   if re.search(r'(?<=_)'+token+r'(?=_|$)',n):
    candidates.extend(re.sub(r'(?<=_)'+token+r'(?=_|$)',rep,n,count=1) for rep in tokens)
  found=next((x for x in candidates if x in bases),None)
  if found:phases[phase]=found
 maps[subtype]=phases
for sub,n in {'BossTeleport':'itu_teleport_sparkle','MagicBloodCurse':'mgc_magic_blood_curse_middle'}.items():
 if sub not in maps and n in bases:maps[sub]={'loop':n}
# Explicit irregularly named original phases. No claim about the original timing or layer order.
for sub,extra in {
 'EnergyBall':{'end':'mgc_magic_energy_ball1_end'},
 'IcePins':{'start':'mgc_magic_ice_pins_start','end':'mgc_magic_ice_pins_end'},
 'MagicAsteroid':{'end':'mgc_magic_asteroid_end_1'},
 'Mushroom':{'start':'mgc_mushroom_start','end':'mgc_mushroom_end'},
 'MassBombSeedOfCreation':{'start':'mgc_cosmic_bomb_fist','end':'mgc_cosmic_bomb_hit'},
 'Sphere2':{'end':'mgc_magic_mid_sphere1_end'},
 'MagicBloodCurse':{'start':'mgc_magic_blood_curse_start','end':'mgc_magic_blood_curse_full'},
 'BossTeleport':{'start':'mgc_widow_teleportation_start','end':'mgc_widow_teleportation_end'},
}.items():
 if sub in maps:maps[sub].update({k:v for k,v in extra.items() if v in bases})
selected={base(n) for n in available if n.lower().startswith(('mgc','effect','magic','fx','vfx'))}|set(STATUS.values())|set(EVENT.values())|{n for m in maps.values() for n in m.values()};selected &= bases
wanted={n+'_low' if n+'_low' in available else n for n in selected}
report={}; errors=[]
if '--reuse-unity' in sys.argv:
 previous=json.loads((R/'analysis/vfx18_report.json').read_text());report={k:v for k,v in previous['atlases'].items() if not k.startswith('mod/')};errors=previous['errors']
with zipfile.ZipFile(sys.argv[1]) as z:
 for b in cat:
  names=(set(b.get('textures',[]))&wanted)-{v['texture'] for v in report.values()}
  if not names:continue
  try:
   parts=unpack(z.read(b['name']));res={k.decode():v for k,v in parts if k.endswith(b'.resS')}
   for cab,raw in parts:
    if cab.endswith((b'.resS',b'.resource')):continue
    objs=list(objects(raw)); tx={p:(named(d)[0],d) for p,c,d in objs if c==28}; sprites=collections.defaultdict(list)
    for pid,c,d in objs:
     if c!=213:continue
     n,p=named(d)
     if len(d)<p+112:continue
     fi,ti=struct.unpack_from('<iq',d,p+100)
     if fi==0 and ti in tx and tx[ti][0] in names:sprites[ti].append((n,pid,struct.unpack_from('<4f',d,p)))
    for ti,(n,d) in tx.items():
     key=base(n)
     if n not in names or key in report:continue
     try:
      im,fmt=texture(d,res);w,h=im.size; frames=[]
      for sn,pid,rect in sorted(sprites[ti],key=lambda t:natural(t[0])):
       if not all(math.isfinite(v) and abs(v-round(v))<.01 for v in rect):continue
       x,y,sw,sh=map(round,rect)
       if x>=0 and y>=0 and sw>0 and sh>0 and x+sw<=w and y+sh<=h:frames.append({'name':sn,'path_id':pid,'rect':[x,h-y-sh,x+sw,h-y]})
      if not frames:raise ValueError('no valid original Sprite rects; atlas not guessed')
      file='vfx/'+hashlib.sha256(key.encode()).hexdigest()[:20]+'.png';dest=A/file;im.save(dest,compress_level=2)
      report[key]={'file':file,'texture':n,'source':b['name'],'cab':cab.decode(),'path_id':ti,'size':[w,h],'format':fmt,'sha256':sha(dest),'frames':frames}
     except Exception as e:errors.append([b['name'],n,str(e)])
  except Exception as e:errors.append([b['name'],'bundle',str(e)])
  print('VFX',len(report),'/',len(selected),flush=True)
# Direct RazerFight mod texture overrides, with original plist rectangles and trim offsets.
mod_errors=[];mod_count=0
with zipfile.ZipFile(sys.argv[1]) as z:
 for path in sorted(z.namelist()):
  if '/Textures/effects/' not in path or not path.endswith('.plist'):continue
  try:
   png=path[:-6]+'.png';raw=z.read(png);meta=plistlib.loads(z.read(path));im=Image.open(io.BytesIO(raw));w,h=im.size
   if meta['metadata']['format']!=3 or max(w,h)>4096:raise ValueError('unsupported direct atlas format or dimensions')
   frames=[]
   for name,f in sorted(meta['frames'].items(),key=lambda x:natural(x[0])):
    if f.get('textureRotated'):raise ValueError('rotated atlas requires explicit decoder')
    x,y,sw,sh=map(int,re.findall(r'-?\d+',f['textureRect']));cw,ch=map(int,re.findall(r'-?\d+',f['spriteSourceSize']));ox,oy=map(int,re.findall(r'-?\d+',f['spriteOffset']))
    if not(0<=x<x+sw<=w and 0<=y<y+sh<=h and cw>0 and ch>0):raise ValueError('invalid plist rect')
    frames.append({'name':name,'rect':[x,y,x+sw,y+sh],'offset':[ox,oy],'canvas':[cw,ch]})
   if not frames:raise ValueError('empty plist')
   key='mod/'+path.split('/Textures/effects/',1)[1][:-6];file='vfx/'+hashlib.sha256(key.encode()).hexdigest()[:20]+'.png';dest=A/file;dest.write_bytes(raw)
   report[key]={'file':file,'texture':Path(path).stem,'source':png,'plist':path,'plist_sha256':hashlib.sha256(z.read(path)).hexdigest(),'size':[w,h],'sha256':sha(dest),'frames':frames};mod_count+=1
  except Exception as e:mod_errors.append([path,str(e)])
# Preserve both original variants. Explicitly use the direct mod override for these roles.
for role,key in [('hit','mod/magic/mgc_sparks_explosion/mgc_sparks_explosion')]:
 if key in report:EVENT[role]=key
for role,key in [('overheat','mod/magic/mgc_effect_fire_fists_loop/mgc_effect_fire_fists_loop')]:
 if key in report:STATUS[role]=key
# Preserve the explicitly reconstructed Preview17 visual fallback on reimport.
if 'Sphere3' in maps:maps['ComboSphere3']=dict(maps['Sphere3'])
missing=sorted(selected-report.keys());maps={s:{p:n for p,n in m.items() if n in report} for s,m in maps.items()};maps={s:m for s,m in maps.items() if m}
status={s:n for s,n in STATUS.items() if n in report};events={s:n for s,n in EVENT.items() if n in report}
data={'sequences':{n:{'file':m['file'],'atlas_size':m['size'],'frames':[f['rect'] for f in m['frames']], 'canvas':[max(f.get('canvas',[f['rect'][2]-f['rect'][0],f['rect'][3]-f['rect'][1]])[i] for f in m['frames']) for i in (0,1)],'offsets':[f.get('offset',[0,0]) for f in m['frames']]} for n,m in report.items()},'magic':maps,'status':status,'events':events}
(A/'data/vfx18.json').write_text(json.dumps(data,separators=(',',':'),sort_keys=True));(R/'analysis/vfx18_report.json').write_text(json.dumps({'atlases':report,'missing':missing,'errors':errors,'mod_errors':mod_errors,'mod_atlases':mod_count,'magic':maps,'status':status,'events':events,'timing':'local reconstruction; original Sprite rectangles and names, not original effect controller semantics'},indent=2,sort_keys=True));print('DONE',len(report),sum(len(x['frames']) for x in report.values()),len(maps),len(status),len(events),'missing',len(missing),flush=True)
