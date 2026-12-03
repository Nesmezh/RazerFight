#!/usr/bin/env python3
import json,zipfile,sys,hashlib
from pathlib import Path
from probe import unpack
from serial import objects
from import_apk import text
ROOT=Path(__file__).resolve().parents[1]
EXTRA={'throw_forward_a','throw_forward_v','throw_through_the_back_a','throw_through_the_back_v','ranged_light_player','magic_fire_aura','high_kick','front_jump_kick','fireball_player','magic_fire_splash_player'}
def extract(z):
 old=json.loads((ROOT/'analysis/apk_report.json').read_text()); selected={}; bundle_cache={}
 for x in old['text_assets']:
  if x['name'] not in EXTRA or x['name'] in selected:continue
  source=x['source'];entry,_,cab=source.partition(':');
  if cab:
   if entry not in bundle_cache:bundle_cache[entry]=dict(unpack(z.read(entry)))
   data=bundle_cache[entry][cab.encode()]
  else:data=z.read(entry)
  for path,cl,d in objects(data):
   if cl==49 and path==x['path_id']:
    name,raw=text(d);assert name==x['name'];p=ROOT/'source_data/clips'/f'{name}.bytes';p.write_bytes(raw);selected[name]={'source':source,'path_id':path,'sha256':hashlib.sha256(raw).hexdigest()};break
 assert set(selected)==EXTRA, set(selected)
 (ROOT/'analysis/extra_clips.json').write_text(json.dumps(selected,indent=2));print('Extra original animations:',len(selected))
if __name__=='__main__':
 with zipfile.ZipFile(sys.argv[1]) as z:extract(z)
