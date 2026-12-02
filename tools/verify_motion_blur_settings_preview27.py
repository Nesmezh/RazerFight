"""CPU settings and radius regression checks; no GPU or Android execution."""
from pathlib import Path
import json, contextlib, io, runpy
import numpy as np
ROOT=Path(__file__).resolve().parents[1]
read=lambda p:(ROOT/p).read_text()
r=read('src/motion_blur.rs'); s=read('assets/shaders/global_motion_blur_preview26.wgsl'); p=read('src/profile.rs'); m=read('src/menu.rs'); u=read('src/menu_fidelity.rs'); a=read('src/save_archive.rs')
assert 'pub motion_blur_percent:u16' in p and 'motion_blur_percent:100' in p
assert 'k!="motion_blur_percent"' in a and 'p.motion_blur_percent!=crate::motion_blur::normalize_intensity(p.motion_blur_percent)' in a
assert 'preview26_motion_blur_default_and_roundtrip' in a
assert 'Act::MotionBlur(-10)' in u and 'Act::MotionBlur(10)' in u and 'Act::MotionBlurReset' in u and 'Motion Blur: {value}%' in u
assert 'p.motion_blur_percent=next;changed=true' in m and 'p.motion_blur_percent=100;changed=true' in m and 'result=p.save()' in m
assert 'normalize_intensity(profile.motion_blur_percent)' in r and 'camera.intensity_percent = intensity' in r
assert 'h.uniform.set(shutter(dt, size.height, camera.intensity_percent))' in r
assert r.index('if camera.intensity_percent == 0') < r.index('let post = target.post_process_write()')
assert '*slot = None;' in r and 'f32::from(normalize_intensity(intensity_percent)) / 100.0' in r
assert 'let radius=min(speed,9.0*shutter.y)*shutter.x*clamp(shutter.z,0.0,2.0);' in s
def norm(n):return min(200,(min(200,n)+5)//10*10)
def adjust(n,d):return norm(max(0,min(200,norm(n)+d)))
for n in range(65536):assert norm(n) in range(0,201,10) and norm(norm(n))==norm(n)
for n in range(0,201,10):
    assert adjust(n,-10)==max(0,n-10);assert adjust(n,10)==min(200,n+10)
bind=json.loads(read('assets/data/ui20_fidelity16.json'))['bindings'];new=[.26,.735,.48,.15]
def overlaps(a,b):return max(a[0],b[0])<min(a[0]+a[2],b[0]+b[2]) and max(a[1],b[1])<min(a[1]+a[3],b[1]+b[3])
for key in ['music_button','sound_button','fps_slot','controls_slot','save_slot','back_slot']:assert not overlaps(new,bind[key]['rect']),key
assert not overlaps(new,[.375,.615,.2344,.105])
assert new[0]>.2179 and new[0]+new[2]<.7821 and new[1]+new[3]<1
with contextlib.redirect_stdout(io.StringIO()):ns=runpy.run_path(str(ROOT/'tools/verify_motion_blur_preview26.py'))
ref=ns['ref'];scene=ns['scene'];cases=pixels=0
for fps in [60,120]:
 for height in [720,1080]:
  for dx,dy in [(0,0),(6,0),(-6,0),(0,6),(4,4)]:
   cur,prev=scene(dx,dy,variant=1);base,_,radius=ref(cur,prev,fps,height)
   for intensity in [0,10,50,100,150,200]:
    out,field,rad=ref(cur,prev,fps,height,intensity=intensity)
    assert np.isfinite(out).all();assert np.array_equal(out[:,:,3],cur[:,:,3]);assert np.array_equal(out[:12],cur[:12]);assert out.min()>=-1e-9 and out.max()<=1+1e-9
    if intensity==0:assert np.array_equal(out,cur) and field is None and rad is None
    else:assert np.allclose(rad,radius*intensity/100)
    if intensity==100:assert np.array_equal(out,base)
    if not (dx or dy):assert np.array_equal(out,cur)
    cases+=1;pixels+=cur.shape[0]*cur.shape[1]
report={'range_percent':[0,200],'step_percent':10,'default_percent':100,'normalized_input_values':65536,'cpu_scenarios':cases,'cpu_output_pixels':pixels,'off_gpu_passes':0,'history_color_weight':0,'original_intensity_at_100_percent':True,'rust_gpu_android_executed':False}
print(json.dumps(report,indent=2));print('PASS: settings wiring, bounds, old saves default, layout, current-only intensity CPU mirror.')
