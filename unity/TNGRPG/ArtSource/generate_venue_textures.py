"""Original deterministic venue surfaces; the logo is the user's existing TNG artwork."""
from pathlib import Path
import argparse
import numpy as np
from PIL import Image,ImageDraw,ImageFont,ImageFilter
p=argparse.ArgumentParser();p.add_argument('--output',required=True);p.add_argument('--logo',required=True);args=p.parse_args()
out=Path(args.output);out.mkdir(parents=True,exist_ok=True)
rng=np.random.default_rng(20261129)
font='/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf'
def noise(n,scale):return rng.normal(0,scale,(n,n))
def save(name,rgb):Image.fromarray(np.uint8(np.clip(rgb,0,255))).save(out/(name+'.png'))
def surface(name,base,n=512,grain=4):
 a=np.zeros((n,n,3))+base;a+=noise(n,grain)[...,None];save(name,a)
surface('Concrete',[92,94,95],1024,7)
surface('Rubber',[30,32,35],512,3)
surface('Leather',[38,39,42],512,3)
# Tileable subtle pebbled normal detail; seam edges are not baked as geometry.
n=512;h=noise(n,.03);dx=np.roll(h,1,1)-np.roll(h,-1,1);dy=np.roll(h,1,0)-np.roll(h,-1,0)
normal=np.stack([128+dx*120,128+dy*120,np.full_like(h,250)],2);save('SurfaceNormal',normal)
# Weathered running-bond masonry.
n=1024;im=Image.new('RGB',(n,n),(57,56,54));d=ImageDraw.Draw(im)
for row in range(16):
 for col in range(-1,9):
  x=col*128+(64 if row%2 else 0);y=row*64
  c=int(rng.integers(-14,15));d.rounded_rectangle((x+3,y+3,x+124,y+59),3,fill=(116+c,83+c,65+c))
a=np.asarray(im).astype(float)+noise(n,4)[...,None];save('Brick',a)
# Floor planks with coherent grain, joins and restrained wear.
n=1024;yy,xx=np.mgrid[:n,:n];a=np.zeros((n,n,3),float)
for col in range(8):
 x0=col*128;color=np.array([117,83,53])+rng.uniform(-12,12);a[:,x0:x0+128]=color
 g=np.sin(yy[:,x0:x0+128]*.034+np.sin(xx[:,x0:x0+128]*.1)*2)*4+noise(n,1.5)[:,x0:x0+128]
 a[:,x0:x0+128]+=g[...,None];a[:,x0:x0+3]*=.45
 for joint in range(0,n,256):a[(joint+col*47)%n:(joint+col*47)%n+3,x0:x0+128]*=.6
save('Wood',a)
logo=Image.open(args.logo).convert('RGB')
# Canvas graphic is a printed surface, not a flat scene/background substitute.
n=2048;a=np.zeros((n,n,3))+[202,201,192];a+=noise(n,2.8)[...,None];canvas=Image.fromarray(np.uint8(np.clip(a,0,255)));d=ImageDraw.Draw(canvas)
d.rectangle((50,50,n-50,n-50),outline=(126,130,132),width=4)
mark=logo.resize((1100,487),Image.Resampling.LANCZOS);canvas.paste(mark,((n-1100)//2,(n-487)//2))
for y in (190,n-270):d.text((n//2,y),'EARNED NOT GIVEN',font=ImageFont.truetype(font,65),anchor='mt',fill=(49,49,50))
canvas.save(out/'Canvas.png')
logo.resize((1024,453),Image.Resampling.LANCZOS).save(out/'Brand.png')
# Leather heavy-bag wrap texture.
bag=Image.new('RGB',(1024,1024),(30,31,34));d=ImageDraw.Draw(bag)
for y in (35,990):
 d.line((0,y,1024,y),fill=(128,118,107),width=2)
 for x in range(0,1024,15):d.line((x,y-4,x+5,y+4),fill=(154,145,130),width=1)
bag.paste(logo.resize((660,292),Image.Resampling.LANCZOS),(182,360));bag.save(out/'Bag.png')
print('Generated',len(list(out.glob('*.png'))),'original venue textures')
