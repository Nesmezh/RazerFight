import sys,zipfile,json,hashlib
from pathlib import Path
with zipfile.ZipFile(sys.argv[1]) as z:
 n=z.namelist(); assert z.testzip() is None
 libs=[x for x in n if x.endswith('.so')]; assert libs and all(x.startswith('lib/arm64-v8a/') for x in libs),libs
 assert all(not any(bad in x for bad in ('libunity.so','libil2cpp.so')) for x in n)
 assert [x for x in n if x.endswith('.dex')]==['classes.dex']
 from add_save_bridge import check_dex
 check_dex(z.read('classes.dex'))
 assert 'assets/fight/clips.json' in n and 'assets/fight/dojo_bg.png' in n
 root=Path(__file__).resolve().parents[1]
 for rel in ('assets/data/original_dojo_ui.json','assets/data/original_menu_wheel.json','assets/data/original_ui2_layout.json','assets/data/original_ui_catalog.json','assets/data/original_ui3_plans.json'):
  assert z.read(rel)==(root/rel).read_bytes()
 for v in json.loads(z.read('assets/data/original_dojo_ui.json'))['sprites'].values():
  assert hashlib.sha256(z.read('assets/'+v['file'])).hexdigest()==v['sha256']
 for v in json.loads((root/'analysis/ui3_resources.json').read_text())['resources'].values():
  assert hashlib.sha256(z.read('assets/'+v['file'])).hexdigest()==v['sha256']
 scene=json.loads((root/'analysis/original_ui_scene_graph.json').read_text()); ui=json.loads((root/'analysis/ui_import_report.json').read_text())
 for key in scene['new_sprites']:
  v=ui['sprites'][key];assert hashlib.sha256(z.read('assets/'+v['file'])).hexdigest()==v['sha256']
 assert all('assets/'+x in n for x in ['data/content.json','data/arenas.json','audio/menu.mp3','maps/Map1_RF2.png','equipment/geometry.json','equipment/motion.bin','equipment/motion_index.json','equipment/moves.json','equipment/ranged.json','data/ui_icons.json','data/map_markers.json','original_ui/MenuButtons.Map_normal.png','original_ui/SettingsButtons.sound.png','original_ui/FightUI.HealthBar_Full.png'])
 assert z.read('assets/equipment/physics.json')==(Path(__file__).resolve().parents[1]/'assets/equipment/physics.json').read_bytes()
 for file in ('assets/data/combat_rules_preview11.json','assets/data/combat_hud_preview11.json'):
  assert z.read(file)==(Path(__file__).resolve().parents[1]/file).read_bytes()
 assert all('assets/equipment/'+f in n for f in ['ragdoll.json','ragdoll_depth.bin'])
 font_report=json.loads((Path(__file__).resolve().parents[1]/'analysis/font_report.json').read_text())
 assert len(font_report)==11
 local_fonts=list(font_report.values())
 for v in local_fonts:
  assert v['file'] in n and z.getinfo(v['file']).file_size==v['bytes'] and hashlib.sha256(z.read(v['file'])).hexdigest()==v['sha256'], v['file']
 audio=json.loads(z.read('assets/data/audio_complete.json')); assert audio['complete'] and len(audio['decoded'])==1429
 assert 'assets/data/audio_index.json' in n
 for h,meta in audio['decoded'].items():
  file='assets/audio/original/'+h+'.ogg'
  assert file in n and z.getinfo(file).file_size==meta['bytes']
  assert hashlib.sha256(z.read(file)).hexdigest()==meta['sha256']
 vfx=json.loads((Path(__file__).resolve().parents[1]/'analysis/vfx18_report.json').read_text())
 for file in ('assets/shaders/vfx_additive_preview20.wgsl','assets/shaders/silhouette_colored_preview20.wgsl','assets/data/vfx_additive_preview20.json','assets/data/original_dojo_materials_preview20.json'):
  assert z.read(file)==(Path(__file__).resolve().parents[1]/file).read_bytes()
 for file in ('assets/shaders/tmp_distance_field_preview22.wgsl','assets/data/tmp_preview22.json','assets/shaders/vfx_bloom_preview23.wgsl','assets/data/glow_preview23.json'):
  assert z.read(file)==(Path(__file__).resolve().parents[1]/file).read_bytes()
 for file in ('assets/data/materials_preview24.json','assets/data/ui_gradient_preview24.json','assets/shaders/ui_gradient_preview24.wgsl'):
  assert z.read(file)==(Path(__file__).resolve().parents[1]/file).read_bytes()
 recovered=json.loads((Path(__file__).resolve().parents[1]/'analysis/materials_preview24_report.json').read_text())
 assert z.read('assets/data/particles_preview28.json')==(Path(__file__).resolve().parents[1]/'assets/data/particles_preview28.json').read_bytes()
 assert z.read("assets/data/particles_preview29.json")==(Path(__file__).resolve().parents[1]/"assets/data/particles_preview29.json").read_bytes()
 for file,meta in recovered['textures'].items():
  assert hashlib.sha256(z.read('assets/'+file)).hexdigest()==meta['sha256']
 tmp=json.loads(z.read('assets/data/tmp_preview22.json'))
 for face in tmp['faces'].values():
  assert hashlib.sha256(z.read('assets/'+face['file'])).hexdigest()==face['source']['png_sha256']
 assert z.read('assets/data/magic_graphs_preview35.json')==(Path(__file__).resolve().parents[1]/'assets/data/magic_graphs_preview35.json').read_bytes()
 assert z.read('assets/data/magic_shop_preview36.json')==(Path(__file__).resolve().parents[1]/'assets/data/magic_shop_preview36.json').read_bytes()
 for file in ('assets/data/lighting_preview38.json','assets/data/lighting_preview38_1.json','assets/shaders/environment_light_preview38.wgsl','assets/shaders/environment_surface_preview38_2.wgsl'):
  assert z.read(file)==(Path(__file__).resolve().parents[1]/file).read_bytes()
 assert z.read('assets/shaders/ui_opaque_preview37_1.wgsl')==(Path(__file__).resolve().parents[1]/'assets/shaders/ui_opaque_preview37_1.wgsl').read_bytes()
 assert z.read('assets/shaders/ui_grayscale_preview37.wgsl')==(Path(__file__).resolve().parents[1]/'assets/shaders/ui_grayscale_preview37.wgsl').read_bytes()
 assert z.read('assets/data/magic_shop_preview36_fix.json')==(Path(__file__).resolve().parents[1]/'assets/data/magic_shop_preview36_fix.json').read_bytes()
 assert 'assets/data/vfx18.json' in n
 assert z.read('assets/data/vfx18.json')==(Path(__file__).resolve().parents[1]/'assets/data/vfx18.json').read_bytes()
 for v in vfx['atlases'].values():
  file='assets/'+v['file'];assert file in n and hashlib.sha256(z.read(file)).hexdigest()==v['sha256'],file
 live=json.loads((Path(__file__).resolve().parents[1]/'analysis/live_arenas_report.json').read_text())
 assert z.read('assets/data/cinematic.json')==(Path(__file__).resolve().parents[1]/'assets/data/cinematic.json').read_bytes()
 assert z.read('assets/data/live_arenas.json')==(Path(__file__).resolve().parents[1]/'assets/data/live_arenas.json').read_bytes()
 for v in live['textures'].values():
  file='assets/'+v['file'];assert file in n and hashlib.sha256(z.read(file)).hexdigest()==v['sha256'],file
 print('APK verified: ARM64, native Rust, required assets, no Unity/IL2CPP; Android SAF bridge only')
