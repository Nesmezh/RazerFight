import hashlib,json,math,subprocess,sys,zipfile
from pathlib import Path
R=Path(__file__).resolve().parents[1]
sha=lambda b:hashlib.sha256(b).hexdigest()
d=json.loads((R/'assets/data/original_ui_catalog.json').read_text());scan=json.loads((R/'analysis/ui3_apk_scan.json').read_text());p=json.loads((R/'assets/data/original_ui3_plans.json').read_text());res=json.loads((R/'analysis/ui3_resources.json').read_text())['resources']
assert scan['counts']=={'serialized_files':1003,'files_with_rects':223,'rects':3558,'verified_known':223} and not scan['omitted']
assert len(d['scenes'])==223 and sum(len(s['nodes']) for s in d['scenes'].values())==3558
assert d['counts']['image_fields']==1499 and d['counts']['label_fields']==701 and d['counts']['layout_groups']==230
with zipfile.ZipFile(R/'source_data/original_ui_scene_files.zip') as z:
 for s in d['scenes'].values():assert sha(z.read(s['source']))==s['sha256']
for m in scan['localization'].values():assert sha((R/m['file']).read_bytes())==m['sha256']
for m in res.values():assert sha((R/'assets'/m['file']).read_bytes())==m['sha256']
assert len(res)==24 and len(d['unresolved_resources'])==18
for name,plan in p.items():
 for e in plan:
  assert all(math.isfinite(x) for x in e['rect']) and min(e['rect'][2:])>0
  f=e.get('image',{}).get('file');assert not f or (R/'assets'/f).is_file(),f
 if name.startswith('pause'):
  a=[e for e in plan if 'action' in e];assert [e['action'] for e in a]==['home','music','sound','resume'];assert all(abs(e['rect'][2]*2730-300)<.001 and abs(e['rect'][3]*1536-300)<.001 for e in a)
  assert all(abs((b['rect'][0]-a['rect'][0])*2730-400)<.001 for a,b in zip(a,a[1:]));assert (51 if name[-2]=='1' else 56) in {e['id'] for e in plan};assert (55 if name[-1]=='1' else 60) in {e['id'] for e in plan}
assert 89 not in {e['id'] for e in p['settings']};assert [e['id'] for e in p['story'] if 'action' in e]==[69];assert any(e['id']==74 and 'label' in e for e in p['story'])
for rel,script in [('assets/data/original_ui_catalog.json','import_ui3_catalog.py'),('assets/data/original_ui3_plans.json','import_ui3_layout.py')]:
 before=(R/rel).read_bytes();subprocess.run([sys.executable,str(R/'tools'/script)],check=True);assert before==(R/rel).read_bytes(),rel
m=(R/'src/menu.rs').read_text();assert 'crate::source_ui::pause' in m and 'crate::source_ui::story' in m;assert 'crate::source_ui::settings' in (R/'src/menu_fidelity.rs').read_text()
print('UI3: 223 original scene records; 3558 transforms; 24 source images; 6 native render plans. Source/data checks only.')
