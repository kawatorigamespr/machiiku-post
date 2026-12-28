"""The brothers' journey: distances, places, votes and events. No network and no clock here, so everything can be tested.

One line runs from Cape Soya (0 m) to the southern end of Hateruma. Its length on land is the length of real
walking routes. A like moves the elder brother 10 m along it, a repost moves the younger one 10 m the other way.
Rides (train, bus, ship) are booked apart from these cheers. Metres are integers.
"""
import bisect, hashlib, json, math, pathlib, random, re, unicodedata

HERE = pathlib.Path(__file__).resolve().parent / 'typea'
STEP = 10  # metres for one like or one repost
MEET = 50  # metres; closer than this the two can see and reach each other
NEAR_STATION = 3000


class Route:
    def __init__(self, data=None):
        d = data or json.loads((HERE / 'route.json').read_text(encoding='utf-8'))
        self.at, self.pts, self.sections, self.marks, self.places = d['at'], d['pts'], d['sections'], d['marks'], d['places']
        self.length = self.at[-1]

    def pos(self, s):
        """[lon, lat] of a point on the line."""
        s = min(max(s, 0), self.length)
        i = min(bisect.bisect_right(self.at, s), len(self.at) - 1)
        a, b = self.at[i - 1], self.at[i]
        t = (s - a) / (b - a) if b > a else 0
        return [round(p + (q - p) * t, 6) for p, q in zip(self.pts[i - 1], self.pts[i])]

    def section(self, s, way):
        """The section entered when going on from s in the direction way (1 south, -1 north)."""
        for x in self.sections:
            if (x['from'] <= s < x['to']) if way > 0 else (x['from'] < s <= x['to']):
                return x
        return None

    def place(self, s):
        """{'pref':…, 'town':…} on land; the ship's name at sea."""
        i = bisect.bisect_right([p[0] for p in self.places], s) - 1
        return {'pref': self.places[max(i, 0)][1], 'town': self.places[max(i, 0)][2]}

    def next_mark(self, s, way, least=1):
        m = [x for x in self.marks if (x[0] - s) * way >= least]
        return (min if way > 0 else max)(m, key=lambda x: x[0]) if m else None

    def near_station(self, s):
        return any(n.endswith('駅') and abs(a - s) <= NEAR_STATION for a, n in self.marks)


def metres_between(a, b):
    p, q = math.radians(a[1]), math.radians(b[1])
    h = math.sin((q - p) / 2) ** 2 + math.cos(p) * math.cos(q) * math.sin(math.radians(b[0] - a[0]) / 2) ** 2
    return 2 * 6371008.8 * math.asin(math.sqrt(h))


def new_state(route, start):
    dog = lambda s: {'s': s, 'cheer': 0, 'ride': 0, 'waiting': 0}
    return {'version': 1, 'status': 'running', 'start': start, 'ani': dog(0), 'oto': dog(route.length), 'days': []}


WAY = {'ani': 1, 'oto': -1}


def walk(route, dog, way, metres):
    """Walk on; at a harbour the rest is kept and used after the ship. Returns the metres walked now."""
    left, done = metres, 0
    while left > 0:
        x = route.section(dog['s'], way)
        if x is None or x['kind'] == 'ship':
            break
        end = x['to'] if way > 0 else x['from']
        n = min(left, abs(end - dog['s']))
        dog['s'] += way * n
        left -= n
        done += n
    dog['waiting'] += left
    return done


def sail(route, dog, way):
    """Take the ship to its next port. Returns (metres, port) or None if the dog is not at a harbour."""
    x = route.section(dog['s'], way)
    if not x or x['kind'] != 'ship':
        return None
    m = route.next_mark(dog['s'], way)
    n = abs(m[0] - dog['s'])
    dog['s'] = m[0]
    dog['ride'] += n
    x = route.section(dog['s'], way)
    if x and x['kind'] == 'walk' and dog['waiting']:
        rest, dog['waiting'] = dog['waiting'], 0
        walk(route, dog, way, rest)
    return n, m[1]


def ride(route, dog, limit):
    """A train or a bus to the next station ahead, never past the younger brother. Returns (metres, name)."""
    x = route.section(dog['s'], 1)
    if not x or x['kind'] == 'ship':
        return None
    m = route.next_mark(dog['s'], 1, NEAR_STATION + 1)
    if not m or m[0] > x['to']:
        m = [x['to'], next(n for a, n in route.marks if a == x['to'])]
    to, name = (limit, '弟のいる場所') if m[0] >= limit else m
    n = max(0, to - dog['s'])
    dog['s'] += n
    dog['ride'] += n
    return n, name


def lift(route, dog, limit):
    """The younger one is taken to the next station or harbour, never past his brother."""
    x = route.section(dog['s'], -1)
    if not x or x['kind'] == 'ship':
        return None
    m = route.next_mark(dog['s'], -1, NEAR_STATION + 1)
    if not m or m[0] < x['from']:
        m = [x['from'], next(n for a, n in route.marks if a == x['from'])]
    to, name = (limit, '兄ちゃんのいる場所') if m[0] <= limit else m
    n = max(0, dog['s'] - to)
    dog['s'] -= n
    dog['ride'] += n
    return n, name


def together(route, state):
    """Judged by where they really are, not by the sum of the distances."""
    a, o = state['ani']['s'], state['oto']['s']
    return a >= o or metres_between(route.pos(a), route.pos(o)) <= MEET


def vote_of(text):
    """'A' or 'B' when a comment begins with it (full width and small letters too), else None."""
    t = unicodedata.normalize('NFKC', text or '').strip().upper()
    t = t.lstrip('「『"\'([【<#→・ ')
    m = re.match(r'([AB])(?![A-Z])', t)
    return m[1] if m else None


def tally(comments, start, end):
    """One vote for each person: the first valid one between start and end. comments: (person, time, text)."""
    seen, n, ignored = set(), {'A': 0, 'B': 0}, 0
    for who, at, text in sorted(comments, key=lambda c: c[1]):
        v = vote_of(text)
        if v is None or not start <= at <= end or who in seen:
            ignored += 1
            continue
        seen.add(who)
        n[v] += 1
    return {**n, 'ignored': ignored}


def winner(votes, safe):
    return safe if votes['A'] == votes['B'] else max('AB', key=votes.get)


def percent(votes):
    t = votes['A'] + votes['B']
    a = round(100 * votes['A'] / t) if t else 0
    return {'A': a, 'B': 100 - a if t else 0}


def settle(route, state, likes, reposts, votes):
    """Book one day's numbers. The caller makes sure this happens once for a day (see 'count' there)."""
    if min(likes, reposts, votes['A'], votes['B']) < 0:
        raise ValueError('negative numbers')
    day = state['days'][-1]
    if day.get('move'):
        raise RuntimeError(f"day {day['n']} is already settled")
    ani, oto = state['ani'], state['oto']
    move = {'ani_cheer': likes * STEP, 'oto_cheer': reposts * STEP, 'ani_ride': 0, 'oto_ride': 0, 'by': None, 'to': None, 'oto_by': None, 'oto_to': None}
    for name, dog in (('ani', ani), ('oto', oto)):
        dog['cheer'] += move[name + '_cheer']
        walk(route, dog, WAY[name], move[name + '_cheer'])
    adopted = winner(votes, day['question']['safe'])
    choice = day['question'][adopted]
    if not together(route, state):
        got, by = sail(route, oto, -1), 'ship'
        if not got and reposts and not any((d.get('move') or {}).get('oto_ride') for d in state['days'][-4:-1]):
            got, by = lift(route, oto, ani['s']), 'truck'  # somebody kind, on a day with a repost
        if got and got[0]:
            move.update(oto_ride=got[0], oto_by=by, oto_to=got[1])
    if not together(route, state):
        got = None
        if (route.section(ani['s'], 1) or {}).get('kind') == 'ship':
            got, by = sail(route, ani, 1), 'ship'
        elif choice['by'] in ('train', 'bus', 'truck'):
            got, by = ride(route, ani, oto['s']), choice['by']
        if got:
            move.update(ani_ride=got[0], by=by, to=got[1])
    over = ani['s'] - oto['s']
    if over > 0:  # they meet where the younger one is; nobody goes past the other
        back = min(over, move['ani_ride'])
        ani['s'] -= over
        ani['ride'] -= back
        move['ani_ride'] -= back
        ani['waiting'] += over - back
    day.update(move=move, adopted=adopted, percent=percent(votes), after=snapshot(route, state))
    if together(route, state):
        state['status'] = 'reunited'
    return day


def snapshot(route, state):
    out = {}
    for k in ('ani', 'oto'):
        d = state[k]
        lon, lat = route.pos(d['s'])
        out[k] = {**d, 'lon': lon, 'lat': lat, **route.place(d['s'])}
    out['line_m'] = round(metres_between([out['ani']['lon'], out['ani']['lat']], [out['oto']['lon'], out['oto']['lat']]))
    out['route_m'] = max(0, state['oto']['s'] - state['ani']['s'])
    return out


def check(route, state):
    """The books must agree with where the dogs are. Raises if they do not."""
    a, o = state['ani'], state['oto']
    if a['cheer'] - a['waiting'] + a['ride'] != a['s'] or o['cheer'] - o['waiting'] + o['ride'] != route.length - o['s']:
        raise RuntimeError('distances do not add up')
    done = [d for d in state['days'] if d.get('move')]
    if sum(d['move']['ani_cheer'] for d in done) != a['cheer'] or sum(d['move']['oto_cheer'] for d in done) != o['cheer']:
        raise RuntimeError('daily distances do not add up')
    if len({d['date'] for d in state['days']}) != len(state['days']):
        raise RuntimeError('a day is there twice')


def dice(state, what):
    n = len(state['days'])
    return random.Random(hashlib.md5(f"{state['start']}/{n}/{what}".encode()).hexdigest())
