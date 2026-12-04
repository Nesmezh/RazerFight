"""Read the actual serialized toggle hierarchy from the original UI catalog."""
import json,math
from pathlib import Path
KEYS=("anchor_min","anchor_max","anchored_position","size_delta","pivot")
def source_toggle(catalog):
    candidates=[]
    for key,scene in catalog["scenes"].items():
        nodes={n["path_id"]:n for n in scene["nodes"]}
        for n in nodes.values():
            if n["name"]=="TgglDisciple":candidates.append((key,scene,nodes,n))
    if len(candidates)!=1:raise RuntimeError(f"Expected one TgglDisciple, found {len(candidates)}")
    key,scene,nodes,toggle=candidates[0]
    def chain(n):
        result=[];seen=set()
        while n["path_id"] not in seen:
            seen.add(n["path_id"])
            if not all(k in n and n[k] is not None for k in KEYS):break
            row={k:n[k] for k in KEYS}
            if not all(len(v)==2 and all(math.isfinite(x) for x in v) for v in row.values()):
                raise ValueError(n["name"])
            row["path_id"]=n["path_id"];row["name"]=n["name"]
            row["local_scale"]=n.get("local_scale")
            row["local_rotation"]=n.get("local_rotation")
            result.append(row)
            parent=n["parent"]
            if parent[0]!=0 or parent[1] not in nodes:break
            n=nodes[parent[1]]
        return list(reversed(result))
    children=[nodes[p[1]] for p in toggle["children"] if p[0]==0 and p[1] in nodes]
    candidates=[(n,c["image"]) for n in [toggle]+children for c in n["components"] if (c.get("image") or {}).get("resource_name")=="MenuButtons.btn_disciple"]
    if len(candidates)!=1:raise RuntimeError("Original disciple image reference not unique")
    image,art=candidates[0]
    return {"scene":key,"source":scene["source"],"sha256":scene["sha256"],
      "reference_canvas":catalog["reference_canvas"],"toggle":chain(toggle),"image":chain(image),
      "disciple":art["file"],"bag":"original_ui/MenuButtons.btn_punching_bag.png"}
def write(root):
    root=Path(root);a=root/"assets"
    data=source_toggle(json.loads((a/"data/original_ui_catalog.json").read_text()))
    for key in ("disciple","bag"):
        if not (a/data[key]).is_file():raise RuntimeError("Missing source artwork "+data[key])
    (a/"data/original_training_toggle.json").write_text(json.dumps(data,indent=2),encoding="utf-8")
    print("DOJO_TOGGLE_LAYOUT",json.dumps(data,ensure_ascii=True))
    return data
