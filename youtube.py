"""Upload the reels as YouTube Shorts with the YouTube Data API. Usage: youtube.py [check|run]

Every run uploads the videos due in the next two days as private videos with a publish time,
and YouTube makes each one public at its own time. The ids of the uploaded videos are kept in
the youtube-state branch; the channel itself is read too, so nothing is uploaded twice.
"""
import base64, datetime as dt, json, os, pathlib, sys, time
import urllib.error, urllib.parse, urllib.request
import post
from tiktok import CHANNEL, JST, download, iso, note, other, when

ROOT = pathlib.Path(__file__).resolve().parent
API = 'https://www.googleapis.com/youtube/v3/'
UPLOAD = 'https://www.googleapis.com/upload/youtube/v3/videos?uploadType=resumable&part=snippet,status'
AHEAD = dt.timedelta(days=2)
LEAD = dt.timedelta(minutes=4 if CHANNEL else 15)  # an item closer than this is too late to upload
MOST = 12 if CHANNEL else 6  # uploads in one run
NEAR = dt.timedelta(hours=1)
TOKEN = []
BOOK = f"youtube{'-' + CHANNEL if CHANNEL else ''}.json"
GAME = '僕らの町育成ゲーム'  # the channel of the game


class Refused(RuntimeError):
    """Google no longer accepts the key."""


def send(url, data=None, headers=None, method=None, timeout=60):
    """The answer's headers and body."""
    req = urllib.request.Request(url, data=data, headers=headers or {}, method=method)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            body = r.read()
            return r.headers, json.loads(body) if body else {}
    except urllib.error.HTTPError as e:
        text = e.read().decode(errors='replace')
        raise (Refused if 'invalid_grant' in text else RuntimeError)(f'HTTP {e.code}: {text[:600]}') from None


def auth():
    if not TOKEN:
        key = json.loads(os.environ['YOUTUBE_KEY'])
        form = urllib.parse.urlencode({**key, 'grant_type': 'refresh_token'}).encode()
        TOKEN.append(send('https://oauth2.googleapis.com/token', form)[1]['access_token'])
    return {'Authorization': 'Bearer ' + TOKEN[0]}


def get(what, **q):
    return send(API + what + '?' + urllib.parse.urlencode(q), headers=auth())[1]


def channel():
    items = get('channels', part='snippet,contentDetails,status', mine='true').get('items')
    if not items:
        raise RuntimeError('this Google account has no YouTube channel')
    if CHANNEL and GAME in items[0]['snippet']['title']:
        raise RuntimeError('this key belongs to the channel of the game')  # never mix the two
    return items[0]


def videos(ch, state):
    """The channel's latest uploads and the recorded ones, by id."""
    ids = list(state.values())[-40:]
    try:
        r = get('playlistItems', part='contentDetails', maxResults=50,
                playlistId=ch['contentDetails']['relatedPlaylists']['uploads'])
        ids += [i['contentDetails']['videoId'] for i in r.get('items', [])]
    except RuntimeError as e:  # a channel without any video has no list yet
        if 'playlistNotFound' not in str(e):
            raise
    ids, out = list(dict.fromkeys(ids)), {}
    for n in range(0, len(ids), 50):
        for v in get('videos', part='snippet,status', id=','.join(ids[n:n + 50])).get('items', []):
            out[v['id']] = v
    return out


def adopt(plan, state, vids):
    """Record uploads that reached YouTube although the run could not write them down."""
    new, used = {}, set(state.values())
    for v in vids.values():
        at = v['status'].get('publishAt') or v['snippet']['publishedAt']
        at = dt.datetime.fromisoformat(at.replace('Z', '+00:00'))
        for i in plan:
            if v['id'] not in used and i['at'] not in state and i['title'] == v['snippet']['title'] and abs(when(i) - at) < NEAR:
                new[i['at']] = v['id']
                used.add(v['id'])
    return new


def upload(item):
    data = download(item['file'])
    meta = {'snippet': {'title': item['title'], 'description': item['caption'], 'categoryId': '23' if CHANNEL == 'g' else '20',
                        'defaultLanguage': 'ja', 'defaultAudioLanguage': 'ja', **({'tags': item['tags']} if item.get('tags') else {})},
            'status': {'privacyStatus': 'private', 'publishAt': iso(when(item)), 'selfDeclaredMadeForKids': False}}
    head, _ = send(UPLOAD, json.dumps(meta).encode(), {**auth(), 'Content-Type': 'application/json; charset=UTF-8',
                   'X-Upload-Content-Type': 'video/mp4', 'X-Upload-Content-Length': str(len(data))})
    return send(head['Location'], data, {**auth(), 'Content-Type': 'video/mp4'}, 'PUT', 300)[1]['id']


def branch(data=None):
    """Read (or write) {'ids': {time: video id}, 'told': [times told by mail]}."""
    url = f"https://api.github.com/repos/{os.environ['GITHUB_REPOSITORY']}/contents/{BOOK}"
    head = {'Authorization': 'Bearer ' + os.environ['GH_TOKEN'], 'Accept': 'application/vnd.github+json'}
    try:
        old = send(url + '?ref=youtube-state', headers=head)[1]
    except RuntimeError as e:
        if 'HTTP 404' not in str(e) or not CHANNEL:
            raise
        old = {'content': base64.b64encode(b'{"ids": {}, "told": []}').decode()}  # the first time
    if data is None:
        return json.loads(base64.b64decode(old['content']))
    body = {'message': 'uploads', 'branch': 'youtube-state', **({'sha': old['sha']} if 'sha' in old else {}),
            'content': base64.b64encode(json.dumps(data, indent=1).encode()).decode()}
    send(url, json.dumps(body).encode(), head, 'PUT')


def label(item):
    t = when(item)
    part = '朝' if t.hour < 12 else '昼' if t.hour < 16 else '夕方' if t.hour < 19 else '夜'
    return f'【YouTube】{post.MARK}{t.month}月{t.day}日、{part}の分（{t.hour}時台）のショート'


def tell(plan, book, vids, now):
    """One mail for each item that was published or failed since the last run."""
    news = []
    first = min(book['ids'], default='9')  # items before the first upload were never meant for YouTube
    for i in plan:
        if i['at'] < first or i['at'] in book['told'] or not now - dt.timedelta(days=2) < when(i) <= now:
            continue
        v = vids.get(book['ids'].get(i['at']))
        s = v['status'] if v else {}
        if s.get('uploadStatus') in ('rejected', 'failed'):
            why = s.get('rejectionReason') or s.get('failureReason') or ''
            news.append((i['at'], label(i) + f'は、YouTubeに受け付けられませんでした。\n\n理由: {why}'))
        elif s.get('privacyStatus') == 'public':
            news.append((i['at'], label(i) + f"を公開しました。\n\nhttps://www.youtube.com/shorts/{v['id']}"))
        elif now - when(i) > dt.timedelta(hours=2):
            news.append((i['at'], label(i) + ('は、非公開のままです。YouTubeを見てください。' if v else 'は、投稿できませんでした。')))
    if news:
        book['told'] = sorted([*book['told'], *(a for a, _ in news)])[-40:]
        branch(book)  # saved first, so no mail is sent twice
        for _, text in news:
            post.notify(text)
            note(text)


def run():
    plan = sorted(other('youtube') if CHANNEL else json.loads((ROOT / 'youtube_plan.json').read_text(encoding='utf-8')), key=when)
    if not plan:
        note('nothing is planned yet')
        return
    now = dt.datetime.now(JST)
    book = branch()
    try:
        ch = channel()
    except Refused:
        post.notify(f'【YouTube】{post.MARK}YouTubeとの接続が切れました。もう一度つなぐ必要があります。')
        raise
    vids = videos(ch, book['ids'])
    found = adopt(plan, book['ids'], vids)
    if found:
        book['ids'].update(found)
        branch(book)
    tell(plan, book, vids, now)
    if CHANNEL == 'g':  # an upload whose time left the plan stays private: its publishing time is taken away (nothing is deleted)
        times = {i['at'] for i in plan}
        for at in [x for x in book['ids'] if x not in times and when({'at': x}) > now]:
            v = vids.get(book['ids'][at])
            if v and v['status'].get('publishAt'):
                send(API + 'videos?part=status', json.dumps({'id': v['id'], 'status': {'privacyStatus': 'private', 'selfDeclaredMadeForKids': False}}).encode(),
                     {**auth(), 'Content-Type': 'application/json; charset=UTF-8'}, 'PUT')
            note(f"{at} {book['ids'].pop(at)} will stay private, it left the plan")
            branch(book)
    if CHANNEL == 'g':  # new words for a film that is uploaded
        for i in plan:
            v = vids.get(book['ids'].get(i['at']))
            open_now = i.get('reword') and v and v['status'].get('privacyStatus') == 'public'  # asked for in the plan
            if v and (open_now or when(i) > now + LEAD and v['status'].get('publishAt')) and v['snippet'].get('description', '').strip() != i['caption'].strip():
                send(API + 'videos?part=snippet', json.dumps({'id': v['id'], 'snippet': {'title': i['title'], 'description': i['caption'],
                     'categoryId': '23', 'defaultLanguage': 'ja', 'defaultAudioLanguage': 'ja', **({'tags': i['tags']} if i.get('tags') else {})}}).encode(),
                     {**auth(), 'Content-Type': 'application/json; charset=UTF-8'}, 'PUT')
                note(f"{i['at']} {v['id']} has the new words")
    todo = [i for i in plan if now + LEAD < when(i) <= now + AHEAD and i['at'] not in book['ids']]
    for i in todo[:MOST]:
        try:
            vid = upload(i)
        except (RuntimeError, OSError) as e:  # the next run looks at the channel first, then tries again
            note(f"{i['at']} {i['file']}: {e}", 'warning')
            if 'uploadLimitExceeded' in str(e) and when(i) > now + dt.timedelta(hours=12):
                return  # today's limit of the channel; there is still time
            raise RuntimeError('an upload failed; the next run tries again') from None
        book['ids'][i['at']] = vid
        branch(book)
        note(f"uploaded {i['at']} {i['file']} {vid}")
        time.sleep(2)


def check():
    ch = channel()
    note({'channel': ch['snippet']['title'], **ch['status']})
    for v in videos(ch, branch()['ids']).values():
        note(v['id'] + ' ' + json.dumps(v['status'], ensure_ascii=False) + ' ' + v['snippet']['title'])


if __name__ == '__main__':
    if not os.environ.get('YOUTUBE_KEY'):
        note('YouTube is not connected yet')
        sys.exit()
    try:
        {'check': check, 'run': run}[sys.argv[1]]()
    except Exception as e:
        note(f'{type(e).__name__}: {e}', 'error')
        sys.exit(1)
