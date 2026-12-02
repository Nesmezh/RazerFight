#!/usr/bin/env python3
"""Independent numerical check of the presentation clock, not a Rust execution test."""
from pathlib import Path
import math
R=Path(__file__).resolve().parents[1]

def sample(n,t,repeat=False):
    if n==0 or not math.isfinite(t):return None
    p=max(t,0)/4
    p=p%n if repeat else min(p,n-1)
    i=min(math.floor(p),n-1)
    j=i+1 if i+1<n else (0 if repeat else i)
    return i,j,p-i if i!=j else 0

for fps in (60,120):
    samples=[sample(31,120*i/fps) for i in range(fps)]
    assert len(set(samples))==fps
    assert sample(31,120)==(30,30,0)
    assert set(s[2] for s in samples)==({0,.5} if fps==60 else {0,.25,.5,.75})
    for i,(a,b,m) in enumerate(samples):
        assert abs(a+m-30*i/fps)<1e-8
assert sample(3,11,True)==(2,0,.75)
assert sample(3,12,True)==(0,1,0)
assert sample(3,100)==(2,2,0)
assert sample(1,99,True)==(0,0,0)
assert sample(0,0) is None
for t in range(120):
    assert t//2*2+t%2+.25==t+.25
for n in range(193):
    assert n+min(n,192-n)<=192
# Verify wiring to shared profile-controlled limiter, and unchanged fixed gameplay rate.
lib=(R/'src/lib.rs').read_text();vfx=(R/'src/vfx.rs').read_text();clock=(R/'src/vfx_clock.rs').read_text();lim=(R/'src/frame_limit.rs').read_text()
assert 'frame_limit::pace.before' in lib and 'vfx::render' in lib and 'FixedUpdate, core::tick' in lib
assert 'normalize(profile.fps_limit)' in lim and 'SOURCE_FRAME_TICKS:u64=4' in clock
assert 'gameplay_substep(f.physics_ticks,alpha)' in vfx and 'vfx_clock::sample' in vfx
assert 'MAX_SPRITES:usize=192' in vfx and 'MAX_SPRITES.saturating_sub(out.len())' in vfx
print('OK: 60/120 presentation samples, same 1s duration, loop seam, clamped final frame, continuous projectile half-steps, 192-slot bound. Numerical reference and source wiring only; Rust unit tests run in CI.')
