"""Build a standalone blouse package with a plum-colored ribbon."""
from pathlib import Path
import argparse
import json
from shutil import copyfile
from PIL import Image
import numpy as np

root=Path(__file__).resolve().parents[1]
src=root/'items/top/cocoa'
parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument('--standalone',type=Path,help='export with all textures into this directory')
args=parser.parse_args()
dst=args.standalone or root/'examples/plum-ribbon'
dst.mkdir(parents=True,exist_ok=True)
item=json.loads((src/'item.json').read_text())
item['style']='plum_ribbon'
for piece in item['pieces']:
    path=src/piece['image']
    if piece['id']=='bow':
        rgba=np.array(Image.open(path).convert('RGBA'))
        rgb=rgba[:,:,:3].astype(float)
        rgba[:,:,0]=np.clip(rgb[:,:,0]*.92,0,255)
        rgba[:,:,2]=np.clip(rgb[:,:,2]*1.24+13,0,255)
        Image.fromarray(rgba).save(dst/path.name)
    else:
        copyfile(path,dst/path.name)
(dst/'item.json').write_text(json.dumps(item,separators=(',',':')),newline='\n')
print(dst)

