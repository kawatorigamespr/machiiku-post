"""Schedule reels on TikTok through Buffer's free plan. Usage: tiktok.py [check|run]

Buffer holds at most 10 scheduled posts, so every run tops them up from tiktok_plan.json
and tells the owner by mail what has been published. Nothing is stored in the main branch:
what was already scheduled is read from Buffer, and which mails were sent is kept in the
tiktok-state branch.
"""
import base64, datetime as dt, json, os, pathlib, sys, time
import urllib.error, urllib.request
import post

ROOT = pathlib.Path(__file__).resolve().parent
JST, RAW = post.JST, post.RAW
QUEUE = 10  # Buffer's free plan
LIVE = 1  # places kept free for the films that are made on their own day ("live")
CHANNEL = post.CHANNEL
TOLD = f"told{'-' + CHANNEL if CHANNEL else ''}.json"
LEAD = dt.timedelta(minutes=5)  # an item closer than this is too late to schedule


def call(url, data, headers):
    req = urllib.request.Request(url, data=data, headers={
        'Authorization': 'Bearer ' + os.environ['BUFFER_API_KEY'].strip(),
        'User-Agent': 'post-scheduler/1.0', **headers})
    try:
        with urllib.request.urlopen(req, timeout=180) as r:
            return json.load(r)
    except urllib.error.HTTPError as e:
        raise RuntimeError(f'HTTP {e.code}: {e.read().decode(errors="replace")[:600]}') from None


def gql(query, **variables):
    r = call('https://api.buffer.com', json.dumps({'query': query, 'variables': variables}).encode(),
             {'Content-Type': 'application/json'})
    if r.get('errors'):
        raise RuntimeError('graphql: ' + json.dumps(r['errors'], ensure_ascii=False)[:600])
    return r['data']


def note(text, kind='notice'):
    """Shown on the run's page, which can be read without the log."""
    print(f'::{kind}::' + str(text).replace('%', '%25').replace('\r', ' ').replace('\n', ' '), flush=True)


def other(kind):
    """The plan of the comedy accounts for TikTok or YouTube, made from the one plan they share."""
    config, out = post.load('config.json'), []
    if not config['start_date'] or not config[kind]:
        return []
    for i in post.load('plan.json'):
        if kind not in i.get('for', [kind]):  # a film for some of the places only
            continue
        day = dt.date.fromisoformat(config['start_date']) + dt.timedelta(days=i['day'] - 1)
        out.append({'at': i.get(kind + '_at') or f"{day} {i['time']}", 'file': i['files'][0], 'caption': i[kind], 'title': i['title'], 'swap': i.get('swap'), 'tags': i.get('tags', []), 'reword': i.get('reword')})
    return out


def pick(found, name):
    """The right one of several TikTok accounts. A film must never go to the wrong one."""
    same = [f for f in found if f[1]['name'].lstrip('@').lower() == name.lstrip('@').lower()]
    if len(same) == 1:
        return same[0]
    if not CHANNEL and len(found) == 1:
        return found[0]
    raise RuntimeError(f"the TikTok account {name} is not in Buffer, only {[f[1]['name'] for f in found]}")


def channel():
    seen, found = [], []
    for o in gql('{ account { organizations { id } } }')['account']['organizations']:
        for c in gql('query($i: ChannelsInput!) { channels(input: $i) { id name service type isDisconnected isLocked isQueuePaused } }',
                     i={'organizationId': o['id']})['channels']:
            seen.append(c['service'])
            if c['service'] == 'tiktok':
                found.append((o['id'], c))
    if not found:
        raise RuntimeError(f'no TikTok channel in Buffer, only {seen}')
    return pick(found, post.load('config.json')['tiktok'] if CHANNEL else 'machi_iku')


def posts(org, ch):
    """The latest posts Buffer knows, by the minute they are due. (Its startDate filter returns nothing.)"""
    q = gql('query($i: PostsInput!) { posts(first: 50, input: $i) { edges { node { id status text dueAt sentAt externalLink error { message rawError } } } } }',
            i={'organizationId': org, 'filter': {'channelIds': [ch['id']]},
               'sort': [{'field': 'dueAt', 'direction': 'desc'}]})
    return {minute(e['node']['dueAt']): e['node'] for e in q['posts']['edges'] or [] if e['node']['dueAt']}


def iso(t):
    return t.astimezone(dt.timezone.utc).strftime('%Y-%m-%dT%H:%M:%S.000Z')


def minute(s):
    return dt.datetime.fromisoformat(s.replace('Z', '+00:00')).astimezone(JST).strftime('%Y-%m-%d %H:%M')


def download(file):
    """The video from GitHub: its public address first, its API when that is busy."""
    api = urllib.request.Request(f"https://api.github.com/repos/{os.environ.get('GITHUB_REPOSITORY')}/contents/{file}",
                                 headers={'Authorization': f"Bearer {os.environ.get('GH_TOKEN')}", 'Accept': 'application/vnd.github.raw+json'})
    own = post.address(file)
    for n, source in enumerate((own,) * 4 if own == file else (own, api, own, api)):
        try:
            with urllib.request.urlopen(source, timeout=120) as r:
                data = r.read()
            if data[4:8] == b'ftyp':
                return data
            print(file, 'is not a video', len(data))
        except OSError as e:
            print(file, 'download:', e, flush=True)
        time.sleep(10 * (n + 1))
    raise RuntimeError(f'{file} could not be downloaded')


def upload(org, file):
    data = download(file)
    b = lambda s: base64.b64encode(s.encode()).decode()
    a = call('https://uploads.buffer.com/uploads', data, {
        'Tus-Resumable': '1.0.0', 'Content-Type': 'application/offset+octet-stream', 'Upload-Length': str(len(data)),
        'Upload-Metadata': f'filename {b(os.path.basename(file))},organizationId {b(org)}'})
    if a.get('status') != 'ready':
        raise RuntimeError(f"upload: {a.get('status')}")
    return a['id']


def schedule(org, ch, item):
    r = gql('mutation($i: CreatePostInput!) { createPost(input: $i) { __typename ... on PostActionSuccess { post { id status dueAt } } ... on MutationError { message } } }',
            i={'channelId': ch['id'], 'text': item['caption'], 'schedulingType': 'automatic', 'mode': 'customScheduled',
               'dueAt': iso(when(item)), 'assets': [{'video': {'id': upload(org, item['file'])}}],
               'metadata': {'tiktok': {'isBrandOrganic': CHANNEL != 'g'}}})['createPost']  # labelled as promotional
    if 'post' not in r:
        raise RuntimeError(f"{r['__typename']}: {r.get('message')}")
    return r['post']


def drop(p):
    """Take one post out of Buffer, so that its new version can be scheduled at the same time."""
    r = gql('mutation($i: DeletePostInput!) { deletePost(input: $i) { __typename ... on DeletePostSuccess { id } ... on MutationError { message } } }',
            i={'id': p['id']})['deletePost']
    if r.get('id') != p['id']:
        raise RuntimeError(f"{r['__typename']}: {r.get('message')}")


def changed(p, item):
    """Buffer holds another film for this time: the first line, the film's title, is different."""
    first = lambda s: ''.join((s or '').strip().split('\n')[0].split())
    return bool(first(p['text'])) and first(p['text']) != first(item['caption'])


def when(item):
    return dt.datetime.strptime(item['at'], '%Y-%m-%d %H:%M').replace(tzinfo=JST)


def branch(data=None):
    """Read (or write) the list of times already told by mail."""
    url = f"https://api.github.com/repos/{os.environ['GITHUB_REPOSITORY']}/contents/{TOLD}"
    head = {'Authorization': 'Bearer ' + os.environ['GH_TOKEN'], 'Accept': 'application/vnd.github+json'}
    try:
        with urllib.request.urlopen(urllib.request.Request(url + '?ref=tiktok-state', headers=head), timeout=30) as r:
            old = json.load(r)
    except urllib.error.HTTPError as e:
        if e.code != 404 or not CHANNEL:
            raise
        old = {'content': base64.b64encode(b'[]').decode()}  # the first time
    if data is None:
        return json.loads(base64.b64decode(old['content']))
    body = {'message': 'told by mail', 'branch': 'tiktok-state', **({'sha': old['sha']} if 'sha' in old else {}),
            'content': base64.b64encode(json.dumps(data, indent=1).encode()).decode()}
    urllib.request.urlopen(urllib.request.Request(url, json.dumps(body).encode(), head, method='PUT'), timeout=30).close()


def label(item):
    t = when(item)
    part = '朝' if t.hour < 12 else '昼' if t.hour < 16 else '夕方' if t.hour < 19 else '夜'
    return f'【TikTok】{post.MARK}{t.month}月{t.day}日、{part}の分（{t.hour}時台）のリール'


def tell(plan, known, now):
    """One mail for each item that was published or failed since the last run."""
    told = branch()
    news = []
    for i in plan:
        p = known.get(i['at'])
        if i['at'] in told or not now - dt.timedelta(days=2) < when(i) <= now:
            continue
        if p and p['status'] == 'sent':
            news.append((i['at'], label(i) + 'を投稿しました。'))
        elif p and p['status'] == 'error':
            why = (p.get('error') or {}).get('message') or ''
            news.append((i['at'], label(i) + f'は、エラーで投稿できませんでした。\n\n理由: {why}'))
        elif now - when(i) > dt.timedelta(hours=2):
            news.append((i['at'], label(i) + 'は、投稿できたか確認できませんでした。TikTokを見てください。'))
    if news:
        branch(sorted([*told, *(a for a, _ in news)])[-40:])  # saved first, so no mail is sent twice
        for _, text in news:
            post.notify(text)
            note(text)


def run():
    plan = other('tiktok') if CHANNEL else json.loads((ROOT / 'tiktok_plan.json').read_text(encoding='utf-8'))
    if not plan:
        note('nothing is planned yet')
        return
    now = dt.datetime.now(JST)
    org, ch = channel()
    known = posts(org, ch)
    if not known and branch():
        raise RuntimeError('Buffer returned no posts; stopping, so that nothing is scheduled twice')
    tell(plan, known, now)
    if ch['isDisconnected'] or ch['isLocked'] or ch['isQueuePaused']:
        post.notify(f'【TikTok】{post.MARK}BufferとTikTokの接続が切れているか、止まっています。Bufferの画面を見てください。')
        raise RuntimeError('the channel cannot post')
    for i in plan:  # "swap": words that only the new version's caption has
        p = known.get(i['at'])
        if i.get('swap') and p and p['status'] == 'scheduled' and i['swap'] not in (p['text'] or '') and when(i) > now + 12 * LEAD:
            drop(p)
            del known[i['at']]
            note(f"took out the old {i['at']} {i['file']}")
    if CHANNEL:  # a film that left the plan leaves Buffer too
        times = {i['at'] for i in plan}
        for at, p in list(known.items()):
            if p['status'] == 'scheduled' and at not in times and when({'at': at}) > now + 12 * LEAD:
                drop(p)
                del known[at]
                note(f'took out {at}, it left the plan')
        for i in plan:  # another film took this time
            p = known.get(i['at'])
            if p and p['status'] == 'scheduled' and changed(p, i) and when(i) > now + 2 * LEAD:
                drop(p)
                del known[i['at']]
                note(f"took out {i['at']}, another film has its time")
    free = QUEUE - sum(p['status'] in ('scheduled', 'sending') for p in known.values())
    if CHANNEL:  # nearest films first: the furthest ones give up their places and come back later
        ahead = sorted((i for i in plan if when(i) > now + LEAD), key=when)[:QUEUE]
        absent = [i for i in ahead if i['at'] not in known]
        last = max(map(when, absent), default=now)
        for at in sorted((at for at, p in known.items() if p['status'] == 'scheduled'), reverse=True):
            if free >= len(absent) or when({'at': at}) <= last:
                break
            drop(known.pop(at))
            free += 1
            note(f'took out {at} for a while, nearer films need its place')
    failed = 0
    for i in sorted(plan, key=when):
        if free <= 0 or failed >= 2:
            break
        if free <= LIVE and not i.get('live') and not CHANNEL:
            continue
        if when(i) > now + LEAD and i['at'] not in known:
            try:
                p = schedule(org, ch, i)
            except (RuntimeError, OSError) as e:  # the next run tries it again, days ahead of its time
                note(f"{i['at']} {i['file']}: {e}", 'warning')
                failed += 1
                continue
            note(f"scheduled {i['at']} {i['file']} {p['status']}")
            free -= 1
            time.sleep(2)
    if failed:
        raise RuntimeError(f'{failed} could not be scheduled; the next run tries again')


def check():
    org, c = channel()
    note({k: v for k, v in c.items() if k != 'id'})
    for at, p in sorted(posts(org, c).items())[-14:]:
        note(at + ' ' + json.dumps({k: v for k, v in p.items() if k != 'id'}, ensure_ascii=False))


if __name__ == '__main__':
    try:
        {'check': check, 'run': run}[sys.argv[1]]()
    except Exception as e:
        note(f'{type(e).__name__}: {e}', 'error')
        sys.exit(1)
