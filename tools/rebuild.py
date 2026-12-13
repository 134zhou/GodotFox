"""Re-export the layered illustration. Rig, weights and clips are authored separately."""
import io
import argparse
import json
from pathlib import Path
from xml.etree import ElementTree
from zipfile import ZipFile
from PIL import Image, ImageDraw
from draw_order import draw_order
from item_mesh import panel, insert_edge_samples

ROOT = Path(__file__).resolve().parents[1]
parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument('--source',type=Path,default=Path('source/NianGaoHu.ora'),
                    help='Layered ORA relative to the project')
SOURCE=ROOT/parser.parse_args().source
appearance = 'jiuhu' if SOURCE.stem == 'jiuhu' else 'niangaohu'
art = ROOT / 'art' / appearance
templates = ROOT / 'templates'
art.mkdir(exist_ok=True)
templates.mkdir(exist_ok=True)
resources, nodes = [], []
items = {}
with ZipFile(SOURCE) as archive:
    stack = ElementTree.fromstring(archive.read('stack.xml'))
    assert (stack.get('w'), stack.get('h')) == ('1024', '1536')
    for i, layer in enumerate(reversed(stack.findall('./stack/layer'))):
        name = layer.attrib['name']
        filename = name.replace(' ', '_').replace('.', '_') + '.png'
        data = archive.read(layer.attrib['src'])
        slot = name.split('.')[0]
        wearable = slot in ('bottom','top','sock_left','sock_right','shoes','headwear')
        if wearable:
            style = name.split('.')[1]
            folder = ROOT/'items'/slot/style
            folder.mkdir(exist_ok=True,parents=True)
            meta = items.setdefault(folder,dict(skeleton='niangao-v1',slot=slot,style=style,
                physics=dict(rate={'niangaohu':12,'peach_tea':10}.get(style,8),slide={'niangaohu':25,'peach_tea':16}.get(style,19)),pieces=[]))
            if slot=='top' and style=='jiuhu':
                tube = meta['physics'].setdefault('sleeve_tube', {})
                if name.startswith('top.jiuhu.sleeve-'):
                    side = name[-1]
                    elbow_x, slope = (310,.43) if side=='r' else (696,-.43)
                    def section(layers, t):
                        xs = []
                        for part in layers:
                            image = Image.open(io.BytesIO(archive.read(part.get('src')))).convert('RGBA')
                            ox, oy = int(part.get('x')), int(part.get('y'))
                            for x in range(ox,ox+image.width):
                                y = round(t+slope*(x-elbow_x))-oy
                                if 0<=y<image.height and image.getpixel((x-ox,y))[3]>=128:
                                    xs.append(x)
                        return [[x,t+slope*(x-elbow_x)] for x in (min(xs),max(xs))]
                    arm = stack.find("./stack/layer[@name='arm-"+side+"']")
                    hand = stack.find("./stack/layer[@name='hand-relax-"+side+"']")
                    # The 3D shell defines its silhouette. Extend paint to its UV
                    # border so transparent 2D crop pixels cannot punch holes in folds.
                    source = Image.open(io.BytesIO(data)).convert('RGBA')
                    paint = source.convert('RGB')
                    for py in range(source.height):
                        alpha = source.getchannel('A').crop((0,py,source.width,py+1))
                        bounds = alpha.point(lambda v: 255 if v>=128 else 0).getbbox()
                        if bounds:
                            lo,hi=bounds[0],bounds[2]-1
                            paint.paste(paint.getpixel((lo,py)),(0,py,lo+1,py+1))
                            paint.paste(paint.getpixel((hi,py)),(hi,py,source.width,py+1))
                    paint.save(folder/('shell-'+side+'.png'))
                    torso = stack.find("./stack/layer[@name='torso']")
                    torso_alpha = Image.open(io.BytesIO(archive.read(torso.get('src')))).convert('RGBA').getchannel('A')
                    torso_x, torso_y = int(torso.get('x')), int(torso.get('y'))
                    chest = []
                    for y in (480,490,503,510,525,545,570,610,650,680):
                        x0, _, x1, _ = torso_alpha.crop((0,y-torso_y,torso_alpha.width,y-torso_y+1)).point(lambda v: 255 if v>=128 else 0).getbbox()
                        chest.append([x0+torso_x,x1-1+torso_x,y])
                    tube[side.upper()] = dict(chest=chest,texture="shell-"+side+".png",slope=slope, elbow_x=elbow_x,
                        shoulder_skin=[section([arm],t) for t in range(471,525,9)],
                        rails=[section([layer],t) for t in (580,612,644,676,708,740,772,804,836,868)],
                        skin=[section([arm,hand],t) for t in range(525,841,15)])
                    # Rounded collider through the actual fingertips in both hand poses.
                    wx,wy=(236.5,806.5) if side=='r' else (782,809)
                    dx,dy=(-.79 if side=='r' else .79),.61
                    length=(dx*dx+dy*dy)**.5
                    dx,dy=dx/length,dy/length
                    bands={}
                    for pose in ['relax','palm']:
                        cut=stack.find("./stack/layer[@name='hand-"+pose+"-"+side+"']")
                        alpha=Image.open(io.BytesIO(archive.read(cut.get('src')))).convert('RGBA').getchannel('A')
                        for y in range(alpha.height):
                            for x in range(alpha.width):
                                if alpha.getpixel((x,y))<128:continue
                                rx=x+int(cut.get('x'))-wx
                                ry=y+int(cut.get('y'))-wy
                                t=rx*dx+ry*dy
                                if t>=-16:bands.setdefault(round(t/7),[]).append(-rx*dy+ry*dx)
                    tube[side.upper()]['hand_sections']=[]
                    for band,offsets in sorted(bands.items()):
                        t=7*band
                        tube[side.upper()]['hand_sections'].append([
                            [wx+dx*t-dy*r,wy+dy*t+dx*r] for r in (min(offsets),max(offsets))])
            piece = panel(name, draw_order(name), int(layer.get('x')),int(layer.get('y')),Image.open(io.BytesIO(data)).size)
            (folder/piece['image']).write_bytes(data)
            meta['pieces'].append(piece)
        else:
            (art / filename).write_bytes(data)
            resources.append(f'[ext_resource type="Texture2D" path="res://art/{appearance}/{filename}" id="{i+1}"]')
        visible = str(layer.attrib['visibility']=='visible').lower()
        if not wearable: nodes.extend([f'[node name="Layer{i:02}" type="Sprite2D" parent="."]',f'z_index = {draw_order(name)}',
                      f'position = Vector2({layer.attrib["x"]}, {layer.attrib["y"]})',
                      'centered = false', f'visible = {visible}', f'texture = ExtResource("{i+1}")',
                      f'metadata/layer_name = {json.dumps(name)}', ''])
        if name.startswith('sock_right.'):
            if name=='sock_right.cocoa_long':
                sock=Image.open(io.BytesIO(data)).convert('RGBA')
                alpha=sock.getchannel('A')
                pen=ImageDraw.Draw(sock)
                for start in range(-sock.height, sock.width+sock.height, 36):
                    for sign in (-1,1):
                        pen.line((start,0,start+sign*sock.height,sock.height),fill='#5ee0cb',width=4)
                sock.putalpha(alpha)
                sock.save(templates/'sock_right.diamonds.png')
(art/'layers.tscn').write_text('\n'.join(['[gd_scene format=3]',*resources,'',
    '[node name="Layers" type="Node2D"]',*nodes]),encoding='utf-8',newline='\n')
for folder,meta in items.items():
    # The original blouse's sleeve layers moved behind the bodice. Keep
    # its registered panel order independent of the drawing order (z).
    if meta['slot']=='top' and meta['style']=='niangaohu':
        order = ['lining-l','lining-r','bodice','bow','sleeve-l','sleeve-r']
        meta['pieces'].sort(key=lambda piece: order.index(piece['id']))
    if 'sleeve_tube' in meta['physics']:
        for piece in meta['pieces']:
            if piece['kind']=='sleeve':
                insert_edge_samples(piece,meta['physics']['sleeve_tube'][piece['side']]['rails'])
    data=json.dumps(meta,indent=2)+'\n' if 'binding' in meta['pieces'][0] else json.dumps(meta,separators=(',',':'))
    (folder/'item.json').write_text(data,encoding='utf-8',newline='\n')
print(f'{len(resources)} body layers and {len(items)} wearable items')
