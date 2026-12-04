#!/usr/bin/env python3
"""Share original leaf controller data with Home; bind source camera limits.
The native camera framing equation and Unity particle RNG are not decoded."""
import hashlib
import json
import math
import os
import zipfile
import struct
from pathlib import Path
import xml.etree.ElementTree as ET
from original_rendering_core import (
    as_pairs, camera_pptr, source_xyz, source_trs, pptr_pair, shader_depth_state, scalar_shader_state, source_pass_state, tag_map, render_queue, state_value, source_camera_depth_policy, self_test as rendering_decoder_self_test,
)
rendering_decoder_self_test()
R=Path.cwd()
D=R/"assets/data"
def load(p):return json.loads(p.read_text(encoding="utf-8"))
def save(p,v):p.write_text(json.dumps(v,ensure_ascii=False,indent=2),encoding="utf-8")
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def replace(s,a,b):
    if s.count(a)!=1:raise RuntimeError(f"Expected one anchor, found {s.count(a)}: {a[:160]}")
    return s.replace(a,b,1)
def patch(path,a,b):
    p=R/path;p.write_text(replace(p.read_text(encoding="utf-8"),a,b),encoding="utf-8")

xml=R/"source_data/config/locations/autumn/autumn_params.xml"
source=ET.parse(xml).getroot()
camera_xml=R/"source_data/config/internalSettings.xml"
camera=ET.parse(camera_xml).getroot().find("Camera/CameraSettings").attrib
assert camera["CameraNode"]=="COM" and camera["BindingNode"]=="NPivot"
assert all(float(camera[k])>0 for k in ("MaxWidth","BindingLength","MaxWidthDelta"))
cinematic=load(D/"cinematic.json")
assert cinematic["camera"]==dict(camera)
manifest=load(D/"autumn_dojo_ui.json")
arena=load(D/"live_arenas_autumn_full.json")["autumn"]
profiles=[load(D/f"particles_preview{v}.json") for v in (28,29,30)]
leaves=[]
layer_ids=[]
layer_indices=[]
for li,l in enumerate(source.findall("Layer")):
    for ei,e in enumerate(l):
        if e.tag in ("Image","SimpleEffect"):
            layer_ids.append(li)
            layer_indices.append(ei)
        if e.tag not in ("NewParticleEffect","ParticleEffect"):continue
        name=e.get("ClassName")
        p,m,g=(v[name] for v in profiles)
        assert m["rotation_enabled"] and g["force_enabled"]
        row=next(o for o in arena["objects"] if (o["layer"],o["index"])==(li,ei))
        assert row["name"]==name and row["source_attrs"]==dict(e.attrib)
        assert row["factor"]==float(l.get("Factor"))
        file=R/"assets"/p["file"]
        assert file.is_file()
        count=max(1,min(p["max_particles"],math.ceil(p["rate"]*p["life"][1])+1))
        leaves.append({"name":name,"layer":li,"index":ei,"file":p["file"],
            "count":count,"sha256":sha(file),"source_xml":dict(e.attrib),"factor":row["factor"],
            "rate":p["rate"],"life":p["life"],"size":p["size"]})
assert {l["name"] for l in leaves}=={"leafs_red","leafs_orange","leafs_red_small","leafs_orange_small"}
assert len(layer_ids)==len(manifest["layers"])
for layer,li,ei in zip(manifest["layers"],layer_ids,layer_indices):
    layer["source_layer"]=li
    layer["source_index"]=ei
    source_layer=source.findall("Layer")[li]
    layer["native_layer"]={"factor":float(source_layer.get("Factor")),"scaling":source_layer.get("Type")=="2" or source_layer.get("Scaling")=="1"}
    original=source.findall("Layer")[li][ei]
    assert layer["source_xml"]==dict(original.attrib)
    assert layer["name"]==original.get("ClassName")
front_layers={l["source_layer"] for l in manifest["layers"] if l["front"]}
assert all(e["layer"] not in front_layers for e in leaves)
viewer=manifest["viewer"]
center=(float(viewer["PlayerPositionX"])+float(viewer["EnemyPositionX"]))/2
assert center==manifest["world"][0]/2
manifest["leaves"]=leaves
manifest["camera"]={"max_width":float(camera["MaxWidth"]),
    "binding_length":float(camera["BindingLength"]),"max_width_delta":float(camera["MaxWidthDelta"]),
    "center_x":center}
save(D/"autumn_dojo_ui.json",manifest)

# Expose the existing recovered source particle sampler, not its procedural
# fallback. If any controller binding is absent, do not draw a fake particle.
p=R/"src/live_arenas.rs";s=p.read_text(encoding="utf-8")
s+=r'''
/// Home and the autumn practice arena sample identical original controllers.
pub(crate) fn autumn_leaf_sample(db:&LiveArenas,layer:usize,index:usize,slot:usize,count:usize,seconds:f32)->Option<(Vec2,Vec2,f32,Color)>{
 let arena=db.get("autumn")?;
 let o=arena.objects.iter().find(|o|o.layer==layer&&o.index==index)?;
 if !matches!(o.name.as_str(),"leafs_red"|"leafs_orange"|"leafs_red_small"|"leafs_orange_small"){return None;}
 let p=o.controller.as_ref()?;
 if p.motion.is_none()||p.spatial.is_none()||count!=o.particle_count()||slot>=count{return None;}
 let mut sprite=Sprite::default();
 let mut transform=Transform::default();
 if !source_particle(o,p,slot,count,seconds,0.,0.,0.,&mut sprite,&mut transform){return None;}
 let size=sprite.custom_size?;
 let (_,_,angle)=transform.rotation.to_euler(EulerRot::XYZ);
 Some((transform.translation.truncate(),size,angle,sprite.color))
}
#[cfg(test)]
mod autumn_menu_leaf_tests{
 use super::*;
 #[test]fn all_four_source_leaf_controllers_sample_without_fallback(){
  let db=LiveArenas::load();
  let a=db.get("autumn").unwrap();
  for (layer,index,name) in [(0,1,"leafs_red_small"),(0,2,"leafs_orange_small"),(1,1,"leafs_red"),(1,2,"leafs_orange")]{
   let o=a.objects.iter().find(|o|o.layer==layer&&o.index==index).unwrap();
   assert_eq!(o.name,name);let count=o.particle_count();
   assert_eq!(count,15);
   let mut seen=false;
   for i in 0..count{if let Some((pos,size,angle,_))=autumn_leaf_sample(&db,layer,index,i,count,1.){
    assert!(pos.is_finite()&&size.is_finite()&&size.min_element()>0.&&angle.is_finite());seen=true;
   }}
   assert!(seen,name);
  }
 }
}
'''
# assert! expects a literal format string.
s=s.replace("assert!(seen,name);",'assert!(seen,"{name}");')
p.write_text(s,encoding="utf-8")

p=R/"src/original_dojo.rs";s=p.read_text(encoding="utf-8")
s=replace(s,"struct Layer{file:Option<String>,","struct Layer{#[serde(default)]source_layer:usize,#[serde(default)]source_index:usize,#[serde(default)]native_layer:Option<NativeLayer>,file:Option<String>,")
s=replace(s,'#[derive(Deserialize)]struct Dojo{world:[f32;2],floor:f32,player_x:f32,viewer:Viewer,layers:Vec<Layer>,#[serde(default="shop_color")]color:[f32;3]}',
'''#[derive(Deserialize)]struct Leaf{layer:usize,index:usize,file:String,count:usize,factor:f32}
#[derive(Deserialize)]struct CameraBinding{max_width:f32,binding_length:f32,max_width_delta:f32,center_x:f32}
#[derive(Deserialize)]struct Dojo{world:[f32;2],floor:f32,player_x:f32,viewer:Viewer,layers:Vec<Layer>,#[serde(default="shop_color")]color:[f32;3],#[serde(default)]leaves:Vec<Leaf>,camera:Option<CameraBinding>}''')
s=replace(s,"pub struct DojoCanvas{aspect:f32}","pub struct DojoCanvas{aspect:f32,home:bool}")
s=replace(s,"DojoCanvas{aspect:w/h}","DojoCanvas{aspect:w/h,home:preview.is_some()}")
s=replace(s,' for l in d.layers.iter().filter(|l|!l.front){art(c,canvas,server,l);}',
''' // Merge source image and particle objects in exact XML order instead of
 // drawing all particles at the end of their layer.
 for (_,_,image,emitter) in background_order(d,preview.is_some()){
  if let Some(l)=image{art(c,canvas,server,l);}
  if let Some(e)=emitter{spawn_leaves(c,canvas,server,e);}
 }''')
s=replace(s,"let (x,y)=cover(size.x,size.y,canvas.aspect);",
'''let (x,y)=if canvas.home{home_cover(size.x,size.y,data())}else{cover(size.x,size.y,canvas.aspect)};''')
s+=r'''
fn background_order(d:&Dojo,with_leaves:bool)->Vec<(usize,usize,Option<&Layer>,Option<&Leaf>)>{
 let mut order:Vec<_>=d.layers.iter().filter(|l|!l.front).map(|l|(l.source_layer,l.source_index,Some(l),None)).collect();
 // Ordinary shop background keeps its existing order and has no particles.
 if with_leaves{
  order.extend(d.leaves.iter().map(|e|(e.layer,e.index,None,Some(e))));
  order.sort_by_key(|r|(r.0,r.1));
 }
 order
}
#[derive(Component)]
pub struct DojoLeaf{layer:usize,index:usize,slot:usize,count:usize,factor:f32,elapsed:f32}
fn spawn_leaves(c:&mut Commands,p:Entity,server:&AssetServer,e:&Leaf){
 let image=server.load(e.file.clone());
 for slot in 0..e.count{
  let leaf=c.spawn((DojoLeaf{layer:e.layer,index:e.index,slot,count:e.count,factor:e.factor,elapsed:0.},
   node([0.,0.,0.,0.]),ImageNode::new(image.clone()),Transform::default(),
   Visibility::Hidden,FocusPolicy::Pass)).id();
  attach(c,p,leaf);
 }
}
pub fn animate_leaves(time:Res<Time<Real>>,db:Res<crate::live_arenas::LiveArenas>,view:Query<&ComputedNode,With<DojoViewport>>,
 mut q:Query<(&mut DojoLeaf,&mut Node,&mut ImageNode,&mut Transform,&mut Visibility)>){
 let d=data();let [w,h]=d.world;
 let Ok(view)=view.single()else{return};let screen=view.size();if screen.min_element()<=0.{return;}
 let Some((projection,frame))=home_frame(screen.x,screen.y,d)else{return};
 for (mut f,mut n,mut img,mut tr,mut vis) in &mut q{
  f.elapsed+=time.delta_secs().min(0.1);
  let sample=crate::live_arenas::autumn_leaf_sample(&db,f.layer,f.index,f.slot,f.count,f.elapsed);
  let Some((pos,size,angle,color))=sample else{*vis=Visibility::Hidden;continue;};
  let rect=[0.5+(pos.x-size.x*0.5)/w,0.5+(-pos.y-size.y*0.5)/h,size.x/w,size.y/h];
  set_rect(&mut n,layer_rect(rect,d.world,projection,frame,NativeLayer{factor:f.factor,scaling:false}));
  tr.rotation=Quat::from_rotation_z(angle);
  img.color=color;*vis=Visibility::Inherited;
 }
}
/// Source camera width cap, centered on the authored ModelsViewer anchors.
/// This is a fixed menu-camera adapter, not the recovered native tracking law.
fn home_cover(w:f32,h:f32,d:&Dojo)->(f32,f32){
 if w<=0.||h<=0.{return (1.,1.);}
 let Some(cam)=&d.camera else{return cover(w,h,d.world[0]/d.world[1]);};
 let [world_w,world_h]=d.world;
 let aspect=w/h;
 let visible_h=world_h.min(cam.max_width/aspect);
 // On extreme aspect ratios preserve the source floor rather than crop it
 // entirely. Native device-specific framing has not been recovered.
 if visible_h<=world_h-2.*d.floor{return cover(w,h,world_w/world_h);}
 let scale=h/visible_h;
 (world_w*scale/w,world_h*scale/h)
}
#[cfg(test)]mod autumn_camera_tests{
 use super::*;
 #[test]fn source_camera_and_leaf_bindings(){
  let d=data();let c=d.camera.as_ref().unwrap();
  assert_eq!(c.max_width,1100.);assert_eq!(c.binding_length,100.);assert_eq!(c.max_width_delta,50.);
  assert_eq!(c.center_x,(d.player_x+d.viewer.enemy_x)*0.5);
  assert_eq!(d.leaves.len(),4);assert_eq!(d.leaves.iter().map(|l|l.count).sum::<usize>(),60);
  assert!(shop_data().camera.is_none()&&shop_data().leaves.is_empty());
  let ordered=background_order(d,true);
  assert!(ordered.windows(2).all(|p|(p[0].0,p[0].1)<(p[1].0,p[1].1)));
  assert_eq!(ordered.iter().filter_map(|p|p.3.map(|e|(e.layer,e.index))).collect::<Vec<_>>(),vec![(0,1),(0,2),(1,1),(1,2)]);
  assert!(background_order(shop_data(),false).iter().all(|p|p.3.is_none()));
  for (w,h) in [(640.,360.),(1536.,691.),(2400.,1080.),(2560.,1080.)]{
   let (x,y)=home_cover(w,h,d);
   assert!((w*x/(h*y)-d.world[0]/d.world[1]).abs()<0.00001);
   assert!(d.world[0]/x<=c.max_width+0.01);
   assert!(d.world[1]/y>d.world[1]-2.*d.floor);
  }
 }
}
'''
p.write_text(s,encoding="utf-8")
patch("src/lib.rs","(original_dojo::fit,original_dojo::animate).after(menu::draw)","(original_dojo::fit,original_dojo::animate,original_dojo::animate_leaves).after(menu::draw)")

# Dojo practice alone uses the original width cap, not the earlier requested
# +10% battle camera zoom-out. Keep the existing battle camera untouched.
p=R/"src/cinematic.rs";s=p.read_text(encoding="utf-8")
sig="fn target(lo:f32,hi:f32,top:f32,aspect:f32,focus:f32,close:bool)->(f32,f32,f32){"
s=replace(s,sig,'''fn target(lo:f32,hi:f32,top:f32,aspect:f32,focus:f32,close:bool)->(f32,f32,f32){
 target_scaled(lo,hi,top,aspect,focus,close,BATTLE_VIEW_SCALE)
}
fn target_scaled(lo:f32,hi:f32,top:f32,aspect:f32,focus:f32,close:bool,view_scale:f32)->(f32,f32,f32){''')
s=replace(s,".min(max_width)*BATTLE_VIEW_SCALE;",".min(max_width)*view_scale;")
s=replace(s,"let (center,height,y)=target(l0.min(l1),h0.max(h1),t0.max(t1),aspect,focus,close);",
'''let dojo_practice=s.training&&s.stage.is_none()&&s.arena.as_deref().is_none_or(|id|matches!(id,"dojo"|"autumn"));
   let view_scale=if dojo_practice{1.}else{BATTLE_VIEW_SCALE};
   let (center,height,y)=target_scaled(l0.min(l1),h0.max(h1),t0.max(t1),aspect,focus,close,view_scale);''')
s=replace(s,".min(max_width*BATTLE_VIEW_SCALE/aspect);",".min(max_width*view_scale/aspect);")
s+=r'''
#[cfg(test)]mod dojo_practice_camera_tests{
 use super::*;
 #[test]fn dojo_cap_does_not_change_other_battle_zoom(){
  for aspect in [1.77,2.1,2.4]{
   let (_,h,_)=target_scaled(-400.,400.,240.,aspect,0.,false,1.);
   let (_,battle,_)=target(-400.,400.,240.,aspect,0.,false);
   assert!(h*aspect<=1100.01);assert!((battle/h-BATTLE_VIEW_SCALE).abs()<0.00001);
  }
 }
}
'''
p.write_text(s,encoding="utf-8")
# Retain exact source camera and Dojo controller identifiers from the original
# scene catalog as evidence for later native decoding. Do not assign arbitrary
# serialized byte offsets to projection or runtime fields.
graph=load(R/"analysis/original_ui_scene_graph.json")
evidence=[]
for scene in graph["scenes"]:
    for n in scene["nodes"]:
        for c in n["components"]:
            name=c.get("script","") or ""
            if c["class_id"]==20 or "camera" in name.lower() or "dojo" in name.lower():
                evidence.append({"source":scene["source"],"node":n["name"],"node_id":n["path_id"],"component":c})
# Compare the retained camera and arena XML with the actual runner APK.
apk=Path(os.environ["RF_ORIGINAL_APK"])
if apk.is_dir():apk=apk/"SF2_mod.apk"
xml_evidence={}
if apk.is_file():
    with zipfile.ZipFile(apk) as z:
        names=z.namelist()
        for src in (xml,camera_xml):
            suffix=str(src.relative_to(R/"source_data/config")).replace(os.sep,"/")
            candidates=[n for n in names if n.endswith("/"+suffix)]
            matching=[n for n in candidates if hashlib.sha256(z.read(n)).hexdigest()==sha(src)]
            xml_evidence[suffix]={"sha256":sha(src),"matching_apk_entries":matching}
print("Autumn XML source evidence:",json.dumps(xml_evidence,ensure_ascii=False))
# Native camera decoding from the user-supplied ARM64 ELF + metadata.
# Recheck identical executable regions in the exact APK before using the port.
NATIVE_SHA="989303f321fc6abfc8dc4e7a15fb348b5038adc2a042b93aa7f7d36de98ed4d9"
METADATA_SHA="2bd627b8e4170f7a30ff596ca2fda7c75a4e1edb2a5d4774c1b105ccc0ffcad2"
regions=[
 ("FJBGJKLAEGA.NOHFANBIAJM.parent_particle",0x317ce74,0x134,"878806dc4eec088746cd871970f0260f78732b63822e09fcbcc24f3049a74446"),
 ("FJBGJKLAEGA.BJHHAGFEIMM.parent_picture",0x317cad0,0x15c,"d825856e48eff294e693b91c6506337b7da17dcc5cc4b21a71cf30cc2a353e69"),
 ("FJBGJKLAEGA.ctor.layer_transform",0x317cc2c,0x1c4,"346ca8916ae7aea8a79b3849c4247fec5c030afcb2984fe561c1746e8b559bf1"),
 ("BJAHDOHJIKI.ctor.scene_parent",0x318b634,0x13c,"6fc313bdab8eacc893dfcbec6a78797de0a0016da541d4ba2ef1362a2916eda4"),
 ("BJAHDOHJIKI.layer_update",0x318a404,0x5c,"0e8511d7ad1b4ee7e26dadbe4f43875bbb2dd3a967957f0d295ee7af2d3f578d"),
 ("TransformExtensions.SetLocalPositionZ",0x343123c,0x4c,"3413229183c2aaf71a2c86da8111d4f58dbc3217596cb466623d431252ebbb9c"),
 ("MNEPLHNCLAF.APMLMBAGKDC",0x3132b84,0x250,"5eb69533407131d8e41b907e10d52f2fc35f4a3ee67a70e4f3c80446d1b2aa2d"),
 ("OCBIBHDKAFE.ctor",0x31ecd30,0x1b4,"272f44c0125d7d05ad24ba8e64d43bf89f2f8bcbf17c41b8abbf251141099eb3"),
 ("OCBIBHDKAFE.PDMOEFBNJKI",0x31ecfb8,0x238,"cd1ac756266691698eddaf01436bab63afa934b48745fcf449755df76c661caa"),
 ("OCBIBHDKAFE.KBPCKBANEJL",0x31ed734,0xdc,"a330d5233904ce53ca127492947d3df6966091bb2569e11f21e0b502069d866c"),
 ("OCBIBHDKAFE.NAKIMBDKMKM",0x31ed82c,0x3c8,"ce00cc29a18771d72dc6c35e468ae8b9a614b5b29443cbdcbae76bca43e15364"),
 ("UnityEngine.ParticleSystem.Simulate_three_args",0x3bc5c10,0x68,"fef0195cc35210033a9629f513e29348bb3a4aa88e5125227d57732930bcc321"),
 ("UnityEngine.ParticleSystem.Simulate_one_arg",0x3bc5cd4,0x58,"ac3e75c5d2842a6ec95ca31fe3a702396ab70f58ec99f8758e52e308bf31dabc"),
 ("DojoScene.FixedUpdate",0x3108844,0x1c,"a7d9d9f8d59e320255770eda6a38f7a9d78d04a3ba02e3370632b3e4de579c72"),
 ("CPPLNBDPBGM.MCHCIFLLNLO",0x34ec2e4,0xe8,"444aaaf3bc76cc7c015b6c1f0fc78f0435c32e7de99e3b03c23e671555ee4f5d"),
 ("OOJNGNDHFKF.ALMCELPPLOF",0x33cb908,0x210,"c2e5602566c2986fc6f44394f0f2406211b6eedd7e10d25ebf3c6ce13eb8526f"),
 ("BJAHDOHJIKI.CEPBMJEECNN",0x318b3e4,0x250,"dd22ea1d54c3184e4d28b953a66825bdf95e82937e5ec1a7d54c48cbffc9ce3f"),
 ("OBGKPOKNPBH.HNCMACIKHHJ",0x30bc8f8,0x70,"de9d7f2cb93a77f50af2fc138a394394110987205f5763142b1575d8e13fc63f"),
 ("BJAHDOHJIKI.FPCGLHGCLJP",0x318a060,0x5a4,"760c675144cdebf8a4ba3816a6d76d917588cb4aec567ee707cc19e4e5f18de4"),
 ("BJAHDOHJIKI.PDOHDNLKFFM",0x318a604,0x50,"0d733f42255519d2a74174df8443a5411461c2e426e0c5dd1c79c9c715e2be45"),
 ("BJAHDOHJIKI.GBKMLLEOKDN",0x318a654,0xdc,"a7757773f5a3ef7f991900515e2d69a8e8d69bfdd02ed645c991acc5df0fd6ac"),
 ("BNCMGAJIOCB.BKOAMLCILNH",0x32d513c,0x5c,"4acb8ae90371e191fe82e6e2e2f03455bb21a542d5d570eeb60a70474debe07d"),
 ("MKOAKJBABIJ.BCJBEELDLAB",0x32b82d4,0x1c,"7b4ba7d1d1207597c35f72d4a27de1e877c45384cbed8167975d28b6483577ab"),
 ("IINCCLPPDFL.GCIDEHKIHCP",0x3125948,0x64,"1115b3626be19971dd08b1b0caeeca2f3db0bf0368253f1df76a51346670e105"),
 ("Util.EJOHDLOJOFF",0x30f7ba0,0x8,"978be4c24d409b61d38dcc0da6384ec439a4d7ea0c344e53facd54805e84980e"),
 ("Util.GFDPBKANCJO",0x30f8030,0x10,"85f92f919fcfacc89e968ef9f0507717a02f2dfec9d98e782a31d1d754e3b74f"),
 ("FJBGJKLAEGA.IJGKAKEEFKM",0x317c618,0x98,"1098bf4b993c8b50b8ad6375b89b7b08443ac186059867e81e4869c5d89b5d45"),
 ("FJBGJKLAEGA.PCDGMOJPACE",0x317cfa8,0x40,"d199290972f768f11aa96a4e5b62788df4239db27edf36c9efe2e36638f26ef6"),
 ("FJBGJKLAEGA.HNGOMDIHAKJ",0x317ca30,0x98,"ee3febb161e3e743a01e6d3d679f93a27aac725ad65d3add821a1e91e24ad4b5"),
 ("WideScreenController.GetVisibleSceneWidth",0x30e3bc0,0x1c,"889a0869b08a285dbc1afd031631a9dcf2d84d8d3c9483e465fef0f55ff5376a"),
 ("WideScreenController.ShouldRenderBorders",0x30d03d0,0x3c,"e0fd6454fbba7a4ecbb71170c33f21e57382fed495bc4a90206add6142daeba9"),
 ("CPPLNBDPBGM.AJJONIOCIKI",0x34f29f4,0x1c,"1d06b3f8e7a85d82ef41380ad4c28b9aa320c89c3140a5b5333b1d5bd83efacd"),
 ("BJAHDOHJIKI.EEEJHDMDJBG",0x318a730,0x1a8,"e6bdb61678552d97638b4bc8a0c21766d37d1ce0379400d33bb3f8e1e2c11263"),
 ("CPPLNBDPBGM.camera_pause_registration",0x34e5db8,0x94,"84bcd35d87556f6cd3b24f5874e0ba5f6a1476c45bf18ade2d6c4b9e818710cd"),
 ("CPPLNBDPBGM.HKIAHGFHMIK",0x34f5eac,0x84,"45fea92ad1d0c7ca90be4843f1afe76edcb5d8202c2780858a17563bfd7314e1"),
 ("CPPLNBDPBGM.OFHMJAKPEDJ",0x34e99f0,0x88,"c423a585a6400362563adf2bff85e98dd2c2cb9dc78d4dea3402301ef00ed46b"),
 ("CPPLNBDPBGM.NAKIMBDKMKM",0x34eee70,0x3c,"df57d3239817da228ef6e688e9f8e0bffce1ef740a1ec4c72a60f5eada0d0a70"),
 ("PreFight.OnFightPause",0x31e47fc,0x98,"c679afca0add8d9e6a9f67bfbdd8d73a631c9a50b151b00f7479fe4ab44ad04c"),
 ("OBGKPOKNPBH.BAAJNFCFKFF",0x30bcce0,0x8c,"c0ae72def399768f76c7724e8685a85539788f806296acb3e653ad4319f6d404"),
 ("CPPLNBDPBGM.PMOCNMLHJMA.camera_subscriptions",0x34eeb38,0xb4,"0239faf48408b352b267ecd0be537cd46cf5ca3c80826ac9f5bdb3b6b8684eaf"),
 ("PNKMEDPCHND.ZoomEffect_constructor",0x3339c24,0x40,"9d8b1b6b27b667a9d542748ac05414db5f4887c069b41cfd44c2718cf9863c08"),
 ("PNKMEDPCHND.ShakeScreen_constructor",0x3339ee4,0x40,"60794047a0d71e76cb96efada7506c28b98ba5c7b2624964b04c99ceef9cfc68"),
 ("FCIPHNGCHFF.ALMCELPPLOF",0x334fa58,0xe8,"709b69fc4fd0061a588a8393c83bcdd97eda136705bf174f57a7673461c66999"),
 ("CPPLNBDPBGM.BHEHPMNFPNL",0x34e86e4,0x24c,"beb40658d86bb51ba011ef9e170a64fd356f89044a25f14895ec0deb03e7f8e5"),
 ("CPPLNBDPBGM.NMEHCCCFLHG.effect_selection",0x34f44c4,0x70,"a7f6b14dc499134afcaf1167e9fd68b6bd14e228620c73e7731e0894b13b98a5"),
 ("CPPLNBDPBGM.NMEHCCCFLHG.critical_pair",0x34f4238,0x24,"e5a66e339b33220f115d9e7ead669f7409ec0300c7d64064fa0dc1fa939d5d17"),
 ("CPPLNBDPBGM.POBKPDNAIIF",0x34e86ac,0x38,"fda087f1be9778e28c2964ad42c42805b9f645c4a47fb8c52307521180495ee2"),
 ("CPPLNBDPBGM.KHMJBDMFGHP",0x34f2b2c,0x24,"66b6ac14dd9f3471e7322aa2dac3406bf1e2d00ad4c6e73913f007cb6885bebb"),
 ("CPPLNBDPBGM.GODOIPJPGIJ",0x34f5e40,0x24,"a8491a231c4691a4386e08f419179ab02c5ad50cbb323f0334859d5315e234e4"),
 ("OBGKPOKNPBH.NLIANGOKHHM",0x30bc81c,0xdc,"c526d338d8ae5b5dab43c97f8fd0cc78da8c9353993f3228a75ac2d9043df439"),
 ("OBGKPOKNPBH.BOGLPLOMOIL",0x30bdd48,0x90,"8c25db6c8945e48c12371ed8fc3fe32201647f28e8678c186f4cf9082907f23b"),
 ("OBGKPOKNPBH.NAKIMBDKMKM.tick_order",0x30bd6b0,0x38,"b22a6d6ec8d843fa92336db2722bb2c0acc4c80baa853292f160a9d7115190c1"),
 ("BuildSettingsExtension.EvaluateAmplitudeFactor",0x3123d80,0x90,"3b64d40547f12469eb91091fb7e4676bbf06acd16c3c9cb845d1475c1f464729"),
 ("BuildSettingsExtension.EvaluateFrequencyFactor",0x3123e10,0x90,"b57a1daad0641e7e2201ce4508c9d0792617a1c99d828b9250a157c1ed34d9d2"),
 ("Util.JJENFFOHPPB",0x30f784c,0xfc,"f929d37300a3beae020e3ecb2066829184b53c22b6925dd480dec286319416b2"),
 ("KJEHICIEGHP.cctor",0x1cd4a3c,0x13c,"801ac3d7357e571e79b503b2812c8bee55e4478c4e82caefbff6e358db4787e0"),
 ("KJEHICIEGHP.LGINOILFJGG",0x1cd5a64,0x10c,"f38724c6c055b4301bdb43ea315dce5d92dd2c08fef89889ef6cb1c31ce60535"),
 ("Screen.physical_diagonal",0x1cd446c,0xac,"611ca7842a00087bf983cf4d1cf3150e287a6f29afeea060788b4ed3575bba37"),
 ("BJAHDOHJIKI.PFFHHKACECF",0x318b3b8,0x8,"4be95efdfa62b814a282a0fbcc71ff61edddf338b2a4363ec4681091a6761699"),
 ("OBGKPOKNPBH.JKNIHBAKKNB",0x30bc758,0x84,"0d3b8e66787b159d3ca434122fd4b345ae3d76f23b1998b07a3c63d006d3e099"),
 ("OBGKPOKNPBH.IIAFMMAMDMI",0x30bc9a4,0x204,"204b361e322545cf0aa6fcfd0f2912771ecfc8d6c4e2e34d2297f27ea5e68363"),
 ("OBGKPOKNPBH.BGBHGBDBMGM",0x30bcfdc,0x90,"8f76c670ffda5a0b51310e5b75b98b4d5a6b2f953379dbb5840c8cfd60f6bb41"),
 ("OBGKPOKNPBH.ELNANBINBHI",0x30bd780,0x320,"f1cb4b094a0f57314cd9e0847212c4238340c54f053b2a8086c7ffee157de023"),
 ("OBGKPOKNPBH.NAKIMBDKMKM",0x30bd5cc,0x134,"95565ab36d5dbc61cd7b1fbe92e899d5ef15dff9e7897ca46401f174a8a03a0f"),
 ("OBGKPOKNPBH.CEPBMJEECNN",0x30bcd6c,0x140,"73bb991e4e21f101ab73925c2fae098d05e1783e993cdeb1c91fc4b78ffcb48c"),
 ("ILLIPBFOIJK.ctor",0x3320af0,0x210,"e6b49fc11baef41d4de896a0a47ad6f9de8506400d2d7c6f94ec1b7df364c496"),
 ("ILLIPBFOIJK.GGNLPINJABJ",0x3320724,0x7c,"246b45c6ec1beda295e906e5e0a8b5288bd8fc9c531f6245a991356f04f6e983"),
 ("ILLIPBFOIJK.CEDIJJJBFJF",0x33207f0,0x28,"dc051b1ac50e74ae280c103248f1a4f66a65ee7531a00b33e85b96319053b608"),
 ("ILLIPBFOIJK.HONMHHNDNEB",0x332108c,0x2c,"f4e41b63002b9df36ddab0244ec3a60f8373a39d70845bcfbb878e02452ba037"),
 ("ILLIPBFOIJK.ICHGLFONCJA",0x33210e8,0x40,"7db499b6434c42a2b0e41bb0fb1c6db05f3daf0c52161e58abb7619ebcb878d6"),
 ("ILLIPBFOIJK.APENGIDNBEM",0x3321194,0x120,"90b21ddacac27d51f15f92cb130f629c39653f7a6647802f0162c8b1dd5cac85"),
 ("KMGJMADMHKN.ODBGEDDLDBA.parameter_reads",0x31fe218,0x98,"39c31d648a35a41653254c9bd684a553aa33b8b05acba0500252fd8b025cfffa"),
 ("BDAEMGMNBPE.ODBGEDDLDBA.parameter_reads",0x3549d0c,0x60,"08eb986cee5ef8454378e969e317c813966d62b6b11a10b7018fed5a85a5c7aa"),
 ("BJAHDOHJIKI.CEPBMJEECNN.mode_weights",0x318b5e0,0x54,"7fa246fd8cfb0e3f17997745723d671a22054c7a18c75aa9f1a67baeeb41a4ee"),
 ("Camera.primary_model_midpoint",0x33a10f0,0x24,"6dd88e3cbc1fd2665dd1ed16f9307729cbbf55a6c805ec26fa59b50f4c7f4056"),
 ("ILLIPBFOIJK.BDLINCMDLOH",0x332115c,0x24,"c5548098653e68a9b4b85d8eb07fad6de417b5ff71d87da4d0edda104bd4a7c5"),
 ("ILLIPBFOIJK.LODMPBBLOPJ",0x3321460,0x1c,"ea13b51c9d489a9d57372de601b31f050c42f80ca4caf03f5fab63a84fdb1c2c"),
 ("HPBNEIIKOKK.FIDLGMIHABJ",0x2fa6ac0,0x24,"b994064a460fef31675f6c152c7fedec08ce446f4d8a70ce4ed443ab979db0b4"),
 ("HPBNEIIKOKK.EKCFMELCDAC",0x2fa6c98,0x24,"0715602019754d66814d74bcab0cce45778933c2586b0aacdae5bb0faae4409d"),
 ("OBGKPOKNPBH.EKGMBBDGMFJ",0x30bced4,0x94,"d5111b0a3737698815502a2d217a9a725d080a7ac593663cce6e56b9d7fab82c"),
 ("ILLIPBFOIJK.FCJMPLKMNDO",0x3320e90,0x148,"83c143d02e9c67f7308f044e0bafed97d85813d16bb0dbcc90d931036c32eb34"),
 ("BJAHDOHJIKI.DJBJCIONEHA",0x318aa3c,0x44,"2c3d712ce9442e595631d67228b9c39597eeda656ef199e6964c43f1f1c575db"),
]
assert apk.is_file(),"Native dojo camera requires the original APK"
with zipfile.ZipFile(apk) as z:
    elf=z.read("lib/arm64-v8a/libil2cpp.so")
    metas=[n for n in z.namelist() if n.endswith("/global-metadata.dat")]
    assert len(metas)==1
    metadata=z.read(metas[0])
assert hashlib.sha256(elf).hexdigest()==NATIVE_SHA
assert hashlib.sha256(metadata).hexdigest()==METADATA_SHA
assert struct.unpack_from("<II",metadata)==(0xfab11baf,31)
assert elf[:6]==b"\x7fELF\x02\x01" and struct.unpack_from("<H",elf,18)[0]==183
phoff=struct.unpack_from("<Q",elf,32)[0];entsize,num=struct.unpack_from("<HH",elf,54)
def native_bytes(addr,size,executable=False):
    for i in range(num):
        kind,flags,off,va,_,fs,_,_=struct.unpack_from("<IIQQQQQQ",elf,phoff+i*entsize)
        if kind==1 and (not executable or flags&1) and va<=addr and addr+size<=va+fs:
            return elf[off+addr-va:off+addr-va+size]
    raise ValueError(hex(addr))
verified=[]
for name,addr,size,digest in regions:
    assert hashlib.sha256(native_bytes(addr,size,True)).hexdigest()==digest,name
    verified.append({"name":name,"address":hex(addr),"size":size,"sha256":digest})
assert native_bytes(0xc66d78,4)==bytes.fromhex("398ee33f")
assert native_bytes(0xc66cfc,4)==bytes.fromhex("0ad723bc")
assert native_bytes(0xc66d7c,4)==bytes.fromhex("cccc4cbd")
assert native_bytes(0xc66e34,4)==bytes.fromhex("cdccccbd")
assert native_bytes(0xc66e30,4)==bytes.fromhex("ffe6db2e")
assert native_bytes(0xc66e7c,4)==bytes.fromhex("8988883c") # fixed 1/60
icall=b"UnityEngine.ParticleSystem::Simulate(System.Single,System.Boolean,System.Boolean,System.Boolean)\0"
assert native_bytes(0xc892d2,len(icall))==icall
assert native_bytes(0xc66be0,4)==bytes.fromhex("9a99193e")
# Verify named source inputs, not merely the instruction bytes that use them.
header=struct.unpack_from("<64I",metadata)
sections=list(zip(header[2::2],header[3::2]))
def metadata_literal(i):
    n,o=struct.unpack_from("<II",metadata,sections[0][0]+i*8)
    return metadata[sections[1][0]+o:sections[1][0]+o+n].decode("utf-8")
assert metadata_literal(12029)=="ShakeScreen"
assert metadata_literal(15364)=="ZoomEffect"
assert metadata_literal(15365)=="ZoomScale"
assert metadata_literal(5668)=="EffectTime"
for address,target,token in [
    (0x40e1b10,0x41d5bd8,0x6000c09b),
    (0x40e1b38,0x41d5c18,0x6000c001),
    (0x40d3c88,0x42164e8,0xa0005dfb),
    (0x40d3c98,0x421cd08,0xa0007809),
    (0x40d43b0,0x421cd10,0xa000780b),
    (0x40be1a0,0x4209e40,0xa0002c49),
]:
    assert struct.unpack("<Q",native_bytes(address,8))[0]==target
    assert struct.unpack("<Q",native_bytes(target,8))[0]==token
assert metadata_literal(4932)=="CriticalHit"
assert metadata_literal(7062)=="HeadHit"
assert metadata_literal(12046)=="Shock"
for addr,token in [(0x4208740,0xa0002689),(0x420c9c8,0xa000372d),(0x4216570,0xa0005e1d)]:
    assert struct.unpack("<Q",native_bytes(addr,8))[0]==token
assert native_bytes(0xc66c60,4)==bytes.fromhex("5c8f2240")
assert struct.unpack("<2f",native_bytes(0xc67718,8))==(1365.0,768.0)
assert struct.unpack("<Q",native_bytes(0x4094ba0,8))[0]==0x41b1a98
assert struct.unpack("<Q",native_bytes(0x41b1a98,8))[0]==0x2000e84d
assert metadata_literal(4482)=="Cloth"
assert metadata_literal(3236)=="Attenuation"
assert struct.unpack("<Q",native_bytes(0x4207930,8))[0]==0xa0002305
assert struct.unpack("<Q",native_bytes(0x4205248,8))[0]==0xa0001949
def metadata_string(i):
    start=sections[2][0]+i
    return metadata[start:metadata.index(b"\0",start)].decode("utf-8")
field_index=10855
name_index=struct.unpack_from("<I",metadata,sections[11][0]+field_index*12)[0]
assert metadata_string(name_index)=="FightPVP"
defaults=[struct.unpack_from("<III",metadata,sections[7][0]+i)
          for i in range(0,sections[7][1],12)]
pvp_default=next(row for row in defaults if row[0]==field_index)
assert metadata[sections[8][0]+pvp_default[2]]==34 # compressed signed integer 17
del elf,metadata
native={"status":"verified_math_kernel","il2cpp_sha256":NATIVE_SHA,"metadata_sha256":METADATA_SHA,
    "regions":verified,"xml_offsets":{"CameraNode":"0x10","BindingNode":"0x18","BindingLength":"0x20","MaxWidthDelta":"0x24","MaxWidth":"0x28"},
    "proxy_activation":{"configured_flag":"Cloth","configured_factor":"Attenuation","active_flag":"0xa4","factor_field":"0x84","camera_proxy_initial_attenuation":0.0,"pvp_enum":17,"normal_weights":[1.0,0.0],"pvp_weights":[0.5,0.5]},
    "constants":{"proxy_vector_factor":0.15,"proxy_vector_limit":200.0,"proxy_residual_limit":50.0,"distance_padding":300.0,"zero_weight_epsilon_bits":"0x2edbe6ff","border_threshold_bits":"0x3fe38e39","source_visible_width_returns_input":True},
    "limitations":["Native framing, timed scale, shake, proxy prediction, secondary correction, mode weights and Cloth/Attenuation activation recovered. Home uses a fixed-tick synthetic proxy fed by the single rendered COM; the native two-live-model midpoint is not available in Home yet.","Home uses the native projection, frame and source layer/leaf transformations with static authored model anchors, not live follow.","Native special scale and shake kernels are tested independently; event dispatch still needs live integration. Home layer and leaf transforms use the recovered source scaling/offsets."]}
save(R/"analysis/autumn_dojo_native_evidence.json",native)
print("Autumn original native camera:",json.dumps(native,ensure_ascii=False))
(R/"src/native_dojo_camera.rs").write_text(r'''//! Original ARM64 camera math, separately testable from Bevy scene wiring.
//! Source: BJAHDOHJIKI 0x318b3e4, 0x318a060, 0x318a604, 0x318a654.
#[derive(Clone,Copy,Debug)]
pub(super) struct Projection{
 pub visible_width:f32,pub nominal_scale:f32,pub vertical_offset:f32,
}
pub(super) fn projection(screen_width:f32,screen_height:f32,world_width:f32,world_height:f32,floor:f32)->Projection{
 // The actual GetVisibleSceneWidth entry in this APK immediately returns its
 // first argument (0x30e3bc0 RET), even when the border test is true.
 let pixels_per_unit=screen_height/world_height;
 let visible_width=screen_width/pixels_per_unit;
 Projection{visible_width,nominal_scale:visible_width/world_width,
   vertical_offset:(world_height*0.5-floor)*0.5}
}
pub(super) fn min_scale(nominal:f32,world_width:f32,max_width:f32)->f32{
 let ratio=if max_width>0.{max_width/world_width}else{1.};
 nominal/ratio
}
pub(super) fn distance(a:[f32;2],b:[f32;2])->f32{
 let x=a[0]-b[0];let y=a[1]-b[1];(x*x+y*y).sqrt()
}
pub(super) fn automatic_scale(visible_width:f32,distance:f32)->f32{
 (visible_width/(distance+300.)).min(1.)
}
pub(super) fn binding_correction(half_visible:f32,delta:f32,weight:f32,binding_length:f32)->f32{
 let magnitude=delta.abs();
 if magnitude+binding_length<=half_visible{return 0.}
 let excess=(magnitude-half_visible)+binding_length;
 (if delta>0.{-excess}else{excess})*weight
}
#[derive(Clone,Copy,Debug)]
pub(super) struct FrameInput{
 pub world_width:f32,pub visible_width:f32,pub nominal_scale:f32,
 pub camera_x:f32,pub binding_x:[f32;2],pub pair_distance:f32,
 pub requested_scale:f32,pub binding_weight:[f32;2],pub force_nominal:bool,
 pub max_width:f32,pub max_width_delta:f32,pub binding_length:f32,
}
#[derive(Clone,Copy,Debug)]
pub(super) struct Frame{pub scale:f32,pub offset_x:f32}
pub(super) fn frame(i:FrameInput)->Frame{
 let mut offset=i.world_width*0.5-i.camera_x;
 let mut scale=if i.requested_scale>0.{i.requested_scale}else{automatic_scale(i.visible_width,i.pair_distance)};
 let minimum=min_scale(i.nominal_scale,i.world_width,i.max_width);
 if scale<minimum{
  scale=minimum;
  let half=(i.visible_width/scale)*0.5;
  let da=offset+(i.binding_x[0]+i.world_width*(-0.5));
  let db=offset+(i.binding_x[1]+i.world_width*(-0.5));
  offset+=binding_correction(half,da,i.binding_weight[0],i.binding_length);
  if i.binding_weight[1]>0.{offset+=binding_correction(half,db,i.binding_weight[1],i.binding_length);}
 }
 scale=if i.force_nominal{i.nominal_scale}else if scale>i.nominal_scale{scale}else{i.nominal_scale};
 let bound=((i.world_width-i.max_width_delta)*scale)*0.5-i.visible_width*0.5;
 let eps=f32::from_bits(0x2edbe6ff);
 if i.binding_weight[0].abs()<eps||i.binding_weight[1].abs()<eps{offset*=scale;}
 // Keep ARM64 comparison order even if the source bound is negative.
 let high=if offset>bound{bound}else{offset};
 offset=if offset>=-bound{high}else{-bound};
 Frame{scale,offset_x:offset}
}
/// OBGKPOKNPBH::JKNIHBAKKNB: the current value is read by the
/// framing call before this counter advances at the end of the fixed tick.
#[derive(Clone,Copy,Debug)]
pub(super) struct TimedScale{
 pub duration:i32,pub elapsed:i32,pub start:f32,pub current:f32,pub target:f32,
}
impl TimedScale{
 pub fn advance(&mut self){
  if self.duration<=0{return;}
  let step=(self.target-self.start).abs()/(self.duration as f32*0.5);
  self.current=if self.elapsed<=self.duration/2{
   (self.current-step).max(self.target)
  }else{(self.current+step).min(self.start)};
  self.elapsed+=1;
 }
}
/// OBGKPOKNPBH::IIAFMMAMDMI. Inputs are original XML amplitudes and
/// frequencies plus the two build-config factors and the native world factor.
/// Duration and remaining are simulation ticks, not render-frame seconds.
pub(super) fn shake(duration:f32,remaining:f32,amplitude:[f32;2],frequency:[f32;2],
 amplitude_factor:f32,frequency_factor:f32,world_factor:f32)->[f32;2]{
 if duration<=0.||remaining<=0.{return [0.;2];}
 let elapsed=duration-remaining;
 std::array::from_fn(|axis|{
  let wave=(elapsed*(frequency_factor*frequency[axis])).sin();
  (((remaining*((amplitude_factor*amplitude[axis])*wave))/duration)*world_factor)
 })
}
fn sub(a:[f32;2],b:[f32;2])->[f32;2]{[a[0]-b[0],a[1]-b[1]]}
fn add(a:[f32;2],b:[f32;2])->[f32;2]{[a[0]+b[0],a[1]+b[1]]}
fn mul(a:[f32;2],f:f32)->[f32;2]{[a[0]*f,a[1]*f]}
fn cap(a:[f32;2],max:f32)->[f32;2]{
 let len=distance(a,[0.;2]);if len>max{mul(a,max/len)}else{a}
}
/// ELNANBINBHI: exact arithmetic of the four sampled controller positions.
/// The roles of these four upstream proxy fields still require binding to
/// the live Bevy models. Do not equate them with actor roots by assumption.
pub(super) fn secondary_proxy(a:[f32;2],b:[f32;2],c:[f32;2],d:[f32;2])->[f32;2]{
 let v=add(c,sub(b,a));
 // ARM64 0x30bd8cc: v-d; 0x30bd908: b-d; 0x30bd95c: add.
 let correction=cap(add(sub(v,d),mul(sub(b,d),0.15)),200.);
 let result=add(d,correction);
 add(c,cap(sub(result,c),50.))
}
/// ILLIPBFOIJK::FCJMPLKMNDO (0x3320e90): predict from the current
/// and previous proxy positions, optionally attenuating the displacement.
/// This is extrapolation, not the former render-delta exponential easing.
/// The secondary proxy's caller supplies vertical_delta=0 in ELNANBINBHI.
/// Do not enable this on the primary COM by inventing the flag or coefficient.
pub(super) fn predict_proxy(current:[f32;2],previous:[f32;2],
 attenuation:Option<f32>,vertical_delta:f32)->[f32;2]{
 let mut displacement=sub(current,previous);
 if let Some(factor)=attenuation{displacement=mul(displacement,1.-factor);}
 let mut next=add(displacement,current);
 next[1]+=vertical_delta;
 next
}
#[cfg(test)]
mod native_fixed_proxy_tests{
 use super::*;
 #[test]fn prediction_preserves_native_operation_order(){
  assert_eq!(predict_proxy([30.,20.],[10.,16.],None,0.),[50.,24.]);
  assert_eq!(predict_proxy([30.,20.],[10.,16.],Some(0.75),0.),[35.,21.]);
  assert_eq!(predict_proxy([30.,20.],[10.,16.],Some(1.),3.),[30.,23.]);
 }
 #[test]fn stationary_proxy_does_not_drift(){
  let p=[24.,-12.];
  assert_eq!(predict_proxy(p,p,None,0.),p);
 }
}
/// Mode-specific binding weights, initialized by the native scene controller.
/// FightPVP is enum value 17; all other source modes use 1/0.
pub(super) fn binding_weights(fight_mode:i32)->[f32;2]{
 if fight_mode==17{[0.5,0.5]}else{[1.,0.]}
}
/// The native camera's primary and secondary proxies are controller-owned
/// positions. The secondary is not a second fighter. At scene initialization
/// both current and previous positions are set to the same point.
#[derive(Clone,Copy,Debug)]
pub(super) struct FollowHistory{
 primary:[f32;2],secondary:[f32;2],previous_secondary:[f32;2],
}
impl FollowHistory{
 pub fn new(center:[f32;2])->Self{Self{primary:center,secondary:center,previous_secondary:center}}
 pub fn advance(&mut self,primary:[f32;2]){
  let previous_primary=self.primary;
  // Source synthetic camera proxy has zero attenuation. The native
  // FCJMPLKMNDO caller supplies vertical_delta=0.
  let predicted=predict_proxy(self.secondary,self.previous_secondary,None,0.);
  let old=self.secondary;
  self.secondary=secondary_proxy(previous_primary,primary,old,predicted);
  self.previous_secondary=old;
  self.primary=primary;
 }
 pub fn camera(&self)->[f32;2]{self.secondary}
}
/// Exact flag transitions recovered from the original node controller.
/// Cloth applies to real model nodes; synthetic camera proxies are
/// initialized with zero attenuation. Keep these cases distinct.
#[derive(Clone,Copy,Debug,Default)]
pub(super) struct ProxyFlags{
 pub configured_cloth:bool,pub configured_attenuation:f32,
 pub mode:i32,pub cloth:bool,pub saved_active:bool,pub active:bool,
 pub attenuation:f32,
}
impl ProxyFlags{
 pub fn set_mode(&mut self,mode:i32){
  self.mode=mode;self.active=self.cloth&&mode==0;
 }
 pub fn set_cloth(&mut self,cloth:bool){
  self.cloth=cloth;self.active=cloth&&self.mode==0;self.saved_active=self.active;
 }
 pub fn suspend(&mut self){if self.mode==0{self.active=false;}}
 pub fn resume(&mut self){if self.mode==0{self.active=self.saved_active;}}
 pub fn reset(&mut self){
  self.set_cloth(self.configured_cloth);
  self.attenuation=self.configured_attenuation;
 }
 pub fn prediction_attenuation(&self)->Option<f32>{
  self.active.then_some(self.attenuation)
 }
}
#[cfg(test)]mod source_proxy_activation_tests{
 use super::*;
 #[test]fn native_weights_and_flag_transitions(){
  for mode in 0..=21{assert_eq!(binding_weights(mode),if mode==17{[0.5,0.5]}else{[1.,0.]});}
  let mut f=ProxyFlags{configured_cloth:true,configured_attenuation:0.25,..Default::default()};
  f.reset();assert_eq!(f.prediction_attenuation(),Some(0.25));
  f.suspend();assert_eq!(f.prediction_attenuation(),None);
  f.resume();assert_eq!(f.prediction_attenuation(),Some(0.25));
  f.set_mode(1);assert_eq!(f.prediction_attenuation(),None);
  f.set_mode(0);assert_eq!(f.prediction_attenuation(),Some(0.25));
  f.set_cloth(false);f.suspend();f.resume();assert!(!f.active);
 }
 #[test]fn direction_and_bounded_follow(){
  let mut f=FollowHistory::new([0.,0.]);
  f.advance([10.,0.]);assert!((f.camera()[0]-11.5).abs()<0.0001);
  let before=f.camera();f.advance([1000.,0.]);
  assert!((f.camera()[0]-before[0]).abs()<=50.0001);
  let mut stationary=FollowHistory::new([23.,4.]);
  for _ in 0..120{stationary.advance([23.,4.]);}
  assert_eq!(stationary.camera(),[23.,4.]);
 }
}
pub(super) fn layer_offset(frame:Frame,factor:f32)->f32{
 // System.Math.Round(double, 2, AwayFromZero).
 (((frame.offset_x*factor) as f64*100.).round()/100.) as f32
}
pub(super) fn layer_y(projection:Projection,frame:Frame)->f32{
 (((projection.vertical_offset*(1.-frame.scale)) as f64*100.).round()/100.) as f32
}
#[cfg(test)]
mod tests{
 use super::*;
 fn close(a:f32,b:f32){assert!((a-b).abs()<0.001,"{a} != {b}");}
 #[test]fn native_projection_and_distance(){
  let p=projection(2400.,1080.,1936.,512.,80.);
  close(p.visible_width,1137.7778);close(p.vertical_offset,88.);
  close(distance([0.,0.],[300.,400.]),500.);
  close(automatic_scale(800.,500.),1.);
  close(automatic_scale(800.,700.),0.8);
  close(min_scale(p.nominal_scale,1936.,1100.),p.visible_width/1100.);
 }
 #[test]fn native_binding_and_parallax(){
  close(binding_correction(500.,450.,1.,100.),-50.);
  close(binding_correction(500.,-450.,0.5,100.),25.);
  close(binding_correction(500.,399.,1.,100.),0.);
  let f=Frame{scale:1.25,offset_x:123.456};
  close(layer_offset(f,0.5),61.73);
  close(layer_y(projection(640.,360.,1936.,512.,80.),f),-22.);
 }
 #[test]fn native_timed_zoom_and_shake(){
  let mut z=TimedScale{duration:8,elapsed:0,start:1.,current:1.,target:0.6};
  let expected=[0.9,0.8,0.7,0.6,0.6,0.7,0.8,0.9,1.];
  for v in expected{z.advance();close(z.current,v);}
  let a=shake(10.,10.,[4.,8.],[1.,2.],1.,1.,1.);assert_eq!(a,[0.;2]);
  let a=shake(10.,5.,[4.,8.],[0.2,0.4],2.,1.,1.);
  close(a[0],4.*1.0_f32.sin());close(a[1],8.*2.0_f32.sin());
  assert_eq!(shake(10.,0.,[4.,8.],[1.,2.],1.,1.,1.),[0.;2]);
 }
 #[test]fn native_proxy_residual_cap(){
  assert_eq!(secondary_proxy([0.,0.],[0.,0.],[0.,0.],[0.,0.]),[0.,0.]);
  let p=secondary_proxy([0.,0.],[0.,0.],[0.,0.],[1000.,0.]);
  close(p[0],50.);close(p[1],0.);
 }
 #[test]fn native_follow_normal_and_clamp(){
  let p=projection(640.,360.,1936.,512.,80.);
  let mut i=FrameInput{world_width:1936.,visible_width:p.visible_width,nominal_scale:p.nominal_scale,
   camera_x:968.,binding_x:[868.,1068.],pair_distance:200.,requested_scale:0.,
   binding_weight:[1.,0.],force_nominal:false,max_width:1100.,max_width_delta:50.,binding_length:100.};
  let f=frame(i);close(f.scale,1.);close(f.offset_x,0.);
  i.camera_x=0.;let f=frame(i);
  close(f.offset_x,(1936.-50.-p.visible_width)*0.5);
  i.requested_scale=0.1;i.camera_x=968.;
  let f=frame(i);close(f.scale,p.visible_width/1100.);
 }
}
''',encoding="utf-8")
# Wire the proven source projection into Home's existing static scene adapter.
# Actual animated COM/NPivot inputs are intentionally not fabricated.
p=R/"src/original_dojo.rs";s=p.read_text(encoding="utf-8")
s+='\n#[path="native_dojo_camera.rs"] mod native_camera;\n'
old=''' let [world_w,world_h]=d.world;
 let aspect=w/h;
 let visible_h=world_h.min(cam.max_width/aspect);
 // On extreme aspect ratios preserve the source floor rather than crop it
 // entirely. Native device-specific framing has not been recovered.
 if visible_h<=world_h-2.*d.floor{return cover(w,h,world_w/world_h);}
 let scale=h/visible_h;
 (world_w*scale/w,world_h*scale/h)'''
new=''' let [world_w,world_h]=d.world;
 let p=native_camera::projection(w,h,world_w,world_h,d.floor);
 // Explicit static-menu scale; live model-driven scale and offsets use the
 // recovered frame kernel once the original model-node producers are bound.
 let scale=1.0_f32.max(native_camera::min_scale(p.nominal_scale,world_w,cam.max_width));
 (world_w*scale/p.visible_width,scale)'''
s=replace(s,old,new)
# The UI canvas represents the scaled model layer. Convert independently
# translated, unscaled source layers into that canvas's coordinates.
s=replace(s,'attach(c,p,e);if !l.transparency.is_empty()', 'attach(c,p,e);if let Some(layer)=l.native_layer{c.entity(e).insert(HomeLayer{rect:l.rect,layer});}if !l.transparency.is_empty()')
s=replace(s,'mut canvas:Query<(&DojoCanvas,&mut Node)>','mut canvas:Query<(&DojoCanvas,&mut Node)>,mut layers:Query<(&HomeLayer,&mut Node),Without<DojoCanvas>>')
s=replace(s,'let size=view.size();if size.min_element()<=0.{return;}for (canvas,mut n) in &mut canvas{','let size=view.size();if size.min_element()<=0.{return;}if let Some((projection,frame))=home_frame(size.x,size.y,data()){for (layer,mut n) in &mut layers{set_rect(&mut n,layer_rect(layer.rect,data().world,projection,frame,layer.layer));}}for (canvas,mut n) in &mut canvas{')
s=replace(s,'let p=native_camera::projection(w,h,world_w,world_h,d.floor);\n // Explicit static-menu scale; live model-driven scale and offsets use the\n // recovered frame kernel once the original model-node producers are bound.\n let scale=1.0_f32.max(native_camera::min_scale(p.nominal_scale,world_w,cam.max_width));\n (world_w*scale/p.visible_width,scale)','let Some((p,f))=home_frame(w,h,d)else{return cover(w,h,world_w/world_h);};\n (world_w*f.scale/p.visible_width,f.scale)')
s+=r'''
#[derive(Clone,Copy,Deserialize)]struct NativeLayer{factor:f32,scaling:bool}
#[derive(Component)]pub struct HomeLayer{rect:[f32;4],layer:NativeLayer}
fn home_frame(w:f32,h:f32,d:&Dojo)->Option<(native_camera::Projection,native_camera::Frame)>{
 if w<=0.||h<=0.{return None;}
 let c=d.camera.as_ref()?;
 let p=native_camera::projection(w,h,d.world[0],d.world[1],d.floor);
 // Home still renders authored static ModelsViewer anchors, not live bones.
 let f=native_camera::frame(native_camera::FrameInput{
 world_width:d.world[0],visible_width:p.visible_width,nominal_scale:p.nominal_scale,
 camera_x:c.center_x,binding_x:[d.player_x,d.viewer.enemy_x],pair_distance:(d.player_x-d.viewer.enemy_x).abs(),
 requested_scale:1.,binding_weight:[1.,0.],force_nominal:false,max_width:c.max_width,
 max_width_delta:c.max_width_delta,binding_length:c.binding_length});
 Some((p,f))
}
fn layer_rect(r:[f32;4],world:[f32;2],p:native_camera::Projection,f:native_camera::Frame,l:NativeLayer)->[f32;4]{
 let scale=if l.scaling{f.scale}else{1.};
 let dy=if l.scaling{0.}else{native_camera::layer_y(p,f)};
 let dx=native_camera::layer_offset(f,l.factor);
 let ratio=scale/f.scale;
 [0.5+(r[0]-0.5)*ratio+dx/(world[0]*f.scale),
  0.5+(r[1]-0.5)*ratio-dy/(world[1]*f.scale),r[2]*ratio,r[3]*ratio]
}
fn set_rect(n:&mut Node,r:[f32;4]){
 n.left=Val::Percent(r[0]*100.);n.top=Val::Percent(r[1]*100.);
 n.width=Val::Percent(r[2]*100.);n.height=Val::Percent(r[3]*100.);
}
#[cfg(test)]mod native_home_layer_tests{
 use super::*;
 #[test]fn source_layers_and_leaves_use_independent_transform(){
  let d=data();assert!(d.layers.iter().filter(|l|l.source_layer==0).all(|l|l.native_layer.is_some_and(|p|p.factor==0.1&&!p.scaling)));
  assert!(d.layers.iter().filter(|l|l.source_layer==1).all(|l|l.native_layer.is_some_and(|p|p.factor==0.4&&!p.scaling)));
  assert!(d.layers.iter().filter(|l|l.source_layer==3).all(|l|l.native_layer.is_some_and(|p|p.factor==1.&&p.scaling)));
  assert!(shop_data().layers.iter().all(|l|l.native_layer.is_none()));
  let (p,_)=home_frame(2400.,1080.,d).unwrap();
  let f=native_camera::Frame{scale:1.25,offset_x:100.};
  let r=[0.25,0.25,0.5,0.5];
  let far=layer_rect(r,d.world,p,f,NativeLayer{factor:0.1,scaling:false});
  let near=layer_rect(r,d.world,p,f,NativeLayer{factor:1.,scaling:true});
  assert!((far[2]-0.4).abs()<0.00001);
  assert!((near[2]-0.5).abs()<0.00001);
  assert!((near[0]-r[0]-100./(d.world[0]*f.scale)).abs()<0.00001);
  assert!((far[1]-(0.5+(r[1]-0.5)*0.8+22./(d.world[1]*f.scale))).abs()<0.00001);
 }
}
'''
p.write_text(s,encoding="utf-8")

# Read the exact same sampled pose and fitting transform as the Home renderer.
# No fabricated second fighter or camera-event mapping.
p=R/"src/menu_preview.rs";s=p.read_text(encoding="utf-8")
s=replace(s,"pub image:Handle<Image>,fitting:", "pub image:Handle<Image>,pub(crate) home_camera_nodes:Option<[Vec2;2]>,fitting:")
s=replace(s,"Preview{image,fitting:None,", "Preview{image,home_camera_nodes:None,fitting:None,")
s=replace(s," if !active{preview.fitting=None;", " preview.home_camera_nodes=None;\n if !active{preview.fitting=None;")
s=replace(s," let mut verts=Vec::new();geometry(&fit.actor,&frame,&mut verts);", """ if fit.selection.home{
  preview.home_camera_nodes=home_nodes(&frame,&fit.fit);
 }
 let mut verts=Vec::new();geometry(&fit.actor,&frame,&mut verts);""")
s+=r'''
fn home_nodes(frame:&Frame,fit:&Transform)->Option<[Vec2;2]>{
 let node=|i:usize|->Option<Vec2>{
  let p=Vec2::from_array(*frame.points.get(i)?);
  let p=fit.transform_point(p.extend(0.)).truncate();
  p.is_finite().then_some(p)
 };
 Some([node(54)?,node(18)?])
}
#[cfg(test)]mod home_camera_node_tests{
 use super::*;
 #[test]fn sampled_nodes_share_render_transform(){
  let mut f=Frame{page:0,rect:[0.;4],offset:[0.;2],size:[0.;2],points:vec![[0.;2];67]};
  f.points[54]=[20.,40.];f.points[18]=[10.,-5.];
  let t=Transform::from_xyz(3.,7.,0.).with_scale(Vec3::splat(0.5));
  assert_eq!(home_nodes(&f,&t),Some([Vec2::new(13.,27.),Vec2::new(8.,4.5)]));
  f.points.truncate(54);assert!(home_nodes(&f,&t).is_none());
 }
}
'''
p.write_text(s,encoding="utf-8")
# Feed actual preview COM/NPivot into the existing frame adapter. The
# single-model weighting is provisional until the native dispatcher is decoded.
p=R/"src/original_dojo.rs";s=p.read_text(encoding="utf-8")
s=replace(s,"pub fn fit(view:Query", "pub fn fit(preview:Res<Preview>,view:Query")
s=replace(s,"home_frame(size.x,size.y,data())","home_frame_live(size.x,size.y,data(),preview.home_camera_nodes)")
s=replace(s,"home_cover(size.x,size.y,data())","home_cover_live(size.x,size.y,data(),preview.home_camera_nodes)")
s=replace(s,"pub fn animate_leaves(time:Res<Time<Real>>,","pub fn animate_leaves(preview:Res<Preview>,time:Res<Time<Real>>,")
s=replace(s,"home_frame(screen.x,screen.y,d)","home_frame_live(screen.x,screen.y,d,preview.home_camera_nodes)")
s=replace(s,"fn home_frame(w:f32,h:f32,d:&Dojo)->Option<(native_camera::Projection,native_camera::Frame)>{", """fn home_frame(w:f32,h:f32,d:&Dojo)->Option<(native_camera::Projection,native_camera::Frame)>{
 home_frame_live(w,h,d,None)
}
fn home_cover_live(w:f32,h:f32,d:&Dojo,nodes:Option<[Vec2;2]>)->(f32,f32){
 let Some((p,f))=home_frame_live(w,h,d,nodes)else{return cover(w,h,d.world[0]/d.world[1]);};
 (d.world[0]*f.scale/p.visible_width,f.scale)
}
fn home_frame_live(w:f32,h:f32,d:&Dojo,nodes:Option<[Vec2;2]>)->Option<(native_camera::Projection,native_camera::Frame)>{""")
s=replace(s," // Home still renders authored static ModelsViewer anchors, not live bones.", """ // The preview texture is centered at player_x. Its local units match the
 // 512-unit render target. Preserve the authored static framing until a pose exists.
 let (camera_x,binding_x)=nodes.map_or((c.center_x,d.player_x),|[com,pivot]|(d.player_x+com.x,d.player_x+pivot.x));""")
s=replace(s,"camera_x:c.center_x,binding_x:[d.player_x,d.viewer.enemy_x]","camera_x,binding_x:[binding_x,d.viewer.enemy_x]")
# Move the rendered actor with the same model-layer transform as the foreground.
s=replace(s,"attach(c,canvas,actor);}","attach(c,canvas,actor);c.entity(actor).insert(HomeLayer{rect:[(d.player_x-size/2.)/w,(floor-bottom*size)/h,size/w,size/h],layer:NativeLayer{factor:1.,scaling:true}});}")
p.write_text(s,encoding="utf-8")

# Home animation and the primary camera input use the actual 60 Hz
# FixedUpdate schedule. Never advance the Home timeline in render().
# The primary proxy is sampled directly, as in EKGMBBDGMFJ. The separate
# two-model predictor stays isolated until its native dispatch is recovered.
p=R/"src/menu_preview.rs";s=p.read_text(encoding="utf-8")
s=replace(s," preview.home_camera_nodes=None;\n if !active{preview.fitting=None;"," if s.screen!=Screen::Home{preview.home_camera_nodes=None;}\n if !active{preview.fitting=None;preview.home_camera_nodes=None;")
s=replace(s,"preview.elapsed=0.;preview.try_attack=false;preview.visual=Default::default();preview.shop_visual=Default::default();preview.fitting=fitting(&lib,selected);","preview.elapsed=0.;preview.home_camera_nodes=None;preview.try_attack=false;preview.visual=Default::default();preview.shop_visual=Default::default();preview.fitting=fitting(&lib,selected);")
s=replace(s,"preview.elapsed=0.;preview.try_attack=true;","preview.elapsed=0.;preview.home_camera_nodes=None;preview.try_attack=true;")
a=''' if preview.try_attack{if advance_trial(&mut preview.elapsed,delta,trial_duration){preview.try_attack=false;preview.visual=Default::default();preview.shop_visual=Default::default();}}
 else if idle_duration>0.{preview.elapsed=(preview.elapsed+delta).rem_euclid(idle_duration);}'''
b=''' // The shop retains its existing real-time trial playback. Home has a
 // single writer of elapsed: fixed_home_preview.
 if !fit.selection.home{
  if preview.try_attack{if advance_trial(&mut preview.elapsed,delta,trial_duration){preview.try_attack=false;preview.visual=Default::default();preview.shop_visual=Default::default();}}
  else if idle_duration>0.{preview.elapsed=(preview.elapsed+delta).rem_euclid(idle_duration);}
 }'''
s=replace(s,a,b)
s=replace(s," if fit.selection.home{\n  preview.home_camera_nodes=home_nodes(&frame,&fit.fit);\n }"," if fit.selection.home&&preview.home_camera_nodes.is_none(){\n  // Initial sample on entering Home or replacing the fitted model.\n  preview.home_camera_nodes=home_nodes(&frame,&fit.fit);\n }")
s+=r'''
/// Home has one live preview model. Advance its original clip and sample
/// its camera nodes once per simulation tick, not once per rendered frame.
pub fn fixed_home_preview(s:Res<Session>,lib:Option<Res<Library>>,
 fixed:Res<Time<Fixed>>,preview:Option<ResMut<Preview>>){
 let (Some(lib),Some(mut preview))=(lib,preview)else{return;};
 if s.screen!=Screen::Home{preview.home_camera_nodes=None;return;}
 let p=&mut *preview;
 let Some(fit)=p.fitting.as_ref().filter(|f|f.selection.home)else{p.home_camera_nodes=None;return;};
 let duration=fit.attack.and_then(|name|lib.db.clips.get(name)).map(|clip|FrameWindow::full(clip).duration(clip)).unwrap_or(0.);
 let sub=if p.try_attack&&fit.selection.action==Move::Cast{crate::enchant::magic(&fit.actor.magic_id).map(|m|m.subtype.as_str())}else{None};
 let trial_duration=sub.and_then(crate::magic_vfx_controller::shop_duration).map(|t|t.max(duration)).unwrap_or(duration);
 let idle_duration=lib.db.clips.get(fit.idle).map(|clip|fit.idle_window.duration(clip)).unwrap_or(0.);
 let dt=fixed.delta_secs();
 if p.try_attack{
  if advance_trial(&mut p.elapsed,dt,trial_duration){
   p.try_attack=false;p.visual=Default::default();p.shop_visual=Default::default();
  }
 }else if idle_duration>0.{p.elapsed=advance_home_idle(p.elapsed,dt,idle_duration);}
 let frame=if p.try_attack{
  let Some(clip)=fit.attack.and_then(|name|lib.db.clips.get(name))else{p.home_camera_nodes=None;return;};
  let offset=sub.map(crate::magic_vfx_controller::shop_pose_offset).unwrap_or(0.);
  sample(clip,p.elapsed+offset,false)
 }else{
  let Some(clip)=lib.db.clips.get(fit.idle)else{p.home_camera_nodes=None;return;};
  sample_window(clip,p.elapsed,fit.idle_window,fit.loop_idle)
 };
 p.home_camera_nodes=home_nodes(&frame,&fit.fit);
}
fn advance_home_idle(elapsed:f32,dt:f32,duration:f32)->f32{
 (elapsed+dt).rem_euclid(duration)
}
#[cfg(test)]mod fixed_home_camera_tests{
 use super::*;
 #[test]fn home_sample_is_independent_of_render_frequency(){
  let mk=|x|Frame{page:0,rect:[0.;4],offset:[0.;2],size:[0.;2],points:vec![[x,0.];67]};
  let clip=Clip{fps:30.,frames:vec![mk(0.),mk(10.),mk(20.),mk(30.)]};
  let run=|fps:usize|{
   let mut elapsed=0.;let mut ticks=0;
   let mut nodes=Vec::new();
   for render in 1..=fps*2{
    let next=render*60/fps;
    while ticks<next{
     elapsed=advance_home_idle(elapsed,1./60.,4./30.);
     let frame=sample(&clip,elapsed,true);
     nodes.push(home_nodes(&frame,&Transform::default()).unwrap());
     ticks+=1;
    }
   }
   assert_eq!(ticks,120);
   nodes
  };
  assert_eq!(run(30),run(60));assert_eq!(run(60),run(120));assert_eq!(run(60),run(144));
 }
}
'''
p.write_text(s,encoding="utf-8")
patch("src/lib.rs",".add_systems(FixedUpdate, core::tick)",".add_systems(FixedUpdate, (core::tick,menu_preview::fixed_home_preview).chain())")
patch("src/lib.rs","(original_dojo::fit,original_dojo::animate,original_dojo::animate_leaves).after(menu::draw)","(original_dojo::fit,original_dojo::animate,original_dojo::animate_leaves).after(menu_preview::render)")

# Home has one displayed fighter. Supply its sampled COM to the recovered
# synthetic camera-proxy update; the native two-live-model midpoint path
# cannot be exercised until the interactive dojo opponent is ported.
p=R/"src/menu_preview.rs";s=p.read_text(encoding="utf-8")
s=replace(s,"pub(crate) home_camera_nodes:Option<[Vec2;2]>,","pub(crate) home_camera_nodes:Option<[Vec2;2]>,pub(crate) home_follow:Option<crate::original_dojo::HomeFollow>,")
s=replace(s,"home_camera_nodes:None,fitting:None","home_camera_nodes:None,home_follow:None,fitting:None")
# Reset the controller alongside every existing pose invalidation.
s=s.replace("preview.home_camera_nodes=None;","preview.home_camera_nodes=None;preview.home_follow=None;")
s=s.replace("p.home_camera_nodes=None;","p.home_camera_nodes=None;p.home_follow=None;")
s=replace(s," p.home_camera_nodes=home_nodes(&frame,&fit.fit);\n}", """ p.home_camera_nodes=home_nodes(&frame,&fit.fit);
 if let Some([com,_])=p.home_camera_nodes{
  let follow=p.home_follow.get_or_insert_with(crate::original_dojo::HomeFollow::new);
  follow.advance(com);
 }else{p.home_follow=None;}
}""")
p.write_text(s,encoding="utf-8")
p=R/"src/original_dojo.rs";s=p.read_text(encoding="utf-8")
s=replace(s,"home_frame_live(size.x,size.y,data(),preview.home_camera_nodes)","home_frame_live(size.x,size.y,data(),preview.home_camera_nodes,preview.home_follow.as_ref().map(HomeFollow::camera_x))")
s=replace(s,"home_cover_live(size.x,size.y,data(),preview.home_camera_nodes)","home_cover_live(size.x,size.y,data(),preview.home_camera_nodes,preview.home_follow.as_ref().map(HomeFollow::camera_x))")
s=replace(s,"home_frame_live(screen.x,screen.y,d,preview.home_camera_nodes)","home_frame_live(screen.x,screen.y,d,preview.home_camera_nodes,preview.home_follow.as_ref().map(HomeFollow::camera_x))")
s=replace(s,"home_frame_live(w,h,d,None)","home_frame_live(w,h,d,None,None)")
s=replace(s,"fn home_cover_live(w:f32,h:f32,d:&Dojo,nodes:Option<[Vec2;2]>)","fn home_cover_live(w:f32,h:f32,d:&Dojo,nodes:Option<[Vec2;2]>,camera_x:Option<f32>)")
s=replace(s,"home_frame_live(w,h,d,nodes)","home_frame_live(w,h,d,nodes,camera_x)")
s=replace(s,"fn home_frame_live(w:f32,h:f32,d:&Dojo,nodes:Option<[Vec2;2]>)","fn home_frame_live(w:f32,h:f32,d:&Dojo,nodes:Option<[Vec2;2]>,follow_x:Option<f32>)")
s=replace(s,"let (camera_x,binding_x)=nodes.map_or((c.center_x,d.player_x),|[com,pivot]|(d.player_x+com.x,d.player_x+pivot.x));","let (camera_x,binding_x)=nodes.map_or((c.center_x,d.player_x),|[_,pivot]|(follow_x.unwrap_or(c.center_x),d.player_x+pivot.x));")
s=replace(s,"requested_scale:1.,binding_weight:[1.,0.],force_nominal:false","requested_scale:1.,binding_weight:native_camera::binding_weights(0),force_nominal:false")
s+=r'''
/// Owns the Home synthetic camera state; advanced only by fixed_home_preview.
pub(crate) struct HomeFollow{history:native_camera::FollowHistory}
impl HomeFollow{
 pub(crate) fn new()->Self{
  let d=data();let center=d.camera.as_ref().expect("autumn source camera").center_x;
  Self{history:native_camera::FollowHistory::new([center,0.])}
 }
 pub(crate) fn advance(&mut self,com:Vec2){
  // Single rendered model adaptation: authored X plus the actual sampled
  // COM. Unity's coordinate system uses downward Y; native proxy math is
  // symmetric in Y when no extra vertical delta is applied.
  self.history.advance([data().player_x+com.x,-com.y]);
 }
 pub(crate) fn camera_x(&self)->f32{self.history.camera()[0]}
}
'''
p.write_text(s,encoding="utf-8")

# Preserve the original HitEffects list order, not the sorted cinematic map.
# The native selector returns the first matching effect in this list.
hit_rows=ET.parse(camera_xml).getroot().findall("HitEffects/HitEffect")
assert [x.get("Type") for x in hit_rows]==["CriticalHit","HeadHit","Shock"]
for x in hit_rows:
    row=cinematic["hit_effects"][x.get("Type")]
    assert all(float(row[k])==float(v) for k,v in x.attrib.items() if k!="Type")
build_xml=R/"source_data/config/BuildSettings.json"
build_shake=load(build_xml)["ShakeScreenParams"]
with zipfile.ZipFile(apk) as z:
    build_entries=[n for n in z.namelist() if n.endswith("/BuildSettings.json") and hashlib.sha256(z.read(n)).hexdigest()==sha(build_xml)]
# The full-source retained configuration is the input. Record exact APK
# match separately; an absent byte-for-byte match is not a native proof.
native["special_effect_evidence"]={
 "hit_effect_order":[dict(x.attrib) for x in hit_rows],
 "build_settings_sha256":sha(build_xml),"matching_apk_entries":build_entries,
 "shake_screen_params":build_shake,
 "selection":{"critical_flag":"hit+0x6b","head_flag":"hit+0x69 && !hit+0x6a",
              "shock_flag":"separate input; dedicated shock caller also exists"},
 "event_payload":"shake and zoom wrappers read event+0x48; concrete registration and model event producer not yet wired",
 "tick_order":["decrement and expire timers","update primary proxy","update secondary proxy","frame with current requested scale","apply shake","advance timed scale"],
 "zoom_target_minimum":1.0,
 "limitations":["No inferred mapping from the old Impact::Final event to native CriticalHit.",
 "Physical screen DPI and native global world factor are required at runtime; no fabricated fallback.",
 "No live Home hit-event producer exists in the current single-model preview."]}
save(R/"analysis/autumn_dojo_native_evidence.json",native)
# Generate typed source constants in the same math module.
p=R/"src/native_dojo_camera.rs"
s=p.read_text(encoding="utf-8")
def rf(v):
    return repr(float(v))+"_f32"
def pair(v):
    return "["+",".join(rf(v[k]) for k in ("x","y"))+"]"
s+="\nconst SHAKE_DIAGONAL:[f32;2]="+pair(build_shake["Diagonal"])+";\n"
s+="const SHAKE_AMPLITUDE:[f32;2]="+pair(build_shake["AmplFactor"])+";\n"
s+="const SHAKE_FREQUENCY:[f32;2]="+pair(build_shake["FreqFactor"])+";\n"
s+="const SOURCE_HIT_EFFECTS:[HitEffect;3]=[\n"
for row in hit_rows:
    a=row.attrib
    s+=" HitEffect{kind:HitKind::"+a["Type"]+",pause:"+str(int(a["PauseTime"]))+",duration:"+str(int(a["EffectTime"]))+",amplitude:["+rf(a["AmplitudeX"])+","+rf(a["AmplitudeY"])+"],frequency:["+rf(a["FrequencyX"])+","+rf(a["FrequencyY"])+"]},\n"
s+="];\n"
s+=r'''
#[derive(Clone,Copy,Debug,PartialEq,Eq)]
pub(super) enum HitKind{CriticalHit,HeadHit,Shock,Authored}
#[derive(Clone,Copy,Debug)]
pub(super) struct HitEffect{
 pub kind:HitKind,pub pause:i32,pub duration:i32,
 pub amplitude:[f32;2],pub frequency:[f32;2],
}
/// The native selector enumerates the source list; no synthetic priority.
pub(super) fn select_hit_effect(critical:bool,head:bool,shock:bool)->Option<HitEffect>{
 SOURCE_HIT_EFFECTS.iter().copied().find(|row|match row.kind{
  HitKind::CriticalHit=>critical,HitKind::HeadHit=>head,HitKind::Shock=>shock,HitKind::Authored=>false,
 })
}
/// CPPLNBDPBGM.NMEHCCCFLHG: preserve the recovered raw flag predicate.
pub(super) fn select_hit_flags(flag_69:bool,flag_6a:bool,flag_6b:bool,shock:bool)->Option<HitEffect>{
 select_hit_effect(flag_6b,flag_69&&!flag_6a,shock)
}
/// Original physical screen diagonal in centimeters; unknown DPI stays unknown.
pub(super) fn physical_diagonal(width:f32,height:f32,dpi:f32)->Option<f32>{
 if !width.is_finite()||!height.is_finite()||!dpi.is_finite()||width<=0.||height<=0.||dpi<=0.{return None;}
 let w=width*2.54/dpi;let h=height*2.54/dpi;
 Some((w*w+h*h).sqrt())
}
fn evaluate_factor(diagonal:f32,range:[f32;2],factors:[f32;2])->f32{
 let [lo,hi]=range;let [a,b]=factors;
 if (hi-lo).abs()<f32::from_bits(0x2edbe6ff){return (a+b)*0.5;}
 if diagonal>=hi{return b;}
 if diagonal<=lo{return a;}
 a+(diagonal-lo)*((b-a)/(hi-lo))
}
pub(super) fn device_factors(diagonal:f32)->[f32;2]{
 [evaluate_factor(diagonal,SHAKE_DIAGONAL,SHAKE_AMPLITUDE),
  evaluate_factor(diagonal,SHAKE_DIAGONAL,SHAKE_FREQUENCY)]
}
#[derive(Clone,Copy,Debug)]
struct HitTimer{effect:HitEffect,pause_remaining:i32,shake_remaining:i32,pause_active:bool,shake_active:bool}
#[derive(Clone,Copy,Debug)]
struct ZoomTimer{scale:TimedScale,remaining:i32}
#[derive(Default,Debug)]
pub(super) struct SpecialCamera{hit:Option<HitTimer>,zoom:Option<ZoomTimer>}
#[derive(Clone,Copy,Debug)]
pub(super) struct SpecialSample{
 pub requested_scale:f32,pub shake:[f32;2],pub pause_active:bool,
 pub pause_expired:bool,pub shake_expired:bool,
}
impl SpecialCamera{
 /// Direct event data, as well as a selected XML hit effect, enters through
 /// the same native start handler. A null effect leaves the timer unchanged.
 pub fn start_hit(&mut self,effect:Option<HitEffect>){
  let Some(effect)=effect else{return;};
  self.hit=Some(HitTimer{effect,pause_remaining:effect.pause,shake_remaining:effect.duration,pause_active:true,shake_active:true});
 }
 /// Native zoom initialization uses current automatic scale and clamps the
 /// target against PFFHHKACECF (constant 1). Reject malformed zero-duration data.
 pub fn start_zoom(&mut self,duration:i32,source_target:f32,automatic:f32){
  if duration<=0||!source_target.is_finite()||!automatic.is_finite(){return;}
  self.zoom=Some(ZoomTimer{scale:TimedScale{duration,elapsed:0,start:automatic,current:automatic,target:source_target.max(1.)},remaining:duration});
 }
 /// Separate pre-frame and post-frame phases preserve the original order.
 /// Missing DPI/world factor prevents shake rather than fabricating a value.
 pub fn before_frame(&mut self,factors:Option<[f32;2]>,world_factor:Option<f32>)->SpecialSample{
  let mut out=SpecialSample{requested_scale:0.,shake:[0.;2],pause_active:false,pause_expired:false,shake_expired:false};
  if let Some(h)=&mut self.hit{
   if h.pause_active{
    if h.pause_remaining<=0{h.pause_active=false;out.pause_expired=true;}
    h.pause_remaining-=1;
   }
   if h.shake_active{
    if h.shake_remaining<=0{h.shake_active=false;out.shake_expired=true;}
    h.shake_remaining-=1;
   }
   out.pause_active=h.pause_active;
   if h.shake_active{
    if let (Some([ampl,freq]),Some(world))=(factors,world_factor){
     out.shake=shake(h.effect.duration as f32,h.shake_remaining as f32,h.effect.amplitude,h.effect.frequency,ampl,freq,world);
    }
   }
   if !h.pause_active&&!h.shake_active{self.hit=None;}
  }
  if let Some(z)=&mut self.zoom{
   if z.remaining<=0{self.zoom=None;}
   else{z.remaining-=1;out.requested_scale=z.scale.current;}
  }
  out
 }
 pub fn after_frame(&mut self){if let Some(z)=&mut self.zoom{z.scale.advance();}}
}
#[cfg(test)]mod source_special_camera_tests{
 use super::*;
 #[test]fn native_xml_order_and_flag_conditions(){
  assert_eq!(select_hit_effect(true,true,true).unwrap().kind,HitKind::CriticalHit);
  assert_eq!(select_hit_effect(false,true,true).unwrap().kind,HitKind::HeadHit);
  assert_eq!(select_hit_flags(true,true,false,true).unwrap().kind,HitKind::Shock);
  assert!(select_hit_flags(true,true,false,false).is_none());
  assert_eq!(select_hit_flags(true,false,false,false).unwrap().kind,HitKind::HeadHit);
 }
 #[test]fn native_device_diagonal(){
  assert!(physical_diagonal(1920.,1080.,0.).is_none());
  let x=physical_diagonal(300.,400.,100.).unwrap();
  assert!((x-12.7).abs()<0.0001);
  assert_eq!(device_factors(5.),[0.75,1.]);
  assert_eq!(device_factors(40.),[0.3,0.75]);
  let f=device_factors(20.);
  assert!((f[0]-0.525).abs()<0.0001&&(f[1]-0.875).abs()<0.0001);
 }
 #[test]fn native_timers_before_frame_and_replacement(){
  let mut c=SpecialCamera::default();
  c.start_hit(select_hit_effect(false,true,false));
  let f=c.before_frame(Some([1.,1.]),Some(1.));
  assert!(f.pause_expired&&!f.pause_active&&!f.shake_expired);
  assert!((f.shake[0]-59.*3.*1.1_f32.sin()/60.).abs()<0.0001);
  c.after_frame();
  c.start_hit(None);
  assert!(!c.before_frame(None,None).pause_expired);
  c.start_hit(select_hit_effect(false,false,true));
  for _ in 0..30{assert!(c.before_frame(Some([1.,1.]),Some(1.)).pause_active);c.after_frame();}
  let f=c.before_frame(Some([1.,1.]),Some(1.));
  assert!(f.pause_expired&&f.shake_expired&&!f.pause_active);assert_eq!(f.shake,[0.;2]);
  assert!(!c.before_frame(None,None).shake_expired);
 }
 #[test]fn native_zoom_init_and_expiration(){
  let mut c=SpecialCamera::default();c.start_zoom(4,0.2,0.8);
  assert_eq!(c.before_frame(None,None).requested_scale,0.8);
  c.after_frame();
  assert_eq!(c.before_frame(None,None).requested_scale,1.);
  c.after_frame();
  for _ in 0..2{assert!(c.before_frame(None,None).requested_scale>0.);c.after_frame();}
  assert_eq!(c.before_frame(None,None).requested_scale,0.);
 }
}
'''
p.write_text(s,encoding="utf-8")

# Android display adapter: preserve the engine's uniform camera projection
# and OS logical-pixel conversion. The full window, not a 16:9 canvas,
# defines the render surface. Read Android densityDpi (Unity Screen.dpi's
# Android density bucket) and retain physical x/y density for diagnostics.
p=R/"src/save_bridge.rs";s=p.read_text(encoding="utf-8")
s+=r'''
#[cfg(target_os="android")]
pub fn screen_density()->Result<[f32;3],String>{
 with_activity(|env,a|{
  let res=env.call_method(a,"getResources","()Landroid/content/res/Resources;",&[])?.l()?;
  let m=env.call_method(&res,"getDisplayMetrics","()Landroid/util/DisplayMetrics;",&[])?.l()?;
  Ok([env.get_field(&m,"densityDpi","I")?.i()? as f32,
      env.get_field(&m,"xdpi","F")?.f()?,
      env.get_field(&m,"ydpi","F")?.f()?])
 })
}
#[cfg(not(target_os="android"))]
pub fn screen_density()->Result<[f32;3],String>{Err("Android display metrics unavailable".into())}
#[cfg(target_os="android")]
pub fn immersive()->Result<(),String>{
 use jni::objects::{JClass,JObject,JValue};
 with_activity(|env,a|{
  let loader=env.call_method(a,"getClassLoader","()Ljava/lang/ClassLoader;",&[])?.l()?;
  let name=JObject::from(env.new_string("com.razerfight.bridge.SaveBridge")?);
  let class=JClass::from(env.call_method(&loader,"loadClass","(Ljava/lang/String;)Ljava/lang/Class;",&[JValue::Object(&name)])?.l()?);
  env.call_static_method(&class,"immersive","(Landroid/app/Activity;)V",&[JValue::Object(a)])?;Ok(())
 })
}
#[cfg(not(target_os="android"))]
pub fn immersive()->Result<(),String>{Ok(())}
'''
p.write_text(s,encoding="utf-8")
p=R/"android_bridge/com/razerfight/bridge/SaveBridge.java";s=p.read_text(encoding="utf-8")
s=replace(s,"    public SaveBridge() {}",'''    public SaveBridge() {}
    // Run on Android's UI thread; never hide bars over a document picker.
    public static void immersive(Activity a) {
        a.runOnUiThread(() -> {
            if (a.isFinishing() || !a.hasWindowFocus()) return;
            android.view.Window w = a.getWindow();
            if (android.os.Build.VERSION.SDK_INT >= 28) {
                android.view.WindowManager.LayoutParams p = w.getAttributes();
                p.layoutInDisplayCutoutMode = android.os.Build.VERSION.SDK_INT >= 30
                    ? android.view.WindowManager.LayoutParams.LAYOUT_IN_DISPLAY_CUTOUT_MODE_ALWAYS
                    : android.view.WindowManager.LayoutParams.LAYOUT_IN_DISPLAY_CUTOUT_MODE_SHORT_EDGES;
                w.setAttributes(p);
            }
            w.addFlags(android.view.WindowManager.LayoutParams.FLAG_FULLSCREEN);
            android.view.View v = w.getDecorView();
            v.setSystemUiVisibility(
                android.view.View.SYSTEM_UI_FLAG_IMMERSIVE_STICKY |
                android.view.View.SYSTEM_UI_FLAG_FULLSCREEN |
                android.view.View.SYSTEM_UI_FLAG_HIDE_NAVIGATION |
                android.view.View.SYSTEM_UI_FLAG_LAYOUT_STABLE |
                android.view.View.SYSTEM_UI_FLAG_LAYOUT_FULLSCREEN |
                android.view.View.SYSTEM_UI_FLAG_LAYOUT_HIDE_NAVIGATION);
            if (android.os.Build.VERSION.SDK_INT >= 30) {
                w.setDecorFitsSystemWindows(false);
                android.view.WindowInsetsController ic = w.getInsetsController();
                if (ic != null) {
                    ic.setSystemBarsBehavior(android.view.WindowInsetsController.BEHAVIOR_SHOW_TRANSIENT_BARS_BY_SWIPE);
                    ic.hide(android.view.WindowInsets.Type.systemBars());
                }
            }
        });
    }''')
p.write_text(s,encoding="utf-8")
p=R/"src/android.rs";s=p.read_text(encoding="utf-8")
s+=r'''
/// Physical framebuffer and Android density, deliberately independent of
/// gameplay coordinates and the physics timestep.
#[derive(Resource,Default,Clone,Copy,Debug)]
pub struct DisplayMetrics{
 pub physical:Vec2,pub logical:Vec2,pub density_dpi:Option<f32>,
 pub physical_dpi:Option<Vec2>,pub os_scale:f32,
}
impl DisplayMetrics{
 pub fn world_factor(&self)->Option<f32>{
  (self.physical.y.is_finite()&&self.physical.y>0.).then_some(self.physical.y/768.)
 }
 pub fn diagonal_cm(&self)->Option<f32>{
  let dpi=self.density_dpi?;
  Some((self.physical* (2.54/dpi)).length())
 }
}
pub fn update_display(windows:Query<&Window,With<bevy::window::PrimaryWindow>>,
 mut display:ResMut<DisplayMetrics>,mut previous_focus:Local<bool>,mut elapsed:Local<f32>,time:Res<Time<bevy::time::Real>>){
 let Ok(w)=windows.single()else{return;};
 let physical=Vec2::new(w.physical_width() as f32,w.physical_height() as f32);
 let logical=Vec2::new(w.width(),w.height());
 if physical.min_element()<=0.||logical.min_element()<=0.{return;}
 *elapsed+=time.delta_secs();
 let refocused=w.focused&&!*previous_focus;
 let resized=physical!=display.physical;
 *previous_focus=w.focused;
 if refocused||resized||*elapsed>=1.{
  *elapsed=0.;
  if let Ok([density,x,y])=crate::save_bridge::screen_density(){
   display.density_dpi=(density.is_finite()&&density>0.).then_some(density);
   display.physical_dpi=(x.is_finite()&&y.is_finite()&&x>0.&&y>0.).then_some(Vec2::new(x,y));
  }
 }
 if w.focused&&(refocused||resized){let _=crate::save_bridge::immersive();}
 display.physical=physical;display.logical=logical;display.os_scale=w.scale_factor() as f32;
}
#[cfg(test)]mod display_tests{
 use super::*;
 #[test]fn source_world_factor_is_resolution_not_dpi(){
  for (h,f) in [(768.,1.),(1080.,1.40625),(1440.,1.875)]{
   let d=DisplayMetrics{physical:Vec2::new(h*2.,h),density_dpi:Some(400.),..Default::default()};
   assert_eq!(d.world_factor(),Some(f));
   let dd=DisplayMetrics{density_dpi:Some(200.),..d};
   assert_eq!(dd.world_factor(),d.world_factor());
   assert!((dd.diagonal_cm().unwrap()-2.*d.diagonal_cm().unwrap()).abs()<0.00001);
  }
  assert!(DisplayMetrics::default().diagonal_cm().is_none());
 }
}
'''
p.write_text(s,encoding="utf-8")
# Use the full actual viewport for UI, not inset-subtracted width/height.
# Preserve safe-inset measurements in the resource. Do not invent a
# universal DPI-dependent camera zoom or stretch the source map textures.
p=R/"src/original_scroll.rs";s=p.read_text(encoding="utf-8")
s=replace(s,"let size=Vec2::new(width-a[0]-a[2],height-a[1]-a[3]);let next=fit(size.x,size.y);",
"""// Logical width/height already account for Android's density scale.
 let size=Vec2::new(width,height);let next=fit(size.x,size.y);""")
s=replace(s," let a=v.insets.map(|x|x/v.scale);\n n.left=Val::Px(a[0]);n.top=Val::Px(a[1]);n.right=Val::Px(a[2]);n.bottom=Val::Px(a[3]);",
""" // Full-bleed root, no black bands from an inset-constrained root.
 n.left=Val::Px(0.);n.top=Val::Px(0.);n.right=Val::Px(0.);n.bottom=Val::Px(0.);""")
p.write_text(s,encoding="utf-8")
# Link the native effect kernel to the port's already emitted confirmed
# gameplay hit notifications, only in autumn practice. Do not map the
# synthetic Final cue to CriticalHit. Preserve the existing battle
# slowdown until the original pause-dispatch state machine is recovered.
p=R/"src/original_dojo.rs";s=p.read_text(encoding="utf-8")
s+=r'''
#[derive(Default)]
pub(crate) struct DojoImpact{
 effect:native_camera::SpecialCamera,
 pub(crate) pixels:[f32;2],
}
impl DojoImpact{
 pub(crate) fn record(&mut self,kind:crate::cinematic::Impact){
  use crate::cinematic::Impact::*;
  let effect=match kind{
   Critical=>native_camera::select_hit_effect(true,false,false),
   Head=>native_camera::select_hit_effect(false,true,false),
   Shock=>native_camera::select_hit_effect(false,false,true),
   Final=>None,
  };
  self.effect.start_hit(effect);
 }
 fn tick(&mut self,display:&crate::android::DisplayMetrics){
  let factors=display.diagonal_cm().map(native_camera::device_factors);
  let f=self.effect.before_frame(factors,display.world_factor());
  self.pixels=f.shake;self.effect.after_frame();
 }
}
pub fn fixed_practice_effects(mut fight:ResMut<crate::core::Fight>,session:Res<crate::campaign::Session>,
 display:Res<crate::android::DisplayMetrics>){
 let dojo=session.training&&session.stage.is_none()&&session.arena.as_deref().is_none_or(|id|matches!(id,"dojo"|"autumn"));
 if !dojo||!session.battle_visible(){fight.cinematic.dojo_impact=Default::default();return;}
 if session.active(){fight.cinematic.dojo_impact.tick(&display);}
}
'''
p.write_text(s,encoding="utf-8")
p=R/"src/cinematic.rs";s=p.read_text(encoding="utf-8")
s=replace(s,"pub cue:Option<(u64,Impact)>}","pub cue:Option<(u64,Impact)>,pub(crate) dojo_impact:crate::original_dojo::DojoImpact}")
s=replace(s,"pub fn record(&mut self,tick:u64,kind:Impact){if self.cue","pub fn record(&mut self,tick:u64,kind:Impact){self.dojo_impact.record(kind);if self.cue")
s=replace(s,"windows:Query<&Window,With<PrimaryWindow>>,mut rig:ResMut<Rig>","windows:Query<&Window,With<PrimaryWindow>>,display:Res<crate::android::DisplayMetrics>,mut rig:ResMut<Rig>")
s=replace(s,"clock.set_relative_speed(if s.active(){speed}else{1.});rig.last_tick=f.physics_ticks;",
"""// Native shake is expressed in screen-scaled units. Convert its pixel
   // displacement into the current orthographic world units; this is a
   // Bevy renderer adapter, not an extra gameplay zoom multiplier.
   if dojo_practice&&display.density_dpi.is_some()&&display.physical.y>0.{
    let [x,y]=f.cinematic.dojo_impact.pixels;
    rig.shake=Vec2::new(x,y)*(rig.height/display.physical.y);
   }
   clock.set_relative_speed(if s.active(){speed}else{1.});rig.last_tick=f.physics_ticks;""")
p.write_text(s,encoding="utf-8")
patch("src/lib.rs",".add_systems(FixedUpdate, (core::tick,menu_preview::fixed_home_preview).chain())",
      ".init_resource::<android::DisplayMetrics>()\n        .add_systems(PreUpdate, android::update_display)\n        .add_systems(FixedUpdate, (core::tick,menu_preview::fixed_home_preview,original_dojo::fixed_practice_effects).chain())")
native["special_effect_evidence"]["world_factor"]={"source":"KJEHICIEGHP.LGINOILFJGG static +0x44","formula":"physical_screen_height / 768","reference":[1365,768]}
native["special_effect_evidence"]["runtime_adapter"]="Android densityDpi via JNI; existing confirmed practice impact notifications mapped to native hit-effect selector, screen displacement converted to Bevy orthographic units. No Final-to-Critical alias. Native event registrations, exact pause logic and zoom-event producer remain pending."
native["special_effect_evidence"]["fullscreen"]="Android immersive cutout-capable window; full logical menu root; original image aspect preserved. Device verification and cutout control layout still pending."
save(R/"analysis/autumn_dojo_native_evidence.json",native)

# Exact source animation camera actions. The native action parser recognizes
# ShakeScreen and ZoomEffect; event-only and conditional rows are kept in the
# audit, not fired from an unrelated move. Reused clips are not identities.
moves_xml=R/"source_data/config/animations/moves.xml"
assert sha(moves_xml)=="9fdcce0387db79376ca8506663f1f6de76cd07568e142ff3a9c2596b8c645d14"
from collections import defaultdict
variants=defaultdict(list)
camera_action_audit=[]
for move in ET.parse(moves_xml).getroot().find("Moves"):
    name=move.get("Name","");clip=Path(move.get("FileName","")).stem.lower()
    if not name or not clip:continue
    rows=[]
    for action in move.findall("Actions/*"):
        if action.tag not in ("ZoomEffect","ShakeScreen"):continue
        row={"move":name,"clip":clip,"tag":action.tag,"attrs":dict(action.attrib)}
        camera_action_audit.append(row)
        allowed={"Frame","EffectTime","ZoomScale"} if action.tag=="ZoomEffect" else {"Frame","EffectTime","PauseTime","AmplitudeX","AmplitudeY","FrequencyX","FrequencyY"}
        if set(action.attrib)!=allowed or len(action)!=0:continue
        try:
            v={"frame":int(action.get("Frame")),"duration":int(action.get("EffectTime")),
               "pause":None,"amplitude":None,"frequency":None,"zoom":None}
            if action.tag=="ZoomEffect":v["zoom"]=float(action.get("ZoomScale"))
            else:
                v["pause"]=int(action.get("PauseTime"))
                v["amplitude"]=[float(action.get("Amplitude"+i)) for i in ("X","Y")]
                v["frequency"]=[float(action.get("Frequency"+i)) for i in ("X","Y")]
        except (ValueError,TypeError):continue
        if v["frame"]>0 and v["duration"]>0:rows.append(v)
    variants[name+"|"+clip].append(rows)
actions={k:v[0] for k,v in variants.items() if v[0] and all(x==v[0] for x in v)}
assert any(any(a["zoom"] is not None for a in v) for v in actions.values())
assert any(any(a["amplitude"] is not None for a in v) for v in actions.values())
save(D/"dojo_camera_actions.json",actions)
save(R/"analysis/dojo_camera_actions_report.json",{
 "source_sha256":sha(moves_xml),"rows":camera_action_audit,
 "direct_frame_actions":sum(map(len,actions.values())),
 "live_scope":"autumn practice; actual native reported frame and exact move + clip identity",
 "not_bound":"conditional, inherited, non-frame and unresolved special/child-model events"})
# Distinguish impact pause from the user Pause screen. Native registration
# event 0 clears simulation flag +0x62, event 1 restores it. Camera stage
# continues under the independent +0x61 flag.
p=R/"src/original_dojo.rs";s=p.read_text(encoding="utf-8")
s=replace(s," pub(crate) pixels:[f32;2],"," pub(crate) pixels:[f32;2],\n paused:bool,\n pub(crate) requested_scale:f32,\n last_frame:[Option<(&'static str,&'static str,i32,u32)>;2],")
s=replace(s,"self.pixels=f.shake;self.effect.after_frame();","self.pixels=f.shake;self.paused=f.pause_active;self.requested_scale=f.requested_scale;self.effect.after_frame();")
s=replace(s," display:Res<crate::android::DisplayMetrics>){\n let dojo=session.training", " display:Res<crate::android::DisplayMetrics>,lib:Option<Res<crate::assets::Library>>){\n let dojo=session.training")
s=replace(s,"if !dojo||!session.battle_visible(){fight.cinematic.dojo_impact=Default::default();return;}\n if session.active(){fight.cinematic.dojo_impact.tick(&display);}",
"""if !dojo||!session.battle_visible()||!fight.ready{fight.cinematic.dojo_impact=Default::default();return;}
 if session.active(){
  let f=&mut *fight;
  if !f.cinematic.dojo_impact.paused{
   if let Some(lib)=lib{
    let p0=crate::physics::current_world(&f.actors[0],&lib)[54].truncate();
    let p1=crate::physics::current_world(&f.actors[1],&lib)[54].truncate();
    let pair_distance=p0.distance(p1);
    let automatic=if display.physical.min_element()>0.{
     Some(native_camera::automatic_scale(display.physical.x/display.physical.y*data().world[1],pair_distance))
    }else{None};
    for (i,a) in f.actors.iter().enumerate(){f.cinematic.dojo_impact.observe(i,a,automatic);}
   }
  }
  f.cinematic.dojo_impact.tick(&display);
 }""")
s+=r'''
#[derive(Clone,Copy,Debug,Deserialize)]
struct CameraAction{frame:i32,duration:i32,pause:Option<i32>,amplitude:Option<[f32;2]>,frequency:Option<[f32;2]>,zoom:Option<f32>}
fn camera_actions(name:&str,clip:&str)->&'static [CameraAction]{
 static DATA:OnceLock<std::collections::BTreeMap<String,Vec<CameraAction>>>=OnceLock::new();
 DATA.get_or_init(||serde_json::from_str(include_str!("../assets/data/dojo_camera_actions.json")).expect("source camera frame actions"))
  .get(&format!("{name}|{clip}")).map(Vec::as_slice).unwrap_or(&[])
}
fn new_frame(previous:Option<(&str,&str,i32,u32)>,current:(&str,&str,i32,u32))->bool{
 previous.is_none_or(|(name,clip,index,age)|name!=current.0||clip!=current.1||index!=current.2||age>current.3)
}
impl DojoImpact{
 fn observe(&mut self,owner:usize,a:&crate::core::Actor,automatic:Option<f32>){
  let current=crate::physics::source_move(a).zip(crate::physics::native_event_index(a))
   .map(|(name,index)|(name,a.clip(),index,a.anim.tick));
  let old=self.last_frame[owner];self.last_frame[owner]=current;
  let Some((name,clip,index,age))=current else{return;};
  if !new_frame(old,(name,clip,index,age)){return;}
  for row in camera_actions(name,clip).iter().filter(|r|r.frame==index){
   if let Some(zoom)=row.zoom{
    if let Some(scale)=automatic{self.effect.start_zoom(row.duration,zoom,scale);}
   }else if let (Some(pause),Some(amplitude),Some(frequency))=(row.pause,row.amplitude,row.frequency){
    self.effect.start_hit(Some(native_camera::HitEffect{kind:native_camera::HitKind::Authored,pause,duration:row.duration,amplitude,frequency}));
   }
  }
 }
 pub(crate) fn held(&self)->bool{self.paused}
 pub(crate) fn zoom_height(&self,aspect:f32)->Option<f32>{
  if self.requested_scale<=0.||!aspect.is_finite()||aspect<=0.{return None;}
  let d=data();let c=d.camera.as_ref()?;
  let p=native_camera::projection(aspect,1.,d.world[0],d.world[1],d.floor);
  let min=native_camera::min_scale(p.nominal_scale,d.world[0],c.max_width);
  Some(d.world[1]/self.requested_scale.max(min).max(p.nominal_scale))
 }
}
pub fn practice_simulation_enabled(f:Res<crate::core::Fight>,s:Res<crate::campaign::Session>)->bool{
 let dojo=s.training&&s.stage.is_none()&&s.arena.as_deref().is_none_or(|id|matches!(id,"dojo"|"autumn"));
 !dojo||!s.active()||!f.ready||!f.cinematic.dojo_impact.held()
}
#[cfg(test)]mod native_camera_event_live_tests{
 use super::*;
 #[test]fn source_action_identity_and_repeated_frame(){
  let k=camera_actions("KiboAbilityStartPlayerHit","ability_kibo_player_active");
  assert!(k.iter().any(|a|a.frame==20&&a.duration==120&&a.zoom==Some(0.4)));
  assert!(k.iter().any(|a|a.frame==62&&a.duration==45&&a.amplitude==Some([5.,10.])));
  assert!(camera_actions("Unknown","ability_kibo_player_active").is_empty());
  assert!(!new_frame(Some(("m","c",20,42)),("m","c",20,43)));
  assert!(new_frame(Some(("m","c",20,42)),("m","c",20,1)));
  assert!(new_frame(Some(("m","c",20,42)),("m","c",21,43)));
 }
 #[test]fn fixed_pause_releases_without_advancing_models(){
  let mut d=DojoImpact::default();
  let display=crate::android::DisplayMetrics::default();
  d.record(crate::cinematic::Impact::Critical);d.tick(&display);assert!(d.held());
  let mut skipped=0;while d.held(){skipped+=1;d.tick(&display);assert!(skipped<=31);}
  assert_eq!(skipped,30);
  d.record(crate::cinematic::Impact::Head);d.tick(&display);assert!(!d.held());
 }
}
'''
p.write_text(s,encoding="utf-8")
p=R/"src/cinematic.rs";s=p.read_text(encoding="utf-8")
s=replace(s,"if dojo_practice&&display.density_dpi.is_some()&&display.physical.y>0.{\n    let [x,y]=f.cinematic.dojo_impact.pixels;\n    rig.shake=Vec2::new(x,y)*(rig.height/display.physical.y);\n   }\n   clock.set_relative_speed(if s.active(){speed}else{1.});", """if dojo_practice{
    if let Some(height)=f.cinematic.dojo_impact.zoom_height(aspect){
     rig.height=height;rig.width=height*aspect;
    }
    if f.cinematic.dojo_impact.held(){rig.alpha=1.;}
    rig.shake=Vec2::ZERO;
    if display.physical.y>0.{
     let [x,y]=f.cinematic.dojo_impact.pixels;
     rig.shake=Vec2::new(x,y)*(rig.height/display.physical.y);
    }
    // Never slow the fixed clock: the model-step gate stops simulation
    // while the camera counters continue at 60 Hz.
    speed=1.;
   }
   clock.set_relative_speed(if s.active(){speed}else{1.});""")
p.write_text(s,encoding="utf-8")
patch("src/lib.rs","(core::tick,menu_preview::fixed_home_preview,original_dojo::fixed_practice_effects).chain()",
      "(core::tick.run_if(original_dojo::practice_simulation_enabled),menu_preview::fixed_home_preview,original_dojo::fixed_practice_effects).chain()")
native["special_effect_evidence"]["runtime_pause"]={
 "pause_start":"CPPLNBDPBGM.HKIAHGFHMIK (event 0) clears +0x62",
 "pause_end":"CPPLNBDPBGM.OFHMJAKPEDJ (event 1) sets +0x62",
 "tick":"CPPLNBDPBGM.NAKIMBDKMKM updates simulation when +0x62, camera when +0x61",
 "adapter":"fixed core simulation gate only in autumn practice; camera timers continue, no relative-speed hitstop"}
native["special_effect_evidence"]["runtime_frame_actions"]={"direct_action_rows":sum(map(len,actions.values())),"source":"moves.xml","identity":"move + clip + native reported index","remaining":"unsupported source controllers, event-only/conditional/inherited actions and live comparison"}
save(R/"analysis/autumn_dojo_native_evidence.json",native)

# Original NewParticleEffect wrapper and retained serialized prefab components.
# Unity Simulate is an internal call, not the Shuriken implementation itself.
# Preserve that distinction: the clock and source parameters are recovered,
# the analytic renderer's RNG and integration remain an independent adapter.
particle_report=load(R/"analysis/particles_preview28_report.json")
leaf_audit=[]
with zipfile.ZipFile(apk) as z:
    names=set(z.namelist())
    for leaf in leaves:
        name=leaf["name"];p,m,g=(v[name] for v in profiles)
        record=particle_report["prefabs"][name]
        components={}
        for klass in ("1","4","198","199"):
            c=record["components"][klass]
            raw=(R/"source_data/particles_preview28"/c["file"]).read_bytes()
            assert len(raw)==c["bytes"] and hashlib.sha256(raw).hexdigest()==c["sha256"]
            components[klass]=c["sha256"]
            if klass=="198":
                assert struct.unpack_from("<ff",raw,12)==(2.,1.)
                assert hashlib.sha256(raw).hexdigest()==m["component_sha256"]==g["component_sha256"]
            if klass=="4":
                assert struct.unpack_from("<4f",raw,12)==(0.,0.,0.,1.)
                assert struct.unpack_from("<3f",raw,40)==(1.,1.,1.)
        assert p["rate"]==3 and p["life"]==[5,5] and p["speed"]==[0,0]
        assert p["duration"]==2 and p["simulation_speed"]==1 and p["max_particles"]==1000
        assert p["gravity"]==[-2,-2] and p["start_color"]==[1,1,1,1]
        assert not m["velocity_enabled"] and not m["size_enabled"] and m["rotation_enabled"]
        assert g["shape_type"]==5 and g["shape_rotation"]==[0,0,0]
        assert g["force_enabled"] and not g["noise"]["enabled"]
        assert record["parameters"]["color_flags"]==[1,0]
        source=record["source"]
        actual_sha=hashlib.sha256(z.read(source)).hexdigest() if source in names else None
        leaf_audit.append({"name":name,"layer":leaf["layer"],"index":leaf["index"],
            "source":source,"recorded_source_sha256":record["source_sha256"],
            "actual_apk_sha256":actual_sha,"exact_apk_match":actual_sha==record["source_sha256"],
            "components":components,"parameters":record["parameters"]})
native["leaf_generator"]={
 "wrapper":{"parser":"MNEPLHNCLAF.APMLMBAGKDC","kind":2,
 "creation":"Pause(); localPosition=(XML X,-XML Y,-0.1)",
 "initialization":"150 Simulate(max(2*dt,0)) calls with restart=true, children=true, fixedTimeStep=true; NOT 150 accumulated steps",
 "tick":"Simulate(dt,withChildren=true,restart=false,fixedTimeStep=true) with dt=input*1/60 when positive"},
 "prefabs":leaf_audit,
 "runtime":"60 Hz clock shared by Home and autumn practice; finite particle birth, death and reuse; no fabricated prefilled particles or fade; no gameplay RNG coupling",
 "limitations":["Unity native internal call does not expose Shuriken RNG, exact emission phase, or solver integration. The adapter uses deterministic birth indices and analytic motion.",
 "Initial analytic clock models the final restart plus first normal step (3/60 at tick 1); Unity's internal fixedTimeStep and prewarm semantics require engine/device comparison.",
 "The existing local particle projection is retained pending native renderer verification."]}
save(R/"analysis/autumn_dojo_native_evidence.json",native)
# Shared source leaf sampler. Use exact integer ticks for the emission schedule.
# The same sampler serves Home UI and autumn battle sprites; unrelated arena
# particles keep their prior implementation.
p=R/"src/live_arenas.rs";s=p.read_text(encoding="utf-8")
s=replace(s,"elapsed:f64, ready:bool }","elapsed:f64, ready:bool, autumn_ticks:u64 }")
s=replace(s,"scene.elapsed=0.;scene.ready=false;","scene.elapsed=0.;scene.ready=false;scene.autumn_ticks=0;")
s=replace(s,"if let Some(j)=part.particle{particle(o,j,part.particle_count,age,camera,y_adjust,part.z,&mut sprite,&mut transform)}",
"""if let Some(j)=part.particle{
                    if requested=="autumn"&&autumn_leaf_name(&o.name){
                        autumn_leaf_particle(o,j,part.particle_count,scene.autumn_ticks,camera,y_adjust,part.z,&mut sprite,&mut transform)
                    }else{particle(o,j,part.particle_count,age,camera,y_adjust,part.z,&mut sprite,&mut transform)}
                }""")
s=replace(s,"slot:usize,count:usize,seconds:f32)->Option<(Vec2,Vec2,f32,Color)>","slot:usize,count:usize,ticks:u64)->Option<(Vec2,Vec2,f32,Color)>")
s=replace(s,"if !source_particle(o,p,slot,count,seconds,0.,0.,0.,&mut sprite,&mut transform){return None;}","if !autumn_leaf_particle(o,slot,count,ticks,0.,0.,0.,&mut sprite,&mut transform){return None;}")
s=replace(s,"autumn_leaf_sample(&db,layer,index,i,count,1.)","autumn_leaf_sample(&db,layer,index,i,count,60)")
s+=r'''
/// Original wrapper initializes with restart=true, then advances normally.
/// These tick ages implement a bounded, deterministic source-parameter
/// adapter, not Unity's unrecovered Shuriken random-number implementation.
fn autumn_leaf_birth(slot:usize,count:usize,ticks:u64)->Option<(u64,f32)>{
 if ticks==0||count!=15||slot>=count{return None;}
 let clock=ticks.saturating_add(2);
 let total=clock/20; // 60 Hz / 3 emissions per second
 let first=slot as u64+1;
 if total<first{return None;}
 let ordinal=first+((total-first)/count as u64)*count as u64;
 let age=clock-ordinal*20;
 if age>=300{return None;}
 Some((ordinal,age as f32/60.))
}
fn autumn_leaf_name(name:&str)->bool{
 matches!(name,"leafs_red"|"leafs_orange"|"leafs_red_small"|"leafs_orange_small")
}
fn autumn_leaf_particle(o:&Object,i:usize,n:usize,ticks:u64,camera:f32,y_adjust:f32,z:f32,
 sprite:&mut Sprite,transform:&mut Transform)->bool{
 let Some(p)=o.controller.as_ref()else{return false;};
 let (Some(m),Some(g))=(&p.motion,&p.spatial)else{return false;};
 let Some((ordinal,age))=autumn_leaf_birth(i,n,ticks)else{return false;};
 let seed=(o.layer as u32).wrapping_mul(65537)
  .wrapping_add((o.index as u32).wrapping_mul(257))
  .wrapping_add((ordinal as u32).wrapping_mul(0x9e3779b9));
 let r=|offset:u32|random(seed.wrapping_add(offset));
 let birth_phase=((ordinal%6) as f32)/6.; // 3/s, source duration 2 s
 let life=p.lifetime_curve.sample(birth_phase,r(0));
 if age>=life{return false;}
 let phase=age/life;
 let local=g.position(m,age,life,birth_phase,seed);
 let angle=-m.start_rotation.sample(birth_phase,r(42))
  -m.rotation_curve.integral(phase,r(54))*life;
 let size=m.start_size.sample(birth_phase,r(63));
 // Original color is constant white with full alpha. No edge fade.
 transform.translation=Vec3::new(o.x+local.x-camera*o.factor,-o.y+y_adjust-local.y,z);
 transform.rotation=Quat::from_rotation_z(angle);
 sprite.custom_size=Some(Vec2::splat(size));
 sprite.rect=rect(o,0);
 sprite.color=Color::srgba(p.start_color[0],p.start_color[1],p.start_color[2],p.start_color[3]);
 true
}
#[derive(Resource,Default)]
pub struct AutumnLeafClock{pub home_ticks:u64,home_active:bool}
pub fn fixed_autumn_leaves(session:Res<Session>,mut clock:ResMut<AutumnLeafClock>,
 scene:Option<ResMut<Scene>>){
 let home=session.screen==crate::campaign::Screen::Home;
 if home{
  if !clock.home_active{clock.home_ticks=0;}
  clock.home_ticks=clock.home_ticks.saturating_add(1);
 }else{clock.home_ticks=0;}
 clock.home_active=home;
 if let Some(mut scene)=scene{
  if scene.key.as_deref()==Some("autumn")&&scene.ready&&session.active(){
   scene.autumn_ticks=scene.autumn_ticks.saturating_add(1);
  }
 }
}
#[cfg(test)]mod source_leaf_schedule_tests{
 use super::*;
 fn alive(t:u64)->usize{(0..15).filter(|&i|autumn_leaf_birth(i,15,t).is_some()).count()}
 #[test]fn no_fabricated_prewarmed_population(){
  assert_eq!(alive(0),0);assert_eq!(alive(17),0);assert_eq!(alive(18),1);
  assert_eq!(alive(58),3);assert_eq!(alive(298),15);
  assert_eq!(autumn_leaf_birth(0,15,317).unwrap().0,1);
  assert_eq!(autumn_leaf_birth(0,15,318),Some((16,0.)));
  for t in 298..1000{assert_eq!(alive(t),15);}
 }
 #[test]fn original_constant_color_and_size_ranges(){
  let db=LiveArenas::load();let arena=db.get("autumn").unwrap();
  for o in arena.objects.iter().filter(|o|autumn_leaf_name(&o.name)){
   let p=o.controller.as_ref().unwrap();
   for i in 0..15{
    let mut sprite=Sprite::default();let mut transform=Transform::default();
    assert!(autumn_leaf_particle(o,i,15,298,0.,0.,0.,&mut sprite,&mut transform));
    assert_eq!(sprite.color,Color::srgba(1.,1.,1.,1.));
    let size=sprite.custom_size.unwrap();
    assert!(size.x>=p.size[0]-0.0001&&size.x<=p.size[1]+0.0001);
    assert!(transform.translation.is_finite());
   }
  }
 }
}
'''
p.write_text(s,encoding="utf-8")
p=R/"src/original_dojo.rs";s=p.read_text(encoding="utf-8")
s=replace(s,"factor:f32,elapsed:f32}","factor:f32}")
s=replace(s,"factor:e.factor,elapsed:0.","factor:e.factor")
s=replace(s,"pub fn animate_leaves(preview:Res<Preview>,time:Res<Time<Real>>,","pub fn animate_leaves(preview:Res<Preview>,clock:Res<crate::live_arenas::AutumnLeafClock>,")
s=replace(s,"mut q:Query<(&mut DojoLeaf,&mut Node,&mut ImageNode,&mut Transform,&mut Visibility)>","mut q:Query<(&DojoLeaf,&mut Node,&mut ImageNode,&mut Transform,&mut Visibility)>")
s=replace(s,"for (mut f,mut n,mut img,mut tr,mut vis) in &mut q{\n  f.elapsed+=time.delta_secs().min(0.1);\n  let sample=crate::live_arenas::autumn_leaf_sample(&db,f.layer,f.index,f.slot,f.count,f.elapsed);",
"""for (f,mut n,mut img,mut tr,mut vis) in &mut q{
  let sample=crate::live_arenas::autumn_leaf_sample(&db,f.layer,f.index,f.slot,f.count,clock.home_ticks);""")
p.write_text(s,encoding="utf-8")
patch("src/lib.rs",".init_resource::<android::DisplayMetrics>()",
      ".init_resource::<android::DisplayMetrics>()\n        .init_resource::<live_arenas::AutumnLeafClock>()")
patch("src/lib.rs","menu_preview::fixed_home_preview,original_dojo::fixed_practice_effects).chain()",
      "menu_preview::fixed_home_preview,original_dojo::fixed_practice_effects,live_arenas::fixed_autumn_leaves).chain()")

# Verify the supplied native Unity engine against the actual original APK.
# Offsets are ELF virtual addresses, not raw file positions.
with zipfile.ZipFile(apk) as z:
    unity=z.read("lib/arm64-v8a/libunity.so")
unity_sha=hashlib.sha256(unity).hexdigest()
assert unity_sha=="ccdf24340ab698a30c1a917de3a54fbe03fd142ff243703a67feb2e169458b20",unity_sha
assert unity[:6]==b"\x7fELF\x02\x01" and struct.unpack_from("<H",unity,18)[0]==183
ph=struct.unpack_from("<Q",unity,32)[0]
entsize,count=struct.unpack_from("<HH",unity,54)
def unity_read(address,n):
    for i in range(count):
        kind,flags,off,va,_,size,_,_=struct.unpack_from("<IIQQQQQQ",unity,ph+i*entsize)
        if kind==1 and va<=address and address+n<=va+size:
            return unity[off+address-va:off+address-va+n]
    raise ValueError(hex(address))
unity_regions=[
 ("QualitySettings.softParticles.transfer",0xb7caa0,0x38,"ee356c54b16c39ac52f2af688925129a69ae70eaee20e39a533dd8e0a0aadb22"),
 ("QualitySettings.softParticles.deserialize",0xb7e2c0,0x68,"47d3649aa3819ba13f4b5422a09dc11525200471ce61eec63a4bbbeae1cc1790"),
 ("ShaderKeyword.SOFTPARTICLES_ON.registration",0x529f14,0x18,"a44fd358bdc45ad01e5b6fca294febce90063bd20a7c12a23778ac85050d6a9f"),
 ("QualitySettings.softParticles.name",0xf904f,14,"383dd227ca4930ac592192488a7ccbe16f57e96f03ff84691fe9d243597204e1"),
 ("ShaderKeyword.SOFTPARTICLES_ON.name",0x1387af,17,"cb8bbc46efbaefaf9e820e5f26bf856b67d97f13cb13b45b5bf35b6c805f529c"),
 ("ParticleSystemRenderer.mesh_callback_selection",0xb26f7c,0x30,"d1af3aede0c5a0cf1e0290746ae31d7fd93ebe9389aadb9a8e65520ebffcbd43"),
 ("ParticleSystemRenderer.mesh_callback_0",0xb211d4,0x38,"065445cc1b0b9549d8d157664063825857cdbdcada479c7ea0b47f136b63d5b6"),
 ("ParticleSystemRenderer.mesh_callback_1",0xb2120c,0x38,"d7c45914ef042ee561d71100f01c0bd8f42c67be8aa35cf9ee094074c5771c9b"),
 ("ParticleSystemRenderer.mesh_callback_2",0xb21244,0x38,"db80e43ec4bff5e4553d4901d6340ebbf609ee18966500898da24de8226a54da"),
 ("ParticleSystemRenderer.mesh_job_0",0xb21324,0xc0,"9cbd601c1ad8d1b0f8a0e49970730b5f8a6705f20c386ff3d918b389c1ba1f98"),
 ("ParticleSystemRenderer.mesh_job_1",0xb21a08,0x80,"203addb7a5937d3f57cb90b501646232cb336bc0e33af8b1037fba91a14d6871"),
 ("ParticleSystemRenderer.mesh_job_2",0xb220fc,0x80,"1fec39e6647b6f8f5e91a290278490ee2790faaeb4c1e0b44ffaa0cfbee73a7e"),
 ("ParticleSystemRenderer.transfer_mesh_reference",0xb2b5ec,0x150,"c6786bc879f038b7ef7f526909b2d4abb2f14d367fd9efccfc2c1e146c6b5902"),
 ("ParticleSystemRenderer.transfer_fields",0xb2a854,0xa1c,"e9dc6551ed98651432e95d79a6ef37499680bbfb3176b412bac2ab2e08f34ff4"),
 ("ParticleSystemRenderer.validate_size_and_flip",0xb257e0,0xb4,"4c042616dea1a3123057c63d764187dd0d3b9828ae5ccc90640a99814be5fe99"),
 ("ParticleSystemRenderer.copy_config",0xb27364,0xb4,"a2c0e1b3fb6af94c4cd32a22238ebf428f4aaef4ca78775b043c3a5b78f692fa"),
 ("ParticleSystemRenderer.mesh_vs_billboard_dispatch",0xb26f7c,0xec,"a91ac6d6feba964d8147800c956faebc68abd8279051802250f530607a9075b8"),
 ("InitialModule.inverse_lifetime",0xb0e0b0,0x40,"497425f6b941d3ed6470cb0bbe2e63c36d354b992f57063efeefb48ca88257dd"),
 ("ParticleSystem.normalized_age_update",0xb379ec,0x58,"c66c64f9eb88176744f30171143f7c4897115b92ab565da3b1da7cda63e0d680"),
 ("ParticleSystem.expired_age_mask",0xb37f78,0xd4,"7637c80505b5d93076f751355626cf1dc3da88e9478c7f89bf47f4e757e8ac53"),
 ("ParticleSystem.remove_expired_lanes",0xb3804c,0x1a0,"c1c81ac93f185207281931799bb4a04b951e9cf8d61b7df49dce5192657c02db"),
 ("ParticleSystem.swap_remove",0xb283dc,0x38,"1fa404a19787ecca217458ed3ff67cdb054cb5df02362e387370423f594b8344"),
 ("ParticleSystem.copy_particle",0xb398bc,0xf0,"02fc200c0ab965247c23b5c720c3126df82ac5964360216afaf2ead2e5d2fd2e"),
 ("ParticleSystem.rotation_z_update",0xb37d14,0x40,"89ee7edb768f76661e50a3c8e2da401257f081297a8167cf0e94fee05d4cd3f2"),
 ("ParticleSystemRenderer.transfer_modes",0xb2a854,0x3fc,"2b096e4da71bd5962a845f22f1986bb0991f8c68811fcabc27266cac0955fce3"),
 ("ParticleSystemRenderer.transfer_max_size",0xb2ab90,0x8c,"99f83344125469ba61b85b70dab957f79329cd807cb30a882a9960a090412dca"),
 ("ParticleSystemRenderer.transfer_alignment_pivot",0xb2b0f4,0xd0,"77bf8aeecaac2ecc30a35e1b8c42cac8159ed6e0d1e494cf305dcfc88fe1ee55"),
 ("ParticleSystem.Simulate.registration",0x3c9fa8,0x14,"ea8f4e0fe7c4234b551299502fdc4c11eae8b4191b3791e133d1729d627ada84"),
 ("ParticleSystem.Simulate.fixed_flags",0x3c96b0,0x74,"7465c6cfd511da30da58cab479c307c250f8bc4044af5036c48a97879d638684"),
 ("ParticleSystem.select_timestep",0xb38e70,0x84,"3713e712e65692dc04c91bcbb5273d74bb0cceb95ddfa834f13f09711aa1bfe9"),
 ("ParticleSystem.accumulate_simulation_time",0xb364dc,0x1d8,"d0db819941e4977492ff8189d7324e5c8220767a176b8079f13a525b32469396"),
 ("ParticleSystem.fixed_loop",0xb42390,0x80,"82a89c8cf4f381d6e5b2efbdf5451872a5df071849916842b240826cfde24de8"),
 ("ParticleSystem.update_existing",0xb42488,0x74,"66ed79e07d0d9c93bab629f287a813eea22b4535d97d77989c25b7467b917c88"),
 ("ParticleSystem.emission_dispatch",0xb4253c,0x30,"b52fcd9f71d28aefa110c37e68eea638cbe9ec7b924f2dec32e571b30048cda9"),
 ("ParticleSystem.emit_then_subtract_step",0xb425f0,0x44,"fc35f88dc1ced24b936f1ff938bc124eaf74a43cdebff7a2733d8de1646c4e31"),
 ("EmissionModule.constant_rate_accumulator",0xaeb418,0x1ec,"9c355d8fab6dc18d273b2378b2d0eadfda62ae20613773effd485ee0d10e3ef7"),
 ("EmissionModule.reset",0xb3bc24,0x58,"0137598dadc4889db22ac8636b5fd4fd6735e32a702326b95c875c33fb10f10e"),
 ("TimeManager.serialized_fields",0x4b1784,0x104,"f619740455a535c9f95935a0a5c87a4ee0b3a4062b56a8751bf604a2b87c5f5f"),
 ("TimeManager.deserialize",0x4b1888,0x1f4,"782cebdb6230aba30c5def744d35a27541d71e8b5b0d9a6086acdf9a4ea1c5cc"),
 ("InitialModule.zero_initial_age",0xb0dfdc,0x90,"5f9feac0d687788b59dc0077e14aec541ad504cc0148385ed0e4aaedfcf9dc2f"),
 ("Random.Range.xorshift",0x399f18,0x54,"a78d74ef5e942887c0c3b5577c4a776d9f14f0770cc7925a9c3badd7492a4203"),
 ("ParticleSystem.reset.seed",0xb3bbd0,0x90,"cecbb695ac5a66ef3b453a5f8a398539316dea55885cf03582985ad1e16bd2f9"),
 ("ParticleSystem.seed_to_random",0xb09b4c,0x20,"61851233a55f941af45bff3c4cf8acd817a7047a57949548dc1ee898748dc685"),
 ("ForceModule.constant_range",0xaed154,0x1c8,"686b25da4106096ecbbc385f11a7550a3ee86e7d50056c4de1c97f2ea7c31fe5"),
 ("ParticleManager.constructor",0xb478ac,0x9c,"1b7ccef838577837a6a36bec4ecd78b9b7a96e3f26c8e16908dd9c0bb42109f5"),
 ("Random.entropy_initialization",0x4c159c,0x10c,"2af26ce3761e1c8d5163f5e8994855c9682a27b3809a6eb85e0e893836e6755e"),
 ("Random.read_entropy",0x5576fc,0x78,"19a29c8d4a1542bdea987a8c6a7431cbb0c7f16ef8638f513165569ca1b6a502"),
 ("ParticleSystem.auto_seed_reset",0xb3bbec,0x3c,"60be0abc6c133894e77ae55d91abdf9f4c8fa51f3a3602351263439074f97690"),
 ("ParticleSystem.simulate_restart",0xb33fa0,0xac,"8f1fc589ba05276c98198a3ae6e346dd35c13eefc00b25a4825428383f3a478d"),
 ("ParticleSystem.serialized_autoRandomSeed",0xaf2a60,0x50,"23b64aa79b61349e0995d4a9be9cfdf6aaae60c0ce71fc493a91a54dc6859ed3"),
 ("ParticleSystem.emit_align_four",0xb3ceec,0x144,"a2ab9fb6fc037de116b0a7f05065dd2553524539c70117a021a4d6b9115f7ace"),
 ("InitialModule.group_loop",0xb0df84,0x10,"71c0598034359c74d88d4514e6d98c42f7e37c0cb6b31a860b0f9f26da5c3c80"),
 ("ParticleSystem.gravity_before_force",0xb40e9c,0x30,"738f23b356708f60a3e1cbd9c1bc1f25daa155df5f054c6e35a541bdae9f0527"),
 ("ParticleSystem.force_dispatch",0xb40fa8,0x2c,"b599944e8f12b6b1f8c9b7f9129430acf4d85ceb62d34fd81254718d58cc7f22"),
 ("InitialModule.gravity_velocity_update",0xb0f3f8,0xf8,"267dc29c39a6dedcdb7343b764db0776aed834cf867124a27ede601ae900000f"),
 ("InitialModule.gravity_lookup",0xb0dc94,0x80,"ac0af586b9257513158a7d64205de60c8594056b6d42dbfcad280d5c2a4e84cb"),
 ("ParticleSystem.position_update",0xb37b40,0x98,"0874ae1c905682687ae74728148e838eba9cd4151c49e32e654e041f87d9a5b1"),
 ("ParticleSystem.module_then_position",0xb38cf0,0x38,"d434d04f5b5a0cf9dda2463cb699a500817cad9207dc2c22a40c5572e9bcbd25"),
 ("InitialModule.SIMD_particle_seed",0xb0df90,0x50,"49d3a9422830862f0b674045f77079bbd5f8759dc0cc39eb43c25748f08cc226"),
 ("SIMD.seed_four_lanes",0x4c14c4,0x44,"deeef1ed11a41b0b53767ed43fe2e5d5b8c2291031b06f1be5cec6203e55aa1d"),
 ("SIMD.seed_lane_offsets",0x153890,0x10,"f186d640de00024cf5ec16bf6082f3e41d77fa2a60c3d1a3d4c4cbff980699f5"),
 ("InitialModule.reset",0xb1013c,0x2c,"2fc2f41c0a4677ebc2fc8036056d76574095e53772e0df180690e3ada5accb07"),
 ("InitialModule.seed_lifetime_size_draws",0xb0df90,0x1d8,"545568fb607a450f6a171800f9f45ccb8465a40af18735bf5f89c8ed33ad6e30"),
 ("InitialModule.rotation_sign_and_draw",0xb0e2c8,0xec,"b9e84527a2fc3b2a014c83364f9c5ea8ed722b5cd357b47b3ac368a48de6574f"),
 ("InitialModule.color_draw",0xb0e58c,0x64,"4a09cf2850553803932be10fcc08e84ff2de48f07c63e6162f7fd5defa5bde88"),
 ("InitialModule.randomizeRotationDirection_binding",0xb105c4,0x98,"e8c317ce61eb0c525f7b1c9dc9826ca200fcf4506c3cb2af48151923747447f6"),
 ("RotationModule.random_constants",0xb03110,0x90,"9f87ed1d9ada544c560a69e9bad22a52d94e23b227b077f9779655919666ca41"),
 ("RotationModule.mode3",0xb03284,0xb0,"2eeab8c40f75bdafd560c01d0446643c18cd45e4de6f227c0fabf8d98c6876fb"),
 ("RotationModule.threshold_from_InitialModule",0xb40ef4,0x2c,"1349a34d9a3bc097b5a73c40c7cabd48644ba107089ced9305e10aaeef9e6766"),
 ("ShapeModule.reset",0xcb3510,0x40,"ff0428442122bbd60e3efc1ff025bd7c8ca15d028a863bcf49a13298f9825cc7"),
 ("ShapeModule.dispatch",0xca3d50,0x28,"29342ef0c6778ce040b0c23233756f10035ac3669581a48b9c2c7ef302e3c960"),
 ("ShapeModule.type5_jump_entry",0x18777a,0x2,"e12ccd302b621265c9f83cd930050f75ff0b69297796665356d49aafb5a91c37"),
 ("ShapeModule.type5_no_mesh",0xca3e9c,0x10,"35ad298727fec283f4bf668248975db13a027bab8a1b6741fe752ffc1ad98cde"),
 ("ShapeModule.type5_box_draws",0xca4814,0x144,"c3473774088e888e30ec1330970392f0c9949465aae8091756c0296bfad284f2"),
 ("MinMaxCurve.SIMD_two_constants",0xaeaf78,0x4c,"16ed036c89ab6795f1cbd3ba70e97b660fd621d99ab11960dd2317fca2895a15"),
 ("RotationModule.random_magnitude_and_sign",0xb0325c,0xdc,"d210a6532d8e32640190780d713441f06e0c9751b001bbc8edf0d6ec6664109f"),
 ("unit_float_constant",0x156cd0,4,"690f8660b97f14b10e245a1212a961f8f7fbcfb652f961c52450cec5e62ccd7b")]
for name,address,n,digest in unity_regions:
    assert hashlib.sha256(unity_read(address,n)).hexdigest()==digest,name
assert unity_read(0x156cd0,4)==bytes.fromhex("01000034")
assert struct.unpack("<4I",unity_read(0x153890,16))==(0,367,734,1101)
assert unity_read(0x18777a,2)==bytes.fromhex("4900")
assert unity_read(0xe82c1,13)==b"/dev/urandom\0"
assert unity_read(0x14abfa,12)==b"/dev/random\0"
assert unity_read(0x122c7e,15)==b"autoRandomSeed\0"
assert struct.unpack("<4I",unity_read(0x1505d0,16))==(0,1,0x6c078966,0x714acb3f)
assert struct.unpack("<4I",unity_read(0x1510d0,16))==(0,0xc11cf5c3,0,0)
# Source-locked local capability predicates; the original backend indices
# are not guessed from Bevy adapter feature flags. This evidence does not
# authorize the Home soft pass until runtime mapping and camera are verified.
depth_gate_words={0x970f34:"7a95ee97",0x970f38:"08205139",0x970f3c:"c8030034",
    0xa062a8:"681f1139",0xa062c8:"a8000034",0xa062cc:"68735639",
    0xa062d4:"e8179f1a",0xa062d8:"0800080a",0xa062dc:"68231139",
    0xa723b0:"e8c0ff97",0xa723b8:"41010034",0xa723d0:"00013fd6",
    0xa723d4:"e88744b9",0xa723d8:"08010012",0xa723e0:"e8031f2a",0xa723e4:"88221139"}
for address,word in depth_gate_words.items():
    assert unity_read(address,4).hex()==word,hex(address)
depth_capability_evidence={"libunity_sha256":unity_sha,"instruction_words":{hex(k):v for k,v in depth_gate_words.items()},
    "gl_expression":"flag_447 && flag_584 && !flag_59c",
    "backend_b_expression":"query_present && (query_word & 1) != 0",
    "adapter_feature_mapping_verified":False,"quality_link_verified":False}
# Names and addresses resolved from R_AARCH64_RELATIVE table in audit 47412989044.
# Check the actual string bytes, and exact pointer relocations from this ELF.
source_depth_extensions={12:(0xcd900,"GL_ARB_depth_texture"),
    69:(0x114f7e,"GL_EXT_packed_depth_stencil"),100:(0x1198bc,"GL_GOOGLE_depth_texture"),
    131:(0xc8fc7,"GL_OES_depth_texture"),140:(0x11990a,"GL_OES_packed_depth_stencil"),
    155:(0x114fcd,"GL_WEBGL_depth_texture")}
relative={}
shoff=struct.unpack_from("<Q",unity,40)[0]
shentsize,shnum=struct.unpack_from("<HH",unity,58)
for j in range(shnum):
    _,typ,_,_,off,sz,_,_,_,entrysize=struct.unpack_from("<IIQQQQIIQQ",unity,shoff+j*shentsize)
    if typ!=4 or entrysize!=24:continue
    for target,info,addend in struct.iter_unpack("<QQq",unity[off:off+sz-sz%24]):
        if info==1027:relative[target]=addend
for index,(ptr,name) in source_depth_extensions.items():
    assert relative[0x1150730+8*index]==ptr
    assert unity_read(ptr+1,len(name)+1)==name.encode("ascii")+bytes([0])
depth_capability_evidence["gl_extensions"]={str(i):name for i,(_,name) in source_depth_extensions.items()}
save(D/"autumn_native_depth_capability.json",depth_capability_evidence)
del unity
# Native four-word generator, verified from ARM64 scalar and SIMD paths.
# Deliberately do not claim that a port-generated particle ID is an original
# Unity particle seed. Birth scheduling and other modules remain adapters.
(R/"src/native_leaf_rng.rs").write_text(r'''
#[derive(Clone,Copy,Debug,PartialEq,Eq)]
pub(super) struct Xorshift128([u32;4]);
impl Xorshift128 {
 pub(super) fn from_seed(seed:u32)->Self{
  let next=|v:u32|v.wrapping_mul(0x6c078965).wrapping_add(1);
  let y=next(seed);let z=next(y);let w=next(z);
  Self([seed,y,z,w])
 }
 pub(super) fn next_word(&mut self)->u32{
  let [x,y,z,w]=self.0;
  let t=x^(x<<11);
  let result=w^(w>>19)^t^(t>>8);
  self.0=[y,z,w,result];
  result
 }
 pub(super) fn next_unit(&mut self)->f32{
  (self.next_word()&0x007fffff) as f32 * f32::from_bits(0x34000001)
 }
}
/// ARM64 0x4c14c4. InitialModule and ShapeModule each own an
/// independent four-lane generator initialized from the same emitter seed.
#[derive(Clone,Copy,Debug)]
pub(super) struct SimdRng([Xorshift128;4]);
impl SimdRng{
 pub(super) fn from_seed(seed:u32)->Self{
  Self([0_u32,367,734,1101].map(|offset|Xorshift128::from_seed(seed.wrapping_add(offset))))
 }
 pub(super) fn next_words(&mut self)->[u32;4]{
  std::array::from_fn(|i|self.0[i].next_word())
 }
}
fn unit(word:u32)->f32{
 (word&0x007fffff) as f32 * f32::from_bits(0x34000001)
}
/// Read a deterministic stream at an arbitrary birth ordinal without
/// re-simulating every expired particle. This is a linear jump of the
/// exact Xorshift transition, not a new random/hash algorithm.
fn pack(s:Xorshift128)->u128{
 s.0.iter().enumerate().fold(0,|v,(i,w)|v|((*w as u128)<<(32*i)))
}
fn unpack(v:u128)->Xorshift128{
 Xorshift128(std::array::from_fn(|i|(v>>(32*i)) as u32))
}
fn step_bits(v:u128)->u128{
 let mut r=unpack(v);r.next_word();pack(r)
}
fn apply(matrix:&[u128;128],mut v:u128)->u128{
 let mut out=0;
 while v!=0{
  let i=v.trailing_zeros() as usize;out^=matrix[i];v&=v-1;
 }
 out
}
fn jump(r:&mut Xorshift128,mut steps:u64){
 if steps<=64{for _ in 0..steps{r.next_word();}return;}
 static POWERS:std::sync::OnceLock<Vec<[u128;128]>>=std::sync::OnceLock::new();
 let powers=POWERS.get_or_init(||{
  let mut v=Vec::with_capacity(64);
  v.push(std::array::from_fn(|i|step_bits(1_u128<<i)));
  for k in 1..64{
   let next=std::array::from_fn(|i|apply(&v[k-1],v[k-1][i]));
   v.push(next);
  }
  v
 });
 let mut state=pack(*r);let mut i=0;
 while steps!=0{
  if steps&1!=0{state=apply(&powers[i],state);}
  steps>>=1;i+=1;
 }
 *r=unpack(state);
}
#[derive(Clone,Copy,Debug)]
pub(super) struct BirthRandoms{
 pub seed:u32,pub lifetime:f32,pub size:f32,pub rotation:f32,
 pub shape:[f32;3],
}
/// Source single-size/single-rotation path: five InitialModule draws
/// (seed, life, size, rotation, color) and three ShapeModule box draws.
/// Native allocation aligns the start up to a multiple of four. For the
/// current single-birth schedule, lane zero of a new SIMD group is used.
/// Multi-birth groups and exact native emission timestamps are separate.
pub(super) fn birth_randoms(emitter_seed:u32,ordinal:u64)->BirthRandoms{
 let group=ordinal.saturating_sub(1);
 let mut initial=SimdRng::from_seed(emitter_seed).0[0];
 let mut shape=SimdRng::from_seed(emitter_seed).0[0];
 jump(&mut initial,group.saturating_mul(5));
 jump(&mut shape,group.saturating_mul(3));
 let seed=initial.next_word();
 let lifetime=initial.next_unit();let size=initial.next_unit();
 let rotation=initial.next_unit();let _color=initial.next_word();
 let shape=std::array::from_fn(|_|shape.next_unit()-0.5);
 BirthRandoms{seed,lifetime,size,rotation,shape}
}
/// Particle manager owns an independent 128-bit state. The original
/// constructor reads 16 OS-entropy bytes directly, not a single u32 seed.
fn entropy_state()->Option<Xorshift128>{
 use std::io::Read;
 let mut bytes=[0u8;16];
 std::fs::File::open("/dev/urandom").ok()?.read_exact(&mut bytes).ok()?;
 Some(Xorshift128(std::array::from_fn(|i|u32::from_le_bytes(bytes[i*4..i*4+4].try_into().unwrap()))))
}
/// Source restart branch: only autoRandomSeed consumes a manager word.
fn restart_seed(manager:&mut Xorshift128,configured:u32,automatic:bool)->u32{
 if automatic{manager.next_word()}else{configured}
}
/// The 150 source Simulate(restart=true) calls each enter the reset path.
/// Other manager consumers and instantiation callbacks remain outside
/// this standalone adapter.
pub(super) fn restart_scene_seeds()->[u32;4]{
 static MANAGER:std::sync::OnceLock<std::sync::Mutex<Xorshift128>>=std::sync::OnceLock::new();
 let mut manager=MANAGER.get_or_init(||{
  // Non-Unix host / failed entropy: deterministic fallback for the port.
  // Unity's rare platform-dependent entropy-failure hash is not ported.
  std::sync::Mutex::new(entropy_state().unwrap_or_else(||Xorshift128::from_seed(0)))
 }).lock().unwrap_or_else(|e|e.into_inner());
 std::array::from_fn(|_|{
  let mut seed=0;
  for _ in 0..150{seed=restart_seed(&mut manager,seed,true);}
  seed
 })
}
/// Recovered local-space constant-module step. Gravity updates velocity
/// first, ForceModule next, then position consumes the updated velocity.
/// The caller uses the wrapper's 60 Hz tick; Unity's internal subdivision
/// and birth-step fraction still require verification.
pub(super) fn integrate_leaf(mut position:[f32;3],force:[f32;3],gravity_modifier:f32,ticks:u32)->[f32;3]{
 let dt=f32::from_bits(0x3c888889);
 let gravity_y=(gravity_modifier*dt)*f32::from_bits(0xc11cf5c3);
 let mut velocity=[0f32;3];
 for _ in 0..ticks.min(300){
  velocity[1]+=gravity_y;
  for axis in 0..3{
   velocity[axis]+=dt*force[axis];
   position[axis]+=velocity[axis]*dt;
  }
 }
 position
}
/// 0xb0e2c8 and 0xb03284 use the same stateless sign draw.
pub(super) fn rotation_sign(seed:u32,threshold:f32)->f32{
 let mut r=Xorshift128::from_seed(seed.wrapping_add(0xff2bb1a4));
 if r.next_unit()>threshold{1.}else{-1.}
}
/// 0xb03284: independent stateless magnitude draw for mode 3.
pub(super) fn rotation_magnitude(seed:u32)->f32{
 Xorshift128::from_seed(seed.wrapping_add(0x6aed452e)).next_unit()
}
/// ForceModule: original fixed per-particle randomized constants, XYZ order.
/// This is not the randomize-every-frame branch.
pub(super) fn force_randoms(seed:u32)->[f32;3]{
 let mut r=Xorshift128::from_seed(seed.wrapping_add(0x12460f3b));
 [r.next_unit(),r.next_unit(),r.next_unit()]
}
#[cfg(test)]mod tests{
 use super::*;
 #[test]fn native_force_word_vectors(){
  for (seed,expected) in [
   (0,[0x1e89b410,0x207aaf5c,0x3db55c1f]),
   (1,[0x8554b331,0x93d84f40,0xad6064c6]),
   (0x12345678,[0x4904b69c,0xa6259bf6,0xb7ce4c2a]),
   (u32::MAX,[0xf3c2c50f,0x656bf787,0x05217a11]),
  ]{
   let mut r=Xorshift128::from_seed(seed.wrapping_add(0x12460f3b));
   assert_eq!([r.next_word(),r.next_word(),r.next_word()],expected);
   assert_eq!(force_randoms(seed),expected.map(|w|(w&0x007fffff) as f32*f32::from_bits(0x34000001)));
  }
 }
 #[test]fn original_simd_lanes_and_birth_draw_order(){
  let mut r=SimdRng::from_seed(0x12345678);
  assert_eq!(r.next_words(),[0x436d7552,0x5cc6e9fd,0x56d1ad91,0x5010b1af]);
  assert_eq!(r.next_words(),[0xcf7f7efb,0x43b2e42c,0x3f4f6c98,0x6b502cfb]);
  assert_eq!(r.next_words(),[0xd8c173b7,0x8fcb4274,0xcbe94044,0xb073be95]);
  let b=birth_randoms(0x12345678,1);
  assert_eq!(b.seed,0x436d7552);
  assert_eq!(b.lifetime,unit(0xcf7f7efb));
  assert_eq!(b.size,unit(0xd8c173b7));
  assert_eq!(b.rotation,unit(0xf86d26ba));
  assert_eq!(b.shape,[unit(0x436d7552)-0.5,unit(0xcf7f7efb)-0.5,unit(0xd8c173b7)-0.5]);
 }
 #[test]fn exact_jump_matches_sequential_rng(){
  for n in [0,1,63,64,65,1234,10000]{
   let mut a=Xorshift128::from_seed(12345);let mut b=a;
   jump(&mut a,n);for _ in 0..n{b.next_word();}
   assert_eq!(a,b);
  }
  let mut r=Xorshift128::from_seed(7);let mut s=r;
  jump(&mut r,1234567);jump(&mut r,8765433);jump(&mut s,10000000);
  assert_eq!(r,s);
 }
 #[test]fn original_rotation_streams(){
  assert_eq!(rotation_magnitude(0x12345678),unit(0xf3228555));
  let t=unit(0x9ce76125);
  assert_eq!(rotation_sign(0x12345678,0.),1.);
  assert_eq!(rotation_sign(0x12345678,t),-1.);
  assert_eq!(rotation_sign(0x12345678,1.),-1.);
 }
 #[test]fn automatic_reset_consumes_exactly_one_word(){
  let mut r=Xorshift128::from_seed(12345);let old=r;
  assert_eq!(restart_seed(&mut r,77,false),77);assert_eq!(r,old);
  let mut expected=old;
  assert_eq!(restart_seed(&mut r,77,true),expected.next_word());assert_eq!(r,expected);
  for _ in 0..150{assert_eq!(restart_seed(&mut r,0,true),expected.next_word());}
  assert_eq!(r,expected);
 }
 #[test]fn native_position_step_is_not_analytic(){
  let dt=f32::from_bits(0x3c888889);
  let p=integrate_leaf([0.;3],[60.,0.,0.],0.,1);
  assert_eq!(p,[dt*(dt*60.),0.,0.]);
  let q=integrate_leaf([0.;3],[60.,0.,0.],0.,2);
  assert!((q[0]-3.*60.*dt*dt).abs()<0.000001);
  assert!(q[0]>0.5*60.*(2.*dt)*(2.*dt));
  assert_eq!(integrate_leaf([1.,2.,3.],[60.,0.,0.],-2.,0),[1.,2.,3.]);
  assert!(integrate_leaf([0.;3],[0.;3],-2.,60)[1]>0.);
 }
 #[test]fn fixed_particle_force_stays_constant(){
  for seed in 0..1024{
   let f=force_randoms(seed);
   assert!(f.iter().all(|v|(0.0..=1.0).contains(v)));
   assert_eq!(f,force_randoms(seed));
  }
 }
}
''',encoding="utf-8")
# Source birth adapter uses native sequential draws rather than hashing
# an ordinal into each property. Verify the retained zero rotation flip
# field after startRotationZ, and preserve the original source ranges.
for leaf in leaves:
    raw=(R/"source_data/particles_preview28"/particle_report["prefabs"][leaf["name"]]["components"]["198"]["file"]).read_bytes()
    assert struct.unpack_from("<f",raw,840)[0]==0.0
    # Native serializer transfers looping/prewarm/playOnAwake/unscaled/auto.
    assert raw[44:49]==bytes([1,0,1,0,1]),(leaf["name"],raw[44:49].hex())
p=R/"src/live_arenas.rs";s=p.read_text(encoding="utf-8")
s=replace(s,""" let seed=(o.layer as u32).wrapping_mul(65537)
  .wrapping_add((o.index as u32).wrapping_mul(257))
  .wrapping_add((ordinal as u32).wrapping_mul(0x9e3779b9));
 let r=|offset:u32|random(seed.wrapping_add(offset));""",""" // Retain the port's deterministic emitter identity as an adapter seed,
 // not a claim about Unity's autoRandomSeed initialization.
 let emitter_seed=(o.layer as u32).wrapping_mul(65537)
  .wrapping_add((o.index as u32).wrapping_mul(257));
 let birth=unity_leaf_rng::birth_randoms(emitter_seed,ordinal);
 let seed=birth.seed;""")
s=replace(s,"let life=p.lifetime_curve.sample(birth_phase,r(0));","let life=p.lifetime_curve.sample(birth_phase,birth.lifetime);")
s=replace(s,"let angle=-m.start_rotation.sample(birth_phase,r(42))\n  -m.rotation_curve.integral(phase,r(54))*life;\n let size=m.start_size.sample(birth_phase,r(63));",
"""let direction=unity_leaf_rng::rotation_sign(seed,0.);
 let angle=-(m.start_rotation.sample(birth_phase,birth.rotation)
  +m.rotation_curve.integral(phase,unity_leaf_rng::rotation_magnitude(seed))*life)*direction;
 let size=m.start_size.sample(birth_phase,birth.size);""")
s=replace(s," let local=g.position(m,age,life,birth_phase,seed);",
""" // Original leaf modules: zero start speed, disabled velocity and noise,
 // constant randomized ForceModule acceleration, constant gravity modifier.
 // Keep the existing analytic position adapter until Unity's fixed-step
 // position integration and exact initial SIMD seeds are recovered.
 let forces=unity_leaf_rng::force_randoms(seed);
 let acceleration=Vec3::new(g.force[0].sample(phase,forces[0]),
  g.force[1].sample(phase,forces[1]),g.force[2].sample(phase,forces[2]));
 let origin=Vec3::from_array(g.shape_position)+Vec3::from_array(birth.shape)*Vec3::from_array(g.shape_scale);
 let local=Vec3::from_array(unity_leaf_rng::integrate_leaf(origin.to_array(),acceleration.to_array(),
  m.gravity.sample(birth_phase,0.),(age*60.).round() as u32));""")
s+='\n#[path="native_leaf_rng.rs"] mod unity_leaf_rng;\n'
p.write_text(s,encoding="utf-8")
native["leaf_generator"]["unity_rng"]={
 "sha256":unity_sha,
 "verified_regions":[{"name":name,"va":hex(a),"length":n,"sha256":d} for name,a,n,d in unity_regions],
 "seed_initialization":"four u32 words; next=previous*0x6c078965+1 modulo 2^32",
 "transition":"t=x^(x<<11); new=w^(w>>19)^t^(t>>8); shift x,y,z,w",
 "unit_float":"low 23 bits multiplied by float bits 0x34000001",
 "force_module":"seed+0x12460f3b; three draws XYZ; source min/max interpolation",
 "live":"all four autumn emitters use recovered InitialModule seed/life/size/rotation draws, ShapeModule type-5 three coordinates, per-particle ForceModule draws and RotationModule magnitude/sign",
 "simd_seed_offsets":[0,367,734,1101],
 "birth_draw_order":["seed","lifetime","size","rotation","color"],
 "shape_draw_order":["x","y","z"],
 "rotation_magnitude_seed_offset":"0x6aed452e","rotation_sign_seed_offset":"0xff2bb1a4",
 "not_verified":"Runtime emitter seed and one-emission/first-lane mapping are deterministic adapters; original autoRandomSeed, actual SIMD batch assignment, extra shape randomization and native particle integration are not yet verified."}
save(R/"analysis/autumn_dojo_native_evidence.json",native)

# Pass a scene-owned seed, never a new random value during rendering.
p=R/"src/live_arenas.rs";s=p.read_text(encoding="utf-8")
s=replace(s,"autumn_ticks:u64 }","autumn_ticks:u64, autumn_seeds:[u32;4] }")
s=replace(s,"scene.ready=false;scene.autumn_ticks=0;",
"""scene.ready=false;scene.autumn_ticks=0;
        scene.autumn_seeds=if key==Some("autumn"){unity_leaf_rng::restart_scene_seeds()}else{[0;4]};""")
s=replace(s,"autumn_leaf_particle(o,j,part.particle_count,scene.autumn_ticks,camera",
"""autumn_leaf_particle(o,j,part.particle_count,scene.autumn_ticks,leaf_seed(&scene.autumn_seeds,o.layer,o.index),camera""")
s=replace(s,"slot:usize,count:usize,ticks:u64)->Option<(Vec2,Vec2,f32,Color)>",
"slot:usize,count:usize,ticks:u64,seeds:&[u32;4])->Option<(Vec2,Vec2,f32,Color)>")
s=replace(s,"autumn_leaf_particle(o,slot,count,ticks,0.,0.,0.,",
"autumn_leaf_particle(o,slot,count,ticks,leaf_seed(seeds,layer,index),0.,0.,0.,")
s=replace(s,"autumn_leaf_sample(&db,layer,index,i,count,60)",
"autumn_leaf_sample(&db,layer,index,i,count,60,&[1,2,3,4])")
s=replace(s,"n:usize,ticks:u64,camera:f32,y_adjust:f32,z:f32,","n:usize,ticks:u64,emitter_seed:u32,camera:f32,y_adjust:f32,z:f32,")
s=replace(s,""" // Retain the port's deterministic emitter identity as an adapter seed,
 // not a claim about Unity's autoRandomSeed initialization.
 let emitter_seed=(o.layer as u32).wrapping_mul(65537)
  .wrapping_add((o.index as u32).wrapping_mul(257));
""","")
s=replace(s,"pub struct AutumnLeafClock{pub home_ticks:u64,home_active:bool}",
"pub struct AutumnLeafClock{pub home_ticks:u64,pub home_seeds:[u32;4],home_active:bool}")
s=replace(s,"if !clock.home_active{clock.home_ticks=0;}",
"if !clock.home_active{clock.home_ticks=0;clock.home_seeds=unity_leaf_rng::restart_scene_seeds();}")
s=replace(s,"autumn_leaf_particle(o,i,15,298,0.,0.,0.,","autumn_leaf_particle(o,i,15,298,123,0.,0.,0.,")
assert [(x["layer"],x["index"]) for x in leaves]==[(0,1),(0,2),(1,1),(1,2)]
s+=r'''
fn leaf_seed(seeds:&[u32;4],layer:usize,index:usize)->u32{
 match (layer,index){(0,1)=>seeds[0],(0,2)=>seeds[1],(1,1)=>seeds[2],(1,2)=>seeds[3],_=>0}
}
'''
p.write_text(s,encoding="utf-8")
patch("src/original_dojo.rs","f.slot,f.count,clock.home_ticks);","f.slot,f.count,clock.home_ticks,&clock.home_seeds);")
native["leaf_generator"]["unity_rng"].update({
 "auto_seed":"autoRandomSeed serialized true for four prefabs; manager reads 16 bytes from /dev/urandom and consumes one Xorshift word per restart; 150 restart calls modeled per emitter.",
 "batch_allocation":"native normal append rounds first index up to multiple of four; one-group, first-lane path for single emission",
 "integration":"gravity velocity addition; constant ForceModule velocity addition; updated velocity times dt added to position",
 "not_verified":"Native manager also serves other emitters; complete startup consumption, entropy failure hash, actual Unity internal simulation subdivision, exact birth-step offset and local render projection not verified. Rust uses the wrapper 60 Hz tick and the recovered engine default gravity (-9.81), not a claim of captured runtime Physics.gravity.",
})
save(R/"analysis/autumn_dojo_native_evidence.json",native)

# The serialized TimeManager class is 5. Native transfer order is
# Fixed Timestep, Maximum Allowed Timestep, m_TimeScale, Maximum Particle Timestep.
# Only use a single unambiguous exact 16-byte instance; no arbitrary offset scan.
import sys
sys.path.insert(0,str(R/"tools"))
from serial import objects as unity_objects
time_candidates=[]
time_errors=[]
with zipfile.ZipFile(apk) as z:
    for name in z.namelist():
        if name.rsplit("/",1)[-1] not in ("globalgamemanagers","globalgamemanagers.assets"):continue
        raw=z.read(name)
        try:
            for path_id,klass,body in unity_objects(raw):
                if klass!=5 or len(body)!=16:continue
                fixed,maximum,scale,particle=struct.unpack("<4f",body)
                if all(math.isfinite(x) for x in (fixed,maximum,scale,particle)) and 0.0001<=fixed<=0.1 and maximum>=fixed and scale>=0 and particle>0:
                    time_candidates.append({"entry":name,"path_id":path_id,"sha256":hashlib.sha256(body).hexdigest(),
                     "fixed":fixed,"maximum":maximum,"time_scale":scale,"particle_maximum":particle})
        except (AssertionError,ValueError,EOFError,struct.error,IndexError) as e:
            time_errors.append({"entry":name,"error":str(e)})
source_time=time_candidates[0] if len(time_candidates)==1 else None
# The engine's verified no-TimeManager fallback is exactly 0x3ca3d70a.
# This is a fallback, not a claim that the original APK uses this value.
step=source_time["fixed"] if source_time else struct.unpack("<f",struct.pack("<I",0x3ca3d70a))[0]
step_bits=struct.unpack("<I",struct.pack("<f",step))[0]
p=R/"src/native_leaf_rng.rs";s=p.read_text(encoding="utf-8")
s+="\npub(super) const PARTICLE_STEP:f32=f32::from_bits("+hex(step_bits)+");\n"
s=replace(s," let dt=f32::from_bits(0x3c888889);\n let gravity_y=",
""" integrate_leaf_with_step(position,force,gravity_modifier,ticks,f32::from_bits(0x3c888889))
}
pub(super) fn integrate_leaf_with_step(mut position:[f32;3],force:[f32;3],gravity_modifier:f32,ticks:u32,dt:f32)->[f32;3]{
 let gravity_y=""")
s=replace(s,"for _ in 0..ticks.min(300){","for _ in 0..ticks.min((5./dt).ceil() as u32+1){")
s+=r'''
/// For the four constant-rate autumn prefabs: no bursts, no distance
/// emission, no prewarm, looping duration 2 s. The wrapper supplies 1/60 s
/// (and a final restart with 2/60 s), but the native engine retains pending
/// time until a full TimeManager step is available. Preserve f32 accumulation.
#[derive(Clone,Copy,Debug,PartialEq)]
pub(super) struct LeafBirth{pub ordinal:u64,pub steps:u32,pub phase:f32}
#[derive(Clone,Debug)]
struct EmissionClock{
 wrapper_tick:u64,pending:f32,phase:f32,fraction:f32,ordinal:u64,
 slots:[Option<LeafBirth>;15],
}
impl Default for EmissionClock{
 fn default()->Self{Self{wrapper_tick:0,pending:0.,phase:0.,fraction:0.,ordinal:0,slots:[None;15]}}
}
impl EmissionClock{
 fn simulate(&mut self,delta:f32,step:f32){
  self.pending+=delta;
  while self.pending>=step{
   let start=self.phase;
   self.phase+=step;
   while self.phase>=2.{self.phase-=2.;}
   // ARM64 0xaeb418: accumulate fractional rate, including the loop split.
   let amount=if self.phase<start{
    self.phase*3.+(2.-start)*3.
   }else{(self.phase-start)*3.};
   // Existing particles are updated before new births.
   for slot in &mut self.slots{
    if let Some(b)=slot.as_mut(){
     b.steps+=1;
     if b.steps as f32*step>=5.{*slot=None;}
    }
   }
   self.fraction+=amount;
   let emitted=self.fraction as u32;
   self.fraction-=emitted as f32;
   for _ in 0..emitted{
    self.ordinal+=1;
    let slot=((self.ordinal-1)%15) as usize;
    self.slots[slot]=Some(LeafBirth{ordinal:self.ordinal,steps:0,phase:self.phase/2.});
   }
   self.pending-=step;
  }
 }
 fn seek(&mut self,tick:u64,step:f32){
  if tick<self.wrapper_tick{*self=Self::default();}
  if tick==0{return;}
  let dt=f32::from_bits(0x3c888889);
  if self.wrapper_tick==0{self.simulate(dt+dt,step);}
  while self.wrapper_tick<tick{
   self.simulate(dt,step);
   self.wrapper_tick+=1;
  }
 }
}
/// All four emitters have identical rate, duration and lifetime. Cache their
/// common timing separately from the independently seeded particle properties.
/// The 15-slot render adapter is retained, not Unity's internal allocator.
pub(super) fn leaf_birth(slot:usize,tick:u64)->Option<LeafBirth>{
 use std::cell::RefCell;
 thread_local!{static CLOCK:RefCell<EmissionClock>=RefCell::new(EmissionClock::default());}
 if slot>=15||tick==0{return None;}
 CLOCK.with(|c|{let mut c=c.borrow_mut();c.seek(tick,PARTICLE_STEP);c.slots[slot]})
}
#[cfg(test)]mod native_emission_tests{
 use super::*;
 #[test]fn fixed_pending_time_and_birth_order(){
  let mut c=EmissionClock::default();
  let step=0.02_f32;
  c.simulate(1./60.,step);assert_eq!(c.phase,0.);
  c.simulate(1./60.,step);assert_eq!(c.phase,step);
  while c.ordinal==0{c.simulate(1./60.,step);}
  let b=c.slots[0].unwrap();assert_eq!(b.steps,0);
  c.simulate(step,step);assert_eq!(c.slots[0].unwrap().steps,1);
 }
 #[test]fn loop_wrap_keeps_fraction_and_rate(){
  let mut c=EmissionClock::default();
  c.simulate(0.5,0.02);
  assert_eq!(c.ordinal,1);
  assert!((c.fraction-0.5).abs()<0.1);
  for _ in 0..600{c.simulate(1./60.,0.02);}
  assert!((29..=32).contains(&c.ordinal));
  assert!(c.slots.iter().flatten().all(|b|b.steps as f32*0.02<5.));
 }
 #[test]fn same_tick_and_scene_reset(){
  let mut c=EmissionClock::default();c.seek(360,PARTICLE_STEP);
  let snapshot=c.slots;c.seek(360,PARTICLE_STEP);assert_eq!(snapshot,c.slots);
  c.seek(1,PARTICLE_STEP);assert_eq!(c.ordinal,0);
  c.seek(360,PARTICLE_STEP);assert_eq!(snapshot,c.slots);
 }
}
'''
p.write_text(s,encoding="utf-8")
p=R/"src/live_arenas.rs";s=p.read_text(encoding="utf-8")
start=s.index("fn autumn_leaf_birth(slot:")
end=s.index("fn autumn_leaf_name",start)
s=s[:start]+"""fn autumn_leaf_birth(slot:usize,count:usize,ticks:u64)->Option<(u64,f32)>{
 if count!=15{return None;}
 let b=unity_leaf_rng::leaf_birth(slot,ticks)?;
 Some((b.ordinal,b.steps as f32*unity_leaf_rng::PARTICLE_STEP))
}
"""+s[end:]
s=replace(s," let Some((ordinal,age))=autumn_leaf_birth(i,n,ticks)else{return false;};",
""" if n!=15{return false;}
 let Some(timing)=unity_leaf_rng::leaf_birth(i,ticks)else{return false;};
 let ordinal=timing.ordinal;
 let age=timing.steps as f32*unity_leaf_rng::PARTICLE_STEP;""")
s=replace(s,"let birth_phase=((ordinal%6) as f32)/6.; // 3/s, source duration 2 s","let birth_phase=timing.phase;")
s=replace(s,"unity_leaf_rng::integrate_leaf(origin.to_array(),acceleration.to_array(),\n  m.gravity.sample(birth_phase,0.),(age*60.).round() as u32)",
"""unity_leaf_rng::integrate_leaf_with_step(origin.to_array(),acceleration.to_array(),
  m.gravity.sample(birth_phase,0.),timing.steps,unity_leaf_rng::PARTICLE_STEP)""")
s=replace(s,"""  assert_eq!(alive(0),0);assert_eq!(alive(17),0);assert_eq!(alive(18),1);
  assert_eq!(alive(58),3);assert_eq!(alive(298),15);
  assert_eq!(autumn_leaf_birth(0,15,317).unwrap().0,1);
  assert_eq!(autumn_leaf_birth(0,15,318),Some((16,0.)));
  for t in 298..1000{assert_eq!(alive(t),15);}""",
"""  assert_eq!(alive(0),0);assert_eq!(alive(1),0);
  assert!((2..=3).contains(&alive(60)));
  for t in 360..1000{assert!((14..=15).contains(&alive(t)));}
  assert_eq!(alive(0),0);""")
s=replace(s,"assert!(autumn_leaf_particle(o,i,15,298,123,0.,0.,0.,&mut sprite,&mut transform));",
"""if !autumn_leaf_particle(o,i,15,360,123,0.,0.,0.,&mut sprite,&mut transform){continue;}""")
p.write_text(s,encoding="utf-8")
native["leaf_generator"]["unity_rng"].update({
 "time_manager":{"source":source_time,"candidates":time_candidates,"errors":time_errors,
    "selected_step":step,"step_bits":hex(step_bits),
    "status":"serialized TimeManager" if source_time else "verified Unity fallback; source project setting unresolved"},
 "fixed_substeps":"manual Simulate adds f32 pending seconds; while pending >= fixed step, update existing particles then emit and subtract step; initial final restart contributes 2/60 seconds",
 "emission":"source rate 3, duration 2, fractional accumulator and loop split; newborn age 0 on regular constant-force path",
 "not_verified":"Original runtime TimeManager overrides, remaining particle modules and native render projection; 15-slot allocator, same-substep birth phase and age/death comparison are standalone adapters. No claim of full Unity equivalence."
})
save(R/"analysis/autumn_dojo_native_evidence.json",native)

# Native lifetime uses normalized percent, a reciprocal estimate refined
# twice, and a strict >100 death mask. Capture exact ARM64 rounding on
# Android; portable host division is a reference for tests.
p=R/"src/native_leaf_rng.rs";s=p.read_text(encoding="utf-8")
s=replace(s,"pub(super) struct LeafBirth{pub ordinal:u64,pub steps:u32,pub phase:f32}",
"pub(super) struct LeafBirth{pub ordinal:u64,pub steps:u32,pub phase:f32,pub percent:f32}")
s=replace(s,"slots:[Option<LeafBirth>;15],","slots:Vec<LeafBirth>,")
s=replace(s,"slots:[None;15]","slots:Vec::with_capacity(16)")
s=replace(s,"""   for slot in &mut self.slots{
    if let Some(b)=slot.as_mut(){
     b.steps+=1;
     if b.steps as f32*step>=5.{*slot=None;}
    }
   }""","""   for b in &mut self.slots{
    b.steps+=1;
    b.percent=advance_percent(b.percent,step,5.);
   }
   remove_expired(&mut self.slots);""")
s=replace(s,"""    let slot=((self.ordinal-1)%15) as usize;
    self.slots[slot]=Some(LeafBirth{ordinal:self.ordinal,steps:0,phase:self.phase/2.});""",
"""    self.slots.push(LeafBirth{ordinal:self.ordinal,steps:0,phase:self.phase/2.,percent:0.});""")
s=replace(s,"if slot>=15||tick==0{return None;}","if slot>=16||tick==0{return None;}")
s=replace(s,"c.seek(tick,PARTICLE_STEP);c.slots[slot]","c.seek(tick,PARTICLE_STEP);c.slots.get(slot).copied()")
s=replace(s,"let b=c.slots[0].unwrap();","let b=c.slots[0];")
s=replace(s,"c.slots[0].unwrap().steps","c.slots[0].steps")
s=replace(s,"c.slots.iter().flatten().all(|b|b.steps as f32*0.02<5.)","c.slots.iter().all(|b|b.percent<=100.)")
s=replace(s,"let snapshot=c.slots;c.seek(360,PARTICLE_STEP);","let snapshot=c.slots.clone();c.seek(360,PARTICLE_STEP);")
s=replace(s,"The 15-slot render adapter is retained, not Unity's internal allocator.","The native live array uses swap removal. Sixteen render slots per emitter cover the steady population and the boundary birth before the previous leaf expires; the source maxParticles remains 1000.")
s+=r'''
fn reciprocal_lifetime(life:f32)->f32{
 let life=life.max(f32::from_bits(0x3727c5ac));
 #[cfg(target_arch="aarch64")]
 {
  // Native InitialModule uses FRECPE followed by two FRECPS refinements.
  use core::arch::aarch64::*;
  unsafe{
   let x=vdupq_n_f32(life);
   let r=vrecpeq_f32(x);
   let r=vmulq_f32(r,vrecpsq_f32(x,r));
   let r=vmulq_f32(r,vrecpsq_f32(x,r));
   vgetq_lane_f32::<0>(r)
  }
 }
 #[cfg(not(target_arch="aarch64"))]
 {1./life}
}
fn advance_percent(previous:f32,dt:f32,life:f32)->f32{
 if previous>100.{return previous;}
 let limit=if dt.to_bits()==1{f32::from_bits(0x42c7ffff)}else{f32::from_bits(0x42c80001)};
 (previous+(dt*100.)*reciprocal_lifetime(life)).min(limit)
}
fn remove_expired(slots:&mut Vec<LeafBirth>){
 // Native groups are checked four at a time, highest lane first.
 // A deletion moves the last particle into the hole, then the group
 // is checked again. No change to a surviving particle's own seed.
 let mut first=0;
 while first<slots.len(){
  let end=(first+4).min(slots.len());
  let mut removed=false;
  for i in (first..end).rev(){
   if slots[i].percent>100.{slots.swap_remove(i);removed=true;}
  }
  if !removed{first+=4;}
 }
}
pub(super) fn integrate_rotation(mut angle:f32,angular_velocity:f32,ticks:u32,dt:f32)->f32{
 for _ in 0..ticks{angle+=angular_velocity*dt;}
 angle
}
#[cfg(test)]mod native_lifetime_tests{
 use super::*;
 #[test]fn equality_is_alive_and_one_ulp_above_is_dead(){
  assert_eq!(advance_percent(100.,0.,5.),100.);
  let dead=advance_percent(100.,0.02,5.);
  assert_eq!(dead.to_bits(),0x42c80001);
  let b=|ordinal,percent|LeafBirth{ordinal,steps:0,phase:0.,percent};
  let mut slots=vec![b(1,100.),b(2,dead),b(3,20.),b(4,30.)];
  remove_expired(&mut slots);
  assert_eq!(slots.iter().map(|b|b.ordinal).collect::<Vec<_>>(),vec![1,4,3]);
  assert_eq!(slots[0].percent,100.);
 }
 #[test]fn simultaneous_death_preserves_survivor_identity(){
  let mut slots=(0..12).map(|i|LeafBirth{ordinal:i,steps:17,phase:0.25,percent:if i%3==0{101.}else{90.}}).collect::<Vec<_>>();
  remove_expired(&mut slots);
  assert_eq!(slots.len(),8);
  assert!(slots.iter().all(|p|p.ordinal%3!=0&&p.steps==17));
 }
 #[test]fn rotation_is_discrete(){
  let dt=0.02_f32;
  let mut angle=0.35_f32;
  for _ in 0..250{angle+=0.71*dt;}
  assert_eq!(integrate_rotation(0.35,0.71,250,dt),angle);
 }
}
'''
p.write_text(s,encoding="utf-8")
# 15 is a steady-state estimate, not the native particle limit. Include
# the single boundary birth and keep draw slots separate from simulation.
p=R/"src/live_arenas.rs";s=p.read_text(encoding="utf-8")
s=replace(s,"fn particle_count(&self)->usize { self.controller.as_ref().map_or_else(",
"fn particle_count(&self)->usize { if autumn_leaf_name(&self.name)&&self.controller.is_some(){return 16;} self.controller.as_ref().map_or_else(")
# This only changes count for the exact four source autumn leaf names.
s=replace(s,"if count!=15{return None;}","if count!=16{return None;}")
s=replace(s,"if n!=15{return false;}","if n!=16{return false;}")
s=replace(s,"assert_eq!(count,15);","assert_eq!(count,16);")
s=replace(s,"(0..15).filter(|&i|autumn_leaf_birth(i,15,t).is_some())","(0..16).filter(|&i|autumn_leaf_birth(i,16,t).is_some())")
s=replace(s,"(14..=15).contains(&alive(t))","(14..=16).contains(&alive(t))")
s=replace(s,"for i in 0..15{\n    let mut sprite=Sprite::default();let mut transform=Transform::default();\n    if !autumn_leaf_particle(o,i,15,360,123,0.,0.,0.,",
"for i in 0..16{\n    let mut sprite=Sprite::default();let mut transform=Transform::default();\n    if !autumn_leaf_particle(o,i,16,360,123,0.,0.,0.,")
# Remove the redundant elapsed-seconds death test; this could discard
# a native particle still alive at exactly 100 percent.
s=replace(s,""" let life=p.lifetime_curve.sample(birth_phase,birth.lifetime);
 if age>=life{return false;}
 let phase=age/life;""",
""" let life=p.lifetime_curve.sample(birth_phase,birth.lifetime);
 let phase=(timing.percent*0.01).clamp(0.,1.);""")
s=replace(s,"""let angle=-(m.start_rotation.sample(birth_phase,birth.rotation)
  +m.rotation_curve.integral(phase,unity_leaf_rng::rotation_magnitude(seed))*life)*direction;""",
"""let initial_rotation=m.start_rotation.sample(birth_phase,birth.rotation);
 let angular_velocity=m.rotation_curve.sample(phase,unity_leaf_rng::rotation_magnitude(seed));
 let angle=-unity_leaf_rng::integrate_rotation(initial_rotation,angular_velocity,timing.steps,unity_leaf_rng::PARTICLE_STEP)*direction;""")
p.write_text(s,encoding="utf-8")
patch("src/original_dojo.rs","assert_eq!(d.leaves.iter().map(|l|l.count).sum::<usize>(),60);",
"assert_eq!(d.leaves.iter().map(|l|l.count).sum::<usize>(),64);")
native["leaf_generator"]["unity_rng"].update({
 "lifetime":"normalized age 0..100; native two-refinement reciprocal on ARM64; increment (dt*100)*inverseLifetime; clamp 0x42c80001; remove strictly >100",
 "removal":"check four lanes high to low, replace removed element with last element, recheck group; source renderer slots have separate identity",
 "rotation_integration":"Z angle accumulated with angular velocity times each internal step",
 "renderer_evidence":"serialized mode, sort, min/max size and alignment/pivot transfer regions verified against libunity; no unsupported change to coordinate reflection or renderer size clamps",
 "not_verified":"Native renderer billboard matrix, parent-space reflection and screen-size clamp remain open. Original source TimeManager value and complete APK/device rendering comparison still require build verification."
})
save(R/"analysis/autumn_dojo_native_evidence.json",native)

# Decode original Unity 2022.3.62f2 ParticleSystemRenderer components.
# All offsets below follow the base Renderer transfer at 0x479a9c and the
# ParticleSystemRenderer transfer at 0xb2a854. Read actual PPtr externals;
# do not infer a quad geometry from its built-in path ID.
def external_refs(blob):
    import io
    f=io.BytesIO(blob)
    def read(fmt):
        return struct.unpack("<"+fmt,f.read(struct.calcsize("<"+fmt)))[0]
    def string():
        out=bytearray()
        while True:
            x=f.read(1)
            if not x:raise EOFError("serialized string")
            if x==b"\0":return out.decode("utf-8")
            out.extend(x)
    assert struct.unpack_from(">I",blob,8)[0]==22
    f.seek(48)
    version=string()
    read("i")
    tree=read("?")
    for _ in range(read("i")):
        klass=read("i");read("?");read("h")
        f.read((16 if klass==114 else 0)+16)
        if tree:
            nodes=read("i");strings=read("i");f.read(nodes*32+strings)
            f.read(4*read("i"))
    for _ in range(read("i")):
        f.seek((f.tell()+3)//4*4);f.read(24)
    f.read(12*read("i"))
    refs=[]
    for _ in range(read("i")):
        asset=string();guid=f.read(16).hex();kind=read("i");path=string()
        refs.append({"asset":asset,"guid":guid,"type":kind,"path":path})
    return version,refs

def read_renderer(raw):
    assert len(raw)==312
    def u(o):return struct.unpack_from("<I",raw,o)[0]
    def h(o):return struct.unpack_from("<H",raw,o)[0]
    def fl(o,n=1):
        a=struct.unpack_from("<"+"f"*n,raw,o)
        return a[0] if n==1 else list(a)
    def ref(o):
        f,p=struct.unpack_from("<iq",raw,o)
        return {"file_id":f,"path_id":p}
    assert u(68)==2
    assert u(220)==5 and u(236)==4
    return {
     "game_object":ref(0),
     "enabled":bool(raw[12]),"cast_shadows":raw[13],"receive_shadows":bool(raw[14]),
     "dynamic_occludee":bool(raw[15]),"static_shadow_caster":bool(raw[16]),
     "motion_vectors":raw[17],"light_probe_usage":raw[18],"reflection_probe_usage":raw[19],
     "ray_tracing_mode":raw[20],"ray_trace_procedural":bool(raw[21]),
     "rendering_layer_mask":u(24),"renderer_priority":struct.unpack_from("<i",raw,28)[0],
     "lightmap_index":h(32),"lightmap_index_dynamic":h(34),
     "lightmap_tiling_offset":fl(36,4),"lightmap_tiling_offset_dynamic":fl(52,4),
     "materials":[ref(72),ref(84)],
     "static_batch_info":[h(96),h(98)],"static_batch_root":ref(100),
     "probe_anchor":ref(112),"light_probe_volume_override":ref(124),
     "sorting_layer_id":u(136),"sorting_layer":struct.unpack_from("<h",raw,140)[0],
     "sorting_order":struct.unpack_from("<h",raw,142)[0],
     "render_mode":h(144),"mesh_distribution":raw[146],"sort_mode":raw[147],
     "min_particle_size":fl(148),"max_particle_size":fl(152),
     "camera_velocity_scale":fl(156),"velocity_scale":fl(160),"length_scale":fl(164),
     "sorting_fudge":fl(168),"normal_direction":fl(172),"shadow_bias":fl(176),
     "render_alignment":u(180),"pivot":fl(184,3),"flip":fl(196,3),
     "enable_gpu_instancing":bool(raw[208]),"apply_active_color_space":bool(raw[209]),
     "allow_roll":bool(raw[210]),"freeform_stretching":bool(raw[211]),
     "rotate_with_stretch_direction":bool(raw[212]),
     "use_custom_vertex_streams":bool(raw[216]),"vertex_streams":list(raw[224:229]),
     "use_custom_trail_vertex_streams":bool(raw[232]),"trail_vertex_streams":list(raw[240:244]),
     "meshes":[ref(o) for o in (244,256,268,280)],
     "mesh_weighting":fl(292,4),"mask_interaction":u(308),
    }

renderer_rows={}
mesh_candidates=[]
mesh_errors=[]
# Source raw renderer components and prefab externals were retained in
# Preview 28. Cross-check the original APK when it is available in CI.
with zipfile.ZipFile(apk) as z:
    names=set(z.namelist())
    for leaf in leaves:
        name=leaf["name"];record=particle_report["prefabs"][name]
        folder=R/"source_data/particles_preview28"
        raw=(folder/record["components"]["199"]["file"]).read_bytes()
        assert hashlib.sha256(raw).hexdigest()==record["components"]["199"]["sha256"]
        serialized=(folder/record["serialized_file"]).read_bytes()
        ver,refs=external_refs(serialized)
        assert ver=="2022.3.62f2" and len(refs)==2
        assert refs[0]["path"]==record["material_source"].rsplit("/",1)[-1]
        assert refs[1]["path"]=="Library/unity default resources"
        assert refs[1]["guid"]=="00000000000000000e00000000000000"
        assert next(d for pid,cl,d in unity_objects(serialized) if pid==4 and cl==199)==raw
        cfg=read_renderer(raw)
        assert cfg["render_mode"]==4 and cfg["render_alignment"]==2
        assert cfg["sort_mode"]==0 and cfg["mesh_distribution"]==0
        assert cfg["meshes"]==[{"file_id":2,"path_id":10210}]+[{"file_id":0,"path_id":0}]*3
        assert cfg["pivot"]==cfg["flip"]==[0.,0.,0.]
        assert cfg["min_particle_size"]==0. and cfg["max_particle_size"]==0.5
        assert cfg["materials"][0]=={"file_id":1,"path_id":1}
        assert cfg["materials"][1]==({"file_id":1,"path_id":1} if name=="leafs_orange_small" else {"file_id":0,"path_id":0})
        cfg["prefab_sha256"]=hashlib.sha256(serialized).hexdigest()
        cfg["renderer_sha256"]=hashlib.sha256(raw).hexdigest()
        cfg["externals"]=refs
        cfg["material_source"]=record["material_source"]
        cfg["shader"]=record["shader"]
        cfg["texture"]=record["texture"]
        cfg["apk_exact_prefab"]=record["source"] in names and hashlib.sha256(z.read(record["source"])).hexdigest()==record["source_sha256"]
        renderer_rows[name]=cfg
    # The built-in mesh is not in the prefab. Resolve only the declared
    # built-in resource files, then identify the exact class and path ID.
    for entry in sorted(names):
        if entry.rsplit("/",1)[-1].lower() not in ("unity default resources","unity_builtin_extra"):continue
        try:
            raw=z.read(entry)
            for pid,cl,body in unity_objects(raw):
                if pid!=10210 or cl!=43:continue
                size=struct.unpack_from("<I",body)[0]
                if not 0<size<=len(body)-4:continue
                mesh_name=body[4:4+size].decode("utf-8")
                mesh_candidates.append({"entry":entry,"resource_sha256":hashlib.sha256(raw).hexdigest(),
                    "path_id":pid,"class_id":cl,"name":mesh_name,"sha256":hashlib.sha256(body).hexdigest(),"size":len(body)})
                # Retain exact original mesh object bytes for later vertex
                # decoding. Do not substitute invented mesh topology.
                (R/"analysis"/("leaf_mesh_10210_"+hashlib.sha256(body).hexdigest()[:16]+".bin")).write_bytes(body)
        except (AssertionError,EOFError,ValueError,struct.error,UnicodeError,IndexError) as e:
            mesh_errors.append({"entry":entry,"error":str(e)})
mesh_status="resolved" if len(mesh_candidates)==1 else "unresolved_or_ambiguous"
save(D/"autumn_leaf_renderer.json",renderer_rows)
save(R/"analysis/autumn_leaf_renderer_report.json",{
 "renderer_parameters":renderer_rows,
 "native_regions":[{"name":name,"va":hex(a),"length":n,"sha256":d} for name,a,n,d in unity_regions if name.startswith("ParticleSystemRenderer.")],
 "mesh_reference":{"file_id":2,"path_id":10210,"external":"Library/unity default resources","status":mesh_status,"candidates":mesh_candidates,"errors":mesh_errors},
 "renderer_validation":"native OnValidate clamps min >=0, max >=min, normalDirection and flip channels to [0,1]; no source mesh-mode screen-size clamp formula claimed",
 "runtime_limitation":"Rust still displays the mesh through its existing 2D adapter. Original vertex/index geometry, parent matrices, material passes and native draw bounds are not yet bound."
})
# Load and validate the renderer profile at runtime rather than ignoring
# the recovered fields. For now leave its existing image/sprite projection
# unchanged; no invented billboard clamp, transform or second material pass.
p=R/"src/live_arenas.rs";s=p.read_text(encoding="utf-8")
s+=r'''
#[derive(Debug,Deserialize)]
struct AutumnRendererProfile{
 render_mode:u16,render_alignment:u32,sort_mode:u8,mesh_distribution:u8,
 pivot:[f32;3],flip:[f32;3],min_particle_size:f32,max_particle_size:f32,
 normal_direction:f32,sorting_fudge:f32,enable_gpu_instancing:bool,
 apply_active_color_space:bool,allow_roll:bool,freeform_stretching:bool,
 rotate_with_stretch_direction:bool,materials:Vec<AutumnRendererRef>,meshes:Vec<AutumnRendererRef>,
}
#[derive(Debug,Deserialize)]
struct AutumnRendererRef{file_id:i32,path_id:i64}
fn autumn_renderer(name:&str)->Option<&'static AutumnRendererProfile>{
 static D:std::sync::OnceLock<BTreeMap<String,AutumnRendererProfile>>=std::sync::OnceLock::new();
 D.get_or_init(||serde_json::from_str(include_str!("../assets/data/autumn_leaf_renderer.json")).expect("original autumn particle renderer")).get(name)
}
impl AutumnRendererProfile{
 fn supports_current_projection(&self)->bool{
  self.render_mode==4&&self.render_alignment==2&&self.sort_mode==0&&self.mesh_distribution==0&&
  self.pivot==[0.;3]&&self.flip==[0.;3]&&self.meshes.first().is_some_and(|r|r.file_id==2&&r.path_id==10210)
 }
}
#[cfg(test)]mod source_leaf_renderer_tests{
 use super::*;
 #[test]fn exact_source_mesh_and_material_bindings(){
  for name in ["leafs_red","leafs_orange","leafs_red_small","leafs_orange_small"]{
   let p=autumn_renderer(name).unwrap();
   assert!(p.supports_current_projection());
   assert_eq!([p.min_particle_size,p.max_particle_size,p.normal_direction,p.sorting_fudge],[0.,0.5,1.,0.]);
   assert!(!p.enable_gpu_instancing&&!p.apply_active_color_space&&p.allow_roll&&!p.freeform_stretching&&p.rotate_with_stretch_direction);
   assert_eq!((p.materials[0].file_id,p.materials[0].path_id),(1,1));
   assert_eq!((p.materials[1].file_id,p.materials[1].path_id),if name=="leafs_orange_small"{(1,1)}else{(0,0)});
  }
 }
}
'''
s=replace(s," let Some(p)=o.controller.as_ref()else{return false;};\n let (Some(m),Some(g))=", """ let Some(renderer)=autumn_renderer(&o.name)else{return false;};
 if !renderer.supports_current_projection(){return false;}
 let Some(p)=o.controller.as_ref()else{return false;};
 let (Some(m),Some(g))=""")
p.write_text(s,encoding="utf-8")
native["leaf_generator"]["renderer"]={
 "parameters":"all four original class 199 components decoded; distinct material PPtrs preserved",
 "report":"analysis/autumn_leaf_renderer_report.json",
 "mesh_mode":4,"alignment":2,"mesh":{"file_id":2,"path_id":10210,"external":"Library/unity default resources","status":mesh_status},
 "limitation":"source parameters loaded and validated, not full native mesh rendering; original vertex decoding and projection still pending"}
save(R/"analysis/autumn_dojo_native_evidence.json",native)
print("Autumn original ParticleSystemRenderer: four source configurations decoded; mesh 10210:",mesh_status)

# Mesh 10210 is an asset, not a shape constant in libunity. Decode its
# actual object from the original Unity default-resources serialized file.
# UnityPy is a build-time decoder only: no Unity runtime in the Rust APK.
# In case of an unresolved or unsupported resource, preserve the explicit
# previous projection and report the limitation, never invent vertices.
def planar_quad_projection(vertices,uvs,triangles,colors):
    if len(vertices)!=4 or len(uvs)!=4 or len(triangles)!=1 or len(triangles[0])!=2:
        return None
    if colors and (len(colors)!=4 or any(any(abs(c-1.)>1e-6 for c in col) for col in colors)):
        return None
    xs=sorted(set(v[0] for v in vertices));ys=sorted(set(v[1] for v in vertices))
    # Verified Unity Quad 10210 has z = +/-3.0616168e-17 from its
    # serialized rotation; this is planar to float precision.
    if len(xs)!=2 or len(ys)!=2 or max(v[2] for v in vertices)-min(v[2] for v in vertices)>1e-6:return None
    if len({(v[0],v[1]) for v in vertices})!=4:return None
    w=xs[1]-xs[0];h=ys[1]-ys[0]
    if w<=0. or h<=0.:return None
    a,b=triangles[0]
    if any(len(set(t))!=3 or any(i<0 or i>=4 for i in t) for t in (a,b)):return None
    if set(a)|set(b)!=set(range(4)) or len(set(a)&set(b))!=2:return None
    common=list(set(a)&set(b));p,q=(vertices[i] for i in common)
    if p[0]==q[0] or p[1]==q[1]:return None # shared diagonal, not an overlapping edge
    # Match exact corner UVs; only direct or reflected UV mappings can be
    # represented by the existing Bevy rectangular draw in both scenes.
    # Mesh positions below use the port's current Y reflection. This
    # reflection itself is not a recovered Unity parent matrix.
    def near(x,y):return abs(x-y)<=1e-6
    for flip_x in (False,True):
        for flip_y in (False,True):
            if all(near(uv[0],1.-(v[0]-xs[0])/w if flip_x else (v[0]-xs[0])/w)
                and near(uv[1],(v[1]-ys[0])/h if flip_y else 1.-(v[1]-ys[0])/h)
                for v,uv in zip(vertices,uvs)):
                return {"extent":[w,h],"center":[(xs[0]+xs[1])*0.5,-(ys[0]+ys[1])*0.5],
                        "flip":[flip_x,flip_y]}
    return None

mesh_geometry=None
geometry_errors=[]
decoded_meshes=[]
with zipfile.ZipFile(apk) as z:
    # The PPtr explicitly names Library/unity default resources, not the
    # similarly named unity_builtin_extra file.
    for entry in sorted(z.namelist()):
        if entry.rsplit("/",1)[-1].lower()!="unity default resources":continue
        try:
            import UnityPy
            from UnityPy.helpers.MeshHelper import MeshHandler
            blob=z.read(entry)
            env=UnityPy.load(blob)
            for obj in env.objects:
                if obj.path_id!=10210 or obj.type.name!="Mesh":continue
                raw=obj.get_raw_data()
                m=obj.read()
                handler=MeshHandler(m);handler.process()
                vertices=[list(map(float,v[:3])) for v in handler.m_Vertices or []]
                uv=[list(map(float,v[:2])) for v in handler.m_UV0 or []]
                colors=[list(map(float,v)) for v in handler.m_Colors or []]
                tri=[[[int(i)+int(getattr(sub,"baseVertex",0) or 0) for i in t] for t in ts]
                     for sub,ts in zip(m.m_SubMeshes,handler.get_triangles())]
                assert vertices and uv and len(vertices)==len(uv)
                assert all(len(v)==3 and all(math.isfinite(x) for x in v) for v in vertices)
                assert all(len(v)==2 and all(math.isfinite(x) for x in v) for v in uv)
                assert all(len(t)==3 and all(0<=i<len(vertices) for i in t) for sub in tri for t in sub)
                digest=hashlib.sha256(raw).hexdigest()
                # Independently compare the object bytes if the existing
                # v22 parser was able to resolve this resource.
                known=[c for c in mesh_candidates if c["entry"]==entry]
                if known:assert len(known)==1 and known[0]["sha256"]==digest
                decoded_meshes.append({"entry":entry,"resource_sha256":hashlib.sha256(blob).hexdigest(),
                    "mesh_sha256":digest,"path_id":10210,"name":m.m_Name,"vertices":vertices,
                    "uv0":uv,"colors":colors,"triangles":tri,
                    "normals":[list(map(float,v)) for v in handler.m_Normals or []],
                    "tangents":[list(map(float,v)) for v in handler.m_Tangents or []],
                    "projection":planar_quad_projection(vertices,uv,tri,colors)})
                (R/"analysis"/("leaf_mesh_10210_"+digest[:16]+".bin")).write_bytes(raw)
        except Exception as e:
            geometry_errors.append({"entry":entry,"type":type(e).__name__,"error":str(e)})
if len(decoded_meshes)==1:
    mesh_geometry=decoded_meshes[0]
geometry_status=("source_quad_adapter" if mesh_geometry and mesh_geometry["projection"] else
                 "geometry_decoded_projection_unsupported" if mesh_geometry else "source_mesh_unresolved")
save(D/"autumn_leaf_mesh.json",{"status":geometry_status,"mesh":mesh_geometry})
# CI cannot inspect the binary release from the GitHub text connector.
# Emit the actual decoded mesh evidence, not merely the adapter status.
# Limit the console output for unexpected meshes; retain full geometry in JSON.
mesh_console=[]
for m in decoded_meshes:
    mesh_console.append({
        "entry":m["entry"],"path_id":m["path_id"],"name":m["name"],
        "mesh_sha256":m["mesh_sha256"],"resource_sha256":m["resource_sha256"],
        "vertex_count":len(m["vertices"]),"uv_count":len(m["uv0"]),
        "submesh_triangle_counts":[len(t) for t in m["triangles"]],
        "vertices":m["vertices"][:64],"uv0":m["uv0"][:64],
        "colors":m["colors"][:64],"normals":m["normals"][:64],
        "tangents":m["tangents"][:64],
        "triangles":[t[:128] for t in m["triangles"][:8]],
        "projection":m["projection"],
        "truncated":len(m["vertices"])>64 or len(m["triangles"])>8 or any(len(t)>128 for t in m["triangles"])})
print("AUTUMN_MESH_SOURCE_EVIDENCE:",json.dumps({"status":geometry_status,
    "candidates":mesh_console,"errors":geometry_errors},ensure_ascii=True,sort_keys=True),flush=True)

# Verify exact original material object, shader object and GLES3 programs.
# The ordinary mobile and legacy passes both yield the original texture
# for a white particle, since the original legacy tint is exactly 0.5.
material_source=load(R/"analysis/materials_preview24.json")
shader_source=load(R/"analysis/core_shaders_preview22.json")
material_passes={}
with zipfile.ZipFile(apk) as z:
    for name in ("leafs_red","leafs_orange"):
        row=next(x for x in material_source if x["name"]==name)
        shader=row["shader_object"]
        raw=next(d for pid,cl,d in unity_objects(z.read(row["source"])) if pid==row["path_id"] and cl==21)
        assert hashlib.sha256(raw).hexdigest()==row["sha256"]
        shader_bytes=next(d for pid,cl,d in unity_objects(z.read(shader["source"])) if pid==shader["path_id"] and cl==48)
        assert hashlib.sha256(shader_bytes).hexdigest()==shader["sha256"]
        assert row["textures"]["_MainTex"]["scale"]==[1.,1.] and row["textures"]["_MainTex"]["offset"]==[0.,0.]
        source=next(x for x in shader_source["objects"] if x["sha256"]==shader["sha256"])
        platform=next(x for x in source["programs"] if x["platform"]==9)
        programs=[]
        for glsl in platform["glsl"]:
            code=(R/"source_data/shaders_preview22"/glsl["file"]).read_bytes()
            assert hashlib.sha256(code).hexdigest()==glsl["sha256"]
            programs.append(code.decode("ascii"))
            assert "hlslcc_mtx4x4unity_ObjectToWorld" in programs[-1] and "hlslcc_mtx4x4unity_MatrixVP" in programs[-1]
        if name=="leafs_red":
            assert len(programs)==1 and "SV_Target0 = u_xlat16_0 * vs_COLOR0;" in programs[0]
            effective_tint=[1.]*4
        else:
            assert len(programs)==2 and row["colors"]["_TintColor"]==[0.5]*4
            assert "u_xlat0 = vs_COLOR0 + vs_COLOR0;" in programs[0]
            assert "_CameraDepthTexture" in programs[1] and "_InvFade" in programs[1]
            effective_tint=[2*x for x in row["colors"]["_TintColor"]]
        material_passes[name]={"shader":shader["name"],"shader_sha256":shader["sha256"],
          "material_sha256":row["sha256"],"gles3_programs":platform["glsl"],
          "effective_tint":effective_tint,"original_tint":row["colors"]["_TintColor"],
          "inv_fade":row["floats"]["_InvFade"],"has_depth_variant":len(programs)>1,
          "texture_transform":{"scale":[1.,1.],"offset":[0.,0.]}}
# Preserve the actual serialized render-pass state alongside the verified
# GLES program. Material _ZWrite=1 is not the active shader ZWrite for
# either leaf shader. The independent audit resolved both exact PPtrs.
import UnityPy
with zipfile.ZipFile(apk) as z:
    for name in ("leafs_red","leafs_orange"):
        row=next(x for x in material_source if x["name"]==name)
        sh=row["shader_object"]
        def exact_render_object(record,typ):
            env=UnityPy.load(z.read(record["source"]))
            candidates=[o for o in env.objects if o.type.name==typ and
                o.path_id==record["path_id"] and hashlib.sha256(o.get_raw_data()).hexdigest()==record["sha256"]]
            assert len(candidates)==1,(name,typ,"source identity")
            return candidates[0].read_typetree()
        mat=exact_render_object(row,"Material")
        state=source_pass_state(exact_render_object(sh,"Shader"))
        props=mat.get("m_SavedProperties",{})
        policy=source_camera_depth_policy(state,mat.get("m_CustomRenderQueue"),
            dict(as_pairs(props.get("m_Floats",[]))),dict(as_pairs(props.get("m_Ints",[]))),
            mat.get("disabledShaderPasses",mat.get("m_DisabledShaderPasses")) or [])
        assert len(policy["passes"])==1 and policy["eligible"] is False
        pa=policy["passes"][0]
        assert (pa["queue"],pa["zwrite"],pa["ztest"])==(3000,0.,4.)
        assert (pa["blend"]["srcBlend"],pa["blend"]["destBlend"])==(5.,10.)
        assert (pa["blend"]["srcBlendAlpha"],pa["blend"]["destBlendAlpha"])==(5.,10.)
        assert pa["blend"]["colMask"]==(15. if name=="leafs_red" else 14.)
        material_passes[name]["serialized_pass_state"]=state
        material_passes[name]["serialized_camera_depth_policy"]=policy
        material_passes[name]["runtime_assignment_verified"]=False
save(D/"autumn_leaf_passes.json",material_passes)

# The original mesh may use split vertices or non-rectangular UV topology.
# For the existing orthographic 2D adapters, rasterize its actual XY triangles
# into the original texture's pixel grid. Only proven planar, white geometry
# with unambiguous UV coverage qualifies; the raw source mesh stays intact.
def raster_source_leaf(mesh, image):
    import numpy as np
    from PIL import Image
    vertices=np.asarray(mesh["vertices"],dtype=np.float64)
    uv=np.asarray(mesh["uv0"],dtype=np.float64)
    if len(vertices)<3 or len(vertices)!=len(uv):
        raise ValueError("mesh vertex/UV counts differ")
    if np.ptp(vertices[:,2])>1e-6:
        raise ValueError("non-planar XY source mesh needs a native mesh draw")
    if mesh["colors"] and any(any(abs(c-1.)>1e-6 for c in col) for col in mesh["colors"]):
        raise ValueError("source mesh vertex colors require material-stage validation")
    if np.any(uv<-1e-6) or np.any(uv>1.+1e-6):
        raise ValueError("source mesh requires unresolved texture addressing")
    if len(mesh["triangles"])!=1:
        raise ValueError("multiple source submeshes require native material dispatch")
    lo=vertices[:,:2].min(axis=0);hi=vertices[:,:2].max(axis=0)
    extent=hi-lo
    if np.any(extent<=0):raise ValueError("degenerate source bounds")
    w,h=image.size
    if w<1 or h<1:raise ValueError("empty source texture")
    xs=lo[0]+(np.arange(w,dtype=np.float64)+.5)*extent[0]/w
    ys=lo[1]+(np.arange(h,dtype=np.float64)+.5)*extent[1]/h
    gx,gy=np.meshgrid(xs,ys)
    mapped=np.zeros((h,w,2),dtype=np.float64)
    covered=np.zeros((h,w),dtype=bool)
    valid_triangles=0
    for indices in mesh["triangles"][0]:
        a,b,c=vertices[indices,:2]
        e=b-a;f=c-a
        det=e[0]*f[1]-e[1]*f[0]
        if abs(det)<=1e-12:continue
        valid_triangles+=1
        dx=gx-a[0];dy=gy-a[1]
        q=(dx*f[1]-dy*f[0])/det
        r=(e[0]*dy-e[1]*dx)/det
        mask=(q>=-1e-9)&(r>=-1e-9)&(q+r<=1.+1e-9)
        ta,tb,tc=uv[indices]
        coords=ta+q[...,None]*(tb-ta)+r[...,None]*(tc-ta)
        overlap=covered&mask
        if np.any(overlap) and np.max(np.abs(mapped[overlap]-coords[overlap]))>1e-6:
            raise ValueError("overlapping source faces with distinct UVs need native depth dispatch")
        mapped[mask]=coords[mask];covered|=mask
    if not valid_triangles or not np.any(covered):raise ValueError("empty projected source topology")
    # Sample texel centers; preserve transparent space outside the source triangles.
    # This is an explicitly identified 2D projection, not a Unity GPU mesh pass.
    pixels=np.asarray(image.convert("RGBA"),dtype=np.float64)
    sx=np.clip(mapped[:,:,0]*w-.5,0,w-1)
    sy=np.clip((1.-mapped[:,:,1])*h-.5,0,h-1)
    ix=np.floor(sx).astype(int);iy=np.floor(sy).astype(int)
    jx=np.minimum(ix+1,w-1);jy=np.minimum(iy+1,h-1)
    fx=(sx-ix)[...,None];fy=(sy-iy)[...,None]
    rgba=(pixels[iy,ix]*(1.-fx)+pixels[iy,jx]*fx)*(1.-fy)+(pixels[jy,ix]*(1.-fx)+pixels[jy,jx]*fx)*fy
    rgba[~covered]=0
    return Image.fromarray(np.rint(rgba).clip(0,255).astype("uint8")),{
        "extent":extent.tolist(),"center":[float((lo[0]+hi[0])*.5),float(-(lo[1]+hi[1])*.5)],
        "flip":[False,False]}

def test_source_leaf_raster():
    from PIL import Image
    mesh={"vertices":[[0.,0.,0.],[1.,0.,0.],[1.,1.,0.],[0.,1.,0.]],
          "uv0":[[0.,1.],[1.,1.],[1.,0.],[0.,0.]],"colors":[],
          "triangles":[[[0,1,2],[0,2,3]]]}
    im=Image.new("RGBA",(2,2))
    im.putdata([(255,0,0,255),(0,255,0,255),(0,0,255,255),(0,0,0,0)])
    out,projection=raster_source_leaf(mesh,im)
    assert out.tobytes()==im.tobytes()
    assert projection=={"extent":[1.,1.],"center":[.5,-.5],"flip":[False,False]}
    mesh["triangles"]=[[[0,1,3]]]
    out,_=raster_source_leaf(mesh,im)
    assert out.getpixel((1,1))[3]==0
test_source_leaf_raster()

mesh_projection_audit={"status":"not_needed" if geometry_status=="source_quad_adapter" else "unresolved","textures":[]}
if geometry_status=="geometry_decoded_projection_unsupported":
    from PIL import Image
    try:
        # The Home image and the arena texture must be the same source pixels.
        # Update both scene manifests atomically only after every emitter qualifies.
        full=load(D/"live_arenas_autumn_full.json")
        home=load(D/"autumn_dojo_ui.json")
        outputs=[]
        for e in home["leaves"]:
            row=next(o for o in full["autumn"]["objects"] if (o["layer"],o["index"])==(e["layer"],e["index"]))
            with Image.open(R/"assets"/e["file"]) as raw:
                source_image=raw.convert("RGBA")
            assert sha(R/"assets"/e["file"])==e["sha256"]
            with Image.open(R/"assets"/row["file"]) as raw:
                arena_image=raw.convert("RGBA")
            frames=row.get("frames",[])
            if frames:
                if len(frames)!=1:raise ValueError("leaf texture has multiple source frames")
                arena_image=arena_image.crop(tuple(frames[0]))
            if arena_image.size!=source_image.size or arena_image.tobytes()!=source_image.tobytes():
                raise ValueError("Home and arena source leaf pixels differ: "+e["name"])
            projected,projection=raster_source_leaf(mesh_geometry,source_image)
            target="original_autumn_dojo/mesh10210_"+e["name"]+".png"
            outputs.append((e,row,projected,projection,target))
        assert len(outputs)==4
        assert all(item[3]==outputs[0][3] for item in outputs)
        for e,row,projected,projection,target in outputs:
            target_path=R/"assets"/target
            target_path.parent.mkdir(parents=True,exist_ok=True)
            projected.save(target_path)
            mesh_projection_audit["textures"].append({"name":e["name"],"original_file":e["file"],
                "original_sha256":e["sha256"],"projected_file":target,"projected_sha256":sha(target_path),
                "mesh_sha256":mesh_geometry["mesh_sha256"]})
            e["file"]=target;e["sha256"]=sha(target_path)
            row["file"]=target;row["frames"]=[[0,0,*projected.size]]
        mesh_geometry["projection"]=outputs[0][3]
        geometry_status="source_planar_mesh_adapter"
        save(D/"live_arenas_autumn_full.json",full)
        save(D/"autumn_dojo_ui.json",home)
        save(D/"autumn_leaf_mesh.json",{"status":geometry_status,"mesh":mesh_geometry})
        mesh_projection_audit["status"]=geometry_status
    except (ValueError,AssertionError,KeyError,TypeError,OSError) as exc:
        mesh_projection_audit["error"]=str(exc)
print("AUTUMN_MESH_PROJECTION_EVIDENCE:",json.dumps(mesh_projection_audit,sort_keys=True),flush=True)

save(R/"analysis/autumn_leaf_mesh_report.json",{
 "status":geometry_status,"mesh":mesh_geometry,"decoded_candidates":decoded_meshes,"planar_projection":mesh_projection_audit,
 "errors":geometry_errors,"materials":material_passes,
 "native_dispatch":{"mesh_table":"0x111ffb8","callbacks":["0xb211d4","0xb2120c","0xb21244"],"mode":4},
 "shader_transform":"ObjectToWorld vertex transform followed by MatrixVP; source GLES3 program hashes verified",
 "limitations":["Quad adapter only enabled for exact two-triangle planar rectangle with compatible UVs and white mesh colors. No invented geometry.",
 "Local parent-space reflection and Unity depth/soft-particle variant selection not verified; existing render path retained if projection is unsupported.",
 "Second material reference on leafs_orange_small is retained in renderer report; actual submesh/pass scheduling not yet reproduced."]})
# Apply source mesh bounds, center and UV reflections to the shared
# sampler only after the actual source geometry passes the quad proof.
# Draw the validated rectangle with the existing Bevy UI/sprite pipeline.
p=R/"src/live_arenas.rs";s=p.read_text(encoding="utf-8")
s+=r'''
#[derive(Debug,Deserialize)]
struct SourceLeafMeshFile{status:String,mesh:Option<SourceLeafMesh>}
#[derive(Debug,Deserialize)]
struct SourceLeafMesh{projection:Option<SourceLeafProjection>}
#[derive(Clone,Copy,Debug,Deserialize)]
struct SourceLeafProjection{extent:[f32;2],center:[f32;2],flip:[bool;2]}
fn source_leaf_projection()->Option<SourceLeafProjection>{
 static DATA:std::sync::OnceLock<SourceLeafMeshFile>=std::sync::OnceLock::new();
 let f=DATA.get_or_init(||serde_json::from_str(include_str!("../assets/data/autumn_leaf_mesh.json")).expect("original leaf mesh audit"));
 if !matches!(f.status.as_str(),"source_quad_adapter"|"source_planar_mesh_adapter"){return None;}
 f.mesh.as_ref()?.projection
}
pub(crate) fn autumn_leaf_uv_flip()->[bool;2]{
 source_leaf_projection().map_or([false;2],|p|p.flip)
}
fn leaf_mesh_extent()->Vec2{
 source_leaf_projection().map_or(Vec2::ONE,|p|Vec2::from_array(p.extent))
}
fn leaf_mesh_center(size:f32,angle:f32)->Vec2{
 source_leaf_projection().map_or(Vec2::ZERO,|p|{
  let c=Vec2::from_array(p.center)*size;
  let (sin,cos)=angle.sin_cos();
  Vec2::new(c.x*cos-c.y*sin,c.x*sin+c.y*cos)
 })
}
#[derive(Deserialize)]
struct LeafPass{effective_tint:[f32;4]}
fn leaf_pass_tint(name:&str)->[f32;4]{
 static DATA:std::sync::OnceLock<BTreeMap<String,LeafPass>>=std::sync::OnceLock::new();
 let key=name.strip_suffix("_small").unwrap_or(name);
 DATA.get_or_init(||serde_json::from_str(include_str!("../assets/data/autumn_leaf_passes.json")).expect("original leaf passes"))
  .get(key).expect("source leaf material").effective_tint
}
#[cfg(test)]mod source_leaf_mesh_tests{
 use super::*;
 #[test]fn ordinary_material_passes_are_unit_tint(){
  for n in ["leafs_red","leafs_orange","leafs_red_small","leafs_orange_small"]{assert_eq!(leaf_pass_tint(n),[1.;4]);}
 }
 #[test]fn projection_does_not_invent_unresolved_mesh(){
  if let Some(p)=source_leaf_projection(){
   assert!(p.extent.iter().all(|v|v.is_finite()&&*v>0.));
   assert!(p.center.iter().all(|v|v.is_finite()));
  }else{
   assert_eq!(leaf_mesh_extent(),Vec2::ONE);
   assert_eq!(leaf_mesh_center(25.,1.),Vec2::ZERO);
   assert_eq!(autumn_leaf_uv_flip(),[false;2]);
  }
 }
}
'''
s=replace(s,""" transform.translation=Vec3::new(o.x+local.x-camera*o.factor,-o.y+y_adjust-local.y,z);
 transform.rotation=Quat::from_rotation_z(angle);
 sprite.custom_size=Some(Vec2::splat(size));
 sprite.rect=rect(o,0);
 sprite.color=Color::srgba(p.start_color[0],p.start_color[1],p.start_color[2],p.start_color[3]);""",
""" let mesh_center=leaf_mesh_center(size,angle);
 transform.translation=Vec3::new(o.x+local.x-camera*o.factor+mesh_center.x,-o.y+y_adjust-local.y+mesh_center.y,z);
 transform.rotation=Quat::from_rotation_z(angle);
 sprite.custom_size=Some(leaf_mesh_extent()*size);
 let [flip_x,flip_y]=autumn_leaf_uv_flip();sprite.flip_x=flip_x;sprite.flip_y=flip_y;
 sprite.rect=rect(o,0);
 let tint=leaf_pass_tint(&o.name);
 sprite.color=Color::srgba(p.start_color[0]*tint[0],p.start_color[1]*tint[1],p.start_color[2]*tint[2],(p.start_color[3]*tint[3]).clamp(0.,1.));""")
s=replace(s,"assert!(size.x>=p.size[0]-0.0001&&size.x<=p.size[1]+0.0001);",
"let source_size=size.x/leaf_mesh_extent().x;assert!(source_size>=p.size[0]-0.0001&&source_size<=p.size[1]+0.0001);")
p.write_text(s,encoding="utf-8")
patch("src/original_dojo.rs","img.color=color;*vis=Visibility::Inherited;",
"""img.color=color;
  let [flip_x,flip_y]=crate::live_arenas::autumn_leaf_uv_flip();
  img.flip_x=flip_x;img.flip_y=flip_y;*vis=Visibility::Inherited;""")
native["leaf_generator"]["renderer"].update({
 "mesh_decode_status":geometry_status,"mesh_report":"analysis/autumn_leaf_mesh_report.json",
 "runtime":"source quad or validated planar triangle projection, source bounds, rotated center and UV mapping bound to Home and practice when compatible; ordinary source material tint is bound",
 "limitation":"source parent matrix, depth variant, original native mesh pass scheduling and non-rectangular mesh rendering remain open; fallback is explicitly retained only if source geometry is unavailable or incompatible"})
save(R/"analysis/autumn_dojo_native_evidence.json",native)
print("Autumn original mesh 10210:",geometry_status)

# Restore the *parent* transform separately from the emitter's local
# particle positions. Native registration keeps local X/Y and overrides Z.
# Images consume one -0.01 depth increment; particle registration consumes
# two increments of the recovered float -0.049999997.
def f32(v):return struct.unpack("<f",struct.pack("<f",v))[0]
picture_step=struct.unpack("<f",bytes.fromhex("0ad723bc"))[0]
particle_step=struct.unpack("<f",bytes.fromhex("cccc4cbd"))[0]
parent_rows=[]
for li,layer in enumerate(ET.parse(xml).getroot().findall("Layer")):
    if li not in (0,1):continue
    zcursor=0.
    for index,obj in enumerate(layer):
        if obj.tag=="Image":
            zcursor=f32(zcursor+picture_step)
        elif obj.tag=="NewParticleEffect":
            zcursor=f32(zcursor+particle_step)
            parent_rows.append({"name":obj.get("ClassName"),"layer":li,"index":index,
                 "local_position":[float(obj.get("X")),-float(obj.get("Y")),zcursor],
                 "layer_factor":float(layer.get("Factor")),"scaling":layer.get("Scaling")=="1"})
            zcursor=f32(zcursor+particle_step)
assert [(x["layer"],x["index"]) for x in parent_rows]==[(0,1),(0,2),(1,1),(1,2)]
assert all(not x["scaling"] for x in parent_rows)
save(D/"autumn_leaf_parent.json",parent_rows)
# A QualitySettings snapshot is project evidence, not proof of the runtime
# selection. Decode class 47 via UnityPy using its Unity-version schema.
# Record unknown values explicitly rather than enabling a guessed variant.
quality_candidates=[]
quality_errors=[]
with zipfile.ZipFile(apk) as z:
    for entry in sorted(z.namelist()):
        if entry.rsplit("/",1)[-1] not in ("globalgamemanagers","globalgamemanagers.assets"):continue
        try:
            import UnityPy
            blob=z.read(entry)
            env=UnityPy.load(blob)
            for obj in env.objects:
                if obj.type.name!="QualitySettings":continue
                q=obj.read_typetree()
                levels=q.get("m_QualitySettings",[])
                if not isinstance(levels,list):raise ValueError("quality level array unavailable")
                tiers=[]
                for i,row in enumerate(levels):
                    soft=row.get("softParticles")
                    tiers.append({"index":i,"name":row.get("name"),
                        "soft_particles":bool(soft) if isinstance(soft,(bool,int)) and soft in (0,1) else None,
                        "excluded_target_platforms":row.get("excludedTargetPlatforms")})
                defaults={str(k):v for k,v in as_pairs(q.get("m_PerPlatformDefaultQuality",{}))}
                android=defaults.get("Android")
                chosen=next((x for x in tiers if x["index"]==android),None)
                quality_candidates.append({"entry":entry,"path_id":obj.path_id,
                    "object_sha256":hashlib.sha256(obj.get_raw_data()).hexdigest(),
                    "quality_levels":tiers,"platform_defaults":defaults,
                    "serialized_current_quality":q.get("m_CurrentQuality"),
                    "android_default":chosen})
        except Exception as e:
            quality_errors.append({"entry":entry,"type":type(e).__name__,"error":str(e)})
quality=quality_candidates[0] if len(quality_candidates)==1 else None
soft=quality["android_default"]["soft_particles"] if quality and quality["android_default"] else None
# The verified APK snapshot is a separate input from the live runtime
# selection. Keep the serialized default and all six tiers, with no
# inference from unrelated FPS/MSAA/lighting options in the Rust UI.
assert quality is not None
assert quality["object_sha256"]=="130a46e17f2f21c19ef1f698872c241ef8f4a3eaad80c32c25130e71684812ee"
assert quality["serialized_current_quality"]==1
assert [(v["name"],v["soft_particles"]) for v in quality["quality_levels"]]==[
    ("Fastest",False),("Fast",False),("Simple",False),("Good",False),
    ("Beautiful",True),("Fantastic",True)]
# Preserve the independent game quality configuration exactly. Do not
# connect its HIGH condition to Beautiful/Fantastic without native evidence.
with zipfile.ZipFile(apk) as z:
    quality_base="assets/sfml_data/mod/gamedata/"
    device_bytes=z.read(quality_base+"devices.xml")
    settings_bytes=z.read(quality_base+"internalSettings.xml")
    user_bytes=z.read(quality_base+"usersDefault.xml")
assert hashlib.sha256(device_bytes).hexdigest()=="3e2d31f4cc97a69ea4e44cf41c7a98b8b70bc3b33bced84ebea21e55d9a43151"
assert hashlib.sha256(settings_bytes).hexdigest()=="c69865a003630d71feae3959c6bf741361c0e943abe43602a41a5bddd4d65148"
game_conditions=ET.fromstring(device_bytes).find("QualityConditions")
game_options=ET.fromstring(settings_bytes).find("QualityOptions")
game_defaults=ET.fromstring(user_bytes).find("CurrentUser")
assert game_conditions is not None and game_options is not None and game_defaults is not None
game_rules={v.get("Name"):[c.get("Name") for c in v.findall("Condition")] for v in game_options.findall("Option")}
assert game_rules=={"ReduceFPS":["LOW"],"ParticlesOff":["LOW","MEDIUM"],"SequencesOff":["LOW","MEDIUM"]}
assert len(game_conditions)==1 and game_conditions[0].get("Name")=="HIGH"
assert len(game_conditions[0])==1 and game_conditions[0][0].tag=="Less" and game_conditions[0][0].attrib=={"Value":"0","Than":"1"}
assert game_defaults.get("GraphicsSettings")=="Default"
# Exact source parser and option dispatch verified in audit 47414426266.
game_quality_native_regions=[{"label":"quality_option_dispatch","address":"0x31651b0","length":416,"sha256":"45bd2c6077471c8aa72d117244cb39784b7b6d782315fccff97e036d1a3f2a0a"},{"label":"quality_condition_low","address":"0x3165348","length":384,"sha256":"be329f841270f1aa797cd960289c951fd1f26e0cf99b46f342804ff45db355ca"},{"label":"quality_option_name_parser","address":"0x31659c0","length":400,"sha256":"7fe43ecd7f78a55112c393e37c3413860929a233803e7264d1c9a2befc992400"}]
# Validation is performed below after reopening the native ELF.
game_quality_consumer_regions=[{"pc":"0x312eb2c","address":"0x312eaec","length":256,"sha256":"b5beee01330c769d85443c0f99922f39d564814b01568ee2715aa9c686534e2c"},{"pc":"0x3132c34","address":"0x3132bf4","length":256,"sha256":"cb42c9dd55b1f8bb438be809d633ba3412f4a293415d6661b67f3bfdd90edd25"},{"pc":"0x33c1330","address":"0x33c12f0","length":256,"sha256":"41f2b98183597689d4dac82fdc2b8a16d48c440ce2daa2c4b85549f4e7d0314e"}]
save(D/"autumn_game_quality.json",{"conditions_xml":ET.tostring(game_conditions,encoding="unicode"),
    "options":game_rules,"graphics_default":game_defaults.get("GraphicsSettings"),
    "textures_default":game_defaults.get("TexturesQuality"),"locations_default":game_defaults.get("LocationsQuality"),
    "unity_tier_mapping_verified":False})
save(D/"autumn_original_quality.json",{
    "serialized_current_quality":quality["serialized_current_quality"],
    "quality_levels":quality["quality_levels"],"object_sha256":quality["object_sha256"],
    "android_default":quality["android_default"],"runtime_selection_verified":False})
print("AUTUMN_QUALITY_SOURCE_EVIDENCE:",json.dumps({"quality":quality,
    "candidates":quality_candidates,"errors":quality_errors,"android_default_soft_particles":soft},
    ensure_ascii=True,sort_keys=True),flush=True)

# The source shader implements the depth variant using eye-space depth.
# Only the normal pass is connected today; a depth-texture adapter would
# require the original camera depth mode and the matching Unity depth convention.

# Preserve the original shader's depth arithmetic and all available serialized
# Camera settings. A UI/sprite pass without a real sampled depth attachment
# must not pretend to implement soft particles.
camera_depth_candidates=[]
camera_depth_errors=[]
with zipfile.ZipFile(apk) as z:
    for entry in sorted(z.namelist()):
        basename=entry.rsplit("/",1)[-1]
        if not (basename.startswith("level") and basename[5:].isdigit()):continue
        if not entry.startswith("assets/bin/Data/"):continue
        try:
            import UnityPy
            env=UnityPy.load(z.read(entry))
            for obj in env.objects:
                if obj.type.name!="Camera":continue
                try:
                    q=obj.read_typetree()
                    decode_mode="strict"
                except Exception as exc:
                    # Three exact APK Camera objects have a four-byte
                    # schema-length discrepancy. Keep the relaxed decode
                    # clearly marked; do not activate from it blindly.
                    if "Expected to read" not in str(exc):raise
                    q=obj.read_typetree(check_read=False)
                    decode_mode="relaxed_typetree_unverified"
                camera_depth_candidates.append({"entry":entry,"path_id":obj.path_id,
                    "decode_mode":decode_mode,"raw_size":len(obj.get_raw_data()),
                    "game_object":q.get("m_GameObject"),"serialized_keys":list(q),
                    "object_sha256":hashlib.sha256(obj.get_raw_data()).hexdigest(),
                    "depth_texture_mode":q.get("m_DepthTextureMode"),
                    "near_clip":q.get("near clip plane"),"far_clip":q.get("far clip plane"),
                    "orthographic":q.get("orthographic"),"clear_flags":q.get("m_ClearFlags"),
                    "rendering_path":q.get("m_RenderingPath"),"target_texture":q.get("m_TargetTexture")})
        except Exception as exc:
            camera_depth_errors.append({"entry":entry,"error":str(exc)})

# The serialized Camera alone does not determine eye-space depth. Resolve
# its GameObject and actual Transform hierarchy, including parent rotation
# and scale, in the same original serialized level. Preserve object hashes
# so the static authored transform cannot be mistaken for a runtime capture.
import numpy as np
# Validate the hierarchy calculation independently of scene data.
_t=source_trs({"x":2.,"y":3.,"z":4.},{"x":0.,"y":0.,"z":0.,"w":1.},{"x":1.,"y":1.,"z":1.})
assert np.array_equal(_t@np.array([0.,0.,1.,1.]),[2.,3.,5.,1.])

home_camera_transforms=[]
home_camera_transform_errors=[]
with zipfile.ZipFile(apk) as z:
    # DojoScene is uniquely identified by its original component and level3
    # path, as found in the prior scene graph. Also record other cameras
    # because the actual runtime camera can be shared across scenes.
    for entry in sorted({c["entry"] for c in camera_depth_candidates}|
                        {"assets/bin/Data/level3"}):
        try:
            env=UnityPy.load(z.read(entry))
            by_file={}
            for obj in env.objects:
                by_file.setdefault(obj.assets_file.name,{})[obj.path_id]=obj
            for candidate in (c for c in camera_depth_candidates if c["entry"]==entry):
                matches=[(cab,objects[candidate["path_id"]],objects) for cab,objects in by_file.items()
                    if candidate["path_id"] in objects and objects[candidate["path_id"]].type.name=="Camera"]
                if len(matches)!=1:continue
                cab,cam,objects=matches[0]
                try:
                    q=cam.read_typetree(check_read=candidate["decode_mode"]=="strict")
                    game=camera_pptr(q.get("m_GameObject"))
                    if not game or game[0]!=0 or game[1] not in objects:
                        raise ValueError("camera GameObject PPtr unresolved")
                    go=objects[game[1]]
                    g=go.read_typetree()
                    trs=[]
                    for comp in g.get("m_Component",[]):
                        if isinstance(comp,dict):
                            pointer=camera_pptr(comp.get("component",comp.get("second",comp)))
                        elif isinstance(comp,(tuple,list)) and len(comp)==2:
                            pointer=camera_pptr(comp[1])
                        else:pointer=None
                        if pointer and pointer[0]==0 and pointer[1] in objects and objects[pointer[1]].type.name in ("Transform","RectTransform"):
                            trs.append(objects[pointer[1]])
                    if len(trs)!=1:raise ValueError("camera Transform not unique")
                    chain=[]
                    world=np.eye(4,dtype=np.float64)
                    seen=set()
                    cur=trs[0]
                    while cur:
                        if cur.path_id in seen:raise ValueError("transform cycle")
                        seen.add(cur.path_id)
                        t=cur.read_typetree()
                        pos,rot,scale=(t[k] for k in ("m_LocalPosition","m_LocalRotation","m_LocalScale"))
                        matrix=source_trs(pos,rot,scale)
                        world=matrix@world
                        father=camera_pptr(t.get("m_Father"))
                        chain.append({"path_id":cur.path_id,"sha256":hashlib.sha256(cur.get_raw_data()).hexdigest(),
                            "position":pos,"rotation":rot,"scale":scale,"father":father})
                        if father is None:raise ValueError("missing parent PPtr")
                        if father[1]==0:break
                        if father[0]!=0 or father[1] not in objects:
                            raise ValueError("external transform parent unresolved")
                        cur=objects[father[1]]
                    inv=np.linalg.inv(world)
                    home_camera_transforms.append({"entry":entry,"cab":cab,"camera_path_id":cam.path_id,
                        "camera_sha256":candidate["object_sha256"],"game_object_path_id":go.path_id,
                        "game_object_name":g.get("m_Name"),"game_object_active":g.get("m_IsActive"),
                        "camera_enabled":q.get("m_Enabled"),"orthographic_size":q.get("orthographic size"),
                        "near_clip":candidate["near_clip"],"far_clip":candidate["far_clip"],
                        "transform_chain":chain,"local_to_world":world.tolist(),
                        "world_to_local":inv.tolist(),"source_eye_depth_row":inv[2].tolist(),
                        "serialized_decode_mode":candidate["decode_mode"],
                        "runtime_verified":False})
                except Exception as exc:
                    home_camera_transform_errors.append({"entry":entry,"path_id":cam.path_id,"error":str(exc)})
        except Exception as exc:
            home_camera_transform_errors.append({"entry":entry,"error":str(exc)})
save(D/"autumn_home_camera_transforms.json",{"candidates":home_camera_transforms,"errors":home_camera_transform_errors,
    "limitation":"authored Transform chain only; exact runtime Camera.worldToCameraMatrix overrides and scene selection require native proof"})
print("AUTUMN_HOME_CAMERA_TRANSFORMS:",json.dumps({"candidates":home_camera_transforms,
    "errors":home_camera_transform_errors},sort_keys=True,default=str),flush=True)

depth_contract={"source_shader":material_passes["leafs_orange"]["shader"],
    "source_shader_sha256":material_passes["leafs_orange"]["shader_sha256"],
    "inv_fade":material_passes["leafs_orange"]["inv_fade"],
    "requires":["runtime quality tier","SOFTPARTICLES_ON","source camera depth texture","linear eye depth"],
    "camera_candidates":camera_depth_candidates,"camera_errors":camera_depth_errors,
    "authored_camera_transforms":"assets/data/autumn_home_camera_transforms.json",
    "runtime_depth_attachment_bound":False}
save(D/"autumn_leaf_depth_contract.json",depth_contract)

# GPU bridge for the original legacy leaf shader. The source camera and
# runtime keyword are still unproven, so no scene is marked for capture by
# default. This is a real depth copy, not a synthetic sprite ordering map.
(R/"assets/shaders").mkdir(parents=True,exist_ok=True)
(R/"assets/shaders/autumn_leaf_soft.wgsl").write_text(r'''
#import bevy_sprite::mesh2d_vertex_output::VertexOutput

// x: original _InvFade, y/z: verified linear eye depth at device z=0/1.
// w: unused. Only a proven orthographic source transform may set y/z.
@group(2) @binding(0) var<uniform> source_depth: vec4<f32>;
@group(2) @binding(1) var leaf_texture: texture_2d<f32>;
@group(2) @binding(2) var leaf_sampler: sampler;
@group(2) @binding(3) var camera_depth: texture_depth_2d;

@fragment
fn fragment(mesh: VertexOutput) -> @location(0) vec4<f32> {
    let pixel = vec2<i32>(mesh.position.xy);
    let extent = vec2<i32>(textureDimensions(camera_depth));
    var color = textureSample(leaf_texture, leaf_sampler, mesh.uv);
    if any(pixel < vec2<i32>(0)) || any(pixel >= extent) {
        return color;
    }
    let scene_z = textureLoad(camera_depth, pixel, 0);
    let scene_eye = mix(source_depth.y, source_depth.z, scene_z);
    let particle_eye = mix(source_depth.y, source_depth.z, mesh.position.z);
    color.a *= clamp((scene_eye - particle_eye) * source_depth.x, 0.0, 1.0);
    return color;
}
''',encoding="utf-8")
(R/"assets/shaders/autumn_leaf_depth_resolve.wgsl").write_text(r'''
// Resolve actual multisampled opaque depth to a separate single-sample
// depth texture. Reversed-Z nearest covered sample is the port's explicit
// conservative resolve policy; Unity's device-specific resolve is unverified.
@group(0) @binding(0) var msaa_depth: texture_depth_multisampled_2d;

@vertex
fn vertex(@builtin(vertex_index) i:u32) -> @builtin(position) vec4<f32> {
    let uv=vec2<f32>(f32(i >> 1u),f32(i & 1u))*2.0;
    return vec4<f32>(uv*vec2<f32>(2.0,-2.0)+vec2<f32>(-1.0,1.0),0.0,1.0);
}
@fragment
fn fragment(@builtin(position) pixel:vec4<f32>) -> @builtin(frag_depth) f32 {
    var nearest=0.0;
    let count=textureNumSamples(msaa_depth);
    for(var i=0u;i<count;i+=1u){
        nearest=max(nearest,textureLoad(msaa_depth,vec2<i32>(pixel.xy),i32(i)));
    }
    return nearest;
}
''',encoding="utf-8")
(R/"src/autumn_leaf_depth.rs").write_text(r'''
//! Explicit Core2d opaque-depth capture and original legacy leaf material.
//! Not enabled by a guessed Android tier or by Bevy sprite sort-Z.
use bevy::{
    prelude::*,
    core_pipeline::core_2d::{prepare_core_2d_depth_textures, CORE_2D_DEPTH_FORMAT,
        graph::{Core2d, Node2d}},
    ecs::query::QueryItem,
    render::{
        camera::ExtractedCamera,
        extract_component::{ExtractComponent, ExtractComponentPlugin},
        render_asset::{RenderAssetUsages, RenderAssets},
        render_graph::{NodeRunError, RenderGraphApp, RenderGraphContext, RenderLabel, ViewNode, ViewNodeRunner},
        render_resource::*,
        renderer::{RenderContext, RenderDevice},
        texture::{GpuImage, TextureCache},
        view::{Msaa, ViewDepthTexture},
        Render, RenderApp, RenderSet,
    },
    sprite::{AlphaMode2d, Material2d, Material2dPlugin},
};

/// Attach only to the uniquely selected original camera after its original
/// quality setting, orthographic projection and opaque draw list are verified.
/// The capture target must have the complete physical target's pixel size.
#[derive(Component, Clone, ExtractComponent)]
pub(crate) struct LeafDepthCapture {
    pub image: Handle<Image>,
    pub size: UVec2,
    // Coefficients from the selected actual orthographic render camera.
    // Unity world-unit parity is still audited separately.
    pub eye_at_zero: f32,
    pub eye_at_one: f32,
    pub runtime_soft: bool,
    pub camera_verified: bool,
}

/// Allocate a single-sample, GPU-only copy of actual hardware depth.
/// Caller must recreate on physical viewport resize and keep the handle.
pub(crate) fn allocate_depth_copy(size: UVec2, images: &mut Assets<Image>) -> Option<Handle<Image>> {
    if size.x == 0 || size.y == 0 { return None; }
    let mut image = Image::new_uninit(
        Extent3d { width:size.x, height:size.y, depth_or_array_layers:1 },
        TextureDimension::D2, CORE_2D_DEPTH_FORMAT, RenderAssetUsages::RENDER_WORLD,
    );
    image.texture_descriptor.usage = TextureUsages::COPY_DST | TextureUsages::TEXTURE_BINDING | TextureUsages::RENDER_ATTACHMENT;
    Some(images.add(image))
}

/// Replace only the explicitly selected camera's attachment, preserving
/// Bevy's normal depth format and reverse-Z clear. No MSAA change is forced.
fn prepare_copyable_depth(
    mut cache: ResMut<TextureCache>,
    device: Res<RenderDevice>,
    images: Res<RenderAssets<GpuImage>>,
    mut views: Query<(&ExtractedCamera,&Msaa,&LeafDepthCapture,&mut ViewDepthTexture)>,
) {
    for (camera,msaa,capture,mut depth) in &mut views {
        let Some(size)=camera.physical_target_size else {continue;};
        let Some(target)=images.get(&capture.image) else {continue;};
        let extent=Extent3d {width:size.x,height:size.y,depth_or_array_layers:1};
        if target.size!=extent || target.texture_format!=CORE_2D_DEPTH_FORMAT {continue;}
        let attachment=cache.get(&device,TextureDescriptor{
            label:Some("autumn_original_opaque_depth"),
            size:extent,mip_level_count:1,sample_count:msaa.samples(),
            dimension:TextureDimension::D2,format:CORE_2D_DEPTH_FORMAT,
            usage:TextureUsages::RENDER_ATTACHMENT|if msaa.samples()==1{TextureUsages::COPY_SRC}else{TextureUsages::TEXTURE_BINDING},
            view_formats:&[],
        });
        *depth=ViewDepthTexture::new(attachment,Some(0.0));
    }
}

#[derive(Resource)]
struct LeafMsaaResolve{
    layout:BindGroupLayout,
    pipeline:CachedRenderPipelineId,
}
fn create_resolve_pipeline(world:&mut World,shader:Handle<Shader>){
    let device=world.resource::<RenderDevice>();
    let layout=device.create_bind_group_layout("autumn_msaa_depth_layout",&[BindGroupLayoutEntry{
        binding:0,visibility:ShaderStages::FRAGMENT,
        ty:BindingType::Texture{sample_type:TextureSampleType::Depth,
            view_dimension:TextureViewDimension::D2,multisampled:true},
        count:None,
    }]);
    let pipeline=world.resource::<PipelineCache>().queue_render_pipeline(RenderPipelineDescriptor{
        label:Some("autumn_msaa_depth_resolve".into()),
        layout:vec![layout.clone()],push_constant_ranges:vec![],
        vertex:VertexState{shader:shader.clone(),shader_defs:vec![],entry_point:"vertex".into(),buffers:vec![]},
        primitive:PrimitiveState::default(),
        depth_stencil:Some(DepthStencilState{format:CORE_2D_DEPTH_FORMAT,depth_write_enabled:true,
            depth_compare:CompareFunction::Always,stencil:StencilState::default(),bias:DepthBiasState::default()}),
        multisample:MultisampleState::default(),
        fragment:Some(FragmentState{shader,shader_defs:vec![],entry_point:"fragment".into(),targets:vec![]}),
        zero_initialize_workgroup_memory:true,
    });
    world.insert_resource(LeafMsaaResolve{layout,pipeline});
}
#[derive(Debug,Hash,PartialEq,Eq,Clone,RenderLabel)]
struct CopyLeafDepth;
#[derive(Default)]
struct CopyLeafDepthNode;
impl ViewNode for CopyLeafDepthNode {
    type ViewQuery=(&'static LeafDepthCapture,&'static ViewDepthTexture,&'static Msaa);
    fn run<'w>(&self,_:&mut RenderGraphContext,ctx:&mut RenderContext<'w>,
        (capture,depth,msaa):QueryItem<'w,Self::ViewQuery>,world:&'w World)->Result<(),NodeRunError>{
        if msaa.samples()==1 && !depth.texture.usage().contains(TextureUsages::COPY_SRC){return Ok(());}
        if msaa.samples()>1 && !depth.texture.usage().contains(TextureUsages::TEXTURE_BINDING){return Ok(());}
        let images=world.resource::<RenderAssets<GpuImage>>();
        let Some(target)=images.get(&capture.image)else{return Ok(());};
        let extent=depth.texture.size();
        if target.size!=extent||target.texture_format!=CORE_2D_DEPTH_FORMAT||
            !target.texture.usage().contains(TextureUsages::COPY_DST){return Ok(());}
        // Never sample the attachment while the main pass writes to it.
        if msaa.samples()>1{
            let Some(resolve)=world.get_resource::<LeafMsaaResolve>()else{return Ok(());};
            let Some(pipeline)=world.resource::<PipelineCache>().get_render_pipeline(resolve.pipeline)else{return Ok(());};
            let group=world.resource::<RenderDevice>().create_bind_group("autumn_msaa_depth_bind_group",
                &resolve.layout,&[BindGroupEntry{binding:0,resource:BindingResource::TextureView(depth.view())}]);
            let mut pass=ctx.command_encoder().begin_render_pass(&RenderPassDescriptor{
                label:Some("autumn_msaa_depth_resolve"),
                color_attachments:&[],
                depth_stencil_attachment:Some(RenderPassDepthStencilAttachment{
                    view:&target.texture_view,
                    depth_ops:Some(Operations{load:LoadOp::Clear(0.),store:StoreOp::Store}),
                    stencil_ops:None,
                }),timestamp_writes:None,occlusion_query_set:None,
            });
            pass.set_pipeline(pipeline);
            pass.set_bind_group(0,&group,&[]);
            pass.draw(0..3,0..1);
            return Ok(());
        }
        // Single-sample depth can be copied without another draw.
        ctx.command_encoder().copy_texture_to_texture(
            TexelCopyTextureInfo{texture:&depth.texture,mip_level:0,origin:Origin3d::ZERO,aspect:TextureAspect::DepthOnly},
            TexelCopyTextureInfo{texture:&target.texture,mip_level:0,origin:Origin3d::ZERO,aspect:TextureAspect::DepthOnly},
            extent,
        );
        Ok(())
    }
}

#[derive(Asset,TypePath,AsBindGroup,Debug,Clone)]
pub(crate) struct SoftLeafMaterial {
    #[uniform(0)]
    source_depth:Vec4,
    #[texture(1)]
    #[sampler(2)]
    leaf:Handle<Image>,
    #[texture(3,sample_type="depth")]
    depth:Handle<Image>,
}
impl Material2d for SoftLeafMaterial {
    fn fragment_shader()->ShaderRef{"shaders/autumn_leaf_soft.wgsl".into()}
    fn alpha_mode(&self)->AlphaMode2d{AlphaMode2d::Blend}
}

/// No guessed _InvFade or device-depth coefficients. Only the original legacy
/// orange shader, a requested soft pass and a valid orthographic camera qualify.
/// The Unity-to-port world-unit conversion is not yet a verified native match.
pub(crate) fn original_material(name:&str, runtime_soft:bool, camera_verified:bool,
    eye_at_zero:f32,eye_at_one:f32,leaf:Handle<Image>,depth:Handle<Image>
)->Option<SoftLeafMaterial>{
    if !runtime_soft||!camera_verified||!matches!(name,"leafs_orange"|"leafs_orange_small")
        ||!eye_at_zero.is_finite()||!eye_at_one.is_finite()||eye_at_zero<=eye_at_one{return None;}
    let inv_fade=source_inv_fade()?;
    Some(SoftLeafMaterial{source_depth:Vec4::new(inv_fade,eye_at_zero,eye_at_one,0.),leaf,depth})
}
fn source_inv_fade()->Option<f32>{
    let value:serde_json::Value=serde_json::from_str(include_str!("../assets/data/autumn_leaf_passes.json")).ok()?;
    let inv=value.get("leafs_orange")?.get("inv_fade")?.as_f64()? as f32;
    (inv.is_finite()&&inv>=0.).then_some(inv)
}
pub(crate) struct LeafDepthPlugin;
impl Plugin for LeafDepthPlugin {
    fn build(&self,app:&mut App){
        app.add_plugins((ExtractComponentPlugin::<LeafDepthCapture>::default(),
            Material2dPlugin::<SoftLeafMaterial>::default()));
        let Some(render)=app.get_sub_app_mut(RenderApp)else{return;};
        render.add_systems(Render,prepare_copyable_depth.in_set(RenderSet::PrepareResources)
            .after(prepare_core_2d_depth_textures))
            .add_render_graph_node::<ViewNodeRunner<CopyLeafDepthNode>>(Core2d,CopyLeafDepth)
            .add_render_graph_edges(Core2d,(Node2d::MainOpaquePass,CopyLeafDepth,Node2d::MainTransparentPass));
    }
    fn finish(&self,app:&mut App){
        let Some(server)=app.world().get_resource::<AssetServer>()else{return;};
        let shader=server.load("shaders/autumn_leaf_depth_resolve.wgsl");
        if let Some(render)=app.get_sub_app_mut(RenderApp){
            create_resolve_pipeline(render.world_mut(),shader);
        }
    }
}
#[cfg(test)]
mod tests{
    use super::*;
    #[test]fn source_depth_fade_endpoints(){
        let inv=source_inv_fade().expect("verified original legacy _InvFade");
        let fade=|scene:f32,particle:f32|((scene-particle)*inv).clamp(0.,1.);
        assert_eq!(fade(1.,2.),0.);
        assert_eq!(fade(2.,2.),0.);
        if inv>0.{assert!((fade(2.+0.5/inv,2.)-0.5).abs()<0.0001);assert_eq!(fade(2.+2./inv,2.),1.);}
    }
    #[test]fn reject_unproven_camera_and_nonlegacy_shader(){
        let make=|name,soft,verified,far,near|original_material(name,soft,verified,far,near,Handle::default(),Handle::default());
        assert!(make("leafs_red",true,true,10.,1.).is_none());
        assert!(make("leafs_orange",false,true,10.,1.).is_none());
        assert!(make("leafs_orange",true,false,10.,1.).is_none());
        assert!(make("leafs_orange",true,true,1.,10.).is_none());
        assert!(make("leafs_orange",true,true,10.,1.).is_some());
    }
}
''',encoding="utf-8")

# The runtime mesh bridge keeps the original unprojected leaf texture and
# exact mesh triangles, instead of drawing the baked rectangular projection.
# Source pixel identity is required before switching an existing arena slot.
from PIL import Image
runtime_leaf_bindings=[]
runtime_manifest=load(D/"live_arenas_autumn_full.json")["autumn"]
for e in leaves:
    original=next(o for o in arena["objects"] if (o["layer"],o["index"])==(e["layer"],e["index"]))
    current=next(o for o in runtime_manifest["objects"] if (o["layer"],o["index"])==(e["layer"],e["index"]))
    try:
        assert sha(R/"assets"/e["file"])==e["sha256"]
        with Image.open(R/"assets"/e["file"]) as raw:
            source_image=raw.convert("RGBA")
        with Image.open(R/"assets"/original["file"]) as raw:
            original_image=raw.convert("RGBA")
        frames=original.get("frames",[])
        if frames:
            if len(frames)!=1:raise ValueError("ambiguous leaf atlas frame")
            original_image=original_image.crop(tuple(frames[0]))
        if original_image.size!=source_image.size or original_image.tobytes()!=source_image.tobytes():
            raise ValueError("source emitter texture mismatch")
        current_frames=current.get("frames",[])
        if len(current_frames)>1:raise ValueError("ambiguous runtime leaf frame")
        runtime_leaf_bindings.append({"name":e["name"],"file":current["file"],
            "frame":current_frames[0] if current_frames else None,
            "original_file":e["file"],"source_sha256":e["sha256"]})
    except (ValueError,AssertionError,KeyError,TypeError,OSError) as exc:
        print("AUTUMN_LEAF_BINDING_UNRESOLVED:",e["name"],str(exc),flush=True)
save(D/"autumn_leaf_runtime_bindings.json",runtime_leaf_bindings)

p=R/"src/autumn_leaf_depth.rs"
s=p.read_text(encoding="utf-8")
s+=r'''
// The arena still updates the same pooled Sprite slots and 60-Hz particle
// state. A child mesh replaces only a proven leaf slot's visual output.
// The ordinary original shader uses its white texture tint; the orange
// legacy shader switches to depth material only with a verified capture.
use bevy::render::mesh::Indices;
use bevy::transform::TransformSystem;
use serde::Deserialize;
use std::collections::{HashMap,HashSet};

#[derive(Deserialize)]
struct MeshSource {
    vertices:Vec<[f32;3]>,
    uv0:Vec<[f32;2]>,
    colors:Vec<Vec<f32>>,
    triangles:Vec<Vec<[u32;3]>>,
}
#[derive(Deserialize)]
struct MeshSourceFile {status:String,mesh:Option<MeshSource>}
#[derive(Deserialize)]
struct SourceBinding {
    name:String,file:String,frame:Option<[f32;4]>,original_file:String,
}
struct DrawBinding {
    name:String,image:Handle<Image>,rect:Option<Rect>,
    original:Handle<Image>,normal:Handle<ColorMaterial>,
}
struct MeshGeometry {
    mesh:Handle<Mesh>,extent:Vec2,center:Vec2,adapter_baked:bool,
}
fn build_source_mesh(source:&MeshSourceFile,meshes:&mut Assets<Mesh>)->Option<MeshGeometry>{
    let m=source.mesh.as_ref()?;
    if m.vertices.len()<3||m.vertices.len()!=m.uv0.len()||m.triangles.len()!=1||
        (!m.colors.is_empty()&&(m.colors.len()!=m.vertices.len()||
         m.colors.iter().any(|c|c.iter().any(|x|!x.is_finite()||(*x-1.).abs()>1e-6)))){return None;}
    if m.vertices.iter().flatten().any(|x|!x.is_finite())||
        m.uv0.iter().flatten().any(|x|!x.is_finite()||*x< -1e-6||*x>1.+1e-6){return None;}
    let first=Vec3::from_array(m.vertices[0]);
    let (mut lo,mut hi)=(first,first);
    for v in &m.vertices{let v=Vec3::from_array(*v);lo=lo.min(v);hi=hi.max(v);}
    let extent=(hi-lo).truncate();
    if (hi.z-lo.z).abs()>1e-6||extent.min_element()<=0.{return None;}
    let c=(lo+hi)*0.5;
    let positions:Vec<[f32;3]>=m.vertices.iter().map(|v|[v[0]-c.x,c.y-v[1],v[2]-c.z]).collect();
    let uv:Vec<[f32;2]>=m.uv0.iter().map(|v|[v[0],1.-v[1]]).collect();
    let indices:Vec<u32>=m.triangles[0].iter().flat_map(|t|[t[0],t[2],t[1]]).collect();
    if indices.is_empty()||indices.iter().any(|i|*i as usize>=positions.len()){return None;}
    let mesh=Mesh::new(PrimitiveTopology::TriangleList,RenderAssetUsages::default())
        .with_inserted_attribute(Mesh::ATTRIBUTE_POSITION,positions)
        .with_inserted_attribute(Mesh::ATTRIBUTE_UV_0,uv)
        .with_inserted_indices(Indices::U32(indices));
    Some(MeshGeometry{mesh:meshes.add(mesh),extent,center:Vec2::new(c.x,-c.y),
        adapter_baked:matches!(source.status.as_str(),"source_quad_adapter"|"source_planar_mesh_adapter")})
}
#[derive(Resource,Default)]
struct SourceDrawState {
    initialized:bool,geometry:Option<MeshGeometry>,bindings:Vec<DrawBinding>,
    children:HashMap<Entity,Entity>,
    soft:HashMap<(AssetId<Image>,AssetId<Image>,u32,u32),Handle<SoftLeafMaterial>>,
}
#[derive(Component)]
struct SourceLeafVisual;

/// The requested effect is enabled for autumn practice only. The original
/// mobile red shader has no soft variant, so its rendering stays unchanged.
fn autumn_practice(session:&crate::campaign::Session)->bool{
    session.battle_visible()&&session.training&&session.stage.is_none()&&
        session.arena.as_deref().is_none_or(|id|matches!(id,"dojo"|"autumn"))
}
fn eye_depth_endpoints(near:f32,far:f32)->Option<(f32,f32)>{
    // Bevy's orthographic projection uses reversed device depth:
    // z=0 maps to the far plane, z=1 to the near plane.
    (near.is_finite()&&far.is_finite()&&far>near).then_some((far,near))
}

/// Create the real GPU depth-copy target when entering autumn practice,
/// recreate on resize, and remove it when exiting. No preview-camera or
/// shop resources are modified. Existing multisample settings are preserved.
fn activate_leaf_depth(
    mut commands:Commands,session:Res<crate::campaign::Session>,
    mut images:ResMut<Assets<Image>>,
    cameras:Query<(Entity,&Camera,&Projection,&Msaa,Option<&LeafDepthCapture>),
        (With<Camera2d>,Without<crate::menu_preview::PreviewCamera>)>,
){
    let active=autumn_practice(&session);
    let unique=cameras.iter().filter(|(_,c,_,_,_)|c.is_active&&c.viewport.is_none()).count()==1;
    for (entity,camera,projection,_msaa,previous) in &cameras{
        let desired=if active&&unique&&camera.is_active&&camera.viewport.is_none(){
            match (camera.physical_target_size(),projection){
                (Some(size),Projection::Orthographic(p)) if size.x>0&&size.y>0=>
                    eye_depth_endpoints(p.near,p.far).map(|(far,near)|(size,far,near)),
                _=>None,
            }
        }else{None};
        let Some((size,far,near))=desired else{
            if previous.is_some(){commands.entity(entity).remove::<LeafDepthCapture>();}
            continue;
        };
        if let Some(old)=previous{
            if old.size==size&&old.eye_at_zero==far&&old.eye_at_one==near&&old.runtime_soft&&old.camera_verified{
                continue;
            }
        }
        let image=match previous.filter(|old|old.size==size){
            Some(old)=>old.image.clone(),
            None=>match allocate_depth_copy(size,&mut images){Some(h)=>h,None=>continue},
        };
        commands.entity(entity).insert(LeafDepthCapture{image,size,eye_at_zero:far,eye_at_one:near,
            runtime_soft:true,camera_verified:true});
    }
}
fn sync_leaf_meshes(
    mut commands:Commands,session:Res<crate::campaign::Session>,server:Res<AssetServer>,
    mut meshes:ResMut<Assets<Mesh>>,mut normal:ResMut<Assets<ColorMaterial>>,
    mut soft_materials:ResMut<Assets<SoftLeafMaterial>>,mut state:ResMut<SourceDrawState>,
    captures:Query<(&LeafDepthCapture,&Camera,&Msaa),(With<Camera2d>,Without<crate::menu_preview::PreviewCamera>)>,
    mut sprites:Query<(Entity,&mut Sprite,&Visibility),Without<SourceLeafVisual>>,
    mut children:Query<(&mut Transform,&mut Visibility),With<SourceLeafVisual>>,
){
    if !state.initialized{
        state.initialized=true;
        let source:MeshSourceFile=serde_json::from_str(include_str!("../assets/data/autumn_leaf_mesh.json")).expect("original mesh");
        state.geometry=build_source_mesh(&source,&mut meshes);
        let bindings:Vec<SourceBinding>=serde_json::from_str(include_str!("../assets/data/autumn_leaf_runtime_bindings.json")).expect("original leaf bindings");
        for b in bindings{
            let original:Handle<Image>=server.load(b.original_file);
            let image=server.load(b.file);
            let rect=b.frame.map(|r|Rect::new(r[0],r[1],r[2],r[3]));
            let mat=normal.add(ColorMaterial{texture:Some(original.clone()),alpha_mode:AlphaMode2d::Blend,..default()});
            state.bindings.push(DrawBinding{name:b.name,image,rect,original,normal:mat});
        }
    }
    let mut active=HashSet::new();
    if autumn_practice(&session)&&state.geometry.is_some(){
        // A single active full-target orthographic camera is required.
        // MSAA depth resolves separately without changing camera AA.
        let capture=captures.single().ok().filter(|(c,cam,_)|c.runtime_soft&&c.camera_verified&&cam.is_active&&cam.viewport.is_none()&&cam.physical_target_size()==Some(c.size));
        state.soft.retain(|(_,depth_id,_,_),_|capture.is_some_and(|(c,_,_)|c.image.id()==*depth_id));
        for (entity,mut sprite,vis) in &mut sprites{
            if *vis==Visibility::Hidden{continue;}
            let mut candidates=state.bindings.iter().filter(|b|b.image==sprite.image&&
                (b.rect==sprite.rect||b.rect.is_none()));
            let Some(b)=candidates.next()else{continue;};
            // Repeated red/orange emitters may share exactly the same texture.
            // Reject a disagreement about original texture or shader identity.
            let legacy=b.name.starts_with("leafs_orange");
            if candidates.any(|other|other.original!=b.original||other.name.starts_with("leafs_orange")!=legacy){continue;}
            let Some(size)=sprite.custom_size else{continue;};
            let g=state.geometry.as_ref().unwrap();
            let scale=if g.adapter_baked{size.x/g.extent.x}else{size.x};
            if !scale.is_finite()||scale<=0.{continue;}
            let local=Transform::from_translation(if g.adapter_baked{Vec3::ZERO}else{(g.center*scale).extend(0.)})
                .with_scale(Vec3::splat(scale));
            let (mesh,name,texture,normal_handle)=(g.mesh.clone(),b.name.clone(),b.original.clone(),b.normal.clone());
            // Do not suppress the old visual while the original texture loads.
            if !server.is_loaded_with_dependencies(texture.id()){continue;}
            let soft_handle=capture.and_then(|(c,_,_)|{
                let key=(texture.id(),c.image.id(),c.eye_at_zero.to_bits(),c.eye_at_one.to_bits());
                if !legacy{return None;}
                if let Some(h)=state.soft.get(&key){return Some(h.clone());}
                let material=original_material(&name,c.runtime_soft,c.camera_verified,c.eye_at_zero,c.eye_at_one,texture.clone(),c.image.clone())?;
                let h=soft_materials.add(material);state.soft.insert(key,h.clone());Some(h)
            });
            active.insert(entity);
            let child=if let Some(&child)=state.children.get(&entity){
                if let Ok((mut tr,mut visibility))=children.get_mut(child){*tr=local;*visibility=Visibility::Inherited;child}
                else{
                    let child=commands.spawn((SourceLeafVisual,Mesh2d(mesh.clone()),local,Visibility::Inherited,ChildOf(entity))).id();
                    state.children.insert(entity,child);child
                }
            }else{
                let child=commands.spawn((SourceLeafVisual,Mesh2d(mesh),local,Visibility::Inherited,ChildOf(entity))).id();
                state.children.insert(entity,child);child
            };
            let mut ec=commands.entity(child);
            if let Some(h)=soft_handle{ec.remove::<MeshMaterial2d<ColorMaterial>>();ec.insert(MeshMaterial2d(h));}
            else{ec.remove::<MeshMaterial2d<SoftLeafMaterial>>();ec.insert(MeshMaterial2d(normal_handle));}
            // The simulation still owns Sprite, size, transform and visibility.
            // Only its duplicate visual is suppressed for this frame.
            sprite.color=Color::NONE;
        }
    }
    state.children.retain(|entity,child|{
        if active.contains(entity){true}else{
            if let Ok((_,mut sprite,_))=sprites.get_mut(*entity){
                if sprite.color==Color::NONE{sprite.color=Color::WHITE;}
            }
            if children.get_mut(*child).is_ok(){commands.entity(*child).despawn();}
            false
        }
    });
}
#[cfg(test)]
mod mesh_binding_tests{
    use super::*;
    #[test]fn reversed_orthographic_depth_endpoints(){
        assert_eq!(eye_depth_endpoints(0.1,100.),Some((100.,0.1)));
        assert_eq!(eye_depth_endpoints(-1000.,1000.),Some((1000.,-1000.)));
        assert!(eye_depth_endpoints(2.,2.).is_none());
        assert!(eye_depth_endpoints(f32::NAN,100.).is_none());
    }
    #[test]fn decoded_mesh_keeps_indices_and_reflected_uv(){
        let src=MeshSourceFile{status:"geometry_decoded_projection_unsupported".into(),mesh:Some(MeshSource{
            vertices:vec![[0.,0.,0.],[2.,0.,0.],[0.,1.,0.]],uv0:vec![[0.,0.],[1.,0.],[0.,1.]],
            colors:vec![],triangles:vec![vec![[0,1,2]]]})};
        let mut meshes=Assets::<Mesh>::default();
        let geometry=build_source_mesh(&src,&mut meshes).unwrap();
        assert_eq!(geometry.extent,Vec2::new(2.,1.));
        assert_eq!(geometry.center,Vec2::new(1.,-0.5));
        assert!(!geometry.adapter_baked);
        let mesh=meshes.get(&geometry.mesh).unwrap();
        assert_eq!(mesh.indices().unwrap().iter().collect::<Vec<_>>(),vec![0,2,1]);
    }
}
'''
# Register after the existing Update-based arena render, but before transform
# propagation and visibility extraction. Other scenes retain their sprites.
s=replace(s,"app.add_plugins((ExtractComponentPlugin::<LeafDepthCapture>::default(),",
    "app.init_resource::<SourceDrawState>()\n            .add_systems(PostUpdate,(activate_leaf_depth,sync_leaf_meshes).chain().before(TransformSystem::TransformPropagate));\n        app.add_plugins((ExtractComponentPlugin::<LeafDepthCapture>::default(),")
p.write_text(s,encoding="utf-8")


# UI has independent screen-space depth. Never reuse the 512-pixel actor
# preview texture or the battle camera's sort depth for the Home leaf effect.
(R/"assets/shaders/autumn_home_leaf_soft.wgsl").write_text(r'''
#import bevy_ui::ui_vertex_output::UiVertexOutput
@group(1) @binding(0) var<uniform> source_depth: vec4<f32>;
@group(1) @binding(1) var leaf_texture: texture_2d<f32>;
@group(1) @binding(2) var leaf_sampler: sampler;
@group(1) @binding(3) var camera_depth: texture_depth_2d;
@group(1) @binding(4) var<uniform> uv_flags: vec4<f32>;
@fragment
fn fragment(input:UiVertexOutput)->@location(0) vec4<f32>{
    let uv=mix(input.uv,vec2<f32>(1.0)-input.uv,uv_flags.xy);
    var color=textureSample(leaf_texture,leaf_sampler,uv);
    let pixel=vec2<i32>(input.position.xy);
    let extent=vec2<i32>(textureDimensions(camera_depth));
    if any(pixel<vec2<i32>(0))||any(pixel>=extent){return color;}
    let scene_z=textureLoad(camera_depth,pixel,0);
    let scene_eye=mix(source_depth.y,source_depth.z,scene_z);
    // The UI's stack index is not physical eye depth. The actual source
    // particle eye depth is supplied by the depth-scene producer.
    color.a*=clamp((scene_eye-source_depth.w)*source_depth.x,0.0,1.0);
    return color;
}
''',encoding="utf-8")

# Recover source scene/camera identity and the available serialized opaque
# renderer references. Do not equate an opaque PNG with a ZWrite shader.
home_scene_evidence=[]
home_renderer_evidence=[]
for source_scene in graph["scenes"]:
    home_nodes=[n for n in source_scene["nodes"] if any(
        "dojo" in (c.get("script") or "").lower() for c in n["components"])]
    if not home_nodes:continue
    home_scene_evidence.append({"source":source_scene["source"],
        "dojo_nodes":[{"name":n["name"],"path_id":n["path_id"]} for n in home_nodes],
        "cameras":[{"node":n["name"],"node_path_id":n["path_id"],"component":c}
          for n in source_scene["nodes"] for c in n["components"] if c["class_id"]==20]})
    for n in source_scene["nodes"]:
        for c in n["components"]:
            if c["class_id"] in (23,137,212,33):
                home_renderer_evidence.append({"source":source_scene["source"],"node":n["name"],
                    "node_path_id":n["path_id"],"component":c})
home_depth_evidence={
    "scene_candidates":home_scene_evidence,"renderer_references":home_renderer_evidence,
    "camera_candidates":camera_depth_candidates,"source_shader_inv_fade":material_passes["leafs_orange"]["inv_fade"],
    "opaque_draw_list_verified":False,"source_particle_eye_depth_verified":False,
    "reason":"serialized renderer references alone do not prove native runtime material ZWrite, parent Z, or eye-space conversion"}
save(D/"autumn_home_depth_evidence.json",home_depth_evidence)
print("AUTUMN_HOME_DEPTH_EVIDENCE:",json.dumps({"scene_candidates":home_scene_evidence,
    "renderer_count":len(home_renderer_evidence),"renderer_sample":home_renderer_evidence[:24],
    "opaque_draw_list_verified":False},ensure_ascii=True,sort_keys=True,default=str),flush=True)

p=R/"src/autumn_leaf_depth.rs";s=p.read_text(encoding="utf-8")
s+=r'''
// The Home UI material is bound to the existing ImageNode entity, preserving
// clipping, rotation, stack ordering and the fixed tick particle scheduler.
use bevy::ui::{MaterialNode,UiMaterial,UiMaterialPlugin};
#[derive(Asset,TypePath,AsBindGroup,Debug,Clone)]
pub(crate) struct HomeSoftLeafMaterial{
    #[uniform(0)] source_depth:Vec4,
    #[texture(1)] #[sampler(2)] leaf:Handle<Image>,
    #[texture(3,sample_type="depth")] depth:Handle<Image>,
    #[uniform(4)] uv_flags:Vec4,
}
impl UiMaterial for HomeSoftLeafMaterial{
    fn fragment_shader()->ShaderRef{"shaders/autumn_home_leaf_soft.wgsl".into()}
}

/// A separate depth producer may publish only the actual full-screen opaque
/// depth of the Home scene. This contract intentionally rejects the preview
/// actor camera, synthetic stack indices, and incomplete source material data.
#[derive(Resource,Default)]
pub(crate) struct HomeDepthFrame{
    pub capture:Option<LeafDepthCapture>,
    pub source_opaque_verified:bool,
    pub source_eye_units_verified:bool,
    pub particle_eye:HashMap<(usize,usize,usize),f32>,
}
fn home_material_parameters(frame:&HomeDepthFrame,key:(usize,usize,usize),size:UVec2)->Option<(Vec4,Handle<Image>)>{
    if !frame.source_opaque_verified||!frame.source_eye_units_verified||size.x==0||size.y==0||
        !matches!((key.0,key.1),(0,2)|(1,2)){return None;}
    let capture=frame.capture.as_ref()?;
    if !capture.runtime_soft||!capture.camera_verified||capture.size!=size||
       !capture.eye_at_zero.is_finite()||!capture.eye_at_one.is_finite()||
       capture.eye_at_zero<=capture.eye_at_one{return None;}
    let eye=*frame.particle_eye.get(&key)?;
    if !eye.is_finite(){return None;}
    Some((Vec4::new(source_inv_fade()?,capture.eye_at_zero,capture.eye_at_one,eye),capture.image.clone()))
}
fn sync_home_leaf_material(
    mut commands:Commands,session:Res<crate::campaign::Session>,
    frame:Res<HomeDepthFrame>,mut materials:ResMut<Assets<HomeSoftLeafMaterial>>,
    windows:Query<&Window,With<bevy::window::PrimaryWindow>>,
    mut leaves:Query<(Entity,&crate::original_dojo::DojoLeaf,&mut ImageNode,&Visibility,
        Option<&MaterialNode<HomeSoftLeafMaterial>>)>,
){
    let size=windows.single().ok().map_or(UVec2::ZERO,|w|UVec2::new(w.physical_width(),w.physical_height()));
    for (entity,leaf,mut image,visibility,existing) in &mut leaves{
        let params=if session.screen==crate::campaign::Screen::Home&&*visibility!=Visibility::Hidden{
            home_material_parameters(&frame,leaf.source_slot(),size)
        }else{None};
        let Some((source_depth,depth))=params else{
            if existing.is_some(){
                commands.entity(entity).remove::<MaterialNode<HomeSoftLeafMaterial>>();
                // Original particle tint is verified constant white.
                image.color=Color::WHITE;
            }
            continue;
        };
        let material=HomeSoftLeafMaterial{source_depth,depth,leaf:image.image.clone(),
            uv_flags:Vec4::new(if image.flip_x{1.}else{0.},if image.flip_y{1.}else{0.},0.,0.)};
        if let Some(old)=existing{
            if let Some(target)=materials.get_mut(&old.0){*target=material;}
            else{commands.entity(entity).insert(MaterialNode(materials.add(material)));}
        }else{commands.entity(entity).insert(MaterialNode(materials.add(material)));}
        // Avoid drawing both the ordinary UI image and the source material.
        image.color=Color::NONE;
    }
}
#[cfg(test)]mod home_depth_tests{
    use super::*;
    #[test]fn no_home_material_from_unverified_depth(){
        let mut frame=HomeDepthFrame::default();
        frame.capture=Some(LeafDepthCapture{image:Handle::default(),size:UVec2::new(1920,1080),
            eye_at_zero:100.,eye_at_one:0.1,runtime_soft:true,camera_verified:true});
        frame.particle_eye.insert((0,2,0),10.);
        let size=UVec2::new(1920,1080);
        assert!(home_material_parameters(&frame,(0,2,0),size).is_none());
        frame.source_opaque_verified=true;frame.source_eye_units_verified=true;
        assert!(home_material_parameters(&frame,(0,2,0),size).is_some());
        assert!(home_material_parameters(&frame,(0,1,0),size).is_none());
        assert!(home_material_parameters(&frame,(0,2,0),UVec2::new(1280,720)).is_none());
        assert!(home_material_parameters(&frame,(0,2,1),size).is_none());
    }
}
'''
s=replace(s,"app.init_resource::<SourceDrawState>()",
    "app.init_resource::<SourceDrawState>().init_resource::<HomeDepthFrame>()")
s=replace(s,"(activate_leaf_depth,sync_leaf_meshes).chain().before(TransformSystem::TransformPropagate)",
    "(activate_leaf_depth,sync_leaf_meshes,sync_home_leaf_material).chain().before(TransformSystem::TransformPropagate)")
s=replace(s,"Material2dPlugin::<SoftLeafMaterial>::default()));",
    "Material2dPlugin::<SoftLeafMaterial>::default(),UiMaterialPlugin::<HomeSoftLeafMaterial>::default()));")
p.write_text(s,encoding="utf-8")
p=R/"src/original_dojo.rs";s=p.read_text(encoding="utf-8")
s+="\nimpl DojoLeaf{pub(crate) fn source_slot(&self)->(usize,usize,usize){(self.layer,self.index,self.slot)}}\n"
p.write_text(s,encoding="utf-8")


# Recover shader state and material-to-atlas PPtrs directly from ZONE_2.
# Texture identity is evidence for a candidate, not proof of runtime material
# assignment. Transparent render queues do not enter Unity's camera depth
# pass merely because a PNG contains opaque pixels.
scene_art=load(R/"analysis/original_autumn_dojo_report.json")
depth_art_rows=[]
depth_art_errors=[]
try:
    import UnityPy
    with zipfile.ZipFile(apk) as z:
        zone_blob=z.read(scene_art["bundle"])
    assert hashlib.sha256(zone_blob).hexdigest()==scene_art["bundle_sha256"]
    env=UnityPy.load(zone_blob)
    local={}
    for obj in env.objects:
        if obj.type.name in ("Material","Shader","Texture2D","Sprite"):
            local[(obj.assets_file.name,obj.path_id)]=obj
    shader_cache={}
    art_by_texture={}
    for key,art in scene_art["sprites"].items():
        if isinstance(art.get("texture_path_id"),int) and art.get("cab"):
            art_by_texture.setdefault((art["cab"].rsplit("/",1)[-1],art["texture_path_id"]),[]).append(key)
    for (cab,pid),obj in local.items():
        if obj.type.name!="Material":continue
        try:
            q=obj.read_typetree()
            texs=q.get("m_SavedProperties",{}).get("m_TexEnvs",[])
            for prop,envprop in as_pairs(texs):
                if not isinstance(envprop,dict):continue
                pointer=pptr_pair(envprop.get("m_Texture"))
                if not pointer or pointer[0]!=0:continue
                art_keys=art_by_texture.get((cab.rsplit("/",1)[-1],pointer[1]),[])
                if not art_keys:continue
                sp=pptr_pair(q.get("m_Shader"))
                shader=None
                # Resolve only a local PPtr. External file IDs are retained
                # for the next exact dependency lookup, not guessed by name.
                if sp and sp[0]==0:
                    sk=(cab,sp[1]);shader_obj=local.get(sk)
                    if shader_obj and shader_obj.type.name=="Shader":
                        if sk not in shader_cache:
                            shader_cache[sk]={"sha256":hashlib.sha256(shader_obj.get_raw_data()).hexdigest(),
                                **shader_depth_state(shader_obj.read_typetree())}
                        shader=shader_cache[sk]
                depth_art_rows.append({"cab":cab,"material_path_id":pid,
                    "material_name":q.get("m_Name"),"material_sha256":hashlib.sha256(obj.get_raw_data()).hexdigest(),
                    "texture_property":prop,"texture_pptr":pointer,"art_candidates":art_keys,
                    "shader_pptr":sp,"shader_state":shader,
                    "runtime_assignment_verified":False})
        except Exception as exc:
            depth_art_errors.append({"cab":cab,"path_id":pid,"error":str(exc)})
except Exception as exc:
    depth_art_errors.append({"stage":"ZONE_2 depth state extraction","error":str(exc)})

# The original pictures are created dynamically; ZONE_2 contains their
# Sprite/atlas data but no proven assigned Material. Resolve the exact
# serialized shader objects already referenced by the retained material
# catalog, including source files outside ZONE_2. Never infer ZWrite from
# the opacity of a texture or the shader's human-readable name.
material_state_rows=[]
material_state_errors=[]
shader_state_cache={}
# Use exact atlas names and the extracted source material/shader identities
# for candidates. Generic sprite shaders are included as candidates for
# runtime-created materials, not as verified assignments.
atlas_keys={m.get("texture") for m in scene_art["sprites"].values() if m.get("texture")}
picture_names={key.rsplit(".",1)[-1] for key in scene_art["sprites"]}
def catalog_material_candidate(row):
    name=row.get("name","")
    shader=row.get("shader_object") or {}
    shader_name=str(shader.get("name","")).lower()
    texs=row.get("textures",{})
    references=json.dumps(texs,ensure_ascii=False,default=str)
    reasons=[]
    if name in picture_names or name in atlas_keys:reasons.append("exact original picture/atlas name")
    if any(n in references for n in atlas_keys):reasons.append("atlas reference in source catalog")
    if name in ("leafs_red","leafs_orange"):reasons.append("verified leaf material")
    if any(k in shader_name for k in ("sprite","unlit","transparent","mobile/particles","particles/alpha")):
        reasons.append("candidate runtime picture/particle shader family")
    return reasons


# Unity 2022 serialized ShaderState stores zWrite/zTest (lowercase z).
# CameraDepthTexture requires an opaque queue and a suitable shadow caster
# pass; a transparent forward pass is not equivalent to a camera-depth pass.
assert render_queue("Transparent",-1)==3000
assert render_queue("Geometry+25",-1)==2025
assert render_queue("Transparent",2000)==2000
assert state_value({"literal":0.,"property":""},{},{})==0.
assert state_value({"literal":0.,"property":"_ZWrite"},{"_ZWrite":1.},{})==1.
assert state_value({"literal":0.,"property":"_ZWrite"},{},{}) is None

selected_materials=[(row,catalog_material_candidate(row)) for row in material_source]
selected_materials=[(row,reasons) for row,reasons in selected_materials if reasons and row.get("shader_object")]
# Decode each original serialized file only once per group. Keep references
# keyed by file and path ID, never by a non-unique shader name.
material_groups={}
shader_groups={}
for row,reasons in selected_materials:
    if isinstance(row.get("source"),str):
        material_groups.setdefault(row["source"],[]).append((row,reasons))
    sh=row["shader_object"]
    if isinstance(sh.get("source"),str):
        shader_groups.setdefault(sh["source"],{})[sh.get("path_id")]=sh
with zipfile.ZipFile(apk) as z:
    for entry,by_id in shader_groups.items():
        try:
            blob=z.read(entry)
            env=UnityPy.load(blob)
            for obj in env.objects:
                if obj.type.name!="Shader" or obj.path_id not in by_id:continue
                sh=by_id[obj.path_id]
                raw=obj.get_raw_data()
                if hashlib.sha256(raw).hexdigest()!=sh["sha256"]:continue
                q=obj.read_typetree()
                shader_state_cache[(entry,obj.path_id,sh["sha256"])]=source_pass_state(q)
        except Exception as exc:
            material_state_errors.append({"kind":"shader","entry":entry,"error":str(exc)})
    for entry,items in material_groups.items():
        try:
            blob=z.read(entry)
            env=UnityPy.load(blob)
            by_id={}
            for obj in env.objects:
                if obj.type.name=="Material":by_id.setdefault(obj.path_id,[]).append(obj)
            for row,reasons in items:
                try:
                    options=[obj for obj in by_id.get(row["path_id"],[])
                        if hashlib.sha256(obj.get_raw_data()).hexdigest()==row["sha256"]]
                    if len(options)!=1:raise ValueError("material identity unresolved")
                    obj=options[0]
                    q=obj.read_typetree()
                    sh=row["shader_object"]
                    floats=as_pairs(q.get("m_SavedProperties",{}).get("m_Floats",[]))
                    ints=as_pairs(q.get("m_SavedProperties",{}).get("m_Ints",[]))
                    state=shader_state_cache.get((sh.get("source"),sh.get("path_id"),sh.get("sha256")))
                    pass_policy=source_camera_depth_policy(state,q.get("m_CustomRenderQueue"),dict(floats),dict(ints),
                        q.get("disabledShaderPasses",q.get("m_DisabledShaderPasses")) or [])
                    material_state_rows.append({"material":row["name"],"source":entry,
                        "path_id":row["path_id"],"sha256":row["sha256"],"reasons":reasons,
                        "shader":sh,"serialized_shader_pptr":q.get("m_Shader"),
                        "custom_render_queue":q.get("m_CustomRenderQueue"),
                        "string_tag_map":q.get("stringTagMap",q.get("m_StringTagMap")),
                        "disabled_passes":q.get("disabledShaderPasses",q.get("m_DisabledShaderPasses")),
                        "valid_keywords":q.get("m_ValidKeywords"),
                        "float_properties":dict(floats),"int_properties":dict(ints),
                        "shader_state":state,"camera_depth_policy":pass_policy,"runtime_assignment_verified":False})
                except Exception as exc:
                    material_state_errors.append({"kind":"material","entry":entry,
                        "path_id":row.get("path_id"),"error":str(exc)})
        except Exception as exc:
            material_state_errors.append({"kind":"material_file","entry":entry,"error":str(exc)})
# Keep this exact source audit separate from the current port depth choice.
material_state_audit=json.loads(json.dumps({"materials":material_state_rows,
    "errors":material_state_errors,"selected_material_count":len(selected_materials),
    "resolved_shader_count":len(shader_state_cache),
    "runtime_assignment_verified":False},default=str))
save(R/"analysis/autumn_home_material_state.json",material_state_audit)
print("AUTUMN_HOME_MATERIAL_STATE:",json.dumps({"selected":len(selected_materials),
    "resolved_materials":len(material_state_rows),"resolved_shaders":len(shader_state_cache),
    "materials":[{"name":r["material"],"queue":r["custom_render_queue"],
        "shader":r["shader"].get("name"),"camera_depth_policy":r["camera_depth_policy"],"passes":[{"name":p["pass_name"],
            "zwrite":p["zwrite"],"ztest":p["ztest"],"queue":p["serialized_render_queue"],
            "tags":p["subshader_tags"]} for p in (r["shader_state"] or {}).get("passes",[])]}
       for r in material_state_rows[:24]],"errors":material_state_errors[:12]},sort_keys=True,default=str),flush=True)
home_depth_evidence["material_state_audit"]="analysis/autumn_home_material_state.json"

home_depth_evidence["art_material_depth_candidates"]=depth_art_rows
home_depth_evidence["art_material_depth_errors"]=depth_art_errors
home_depth_evidence["depth_rules"]={"camera_depth":"opaque/cutout source queue and matching shadow/depth pass",
    "transparent_sprite":"do not write depth by alpha coverage alone",
    "runtime_binding":"require exact native picture material assignment and camera transform"}
save(D/"autumn_home_depth_evidence.json",home_depth_evidence)
print("AUTUMN_HOME_ZWRITE_EVIDENCE:",json.dumps({"rows":depth_art_rows[:24],
    "row_count":len(depth_art_rows),"errors":depth_art_errors[:24]},sort_keys=True,default=str),flush=True)

# Separate GPU depth-only pass for verified Home opaque geometry. It consumes
# clip-space triangles from the source camera/geometry adapter, never UI stack
# indices. No unverified data is published by this patch.
(R/"assets/shaders/autumn_home_depth_only.wgsl").write_text(r'''
@vertex
fn vertex(@location(0) position:vec3<f32>)->@builtin(position) vec4<f32>{
    return vec4<f32>(position,1.0);
}
''',encoding="utf-8")
p=R/"src/autumn_leaf_depth.rs";s=p.read_text(encoding="utf-8")
s=replace(s,"#[derive(Resource,Default)]\npub(crate) struct HomeDepthFrame{",
    "#[derive(Resource,Default,Clone,bevy::render::extract_resource::ExtractResource)]\npub(crate) struct HomeDepthFrame{")
s=replace(s,"    pub particle_eye:HashMap<(usize,usize,usize),f32>,",
    "    pub particle_eye:HashMap<(usize,usize,usize),f32>,\n    pub opaque_clip_triangles:Vec<[f32;3]>,")
s=replace(s,"app.add_plugins((ExtractComponentPlugin::<LeafDepthCapture>::default(),",
    "app.add_plugins((bevy::render::extract_resource::ExtractResourcePlugin::<HomeDepthFrame>::default(),ExtractComponentPlugin::<LeafDepthCapture>::default(),")
s=replace(s,".add_render_graph_edges(Core2d,(Node2d::MainOpaquePass,CopyLeafDepth,Node2d::MainTransparentPass));",
    ".add_render_graph_edges(Core2d,(Node2d::MainOpaquePass,CopyLeafDepth,Node2d::MainTransparentPass))\n            .add_render_graph_node::<ViewNodeRunner<HomeOpaqueDepthNode>>(Core2d,HomeOpaqueDepth)\n            .add_render_graph_edges(Core2d,(Node2d::MainOpaquePass,HomeOpaqueDepth,Node2d::MainTransparentPass));")
s=replace(s,'let shader=server.load("shaders/autumn_leaf_depth_resolve.wgsl");',
    'let shader=server.load("shaders/autumn_leaf_depth_resolve.wgsl");\n        let home_shader=server.load("shaders/autumn_home_depth_only.wgsl");')
s=replace(s,"create_resolve_pipeline(render.world_mut(),shader);",
    "create_resolve_pipeline(render.world_mut(),shader);\n            create_home_depth_pipeline(render.world_mut(),home_shader);")
s+=r'''
#[derive(Resource)]
struct HomeDepthPipeline(CachedRenderPipelineId);
fn create_home_depth_pipeline(world:&mut World,shader:Handle<Shader>){
    let id=world.resource::<PipelineCache>().queue_render_pipeline(RenderPipelineDescriptor{
        label:Some("autumn_home_opaque_depth".into()),layout:vec![],push_constant_ranges:vec![],
        vertex:VertexState{shader,shader_defs:vec![],entry_point:"vertex".into(),
            buffers:vec![VertexBufferLayout{array_stride:12,step_mode:VertexStepMode::Vertex,
                attributes:vec![VertexAttribute{format:VertexFormat::Float32x3,offset:0,shader_location:0}]}]},
        primitive:PrimitiveState::default(),
        depth_stencil:Some(DepthStencilState{format:CORE_2D_DEPTH_FORMAT,depth_write_enabled:true,
            depth_compare:CompareFunction::GreaterEqual,stencil:StencilState::default(),bias:DepthBiasState::default()}),
        multisample:MultisampleState::default(),fragment:None,zero_initialize_workgroup_memory:true,
    });
    world.insert_resource(HomeDepthPipeline(id));
}
fn valid_opaque_triangles(vertices:&[[f32;3]])->bool{
    vertices.len()%3==0&&vertices.len()<=3_000_000&&vertices.iter().all(|v|
        v.iter().all(|x|x.is_finite())&&(0. ..=1.).contains(&v[2]))
}
#[derive(Debug,Hash,PartialEq,Eq,Clone,RenderLabel)]
struct HomeOpaqueDepth;
#[derive(Default)]
struct HomeOpaqueDepthNode;
impl ViewNode for HomeOpaqueDepthNode{
    type ViewQuery=&'static ExtractedCamera;
    fn run<'w>(&self,_:&mut RenderGraphContext,ctx:&mut RenderContext<'w>,
        camera:QueryItem<'w,Self::ViewQuery>,world:&'w World)->Result<(),NodeRunError>{
        let Some(frame)=world.get_resource::<HomeDepthFrame>()else{return Ok(());};
        if !frame.source_opaque_verified||!frame.source_eye_units_verified||
            !valid_opaque_triangles(&frame.opaque_clip_triangles){return Ok(());}
        let Some(capture)=frame.capture.as_ref()else{return Ok(());};
        if !capture.runtime_soft||!capture.camera_verified||
            camera.physical_target_size!=Some(capture.size){return Ok(());}
        let images=world.resource::<RenderAssets<GpuImage>>();
        let Some(target)=images.get(&capture.image)else{return Ok(());};
        if target.texture_format!=CORE_2D_DEPTH_FORMAT||
            target.size.width!=capture.size.x||target.size.height!=capture.size.y||
            !target.texture.usage().contains(TextureUsages::RENDER_ATTACHMENT){return Ok(());}
        let Some(pipeline)=world.get_resource::<HomeDepthPipeline>()
            .and_then(|p|world.resource::<PipelineCache>().get_render_pipeline(p.0))else{return Ok(());};
        let vertices=&frame.opaque_clip_triangles;
        let buffer=if vertices.is_empty(){None}else{
            let bytes:Vec<u8>=vertices.iter().flat_map(|v|v.iter().flat_map(|f|f.to_le_bytes())).collect();
            Some(world.resource::<RenderDevice>().create_buffer_with_data(&BufferInitDescriptor{
                label:Some("autumn_home_source_opaque_triangles"),contents:&bytes,usage:BufferUsages::VERTEX,
            }))
        };
        let mut pass=ctx.command_encoder().begin_render_pass(&RenderPassDescriptor{
            label:Some("autumn_home_opaque_depth"),color_attachments:&[],
            depth_stencil_attachment:Some(RenderPassDepthStencilAttachment{
                view:&target.texture_view,depth_ops:Some(Operations{load:LoadOp::Clear(0.),store:StoreOp::Store}),stencil_ops:None,
            }),timestamp_writes:None,occlusion_query_set:None,
        });
        if let Some(buffer)=buffer.as_ref(){
            pass.set_pipeline(pipeline);
            pass.set_vertex_buffer(0,*buffer.slice(..));
            pass.draw(0..vertices.len() as u32,0..1);
        }
        Ok(())
    }
}
#[cfg(test)]mod home_opaque_geometry_tests{
    use super::*;
    #[test]fn only_finite_reversed_z_triangles(){
        assert!(valid_opaque_triangles(&[]));
        assert!(valid_opaque_triangles(&[[-1.,-1.,0.2],[1.,-1.,0.2],[0.,1.,0.2]]));
        assert!(!valid_opaque_triangles(&[[0.,0.,0.2]]));
        assert!(!valid_opaque_triangles(&[[0.,0.,-0.1];3]));
        assert!(!valid_opaque_triangles(&[[f32::NAN,0.,0.2];3]));
    }
}
'''
p.write_text(s,encoding="utf-8")


# Carry original per-object source identity into the live UI. The positions
# and dimensions are those already used by the existing authored Home scene,
# not a second independently scaled scenery approximation.
p=R/"src/original_dojo.rs";s=p.read_text(encoding="utf-8")
s=replace(s,"c.entity(e).insert(HomeLayer{rect:l.rect,layer});",
    "c.entity(e).insert((HomeLayer{rect:l.rect,layer},HomeDepthDecoration{layer:l.source_layer,index:l.source_index}));")
s+=r'''
#[derive(Component)]
pub(crate) struct HomeDepthDecoration{pub layer:usize,pub index:usize}
'''
p.write_text(s,encoding="utf-8")

# Recover exact native local depths and source picture references separately
# from the unresolved global camera-relative depth. Emit the latter only
# when its runtime assignment and native transform are actually proven.
home_depth_objects=[]
for li,layer in enumerate(ET.parse(xml).getroot().findall("Layer")):
    if li not in (0,1):continue
    zcursor=0.
    for index,obj in enumerate(layer):
        if obj.tag=="Image":
            # 0x317cbfc loads the current cursor; 0x317cc04 sets Z.
            # Only AFTER the assignment does 0x317cc14 add -0.01.
            picture_z=zcursor
            zcursor=f32(zcursor+picture_step)
            atlas_key=layer.get("Atlas","")+"."+obj.get("ClassName","")
            source_sprite=scene_art["sprites"].get(atlas_key)
            home_depth_objects.append({"layer":li,"index":index,"name":obj.get("ClassName"),
                "local_z":picture_z,"source_sprite":source_sprite,
                "material_candidates":[r["material_sha256"] for r in depth_art_rows
                    if atlas_key in r["art_candidates"]],
                "source_camera_eye":None,"opaque_quad_verified":False})
        elif obj.tag=="NewParticleEffect":
            zcursor=f32(zcursor+particle_step)
            zcursor=f32(zcursor+particle_step)
home_depth_manifest={"camera_eye_endpoints":None,"opaque_draw_list_verified":False,
    "objects":home_depth_objects,"particles":parent_rows,
    "limitations":["Native picture assignment uses the pre-increment cursor; layer constructor converts its signed integer Z argument to float; XML object identities are verified.",
      "Absolute layer transforms, runtime material assignment and per-particle eye depth are not yet proven."]}
save(D/"autumn_home_depth_source.json",home_depth_manifest)

# Export the original ARM64 constructor and picture/material setup branch
# targets, using the same verified ELF and virtual-address mapping. This
# evidence is needed to distinguish actual renderer creation from a name
# match in the serialized asset catalog.
with zipfile.ZipFile(apk) as z:
    elf=z.read("lib/arm64-v8a/libil2cpp.so")
assert hashlib.sha256(elf).hexdigest()==NATIVE_SHA
for region in game_quality_native_regions+game_quality_consumer_regions:
    assert hashlib.sha256(native_bytes(int(region["address"],16),region["length"],True)).hexdigest()==region["sha256"]
native_depth_calls=[]
for name,addr,size,digest in regions:
    if name not in ("FJBGJKLAEGA.NOHFANBIAJM.parent_particle","FJBGJKLAEGA.BJHHAGFEIMM.parent_picture","FJBGJKLAEGA.ctor.layer_transform",
        "BJAHDOHJIKI.ctor.scene_parent","FJBGJKLAEGA.IJGKAKEEFKM",
        "FJBGJKLAEGA.PCDGMOJPACE","FJBGJKLAEGA.HNGOMDIHAKJ"):continue
    raw=native_bytes(addr,size,True)
    assert hashlib.sha256(raw).hexdigest()==digest
    calls=[]
    for offset in range(0,len(raw),4):
        word=struct.unpack_from("<I",raw,offset)[0]
        if word&0xfc000000==0x94000000:
            imm=word&0x03ffffff
            if imm&0x02000000:imm-=0x04000000
            calls.append({"pc":hex(addr+offset),"target":hex(addr+offset+imm*4)})
    native_depth_calls.append({"method":name,"address":hex(addr),"sha256":digest,
        "instructions":raw.hex(),"direct_calls":calls})
# Verify the instruction order, not merely the stored constants.
assert native_bytes(0x317cbfc,4,True)==bytes.fromhex("602240bd") # LDR S0,[X19,#0x20]
assert native_bytes(0x317cc04,4,True)==bytes.fromhex("8ed10a94") # BL SetLocalPositionZ
assert native_bytes(0x317cc14,8,True)==bytes.fromhex("0028211e602200bd") # FADD / STR
assert native_bytes(0x317cd68,16,True)==bytes.fromhex("8202221ee003271ee103271ee1031faa") # SCVTF S2,W20; X=Y=0
# The constructor takes a signed integer layer-Z argument, not the UI
# stack position. Find its actual callers and the material-wrapper callers
# from the exact executable segment, with no synthetic addresses.
import numpy as np
depth_targets={
  0x317cc2c:"layer_constructor",
  0x317cad0:"picture_registration",
  0x317ce74:"particle_registration",
  0x318b634:"scene_parent_constructor",
}
depth_callers=[]
for segment in range(num):
    kind,flags,off,va,_,fs,_,_=struct.unpack_from("<IIQQQQQQ",elf,phoff+segment*entsize)
    if kind!=1 or not flags&1:continue
    for target,label in depth_targets.items():
        # BL imm26, signed PC-relative word displacement. A vectorized
        # comparison avoids walking each unrelated IL2CPP method in Python.
        for begin in range(0,fs-fs%4,4*1024*1024):
            length=min(4*1024*1024,fs-fs%4-begin)
            words=np.frombuffer(elf,dtype="<u4",count=length//4,offset=off+begin)
            hits=np.flatnonzero((words&0xfc000000)==0x94000000)
            raw=words[hits]&0x03ffffff
            delta=raw.astype(np.int64)
            delta=np.where(delta>=0x02000000,delta-0x04000000,delta)
            pcs=va+begin+hits.astype(np.int64)*4
            for pc in pcs[pcs+4*delta==target].tolist():
                lo=max(va,pc-96);hi=min(va+fs,pc+40)
                depth_callers.append({"callee":label,"target":hex(target),"pc":hex(pc),
                    "window_start":hex(lo),"instructions":native_bytes(lo,hi-lo,True).hex()})
depth_callers.sort(key=lambda r:(r["callee"],int(r["pc"],16)))
home_depth_evidence["native_layer_constructor"]={"z_argument":"signed w1 converted by SCVTF S2,W20 at 0x317cd68; x=y=0; original caller supplies Z",
    "picture_assignment":"current cursor before decrement (0x317cbfc..0x317cc18)",
    "callers":depth_callers}
print("AUTUMN_HOME_DEPTH_CALLERS:",json.dumps({"count":len(depth_callers),"callers":depth_callers[:80]},sort_keys=True),flush=True)

# Follow actual IL2CPP string-literal slots in picture-registration callers.
# A literal is accepted only if its native metadata-usage token resolves to
# the exact original global-metadata literal table. These references can
# establish material/shader names without guessing by sprite appearance.
with zipfile.ZipFile(apk) as z:
    metadata=z.read(next(n for n in z.namelist() if n.endswith("/global-metadata.dat")))
assert hashlib.sha256(metadata).hexdigest()==METADATA_SHA
sections=list(zip(struct.unpack_from("<64I",metadata)[2::2],struct.unpack_from("<64I",metadata)[3::2]))
literal_count=sections[0][1]//8
def native_literal_refs(start,code):
    result=[]
    words=struct.unpack("<"+"I"*(len(code)//4),code[:len(code)//4*4])
    for i,op in enumerate(words):
        if op&0x9f000000!=0x90000000:continue # ADRP
        reg=op&31
        imm=((op>>5)&0x7ffff)<<2|((op>>29)&3)
        if imm&0x100000:imm-=0x200000
        page=((start+4*i)&~0xfff)+(imm<<12)
        # Match only adjacent ADRP/LDR pairs, so there is no unsupported
        # register dataflow guess across branches or clobbered registers.
        if i+1>=len(words):continue
        ldr=words[i+1]
        if ldr&0xffc00000!=0xf9400000 or ((ldr>>5)&31)!=reg:continue
        slot=page+((ldr>>10)&0xfff)*8
        try:
            ptr=struct.unpack("<Q",native_bytes(slot,8))[0]
            token=struct.unpack("<Q",native_bytes(ptr,8))[0]
            if token>>32 or token&0xe0000001!=0xa0000001:continue
            idx=(token&0x1fffffff)>>1
            if idx>=literal_count:continue
            n,o=struct.unpack_from("<II",metadata,sections[0][0]+idx*8)
            if o+n>sections[1][1] or n>4096:continue
            literal=metadata_literal(idx)
            result.append({"pc":hex(start+4*i),"slot":hex(slot),
                "metadata_token":hex(token),"literal_index":idx,"literal":literal})
        except (ValueError,UnicodeError,struct.error):continue
    return result
material_literals=[]
for row in depth_callers:
    start=int(row["window_start"],16)
    refs=native_literal_refs(start,bytes.fromhex(row["instructions"]))
    if refs:material_literals.append({"callee":row["callee"],"callsite":row["pc"],"references":refs})

# The successful #201 run located the single picture-registration caller.
# Its call to the actual picture factory at 0x312eecc is before registration.
# Recover the factory and its direct callees, including source metadata
# literals, rather than choosing a shader by matching a texture.
assert native_bytes(0x312ee88,4,True)==bytes.fromhex("11000094")
assert native_bytes(0x312ee9c,4,True)==bytes.fromhex("0d370194")
assert native_bytes(0x3131044,4,True)==bytes.fromhex("e103162a")
assert native_bytes(0x318b2a0,4,True)==bytes.fromhex("c10e0051")
assert native_bytes(0x325f5a8,4,True)==bytes.fromhex("e1031f2a")
# Original ParseLayer iterator, verified in audit 47407670688:
# W21 starts at zero, becomes W2 at ParseLayer, then decrements by three.
# W22 preserves W2 for the layer constructor. These are constructor-space
# values only; the Render parent and later runtime changes remain separate.
layer_z_words={0x3130c28:"f5031f2a",0x3130d20:"e203152a",
    0x3130d24:"5f000094",0x3130d28:"b50e0051",0x3130ec4:"f603022a",
    0x3131044:"e103162a",0x317cc78:"f403012a"}
for pc,word in layer_z_words.items():
    assert native_bytes(pc,4,True).hex()==word,hex(pc)
original_layer_count=len(ET.parse(xml).getroot().findall("Layer"))
assert original_layer_count==4
native_layer_constructor_z={i:-3*i for i in range(original_layer_count)}
home_depth_evidence["native_layer_constructor_sequence"]={
    "initial":0,"step":-3,"arguments":native_layer_constructor_z,
    "instruction_words":{hex(pc):word for pc,word in layer_z_words.items()},
    "xml_order_candidate":True,"world_z_verified":False}
print("AUTUMN_NATIVE_LAYER_Z:",json.dumps(home_depth_evidence["native_layer_constructor_sequence"],sort_keys=True),flush=True)
def source_bl_targets(addr,raw):
    calls=[]
    for offset in range(0,len(raw)-3,4):
        op=struct.unpack_from("<I",raw,offset)[0]
        if op&0xfc000000==0x94000000:
            delta=op&0x03ffffff
            if delta&0x02000000:delta-=0x04000000
            calls.append({"pc":hex(addr+offset),"target":hex(addr+offset+4*delta)})
    return calls
factory_regions=[]
seen=set()
pending=[(0x312eecc,0),(0x3130fb0,0),(0x318b220,0)]
while pending and len(factory_regions)<40:
    addr,depth=pending.pop(0)
    if addr in seen:continue
    seen.add(addr)
    try:raw=native_bytes(addr,256 if depth==0 else 96,True)
    except ValueError:continue
    calls=source_bl_targets(addr,raw)
    literals=native_literal_refs(addr,raw)
    factory_regions.append({"address":hex(addr),"sha256":hashlib.sha256(raw).hexdigest(),
        "instructions":raw.hex(),"direct_calls":calls,"literal_references":literals})
    if depth==0:
        for call in calls:
            target=int(call["target"],16)
            if target not in (0x1a7536c,0x1a754e4,0x1a75310,0x1a755f8,0x1a75604):
                pending.append((target,1))
home_depth_evidence["native_picture_factory_candidates"]=factory_regions
home_depth_evidence["native_layer_argument_evidence"]=[
    {"callsite":"0x3131050","argument":"W22","verified_instruction":"0x3131044"},
    {"callsite":"0x318b2ac","argument":"W22 - 3","verified_instruction":"0x318b2a0"},
    {"callsite":"0x325f5b4","argument":"0","verified_instruction":"0x325f5a8"}]
print("AUTUMN_HOME_PICTURE_FACTORY:",json.dumps({"regions":factory_regions,
    "layer_arguments":home_depth_evidence["native_layer_argument_evidence"]},sort_keys=True,ensure_ascii=True),flush=True)

home_depth_evidence["native_material_literal_candidates"]=material_literals
print("AUTUMN_HOME_MATERIAL_LITERAL_EVIDENCE:",json.dumps(material_literals[:80],
    ensure_ascii=True,sort_keys=True),flush=True)
# Record every explicit native material override request, including the
# foreground pixel outside the previous background-only depth inventory.
# IsOpaque requests a factory material, not proof of camera depth writes.
opaque_route_words={0x312df3c:"391dfc97", 0x312df40:"20020036", 0x312df48:"c06cff97", 0x312df58:"83db2894", 0x312df70:"666bff97", 0x312df80:"88db2894"}
for pc,word in opaque_route_words.items():
    assert native_bytes(pc,4,True).hex()==word,hex(pc)
# Exact geometry factory, not the separate UI-opaque factory at 0x3109090.
assert {"pc":"0x3108da0","target":"0x3108dc0"} in source_bl_targets(0x3108d08,native_bytes(0x3108d08,0xb8,True))
factory_literal_rows=native_literal_refs(0x3108dc0,native_bytes(0x3108dc0,0x158,True))
assert any(v["pc"]=="0x3108e60" and v["literal"]=="Custom/Sprite-Geometry-Opaque" for v in factory_literal_rows)
opaque_shader_entry="assets/bin/Data/d9e6e09317ae4b8c935e8f9d195d16b1"
opaque_shader_digest="518a75d755bfb9ae5248c11e1dca6d2f5f8485fbebec3dd3c52e9d1aac585d5e"
with zipfile.ZipFile(apk) as z:
    opaque_env=UnityPy.load(z.read(opaque_shader_entry))
    opaque_shader_objects=[o for o in opaque_env.objects if o.type.name=="Shader" and o.path_id==1
        and hashlib.sha256(o.get_raw_data()).hexdigest()==opaque_shader_digest]
    assert len(opaque_shader_objects)==1
    opaque_shader_state=source_pass_state(opaque_shader_objects[0].read_typetree())
assert opaque_shader_state["name"]=="Custom/Sprite-Geometry-Opaque"
opaque_shader_policy=source_camera_depth_policy(opaque_shader_state,-1,{},{},[])
assert opaque_shader_policy["eligible"] is False and len(opaque_shader_policy["passes"])==1
opaque_pass=opaque_shader_policy["passes"][0]
assert (opaque_pass["queue"],opaque_pass["zwrite"],opaque_pass["ztest"])==(3000,0.,4.)
assert (opaque_pass["blend"]["srcBlend"],opaque_pass["blend"]["destBlend"])==(1.,0.)
opaque_factory_shader={"name":opaque_shader_state["name"],"entry":opaque_shader_entry,"path_id":1,
    "sha256":opaque_shader_digest,"serialized_pass_state":opaque_shader_state,
    "serialized_depth_policy":opaque_shader_policy,"factory_literal_rows":factory_literal_rows}
opaque_requests=[{"layer":li,"index":oi,"name":obj.get("ClassName"),
    "attribute":obj.get("IsOpaque"),"factory":"0x3108d08",
    "factory_shader":opaque_factory_shader["name"],"serialized_camera_depth_eligible":False,
    "shader_assignment_verified":False,"camera_depth_eligible":None}
    for li,layer in enumerate(ET.parse(xml).getroot().findall("Layer"))
    for oi,obj in enumerate(layer) if obj.tag=="Image" and obj.get("IsOpaque")=="1"]
assert [(o["layer"],o["index"],o["name"]) for o in opaque_requests]==[(0,0,"background_1"),(3,13,"pixel_1")]
home_depth_manifest["native_opaque_requests"]=opaque_requests
home_depth_evidence["native_opaque_material_route"]={"instructions":{hex(pc):word for pc,word in opaque_route_words.items()},
    "requests":opaque_requests,"factory_shader":opaque_factory_shader,"runtime_assignment_verified":False}
home_depth_manifest["native_opaque_factory_shader"]=opaque_factory_shader
del metadata
del elf
print("AUTUMN_HOME_NATIVE_DEPTH_CALLS:",json.dumps(native_depth_calls,sort_keys=True),flush=True)
home_depth_evidence["native_depth_calls"]=native_depth_calls
home_depth_evidence["home_depth_source_manifest"]="assets/data/autumn_home_depth_source.json"
save(D/"autumn_home_depth_evidence.json",home_depth_evidence)

p=R/"src/autumn_leaf_depth.rs";s=p.read_text(encoding="utf-8")
s+=r'''
#[derive(Deserialize)]
struct HomeDepthObject{
    layer:usize,index:usize,source_camera_eye:Option<f32>,opaque_quad_verified:bool,
}
#[derive(Deserialize)]
struct HomeDepthSource{
    camera_eye_endpoints:Option<[f32;2]>,
    opaque_draw_list_verified:bool,
    objects:Vec<HomeDepthObject>,
}
fn source_home_depth()->&'static HomeDepthSource{
    static DATA:std::sync::OnceLock<HomeDepthSource>=std::sync::OnceLock::new();
    DATA.get_or_init(||serde_json::from_str(include_str!("../assets/data/autumn_home_depth_source.json")).expect("original Home depth source"))
}
/// Convert actual physical UI-node corners to clip space for the separate
/// depth-only pass. No stack-index depth or assumed DPI scaling is used.
fn home_clip_quad(size:Vec2,transform:&GlobalTransform,screen:UVec2,z:f32)->Option<[[f32;3];6]>{
    if !size.is_finite()||size.min_element()<=0.||screen.x==0||screen.y==0||
        !z.is_finite()||!(0. ..=1.).contains(&z){return None;}
    let half=size*0.5;
    let corners=[Vec2::new(-half.x,-half.y),Vec2::new(half.x,-half.y),
        Vec2::new(-half.x,half.y),Vec2::new(half.x,half.y)];
    let mut clip=[[0.;3];4];
    for (i,p) in corners.into_iter().enumerate(){
        let point=transform.transform_point(p.extend(0.));
        if !point.is_finite(){return None;}
        clip[i]=[2.*point.x/screen.x as f32-1.,1.-2.*point.y/screen.y as f32,z];
    }
    Some([clip[0],clip[2],clip[1],clip[1],clip[2],clip[3]])
}

/// Build the draw list from the actual current Home nodes after layout and
/// transforms, preserving the original per-object identity. Until the source
/// depth and opaque material list are verified, clear the frame and keep
/// the ordinary material; never render a fabricated depth map.
fn update_home_opaque_geometry(
    session:Res<crate::campaign::Session>,mut frame:ResMut<HomeDepthFrame>,
    windows:Query<&Window,With<bevy::window::PrimaryWindow>>,
    decorations:Query<(&crate::original_dojo::HomeDepthDecoration,&ComputedNode,&GlobalTransform,&InheritedVisibility)>,
){
    if session.screen!=crate::campaign::Screen::Home{
        if frame.capture.is_some()||frame.source_opaque_verified{*frame=HomeDepthFrame::default();}
        return;
    }
    let source=source_home_depth();
    let Some([far,near])=source.camera_eye_endpoints.filter(|v|v[0].is_finite()&&v[1].is_finite()&&v[0]>v[1])else{
        frame.opaque_clip_triangles.clear();frame.source_opaque_verified=false;return;
    };
    if !source.opaque_draw_list_verified{
        frame.opaque_clip_triangles.clear();frame.source_opaque_verified=false;return;
    }
    let Ok(window)=windows.single()else{frame.source_opaque_verified=false;return;};
    let size=UVec2::new(window.physical_width(),window.physical_height());
    let mut vertices=Vec::new();
    for row in &source.objects{
        if !row.opaque_quad_verified{continue;}
        let Some(eye)=row.source_camera_eye.filter(|v|v.is_finite()&&*v>=near&&*v<=far)else{
            frame.source_opaque_verified=false;return;
        };
        let mut matches=decorations.iter().filter(|(d,_,_,_)|(d.layer,d.index)==(row.layer,row.index));
        let Some((_,node,transform,visible))=matches.next()else{frame.source_opaque_verified=false;return;};
        if matches.next().is_some(){frame.source_opaque_verified=false;return;}
        if !visible.get(){continue;}
        let Some(quad)=home_clip_quad(node.size(),transform,size,(far-eye)/(far-near))else{
            frame.source_opaque_verified=false;return;
        };
        vertices.extend(quad);
    }
    frame.opaque_clip_triangles=vertices;
    frame.source_opaque_verified=true;
}
#[cfg(test)]mod home_clip_geometry_tests{
    use super::*;
    #[test]fn physical_node_corners_follow_viewport_and_transform(){
        let t=GlobalTransform::from(Transform::from_xyz(100.,50.,0.));
        let v=home_clip_quad(Vec2::new(200.,100.),&t,UVec2::new(200,100),0.25).unwrap();
        assert_eq!(v[0],[-1.,1.,0.25]);assert_eq!(v[1],[-1.,-1.,0.25]);
        assert_eq!(v[2],[1.,1.,0.25]);assert_eq!(v[5],[1.,-1.,0.25]);
        assert!(home_clip_quad(Vec2::ONE,&t,UVec2::ZERO,0.5).is_none());
    }
}
'''
s=replace(s,"app.init_resource::<SourceDrawState>().init_resource::<HomeDepthFrame>()",
    "app.init_resource::<SourceDrawState>().init_resource::<HomeDepthFrame>()\n            .add_systems(PostUpdate,update_home_opaque_geometry.after(TransformSystem::TransformPropagate).after(bevy::ui::UiSystem::Layout))")
p.write_text(s,encoding="utf-8")

p=R/"src/lib.rs";s=p.read_text(encoding="utf-8")
s+="\nmod autumn_leaf_depth;\n"
s=replace(s,".init_resource::<android::DisplayMetrics>()",
    ".add_plugins(autumn_leaf_depth::LeafDepthPlugin)\n        .init_resource::<android::DisplayMetrics>()")
p.write_text(s,encoding="utf-8")
depth_contract["gpu_bridge"]={
    "format":"Depth32Float","schedule":"Core2d MainOpaquePass -> copy -> MainTransparentPass",
    "shader":"shaders/autumn_leaf_soft.wgsl","material":"SoftLeafMaterial",
    "single_sample_only":False,"camera_capture_default":"enabled on request for autumn practice with a unique orthographic battle camera",
    "msaa_resolve":"GPU nearest covered reversed-Z depth sample; original Unity platform resolve policy remains unverified",
    "home_ui":"source Quad UV adapter, dedicated screen-space depth material, separate GPU depth-only pass and live physical-node geometry binding by original layer/object identity; native material assignment and eye-space mapping still required",
    "activation":"user explicitly requested soft particles; uses original shader fade with real Bevy hardware depth, not a claim of original Unity runtime tier or world-unit equivalence",
    "arena_mesh_binding":"validated original texture, source triangle mesh, pooled leaf child; conditional legacy soft material",
    "remaining":["confirm original runtime tier and camera","recover original opaque depth draw list",
        "map Unity eye-space units","verify MSAA resolve policy and Android support","produce verified Home opaque depth frame and per-particle eye depth","Android GPU validation"]}
save(D/"autumn_leaf_depth_contract.json",depth_contract)

print("AUTUMN_DEPTH_SOURCE_EVIDENCE:",json.dumps(depth_contract,sort_keys=True,default=str),flush=True)

render_audit=load(R/"analysis/autumn_leaf_mesh_report.json")
render_audit["parent_transform"]={
 "source_rows":parent_rows,"parenting":"SetParent(parent,false)",
 "particle_z_increment_bits":"0xbd4ccccc","image_z_increment_bits":"0xbc23d70a",
 "local_xy":"XML X, -XML Y", "layer_xy":"round(offset*factor,2), round(verticalOffset*(1-scale),2)",
 "layer_scale":"only explicitly scaling layers are scaled; both leaf layers are non-scaling",
 "port_adapter":"source emitter local X/Y and parent shift shared by both scenes; existing Bevy render-depth order and local particle Y-reflection retained pending device comparison"}
render_audit["soft_particles"]={
 "serialized_quality":quality,"all_candidates":quality_candidates,"errors":quality_errors,
 "android_default_soft_particles":soft,
 "native_field":"softParticles","keyword":"SOFTPARTICLES_ON","source_depth_contract":depth_contract,
 "source_legacy_depth_variant":"fade=clamp((sceneEyeDepth-particleEyeDepth)*_InvFade,0,1)",
 "runtime":"explicit user activation for autumn practice; real Core2d opaque depth and original legacy fade; orthographic single-sample copy or MSAA resolve",
 "limitation":"source Android default does not establish runtime selected tier or camera depth texture"}
render_audit["material_binding_order"]=[
 {"name":row["name"],"materials":renderer_rows[row["name"]]["materials"],
  "source_mesh_submeshes":len(mesh_geometry["triangles"]) if mesh_geometry else None}
 for row in parent_rows]
save(R/"analysis/autumn_leaf_mesh_report.json",render_audit)
# Use the actual emitter placement and parent translation in the shared
# sampler. The original Home layer_rect already applies the same rounded
# translation; the battle adapter takes current rig center and height.
# Retain the existing battle world-coordinate conversion until the whole
# original camera transform is connected to that scene.
p=R/"src/live_arenas.rs";s=p.read_text(encoding="utf-8")
s+=r'''
#[derive(Clone,Debug,Deserialize)]
struct SourceLeafParent{
 name:String,layer:usize,index:usize,local_position:[f32;3],layer_factor:f32,scaling:bool,
}
fn source_leaf_parent(layer:usize,index:usize)->Option<&'static SourceLeafParent>{
 static DATA:std::sync::OnceLock<Vec<SourceLeafParent>>=std::sync::OnceLock::new();
 DATA.get_or_init(||serde_json::from_str(include_str!("../assets/data/autumn_leaf_parent.json")).expect("original leaf parents"))
  .iter().find(|r|r.layer==layer&&r.index==index)
}
fn source_round_layer(v:f32)->f32{(((v as f64)*100.).round()/100.) as f32}
fn source_leaf_parent_shift(offset:f32,scale:f32,factor:f32,world_height:f32,floor:f32)->Vec2{
 let vertical_offset=(world_height*0.5-floor)*0.5;
 Vec2::new(source_round_layer(offset*factor),source_round_layer(vertical_offset*(1.-scale)))
}
fn source_leaf_practice_y(world_height:f32,floor:f32,view_height:f32)->f32{
 if !view_height.is_finite()||view_height<=0.{return 0.;}
 // Reconstruct the scene-scale input from the current orthographic rig.
 // This is a Bevy bridge, not a fully recovered native battle camera.
 source_leaf_parent_shift(0.,world_height/view_height,0.,world_height,floor).y
}
#[cfg(test)]mod source_leaf_parent_tests{
 use super::*;
 #[test]fn source_parent_depth_and_order(){
  for layer in [0,1]{
   let a=source_leaf_parent(layer,1).unwrap();
   let b=source_leaf_parent(layer,2).unwrap();
   assert_eq!(&a.local_position[..2],&[-220.,260.]);
   assert_eq!(&b.local_position[..2],&[-220.,260.]);
   assert!(!a.scaling&&!b.scaling);
   assert!(b.local_position[2]<a.local_position[2]);
   assert!((a.local_position[2]+0.06).abs()<0.00001);
   assert!((b.local_position[2]+0.16).abs()<0.00001);
  }
  assert!(source_leaf_parent(3,1).is_none());
 }
 #[test]fn source_nonscaling_layer_shift(){
  assert_eq!(source_leaf_parent_shift(123.456,1.25,0.4,512.,80.),Vec2::new(49.38,-22.));
  assert_eq!(source_leaf_practice_y(512.,80.,512.),0.);
  assert_eq!(source_leaf_practice_y(512.,80.,409.6),-22.);
 }
}
'''
s=replace(s,""" let mesh_center=leaf_mesh_center(size,angle);
 transform.translation=Vec3::new(o.x+local.x-camera*o.factor+mesh_center.x,-o.y+y_adjust-local.y+mesh_center.y,z);""",
""" let Some(parent)=source_leaf_parent(o.layer,o.index)else{return false;};
 if parent.name!=o.name||parent.scaling||parent.layer_factor!=o.factor{return false;}
 let mesh_center=leaf_mesh_center(size,angle);
 let parent_x=source_round_layer(-camera*parent.layer_factor);
 transform.translation=Vec3::new(parent.local_position[0]+local.x+parent_x+mesh_center.x,
  parent.local_position[1]+y_adjust-local.y+mesh_center.y,z);""")
s=replace(s,"autumn_leaf_particle(o,j,part.particle_count,scene.autumn_ticks,leaf_seed(&scene.autumn_seeds,o.layer,o.index),camera,y_adjust,part.z,",
"""autumn_leaf_particle(o,j,part.particle_count,scene.autumn_ticks,leaf_seed(&scene.autumn_seeds,o.layer,o.index),camera,y_adjust+source_leaf_practice_y(arena.height,arena.floor,rig.height),part.z,""")
p.write_text(s,encoding="utf-8")

# Active Home adapter uses source XY geometry and actual simulated local Z.
# Until global Unity layer transforms and runtime ZWrite are verified,
# isolate the two original layers and use only fully opaque original art
# with constant alpha. Do not invent cross-layer depths, cutout thresholds,
# or call the reconstructed pass a byte-exact Unity camera.
for row in home_depth_objects:
    art=row["source_sprite"]
    layer=next((x for x in manifest["layers"]
        if (x["source_layer"],x["source_index"])==(row["layer"],row["index"])),None)
    opaque=False
    if art and layer and art.get("file") and not layer["transparency"] and layer["tint"][3]==1.:
        f=R/"assets"/art["file"]
        if f.is_file() and sha(f)==art.get("sha256"):
            with Image.open(f) as im:
                opaque=im.convert("RGBA").getchannel("A").getextrema()==(255,255)
    row["port_opaque_quad"]=opaque
home_depth_manifest["port_local_depth_enabled"]=False
home_depth_manifest["port_policy"]="strict original-only: disable alpha-derived local depth; wait for verified native material assignment and camera-depth eligibility; ordinary original leaf rendering remains"
save(D/"autumn_home_depth_source.json",home_depth_manifest)
print("AUTUMN_HOME_ACTIVE_DEPTH:",json.dumps({"opaque":[[r["layer"],r["index"],r["name"],r["local_z"]] for r in home_depth_objects if r["port_opaque_quad"]],
    "native_global_depth_verified":False,"port_local_depth_enabled":False},sort_keys=True),flush=True)

p=R/"src/live_arenas.rs";s=p.read_text(encoding="utf-8")
sig="fn autumn_leaf_particle(o:&Object,i:usize,n:usize,ticks:u64,emitter_seed:u32,camera:f32,y_adjust:f32,z:f32,\n sprite:&mut Sprite,transform:&mut Transform)->bool{"
s=replace(s,sig,sig+"""
 autumn_leaf_particle_depth(o,i,n,ticks,emitter_seed,camera,y_adjust,z,sprite,transform,None)
}
fn autumn_leaf_particle_depth(o:&Object,i:usize,n:usize,ticks:u64,emitter_seed:u32,camera:f32,y_adjust:f32,z:f32,
 sprite:&mut Sprite,transform:&mut Transform,source_z:Option<&mut f32>)->bool{""")
s=replace(s," let parent_x=source_round_layer(-camera*parent.layer_factor);",
""" if let Some(depth)=source_z{*depth=parent.local_position[2]+local.z;}
 let parent_x=source_round_layer(-camera*parent.layer_factor);""")
s=replace(s,"slot:usize,count:usize,ticks:u64,seeds:&[u32;4])->Option<(Vec2,Vec2,f32,Color)>",
    "slot:usize,count:usize,ticks:u64,seeds:&[u32;4])->Option<(Vec3,Vec2,f32,Color)>")
s=replace(s,"if !autumn_leaf_particle(o,slot,count,ticks,leaf_seed(seeds,layer,index),0.,0.,0.,&mut sprite,&mut transform){return None;}",
"""let mut source_z=0.;
 if !autumn_leaf_particle_depth(o,slot,count,ticks,leaf_seed(seeds,layer,index),0.,0.,0.,&mut sprite,&mut transform,Some(&mut source_z)){return None;}""")
s=replace(s,"Some((transform.translation.truncate(),size,angle,sprite.color))",
    "Some((Vec3::new(transform.translation.x,transform.translation.y,source_z),size,angle,sprite.color))")
p.write_text(s,encoding="utf-8")
p=R/"src/original_dojo.rs";s=p.read_text(encoding="utf-8")
s=replace(s,"pub struct DojoLeaf{layer:usize,index:usize,slot:usize,count:usize,factor:f32}",
    "pub struct DojoLeaf{layer:usize,index:usize,slot:usize,count:usize,factor:f32,source_z:f32}")
s=replace(s,"DojoLeaf{layer:e.layer,index:e.index,slot,count:e.count,factor:e.factor}",
    "DojoLeaf{layer:e.layer,index:e.index,slot,count:e.count,factor:e.factor,source_z:0.}")
s=replace(s,"mut q:Query<(&DojoLeaf,&mut Node,&mut ImageNode,&mut Transform,&mut Visibility)>",
    "mut q:Query<(&mut DojoLeaf,&mut Node,&mut ImageNode,&mut Transform,&mut Visibility)>")
s=replace(s,"for (f,mut n,mut img,mut tr,mut vis) in &mut q{",
    "for (mut f,mut n,mut img,mut tr,mut vis) in &mut q{")
s=replace(s,"let Some((pos,size,angle,color))=sample else{*vis=Visibility::Hidden;continue;};",
    "let Some((pos,size,angle,color))=sample else{*vis=Visibility::Hidden;continue;};\n  f.source_z=pos.z;")
s+="\nimpl DojoLeaf{pub(crate) fn source_z(&self)->f32{self.source_z}}\n"
p.write_text(s,encoding="utf-8")

p=R/"src/autumn_leaf_depth.rs";s=p.read_text(encoding="utf-8")
s=replace(s,"pub opaque_clip_triangles:Vec<[f32;3]>,",
    "pub opaque_clip_triangles:Vec<[f32;3]>,\n    port_layers:HashMap<usize,HomeLocalDepth>,")
s=replace(s,"fn home_material_parameters(frame:&HomeDepthFrame,key:(usize,usize,usize),size:UVec2)->Option<(Vec4,Handle<Image>)>{",
"""#[derive(Clone)]
struct HomeLocalDepth{
    capture:LeafDepthCapture,
    triangles:Vec<[f32;3]>,
    particles:HashMap<(usize,usize,usize),f32>,
}
fn home_material_parameters(frame:&HomeDepthFrame,key:(usize,usize,usize),size:UVec2)->Option<(Vec4,Handle<Image>)>{
    if matches!((key.0,key.1),(0,2)|(1,2)){
        if let Some(layer)=frame.port_layers.get(&key.0){
            let c=&layer.capture;
            if c.size==size{
                let eye=*layer.particles.get(&key)?;
                return Some((Vec4::new(source_inv_fade()?,c.eye_at_zero,c.eye_at_one,eye),c.image.clone()));
            }
        }
    }""")
s=replace(s,"layer:usize,index:usize,source_camera_eye:Option<f32>,opaque_quad_verified:bool,",
    "layer:usize,index:usize,local_z:f32,port_opaque_quad:bool,source_camera_eye:Option<f32>,opaque_quad_verified:bool,")
s=replace(s,"    opaque_draw_list_verified:bool,\n    objects:Vec<HomeDepthObject>,",
    "    opaque_draw_list_verified:bool,\n    port_local_depth_enabled:bool,\n    objects:Vec<HomeDepthObject>,")
# Replace the inactive-only producer with the local-depth adapter.
start=s.index("fn update_home_opaque_geometry(")
end=s.index("#[cfg(test)]mod home_clip_geometry_tests",start)
s=s[:start]+r'''
fn update_home_opaque_geometry(
    session:Res<crate::campaign::Session>,mut frame:ResMut<HomeDepthFrame>,
    windows:Query<&Window,With<bevy::window::PrimaryWindow>>,
    mut images:ResMut<Assets<Image>>,
    decorations:Query<(&crate::original_dojo::HomeDepthDecoration,&ComputedNode,&GlobalTransform,&InheritedVisibility)>,
    leaves:Query<(&crate::original_dojo::DojoLeaf,&Visibility)>,
){
    if session.screen!=crate::campaign::Screen::Home{
        if !frame.port_layers.is_empty()||frame.capture.is_some(){*frame=HomeDepthFrame::default();}
        return;
    }
    let source=source_home_depth();
    if !source.port_local_depth_enabled{frame.port_layers.clear();return;}
    let Ok(window)=windows.single()else{frame.port_layers.clear();return;};
    let size=UVec2::new(window.physical_width(),window.physical_height());
    if size.x==0||size.y==0{frame.port_layers.clear();return;}
    let Some(inv)=source_inv_fade().filter(|v|*v>0.)else{frame.port_layers.clear();return;};
    for layer_id in [0usize,1]{
        let particles:HashMap<_,_>=leaves.iter().filter_map(|(leaf,vis)|{
            let key=leaf.source_slot();
            let z=leaf.source_z();
            (key.0==layer_id&&key.1==2&&*vis!=Visibility::Hidden&&z.is_finite()).then_some((key,z))
        }).collect();
        if particles.is_empty(){frame.port_layers.remove(&layer_id);continue;}
        let mut opaque=Vec::new();
        for row in source.objects.iter().filter(|r|r.layer==layer_id&&r.port_opaque_quad){
            let mut candidates=decorations.iter().filter(|(d,_,_,_)|(d.layer,d.index)==(row.layer,row.index));
            let Some((_,node,transform,visible))=candidates.next()else{continue;};
            if candidates.next().is_some()||!visible.get()||!row.local_z.is_finite(){continue;}
            opaque.push((node.size(),*transform,row.local_z));
        }
        // Relative eye depths cancel the common layer translation. The
        // encoding interval is purely a GPU representation, not a Unity
        // camera near/far assertion. Clear depth gives full source alpha.
        let mut near=f32::INFINITY;let mut far=f32::NEG_INFINITY;
        for z in particles.values().copied().chain(opaque.iter().map(|r|r.2)){
            near=near.min(z);far=far.max(z);
        }
        near-=1./inv;far+=1./inv;
        if !near.is_finite()||!far.is_finite()||far<=near{frame.port_layers.remove(&layer_id);continue;}
        let mut triangles=Vec::new();
        for (extent,tr,z) in opaque{
            if let Some(quad)=home_clip_quad(extent,&tr,size,(far-z)/(far-near)){
                triangles.extend(quad);
            }
        }
        let image=match frame.port_layers.get(&layer_id).filter(|r|r.capture.size==size){
            Some(old)=>old.capture.image.clone(),
            None=>match allocate_depth_copy(size,&mut images){Some(h)=>h,None=>continue},
        };
        frame.port_layers.insert(layer_id,HomeLocalDepth{
            capture:LeafDepthCapture{image,size,eye_at_zero:far,eye_at_one:near,
                runtime_soft:true,camera_verified:false},
            triangles,particles,
        });
    }
}
''' +s[end:]
# The independent pass now renders both layer targets before the UI draw.
start=s.index("        let Some(frame)=world.get_resource::<HomeDepthFrame>()")
end=s.index("\n        Ok(())\n    }\n}",start)
s=s[:start]+r'''
        let Some(frame)=world.get_resource::<HomeDepthFrame>()else{return Ok(());};
        let images=world.resource::<RenderAssets<GpuImage>>();
        let Some(pipeline)=world.get_resource::<HomeDepthPipeline>()
            .and_then(|p|world.resource::<PipelineCache>().get_render_pipeline(p.0))else{return Ok(());};
        for layer in frame.port_layers.values(){
            let capture=&layer.capture;
            let vertices=&layer.triangles;
            if camera.physical_target_size!=Some(capture.size)||!valid_opaque_triangles(vertices){continue;}
            let Some(target)=images.get(&capture.image)else{continue;};
            if target.texture_format!=CORE_2D_DEPTH_FORMAT||
                target.size.width!=capture.size.x||target.size.height!=capture.size.y||
                !target.texture.usage().contains(TextureUsages::RENDER_ATTACHMENT){continue;}
            let buffer=if vertices.is_empty(){None}else{
                let bytes:Vec<u8>=vertices.iter().flat_map(|v|v.iter().flat_map(|f|f.to_le_bytes())).collect();
                Some(world.resource::<RenderDevice>().create_buffer_with_data(&BufferInitDescriptor{
                    label:Some("autumn_home_source_opaque_triangles"),contents:&bytes,usage:BufferUsages::VERTEX,
                }))
            };
            let mut pass=ctx.command_encoder().begin_render_pass(&RenderPassDescriptor{
                label:Some("autumn_home_opaque_depth"),color_attachments:&[],
                depth_stencil_attachment:Some(RenderPassDepthStencilAttachment{
                    view:&target.texture_view,depth_ops:Some(Operations{load:LoadOp::Clear(0.),store:StoreOp::Store}),stencil_ops:None,
                }),timestamp_writes:None,occlusion_query_set:None,
            });
            if let Some(buffer)=buffer.as_ref(){
                pass.set_pipeline(pipeline);
                pass.set_vertex_buffer(0,*buffer.slice(..));
                pass.draw(0..vertices.len() as u32,0..1);
            }
        }
''' +s[end:]
# Consume the actual same-frame geometry after layout/transform update.
s=replace(s,"(activate_leaf_depth,sync_leaf_meshes,sync_home_leaf_material).chain().before(TransformSystem::TransformPropagate)",
    "(activate_leaf_depth,sync_leaf_meshes).chain().before(TransformSystem::TransformPropagate)")
s=replace(s,"update_home_opaque_geometry.after(TransformSystem::TransformPropagate).after(bevy::ui::UiSystem::Layout)",
    "(update_home_opaque_geometry,sync_home_leaf_material).chain().after(TransformSystem::TransformPropagate).after(bevy::ui::UiSystem::Layout)")
# The alpha of an unrendered/cleared depth target must not hide particles.
# The resolve shader retains the existing no-depth fallback until the GPU
# depth pipeline is ready; zero is the reversed-Z far plane.
s=s.replace("    source_eye_units_verified:bool,","    source_eye_units_verified:bool,")
p.write_text(s,encoding="utf-8")
depth_contract["gpu_bridge"]["home_ui"]="active source-local layer depth adapter; source Z for each particle; actual opaque picture geometry; original cross-layer ZWrite unverified"
save(D/"autumn_leaf_depth_contract.json",depth_contract)


# The common native-depth path has priority over the previously requested
# source-local adapter. Its inputs are deliberately absent until the native
# layer caller, actual camera and runtime opaque assignments are verified.
# Exact authored level3 identity from #201. No assertion about runtime
# selection or changes to its position / projection.
authored_dojo_camera=next((c for c in home_camera_transforms if
    c["entry"]=="assets/bin/Data/level3" and c["camera_path_id"]==9 and
    c["camera_sha256"]=="0783eec0e1aad3123b377828da05bbd9ea3a1a3c75a39264c1a0ac4fa866287e"),None)
home_depth_manifest["native_camera"]=None if authored_dojo_camera is None else {
    **authored_dojo_camera,"orthographic":next((c["orthographic"] for c in camera_depth_candidates
        if c["entry"]=="assets/bin/Data/level3" and c["path_id"]==9),False),
    "runtime_verified":False}
home_depth_manifest["native_layer_constructor_z"]=native_layer_constructor_z
home_depth_manifest["native_layer_z"]=None
home_depth_manifest["native_opaque_assignment_verified"]=False
save(D/"autumn_home_depth_source.json",home_depth_manifest)
p=R/"src/autumn_leaf_depth.rs";s=p.read_text(encoding="utf-8")
s=replace(s,"    port_local_depth_enabled:bool,\n    objects:Vec<HomeDepthObject>,",
    """    port_local_depth_enabled:bool,
    native_camera:Option<NativeHomeCamera>,
    native_layer_z:Option<HashMap<usize,f32>>,
    #[serde(default)] native_layer_constructor_z:HashMap<usize,i32>,
    #[serde(default)] native_opaque_requests:Vec<NativeOpaqueRequest>,
    native_opaque_assignment_verified:bool,
    objects:Vec<HomeDepthObject>,""")
s=replace(s,"fn source_home_depth()->&'static HomeDepthSource{",
r'''/// Only an axis-aligned original orthographic camera is eligible for
/// this depth-only UI bridge. General camera rotations require the full
/// native 3D picture and particle vertex positions instead.
// Local source predicates, using already-normalized native flags only.
// No Bevy GPU feature is silently substituted for a Unity capability.
fn native_gl_depth_capability(flag_447:bool,flag_584:bool,flag_59c:bool)->bool{
    flag_447&&flag_584&&!flag_59c
}
fn native_backend_b_depth_capability(query_present:bool,query_word:u32)->bool{
    query_present&&(query_word&1)!=0
}
#[derive(Clone,Deserialize)]
struct NativeOpaqueRequest{
    layer:usize,index:usize,name:String,factory_shader:String,serialized_camera_depth_eligible:bool,
    shader_assignment_verified:bool,camera_depth_eligible:Option<bool>,
}
#[derive(Clone,Deserialize)]
struct NativeHomeCamera{
    world_to_local:[[f32;4];4],
    near_clip:f32,
    far_clip:f32,
    orthographic:bool,
    runtime_verified:bool,
}
impl NativeHomeCamera{
    fn endpoints(&self)->Option<(f32,f32)>{
        let r=self.world_to_local[2];
        if !self.runtime_verified||!self.orthographic||
            !self.world_to_local.iter().flatten().all(|v|v.is_finite())||
            r[0]!=0.||r[1]!=0.||r[2].abs()!=1.||
            !self.near_clip.is_finite()||!self.far_clip.is_finite()||
            self.far_clip<=self.near_clip{return None;}
        Some((self.far_clip,self.near_clip))
    }
    fn eye(&self,layer_z:f32,local_z:f32)->Option<f32>{
        let (far,near)=self.endpoints()?;
        let row=self.world_to_local[2];
        // Positive source camera local Z is forward in Unity.
        let eye=row[2]*(layer_z+local_z)+row[3];
        (eye.is_finite()&&eye>=near&&eye<=far).then_some(eye)
    }
}
fn source_home_depth()->&'static HomeDepthSource{''')
# Prefer the verified complete frame to the temporary local-layer material.
s=replace(s,"    if matches!((key.0,key.1),(0,2)|(1,2)){\n        if let Some(layer)=frame.port_layers.get(&key.0){",
"""    if !frame.source_opaque_verified&&matches!((key.0,key.1),(0,2)|(1,2)){
        if let Some(layer)=frame.port_layers.get(&key.0){""")
s=replace(s,"    if !source.port_local_depth_enabled{frame.port_layers.clear();return;}\n    let Ok(window)=windows.single()else{frame.port_layers.clear();return;};",
"""    let Ok(window)=windows.single()else{*frame=HomeDepthFrame::default();return;};""")
s=replace(s,"    if size.x==0||size.y==0{frame.port_layers.clear();return;}\n    let Some(inv)=source_inv_fade().filter(|v|*v>0.)else{frame.port_layers.clear();return;};",
r'''    if size.x==0||size.y==0{*frame=HomeDepthFrame::default();return;}
    // Attempt the exact source contract first. Do not mix buffers from
    // different camera conventions or publish a partially resolved list.
    let native=(||{
        if !source.opaque_draw_list_verified||!source.native_opaque_assignment_verified{return None;}
        // Every requested override must be classified before sharing depth.
        for request in &source.native_opaque_requests{
            if !request.shader_assignment_verified||request.camera_depth_eligible.is_none(){return None;}
            if request.camera_depth_eligible==Some(true)&&!source.objects.iter().any(|o|o.layer==request.layer&&o.index==request.index&&o.opaque_quad_verified){return None;}
        }
        let camera=source.native_camera.as_ref()?;
        let (far,near)=camera.endpoints()?;
        let layer_z=source.native_layer_z.as_ref()?;
        let mut particles=HashMap::new();
        for (leaf,vis) in leaves.iter(){
            let key=leaf.source_slot();
            if key.1!=2||*vis==Visibility::Hidden{continue;}
            let eye=camera.eye(*layer_z.get(&key.0)?,leaf.source_z())?;
            particles.insert(key,eye);
        }
        let mut triangles=Vec::new();
        for row in source.objects.iter().filter(|r|r.opaque_quad_verified){
            let mut candidates=decorations.iter().filter(|(d,_,_,_)|(d.layer,d.index)==(row.layer,row.index));
            let (_,node,tr,visible)=candidates.next()?;
            if candidates.next().is_some(){return None;}
            if !visible.get(){continue;}
            let eye=camera.eye(*layer_z.get(&row.layer)?,row.local_z)?;
            triangles.extend(home_clip_quad(node.size(),tr,size,(far-eye)/(far-near))?);
        }
        if !valid_opaque_triangles(&triangles){return None;}
        let image=match frame.capture.as_ref().filter(|r|r.size==size){
            Some(old)=>old.image.clone(),
            None=>allocate_depth_copy(size,&mut images)?,
        };
        Some((LeafDepthCapture{image,size,eye_at_zero:far,eye_at_one:near,
            runtime_soft:true,camera_verified:true},particles,triangles))
    })();
    if let Some((capture,particles,triangles))=native{
        frame.port_layers.clear();
        frame.capture=Some(capture);
        frame.particle_eye=particles;
        frame.opaque_clip_triangles=triangles;
        frame.source_opaque_verified=true;
        frame.source_eye_units_verified=true;
        return;
    }
    frame.capture=None;
    frame.particle_eye.clear();
    frame.opaque_clip_triangles.clear();
    frame.source_opaque_verified=false;
    frame.source_eye_units_verified=false;
    if !source.port_local_depth_enabled{frame.port_layers.clear();return;}
    let Some(inv)=source_inv_fade().filter(|v|*v>0.)else{frame.port_layers.clear();return;};''')
s=replace(s,"        for layer in frame.port_layers.values(){\n            let capture=&layer.capture;\n            let vertices=&layer.triangles;",
r'''        let unified=frame.capture.as_ref().filter(|c|c.camera_verified&&c.runtime_soft&&
            frame.source_opaque_verified&&frame.source_eye_units_verified)
            .map(|c|(c,&frame.opaque_clip_triangles));
        for (capture,vertices) in unified.into_iter().chain(
            frame.port_layers.values().map(|layer|(&layer.capture,&layer.triangles))){
''')
s+=r'''
#[cfg(test)]mod native_home_camera_depth_tests{
    use super::*;
    fn camera()->NativeHomeCamera{
        NativeHomeCamera{world_to_local:[[1.,0.,0.,0.],[0.,1.,0.,0.],
            [0.,0.,1.,20.],[0.,0.,0.,1.]],near_clip:0.3,far_clip:100.,
            orthographic:true,runtime_verified:true}
    }
    #[test]fn source_depth_capability_truth_tables(){
        for n in 0u8..8{
            assert_eq!(native_gl_depth_capability(n&1!=0,n&2!=0,n&4!=0),n==3);
        }
        for word in [0u32,1,2,3,u32::MAX]{
            assert!(!native_backend_b_depth_capability(false,word));
            assert_eq!(native_backend_b_depth_capability(true,word),word&1!=0);
        }
        let evidence:serde_json::Value=serde_json::from_str(include_str!("../assets/data/autumn_native_depth_capability.json")).unwrap();
        assert_eq!(evidence["adapter_feature_mapping_verified"],false);
        assert_eq!(evidence["quality_link_verified"],false);
    }
    #[test]fn original_opaque_requests_are_not_depth_proof(){
        let source=source_home_depth();
        let requests:Vec<_>=source.native_opaque_requests.iter().map(|r|(r.layer,r.index,r.name.as_str())).collect();
        assert_eq!(requests,vec![(0,0,"background_1"),(3,13,"pixel_1")]);
        assert!(source.native_opaque_requests.iter().all(|r|r.factory_shader=="Custom/Sprite-Geometry-Opaque"
            &&!r.serialized_camera_depth_eligible&&!r.shader_assignment_verified&&r.camera_depth_eligible.is_none()));
    }
    #[test]fn original_constructor_z_sequence(){
        let source=source_home_depth();
        for (i,z) in [0,-3,-6,-9].into_iter().enumerate(){
            assert_eq!(source.native_layer_constructor_z.get(&i),Some(&z));
        }
    }
    #[test]fn absolute_eye_depth_preserves_layer_separation(){
        let c=camera();
        assert_eq!(c.eye(3.,-0.25),Some(22.75));
        assert_eq!(c.eye(1.,-0.25),Some(20.75));
        assert_eq!(c.endpoints(),Some((100.,0.3)));
    }
    #[test]fn rejects_unverified_nonorthographic_or_nonaxial_camera(){
        let mut c=camera();c.runtime_verified=false;
        assert!(c.eye(3.,0.).is_none());
        c.runtime_verified=true;c.orthographic=false;
        assert!(c.eye(3.,0.).is_none());
        c.orthographic=true;c.world_to_local[2][0]=0.1;
        assert!(c.eye(3.,0.).is_none());
    }
}
'''
p.write_text(s,encoding="utf-8")
depth_contract["gpu_bridge"]["home_native_depth"]="strict original-only; single shared GPU buffer, original authored level3 camera, verified source shader states, no alpha-derived fallback; runtime material assignment and absolute layer Z still required"
save(D/"autumn_leaf_depth_contract.json",depth_contract)

native["leaf_generator"]["renderer"].update({
 "parent_transform":"original parenting and local depth sequence verified; exact source emitter placement and rounded non-scaling parent offsets now used in the shared sampler and practice camera bridge",
 "quality_report":"analysis/autumn_leaf_mesh_report.json",
 "android_default_soft_particles":soft,
 "remaining":"original actual runtime tier, source eye-space unit mapping, additional material pass dispatch, exact local axis conversion, main menu depth and device comparison"
})
save(R/"analysis/autumn_dojo_native_evidence.json",native)
print("Autumn source leaf parent transforms bound; Android default Soft Particles:",soft)
report={"native_evidence_status":native["status"],"original_apk_xml_evidence":xml_evidence,"camera":dict(camera),"camera_xml_sha256":sha(camera_xml),"models_viewer":viewer,
 "camera_component_evidence":evidence,"leaf_controllers":leaves,
 "particle_data_hashes":{str(v):sha(D/f"particles_preview{v}.json") for v in (28,29,30)},
 "limitations":["Home animation, live COM/NPivot and synthetic follow history advance in FixedUpdate. Native mode weights and attenuation transitions are recovered. Home still supplies a single live COM rather than the original two-live-model midpoint; native special-effect selection, timers and device factors are recovered; autumn practice hit notifications now feed the native shake adapter. Direct native frame actions and fixed simulation pause are connected in autumn practice. Conditional/inherited/child events and device-level verification remain unresolved.",
 "Training camera uses the existing reconstructed controller at original scale, not a fully decoded DojoScene camera.",
 "Original NewParticleEffect wrapper and source prefab components audited; both autumn scenes use a shared fixed-tick leaf sampler with source lifetime, rate, size, rotation and force. Unity Shuriken Xorshift128 and per-particle ForceModule RNG are verified against libunity.so; SIMD lane initialization, principal birth draws, box sampling and rotation streams are recovered; auto-seed entropy and reset sequence, single-emission SIMD alignment and discrete velocity/position update are recovered; native fixed-step accumulator and constant-rate emission now connected; actual runtime time settings, full birth/death semantics and local render projection remain unverified; no claim of pixel-exact parity."]}
save(R/"analysis/autumn_dojo_leaf_camera_report.json",report)
print("Autumn Home: four original leaf controllers; fixed-tick COM/NPivot and synthetic follow history, source mode weights; two-model Home midpoint and non-frame special events pending.")

# Final adapter capability gate. Source capability flag semantics and
# runtime Unity quality selection are separate from physical wgpu support.
# Apply after all source overlays so no intermediate replacement changes.
p=R/"src/autumn_leaf_depth.rs";s=p.read_text(encoding="utf-8")
s=replace(s,"renderer::{RenderContext, RenderDevice},",
    "renderer::{RenderAdapter, RenderContext, RenderDevice},")
s=replace(s,"pub(crate) struct LeafDepthCapture {", "pub(crate) struct LeafDepthCapture {")
s=replace(s,"/// Allocate a single-sample, GPU-only copy of actual hardware depth.",
r'''/// Physical ability to allocate, render, copy and sample the port depth
/// format. This is not a substitute for Unity's runtime quality decision.
#[derive(Resource,Clone,Copy,Debug,Default)]
struct LeafGpuCapabilities{
    shared_depth:bool,
    single_sample_copy:bool,
    sample_mask:u32,
    max_dimension:u32,
}
impl LeafGpuCapabilities{
    fn supports(self,size:UVec2,samples:u32,copy:bool)->bool{
        self.shared_depth&&size.x>0&&size.y>0&&size.x<=self.max_dimension&&size.y<=self.max_dimension&&
        matches!(samples,1|2|4|8|16)&&self.sample_mask&samples!=0&&
        (!copy||samples!=1||self.single_sample_copy)
    }
    fn from_adapter(adapter:&RenderAdapter,device:&RenderDevice)->Self{
        let features=adapter.get_texture_format_features(CORE_2D_DEPTH_FORMAT);
        let required=TextureUsages::COPY_DST|TextureUsages::TEXTURE_BINDING|TextureUsages::RENDER_ATTACHMENT;
        let mut sample_mask=0;
        for count in [1u32,2,4,8,16]{
            if features.flags.sample_count_supported(count){sample_mask|=count;}
        }
        Self{shared_depth:features.allowed_usages.contains(required),
            single_sample_copy:features.allowed_usages.contains(TextureUsages::COPY_SRC),
            sample_mask,max_dimension:device.limits().max_texture_dimension_2d}
    }
}
/// Allocate a single-sample, GPU-only copy of actual hardware depth.''')
s=replace(s,"app.init_resource::<SourceDrawState>().init_resource::<HomeDepthFrame>()",
    "app.init_resource::<LeafGpuCapabilities>().init_resource::<SourceDrawState>().init_resource::<HomeDepthFrame>()")
s=replace(s,"            create_home_depth_pipeline(render.world_mut(),home_shader);",
r'''            create_home_depth_pipeline(render.world_mut(),home_shader);
        }
        let caps=app.get_sub_app_mut(RenderApp).map(|render|{
            let world=render.world();
            match (world.get_resource::<RenderAdapter>(),world.get_resource::<RenderDevice>()){
                (Some(adapter),Some(device))=>LeafGpuCapabilities::from_adapter(adapter,device),
                _=>LeafGpuCapabilities::default(),
            }
        }).unwrap_or_default();
        info!("Autumn leaf depth adapter capabilities: {:?}",caps);
        app.world_mut().insert_resource(caps);
        if let Some(render)=app.get_sub_app_mut(RenderApp){
            render.world_mut().insert_resource(caps);''')
s=replace(s,"fn activate_leaf_depth(\n    mut commands:Commands,session:Res<crate::campaign::Session>,",
    "fn activate_leaf_depth(\n    caps:Res<LeafGpuCapabilities>,\n    mut commands:Commands,session:Res<crate::campaign::Session>,")
s=replace(s,"for (entity,camera,projection,_msaa,previous) in &cameras{",
    "for (entity,camera,projection,msaa,previous) in &cameras{")
s=replace(s,"(Some(size),Projection::Orthographic(p)) if size.x>0&&size.y>0=>",
    "(Some(size),Projection::Orthographic(p)) if caps.supports(size,msaa.samples(),true)=>")
s=replace(s,"fn sync_leaf_meshes(\n    mut commands:Commands,",
    "fn sync_leaf_meshes(\n    caps:Res<LeafGpuCapabilities>,\n    mut commands:Commands,")
s=replace(s,"filter(|(c,cam,_)|c.runtime_soft&&c.camera_verified&&cam.is_active&&cam.viewport.is_none()&&cam.physical_target_size()==Some(c.size))",
    "filter(|(c,cam,msaa)|c.runtime_soft&&c.camera_verified&&cam.is_active&&cam.viewport.is_none()&&cam.physical_target_size()==Some(c.size)&&caps.supports(c.size,msaa.samples(),true))")
s=replace(s,"fn update_home_opaque_geometry(\n    session:Res<crate::campaign::Session>,",
    "fn update_home_opaque_geometry(\n    caps:Res<LeafGpuCapabilities>,\n    session:Res<crate::campaign::Session>,")
# Reset every Home frame resource when unsupported, never activate the
# disabled synthetic layer-depth adapter.
s=replace(s,"    let native=(||{\n        if !source.opaque_draw_list_verified",
    "    if !caps.supports(size,1,false){*frame=HomeDepthFrame::default();return;}\n    let native=(||{\n        if !source.opaque_draw_list_verified")
s+=r'''
#[cfg(test)]mod leaf_gpu_capability_tests{
    use super::*;
    #[test]fn unsupported_format_or_extent_keeps_normal_leaves(){
        let size=UVec2::new(1920,1080);
        let caps=LeafGpuCapabilities{shared_depth:true,single_sample_copy:true,sample_mask:1|4,max_dimension:4096};
        assert!(caps.supports(size,1,true));
        assert!(caps.supports(size,4,true));
        assert!(!caps.supports(size,8,true));
        assert!(!caps.supports(UVec2::new(8192,1080),1,true));
        assert!(!caps.supports(UVec2::ZERO,1,true));
        assert!(!LeafGpuCapabilities::default().supports(size,1,true));
        let no_copy=LeafGpuCapabilities{single_sample_copy:false,..caps};
        assert!(!no_copy.supports(size,1,true));
        assert!(no_copy.supports(size,1,false));
        assert!(no_copy.supports(size,4,true));
    }
}
'''
p.write_text(s,encoding="utf-8")
depth_contract["gpu_bridge"]["physical_adapter_gate"]="Bevy RenderAdapter depth format usages, sample counts and max texture size; no unsupported allocation; normal leaf rendering remains available. Not native quality selection."
save(D/"autumn_leaf_depth_contract.json",depth_contract)

# Source quality policy applied after the adapter gate. This preserves
# the previously requested explicit practice soft preview; Home requires
# a confirmed original quality selection, never an invented UI mapping.
p=R/"src/autumn_leaf_depth.rs";s=p.read_text(encoding="utf-8")
s=replace(s,"/// Physical ability to allocate, render, copy and sample the port depth",
r'''#[derive(Clone,Deserialize)]
struct SourceQualityLevel{
    index:usize,
    name:String,
    soft_particles:Option<bool>,
}
#[derive(Deserialize)]
struct SourceQualitySnapshot{
    serialized_current_quality:usize,
    quality_levels:Vec<SourceQualityLevel>,
}
fn source_quality_snapshot()->&'static SourceQualitySnapshot{
    static DATA:std::sync::OnceLock<SourceQualitySnapshot>=std::sync::OnceLock::new();
    DATA.get_or_init(||serde_json::from_str(include_str!("../assets/data/autumn_original_quality.json"))
        .expect("verified original quality snapshot"))
}
fn source_quality_soft(index:usize)->Option<bool>{
    source_quality_snapshot().quality_levels.iter().find(|q|q.index==index)?.soft_particles
}
/// The live original tier remains unknown until its selection route is
/// recovered. A future verified selector can publish its exact index.
#[derive(Resource,Default)]
pub(crate) struct OriginalQualitySelection{
    verified_tier:Option<usize>,
}
impl OriginalQualitySelection{
    pub(crate) fn set_verified_tier(&mut self,index:Option<usize>){
        self.verified_tier=index.filter(|i|source_quality_soft(*i).is_some());
    }
    fn soft_requested(&self)->bool{
        self.verified_tier.and_then(source_quality_soft)==Some(true)
    }
}
/// Physical ability to allocate, render, copy and sample the port depth''')
s=replace(s,"app.init_resource::<LeafGpuCapabilities>().init_resource::<SourceDrawState>()",
    "app.init_resource::<OriginalQualitySelection>().init_resource::<LeafGpuCapabilities>().init_resource::<SourceDrawState>()")
s=replace(s,"fn update_home_opaque_geometry(\n    caps:Res<LeafGpuCapabilities>,",
    "fn update_home_opaque_geometry(\n    quality:Res<OriginalQualitySelection>,\n    caps:Res<LeafGpuCapabilities>,")
s=replace(s,"    if !caps.supports(size,1,false){*frame=HomeDepthFrame::default();return;}",
    "    if !quality.soft_requested()||!caps.supports(size,1,false){*frame=HomeDepthFrame::default();return;}")
s+=r'''
#[cfg(test)]mod source_quality_tests{
    use super::*;
    #[test]fn source_quality_tiers_and_unknown_runtime(){
        let snapshot=source_quality_snapshot();
        assert_eq!(snapshot.serialized_current_quality,1);
        assert_eq!(snapshot.quality_levels.iter().map(|q|q.name.as_str()).collect::<Vec<_>>(),
            vec!["Fastest","Fast","Simple","Good","Beautiful","Fantastic"]);
        let mut selection=OriginalQualitySelection::default();
        assert!(!selection.soft_requested());
        for i in 0..6{
            selection.set_verified_tier(Some(i));
            assert_eq!(source_quality_soft(i),Some(i>=4));
            assert_eq!(selection.soft_requested(),i>=4);
        }
        selection.set_verified_tier(Some(99));assert!(!selection.soft_requested());
        selection.set_verified_tier(Some(5));assert!(selection.soft_requested());
        selection.set_verified_tier(None);assert!(!selection.soft_requested());
    }
}
'''
p.write_text(s,encoding="utf-8")
depth_contract["gpu_bridge"]["source_quality_gate"]="Exact six-tier serialized table; Home requires an independently verified live source tier and physical GPU support. Original serialized Fast is not asserted as live Android selection. Explicit practice preview unchanged."
save(D/"autumn_leaf_depth_contract.json",depth_contract)

# Preserve the original game's option identifiers separately from Unity
# tier indices. No FPS limiter or particle visibility is changed here:
# consumers must first be verified against native option dispatch.
p=R/"src/autumn_leaf_depth.rs";s=p.read_text(encoding="utf-8")
s+=r'''
#[derive(Clone,Copy,Debug,PartialEq,Eq)]
#[repr(u8)]
pub(crate) enum GameQualityCondition{Low=0,Medium=1,High=2,Unknown=3}
impl GameQualityCondition{
    pub(crate) fn from_source_name(name:&str)->Self{
        match name{"LOW"=>Self::Low,"MEDIUM"=>Self::Medium,"HIGH"=>Self::High,_=>Self::Unknown}
    }
}
#[derive(Clone,Copy,Debug,PartialEq,Eq)]
#[repr(u8)]
pub(crate) enum GameQualityOption{Unknown=0,ReduceFps=1,ParticlesOff=2,SequencesOff=3}
impl GameQualityOption{
    pub(crate) fn from_source_name(name:&str)->Self{
        match name{"ReduceFPS"=>Self::ReduceFps,"ParticlesOff"=>Self::ParticlesOff,
            "SequencesOff"=>Self::SequencesOff,_=>Self::Unknown}
    }
}
#[derive(Default,Debug,PartialEq,Eq)]
pub(crate) struct SourceGameQualityOptions{
    pub reduce_fps_configured:bool,
    pub particles_off:bool,
    pub sequences_off:bool,
}
impl SourceGameQualityOptions{
    pub(crate) fn from_condition(condition:GameQualityCondition)->Option<Self>{
        let name=match condition{
            GameQualityCondition::Low=>"LOW",GameQualityCondition::Medium=>"MEDIUM",
            GameQualityCondition::High=>"HIGH",GameQualityCondition::Unknown=>return None,
        };
        let data:serde_json::Value=serde_json::from_str(include_str!("../assets/data/autumn_game_quality.json")).ok()?;
        let options=data["options"].as_object()?;
        let mut result=Self::default();
        for (key,values) in options{
            if !values.as_array()?.iter().any(|v|v.as_str()==Some(name)){continue;}
            match GameQualityOption::from_source_name(key){
                GameQualityOption::ReduceFps=>result.reduce_fps_configured=true,
                GameQualityOption::ParticlesOff=>result.particles_off=true,
                GameQualityOption::SequencesOff=>result.sequences_off=true,
                GameQualityOption::Unknown=>return None,
            }
        }
        Some(result)
    }
}
#[cfg(test)]mod native_game_quality_tests{
    use super::*;
    #[test]fn exact_source_names_and_ids(){
        for (name,id) in [("LOW",0),("MEDIUM",1),("HIGH",2),("",3),("NONE",3)]{
            assert_eq!(GameQualityCondition::from_source_name(name) as u8,id);
        }
        for (name,id) in [("ReduceFPS",1),("ParticlesOff",2),("SequencesOff",3),("unknown",0)]{
            assert_eq!(GameQualityOption::from_source_name(name) as u8,id);
        }
    }
    #[test]fn configured_rules_are_not_unity_tiers(){
        use GameQualityCondition::*;
        let low=SourceGameQualityOptions::from_condition(Low).unwrap();
        assert!(low.reduce_fps_configured&&low.particles_off&&low.sequences_off);
        let medium=SourceGameQualityOptions::from_condition(Medium).unwrap();
        assert!(!medium.reduce_fps_configured&&medium.particles_off&&medium.sequences_off);
        assert_eq!(SourceGameQualityOptions::from_condition(High),Some(SourceGameQualityOptions::default()));
        assert!(SourceGameQualityOptions::from_condition(Unknown).is_none());
    }
}
'''
p.write_text(s,encoding="utf-8")

# Apply the confirmed ParseParticleEffect gate to the four source autumn
# emitters only. Source Sequention has its own gate; the autumn layersun
# is Type=Picture and must not be disabled by SequencesOff.
quality_scene=ET.parse(xml).getroot()
assert sum(o.tag=="NewParticleEffect" for layer in quality_scene.findall("Layer") for o in layer)==4
assert not any(o.get("Type")=="Sequention" for layer in quality_scene.findall("Layer") for o in layer)
qdata=load(D/"autumn_game_quality.json")
qdata["native_consumer_regions"]=game_quality_consumer_regions
qdata["location_particle_parser_gate"]="0x3132c34"
qdata["sequence_parser_gate"]="0x312eb2c"
qdata["sequence_reset"]="0x33c132c..0x33c1330"
qdata["autumn_sequence_count"]=0
save(D/"autumn_game_quality.json",qdata)
p=R/"src/autumn_leaf_depth.rs";s=p.read_text(encoding="utf-8")
s=replace(s,"app.init_resource::<OriginalQualitySelection>().init_resource::<LeafGpuCapabilities>()",
    "app.init_resource::<LocationQualityFlags>().init_resource::<OriginalQualitySelection>().init_resource::<LeafGpuCapabilities>()")
s+=r'''
/// The game-side parser flags are independent of Unity shader keywords.
/// Default is the source configuration's HIGH condition (0 < 1).
/// The persisted/runtime selector is not yet attached.
#[derive(Resource,Default)]
pub(crate) struct LocationQualityFlags{
    options:SourceGameQualityOptions,
}
impl LocationQualityFlags{
    pub(crate) fn set_source_condition(&mut self,condition:GameQualityCondition)->bool{
        let Some(options)=SourceGameQualityOptions::from_condition(condition)else{return false;};
        self.options=options;true
    }
    pub(crate) fn particles_allowed(&self)->bool{!self.options.particles_off}
    pub(crate) fn sequences_allowed(&self)->bool{!self.options.sequences_off}
}
#[cfg(test)]mod source_location_quality_gate_tests{
    use super::*;
    #[test]fn decorative_parser_flags_are_independent_of_soft_particles(){
        let mut flags=LocationQualityFlags::default();
        assert!(flags.particles_allowed()&&flags.sequences_allowed());
        for mode in [GameQualityCondition::Low,GameQualityCondition::Medium]{
            assert!(flags.set_source_condition(mode));
            assert!(!flags.particles_allowed()&&!flags.sequences_allowed());
        }
        assert!(!flags.set_source_condition(GameQualityCondition::Unknown));
        assert!(!flags.particles_allowed());
        assert!(flags.set_source_condition(GameQualityCondition::High));
        assert!(flags.particles_allowed()&&flags.sequences_allowed());
        assert!(!OriginalQualitySelection::default().soft_requested());
    }
}
'''
p.write_text(s,encoding="utf-8")
p=R/"src/original_dojo.rs";s=p.read_text(encoding="utf-8")
s=replace(s,"pub fn animate_leaves(preview:Res<Preview>,clock:Res<crate::live_arenas::AutumnLeafClock>,",
    "pub fn animate_leaves(quality:Res<crate::autumn_leaf_depth::LocationQualityFlags>,preview:Res<Preview>,clock:Res<crate::live_arenas::AutumnLeafClock>,")
s=replace(s,"for (mut f,mut n,mut img,mut tr,mut vis) in &mut q{",
    "for (mut f,mut n,mut img,mut tr,mut vis) in &mut q{\n  if !quality.particles_allowed(){*vis=Visibility::Hidden;continue;}")
p.write_text(s,encoding="utf-8")
p=R/"src/live_arenas.rs";s=p.read_text(encoding="utf-8")
s=replace(s,"pub fn fixed_autumn_leaves(session:Res<Session>,mut clock:ResMut<AutumnLeafClock>,",
    "pub fn fixed_autumn_leaves(quality:Res<crate::autumn_leaf_depth::LocationQualityFlags>,session:Res<Session>,mut clock:ResMut<AutumnLeafClock>,")
s=replace(s," let home=session.screen==crate::campaign::Screen::Home;",
    " if !quality.particles_allowed(){\n  clock.home_ticks=0;clock.home_active=false;\n  if let Some(mut scene)=scene{scene.autumn_ticks=0;}\n  return;\n }\n let home=session.screen==crate::campaign::Screen::Home;")
p.write_text(s,encoding="utf-8")

# User-authorized visual comparison only. Keep the strict native contract
# and old local-depth switch OFF; a separately named experiment uses real
# GPU depth rasterization of fully opaque, source-verified art rectangles.
# The depth-writer classification and runtime camera are NOT native-proven.
home_depth_manifest["experimental_home_depth_enabled"]=True
home_depth_manifest["experimental_home_depth_policy"]="Explicit comparison mode: actual GPU Depth32Float, source local Z and fully opaque original art. Proxy occluders are not verified Unity depth writers. Strict original contract remains disabled."
save(D/"autumn_home_depth_source.json",home_depth_manifest)
p=R/"src/autumn_leaf_depth.rs";s=p.read_text(encoding="utf-8")
s=replace(s,"    port_local_depth_enabled:bool,\n    native_camera:",
    "    port_local_depth_enabled:bool,\n    #[serde(default)] experimental_home_depth_enabled:bool,\n    native_camera:")
s=replace(s,"    if !quality.soft_requested()||!caps.supports(size,1,false){*frame=HomeDepthFrame::default();return;}",
    "    if !caps.supports(size,1,false)||(!quality.soft_requested()&&!source.experimental_home_depth_enabled){*frame=HomeDepthFrame::default();return;}")
s=replace(s,"        if !source.opaque_draw_list_verified||!source.native_opaque_assignment_verified{return None;}",
    "        if !quality.soft_requested()||!source.opaque_draw_list_verified||!source.native_opaque_assignment_verified{return None;}")
s=replace(s,"    if !source.port_local_depth_enabled{frame.port_layers.clear();return;}",
    "    if !source.experimental_home_depth_enabled{frame.port_layers.clear();return;}")
# A clear-only pass is visually identical to the normal material. Avoid
# unnecessary allocations and preserve ordinary leaves in that case.
s=replace(s,"        let image=match frame.port_layers.get(&layer_id).filter(|r|r.capture.size==size){",
    "        if triangles.is_empty()||!valid_opaque_triangles(&triangles){frame.port_layers.remove(&layer_id);continue;}\n        let image=match frame.port_layers.get(&layer_id).filter(|r|r.capture.size==size){")
# Do not hide a normal leaf until a GPU pass has actually produced its
# particular target. Share readiness between main and render worlds.
s=replace(s,"struct HomeDepthPipeline(CachedRenderPipelineId);",
r'''struct HomeDepthPipeline(CachedRenderPipelineId);
#[derive(Resource,Default,Clone)]
struct HomeDepthReady(std::sync::Arc<std::sync::Mutex<std::collections::HashSet<bevy::asset::AssetId<Image>>>>);
impl HomeDepthReady{
    fn contains(&self,image:&Handle<Image>)->bool{
        self.0.lock().map(|ids|ids.contains(&image.id())).unwrap_or(false)
    }
    fn mark(&self,image:&Handle<Image>){
        if let Ok(mut ids)=self.0.lock(){ids.insert(image.id());}
    }
    fn retain_frame(&self,frame:&HomeDepthFrame){
        if let Ok(mut ids)=self.0.lock(){
            ids.retain(|id|frame.capture.as_ref().is_some_and(|c|c.image.id()==*id)||
                frame.port_layers.values().any(|l|l.capture.image.id()==*id));
        }
    }
}''')
s=replace(s,"app.init_resource::<LocationQualityFlags>().init_resource::<OriginalQualitySelection>()",
    "app.init_resource::<HomeDepthReady>().init_resource::<LocationQualityFlags>().init_resource::<OriginalQualitySelection>()")
s=replace(s,"        app.world_mut().insert_resource(caps);\n        if let Some(render)=app.get_sub_app_mut(RenderApp){\n            render.world_mut().insert_resource(caps);",
    "        app.world_mut().insert_resource(caps);\n        let ready=app.world().resource::<HomeDepthReady>().clone();\n        if let Some(render)=app.get_sub_app_mut(RenderApp){\n            render.world_mut().insert_resource(caps);\n            render.world_mut().insert_resource(ready);")
s=replace(s,"    frame:Res<HomeDepthFrame>,mut materials:ResMut<Assets<HomeSoftLeafMaterial>>,",
    "    frame:Res<HomeDepthFrame>,ready:Res<HomeDepthReady>,mut materials:ResMut<Assets<HomeSoftLeafMaterial>>,")
s=replace(s,"    for (entity,leaf,mut image,visibility,existing) in &mut leaves{",
    "    ready.retain_frame(&frame);\n    for (entity,leaf,mut image,visibility,existing) in &mut leaves{")
s=replace(s,"            home_material_parameters(&frame,leaf.source_slot(),size)",
    "            home_material_parameters(&frame,leaf.source_slot(),size).filter(|(_,depth)|ready.contains(depth))")
# Mark the target only after issuing the pass, not after allocation.
needle="                pass.draw(0..vertices.len() as u32,0..1);\n            }\n        }"
s=replace(s,needle,"                pass.draw(0..vertices.len() as u32,0..1);\n            }\n            drop(pass);\n            if let Some(ready)=world.get_resource::<HomeDepthReady>(){ready.mark(&capture.image);}\n        }")
s+=r'''
#[cfg(test)]mod experimental_home_depth_tests{
    use super::*;
    #[test]fn experiment_does_not_claim_native_activation(){
        let source=source_home_depth();
        assert!(source.experimental_home_depth_enabled);
        assert!(!source.port_local_depth_enabled);
        assert!(!source.native_opaque_assignment_verified);
        assert!(!OriginalQualitySelection::default().soft_requested());
    }
    #[test]fn no_gpu_pass_no_soft_material(){
        let ready=HomeDepthReady::default();
        let image:Handle<Image>=Handle::default();
        assert!(!ready.contains(&image));
        ready.mark(&image);
        assert!(ready.contains(&image));
        ready.retain_frame(&HomeDepthFrame::default());
        assert!(!ready.contains(&image));
    }
}
'''
p.write_text(s,encoding="utf-8")
depth_contract["gpu_bridge"]["experimental_home"]="User-authorized GPU comparison mode. Source orange material only, original local Z, fully opaque source art proxies, adapter and viewport checks, normal leaves until depth target rendered. Native material assignment, quality selection and absolute camera unverified."
save(D/"autumn_leaf_depth_contract.json",depth_contract)
