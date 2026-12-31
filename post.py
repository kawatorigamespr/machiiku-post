"""Post the items that are due. Usage: post.py [run|check]"""
import datetime as dt, json, os, pathlib, subprocess, sys, time
import urllib.error, urllib.parse, urllib.request

ROOT = pathlib.Path(__file__).resolve().parent
API = 'https://graph.facebook.com/v27.0/'
RAW = 'https://raw.githubusercontent.com/kawatorigamespr/machiiku-post/main/'
JST = dt.timezone(dt.timedelta(hours=9))
WINDOW = dt.timedelta(hours=3)  # skip anything later than this
LOOKAHEAD = dt.timedelta(minutes=170)  # long, since GitHub may start only one run in two and a half hours
NAP = 300  # while waiting, read the schedule again this often (seconds)
GAP = dt.timedelta(minutes=3)  # never publish faster than this
CHANNEL = os.environ.get('CHANNEL', '')  # '' the game's accounts, 'b' the comedy accounts, whose files are in b/, 'g' the theatre accounts, in g/
OWN = ('plan.json', 'state.json', 'config.json')


def load(name):
    return json.loads((ROOT / (CHANNEL if name in OWN else '') / name).read_text(encoding='utf-8'))


USER = load('config.json')['user'] if CHANNEL else 'machi_iku.game'
MARK = {'': '', 'b': '【もしドパガキだったらチャンネル】', 'g': '【なんでもアリ劇場】'}[CHANNEL]


def api(path, post=None):
    data = urllib.parse.urlencode(post).encode() if post is not None else None
    req = urllib.request.Request(API + path, data=data, headers={
        'Authorization': 'Bearer ' + os.environ['INSTAGRAM_TOKEN'].strip()})
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            return json.load(r)
    except urllib.error.HTTPError as e:
        raise RuntimeError(f'HTTP {e.code}: {e.read().decode()}') from None


def account():
    for a in api('me/assigned_instagram_accounts?fields=id,username')['data']:
        if a['username'] == USER:
            return a['id']
    raise RuntimeError('account not found')


def address(f):
    """Files are named by their path in this repository or by a whole address."""
    return f if '://' in f else RAW + f


def wait(cid):
    for _ in range(30):
        s = api(cid + '?fields=status_code,status')
        if s['status_code'] == 'FINISHED':
            return cid
        if s['status_code'] != 'IN_PROGRESS':
            raise RuntimeError(f'container: {s}')
        time.sleep(10)
    raise RuntimeError('container timed out')


def container(ig, item):
    urls = [address(f) for f in item['files']]

    def make(**p):
        place = item.get('location')
        if place and 'caption' in p:
            try:
                return wait(api(ig + '/media', {**p, 'location_id': place})['id'])
            except RuntimeError as e:  # a post without its place is better than no post
                if pause_minutes(e):
                    raise
                print(item['id'], 'place not accepted:', e)
        return wait(api(ig + '/media', p)['id'])

    if item['type'] == 'story':
        return make(media_type='STORIES', image_url=urls[0])
    if item['type'] == 'reel':
        return make(media_type='REELS', video_url=urls[0], caption=item['caption'])
    if len(urls) == 1:
        return make(image_url=urls[0], caption=item['caption'])
    kids = [make(image_url=u, is_carousel_item='true') for u in urls]
    return make(media_type='CAROUSEL', children=','.join(kids), caption=item['caption'])


def push(files, msg):
    for c in (['add', *files], ['commit', '-m', msg]):
        subprocess.run(['git', *c], cwd=ROOT, check=True)
    for n in range(5):  # another program may push at the same moment
        try:
            for c in (['pull', '--rebase'], ['push']):
                subprocess.run(['git', *c], cwd=ROOT, check=True)
            return
        except subprocess.CalledProcessError:
            subprocess.run(['git', 'rebase', '--abort'], cwd=ROOT, stderr=subprocess.DEVNULL)
            if n == 4:
                raise
            time.sleep(3 * (n + 1))


def save(state, msg):
    """Record the state on GitHub. Raises if it cannot be recorded."""
    p = ROOT / CHANNEL / 'state.json'
    p.write_text(json.dumps(state, indent=1), encoding='utf-8')
    push([str(p)], msg)


def due(plan, state, start, now):
    if not start:
        return []
    out = []
    for i in plan:
        at = dt.datetime.fromisoformat(f"{start}T{i['time']}:00+09:00") + dt.timedelta(days=i['day'] - 1)
        if i['id'] not in state and at <= now < at + WINDOW:
            out.append(i)
    return out


def refresh():
    for n in range(4):  # a short trouble of the network must not end a run that is waiting
        r = subprocess.run(['git', 'pull', '--rebase'], cwd=ROOT, stdout=subprocess.DEVNULL)
        if r.returncode == 0:
            return
        time.sleep(20 * (n + 1))
    r.check_returncode()


def github(path, post=None):
    req = urllib.request.Request(
        'https://api.github.com/repos/' + os.environ['GITHUB_REPOSITORY'] + path,
        data=json.dumps(post).encode() if post is not None else None,
        headers={'Authorization': 'Bearer ' + os.environ['GH_TOKEN'], 'Accept': 'application/vnd.github+json'})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)


def notify(text):
    """Tell the owner by a GitHub notification mail: one issue a day, one comment per message.

    A problem here must never stop the posting.
    """
    if not os.environ.get('GH_TOKEN'):
        return
    now = dt.datetime.now(JST)
    title = f'{now.month}月{now.day}日の投稿のお知らせ'
    body = f"{text}\n\n（{now.hour}:{now.minute:02d} 自動のお知らせ）\n\n@{os.environ.get('GITHUB_REPOSITORY_OWNER', '')}"
    try:
        same = [x for x in github('/issues?state=open&per_page=20')
                if x['title'] == title and x['user']['login'] == 'github-actions[bot]']
        if same:
            github(f"/issues/{same[0]['number']}/comments", {'body': body})
        else:
            github('/issues', {'title': title, 'body': body})
    except Exception as e:
        print('notice not sent:', e, flush=True)


def label(item, start):
    """12月27日、朝の分（9時台）のリール"""
    day = dt.date.fromisoformat(start) + dt.timedelta(days=item['day'] - 1)
    hour = int(item['time'][:2])
    part = '朝' if hour < 12 else '昼' if hour < 16 else '夕方' if hour < 19 else '夜'
    kind = {'reel': 'リール', 'post': '投稿', 'story': 'ストーリー'}[item['type']]
    return MARK + f'{day.month}月{day.day}日、{part}の分（{hour}時台）の{kind}'


def pause_minutes(error):
    """Minutes to stay away from Instagram after an error, 0 if only this item failed."""
    e = str(error)
    if 'access blocked' in e or '5258005' in e:
        return 360
    if any(c in e for c in ('2207051', '"code":4,', '"code":17,', '"code":32,', '"code":368,', '"code":190,', 'HTTP 429')):
        return 60
    return 0


def published(ig, item, since):
    """The id of a post or reel that went live although Instagram answered with an error, else None.

    Makes a single request. Any doubt counts as not published.
    """
    if item['type'] == 'story':
        return None
    time.sleep(30)  # give it time to appear
    key = ''.join(item['caption'].split())[:60]
    try:
        for m in api(ig + '/media?fields=id,caption,timestamp&limit=5')['data']:
            at = dt.datetime.strptime(m['timestamp'], '%Y-%m-%dT%H:%M:%S%z')
            if at >= since and ''.join(m.get('caption', '').split())[:60] == key:
                return m['id']
        print(item['id'], 'is not on the profile')
    except (RuntimeError, OSError, KeyError, ValueError) as e:
        print(item['id'], 'could not be checked:', e)
    return None


def votes(i):
    """The two comments to vote with, under the brothers' film only. A failure here must not touch the posting."""
    if CHANNEL or not i['id'].startswith('typea-'):
        return
    try:
        import typea_vote
        print('votes:', typea_vote.run(), flush=True)
    except Exception as e:
        print('votes failed:', e, flush=True)  # typea-vote.yml tries again


def run():
    end = dt.datetime.now(JST) + LOOKAHEAD  # items up to here are waited for
    ig, last, failed = None, None, False
    while True:
        refresh()  # the schedule may have been changed while waiting
        state, config = load('state.json'), load('config.json')
        now = dt.datetime.now(JST)
        if state.get('_pause', '') > now.isoformat():
            print('paused until', state['_pause'])
            break
        plan = [i for i in load('plan.json') if (i['type'] != 'story' or i['day'] >= config['stories_from_day'] or i.get('test')) and 'instagram' in i.get('for', ['instagram'])]
        retry = state.get('_retry', {})
        items = [i for i in due(plan, state, config['start_date'], now) if retry.get(i['id'], '') <= now.isoformat()]
        if not items:
            t = now
            while t < end and not due(plan, state, config['start_date'], t):
                t += dt.timedelta(minutes=1)
            coming = [x for x in due(plan, state, config['start_date'], t) if x['id'] not in retry]
            if t >= end or not coming:
                break
            t = t.replace(second=0, microsecond=0)
            print('waiting for', [x['id'] for x in coming], t, flush=True)
            time.sleep(max(1, min(NAP, (t - now).total_seconds() + 1)))
            continue
        if last and now - last < GAP:
            time.sleep((GAP - (now - last)).total_seconds())
            continue
        i, started = items[0], False
        name = label(i, config['start_date'])
        done = name + ('を公開しました。' if i['type'] == 'post' else 'を投稿しました。')
        try:
            ig = ig or account()
            cid = container(ig, i)
            # Recorded before publishing, so an unclear result is never posted twice.
            state[i['id']] = 'started'
            save(state, f"start {i['id']}")
            started = True
            since = dt.datetime.now(JST) - dt.timedelta(minutes=1)
            state[i['id']] = api(ig + '/media_publish', {'creation_id': cid})['id']
            save(state, f"posted {i['id']}")
            print('posted', i['id'], flush=True)
            notify(done)
            votes(i)
        except (RuntimeError, OSError) as e:
            print(i['id'], 'failed:', e, flush=True)
            live = published(ig, i, since) if started and pause_minutes(e) == 60 else None
            if live:  # no need to wait: it was published in spite of the error
                print(i['id'], 'is live in spite of the error', flush=True)
                state[i['id']] = live
                save(state, f"posted {i['id']}")
                last = dt.datetime.now(JST)
                notify(done)
                votes(i)
                continue
            failed = True
            later = dt.datetime.now(JST) + dt.timedelta(minutes=pause_minutes(e) or 60)
            if pause_minutes(e):
                state['_pause'] = later.isoformat()
            elif not started:
                state.setdefault('_retry', {})[i['id']] = later.isoformat()
            if pause_minutes(e) or not started:
                save(state, 'wait after an error')
            if started:
                notify(name + 'は、エラーが出て、公開できたか確認できませんでした。プロフィールに出ているか見てください。')
            else:
                notify(name + f'は、エラーでまだ投稿できていません。{later.hour}:{later.minute:02d}以降に、間に合えば自動でもう一度試します。')
        last = dt.datetime.now(JST)
    if failed:
        sys.exit(1)


if __name__ == '__main__':
    if sys.argv[1:] == ['check']:
        account()
        print('connection ok; nothing was posted')
    elif sys.argv[1:] == ['mailtest']:
        notify('これは確認用のメールです。これからは「12月27日、朝の分（9時台）のリールを投稿しました。」のように届きます。')
    else:
        run()
