"""分层稿图层名到绘制层级的唯一查找表。顺序即判定顺序，专有层在通则之前。"""

HEAD = ['ears', 'face', 'eyewhite', 'irides', 'lowereye', 'eyelash', 'mouth open',
        'tongue', 'lower lip line', 'mouth close', 'side hair', 'front hair']


def draw_order(name):
    if name == "back hair" or name.startswith("back hair-"): return 2
    if name.startswith('bell-'): return 103
    if name == 'crown hair': return 79
    if name == 'bottom.jiuhu.bow': return 70
    if name.endswith('.mask'): return 105
    if name == 'headwear.jiuhu_straw_hat.front': return 104
    if name == 'headwear.jiuhu_straw_hat.back': return 78
    if name.startswith('headwear.'):
        return 81 if '.ear-' in name else 101 if '.tie-' in name else 103
    if name == 'tail': return 0
    if name.endswith('.back'): return 4
    if name.startswith('leg-'): return 10
    if name.startswith('sock_'): return 20
    if name.startswith('shoes.'): return 26 if '.sole-' in name else 30
    if name == 'torso': return 40
    if '.lining-' in name: return 44
    if name.startswith('arm-'): return 48
    if name.startswith('hand-'): return 52
    if name.startswith('top.niangaohu.sleeve-'): return 61
    if name.endswith('.bodice'): return 62
    if name.endswith('.bow'): return 64
    if name.startswith('bottom.'): return 68
    if '.ruffle-back-' in name: return 43
    if '.ruffle-front-' in name: return 77
    if '.sleeve-' in name: return 76
    return 80 + 2 * HEAD.index(name.removesuffix('-l').removesuffix('-r'))
