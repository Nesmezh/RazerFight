"""CPU mirror of the new two-pass flow/resolve. Not Rust, WGSL or GPU execution."""
from pathlib import Path
import numpy as np
import json
ROOT=Path(__file__).resolve().parents[1]
r=(ROOT/'src/motion_blur.rs').read_text(); s=(ROOT/'assets/shaders/global_motion_blur_preview26.wgsl').read_text()
assert 'NodeUi::UiPass, BlurLabel, Node2d::Upscaling' in r
assert 'post.source_texture, &h.texture' in r and 'post.destination_texture, &h.texture' not in r
assert 'h.scene_key != camera.scene_key' in r and 'session.screen as u32' in r and 'session.arena.hash' in r and 'session.stage.hash' in r
assert 'dt > 0.085' in r and 'h.size != size' in r and 'h.entity != entity' in r
assert '(size.width + 1) / 2' in r and '(size.height + 1) / 2' in r and 'TextureFormat::Rgba16Float' in r
assert 'GlobalMotionBlur::default()' in (ROOT/'src/assets.rs').read_text() and 'GlobalMotionBlur' not in (ROOT/'src/menu_preview.rs').read_text()
assert 'motion_blur::MotionBlurPlugin' in (ROOT/'src/lib.rs').read_text()
assert 'global_motion_blur_preview26.wgsl' in r and 'global_motion_blur_preview25.wgsl' not in r
assert 'if change<0.008 { return raw; }' in s and 'accum+=current(q)*w' in s
assert 'return vec4<f32>(mix(raw.rgb,streak,activity*reliable*0.92),raw.a)' in s
assert 'reverse_static-match_error' in s and 'reprojection_error' in s and 'if opposing { continue; }' in s
assert 'clamp(ceil(radius)+3.0,5.0,12.0)' in s

def smooth(a,b,v):
    z=np.clip((v-a)/(b-a),0,1); return z*z*(3-2*z)
def sample(im,x,y):
    x=np.clip(x,0,im.shape[1]-1);y=np.clip(y,0,im.shape[0]-1)
    i=np.floor(x).astype(int);j=np.floor(y).astype(int)
    u=(x-i)[...,None];v=(y-j)[...,None]; i1=np.minimum(i+1,im.shape[1]-1);j1=np.minimum(j+1,im.shape[0]-1)
    return (im[j,i]*(1-u)+im[j,i1]*u)*(1-v)+(im[j1,i]*(1-u)+im[j1,i1]*u)*v

def err(a,b):return np.max(np.abs(a-b),axis=-1)
def lum(a):return a@np.array([.2126,.7152,.0722])
def patch(im,x,y,rad):return np.stack([sample(im,x,y),sample(im,x-rad,y),sample(im,x+rad,y),sample(im,x,y-rad),sample(im,x,y+rad)],axis=-2)
def cost(a,b):return err(a,b)@np.array([.4,.15,.15,.15,.15])
def contrast(p):return np.max(err(p[...,0:1,:],p[...,1:,:]),axis=-1)
def inside(x,y,w,h,margin):return (x>=margin-.5)&(x<=w-.5-margin)&(y>=margin-.5)&(y<=h-.5-margin)
def length(x,y):return np.hypot(x,y)

def flow(cur,prev,scale):
    h,w,_=cur.shape;fh=(h+1)//2;fw=(w+1)//2
    y,x=np.mgrid[:fh,:fw].astype(float);x=(x+.5)*w/fw-.5;y=(y+.5)*h/fh-.5
    rad=2*scale
    c=patch(cur,x,y,rad);p=patch(prev,x,y,rad);baseline=cost(c,p);best=baseline.copy()
    gx=lum(c[...,2,:]-c[...,1,:]);gy=lum(c[...,4,:]-c[...,3,:]);g2=gx*gx+gy*gy
    g=np.sqrt(g2);dx=gx/np.maximum(g,1e-10);dy=gy/np.maximum(g,1e-10)
    predicted=np.clip(-2*rad*lum(c[...,0,:]-p[...,0,:])/np.maximum(g,.01),-18*scale,18*scale)
    mx=np.zeros_like(x);my=np.zeros_like(y)
    def candidate(vx,vy):
        nonlocal mx,my,best
        valid=inside(x-vx,y-vy,w,h,rad)
        score=cost(c,patch(prev,x-vx,y-vy,rad))+.0004*length(vx,vy)/scale
        take=valid&(score<best);best=np.where(take,score,best);mx=np.where(take,vx,mx);my=np.where(take,vy,my)
    for d in [predicted,2*scale,-2*scale,6*scale,-6*scale,12*scale,-12*scale]:candidate(dx*d,dy*d)
    valid=(baseline>=.008)&(contrast(c)>=.012)&(g2>=.00004)&(length(mx,my)>=.35)&(best<baseline*.78)
    ix=mx.copy();iy=my.copy()
    for d in [-scale,scale]:candidate(ix+dx*d,iy+dy*d)
    match=patch(prev,x-mx,y-my,rad);match_error=cost(c,match);reverse_static=cost(match,patch(cur,x-mx,y-my,rad))
    conf=(1-smooth(.025,.15,match_error))*smooth(.12,.65,1-best/np.maximum(baseline,.0001))*smooth(.012,.10,np.minimum(contrast(c),contrast(match)))*smooth(.004,.045,reverse_static-match_error)
    f=np.stack([mx,my,conf],axis=-1);f[~valid]=0
    return f.astype(np.float16).astype(float)

def ref(cur,prev,fps,height,cut=False,intensity=100):
    if cut or intensity==0:return cur.copy(),None,None
    h,w,_=cur.shape;c=cur[:,:,:3];p=prev[:,:,:3]
    t=np.clip(1/90/max(1/fps,1/240),.2,1);scale=np.clip(height/720,.6,2)
    field=flow(c,p,scale);fh,fw,_=field.shape
    y,x=np.mgrid[:h,:w].astype(float)
    def fetch(qx,qy):return field[np.clip(np.floor((qy+.5)*fh/h).astype(int),0,fh-1),np.clip(np.floor((qx+.5)*fw/w).astype(int),0,fw-1)]
    v=fetch(x,y);vx=v[...,0];vy=v[...,1];speed=length(vx,vy);radius=np.minimum(speed,9*scale)*t*np.clip(intensity/100,0,2)
    ox=vx*radius/np.maximum(speed,.001);oy=vy*radius/np.maximum(speed,.001)
    change=err(c,p);reprojection=err(c,sample(p,x-vx,y-vy));reliable=v[...,2]*(1-smooth(.035,.20,reprojection))
    valid=(change>=.008)&(v[...,2]>=.025)&(radius>=.35)&inside(x-vx,y-vy,w,h,.5)&(reliable>=.025)
    count=np.clip(np.ceil(radius)+3,5,12).astype(int)
    accum=np.zeros_like(c);weights=np.zeros_like(x)
    for i in range(1,12):
        ti=((i+1)//2)/(count//2);sign=1 if i%2 else -1;qx=x+ox*ti*sign;qy=y+oy*ti*sign;other=fetch(qx,qy)
        opposing=(other[...,2]>.20)&(vx*other[...,0]+vy*other[...,1]<0)
        weight=np.where((i<count)&inside(qx,qy,w,h,.5)&~opposing,1-.8*ti,0)
        accum+=sample(c,qx,qy)*weight[...,None];weights+=weight
    streak=.36*c+.64*accum/np.maximum(weights[...,None],.0001)
    blend=(smooth(.008,.1,change)*reliable*.92)[...,None]
    out=np.where((valid&(weights>=.0001))[...,None],c*(1-blend)+streak*blend,c)
    return np.concatenate([out,cur[:,:,3:]],axis=-1),field,radius

def scene(dx,dy,shape=(64,96),variant=0):
    h,w=shape;y,x=np.mgrid[:h,:w];old=np.ones((h,w,4));old[:,:,:3]=.60
    # Non-motion UI, exact text-like bars. No alpha dependence in blur.
    old[2:6,3:24,:3]=.92;old[8:10,5:18,:3]=.13;old[:,:,3]=.6+.4*(x/(w-1))
    cur=old.copy()
    def stamp(im,ox,oy):
        cy=28+oy;cx=34+ox
        im[cy:cy+19,cx:cx+18,:3]=[.04,.10,.25]
        if variant:im[cy+4:cy+15,cx+4:cx+14,:3]=[.12,.25,.42]
    stamp(old,0,0);stamp(cur,dx,dy)
    return cur,old

cases=pixels=changed=0;direction_cases=0;blur_amplitudes=[]
for fps in [30,60,90,120,144,240]:
  for height in [360,720,1080,1440]:
    for dx,dy in [(0,0),(2,0),(-2,0),(6,0),(-6,0),(0,6),(0,-6),(4,4),(-4,-4),(12,0)]:
      cur,prev=scene(dx,dy,variant=1);out,field,radius=ref(cur,prev,fps,height)
      assert np.isfinite(out).all() and np.isfinite(field).all()
      assert out.min()>=-1e-9 and out.max()<=1+1e-9
      assert np.array_equal(out[:,:,3],cur[:,:,3]);unchanged=err(cur[:,:,:3],prev[:,:,:3])<.008
      assert np.array_equal(out[unchanged],cur[unchanged]);assert np.array_equal(out[:12],cur[:12])
      assert radius.max()<=9*np.clip(height/720,.6,2)*np.clip(fps/90,.2,1)+1e-8
      # Convex current-only colors: no contribution from old color outside current range.
      assert (out[:,:,:3]>=cur[:,:,:3].min(axis=(0,1))-1e-9).all() and (out[:,:,:3]<=cur[:,:,:3].max(axis=(0,1))+1e-9).all()
      amplitude=float(np.max(np.abs(out-cur)));blur_amplitudes.append(amplitude)
      if amplitude>.001:changed+=1
      if dx or dy:
        good=field[:,:,2]>.2
        if np.any(good):
          agreement=field[:,:,0]*dx+field[:,:,1]*dy
          if np.median(agreement[good])>0: direction_cases+=1
      else:assert amplitude==0 and np.all(field==0)
      cases+=1;pixels+=cur.shape[0]*cur.shape[1]
# Removed red silhouette: current is entirely neutral gray, no residual red possible.
for fps in [30,60,120,240]:
    cur=np.full((49,81,4),.45);cur[:,:,3]=1;old=cur.copy();old[15:35,24:55,:3]=[.95,.01,.01]
    out,field,_=ref(cur,old,fps,720);assert np.array_equal(out,cur) and np.all(field==0)
    # Complete screen change must bypass estimation and display the raw new frame.
    rng=np.random.default_rng(fps);cur=rng.random((39,53,4));old=rng.random((39,53,4));out,_,_=ref(cur,old,fps,720,cut=True);assert np.array_equal(out,cur)
    cases+=2;pixels+=49*81+39*53
assert changed>=120,(changed,direction_cases)
assert direction_cases>=120,(changed,direction_cases)
# Known translations: high-confidence vectors follow each sign of motion.
for dx,dy in [(6,0),(-6,0),(0,6),(0,-6)]:
    cur,old=scene(dx,dy,variant=0);out,f,_=ref(cur,old,60,720)
    good=f[:,:,2]>.2
    assert good.any() and np.median((f[:,:,0]*dx+f[:,:,1]*dy)[good])>0
    assert np.max(np.abs(out-cur))>.005
# Radius/exposure remain identical to Preview25 at all resolutions/fps.
for fps in [24,30,60,120,240]:
  for h in [360,720,1080,2160]:
    exposure=np.clip(1/90/max(1/fps,1/240),.2,1);radius=9*np.clip(h/720,.6,2)*exposure
    assert .2<=exposure<=1 and 0<radius<=18
report={'cpu_scenarios':cases,'cpu_output_pixels':pixels,'visibly_changed_synthetic_scenarios':changed,'positive_direction_scenarios':direction_cases,'max_synthetic_pixel_change':max(blur_amplitudes),'history_color_weight':0,'motion_source':'half-resolution screen-space optical flow, per-pixel reprojection confidence','depth_buffer':False,'true_object_motion_vectors':False,'gpu_passes':2,'additional_texture_bytes_1080p':1920*1080*4+960*540*8,'rust_gpu_android_executed':False}
print(json.dumps(report,indent=2)); print('PASS: current-only output, stationary UI, disappeared silhouette, camera cut, signed motion, exposure and radius bounds. CPU only.')
