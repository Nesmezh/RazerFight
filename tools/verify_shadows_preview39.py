#!/usr/bin/env python3
"""Independent numerical references, source provenance and wiring; no GPU/Rust execution."""
import itertools, math, hashlib, json
from pathlib import Path
R=Path(__file__).resolve().parents[1]
read=lambda p:(R/p).read_text()
W,H=512,64
FLOOR=-174.;LEFT=-1024.;DX=4.;DY=2.;GROUND_ROW=48.
def slope(center,lights):
    n=.22;d=1.
    for x,y,r,power in lights:
        dx=center[0]-x;dy=center[1]-y
        a=max(0,min(1,1-(dx*dx+dy*dy)/(r*r)))
        w=a*a*max(0,min(1,power))*4
        n+=max(-1.1,min(1.1,dx/max(85,abs(y-FLOOR))))*w;d+=w
    return n/d
def project(p,s):
    h=max(0,min(650,p[1]-FLOOR));return ((p[0]+h*s-LEFT)/DX,GROUND_ROW-h*.085/DY)
def span(a,b,width):
    if not math.isfinite(a) or not math.isfinite(b) or a>b or b<.5 or a>width-.5:return range(0)
    return range(max(0,math.ceil(a-.5)),min(width-1,math.floor(b-.5))+1)
def raster(p):
    result=set()
    for row in span(min(y for x,y in p),max(y for x,y in p),H):
        y=row+.5;xs=[]
        for (x0,y0),(x1,y1) in zip(p,p[1:]+p[:1]):
            if y0<=y<y1 or y1<=y<y0:xs.append(x0+(x1-x0)*(y-y0)/(y1-y0))
        if xs:result.update((x,row) for x in span(min(xs),max(xs),W))
    return result
def contact(p):
    h=[v[1]-FLOOR for v in p];mi=min(h)
    if mi>=24:return {},0
    xs=[]
    for i,j in [(0,1),(1,2),(2,0)]:
        if h[i]<24:xs.append(p[i][0])
        if (h[i]<24)!=(h[j]<24):xs.append(p[i][0]+(p[j][0]-p[i][0])*(24-h[i])/(h[j]-h[i]))
    strength=(1-max(0,mi)/24)*255
    return set(span((min(xs)-LEFT-3)/DX,(max(xs)-LEFT+3)/DX,W)),strength
n=0
for cx,cy,lx,ly,r,power,h in itertools.product((-280,0,280),(-100,0,100),(-360,-100,0,100,360),(-120,0,150),(55,220,850),(0,.1,.65,1),(0,10,120,350)):
    s=slope((cx,cy),[(lx,ly,r,power)]);assert -1.1<=s<=1.1
    p=project((cx,FLOOR+h),s);assert all(map(math.isfinite,p));assert abs(p[1]-(48-h*.085/2))<1e-10
    if not h:assert p==project((cx,FLOOR),-s)
    if not power or (cx-lx)**2+(cy-ly)**2>=r*r:assert s==.22
    if lx>cx:assert s<=.22+1e-10
    n+=1
assert slope((0,0),[(100,50,500,1)])<0<slope((0,0),[(-100,50,500,1)])
triangles=0
# Exact independent half-plane reference for non-boundary pixel centers.
for ox,oy,a,b in itertools.product((-10,0,10,250,506),(-10,0,12,58),(2,8,21),(3,9,20)):
    p=[(ox+.13,oy+.07),(ox+a+.13,oy+.07),(ox+.13,oy+b+.07)];m=raster(p)
    ref={(x,y) for x in range(max(0,ox-1),min(W,ox+a+2)) for y in range(max(0,oy-1),min(H,oy+b+2)) if x+.5>=p[0][0] and y+.5>=p[0][1] and (x+.5-p[0][0])/a+(y+.5-p[0][1])/b<=1}
    assert m==ref and m==raster(p[::-1]) and m|m==m
    triangles+=1
contacts=0
for x,w,h1,h2,h3 in itertools.product((-1030,-200,0,200,1030),(1,12,40),(-10,0,12,24,40),(0,12,24,60),(0,12,24,60)):
    p=[(x,FLOOR+h1),(x+w,FLOOR+h2),(x-w,FLOOR+h3)];cols,power=contact(p);rev,revpower=contact(p[::-1]);assert cols==rev and abs(power-revpower)<1e-9
    assert 0<=power<=255
    if min(h1,h2,h3)>=24:assert not cols and power==0
    contacts+=1
composition=0
for c,soft,y in itertools.product(range(0,256,5),range(0,256,5),range(H)):
    g=max(0,1-((y+.5-48)*2/11)**2)**2
    a=max(round(soft*34/255),round(c/255*g*65));assert 0<=a<=65
    if abs((y+.5-48)*2)>=11:assert a==round(soft*34/255)
    if c==soft==0:assert a==0
    composition+=1
# Original extracted builtin shader retained verbatim; not executed by this port.
obj=next(x for x in json.loads(read('analysis/shaders_preview37_report.json'))['objects'] if x['name']=='Hidden/Internal-ScreenSpaceShadows')
source=R/'source_data/shaders_preview37'/obj['file'];assert hashlib.sha256(source.read_bytes()).hexdigest()==obj['sha256']
programs=[x for p in obj['programs'] for x in p['glsl']]
for p in programs:assert hashlib.sha256((R/'source_data/shaders_preview37'/p['file']).read_bytes()).hexdigest()==p['sha256']
s=read('src/shadow_mask.rs');r=read('src/rendering.rs');l=read('src/lib.rs')
for token in ('t.transform_point','lights.0','chunks_exact(3)','mask[row*W+l..=row*W+r].fill(255)','cast.max(ground)','mask.cast!=mask.last_cast','!session.battle_visible()||!fight.ready','Visibility::Hidden','image.data.as_deref()','Contact' if False else 'CONTACT_HEIGHT') :assert token in s,token
for token in ('ShadowCaster(i)','ShadowCaster(i+2)','ShadowCaster(i+4)','ShadowCaster(i+6)','ShadowCaster(i+8)'):assert token in r,token
assert 'rendering::render_shadows.after(dynamic_lighting::collect).after(rendering::render_dropped)' in l
assert 'shadow_mask::setup' in l
report={'projection_cases':n,'triangle_cases':triangles,'contact_cases':contacts,'composition_cases':composition,'total':n+triangles+contacts+composition,'mask_size':[W,H],'mesh_caster_slots':16,'static_prop_slots':2,'source_shader':obj['name'],'source_shader_sha256':obj['sha256'],'source_glsl_records_verified':len(programs),'runtime':'reconstructed planar CPU raster + Sprite; native shadow map not implemented','rust_gpu_android':'not tested'}
(R/'analysis/shadows_preview39_report.json').write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps(report))
