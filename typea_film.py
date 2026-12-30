"""Draws one video of the journey from the state. All 3D pictures were rendered beforehand; here they are only composed.

film(route, state, out) makes the video of the last day in the state. Needs Pillow, numpy and ffmpeg.
"""
import functools, json, math, multiprocessing, pathlib, random, subprocess, wave, io
import numpy as np
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont
import typea_core as C, typea_story as T, typea_trip as trip

HERE = pathlib.Path(__file__).resolve().parent / 'typea'
W, H, FPS, SR = 1080, 1920, 30, 48000
FOOT = 1330  # where the dogs stand on the screen
NAVY, PAPER, INK = (24, 38, 72), (255, 249, 236), (52, 44, 40)
BLUE, ORANGE, RED, GREEN, GOLD, SEA = (36, 98, 190), (240, 132, 36), (222, 66, 58), (58, 158, 92), (255, 201, 60), (14, 92, 146)
VOICE = json.loads((HERE / 'voice.json').read_text(encoding='utf-8')) if (HERE / 'voice.json').exists() else {}


def ffmpeg():
    import shutil
    try:
        import imageio_ffmpeg
        return imageio_ffmpeg.get_ffmpeg_exe()
    except ImportError:
        return shutil.which('ffmpeg')


@functools.lru_cache(None)
def font(size, kind='pop'):
    return ImageFont.truetype(str(HERE / 'fonts' / {'pop': 'mochiy_pop_one.ttf', 'b': 'mplus_rounded_extrabold.ttf'}[kind]), size)


@functools.lru_cache(400)
def art(name):
    return Image.open(HERE / 'art' / (name + '.webp')).convert('RGBA')


@functools.lru_cache(None)
def frames(clip):
    return sorted(p.stem for p in (HERE / 'art' / 'dog' / clip).glob('*.webp'))


@functools.lru_cache(700)
def dog(clip, i, size, flip=False):
    im = art(f'dog/{clip}/{frames(clip)[i]}').resize((size, size), Image.BILINEAR)
    return im.transpose(Image.FLIP_LEFT_RIGHT) if flip else im


ease = lambda x: (lambda x: x * x * (3 - 2 * x))(min(1, max(0, x)))
back = lambda x: 1 + 2.7 * (x - 1) ** 3 + 1.7 * (x - 1) ** 2 if x < 1 else 1.


def paste(im, a, x, y):
    im.paste(a, (round(x), round(y)), a)


def put_dog(im, clip, t, x, size=760, y=FOOT, flip=False, fps=15, fast=1.):
    n = len(frames(clip))
    a = dog(clip, int(t * fps * fast) % n, size, flip)
    shadow(im, x, y, size * .30)
    paste(im, a, x - size / 2, y - size * .765)


@functools.lru_cache(60)
def blob(w):
    w = int(w)
    a = Image.new('L', (w * 2, w // 2), 0)
    ImageDraw.Draw(a).ellipse((w * .15, w * .06, w * 1.85, w * .42), fill=105)
    s = Image.new('RGBA', a.size, (20, 24, 40, 0))
    s.putalpha(a.filter(ImageFilter.GaussianBlur(w * .05)))
    return s


def shadow(im, x, y, w):
    s = blob(w)
    paste(im, s, x - s.width / 2, y - s.height * .55)


@functools.lru_cache(80)
def prop(name, h, flip=False):
    a = art('prop/' + name)
    a = a.crop(a.getchannel('A').getbbox())
    k = h / a.height
    a = a.resize((max(1, round(a.width * k)), round(h)), Image.LANCZOS)
    return a.transpose(Image.FLIP_LEFT_RIGHT) if flip else a


SIZE = dict(bear=720, fox=430, tanuki=400, rabbit=400, monkey=440, deer=620, cat=400, boar=430, gull=330, duck=280, crane=640,
            crab=300, turtle=330, horse=700, snowman=640, bus=560, truck=560, train=330, ship=620, boat=520, bridge=520, barrier=480,
            river=200, camp=380, onigiri=210, gohan=190, spa=230, grandma=620, farmer=660, staff=660, kid=520, fisher=660, ranger=660,
            tree_down=300, rocks=420, sakura=1000, momiji=960, sun=640, penguin=470, clock=760, cow=560, taiko=640, wakare=720)
SIZE.update({k: 330 for k in 'stamp shell hokki towel milk stone spoon mochi star card ramen sled plane muffler ticket bell photo medal feather crabcharm glass woodbear '
             'butter ikameshi squid lamp apple suzu lantern charm woodhorse senbei biscuit origami bread book candy mikan letter ball bubbles carrot hat bento manju petal leaf'.split()})
SIZE.update(sheep=400, bag=300, jet=430, post=640, parcel=250, yakei=250, iruka=300, yukiph=300, heartstone=260, karuishi=230, towel=230, stone=200, mochi=210, card=250, ramen=250, sled=190, plane=230, muffler=230, ticket=200, glass=190, butter=170, ikameshi=170, biscuit=200,
            origami=240, candy=230, letter=230, bento=180, manju=180, hokki=240, shell=240, woodbear=300)


def put_prop(im, name, x, t, y=FOOT, scale=1., hop=0., flip=False):
    a = prop(name, round(SIZE[name] * scale), flip)
    if name not in ('river', 'spa', 'bridge'):
        shadow(im, x, y, min(420, a.width * .42))
    paste(im, a, x - a.width / 2, y - a.height + 14 - abs(math.sin(t * 7)) * hop)


# ---- places -------------------------------------------------------------------------------------------------------

SKIES = {'day': ((66, 146, 235), (208, 234, 250)), 'morning': ((126, 176, 236), (255, 226, 196)), 'evening': ((92, 92, 176), (255, 186, 120)),
         'cloud': ((142, 164, 188), (222, 230, 236)), 'storm': ((74, 88, 112), (150, 164, 178)), 'night': ((10, 18, 56), (48, 70, 128))}
TINT = {'day': None, 'morning': (255, 244, 226), 'evening': (255, 212, 178), 'cloud': (226, 232, 240), 'storm': (168, 180, 204), 'night': (96, 112, 178)}


@functools.lru_cache(4)
def gradient(kind):
    top, low = (np.array(c, float) for c in SKIES[kind])
    u = np.clip(np.linspace(0, 1.45, H), 0, 1)[:, None]
    return Image.fromarray(np.repeat((top + (low - top) * u)[:, None, :], W, 1).astype(np.uint8), 'RGB').convert('RGBA')


@functools.lru_cache(8)
def layer(name, part, sky):
    """One background layer, enlarged so that the road is under the dogs, and coloured by the time of the day."""
    a = art(f'bg/{name}_{part}')
    k = (2230 if part == 'b' else 2230) / 1920
    w, h = round(3240 * k), round(1920 * k)
    a = a.resize((w, h), Image.BILINEAR)
    dy = round(1440 * k) - FOOT
    out = Image.new('RGBA', (w, H), (0, 0, 0, 0))
    out.paste(a, (0, -dy))
    if part == 'b':  # the ground goes on below
        low = int(np.nonzero((np.asarray(a.getchannel('A')) > 250).all(1))[0][-1]) - 6
        if low - dy < H:
            out.paste(a.crop((0, low - 24, w, low)).resize((w, H - (low - dy) + 8)), (0, low - dy - 8))
    if TINT[sky]:
        r, g, b, al = out.split()
        out = Image.merge('RGBA', [c.point([int(v * m / 255) for v in range(256)]) for c, m in zip((r, g, b), TINT[sky])] + [al])
    return out


def place(name, sky, move=0.):
    """The scene behind the dogs. move: pixels walked to the right; there and back is never seen in one shot."""
    im = gradient(sky).copy()
    a, b = layer(name, 'a', sky), layer(name, 'b', sky)
    span = b.width - W
    x = min(span, max(0, move + 260))
    ax = min(a.width - W, max(0, (a.width - W) * .35 + move * .12))
    im.alpha_composite(a.crop((int(ax), 0, int(ax) + W, H)))
    im.alpha_composite(b.crop((int(x), 0, int(x) + W, H)))
    return im


_flakes = [(random.Random(i).random(), random.Random(i + 999).random(), random.Random(i + 5555).random()) for i in range(240)]


def weather(im, kind, t):
    if not kind:
        return im
    if kind in ('snow', 'blizzard'):
        d = ImageDraw.Draw(im)
        n, wind, v = (70, 60, 190) if kind == 'snow' else (240, 900, 620)
        for a, b, c in _flakes[:n]:
            x, y, r = (a * 1300 - wind * t * (.6 + c)) % 1300 - 100, (b * H + v * t * (.6 + c * .8)) % H, 3 + 7 * c
            d.ellipse((x - r, y - r, x + r, y + r), fill=(255, 255, 255, 255))
        if kind == 'blizzard':
            im.alpha_composite(Image.new('RGBA', im.size, (236, 243, 252, 88)))
    if kind == 'rain':
        o = Image.new('RGBA', im.size, (0, 0, 0, 0))
        d = ImageDraw.Draw(o)
        for a, b, c in _flakes[:150]:
            x, y = (a * 1300 - 260 * t) % 1300 - 80, (b * H + 2300 * t * (.8 + c * .4)) % (H + 100) - 80
            d.line((x, y, x - 14, y + 80), fill=(214, 230, 250, 150), width=4)
        im.alpha_composite(o)
    if kind == 'wind':
        o = Image.new('RGBA', im.size, (0, 0, 0, 0))
        d = ImageDraw.Draw(o)
        for a, b, c in _flakes[:26]:
            x, y = W + 500 - (a * 2200 + 2100 * t * (.7 + c)) % 2200, 330 + b * 1000
            d.line((x, y, x + 200 + 200 * c, y + 10 * math.sin(t * 5 + a * 9)), fill=(255, 255, 255, 150), width=6)
        im.alpha_composite(o)
    if kind == 'fog':
        o = np.zeros((H // 8, W // 8, 4), np.uint8)
        o[..., :3] = (240, 245, 250)
        yy, xx = np.mgrid[0:H // 8, 0:W // 8]
        o[..., 3] = np.clip(178 + 44 * np.sin(xx * .045 + t * .9) * np.sin(yy * .038 - t * .5), 0, 255)
        im.alpha_composite(Image.fromarray(o, 'RGBA').resize((W, H), Image.BILINEAR))
    if kind == 'stars':
        d = ImageDraw.Draw(im)
        for a, b, c in _flakes[:90]:
            r = 1.5 + 2.5 * c * abs(math.sin(t * 2 + a * 20))
            d.ellipse((a * W - r, b * 560 - r, a * W + r, b * 560 + r), fill=(255, 252, 226, 255))
    return im


# ---- words --------------------------------------------------------------------------------------------------------

def words(im, s, x, y, size, fill=PAPER, edge=NAVY, w=None, kind='pop', anchor='mm', gap=1.22):
    d = ImageDraw.Draw(im)
    f = font(size, kind)
    w = max(4, size // 9) if w is None else w
    L = s.split('\n')
    for i, l in enumerate(L):
        d.text((x, y + (i - (len(L) - 1) / 2) * size * gap), l, font=f, fill=fill, stroke_width=w, stroke_fill=edge, anchor=anchor)


def fit(s, size, width, kind='pop'):
    while max(font(size, kind).getlength(l) for l in s.split('\n')) > width:
        size -= 2
    return size


NOT_FIRST = '、。！？」』）ーぁぃぅぇぉっゃゅょ…んッャュョ'


KEEP = ['いちばん', '宗谷岬', '兄ちゃん', 'みんな', 'おねがい', 'ありがとう', 'スカーフ', 'おばあちゃん', 'おじさん', 'どうする', 'メートル', '再投稿', 'いいね', 'ごはん', 'とどいた', 'おなか', 'もぐもぐ', 'スタミナ']  # words that are not divided


@functools.lru_cache(500)
def wrap(s, size, width, kind='b', score=False):
    """Break at commas if that gives good lines, else anywhere allowed."""
    f = font(size, kind)
    if f.getlength(s) <= width:
        return (-.6, s) if score else s
    best = None
    for i in range(2, len(s) - 1):
        a, b = s[:i], s[i:]
        if b[0] in NOT_FIRST or max(f.getlength(a), f.getlength(b)) > width:
            continue
        c = abs(f.getlength(a) - f.getlength(b)) / width - (.75 if a[-1] in '、。！？' else 0) + (.25 if a[-1] in 'お大小' else 0)
        c -= .3 if a[-1] in 'をにがはでとへも' and a[-2:] not in ('がは', 'をは') else 0
        c += .5 if b[:2] in ('から', 'まで', 'より') else 0
        c += 1. if any(0 < i - s.find(k) < len(k) for k in KEEP if k in s) else 0
        c += 1. if 'ァ' <= a[-1] <= 'ー' and 'ァ' <= b[0] <= 'ー' else 0      # never inside a katakana word
        c += .35 if '一' <= a[-1] <= '龥' and '一' <= b[0] <= '龥' else 0
        c += .6 if b[0] in 'をがはにでもとへ' and a[-1] not in 'をがはにでもとへの、。' or b[:2] in ('ます', 'まし', 'ました', 'です', 'した', 'った') or b[0] in 'れるらりたよねぞ' else 0
        if best is None or c < best[0]:
            best = c, a + '\n' + b
    if best and score:
        return best
    if best:
        return best[1]
    if score:
        return 9, s
    lines, cur = [], ''
    for ch in s:
        if f.getlength(cur + ch) > width and ch not in NOT_FIRST:
            lines, cur = lines + [cur], ''
        cur += ch
    return '\n'.join(lines + [cur])


@functools.lru_cache(100)
def headline(s, width=900):
    """The largest size that breaks at a natural place: (text, size)."""
    return min((wrap(s, z, width, 'pop', True) + (z,) for z in (120, 108, 96, 86)), key=lambda x: x[0] + (120 - x[2]) / 70)[1:]


@functools.lru_cache(200)
def paper(w, h, tilt=0., tape=True, col=PAPER, r=26):
    """A sheet of the travel diary with a piece of tape."""
    im = Image.new('RGBA', (w + 80, h + 80), (0, 0, 0, 0))
    s = Image.new('RGBA', im.size, (0, 0, 0, 0))
    ImageDraw.Draw(s).rounded_rectangle((44, 52, w + 44, h + 52), r, fill=(18, 22, 44, 110))
    im.alpha_composite(s.filter(ImageFilter.GaussianBlur(9)))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((40, 40, w + 40, h + 40), r, fill=col)
    d.rounded_rectangle((50, 50, w + 30, h + 30), max(4, r - 8), outline=tuple(int(c * .88) for c in col), width=3)
    if tape:
        t = Image.new('RGBA', (170, 46), (255, 214, 120, 205))
        im.alpha_composite(t.rotate(-4, expand=True, resample=Image.BICUBIC), ((w + 80 - 170) // 2, 14))
    return im.rotate(tilt, resample=Image.BICUBIC, expand=False) if tilt else im


def sheet(im, x, y, w, h, tilt=0., tape=True, col=PAPER, pop=1.):
    a = paper(int(w), int(h), tilt, tape, col)
    if pop < 1:
        a = a.resize((max(2, int(a.width * pop)), max(2, int(a.height * pop))), Image.BILINEAR)
    im.alpha_composite(a, (max(0, round(x - a.width / 2)), max(0, round(y - a.height / 2)))) if x - a.width / 2 >= 0 and x + a.width / 2 <= W \
        else im.paste(a, (round(x - a.width / 2), round(y - a.height / 2)), a)


WHO = {'ani': ('兄ちゃん', BLUE), 'oto': ('弟', ORANGE)}


@functools.lru_cache(300)
def sub(s):
    """The subtitle in two lines at most, a little smaller when that gives a better break: (text, size)."""
    return min((wrap(s, z, 900, 'b', True) + (z,) for z in (58, 55, 52, 49, 46)), key=lambda x: x[0] + (58 - x[2]) / 25)[1:]


def caption(im, who, s, u):
    """The subtitle: a strip of paper; the name of the speaker is on a tab."""
    text, size = sub(s)
    n = text.count('\n') + 1
    size = fit(text, size, 900, 'b')
    h = 62 + 76 * n
    y = 1500 + (1 - ease(u / .12)) * 24
    sheet(im, W / 2, y, 1000, h, 0, False)
    words(im, text, W / 2, y - 2, size, INK, PAPER, 0, 'b', gap=1.3)
    if who in WHO:
        d = ImageDraw.Draw(im)
        name, col = WHO[who]
        w = font(38).getlength(name) + 56
        d.rounded_rectangle((70, y - h / 2 - 36, 70 + w, y - h / 2 + 24), 28, fill=col)
        d.text((70 + w / 2, y - h / 2 - 7), name, font=font(38), fill=(255, 255, 255), anchor='mm')


def badge(im, n):
    d = ImageDraw.Draw(im)
    s = f'旅の{n}日目'
    w = font(44).getlength(s) + 70
    d.rounded_rectangle((44, 236, 44 + w, 314), 39, fill=NAVY, outline=PAPER, width=5)
    d.text((44 + w / 2, 274), s, font=font(44), fill=PAPER, anchor='mm')


def title(im, s, u, y=470, size=128, fill=GOLD, edge=NAVY):
    k = back(min(1, u / .22 + .25))
    size = fit(s, size, 940)
    o = Image.new('RGBA', (W, size * 3 + 60), (0, 0, 0, 0))
    words(o, s, W / 2, o.height / 2, size, fill, edge, max(10, size // 7))
    o = o.rotate(2.5, resample=Image.BICUBIC)
    if k != 1:
        o = o.resize((max(2, int(o.width * k)), max(2, int(o.height * k))), Image.BILINEAR)
    im.paste(o, (round(W / 2 - o.width / 2), round(y - o.height / 2)), o)


def km(m):
    return f'{m:,}m' if m < 10000 else f'{m / 1000:,.1f}km'


# ---- the map ------------------------------------------------------------------------------------------------------

MAP = json.loads((HERE / 'map.json').read_text()) if (HERE / 'map.json').exists() else None


@functools.lru_cache(None)
def chart(level):
    Image.MAX_IMAGE_PIXELS = None
    im = Image.open(HERE / 'art' / 'map.jpg').convert('RGB')
    return im if level == 0 else im.resize((im.width >> level, im.height >> level), Image.LANCZOS)


def on_map(p):
    n = 256 * 2 ** MAP['Z']
    x = (p[0] + 180) / 360 * n
    y = (1 - math.asinh(math.tan(math.radians(p[1]))) / math.pi) / 2 * n
    x, y = x - MAP['X0'] * 256, y - MAP['Y0'] * 256
    return (MAP['base'][0] + (x - MAP['ref'][0]) / 256 * MAP['dx'][0], MAP['base'][1] - (y - MAP['ref'][1]) / 256 * MAP['dy'][1])


class Chart:
    def __init__(self, route, state, before=None):
        self.line = np.array([on_map(p) for p in route.pts])
        self.at = np.array(route.at)
        self.route = route
        self.now = {k: state[k]['s'] for k in ('ani', 'oto')}
        self.was = before or self.now

    def spot(self, s):
        return on_map(self.route.pos(s))

    def draw(self, cam, t, pins=True, trail=True, u=1.):
        """cam = (centre x, centre y, screen pixels for one map pixel)"""
        cx, cy, z = cam
        lv = max(0, min(3, int(math.floor(-math.log2(max(z, 1e-6))))))
        k = z * 2 ** lv
        im = chart(lv).transform((W, H), Image.AFFINE, (1 / k, 0, cx / 2 ** lv - W / 2 / k, 0, 1 / k, cy / 2 ** lv - H / 2 / k),
                                 Image.BILINEAR, fillcolor=SEA).convert('RGBA')
        f = lambda q: ((q[0] - cx) * z + W / 2, (q[1] - cy) * z + H / 2)
        if trail:
            P = (self.line - [cx, cy]) * z + [W / 2, H / 2]
            d = ImageDraw.Draw(im)
            step = max(1, int(len(P) / (900 if z < .6 else 5000)))
            path = [tuple(p) for p in P[::step]]
            d.line(path, fill=(255, 255, 255), width=5, joint='curve')
            for who, col in (('ani', (70, 150, 255)), ('oto', (255, 150, 40))):
                m = self.at <= self.now['ani'] if who == 'ani' else self.at >= self.now['oto']
                q = [tuple(p) for p in P[m]]
                e = f(self.spot(self.now[who]))
                q = q + [e] if who == 'ani' else [e] + q
                if len(q) > 1:
                    d.line(q, fill=(255, 255, 255), width=19, joint='curve')
                    d.line(q, fill=col, width=12, joint='curve')
        if pins:
            for who, col in (('oto', ORANGE), ('ani', BLUE)):
                s = self.was[who] + (self.now[who] - self.was[who]) * ease(u)
                x, y = f(self.spot(s))
                pin(im, who, x, y, t, col)
        return im


@functools.lru_cache(4)
def face(who):
    a = art(f'dog/{who}_{"face" if who == "ani" else "hope"}_c/000')
    b = a.crop((70, 60, 600, 590)).resize((132, 132), Image.LANCZOS)
    m = Image.new('L', (132 * 3,) * 2, 0)
    ImageDraw.Draw(m).ellipse((0, 0, 395, 395), fill=255)
    o = Image.new('RGBA', (132, 132), (255, 249, 236, 255))
    o.alpha_composite(b)
    o.putalpha(m.resize((132, 132), Image.LANCZOS))
    return o


def pin(im, who, x, y, t, col):
    y -= 6 + 8 * abs(math.sin(t * 4))
    d = ImageDraw.Draw(im)
    d.polygon([(x, y), (x - 34, y - 70), (x + 34, y - 70)], fill=col)
    d.ellipse((x - 78, y - 200, x + 78, y - 44), fill=col, outline=(255, 255, 255), width=5)
    paste(im, face(who), x - 66, y - 188)


def cams(c):
    """Whole country, brother, little brother, both."""
    a, o = c.spot(c.now['ani']), c.spot(c.now['oto'])
    lo, hi = c.line.min(0), c.line.max(0)
    whole = ((lo[0] + hi[0]) / 2, (lo[1] + hi[1]) / 2, min(800 / (hi[0] - lo[0]), 960 / (hi[1] - lo[1])))
    w, h = abs(a[0] - o[0]), abs(a[1] - o[1])
    both = ((a[0] + o[0]) / 2, (a[1] + o[1]) / 2 - 60, min(2.2, 700 / max(w, 1), 900 / max(h, 1)))
    return {'whole': whole, 'ani': (a[0], a[1], 1.5), 'oto': (o[0], o[1], 1.5), 'both': both if both[2] > whole[2] else whole}


def fly(a, b, u):
    """A camera move that pulls back a little on the way, like a film."""
    u = ease(u)
    z = math.exp(math.log(a[2]) + (math.log(b[2]) - math.log(a[2])) * u)
    far = math.hypot(a[0] - b[0], a[1] - b[1])
    z /= 1 + min(1.6, far * min(a[2], b[2]) / 2600) * math.sin(math.pi * u)
    return a[0] + (b[0] - a[0]) * u, a[1] + (b[1] - a[1]) * u, z


# ---- the story ----------------------------------------------------------------------------------------------------

class Film:
    def __init__(self, route, state):
        self.route, self.state = route, state
        self.shots, self.sounds, self.t, self.music = [], [], 0., []
        self.missing = []

    def shot(self, draw, lines=(), least=1.2, tail=.25, lead=.12, fx=(), gap=.10):
        """draw(t, d) gives the picture without subtitles. lines: (who, text) spoken one after the other."""
        t, subs = lead, []
        for who, s in lines:
            v = VOICE.get(f'{who}|{s}')
            n = v[1] if v else max(1.1, len(s) * .13)
            if v:
                self.sounds.append((self.t + t, 'voice/' + v[0], 1.))
            else:
                self.missing.append(f'{who}|{s}')
            subs.append((t, t + n + gap, who, s))
            t += n + gap
        d = max(least, t + tail)
        for at, name, vol in fx:
            self.sounds.append((self.t + (at if at >= 0 else d + at), f'snd/{name}.mp3', vol))
        self.shots.append((self.t, d, draw, subs))
        self.t += d
        return d

    def bgm(self, name):
        self.music.append((self.t, name))

    def picture(self, t):
        i = max(j for j, s in enumerate(self.shots) if s[0] <= t + 1e-6)
        a, d, draw, subs = self.shots[i]
        im = draw(t - a, d)
        for x, y, who, s in subs:
            if x - .05 <= t - a < y + .05:
                caption(im, who, s, t - a - x + .05)
                break
        return im.convert('RGB')

    def audio(self):
        n = int(self.t * SR)
        voice, fx, music = (np.zeros((n, 2)) for _ in range(3))
        for at, f, vol in self.sounds:
            y = decode(f) * vol
            i = int(at * SR)
            y = y[:max(0, n - i)]
            (voice if f.startswith('voice') else fx)[i:i + len(y)] += y
        for k, (at, name) in enumerate(self.music):
            end = self.music[k + 1][0] if k + 1 < len(self.music) else self.t
            y = decode(f'snd/{name}.mp3')
            i, m = int(at * SR), int((end - at) * SR)
            y = np.tile(y, (m // len(y) + 1, 1))[:m]
            e = min(m, int(.35 * SR))
            y[-e:] *= np.linspace(1, 0, e)[:, None]
            music[i:i + len(y)] += y[:n - i]
        power = np.convolve(np.abs(voice).max(1)[::48], np.ones(260) / 260, 'same')
        duck = np.interp(np.arange(n), np.arange(len(power)) * 48, 1 / (1 + 14 * power))
        y = voice * 1.05 + fx * .42 + music * .34 * duck[:, None]
        y = np.tanh(y * 1.05) / 1.05
        return y / max(1e-9, np.abs(y).max()) * .93

    def write(self, out, crf=21):
        y = self.audio()
        b = io.BytesIO()
        w = wave.open(b, 'wb')
        w.setnchannels(2), w.setsampwidth(2), w.setframerate(SR)
        w.writeframes((y * 32767).astype('<i2').tobytes())
        w.close()
        out = pathlib.Path(out)
        tmp = out.with_suffix('.wav')
        tmp.write_bytes(b.getvalue())
        p = subprocess.Popen([ffmpeg(), '-y', '-loglevel', 'error', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{W}x{H}', '-r', str(FPS), '-i', '-',
                              '-i', str(tmp), '-c:v', 'libx264', '-preset', 'veryfast', '-crf', str(crf), '-maxrate', '9M', '-bufsize', '14M',
                              '-pix_fmt', 'yuv420p', '-profile:v', 'high', '-g', str(FPS * 2), '-c:a', 'aac', '-b:a', '160k', '-ar', str(SR),
                              '-movflags', '+faststart', '-shortest', str(out)], stdin=subprocess.PIPE)
        n = int(self.t * FPS)
        try:  # several processes where they can be forked
            pool = multiprocessing.get_context('fork').Pool(initializer=_share, initargs=(self,))
            pictures = pool.imap(_picture, range(n), 4)
        except ValueError:
            pool, pictures = None, (self.picture(i / FPS).tobytes() for i in range(n))
        for b in pictures:
            p.stdin.write(b)
        if pool:
            pool.close()
        p.stdin.close()
        if p.wait():
            raise RuntimeError('ffmpeg failed')
        tmp.unlink()


_film = None


def _share(film):
    global _film
    _film = film


def _picture(i):
    return _film.picture(i / FPS).tobytes()


@functools.lru_cache(64)
def decode(f):
    r = subprocess.run([ffmpeg(), '-loglevel', 'error', '-i', str(HERE / f), '-f', 's16le', '-ac', '2', '-ar', str(SR), '-'], capture_output=True, check=True)
    return np.frombuffer(r.stdout, '<i2').reshape(-1, 2) / 32768


AIR = {'rain': ('storm', 'rain'), 'wind': ('cloud', 'wind'), 'fog': ('cloud', 'fog'), 'blizzard': ('storm', 'blizzard'), 'camp': ('night', 'stars')}


def air(q, day, sky=None):
    if sky or q.get('sky'):
        sky = sky or q['sky']
        return sky, 'stars' if sky == 'night' else 'snow' if q['bg'] == 'snow' else None
    if q['id'] in AIR:
        return AIR[q['id']]
    r = random.Random(day['date'] + q['id'])
    return r.choice(['day', 'day', 'day', 'morning', 'evening', 'cloud']), 'snow' if q['bg'] == 'snow' else None


def situation(q, day, moving=False):
    """The picture of a situation: the brother on the left, what he meets on the right."""
    sky, wx = air(q, day)
    clip = {'surp': 'ani_surp_f', 'look': 'ani_look_s', 'happy': 'ani_happy_f', 'tired': 'ani_tired_s', 'miss': 'ani_sit_f'}[q['mood']]

    def f(t, d, zoom=1.):
        im = place(q['bg'], sky, 60 * ease(t / 1.2))
        big = [p for p in q['props'] if p in ('sakura', 'momiji', 'bridge', 'ship', 'bus', 'truck')]
        for i, p in enumerate(q['props']):
            wide = prop(p, SIZE[p]).width
            x = 1080 - min(330, max(200, wide * .46)) + 70 * (1 - ease(t / .5)) + (0 if len(q['props']) == 1 else (-150, 80)[i % 2])
            if p in big:
                x = max(x, 760)
            put_prop(im, p, x, t, FOOT - (40 if p in big else 0), hop=26 if p in ('gull', 'duck', 'crab', 'monkey', 'crane', 'fox', 'tanuki') else 8)
        put_dog(im, clip, t, 300 if q['props'] else 470, 800)
        return weather(im, wx, t)

    def little(t, d, zoom=1.):  # his call from the island
        im = place('tropic', 'evening', 40 * ease(t / 1.2))
        put_dog(im, 'oto_sad_f', t, W / 2, 960, flip=True)
        return im
    if q['kind'] == 'sos':
        return little
    return f


def at_sea(sky, t):
    sea = Image.new('RGBA', (W, H - 1190), (20, 110, 170, 255))
    im = gradient(sky if sky in ('night', 'evening') else 'day').copy()
    if sky == 'night':
        sea.paste((10, 34, 84, 255), (0, 0, W, H - 1190))
    im.alpha_composite(sea, (0, 1190))
    dr = ImageDraw.Draw(im)
    for i in range(9):
        for j in range(5):
            x = (i * 170 + j * 80 - t * (90 + 40 * j)) % 1400 - 160
            dr.arc((x, 1210 + j * 60, x + 120, 1240 + j * 60), 190, 350, fill=(190, 230, 250), width=6)
    a = prop('ship', 700)
    y = 10 * math.sin(t * 2.4)
    paste(im, a, W / 2 - a.width / 2, 590 + y)
    paste(im, face('ani').resize((210, 210)), W / 2 - 105, 1000 + y)
    return im


def vehicle(im, by, t, x, rider=True, moving=True):
    """Train, bus or truck running to the right, the brother looks out."""
    a = prop(by, SIZE[by] if by != 'train' else 420)
    y = FOOT + 10 - a.height + (5 * abs(math.sin(t * 16)) if moving else 0)
    if by == 'truck' and rider:
        put_dog(im, 'ani_happy_f', t, x - 150, 500, FOOT - 330)
    shadow(im, x, FOOT, 420)
    a = a.transpose(Image.FLIP_LEFT_RIGHT) if by == 'truck' else a
    paste(im, a, x - a.width / 2, y)
    if by != 'truck' and rider:
        paste(im, face('ani').resize((104, 104)), x - 40, y + a.height * (.24 if by == 'bus' else .30))


SEATS = {'train': ((238, 228, 204), (30, 122, 118)), 'bus': ((228, 236, 240), (196, 70, 58)), 'truck': ((226, 214, 196), (120, 84, 56))}


def inside(by, bg, t):
    """Inside a vehicle: windows with the country going by, a bench, a floor. It rocks a little."""
    wall, seat = SEATS[by]
    im = Image.new('RGBA', (W, H), wall + (255,))
    d = ImageDraw.Draw(im)
    bob = round(4 * math.sin(t * 13))
    out = place(bg, 'day', 520 * t).crop((0, 560, W, 1160))
    mask = Image.new('L', (W, 600), 0)
    m = ImageDraw.Draw(mask)
    for x in (40, 390, 740):
        m.rounded_rectangle((x, 0, x + 300, 420), 40, fill=255)
        d.rounded_rectangle((x - 16, 384 + bob, x + 316, 836 + bob), 52, fill=tuple(round(c * .78) for c in wall))
    im.paste(out, (0, 400 + bob), mask)
    d.rectangle((0, 0, W, 210), fill=tuple(round(c * .9) for c in wall))
    d.rounded_rectangle((-60, 940 + bob, W + 60, 1200 + bob), 60, fill=seat)
    d.rounded_rectangle((-60, 1150 + bob, W + 60, 1290 + bob), 40, fill=tuple(round(c * .8) for c in seat))
    d.rectangle((0, 1262, W, H), fill=(142, 118, 96))
    for y in (1330, 1470, 1640):
        d.line((0, y, W, y), fill=(126, 103, 83), width=6)
    if by != 'truck':
        for i in range(5):  # straps
            x = 120 + i * 210 + 16 * math.sin(t * 5 + i)
            d.line((120 + i * 210, 200, x, 300), fill=(120, 110, 100), width=9)
            d.ellipse((x - 34, 296, x + 34, 364), outline=(250, 250, 246), width=13)
    return im


@functools.lru_cache(4)
def stone_dog(size):
    """The statue that looks like the little brother."""
    a = dog('oto_happy_f', 0, size, True)
    g = ImageEnhance.Contrast(a.convert('L')).enhance(.62).point([min(255, int(v * .72 + 34)) for v in range(256)])
    return Image.merge('RGBA', (g, g, g.point([min(255, v + 8) for v in range(256)]), a.getchannel('A')))


def heart(im, x, y, r, col=RED):
    d = ImageDraw.Draw(im)
    d.polygon([(x + r * 1.05 * math.sin(u) ** 3, y - r * (13 * math.cos(u) - 5 * math.cos(2 * u) - 2 * math.cos(3 * u) - math.cos(4 * u)) / 15) for u in [i * math.pi / 24 for i in range(48)]], fill=col)


def pill(im, s, y, col=RED, size=58, u=1.):
    """A round label with a heart: the likes that are needed."""
    size = fit(s, size, 800)
    w = font(size).getlength(s) / 2 + 80
    k = back(min(1, max(.05, u)))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((W / 2 - w * k, y - 54 * k, W / 2 + w * k, y + 54 * k), 54 * k, fill=(255, 255, 255), outline=col, width=8)
    if u >= 1:
        heart(im, W / 2 - w + 62, y, 30, col)
        d.text((W / 2 + 34, y), s, font=font(size), fill=col, anchor='mm')


def aim(goal):
    return f'{goal}個で、隣の町へ！'


def scene_after(old, day, state):
    return T.scenery(old['now']['ani'], int(day['date'][5:7]), T.dice(state, 'walk'))


def journey(film, old, day):
    """How far the likes brought him: overslept, off the train too early, a kind truck, the next town, an express, a plane."""
    move, bg = old['move'], scene_after(old, day, film.state)
    kind, by, likes = move['tier'], move['by'], old['likes']
    sea = by == 'ship'
    town = old['after']['ani']['town'] if old['after']['ani']['pref'] else move['to']
    if kind == 'sleep':
        def dream(t, d):
            im = place(bg, 'morning', 0)
            put_dog(im, 'ani_sleep_f', t, W / 2 - 60, 860)
            e = ImageDraw.Draw(im)
            for x, y, r in ((610, 960, 20), (670, 890, 32)):
                e.ellipse((x - r, y - r, x + r, y + r), fill=(255, 255, 255))
            e.ellipse((560, 440, 1030, 850), fill=(255, 255, 255))
            put = dog('oto_happy_f', int(t * 15) % len(frames('oto_happy_f')), 430)
            paste(im, put, 795 - 215, 830 - 430 * .82)
            title(im, 'ぐうぐう……', t, 330, 100, PAPER)
            return im
        film.shot(dream, [trip.SLEEP[0]], fx=[(0, 'miss', .0001)])

        def late(t, d):
            im = place('port' if sea else bg, 'day', 0)
            x = W * .55 + 900 * max(0, t - .25) ** 1.6
            if sea:
                put_prop(im, 'ship', x, t, FOOT - 40)
            elif x < 1700:
                vehicle(im, by, t, x, rider=False)
            put_dog(im, 'ani_surp_f', t, 330, 760)
            title(im, '乗りおくれた！', t, 480, 120)
            return im
        film.shot(late, [trip.SLEEP[1]], least=2.2, fx=[(.1, 'horn' if sea else 'train' if by == 'train' else 'car', .6)])
        return
    if 'mishap' in move:
        m = trip.MISHAPS[move['mishap']]
        mishap(film, move['mishap'], m, by, bg, depart=old['question']['kind'] == 'ride' and kind == 'mishap')
        if kind == 'truck':
            def lift(t, d):
                im = place(bg, 'evening', 460 * t)
                vehicle(im, 'truck', t, -380 + 920 * ease(t / .9))
                sheet(im, W / 2, 440, 900, 240, -1, True)
                words(im, '親切なトラックで', W / 2, 390, 56, INK, PAPER, 0)
                words(im, f'＋{km(round(move["ani_ride"] * ease(t / 1.2)))}', W / 2, 478, 96, GREEN, PAPER, 0)
                return im
            film.shot(lift, [trip.TRUCK], fx=[(0, 'car', .6), (1.1, 'coin', .6)])
        return
    if sea and kind != 'plane':
        if kind == 'express':
            def ports(t, d):
                im = at_sea('day', t)
                title(im, '2つ先の港まで！', t, 480, 110)
                return im
            film.shot(ports, [], least=1.8, fx=[(0, 'great', .7)])
        return
    if kind == 'town':
        ride_day = old['question']['kind'] == 'ride'

        def arrive(t, d):
            im = place('station' if by == 'train' else bg, 'day', 200 * ease(t / 1.))
            x = -300 + (W * .5 + 300) * ease(t / .9)
            if t < d * .45:
                vehicle(im, by, t, x, moving=t < .9)
            else:
                vehicle(im, by, t, W * .5 + 1200 * ((t - d * .45) / .9) ** 2, rider=False)
                put_dog(im, 'ani_happy_f', t, W / 2, 800)
            title(im, '隣の町に、到着！', t, 400, 108)
            if t > .7:
                label(im, W / 2, 560, f'{town}　＋{km(move["ani_ride"])}', BLUE)
            return im
        film.shot(arrive, ([] if ride_day else [trip.TOWN[0]]) + [trip.TOWN[1]], fx=[(0, 'train' if by == 'train' else 'car', .6), (.2, 'great', .7)])
    elif kind == 'express':
        def fast(t, d):
            im = place(bg, 'day', 0)
            big = place(bg, 'day', min(1150, 520 * t)).filter(ImageFilter.BoxBlur(5))
            im.paste(big)
            vehicle(im, 'train', t, W * .5 + 60 * math.sin(t * 2))
            weather(im, 'wind', t)
            title(im, '特急だ！', t, 420, 150)
            label(im, W / 2, 590, f'2つ先の {town}へ　＋{km(move["ani_ride"])}', BLUE)
            return im
        film.shot(fast, [trip.EXPRESS], fx=[(0, 'train', .7), (.2, 'great', .7), (1.2, 'whoosh', .5)])
    else:
        def sky_(t, d):
            im = gradient('day').copy()
            e = ImageDraw.Draw(im)
            for a, b, c in _flakes[:16]:
                x, y, r = (a * 1800 - (260 + 420 * c) * t) % 1800 - 300, 300 + b * 1300, 40 + 60 * c
                for q, h in ((-1.1, .75), (0, 1), (1.1, .7)):
                    e.ellipse((x + q * r - r * h, y - r * h, x + q * r + r * h, y + r * h), fill=(255, 255, 255))
            a = prop('jet', SIZE['jet'])
            k = min(1.25, 980 / a.width)
            a = a.resize((round(a.width * k), round(a.height * k)), Image.BILINEAR)
            x, y = -500 + (W / 2 + 500) * ease(t / .9), 960 - 60 * ease(t / 2) + 14 * math.sin(t * 2.2)
            paste(im, a, x - a.width / 2, y - a.height / 2)
            paste(im, face('ani').resize((170, 170)), x + a.width * .12, y - a.height / 2 - 40)
            title(im, 'ひとっ飛び！', t, 420, 140)
            label(im, W / 2, 590, f'{town}まで　＋{km(move["ani_ride"])}', BLUE)
            return im
        film.shot(sky_, list(trip.PLANE), fx=[(0, 'whoosh', .8), (.2, 'great', .8)])


def mishap(film, id, m, by, bg, depart):
    """First inside the vehicle: what happens. Then outside: he is off again."""
    head, _, _, thing_, way = m
    clip = {'belly': 'ani_tired_s', 'nap': 'ani_sleep_f', 'wrong': 'ani_look_s', 'statue': 'ani_happy_f', 'grandma': 'ani_happy_f', 'bread': 'ani_happy_f'}.get(id, 'ani_surp_f')

    def aboard(t, d):
        im = inside(by, bg, t)
        put_dog(im, 'ani_happy_f' if t < .5 and id not in ('nap', 'belly') else clip if id != 'nap' or t < d * .45 else 'ani_surp_f', t, 330 + (7 * math.sin(t * 40) if t > .5 and clip == 'ani_surp_f' else 0), 760, FOOT + 40)
        k = ease((t - .25) / .5)
        if id in ('bear', 'monkey', 'grandma'):
            put_prop(im, thing_, 1350 - 560 * k, t, FOOT + 60, .92 if id == 'bear' else 1.05, 24 if id != 'grandma' else 0)
            if id == 'monkey':
                paste(im, thing('ticket', 150), 1290 - 560 * k, 830 + 14 * math.sin(t * 8))
            if id == 'grandma':
                paste(im, thing('bento', 170), 470, 1240)
        elif id == 'onigiri':
            a = prop('musubi', 200).rotate(-t * 420, Image.BICUBIC, expand=True)
            paste(im, a, 420 + 420 * max(0, t - .4) - a.width / 2, FOOT + 10 - a.height / 2 - 40 * abs(math.sin(t * 7)))
        elif id == 'bag':
            u = min(1, max(0, (t - .3) / 1.3))
            a = thing('bag', round(330 - 190 * u)).rotate(-300 * u, Image.BICUBIC, expand=True)
            paste(im, a, 640 + 250 * u - a.width / 2, 1130 - 560 * u - 120 * math.sin(math.pi * u) - a.height / 2)
            weather(im, 'wind', t)
        elif id == 'statue':
            a = stone_dog(300)
            x = 1010 - 260 * t
            im.paste(a.crop((0, 0, 300, 250)), (round(x - 150), 580), a.crop((0, 0, 300, 250)))
        elif id == 'bread':
            for i in range(3):
                x = 760 + i * 90 + 20 * math.sin(t * 3 + i)
                ImageDraw.Draw(im).line([(x + 18 * math.sin(v * .9 + t * 5), 760 + v * 26) for v in range(12)], fill=(255, 255, 255), width=12)
            paste(im, thing('bread', 260), 720, 1060)
        elif id == 'sheep':
            for i in range(3):
                a = prop('sheep', 230)
                b = a.crop((0, 0, a.width, 190))
                im.paste(b, (round(1080 - 230 * t + i * 330), 612), b)
        elif id == 'wrong':
            words(im, '← 反対！', 760, 1020, 96, PAPER, RED)
        elif id == 'nap' and t < d * .45:
            words(im, 'Zzz……', 700, 930 - 30 * t, 100, PAPER, NAVY)
        if t > .45:
            title(im, head, t - .45, 300, fit(head, 116, 940))
        return im
    lines = ([('nar', trip.GO)] if depart else []) + [('ani', m[1])]
    if depart:
        def start(t, d):
            im = place(bg, 'day', 420 * t)
            vehicle(im, by, t, W * .5 + 40 * math.sin(t * 1.3))
            return im
        film.shot(start, lines[:1], tail=.05, fx=[(0, 'train' if by == 'train' else 'car', .6)])
        lines = lines[1:]
    film.shot(aboard, lines, least=1.8, fx=[(.4, 'surprise', .7)] + ([(.4, 'wind', .5)] if id == 'bag' else []))

    def off(t, d):
        im = place(bg, 'day', 0)
        gone = W * .46 + 1300 * max(0, t - .35) ** 1.5
        if id == 'sheep':
            vehicle(im, by, t, 300, rider=False, moving=False)
        elif gone < 1750:
            vehicle(im, by, t, gone if id != 'wrong' else W - gone, rider=False)
        u = min(1, max(0, (t - .1) / .75))
        x, y = 480 - 130 * u, FOOT
        if way == 'jump':  # out of the window in a high arc
            y = FOOT - (1 - u) * 230 - 330 * math.sin(math.pi * u) * (1.5 if id == 'sneeze' else 1)
        land = u >= 1
        after = {'bag': 'ani_run_s', 'onigiri': 'ani_run_s', 'monkey': 'ani_run_s', 'wrong': 'ani_run_s', 'belly': 'ani_happy_f', 'grandma': 'ani_happy_f', 'bread': 'ani_happy_f', 'sheep': 'ani_walk_s',
                 'nap': 'ani_surp_f', 'statue': 'ani_surp_f', 'sneeze': 'ani_sit_f', 'bear': 'ani_run_s'}[id]
        if id == 'sheep':
            for i in range(4):
                put_prop(im, 'sheep', 520 + i * 250 + 60 * math.sin(t + i) - 40 * t, t + i * .3, FOOT - 60 + 30 * (i % 2), .72, 16)
        if id == 'statue':
            a = stone_dog(640)
            shadow(im, 790, FOOT, 190)
            paste(im, a, 790 - 320, FOOT - 640 * .765)
        elif id == 'grandma':
            put_prop(im, 'grandma', 800, t)
            paste(im, thing('bento', 150), 560, FOOT - 210)
        elif id == 'bread':
            put_prop(im, 'bread', 800, t, FOOT, 1.1, 16)
        elif id == 'bear':  # he only waves from the train
            pass
        elif id in ('onigiri', 'bag', 'monkey') and t > .3:
            v = t - .3
            size = {'onigiri': 210, 'bag': 280, 'monkey': 420}[id]
            a = prop(thing_, size) if id == 'monkey' else prop('musubi' if id == 'onigiri' else thing_, size).rotate((-420 if id == 'onigiri' else -80) * v, Image.BICUBIC, expand=True)
            px = 800 + 60 * math.sin(v * 2)
            py = FOOT - (0 if id != 'bag' else 330 + 90 * math.sin(v * 3)) - (50 * abs(math.sin(v * 7)))
            shadow(im, px, FOOT, a.width * .35)
            paste(im, a, px - a.width / 2, py - a.height + (30 if id == 'onigiri' else 14))
            if id == 'monkey':
                paste(im, thing('ticket', 130), px - 170, py - a.height - 30)
        put_dog(im, after if land else 'ani_surp_f' if way == 'jump' else 'ani_walk_s', t, x, 760, round(y))
        if t > .75:
            title(im, '途中下車！', t - .75, 430, 128)
        return im
    film.shot(off, [('nar', m[2])], least=2.4, fx=[(.1, 'whoosh', .6), (.8, 'pop', .7)])


def goal_news(film, day):
    """On the days on which the number of likes for the next town changed."""
    def f(t, d):
        im = place('city', 'day', 200 * t)
        put_dog(im, 'ani_happy_f', t, W / 2, 780)
        sheet(im, W / 2, 500, 960, 380, 1, True, pop=max(.05, back(min(1, t / .25))))
        if t > .2:
            words(im, '新しい目標！', W / 2, 400, 74, INK, PAPER, 0)
            words(im, f'{day["goal_before"]}個 → {day["goal"]}個', W / 2, 510, 100, RED, PAPER, 0)
            words(im, 'いいねで、隣の町へ！', W / 2, 620, 58, INK, PAPER, 0)
        return im
    film.shot(f, [('nar', trip.new_goal(day['goal']))], fx=[(0, 'sparkle', .7)])


def result_picture(q, day, choice, grade):
    sky, wx = air(q, day, choice.get('sky'))
    by = choice['by']

    def f(t, d):
        if by == 'ship':
            im = at_sea(sky, t)
        elif by:
            im = place(q['bg'], 'day' if sky in ('storm', 'cloud') else sky, 420 * t)
            vehicle(im, by, t, W * .52 + 40 * math.sin(t * 1.3))
        else:
            im = place(q['bg'], 'day' if sky in ('storm', 'cloud') else sky, 90 * t)
            helper = grade and grade['helper']
            p = helper or choice['prop']
            if p:
                put_prop(im, p, min(800, W - 20 - prop(p, round(SIZE[p] * .95)).width / 2) + 60 * (1 - ease(t / .4)), t, hop=0 if p in ('clock', 'spa', 'taiko') else 30, scale=.95)
            clip = 'ani_happy_f' if grade is None or grade['grade'] in ('great', 'good') else 'ani_walk_s'
            put_dog(im, clip, t, 330 if p else 500, 800)
        return weather(im, 'snow' if wx in ('snow', 'blizzard') else wx if wx == 'stars' else None, t)
    return f


def gauge(im, x, y, w, v, h=44):
    """The stamina, v in percent."""
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((x, y - h / 2, x + w, y + h / 2), h / 2, fill=(232, 222, 200), outline=NAVY, width=5)
    n = (w - 16) * v / 100
    if n >= h - 16:
        d.rounded_rectangle((x + 8, y - h / 2 + 8, x + 8 + n, y + h / 2 - 8), h / 2 - 8, fill=GREEN if v > 50 else GOLD if v > C.HUNGRY else RED)


def belly(im, v):
    """The small gauge at the top, next to the day."""
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((420, 236, 1036, 314), 39, fill=PAPER, outline=NAVY, width=5)
    d.text((450, 274), 'スタミナ', font=font(36), fill=NAVY, anchor='lm')
    gauge(im, 614, 275, 262, v, 40)
    d.text((1012, 274), f'{v}%', font=font(38), fill=NAVY if v > C.HUNGRY else RED, anchor='rm')


def info(im, day, u):
    """The diary page: how far the likes carried him."""
    m, a, n = day['move'], day['after']['ani'], day['likes']
    pop = back(min(1, u / .25))
    sheet(im, W / 2, 560, 960, 470, -1.2, True, pop=max(.05, pop))
    if u < .22:
        return
    k = ease((u - .3) / .9)
    words(im, 'きのうのいいね', 130, 420, 46, INK, PAPER, 0, anchor='lm')
    x = 130 + font(46).getlength('きのうの再投稿') + 50
    words(im, f'{round(n * k):,}', x, 416, 104, BLUE, PAPER, 0, anchor='lm')
    words(im, '件', x + font(104).getlength(f'{n:,}') + 18, 432, 46, INK, PAPER, 0, anchor='lm')
    words(im, f'＋{km(round(m["ani_cheer"] * k))} 前進！', W / 2, 545, 84, RED, PAPER, 0)
    d = ImageDraw.Draw(im)
    d.line((130, 612, 950, 612), fill=(222, 208, 180), width=4)
    ride = f'　旅の足 {km(a["ride"])}' if a['ride'] else ''
    s = f'応援の合計 {km(a["cheer"])}{ride}'
    words(im, s, W / 2, 660, fit(s, 46, 860, 'b'), INK, PAPER, 0, 'b')
    s = f'いま：{a["pref"]}{a["town"]}'
    words(im, s, W / 2, 728, fit(s, 46, 860, 'b'), INK, PAPER, 0, 'b')


def meal(im, day, u):
    """The diary page: the way made him hungry, the reposts fed him."""
    n, (before, empty, now) = day['reposts'], day['move']['stamina']
    sheet(im, W / 2, 560, 960, 470, 1.2, True, pop=max(.05, back(min(1, u / .25))))
    if u < .22:
        return
    k = ease((u - .9) / .9)
    words(im, 'きのうの再投稿', 130, 420, 46, INK, PAPER, 0, anchor='lm')
    x = 130 + font(46).getlength('きのうの再投稿') + 50
    words(im, f'{round(n * k):,}', x, 416, 104, ORANGE, PAPER, 0, anchor='lm')
    words(im, '件', x + font(104).getlength(f'{n:,}') + 18, 432, 46, INK, PAPER, 0, anchor='lm')
    words(im, f'ごはん {n:,}杯！' if n else 'ごはん 0杯……', W / 2, 535, 78, RED if n else (120, 112, 108), PAPER, 0)
    v = round(before + (empty - before) * ease((u - .3) / .5) + (now - empty) * k)
    words(im, 'スタミナ', 130, 642, 46, INK, PAPER, 0, anchor='lm')
    gauge(im, 345, 642, 410, v, 60)
    words(im, f'{v}%', 950, 642, 58, RED if v <= C.HUNGRY else INK, PAPER, 0, anchor='rm')
    s = (f'移動で −{before - empty}%　' if before > empty else '') + (f'ごはんで ＋{now - empty}%' if n else 'ごはんを待っています')
    words(im, s, W / 2, 728, fit(s, 44, 860, 'b'), INK, PAPER, 0, 'b')


def bars(im, day, u):
    """The votes of yesterday."""
    q, v = day['question'], day['votes']
    total = v['A'] + v['B']
    sheet(im, W / 2, 560, 960, 470, .8, True, pop=max(.05, back(min(1, u / .25))))
    if u < .22:
        return
    d = ImageDraw.Draw(im)
    words(im, 'みんなの投票', W / 2, 396, 50, INK, PAPER, 0)
    for i, c in enumerate('AB'):
        y = 478 + i * 128
        w = round(800 * day['percent'][c] / 100 * ease((u - .3) / .7))
        col = (RED, GREEN)[i]
        words(im, f'{c}　{q[c]["label"]}', 140, y, fit(q[c]['label'] + 'A　', 44, 660, 'b'), INK, PAPER, 0, 'b', 'lm')
        d.rounded_rectangle((140, y + 34, 940, y + 66), 16, fill=(232, 222, 200))
        if w > 8:
            d.rounded_rectangle((140, y + 34, 140 + w, y + 66), 16, fill=col)
        words(im, f'{day["percent"][c]}%（{v[c]}票）', 945, y, 38, col, PAPER, 0, 'b', 'rm')
    if u > .9:
        s = f'{day["adopted"]} に決定！' if total else f'投票ゼロ！ 兄ちゃんは {day["adopted"]} に'
        if total and v['A'] == v['B']:
            s = f'同じ数！ 兄ちゃんは {day["adopted"]} に'
        words(im, s, W / 2, 752, 50, RED, PAPER, 0)


def power(im, g, u):
    """The cheering power against what the event needed."""
    sheet(im, W / 2, 470, 960, 300, -1, True, pop=max(.05, back(min(1, u / .25))))
    if u < .22:
        return
    d = ImageDraw.Draw(im)
    words(im, '応援パワー', 130, 398, 46, INK, PAPER, 0, anchor='lm')
    k = ease((u - .3) / .8)
    words(im, f'{round(g["power"] * k)}', 690, 392, 88, RED, PAPER, 0)
    words(im, f'/ 必要 {g["need"]}', 950, 404, 40, INK, PAPER, 0, 'b', 'rm')
    d.rounded_rectangle((130, 452, 950, 496), 22, fill=(232, 222, 200))
    w = 820 * min(1, g['power'] / g['need']) * k
    if w > 12:
        d.rounded_rectangle((130, 452, 130 + w, 496), 22, fill=GOLD)
    if u > 1.1:
        words(im, g['title'], W / 2, 562, fit(g['title'], 74, 880), BLUE, PAPER, 0)


def present(im, bag, u, sent=0):
    """What he carries to his brother: today's present large, those before it in a row below."""
    b, n = bag[-1], len(bag)
    sheet(im, W / 2, 560, 960, 620, -1, True, pop=max(.05, back(min(1, u / .25))))
    if u < .22:
        return
    words(im, f'弟へのおみやげ {n + sent}こ目', W / 2, 318, 54, INK, PAPER, 0)
    k = back(min(1, max(.02, (u - .3) / .35)))
    a = thing(b['pic'], 270)
    a = a.resize((max(2, round(a.width * k)), max(2, round(a.height * k))), Image.BILINEAR)
    paste(im, a, W / 2 - a.width / 2, 505 - a.height / 2)
    words(im, b['name'], W / 2, 692, fit(b['name'], 66, 860), RED, PAPER, 0)
    old = bag[:-1][-7:]
    for i, o in enumerate(old):
        a = thing(o['pic'], 92)
        paste(im, a, W / 2 + (i - (len(old) - 1) / 2) * 116 - a.width / 2, 796 - a.height / 2)
    if not old:
        words(im, '再会の日に、わたすよ', W / 2, 790, 44, BLUE, PAPER, 0, 'b')


@functools.lru_cache(200)
def thing(name, size):
    a = art('prop/' + name)
    a = a.crop(a.getchannel('A').getbbox())
    k = min(size / a.width, size / a.height)
    return a.resize((max(1, round(a.width * k)), max(1, round(a.height * k))), Image.LANCZOS)


def bag_page(im, bag, u, good=()):
    """He looks into his bag; good: the presents that would help, shown large at the end."""
    sheet(im, W / 2, 560, 960, 620, 1, True, pop=max(.05, back(min(1, u / .25))))
    if u < .22:
        return
    words(im, '兄ちゃんのかばん', W / 2, 318, 54, INK, PAPER, 0)
    if not good:
        L = bag[-15:]
        for i, b in enumerate(L):
            a = thing(b['pic'], 120)
            y = 10 * math.sin(u * 9 + i * 1.7)
            paste(im, a, 190 + i % 5 * 175 - a.width / 2, 440 + i // 5 * 150 + y - a.height / 2)
        x, y = 540 + 330 * math.sin(u * 3.1), 590 + 130 * math.sin(u * 4.7)  # a magnifying glass
        d = ImageDraw.Draw(im)
        d.line((x + 46, y + 46, x + 104, y + 104), fill=NAVY, width=24)
        d.ellipse((x - 64, y - 64, x + 64, y + 64), outline=NAVY, width=14)
        return
    k = back(min(1, max(.02, (u - .2) / .35)))
    for i, b in enumerate(good):
        x = W / 2 + (i - (len(good) - 1) / 2) * 430
        a = thing(b['pic'], 270)
        a = a.resize((max(2, round(a.width * k)), max(2, round(a.height * k))), Image.BILINEAR)
        paste(im, a, x - a.width / 2, 545 - a.height / 2)
        words(im, b['name'], x, 750, fit(b['name'], 54, 400 if len(good) > 1 else 820), RED, PAPER, 0)


def plea(film, q, bag, day):
    """The little brother calls, the elder one is worried and finds something in his bag."""
    good = {q[c]['send']: q[c] for c in 'AB'}
    good = [b for b in bag if b['n'] in good]
    bg = T.scenery(day['now']['ani'], int(day['date'][5:7]), T.dice(film.state, 'walk'))

    def shot(clip, face_to=None, page=None):
        def f(t, d):
            im = place(bg, 'day', 40 * t)
            shake = 9 * math.sin(t * 38) if clip == 'ani_surp_f' else 0
            put_dog(im, clip, t, W / 2 + shake, 820)
            if page:
                page(im, t)
            if page in (None, idea):  # the bag covers the place of the badge
                badge(im, day['n'])
            return im
        return f

    def idea(im, t):
        k = back(min(1, t / .25 + .2))
        x, y, r = 760, 620, 88 * k
        d = ImageDraw.Draw(im)
        for i in range(8):
            a = i * math.pi / 4 + t
            d.line((x + r * 1.3 * math.cos(a), y + r * 1.3 * math.sin(a), x + r * 1.65 * math.cos(a), y + r * 1.65 * math.sin(a)), fill=GOLD, width=14)
        d.ellipse((x - r, y - r, x + r, y + r), fill=GOLD, outline=NAVY, width=8)
        words(im, '！', x, y, max(8, round(120 * k)), NAVY, GOLD, 0)
    film.shot(shot('ani_surp_f'), [('ani', T.P.PANIC)], fx=[(0, 'surprise', .7)])
    film.shot(shot('ani_happy_f', page=idea), [('ani', T.P.IDEA)], fx=[(0, 'sparkle', .7)])
    film.shot(shot('ani_look_s', page=lambda im, t: bag_page(im, bag, t)), [], least=1.9, fx=[(0, 'whoosh', .4)] + [(.3 + .3 * i, 'count', .5) for i in range(5)])
    film.shot(shot('ani_happy_f', page=lambda im, t: bag_page(im, bag, t, good)), [('ani', T.P.FOUND)], fx=[(.2, 'good', .7)])


def delivery(film, old, day):
    """To the post office, over the sea, to the little brother; and the elder one is relieved."""
    choice = old['question'][old['adopted']]
    bg = T.scenery(old['now']['ani'] if 'now' in old else old['after']['ani'], int(day['date'][5:7]), T.dice(film.state, 'walk'))

    def go(t, d):
        im = place(bg, 'day', 0)
        put_prop(im, 'post', 720, t, FOOT - 40)
        x = -80 + 400 * ease(t / 1.1)
        run = t < 1.1
        put_dog(im, 'ani_run_s' if run else 'ani_happy_f', t, x, 660)
        a = thing('parcel', 190)
        paste(im, a, x + (150 if run else 190) - a.width / 2, FOOT - a.height + (-150 - 16 * abs(math.sin(t * 9)) if run else 20))
        return im
    film.shot(go, [('ani', T.P.POST)], fx=[(.14 * i, 'step', .5) for i in range(8)])
    c = Chart(film.route, film.state)
    k = cams(c)

    def fly_(t, d):
        u = ease((t - .2) / (d - .5))
        im = c.draw(k['whole'], t)
        z = k['whole'][2]
        p, q = [((s[0] - k['whole'][0]) * z + W / 2, (s[1] - k['whole'][1]) * z + H / 2) for s in (c.spot(c.now['ani']), c.spot(c.now['oto']))]
        dr = ImageDraw.Draw(im)
        spot = lambda v: (p[0] + (q[0] - p[0]) * v, p[1] + (q[1] - p[1]) * v - 330 * math.sin(math.pi * v))
        for i in range(40):
            if i / 40 < u and i % 2 == 0:
                dr.line((*spot(i / 40), *spot((i + 1) / 40)), fill=(255, 255, 255), width=9)
        x, y = spot(u)
        a = thing('parcel', 150)
        paste(im, a, x - a.width / 2, y - a.height / 2 - 40)
        credit(im)
        return im
    film.shot(fly_, [('nar', T.P.CARRY)], least=2.6, fx=[(.1, 'whoosh', .5), (.9, 'horn', .4)])

    def there(t, d):
        im = place('tropic', 'day', 60)
        put_dog(im, 'oto_happy_f', t, 700, 760, flip=True)
        a = thing(choice['pic'], 300)
        s = back(min(1, t / .3 + .1))
        a = a.resize((max(2, round(a.width * s)), max(2, round(a.height * s))), Image.BILINEAR)
        shadow(im, 280, FOOT, 110)
        paste(im, a, 280 - a.width / 2, FOOT + 14 - a.height - 14 * abs(math.sin(t * 5)))
        title(im, 'とどいた！', t, 480, 130)
        return im
    film.shot(there, [('oto', choice['end'])], fx=[(0, 'great', .8)], tail=.35)

    def calm(t, d):
        im = place(bg, 'evening', 30 * t)
        put_dog(im, 'ani_sit_f', t, W / 2, 860)
        return im
    film.shot(calm, [('ani', T.P.RELIEF)], least=2.2, fx=[(1., 'good', .6)])


def choices(im, q, u, sub=True):
    sheet(im, W / 2, 610, 980, 640, 0, True, pop=max(.05, back(min(1, u / .25))))
    if u < .22:
        return
    d = ImageDraw.Draw(im)
    words(im, '弟に、何をする？' if q['kind'] == 'sos' and q['A']['send'] == q['B']['send'] else 'どっちを送る？' if q['kind'] == 'sos' else '次はどうする？', W / 2, 390, 84, NAVY, PAPER, 0)
    for i, c in enumerate('AB'):
        if u < .5 + .3 * i:
            continue
        y, col = 540 + i * 150, (RED, GREEN)[i]
        d.rounded_rectangle((104, y - 62, 976, y + 62), 34, fill=col)
        d.ellipse((120, y - 50, 220, y + 50), fill=(255, 255, 255))
        d.text((170, y - 2), c, font=font(72), fill=col, anchor='mm')
        s = q[c]['label']
        d.text((598, y), s, font=font(fit(s, 58, 700)), fill=(255, 255, 255), anchor='mm')
    if sub:
        words(im, 'コメント欄の A か B に、ハートを押してね', W / 2, 815, 44, INK, PAPER, 0, 'b')
        words(im, 'どちらか片方・しめきり：あした 15:00', W / 2, 875, 42, RED, PAPER, 0, 'b')


def help_card(im, u):
    sheet(im, W / 2, 560, 960, 500, 1, True, pop=max(.05, back(min(1, u / .25))))
    if u < .22:
        return
    d = ImageDraw.Draw(im)
    for i, (a, b, c) in enumerate((('いいね', '1個で ＋10m', BLUE), ('再投稿', f'スタミナ ＋{C.MEAL}%', ORANGE), ('コメントのハート', 'AかBを決める', GREEN))):
        y = 420 + i * 142
        d.rounded_rectangle((110, y - 50, 470, y + 50), 50, fill=c)
        d.text((290, y), a, font=font(fit(a, 52, 320)), fill=(255, 255, 255), anchor='mm')
        words(im, '→', 520, y, 50, INK, PAPER, 0)
        words(im, b, 570, y, fit(b, 52, 390), c, PAPER, 0, anchor='lm')


def credit(im, s='地図：© OpenStreetMap contributors／国土地理院 標高タイル'):
    ImageDraw.Draw(im).text((W / 2, 1690), s, font=font(26, 'b'), fill=(255, 255, 255), stroke_width=3, stroke_fill=(10, 40, 70), anchor='mm')


def label(im, x, y, s, col):
    x = min(W - 60 - font(46, 'b').getlength(s) / 2, max(60 + font(46, 'b').getlength(s) / 2, x))
    d = ImageDraw.Draw(im)
    w = font(46, 'b').getlength(s) / 2 + 30
    d.rounded_rectangle((x - w, y - 40, x + w, y + 40), 40, fill=(255, 255, 255), outline=col, width=6)
    d.text((x, y), s, font=font(46, 'b'), fill=col, anchor='mm')


def the_map(film, chart_, day, after, brief=False):
    c = cams(chart_)
    n = day['n']
    a, o = after['ani'], after['oto']
    stage = T.stage(film.route, film.state)

    def whole(t, d):
        u = t / d
        im = chart_.draw(fly(c['whole'], c['ani'], (u - .42) / .5), t, u=1.)
        if u < .45:
            sheet(im, 390, 470, 640, 210, -2, True)
            words(im, '二匹をつなぐ道', 390, 424, 42, INK, PAPER, 0, 'b')
            words(im, f'あと {km(after["route_m"])}', 390, 506, 76, RED, PAPER, 0)
        elif u > .8:
            label(im, W / 2, H / 2 + 70, f'{a["pref"]}{a["town"]}', BLUE)
        credit(im)
        return im

    def little(t, d):
        im = chart_.draw(fly(c['ani'], c['oto'], t / 1.1), t)
        if t > 1.2:
            label(im, W / 2, H / 2 + 70, f'弟は {o["pref"]}{o["town"]}で待っている', ORANGE)
        credit(im)
        return im

    def both(t, d):
        im = chart_.draw(fly(c['oto'], c['both'], t / 1.0), t)
        sheet(im, W / 2, 380, 900, 230, 0, True)
        words(im, '二匹の間のきょり', W / 2, 320, 44, INK, PAPER, 0, 'b')
        words(im, f'直線 {km(after["line_m"])}', W / 2, 388, 72, RED, PAPER, 0)
        words(im, f'道のりで あと {km(after["route_m"])}', W / 2, 456, 40, INK, PAPER, 0, 'b')
        credit(im)
        return im
    film.shot(whole, [('ani', T.place_line(a))], least=3.0, lead=1.6, tail=.2, fx=[(.2, 'whoosh', .5), (1.3, 'whoosh', .5)])
    if not brief:
        film.shot(both if n % 2 else little, [], least=1.9, fx=[(0, 'whoosh', .4)])


def make(route, state):
    """The film of the last day."""
    film = Film(route, state)
    day = state['days'][-1]
    q = day['question']
    r = T.dice(state, 'film')
    if state['status'] == 'reunited':
        return reunion(film)
    if day['n'] == 1:
        intro(film)
    else:
        old = state['days'][-2]
        scene = situation(q, day)
        # 1. what happens today, at once
        film.bgm('event')

        def hook(t, d):
            im = scene(t, d)
            title(im, headline(q['head'])[0], t, 480, headline(q['head'])[1])
            badge(im, day['n'])
            belly(im, state['ani']['stamina'])
            return im
        film.shot(hook, [('oto' if q['kind'] == 'sos' else 'ani', q['say'])], least=1.9, tail=.1, lead=.05, fx=[(0, 'surprise', .8)])
        # 2. the vote and what came of it
        film.bgm(r.choice(['walk1', 'walk2', 'walk3']))
        choice, g = old['question'][old['adopted']], old['grade']
        oq = old['question']
        if oq['kind'] == 'sos':  # the choice was made where the elder brother is
            oq = {**oq, 'bg': T.scenery(old['after']['ani'], int(day['date'][5:7]), T.dice(state, 'walk'))}
        res = result_picture(oq, old, choice, g)

        def vote(t, d):
            im = res(0, d).filter(ImageFilter.GaussianBlur(10))
            bars(im, old, t)
            return im
        film.shot(vote, [], least=2.3, fx=[(.05, 'whoosh', .4), (.9, 'good', .7)])

        def outcome(t, d):
            im = res(t, d)
            if g:
                power(im, g, t)
            elif far:
                ride = {'train': '列車で移動', 'bus': 'バスで移動', 'truck': 'トラックで移動', 'ship': '船で移動'}[old["move"]["by"]]
                sheet(im, W / 2, 440, 860, 230, -1, True)
                words(im, ride, W / 2, 392, 50, INK, PAPER, 0)
                words(im, f'＋{km(round(old["move"]["ani_ride"] * ease(t / 1.2)))}', W / 2, 474, 92, GREEN, PAPER, 0)
            return im
        lines = [('nar', choice['end'])] + ([('nar', g['line'])] if g else [])
        reach, ride_day = old['move']['tier'], old['question']['kind'] in ('ride', 'ship') and choice['by']
        far = bool(ride_day) and (reach == 'town' or choice['by'] == 'ship') and old['move']['ani_ride'] > 0
        if old['question']['kind'] == 'sos':
            delivery(film, old, day)
        elif not ride_day or far or choice.get('gift') and reach != 'sleep':  # else the ride itself is told by journey()
            film.shot(outcome, lines, least=2.4, fx=[(1.0, 'great' if g and g['grade'] == 'great' else 'good', .7)] + (
                [(0, {'train': 'train', 'bus': 'car', 'truck': 'car', 'ship': 'horn'}[choice['by']], .5)] if choice['by'] else []))
        bag = state.get('bag', [])
        if bag and bag[-1]['n'] == old['n']:
            def gift(t, d):
                im = place(T.scenery(old['after']['ani'], int(day['date'][5:7]), T.dice(state, 'walk')), 'day', 30 * t)
                put_dog(im, 'ani_happy_f', t, W / 2, 760)
                present(im, bag, t, len(state.get('sent', [])))
                return im
            film.shot(gift, [('ani', T.P.BAG[len(bag) % 3])], least=2.2, fx=[(.1, 'whoosh', .4), (.35, 'sparkle', .7)])
        journey(film, old, day)
        # 3. the numbers: how far the cheers carried them
        lots = old['likes'] >= 10

        def ani_walk(t, d):
            sky, _ = air(old['question'], old)
            im = place(T.scenery(old['after']['ani'], int(day['date'][5:7]), T.dice(state, 'walk')), 'day' if sky in ('storm', 'night') else sky, (430 if lots else 260) * t)
            put_dog(im, 'ani_run_s' if lots else 'ani_walk_s' if old['move']['stamina'][0] > C.HUNGRY else 'ani_tired_s', t, 520, 800)
            info(im, old, t)
            return im
        few = reach in ('mishap', 'truck') and old['likes'] <= trip.SAID
        film.shot(ani_walk, [('ani', trip.after_all(old['likes']) if few and reach == 'mishap' else T.likes_line(old['likes']))], least=2.4, fx=[(.3 + .1 * i, 'count', .5) for i in range(min(9, old['likes']))] + [(1.2, 'coin', .5)])

        if old['likes'] == old.get('goal', trip.GOAL) - 1 and old['move']['by'] != 'ship':
            def nearly(t, d):
                im = place(scene_after(old, day, state), 'evening', 0)
                put_dog(im, 'ani_surp_f', t, W / 2 + 8 * math.sin(t * 36), 820)
                title(im, 'あと1個！', t, 440, 160)
                pill(im, aim(old.get('goal', trip.GOAL)), 620)
                return im
            film.shot(nearly, [('ani', trip.NEARLY)], fx=[(0, 'surprise', .7)])
        n, empty = old['reposts'], old['move']['stamina'][1]

        def eat(t, d):
            sky, _ = air(old['question'], old)
            im = place(T.scenery(old['after']['ani'], int(day['date'][5:7]), T.dice(state, 'walk')), 'evening' if not n else 'day' if sky in ('storm', 'night') else sky, 0 if n else 60 * t)
            put_dog(im, 'ani_eat_s' if n else 'ani_tired_s' if empty <= C.HUNGRY else 'ani_look_s', t, 430 if n else 520, 800)
            if n:
                put_prop(im, 'gohan', 800, t, FOOT + 14)
            meal(im, old, t)
            return im
        film.shot(eat, [('ani', T.reposts_line(n, empty))], least=2.6, fx=[(.9 + .1 * i, 'count', .5) for i in range(min(9, n))] + ([(1.8, 'coin', .5)] if n else []))
        # 4. where they are
        the_map(film, Chart(route, state), day, old['after'], brief=film.t > 27 or day['n'] == trip.FIRST or 'sos' in (q['kind'], old['question']['kind']))
        # 5. today's situation in full
        film.bgm('event')

        def today(t, d):
            im = scene(t + 1, d)
            badge(im, day['n'])
            belly(im, state['ani']['stamina'])
            return im
        film.shot(today, [('nar', q['tell'])], fx=[(0, 'whoosh', .4)] + ([(0, q['id'], .5)] if q['id'] in ('rain', 'wind') else []))
        if q['kind'] == 'sos':
            plea(film, q, state['bag'], day)
    if day['n'] == trip.FIRST:
        news(film, day['goal'])
    elif day.get('goal_before', day.get('goal')) != day.get('goal'):
        goal_news(film, day)
    question(film, q, day)
    ending(film, day, r)
    return film


def news(film, goal):
    """Once, on the day on which the likes began to decide how far he gets."""
    N = T.P.NEWS
    film.bgm('walk2')

    def steps(t, d):
        im = place('snow', 'day', 160 * t)
        put_dog(im, 'ani_run_s', t, W / 2, 620)
        sheet(im, W / 2, 610, 1000, 720, 0, True, pop=max(.05, back(min(1, t / .25))))
        if t > .2:
            words(im, 'いいねの数で、行ける所が変わる！', W / 2, 320, 56, INK, PAPER, 0)
            for i, (a, b) in enumerate(trip.table(goal)):
                if t < .45 + .4 * i:
                    break
                y, col = 432 + i * 116, ((150, 130, 118), GREEN, RED, BLUE, ORANGE)[i]
                ImageDraw.Draw(im).rounded_rectangle((74, y - 48, 372, y + 48), 48, fill=col)
                heart(im, 126, y, 26, (255, 255, 255))
                words(im, a, 250, y, 50, (255, 255, 255), col, 0)
                words(im, b, 400, y, fit(b, 50, 590), col, PAPER, 0, anchor='lm')
        return im
    film.shot(steps, [('nar', N[0]), ('nar', trip.NEWS[0])], tail=.6, fx=[(0, 'sparkle', .7)] + [(.45 + .4 * i, 'pop', .5) for i in range(5)])

    def same(t, d):
        im = place('snow', 'day', 260)
        put_prop(im, 'wakare', W / 2, t)
        sheet(im, W / 2, 470, 960, 260, 1, True, pop=max(.05, back(min(1, t / .25))))
        if t > .2:
            words(im, 'A か B で、することを選ぶ！', W / 2, 410, 62, INK, PAPER, 0)
            words(im, '進むきょりは同じ！', W / 2, 525, 84, RED, PAPER, 0)
        return im
    film.shot(same, [('nar', trip.NEWS[1])], fx=[(.1, 'coin', .6)])

    def keep(t, d):
        im = place('coast', 'evening', 30 * t)
        put_dog(im, 'ani_happy_f', t, W / 2, 780)
        sheet(im, W / 2, 500, 960, 420, -1, True, pop=max(.05, back(min(1, t / .25))))
        if t > .2:
            words(im, 'おみやげを集めて', W / 2, 375, 74, INK, PAPER, 0)
            words(im, '再会の日に、弟へ！', W / 2, 640, 76, RED, PAPER, 0)
            for i, p in enumerate(('star', 'apple', 'woodbear', 'medal', 'letter')):
                a = thing(p, 140)
                if t > .4 + .15 * i:
                    paste(im, a, W / 2 + (i - 2) * 172 - a.width / 2, 508 - a.height / 2)
        return im
    film.shot(keep, [('ani', N[2])], fx=[(.4 + .15 * i, 'pop', .5) for i in range(5)])


def question(film, q, day):
    scene = situation(q, day)

    def ask(t, d):
        im = scene(t + 4, d)
        choices(im, q, t)
        if t > 1.2 and day.get('goal'):
            pill(im, aim(day['goal']), 996, u=(t - 1.2) / .25)
        return im
    film.shot(ask, [('nar', T.ASK), ('nar', f"A、{q['A']['label']}！"), ('nar', f"B、{q['B']['label']}！")], tail=.5, fx=[(0, 'ask', .8), (.5, 'pop', .6), (.8, 'pop', .6)])


def ending(film, day, r):
    stage = T.stage(film.route, film.state)
    film.bgm('miss')
    call = T.CALL[0] if day['n'] <= 3 else r.choice(T.CALL)

    def card(t, d):
        im = place('coast', 'evening', 40 * t)
        put_dog(im, 'ani_happy_f', t, 400, 760)
        put_prop(im, 'gohan', 800, t, FOOT + 14)
        help_card(im, t)
        if t > .5 and day.get('goal'):
            pill(im, aim(day['goal']), 880, u=(t - .5) / .25)
        return im
    if day['n'] != trip.FIRST:  # on that day everything was just explained
        film.shot(card, [('nar', call)], fx=[(.05, 'whoosh', .4), (.4, 'pop', .5)])
    ani = day['n'] % 3 == 0
    who = 'ani' if ani else 'oto'
    line = r.choice((T.ANI_END if ani else T.OTO_END)[stage])
    clip = ('ani_miss_c' if stage == 'far' else 'ani_face_c') if ani else ('oto_sad_c' if stage == 'far' else 'oto_hope_c')

    def last(t, d):
        im = place('tropic' if not ani else 'coast', 'evening' if stage == 'far' else 'day', 20 * t)
        put_dog(im, clip, t, W / 2 + (30 if ani else 0), 1180 + round(60 * t / d) // 4 * 4, 1520, flip=not ani)
        words(im, 'つづく', 900, 300, 60, PAPER, NAVY)
        return im
    film.shot(last, [(who, line)], tail=.7)


def intro(film):
    route, state = film.route, film.state
    c = Chart(route, state)
    k = cams(c)
    north, south = k['ani'], k['oto']
    I = T.INTRO
    film.bgm('miss')

    def m1(t, d):
        im = c.draw(fly(k['whole'], north, t / d), t, trail=False, pins=t > d * .1)
        title(im, '遠くはなれた\n兄弟犬', t, 480, 130)
        credit(im)
        return im
    film.shot(m1, [('nar', I[0])], fx=[(0, 'sparkle', .5), (.4, 'whoosh', .5)], tail=0)

    def m2(t, d):
        im = c.draw(fly(north, south, t / d), t, trail=False)
        credit(im)
        return im
    film.shot(m2, [('nar', I[1])], fx=[(0, 'whoosh', .5)], tail=.05)

    def ani(t, d):
        im = place('snow', 'day', 170 * t)
        put_dog(im, 'ani_walk_s', t, 520, 860)
        weather(im, 'snow', t)
        label(im, W / 2, 360, '北海道・宗谷岬', BLUE)
        title(im, '兄ちゃん', t, 480, 120, (150, 205, 255))
        return im
    film.bgm('walk1')
    film.shot(ani, [('ani', I[3])], fx=[(0, 'pop', .6)], tail=.1)

    def oto(t, d):
        im = place('tropic', 'evening', 30 * t)
        put_dog(im, 'oto_sad_f', t, 540, 820)
        label(im, W / 2, 360, '沖縄・波照間島', ORANGE)
        title(im, '弟', t, 480, 130, (255, 196, 130))
        return im
    film.shot(oto, [('oto', I[4])], fx=[(0, 'pop', .6)], tail=.1)

    def both(t, d):
        im = c.draw(k['whole'], t)
        sheet(im, 390, 470, 640, 230, -2, True)
        words(im, '二匹をつなぐ道', 390, 418, 44, INK, PAPER, 0, 'b')
        words(im, km(round(route.length * ease(t / 1.3))), 390, 506, 92, RED, PAPER, 0)
        credit(im)
        return im
    film.shot(both, [('nar', I[2])], fx=[(.1 + .12 * i, 'count', .4) for i in range(9)] + [(1.3, 'coin', .7)], tail=.1)

    def rule(kind):
        def f(t, d):
            im = place('snow', 'day', 420 * ease(t / d) if kind == 'like' else 420)
            put_dog(im, 'ani_run_s' if kind == 'like' else 'ani_eat_s', t, 540 if kind == 'like' else 430, 780)
            if kind != 'like':
                put_prop(im, 'gohan', 795, t, FOOT + 14)
            sheet(im, W / 2, 560, 960, 330, -1 if kind == 'like' else 1, True, pop=max(.05, back(min(1, t / .25))))
            if t > .2:
                words(im, ('いいね' if kind == 'like' else '再投稿') + ' 1つで', W / 2, 490, 76, INK, PAPER, 0)
                words(im, *(('兄ちゃん ＋10m', W / 2, 615, 104, BLUE) if kind == 'like' else (f'スタミナ ＋{C.MEAL}%', W / 2, 615, 104, ORANGE)), PAPER, 0)
            return im
        return f
    film.shot(rule('like'), [('nar', I[5])], fx=[(.1, 'coin', .6)], tail=.05)

    def hungry(t, d):
        im = place('snow', 'evening', 420 + 90 * t)
        put_dog(im, 'ani_tired_s', t, 520, 800)
        weather(im, 'snow', t)
        belly(im, round(C.FULL - 80 * ease((t - .3) / (d - .8))))
        return im
    film.shot(hungry, [('ani', I[7])], tail=.1)
    film.shot(rule('meal'), [('nar', I[6])], fx=[(.1, 'coin', .6)], tail=.05)
    scene = situation(state['days'][-1]['question'], state['days'][-1])

    def first(t, d):
        im = scene(t, d)
        title(im, headline(state['days'][-1]['question']['head'])[0], t, 470, min(110, headline(state['days'][-1]['question']['head'])[1]))
        return im
    film.bgm('event')
    q = state['days'][-1]['question']
    film.shot(first, [('nar', q['tell']), ('ani', q['say'])], fx=[(0, 'car', .4)])


def reunion(film):
    route, state = film.route, film.state
    c = Chart(route, state)
    k = cams(c)
    R = T.REUNION
    old = state['days'][-2]['after']
    bg = 'tropic' if old['oto']['pref'] in ('沖縄県', '') else 'field'
    film.bgm('miss')
    meet = (*c.spot(state['oto']['s']), 1.5)

    def m(t, d):
        im = c.draw(fly(k['whole'], meet, t / d), t)
        credit(im)
        title(im, 'ついに……', t, 440, 130)
        return im
    film.shot(m, [], least=2.6, fx=[(0, 'whoosh', .5)])

    def see(t, d):
        im = place(bg, 'evening', 30 * t)
        put_dog(im, 'ani_look_s', t, 420, 860)
        put_dog(im, 'oto_look_s', t, 1010, 300, FOOT - 60, flip=True)
        return im
    film.shot(see, [('ani', R[0])], tail=.3)

    def notice(t, d):
        im = place(bg, 'evening', 60)
        put_dog(im, 'oto_hope_c', t, W / 2, 1180, 1520, flip=True)
        return im
    film.shot(notice, [('oto', R[1])], fx=[(.2, 'sparkle', .7)])
    film.bgm('reunion')

    def run(t, d):
        im = place(bg, 'evening', 80)
        u = ease(t / d) ** 1.4
        put_dog(im, 'ani_run_s', t, -120 + 460 * u, 760)
        put_dog(im, 'oto_happy_f', t, 780, 640, flip=True)
        return im
    film.shot(run, [('ani', R[2]), ('oto', R[3])], least=2.6, fx=[(.12 * i, 'step', .5) for i in range(18)])

    def hug(line):
        def f(t, d):
            im = place(bg, 'evening', 80)
            put_dog(im, 'ani_happy_f', t, 370 + 12 * math.sin(t * 3), 860)
            put_dog(im, 'oto_happy_f', t + .2, 730 - 12 * math.sin(t * 3), 760, flip=True)
            d_ = ImageDraw.Draw(im)
            for i, (a, b, s) in enumerate(_flakes[:26]):
                x, y = a * W, (b * 1300 - 260 * t) % 1300
                z = 10 + 16 * s
                d_.pieslice((x - z, y - z, x, y), 180, 360, fill=(255, 130, 150))
                d_.pieslice((x, y - z, x + z, y), 180, 360, fill=(255, 130, 150))
                d_.polygon([(x - z, y - z / 2), (x + z, y - z / 2), (x, y + z)], fill=(255, 130, 150))
            return im
        return f
    film.shot(hug(0), [('oto', R[4]), ('ani', R[5])], fx=[(0, 'great', .8)], tail=.4)

    bag = state.get('bag', [])
    if bag:
        def open_(t, d):
            im = place(bg, 'evening', 80)
            put_dog(im, 'ani_happy_f', t, 330, 620)
            put_dog(im, 'oto_happy_f', t + .2, 760, 560, flip=True)
            sheet(im, W / 2, 560, 1000, 700, 0, True)
            words(im, f'おみやげ、ぜんぶで {len(bag) + len(state.get("sent", []))}こ！', W / 2, 275, 62, RED, PAPER, 0)
            rows, shown = -(-len(bag) // 6), min(len(bag), int(t / d * 1.25 * len(bag)) + 1)
            page = max(0, -(-shown // 6) - 4)  # the last four rows
            for i, b in enumerate(bag[page * 6:shown]):
                a = thing(b['pic'], 128)
                paste(im, a, 160 + i % 6 * 152 - a.width / 2, 405 + i // 6 * 142 - a.height / 2)
            return im
        film.shot(open_, [(w, s) for w, _, s in T.P.OPEN], least=6.5, tail=.4, fx=[(.2 + .18 * i, 'pop', .35) for i in range(min(28, len(bag)))])

    def back_(t, d):
        z = fly(k['whole'], (*k['whole'][:2], k['whole'][2] * 1.12), t / d)
        im = c.draw(z, t)
        n = sum(x['likes'] or 0 for x in state['days'][:-1])
        p = sum(x['reposts'] or 0 for x in state['days'][:-1])
        sheet(im, W / 2, 420, 940, 330, 0, True)
        words(im, f'{len(state["days"]) - 1}日間の旅', W / 2, 320, 60, INK, PAPER, 0)
        words(im, f'いいね {n:,}件　再投稿 {p:,}件', W / 2, 410, 48, INK, PAPER, 0, 'b')
        s = f'応援で {km(old["ani"]["cheer"])}　ごはん {p:,}杯'
        words(im, s, W / 2, 500, fit(s, 66, 840), RED, PAPER, 0)
        credit(im)
        return im
    film.shot(back_, [('ani', R[6])], least=4.)
    film.shot(hug(1), [('oto', R[7]), ('nar', R[8])], tail=.3)

    def end(t, d):
        im = place(bg, 'night', 80)
        weather(im, 'stars', t)
        put_dog(im, 'ani_sit_f', t, 400, 800)
        put_dog(im, 'oto_happy_f', t, 720, 640, flip=True)
        title(im, 'おしまい', t, 420, 150)
        words(im, '応援、ありがとうございました', W / 2, 620, 56, PAPER, NAVY, kind='b')
        return im
    film.shot(end, [('nar', R[9])], tail=1.8, fx=[(0, 'sparkle', .7)])
    return film
