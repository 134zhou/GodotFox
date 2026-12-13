"""Build the layered proportion drawing and its cropped rig textures. Set INKSCAPE_BIN or use PATH."""
from leg_study import draw_leg
import csv
import json
import math
import os
import re
import subprocess
import tempfile
from pathlib import Path
from xml.etree import ElementTree as ET

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "art" / "mannequin"
SOURCE = ROOT / "source"
OUT.mkdir(exist_ok=True)
SVG = "http://www.w3.org/2000/svg"
INK = "http://www.inkscape.org/namespaces/inkscape"
ET.register_namespace("", SVG)
ET.register_namespace("inkscape", INK)
def node(parent, tag, **attrs):
    return ET.SubElement(parent, "{%s}%s" % (SVG, tag), attrs)

doc = ET.Element("{%s}svg" % SVG, width="1024", height="1536", viewBox="0 0 1024 1536")
defs = node(doc, "defs")
for name, colors in {"porcelain": ["#d7d5d3","#fffdfa","#f9f6f2","#d4cfce"],
                     "skin": ["#edbbab","#fff0e5","#ffe5d7","#eab4a1"]}.items():
    # Pieces drawn inside a mirror transform flip the ramp along with the
    # drawing. The ones authored separately per side take the reversed ramp
    # instead, so a limb and its opposite shade as mirror images.
    for suffix, x1, x2 in (("", "0", "1"), ("-l", "1", "0")):
        gradient = node(defs, "linearGradient", id=name+suffix, x1=x1, x2=x2, y1="0", y2=".25")
        for offset, color in zip(["0",".32",".72","1"], colors):
            node(gradient, "stop", offset=offset, **{"stop-color":color})
pieces = []
def layer(name, z, transform=None):
    g = node(doc, "g", id=name, **{"{%s}groupmode"%INK:"layer","{%s}label"%INK:name})
    pieces.append((name,z,g))
    return node(g, "g", transform=transform) if transform else g

def shape(g, d, ramp=""):
    node(g, "path", d=d, fill="url(#porcelain%s)"%ramp, stroke="#898481",
         **{"stroke-width":"2.8","stroke-linejoin":"round"})
def seam(g, d):
    node(g, "path", d=d, fill="none", stroke="#b7adaa", **{"stroke-width":"2","stroke-linecap":"round"})

for key,color in [('light','#ffffff'),('shade','#574f50')]:
    grad=node(defs,'radialGradient',id=key)
    for pos,alpha in [('0','1'),('.56','.44'),('1','0')]:
        node(grad,'stop',offset=pos,**{'stop-color':color,'stop-opacity':alpha})
for s in ("r","l"):
    mirror = "translate(1006 0) scale(-1 1)" if s=="l" else None
    draw_leg(s,layer("leg-"+s,10,mirror),defs,node)

g=layer("torso",40)
shape(g,"M 478 416 Q 488 464 467 474 C 450 483 411 480 391 495 Q 374 510 393 543 C 402 570 405 610 417 652 Q 426 696 405 750 C 394 785 388 846 416 873 Q 451 888 476 886 Q 492 887 503 897 Q 515 887 531 886 Q 555 889 590 873 C 618 846 612 785 601 750 Q 580 696 589 652 C 601 610 604 570 613 543 Q 632 510 615 495 C 595 480 556 483 539 474 Q 518 464 528 416 Z")
seam(g,"M 463 491 Q 488 492 499 503 M 507 503 Q 520 492 543 491 M 439 768 Q 503 802 567 768")

# Build one continuous skin contour first. The render pieces overlap along
# an identical section of forearm, well above the moving wrist.
for name,y,height in [("shaft",0,779),("distal",775,761)]:
    clip=node(defs,"clipPath",id=name,clipPathUnits="userSpaceOnUse")
    node(clip,"rect",x="0",y=str(y),width="1024",height=str(height))

hand_source=SOURCE/"hand-study"
approved=ET.parse(hand_source/"relaxed-study.svg")
outlines={side:approved.find(f".//*[@id='character-{name}']").get("d")
          for side,name in [("r","right"),("l","left")]}
wave_outline=ET.parse(hand_source/"wave-palm.svg").find(".//*[@id='wave-right']").get("d")
MIRROR="translate(1006 0) scale(-1 1)"

# The study draws the arm as an even tube. Read its centre line and half width
# back off the path, then restate the width as muscle: deltoid at the cap, a
# pinch at the elbow, the brachioradialis below it. The multiplier is 1 at both
# ends, so the shoulder still meets the torso and the wrist still meets the hand.
MUSCLE=[(483,1.00),(515,1.03),(538,1.05),(562,1.04),(590,1.00),(620,.93),(650,.88),
        (667,.87),(690,.95),(710,1.01),(730,1.01),(755,1.00),(790,1.00)]
SHAFT_TOP,SHAFT_END,SHAFT_STEP=505,780,4

def sample_path(d):
    """Flatten an absolute M/L/C/Q path, including repeated coordinate groups."""
    points=[]
    here=(0.,0.)
    for token in re.findall(r"[MLCQ][^MLCQZ]*",d):
        n=[float(v) for v in re.findall(r"-?\d+\.?\d*",token)]
        stride={"M":2,"L":2,"C":6,"Q":4}[token[0]]
        for start in range(0,len(n)-stride+1,stride):
            group=n[start:start+stride]
            ends=[(group[i],group[i+1]) for i in range(0,stride,2)]
            if stride==2:
                here=ends[0]
                points.append(here)
                continue
            for i in range(1,25):
                t=i/24
                if stride==6:
                    a,b,c=ends
                    points.append(tuple((1-t)**3*here[k]+3*(1-t)**2*t*a[k]
                                        +3*(1-t)*t*t*b[k]+t**3*c[k] for k in (0,1)))
                else:
                    a,b=ends
                    points.append(tuple((1-t)**2*here[k]+2*(1-t)*t*a[k]+t*t*b[k] for k in (0,1)))
            here=ends[-1]
    return points

def arm_span(points,y):
    """Where the closed outline crosses one row, left to right."""
    xs=[]
    for i in range(len(points)):
        x0,y0=points[i]
        x1,y1=points[(i+1)%len(points)]
        if (y0<=y<y1) or (y1<=y<y0):
            xs.append(x0+(x1-x0)*(y-y0)/(y1-y0))
    return sorted(xs)

def interpolate(table,y):
    xs=[p[0] for p in table]
    if y<=xs[0]:return table[0][1]
    if y>=xs[-1]:return table[-1][1]
    for i in range(len(xs)-1):
        if xs[i]<=y<=xs[i+1]:
            t=(y-xs[i])/(xs[i+1]-xs[i])
            return table[i][1]+(table[i+1][1]-table[i][1])*t

def arm_shape(side):
    points=sample_path(outlines[side])
    rows=[]
    for y in range(SHAFT_TOP,SHAFT_END+1,SHAFT_STEP):
        xs=arm_span(points,y)
        centre=(xs[0]+xs[-1])/2
        rows.append((y,centre,(xs[-1]-xs[0])/2*interpolate(MUSCLE,y)))
    # Dome the shoulder so the cap tucks under the torso instead of ending flat.
    cap_centre,cap_half=rows[0][1],rows[0][2]
    dome=[]
    for i in range(1,7):
        angle=.5*math.pi*i/7
        dome.append((SHAFT_TOP-cap_half*.78*math.sin(angle),cap_centre,cap_half*math.cos(angle)))
    outer=" ".join(f"L {c-h:.1f} {y:.1f}" for y,c,h in list(reversed(dome))+rows)
    inner=" ".join(f"L {c+h:.1f} {y:.1f}" for y,c,h in list(reversed(rows))+dome)
    start=dome[-1]
    return f"M {start[1]:.1f} {start[0]:.1f} "+outer+" "+inner+" Z"

for side in ("r","l"):
    left=side=="l"
    for piece in ("arm","relax","palm"):
        shaft=piece=="arm"
        # Arm and relaxed hand are drawn per side. Only the right open palm is
        # in the study, so the left one is that drawing mirrored.
        flipped=left and piece=="palm"
        g=layer(("arm-" if shaft else "hand-"+piece+"-")+side,48 if shaft else 52,
                MIRROR if flipped else None)
        g=node(g,"g",**{"clip-path":"url(#shaft)" if shaft else "url(#distal)"})
        ramp="-l" if left and not flipped else ""
        if shaft:
            shape(g,arm_shape(side),ramp)
            elbow=g if not left else node(g,"g",transform=MIRROR)
            seam(elbow,"M 293 663 Q 304 678 321 678")
            continue
        shape(g,wave_outline if piece=="palm" else outlines[side],ramp)
        if piece=="palm":
            detail=node(g,"g",transform="translate(224 809) rotate(147)")
            shadow="M 7 14 Q 24 8 37 18 Q 24 15 15 22 Z"
            line="M 12 21 Q 17 12 29 12 M 33 -21 Q 41 -11 40 -4 M 46 6 Q 45 10 42 13"
        elif not left:
            detail=g
            shadow="M 212 839 Q 219 835 221 830 Q 223 836 219 841 Z"
            line="M 218 826 Q 222 830 221 835 M 192 831 Q 196 829 199 829"
        else:
            detail=g
            shadow="M 780 833 Q 782 840 792 843 Q 785 844 781 841 Z"
            line="M 783 830 Q 780 834 781 838 M 804 830 Q 809 831 812 833"
        node(detail,"path",d=shadow,fill="#b7adaa",opacity=".30")
        node(detail,"path",d=line,fill="none",stroke="#b7adaa",opacity=".8",
             **{"stroke-width":"1.6","stroke-linecap":"round"})
for side in ("r","l"):
    g=layer("ear-base-"+side,60,"translate(1006 0) scale(-1 1)" if side=="l" else None)
    shape(g,"M 313 17 C 350 40 413 82 447 136 L 391 229 Q 347 227 317 179 C 292 134 301 45 313 17 Z")
    node(g,"path",d="M 316 34 Q 321 104 402 152 L 361 195 Q 300 151 316 34",fill="#a49b98",opacity=".38")
    seam(g,"M 315 32 Q 312 101 387 155 M 320 147 Q 324 129 349 110 L 344 121 Q 363 114 376 123")
    node(g,"path",d="M 321 155 Q 326 130 349 111 L 344 122 Q 363 115 377 124 L 365 126 Q 387 132 393 150 L 355 187 Z",fill="url(#porcelain)")
g=layer("head",65)
# Smooth fit to the registered front drawing, in canvas coordinates.
shape(g,"M 503 97 C 418 95 356 154 356 240 C 356 277 369 298 375 330 "
      "C 381 362 396 374 407 395 C 423 427 452 437 494 446 "
      "Q 503 448 512 446 C 554 437 583 427 599 395 "
      "C 610 374 625 362 631 330 C 637 298 650 277 650 240 C 650 154 588 95 503 97 Z")
def wash(g,x,y,w,h,paint,opacity):
    node(g,"ellipse",cx=str(x),cy=str(y),rx=str(w),ry=str(h),fill=f"url(#{paint})",opacity=str(opacity))
wash(g,467,227,104,106,"light",.86)
wash(g,514,382,18,18,"shade",.16)
wash(g,501,369,10,19,"light",.95)
wash(g,503,423,20,7,"shade",.14)
for x in (447,559):
    wash(g,x,339,53,29,"shade",.21)
    wash(g,x,377,42,25,"light",.95)
g=layer("features",66)
for side in ("r","l"):
    eye=node(g,"g",id="eye-"+side,transform="translate(1006 0) scale(-1 1)" if side=="l" else "translate(0 0)")
    seam(eye,"M 411 308 Q 437 296 466 310 M 424 366 Q 443 373 458 366")
    node(eye,"ellipse",cx="441",cy="348",rx="15",ry="19",fill="#beb8b5",opacity=".64")
    wash(eye,436,341,6,6,"light",.93)
    node(eye,"path",d="M 403 333 Q 413 335 417 331 Q 445 314 473 343 Q 440 318 412 342 Z",fill="#928b88")
seam(g,"M 499 372 Q 502 376 507 374 M 487 407 Q 503 413 519 407")

landmarks={"crown":(503,97),"chin":(503,447),"neck":(503,465),"shoulder":(396,503),"elbow":(310,667),"wrist":(236.5,806.5),"palm_base":(215,815),"middle_tip":(179,871),"hip":(465,852),"knee":(445,1128),"ankle":(444,1406),"ball":(448,1465),"heel":(444,1484)}
marks=layer("landmarks",90)
node(marks,"path",d="M503 97 V1484",stroke="#499293",**{"stroke-dasharray":"8 8"})
for name,(x,y) in landmarks.items():
    opposite=(782,809) if name=="wrist" else (1006-x,y)
    for xx,yy in {(x,y),opposite}:
        node(marks,"circle",cx=str(xx),cy=str(yy),r="5",fill="#227777")
pieces[-1][2].set("style","display:none")
for name,z,g in pieces:
    if name.startswith("hand-palm-"):g.set("style","display:none")
# Keep the original tail in the editable source.
import base64
for name,x,y,z in [("tail",466,879,0)]:
    g=layer(name,z)
    raw=(ROOT/"art"/"niangaohu"/(name+".png")).read_bytes()
    node(g,"image",x=str(x),y=str(y),width=str(Image.open(ROOT/"art"/"niangaohu"/(name+".png")).width),height=str(Image.open(ROOT/"art"/"niangaohu"/(name+".png")).height),**{"{http://www.w3.org/1999/xlink}href":"data:image/png;base64,"+base64.b64encode(raw).decode()})
for _,_,g in pieces:doc.remove(g)
for _,_,g in sorted(pieces,key=lambda row:row[1]):doc.append(g)
source=SOURCE/"mannequin.svg"
ET.ElementTree(doc).write(source,encoding="utf-8")
manifest={}
with tempfile.TemporaryDirectory() as temp:
    for name,z,g in pieces:
        if name in ("landmarks","tail"):continue
        for skin in ([False,True] if name.startswith(("arm-","hand-","leg-")) else [False]):
            key=("skin-" if skin else "")+name
            single=ET.Element(doc.tag,doc.attrib)
            single.extend([defs,g])
            xml=ET.tostring(single,encoding="unicode").replace('style="display:none"','')
            if skin:xml=xml.replace("url(#porcelain","url(#skin").replace("#898481","#be8c78").replace("#b7adaa","#d4a391")
            if skin and name.startswith("leg-"):
                xml=xml.replace("#574f50","#b56f61").replace("#ffffff","#fff4e9")
            svg=Path(temp)/"piece.svg"
            svg.write_text(xml,encoding="utf-8")
            png=Path(temp)/"piece.png"
            subprocess.run([os.environ.get("INKSCAPE_BIN","inkscape"),str(svg),"--export-filename="+str(png)],check=True)
            with Image.open(png) as im:
                bounds=im.getchannel("A").getbbox()
                im.crop(bounds).save(OUT/(key+".png"))
            manifest[key]={"position":bounds[:2],"z":z}
for side in "rl":
    ear=manifest["ear-base-"+side]
    x,y=ear["position"]
    root,tip=(382,313) if side=="r" else (624,693)
    ear["binding"]={"part":"ear-"+side,"root":[root-x,155-y],"tip":[tip-x,17-y]}
(OUT/"pieces.json").write_text(json.dumps(manifest,indent=2),newline='\n')
with (SOURCE/"mannequin-proportions.csv").open("w",newline="") as file:
    writer=csv.writer(file,lineterminator='\n')
    writer.writerow(["measurement","source_pixels","window_pixels"])
    for name,length in {"head_height":350,"shoulder_width":214,"upper_arm":math.dist(landmarks["shoulder"],landmarks["elbow"]),"forearm":math.dist(landmarks["elbow"],landmarks["wrist"]),"wrist_width":29,"palm_base_to_middle_finger":math.dist(landmarks["palm_base"],landmarks["middle_tip"]),"thigh":math.dist(landmarks["hip"],landmarks["knee"]),"shin":math.dist(landmarks["knee"],landmarks["ankle"])}.items():
        writer.writerow([name,round(length,1),round(length*.625,1)])
