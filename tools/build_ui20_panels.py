import json,pathlib
R=pathlib.Path(__file__).resolve().parents[1]
G={g['source'].split('/')[-1]:{r['path_id']:r for r in g['rect_transforms']} for g in json.loads((R/'analysis/original_rect_transforms.json').read_text())}
B={}
for name,group,i in [('items','level4',209),('table','level4',215),('properties','level4',242),('info','level4',241),('forge','level4',174),('forge_content','level4',234),('try','level4',173),('categories','90663fbf9fbb4ac428a716c16b8364d9',116),('category_bar','90663fbf9fbb4ac428a716c16b8364d9',88),('profile_items','level7',246),('profile_info','level7',222),('profile_perks','level7',282),('forge_properties','fe41db34f8e003c47889c70756134c6c',58),('forge_open','fe41db34f8e003c47889c70756134c6c',71)]:
 r=G[group][i]; B[name]={'source':group,'path_id':i,'name':r['name'],'size_delta':r['size_delta'],'anchored_position':r['anchored_position'],'anchor_min':r['anchor_min'],'anchor_max':r['anchor_max'],'pivot':r['pivot']}
(R/'assets/data/ui20_panels.json').write_text(json.dumps({'reference_canvas':[2730,1536],'panels':B},indent=2)+'\n')
