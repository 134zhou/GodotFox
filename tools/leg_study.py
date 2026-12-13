"""Front projection in the original 1024 x 1536 drawing, medial edge on the right."""
OUTLINE = """M 463 807
C 420 806 401 845 400 899 C 398 967 400 1015 405 1060
C 409 1080 404 1096 403 1112 Q 402 1121 403 1129
C 404 1143 398 1151 399 1179 C 400 1211 407 1244 411 1265
C 417 1300 421 1347 420 1379
C 420 1390 416 1399 418 1407
C 420 1415 422 1420 419 1430
C 416 1441 411 1451 412 1460
Q 412 1468 417 1470
Q 419 1477 425 1476
Q 429 1482 435 1480
Q 441 1486 450 1482
C 458 1487 472 1484 474 1477
Q 475 1471 473 1464
C 470 1454 464 1442 462 1432
Q 459 1419 464 1405
C 467 1396 463 1389 464 1379
C 465 1343 471 1297 476 1260
C 480 1230 484 1203 481 1182
C 479 1166 475 1153 479 1137
C 482 1123 481 1113 480 1104
C 479 1086 485 1071 487 1051
C 492 1006 493 960 502 912
C 512 859 510 807 463 807 Z"""

# cx, cy, radii, angle, opacity. Negative values mark occlusion.
VOLUMES = {
    'thigh': [(432,967,43,162,4,.61),(477,981,30,140,6,-.19),
              (471,1075,20,38,19,.54),(413,1083,14,42,-9,-.16)],
    'patella': [(444,1125,39,38,0,-.28),(445,1115,25,27,5,.88),
                (441,1106,18,10,6,.42),(445,1136,16,6,-4,-.32),
                (444,1148,14,13,0,.48),(479,1148,11,23,-4,-.25),
                (411,1131,10,24,12,.37)],
    'calf': [(420,1205,23,75,-6,.54),(445,1230,12,93,-2,.45),
             (466,1216,19,65,6,.42),(477,1260,14,85,10,-.22),
             (432,1304,10,98,-4,.44),(453,1312,15,80,5,-.13)],
    'ankle': [(440,1393,22,43,0,.49),(421,1394,8,23,8,-.2),
              (417,1404,7,12,0,.72),(464,1395,9,13,0,.72),
              (462,1408,8,13,20,-.33),(428,1414,12,9,12,-.23)],
    'instep': [(436,1437,27,25,0,.69),(449,1431,6,36,-14,.46),
               (461,1434,7,31,-14,-.26),(442,1460,36,8,6,-.21),
               (426,1448,17,9,-9,.41)],
    'toes': [(416,1463,5,6,0,.72),(422,1468,6,7,0,.8),
             (430,1471,7,8,0,.82),(442,1474,8,9,0,.81),(461,1473,13,12,0,.91)]
}

def draw_leg(side, g, defs, node):
    clip = 'leg-mask-'+side
    node(node(defs,'clipPath',id=clip),'path',d=OUTLINE)
    for material, colors in [('porcelain',['#e5e2df','#c3bfbc','#f7f6f2','#eceae7','#aba7a6','#d4cfcb']),
                             ('skin',['#f3d1c2','#efc2b1','#fff0e5','#ffe4d3','#eab7a3','#f4cdbb'])]:
        ramp=node(defs,'linearGradient',id=material+'-leg-'+side,
                  x1='0' if side=='r' else '1',x2='1' if side=='r' else '0',y1='0',y2='0')
        for u,color in zip([0,.055,.31,.48,.88,1],colors):
            node(ramp,'stop',offset=str(u),**{'stop-color':color})
    node(g,'path',d=OUTLINE,fill=f'url(#porcelain-leg-{side})',stroke='#898481',
         **{'stroke-width':'1.4','stroke-linejoin':'round'})
    for name,spots in VOLUMES.items():
        group=node(g,'g',id=name+'-'+side,**{'clip-path':f'url(#{clip})'})
        for x,y,w,h,a,power in spots:
            if name in ('calf','thigh','patella','ankle','instep'):
                x=442+(x-444)*.86
                w*=.91
                power*=.74
            if name=='calf':y-=9
            if side=='l' and w>=10:
                x+=w*.4 if power>0 else -w*.55
            node(group,'ellipse',cx=str(x),cy=str(y),rx=str(w),ry=str(h),
                 transform=f'rotate({a} {x} {y})',opacity=str(abs(power)),
                 fill='url(#'+('light' if power>0 else 'shade')+')')
    for d in ['M417 1470 Q416 1466 418 1462','M425 1476 Q423 1470 426 1465',
              'M435 1480 Q433 1474 436 1467','M450 1482 Q446 1475 450 1464']:
        node(group,'path',d=d,stroke='#898481',opacity='.62',fill='none',**{'stroke-width':'1.2'})

