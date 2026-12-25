"""Post the items that are due. Usage: post.py [run|check]"""
import datetime as dt, json, os, pathlib, subprocess, sys, time
import urllib.error, urllib.parse, urllib.request

ROOT = pathlib.Path(__file__).resolve().parent
API = 'https://graph.facebook.com/v27.0/'
RAW = 'https://raw.githubusercontent.com/kawatorigamespr/machiiku-post/main/'
USER = 'machi_iku.game'
JST = dt.timezone(dt.timedelta(hours=9))
WINDOW = dt.timedelta(hours=3)  # skip anything later than this


def load(name):
    return json.loads((ROOT / name).read_text(encoding='utf-8'))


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


def wait(cid):
    for _ in range(60):
        s = api(cid + '?fields=status_code,status')
        if s['status_code'] == 'FINISHED':
            return cid
        if s['status_code'] != 'IN_PROGRESS':
            raise RuntimeError(f'container: {s}')
        time.sleep(5)
    raise RuntimeError('container timed out')


def container(ig, item):
    urls = [RAW + f for f in item['files']]

    def make(**p):
        place = item.get('location')
        if place and 'caption' in p:
            try:
                return wait(api(ig + '/media', {**p, 'location_id': place})['id'])
            except RuntimeError as e:  # a post without its place is better than no post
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


def save(state, msg):
    """Record the state on GitHub. Raises if it cannot be recorded."""
    (ROOT / 'state.json').write_text(json.dumps(state, indent=1), encoding='utf-8')
    for c in (['add', 'state.json'], ['commit', '-m', msg],
              ['pull', '--rebase'], ['push']):
        subprocess.run(['git', *c], cwd=ROOT, check=True)


def due(plan, state, start, now):
    if not start:
        return []
    out = []
    for i in plan:
        at = dt.datetime.fromisoformat(f"{start}T{i['time']}:00+09:00") + dt.timedelta(days=i['day'] - 1)
        if i['id'] not in state and at <= now < at + WINDOW:
            out.append(i)
    return out


def run():
    state = load('state.json')
    config = load('config.json')
    plan = [i for i in load('plan.json') if i['type'] != 'story' or i['day'] >= config['stories_from_day'] or i.get('test')]
    items = due(plan, state, config['start_date'], dt.datetime.now(JST))
    print('due:', [i['id'] for i in items])
    ig = account() if items else None
    failed = False
    for i in items:
        try:
            cid = container(ig, i)
        except Exception as e:  # nothing published yet: the next run retries
            print(i['id'], 'not ready:', e)
            failed = True
            continue
        # Recorded before publishing, so an unclear result is never posted twice.
        state[i['id']] = 'started'
        save(state, f"start {i['id']}")
        state[i['id']] = api(ig + '/media_publish', {'creation_id': cid})['id']
        save(state, f"posted {i['id']}")
        print('posted', i['id'])
    if failed:
        sys.exit(1)


if __name__ == '__main__':
    if sys.argv[1:] == ['check']:
        account()
        print('connection ok; nothing was posted')
    else:
        run()
