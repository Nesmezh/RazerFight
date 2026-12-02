#!/usr/bin/env python3
"""Compare matched screenshots taken on the same device, scale and UI state."""
import argparse,json,pathlib
from PIL import Image,ImageChops,ImageStat
p=argparse.ArgumentParser();p.add_argument('original',type=pathlib.Path);p.add_argument('port',type=pathlib.Path);p.add_argument('--diff',type=pathlib.Path);a=p.parse_args()
with Image.open(a.original) as i, Image.open(a.port) as j:
 x,y=i.convert('RGB'),j.convert('RGB');assert x.size==y.size,'Match resolution and crop before comparison'
 d=ImageChops.difference(x,y);hist=d.histogram();n=x.width*x.height
 err=sum(ImageStat.Stat(d).mean)/3;mask=ImageChops.lighter(ImageChops.lighter(d.getchannel('R'),d.getchannel('G')),d.getchannel('B'));changed=n-mask.histogram()[0]
 print(json.dumps({'size':x.size,'mean_absolute_rgb_error_0_255':err,'pixels_different':changed,'fraction_different':changed/n},indent=2))
 if a.diff:d.save(a.diff)
