"""Shared source-bound Unity 2022 rendering state decoding.

Used by both the independent APK audit and the full source overlay.
No APK or Rust project access at import time.
"""
import math
import numpy as np

def as_pairs(value):
    if isinstance(value,dict):return list(value.items())
    if isinstance(value,list):
        return [(v.get("first"),v.get("second")) if isinstance(v,dict) else tuple(v)
                for v in value if isinstance(v,(dict,list,tuple))]
    return []

def camera_pptr(value):
    if not isinstance(value,dict):return None
    f,p=value.get("m_FileID"),value.get("m_PathID")
    return (f,p) if isinstance(f,int) and isinstance(p,int) else None

def source_xyz(v,keys):
    if not isinstance(v,dict):raise ValueError("vector fields unavailable")
    a=np.asarray([float(v[k]) for k in keys],dtype=np.float64)
    if not np.isfinite(a).all():raise ValueError("nonfinite source transform")
    return a

def source_trs(position,rotation,scale):
    p=source_xyz(position,"xyz")
    x,y,z,w=source_xyz(rotation,"xyzw")
    sc=source_xyz(scale,"xyz")
    if abs(x*x+y*y+z*z+w*w-1.)>1e-4 or np.any(sc==0.):
        raise ValueError("nonunit quaternion or singular transform")
    m=np.eye(4,dtype=np.float64)
    m[:3,:3]=np.asarray([
       [1.-2.*(y*y+z*z),2.*(x*y-z*w),2.*(x*z+y*w)],
       [2.*(x*y+z*w),1.-2.*(x*x+z*z),2.*(y*z-x*w)],
       [2.*(x*z-y*w),2.*(y*z+x*w),1.-2.*(x*x+y*y)]],dtype=np.float64)@np.diag(sc)
    m[:3,3]=p
    return m

def pptr_pair(value):
    if not isinstance(value,dict):return None
    f,p=value.get("m_FileID"),value.get("m_PathID")
    return (f,p) if isinstance(f,int) and isinstance(p,int) else None

def shader_depth_state(tree):
    parsed=tree.get("m_ParsedForm",{})
    out=[]
    for si,sub in enumerate(parsed.get("m_SubShaders",[])):
        for pi,pa in enumerate(sub.get("m_Passes",[])):
            state=pa.get("m_State",{})
            out.append({"subshader":si,"pass":pi,"name":state.get("m_Name"),
                "pass_type":pa.get("m_Type"),"gpu_program_id":state.get("gpuProgramID"),
                "serialized_render_queue":state.get("m_Queue"),
                "zwrite":state.get("zWrite"),"ztest":state.get("zTest"),
                "cull":state.get("culling"),"alpha_to_mask":state.get("alphaToMask"),
                "blend":state.get("rtBlend0"),"pass_tags":state.get("m_Tags"),
                "program_tags":pa.get("m_Tags"),"raw_state_keys":sorted(state),
                "subshader_tags":sub.get("m_Tags")})
    return {"name":parsed.get("m_Name",tree.get("m_Name")),"passes":out}

def scalar_shader_state(value):
    if not isinstance(value,dict):return {"literal":None,"property":None,"raw":value}
    return {"literal":value.get("val",value.get("m_Val")),
        "property":value.get("name",value.get("m_Name")),"raw":value}

def source_pass_state(tree):
    result=shader_depth_state(tree)
    parsed=tree.get("m_ParsedForm",{})
    for row in result["passes"]:
        sub=parsed["m_SubShaders"][row["subshader"]]
        pa=sub["m_Passes"][row["pass"]]
        state=pa.get("m_State",{})
        row["zwrite"]=scalar_shader_state(state.get("zWrite"))
        row["ztest"]=scalar_shader_state(state.get("zTest"))
        row["cull"]=scalar_shader_state(state.get("culling"))
        row["zclip"]=scalar_shader_state(state.get("zClip"))
        row["alpha_to_mask"]=scalar_shader_state(state.get("alphaToMask"))
        row["blend"]={key:scalar_shader_state(value) for key,value in
            (state.get("rtBlend0") or {}).items()}
        row["subshader_lod"]=sub.get("m_LOD")
        row["pass_name"]=pa.get("m_Name",state.get("m_Name"))
        row["pass_program_mask"]=pa.get("m_ProgramMask")
    return result

def tag_map(value):
    if not isinstance(value,dict):return {}
    return {str(k).lower():str(v) for k,v in as_pairs(value.get("tags",[]))}

def render_queue(tag,override):
    if isinstance(override,int) and override>=0:return override
    if not isinstance(tag,str):return None
    import re
    match=re.fullmatch(r"(Background|Geometry|AlphaTest|Transparent|Overlay)([+-]\d+)?",tag,re.I)
    if not match:
        return int(tag) if tag.isdecimal() else None
    base={"background":1000,"geometry":2000,"alphatest":2450,"transparent":3000,"overlay":4000}
    return base[match.group(1).lower()]+int(match.group(2) or 0)

def state_value(field,floats,ints):
    if not isinstance(field,dict):return None
    prop=field.get("property")
    if isinstance(prop,str) and prop and prop != "<noninit>":
        value=ints.get(prop,floats.get(prop))
    else:value=field.get("literal")
    if isinstance(value,(int,float)) and math.isfinite(value):return value
    return None

def source_camera_depth_policy(state,override,floats,ints,disabled):
    if not state:return {"eligible":None,"passes":[]}
    rows=[]
    for pa in state.get("passes",[]):
        tags=tag_map(pa.get("subshader_tags"))
        pass_tags=tag_map(pa.get("program_tags"))
        pass_tags.update(tag_map(pa.get("pass_tags")))
        queue=render_queue(tags.get("queue"),override)
        write=state_value(pa.get("zwrite"),floats,ints)
        light_mode=pass_tags.get("lightmode","").lower()
        disabled_pass=(pa.get("pass_name") in disabled or
            any(str(v).lower()==light_mode for v in disabled if light_mode))
        # Unresolved states remain unknown. A transparent queue is a
        # definitive exclusion, even if a different shader pass writes Z.
        eligible=None
        if queue is not None and queue>2500:eligible=False
        elif disabled_pass or write==0:eligible=False
        elif queue is not None and queue<=2500 and light_mode=="shadowcaster" and write==1:
            eligible=True
        rows.append({"subshader":pa["subshader"],"pass":pa["pass"],"queue":queue,
            "light_mode":light_mode,"zwrite":write,
            "ztest":state_value(pa.get("ztest"),floats,ints),
            "blend":{k:state_value(v,floats,ints) for k,v in (pa.get("blend") or {}).items()},
            "eligible":eligible})
    # Multiple subshaders can be platform dependent. Only claim exclusion
    # when all decoded candidates are excluded; selected subshader/pass
    # and fallback shader still need the actual native binding.
    return {"eligible":False if rows and all(r["eligible"] is False for r in rows) else None,
        "passes":rows}

def self_test():
    assert render_queue("Transparent",-1)==3000
    assert render_queue("Geometry+25",-1)==2025
    assert render_queue("AlphaTest-5",-1)==2445
    assert render_queue("Transparent",2000)==2000
    assert render_queue("Geometry+bad",-1) is None
    assert state_value({"literal":0.,"property":""},{},{})==0.
    # Serialized Unity state uses <noninit> for literal, non-property fields.
    assert state_value({"literal":0.,"property":"<noninit>"},{},{})==0.
    assert state_value({"literal":4.,"property":"<noninit>"},{},{})==4.
    assert state_value({"literal":5.,"property":"<noninit>"},{"_SrcBlend":1.},{})==5.
    assert state_value({"literal":0.,"property":"_ZWrite"},{"_ZWrite":1.},{})==1.
    assert state_value({"literal":0.,"property":"_ZWrite"},{},{}) is None
    sample={"m_ParsedForm":{"m_Name":"test","m_SubShaders":[{"m_Tags":{"tags":[["QUEUE","Transparent"]]},"m_Passes":[{"m_State":{"zWrite":{"val":0.,"name":""},"zTest":{"val":4.,"name":""}}}]}]}}
    state=source_pass_state(sample)
    assert source_camera_depth_policy(state,-1,{},{},[])["eligible"] is False
    assert state["passes"][0]["ztest"]["literal"]==4.
    sample["m_ParsedForm"]["m_SubShaders"][0]["m_Passes"][0]["m_State"]={
        "zWrite":{"val":0.,"name":"<noninit>"},"zTest":{"val":4.,"name":"<noninit>"},
        "rtBlend0":{"srcBlend":{"val":5.,"name":"<noninit>"},"destBlend":{"val":10.,"name":"<noninit>"}}}
    decoded=source_camera_depth_policy(source_pass_state(sample),-1,{},{},[])["passes"][0]
    assert decoded["zwrite"]==0. and decoded["ztest"]==4. and decoded["blend"]=={"srcBlend":5.,"destBlend":10.}
    m=source_trs({"x":2.,"y":3.,"z":4.},{"x":0.,"y":0.,"z":0.,"w":1.},{"x":1.,"y":1.,"z":1.})
    assert np.array_equal(m@np.array([0.,0.,1.,1.]),[2.,3.,5.,1.])

if __name__=="__main__":
    self_test()
    print("Original rendering decoder self-tests passed.")
