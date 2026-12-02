"""CPU reference/structural check, not a Rust or GPU test."""
from pathlib import Path
import numpy as np
ROOT=Path(__file__).resolve().parents[1]
r=(ROOT/'analysis/motion_blur_preview25_reference.rs').read_text(); s=(ROOT/'assets/shaders/global_motion_blur_preview25.wgsl').read_text()
assert 'NodeUi::UiPass, BlurLabel, Node2d::Upscaling' in r
assert 'post.source_texture, &h.texture' in r and 'post.destination_texture, &h.texture' not in r
assert 'dt > 0.085' in r and 'h.size != size' in r and 'h.entity != entity' in r
assert 'GlobalMotionBlur' in (ROOT/'src/assets.rs').read_text()
assert 'GlobalMotionBlur' not in (ROOT/'src/menu_preview.rs').read_text()
assert 'motion_blur::MotionBlurPlugin' in (ROOT/'src/lib.rs').read_text()
assert 'if change < 0.008 { return raw; }' in s and 'raw.a' in s
assert 'FilterMode::Linear' in r and 'TextureUsages::COPY_DST | TextureUsages::TEXTURE_BINDING' in r

def smooth(a,b,x):
    z=np.clip((x-a)/(b-a),0,1); return z*z*(3-2*z)
def sample(im,x,y):
    x=np.clip(x,0,im.shape[1]-1);y=np.clip(y,0,im.shape[0]-1)
    i=np.floor(x).astype(int);j=np.floor(y).astype(int)
    u=(x-i)[...,None];v=(y-j)[...,None]; i1=np.minimum(i+1,im.shape[1]-1);j1=np.minimum(j+1,im.shape[0]-1)
    return (im[j,i]*(1-u)+im[j,i1]*u)*(1-v)+(im[j1,i]*(1-u)+im[j1,i1]*u)*v

def ref(cur,old,dt,height):
    t=np.clip(1/90/max(dt,1/240),.2,1);scale=np.clip(height/720,.6,2);radius=2*scale
    h,w,_=cur.shape;y,x=np.mgrid[:h,:w].astype(float)
    lum=lambda a:a@np.array([.2126,.7152,.0722]); c=cur[:,:,:3];p=old[:,:,:3];change=np.max(np.abs(c-p),axis=-1)
    gx=lum(sample(c,x+radius,y)-sample(c,x-radius,y)+sample(p,x+radius,y)-sample(p,x-radius,y))/(4*radius)
    gy=lum(sample(c,x,y+radius)-sample(c,x,y-radius)+sample(p,x,y+radius)-sample(p,x,y-radius))/(4*radius)
    g2=gx*gx+gy*gy; k=-lum(c-p)/(g2+.0015);vx=k*gx;vy=k*gy; speed=np.hypot(vx,vy)
    factor=np.minimum(1,9*scale/np.maximum(speed,.001))*t
    vx*=factor;vy*=factor
    assert np.max(np.hypot(vx,vy))<=9*scale*t+1e-10
    activity=smooth(.008,.10,change);conf=smooth(.001,.018,g2)
    streak=c*.36
    for a,b in [(0.25,.25),(.5,.18),(.75,.12),(1.,.09)]:streak+=sample(c,x-a*vx,y-a*vy)*b
    w1=(activity*conf*.92)[...,None];direct=c*(1-w1)+streak*w1
    weight=(.22*t*activity*(1-.6*conf)*(1-.45*smooth(.45,.95,change)))[...,None]
    result=direct*(1-weight)+p*weight
    result=np.where((change<.008)[...,None],c,result)
    return np.concatenate([result,cur[:,:,3:]],axis=-1)

rng=np.random.default_rng(25)
count=0; modified=0
for fps in [24,30,45,60,90,120,144,240]:
    for height in [360,480,720,1080,1440,2160]:
        for dx,dy in [(0,0),(1,0),(4,0),(-5,0),(0,4),(3,-3),(12,9)]:
            a=np.ones((32,48,4));a[:,:,:3]=rng.uniform(.20,.35,(32,48,3));a[10:22,16:24,:3]=.015;a[1:4,2:15,:3]=.95
            b=a.copy()
            if dx or dy:
                b[10:22,16:24,:3]=.28
                b[10+dy:22+dy,16+dx:24+dx,:3]=.015
            out=ref(b,a,1/fps,height)
            assert np.isfinite(out).all() and out.min()>=-1e-10 and out.max()<=1+1e-10
            assert np.array_equal(out[:,:,3],b[:,:,3])
            assert np.array_equal(out[1:4,2:15],b[1:4,2:15])
            unchanged=np.max(np.abs(a[:,:,:3]-b[:,:,:3]),axis=-1)<.008
            assert np.array_equal(out[unchanged],b[unchanged])
            if dx or dy:
                assert np.max(np.abs(out-b))>.001; modified+=1
            else:assert np.array_equal(out,b)
            count+=out.shape[0]*out.shape[1]
a=rng.random((16,16,4)); b=rng.random((16,16,4))
assert not np.array_equal(ref(b,a,1/60,720),b)
assert np.array_equal(ref(b,b,1/60,720),b)
print(f'Global blur CPU reference: {count} pixel cases, {modified} moving scenarios, static UI and alpha exact; no recursive history. Rust/GPU not executed.')
