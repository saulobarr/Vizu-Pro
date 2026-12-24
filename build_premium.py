import json, zipfile, copy, os, re

SRC = 'base.viz'
OUT = 'PHONK_RED_PREMIUM.viz'
TMP = '/tmp/prem'
os.makedirs(TMP, exist_ok=True)

# --- 1. extract base ---
with zipfile.ZipFile(SRC) as z:
    order = z.namelist()
    data = {n: z.read(n) for n in order}

d = json.loads(data['scene.json'].decode('utf-8-sig'))

# --- 2. blue -> red palette ---
def swap(s):
    m = re.match(r'^(\d*\.?\d+) (\d*\.?\d+) (\d*\.?\d+) (\d*\.?\d+)$', s)
    if not m:
        return s
    r, g, b, a = (float(x) for x in m.groups())
    if b > r:
        r, b = b, r
        return '%.6f %.6f %.6f %.6f' % (r, g, b, a)
    return s

COLOR_KEYS = ('Color', 'ColorTo', 'introFadeColor', 'outroFadeColor', 'fadeColor', 'bgColor', 'color')
changed = 0
def walk(node):
    global changed
    if isinstance(node, dict):
        for k, v in node.items():
            if k in COLOR_KEYS and isinstance(v, dict) and v.get('t', '').startswith('chsla') and isinstance(v.get('v'), str):
                nv = swap(v['v'])
                if nv != v['v']:
                    v['v'] = nv
                    changed += 1
            else:
                walk(v)
    elif isinstance(node, list):
        for v in node:
            walk(v)
walk(d)

# --- 3. wire the visual groups into the root ---
root = d['compositions'][0]['elements']
max_id = [0]
def scan(node):
    if isinstance(node, dict):
        i = node.get('_id')
        if isinstance(i, dict) and isinstance(i.get('v'), int):
            max_id[0] = max(max_id[0], i['v'])
        for v in node.values():
            scan(v)
    elif isinstance(node, list):
        for v in node:
            scan(v)
scan(d)

template = None
for c in d['compositions']:
    for e in c['elements']:
        if e.get('objType') == 'Image' and isinstance(e.get('customImage'), dict) \
                and str(e['customImage'].get('v', '')).startswith('composition:'):
            template = e
            break
    if template:
        break

def make_layer(nid, tag, img, blend='Alpha', scale='1.000000 1.000000'):
    e = copy.deepcopy(template)
    e['_id']['v'] = nid
    e['tag']['v'] = tag
    e['visible']['v'] = 1
    e['blendMode']['v'] = blend
    e['customImage']['v'] = img
    e['MaskImage']['v'] = ''
    e['position']['v'] = '0.500000 0.500000'
    e['scale']['v'] = scale
    e['rotation']['v'] = 0
    e['Color']['v'] = '1.000000 1.000000 1.000000 1.000000'
    e['ColorTo']['v'] = '1.000000 1.000000 1.000000 1.000000'
    e['maskMode']['v'] = 'Transparency'
    return e

nid = max_id[0] + 1
back_layers = [
    make_layer(nid,     'PREMIUM content', 'composition:5'),   # bars + particles
    make_layer(nid + 1, 'PREMIUM ring',    'composition:7', blend='Add'),  # extra bar ring, glowing
]
front_layers = [
    make_layer(nid + 2, 'PREMIUM logo',    'composition:10'),  # logos + time
    make_layer(nid + 3, 'PREMIUM vignette', 'internalres:vignette80'),  # dark edges
]

# content goes under the ball (before the motion blur), logo and vignette on top
blur_at = None
for i, e in enumerate(root):
    if e.get('objType') == 'MotionBlurEffect':
        blur_at = i
        break
if blur_at is None:
    blur_at = len(root)
root[blur_at:blur_at] = back_layers
root.extend(front_layers)

# --- 4. write scene.json pretty, same style as base ---
data['scene.json'] = json.dumps(d, indent=2, ensure_ascii=True).encode('utf-8')

with zipfile.ZipFile(OUT, 'w', zipfile.ZIP_DEFLATED) as z:
    for n in order:
        z.writestr(n, data[n])

print('colors swapped:', changed)
print('new ids:', nid, nid + 1, nid + 2, nid + 3)
print('root elements:', len(root))
for e in root:
    g = lambda k: e.get(k, {}).get('v') if isinstance(e.get(k), dict) else e.get(k)
    print(' ', e['objType'], g('tag'), g('customImage'), g('blendMode'))
print('size', os.path.getsize(OUT))
