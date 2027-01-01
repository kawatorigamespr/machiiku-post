"""Collect the comments of the theatre films, by their deadline. Usage: g_votes.py ("number deadline" in g/votes-now.txt,
where the number is 2 for the police series, saiban-1 or saiban-2-y for the trials)

Names and words of viewers must not stand in this public place, so the result is written
encrypted: only the owner's computer can open it. The run's page shows counts only.
"""
import base64, datetime as dt, json, os, pathlib, subprocess, sys, urllib.error
import post, tiktok, youtube
from tiktok import JST, note

ROOT = pathlib.Path(__file__).resolve().parent
number, day, clock = (ROOT / 'g/votes-now.txt').read_text().split()[:3]  # 1 2027-01-02 05:00
END = dt.datetime.fromisoformat(f'{day}T{clock}:00+09:00')
ITEM = [i for i in post.load('plan.json') if i['id'].split('-')[:2] == (number if '-' in number else 'keisatsu-' + number).split('-')[:2]]


def row(who, text, at, likes, **more):
    at = dt.datetime.fromisoformat(at.replace('Z', '+00:00').replace('+0000', '+00:00')).astimezone(JST)
    return {'who': who, 'text': text, 'at': at.isoformat(), 'likes': likes, 'late': at >= END, **more}


def instagram():
    item = next(i for i in ITEM if 'instagram' in i.get('for', ['instagram']))
    media, out = post.load('state.json').get(item['id'], ''), []
    if not media.isdigit():
        raise RuntimeError('not posted yet')
    path = media + '/comments?fields=id,text,username,timestamp,like_count&limit=50'
    while path and len(out) < 2000:
        r = post.api(path)
        out += [row(c.get('username', ''), c.get('text', ''), c['timestamp'], c.get('like_count', 0)) for c in r['data'] if c.get('username') != post.USER]
        after = r.get('paging', {}).get('cursors', {}).get('after') if r['data'] and r.get('paging', {}).get('next') else None
        path = media + f'/comments?fields=id,text,username,timestamp,like_count&limit=50&after={after}' if after else None
    return out


def tube():
    item = next(i for i in ITEM if 'youtube' in i.get('for', ['youtube']))
    at = item.get('youtube_at') or f"{dt.date.fromisoformat(post.load('config.json')['start_date']) + dt.timedelta(days=item['day'] - 1)} {item['time']}"
    video, me, out, page = youtube.branch()['ids'][at], youtube.channel()['id'], [], ''
    while page is not None and len(out) < 2000:
        r = youtube.get('commentThreads', part='snippet', videoId=video, maxResults=100, order='time', textFormat='plainText', **({'pageToken': page} if page else {}))
        for t in r.get('items', []):
            c = t['snippet']['topLevelComment']['snippet']
            if c.get('authorChannelId', {}).get('value') != me:
                out.append(row(c['authorDisplayName'], c['textDisplay'], c['publishedAt'], c.get('likeCount', 0), edited=c.get('updatedAt') != c['publishedAt']))
        page = r.get('nextPageToken')
    return out


def keep(data):
    """Encrypt for the owner and put it in the votes branch."""
    secret = subprocess.run(['openssl', 'cms', '-encrypt', '-binary', '-aes256', '-outform', 'DER', str(ROOT / 'g/owner.pem')],
                            input=json.dumps(data, ensure_ascii=False).encode(), capture_output=True, check=True).stdout
    api = f"https://api.github.com/repos/{os.environ['GITHUB_REPOSITORY']}"
    head = {'Authorization': 'Bearer ' + os.environ['GH_TOKEN'], 'Accept': 'application/vnd.github+json'}
    url = f'{api}/contents/votes-{number}.bin'
    try:
        old = {'sha': youtube.send(url + '?ref=g-votes', headers=head)[1]['sha']}
    except RuntimeError as e:
        if 'HTTP 404' not in str(e):
            raise
        old = {}
    youtube.send(url, json.dumps({'message': 'votes', 'branch': 'g-votes', 'content': base64.b64encode(secret).decode(), **old}).encode(), head, 'PUT')


if __name__ == '__main__':
    data, bad = {'number': number, 'end': END.isoformat(), 'read': dt.datetime.now(JST).isoformat()}, 0
    for name, f in (('instagram', instagram), ('youtube', tube)):
        try:
            data[name] = f()
            note(f"{name}: {len(data[name])} comments, {sum(c['late'] for c in data[name])} after the deadline")
        except Exception as e:  # one place must not stop the other; never print words of viewers
            bad, data[name] = 1, None
            text = f'{type(e).__name__}: {e}'[:300]
            for k in ('INSTAGRAM_TOKEN', 'YOUTUBE_KEY'):
                text = text.replace(os.environ.get(k, '').strip() or '\0', '[key]')
            note(f'{name}: {text}', 'warning')
    keep(data)
    note('saved')
    sys.exit(bad)
