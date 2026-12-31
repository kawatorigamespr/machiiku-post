"""Looks what the Instagram key of the third account can see. Nothing is posted and nothing is written; no key or message is shown."""
import datetime as dt, os, sys, urllib.parse
import post
import tiktok
import youtube
from tiktok import JST, note

bad, seen = 0, []


def account():
    seen.extend(post.api('me/assigned_instagram_accounts?fields=id,username')['data'])
    return 'Instagram: ' + (', '.join(a['username'] for a in seen) or 'none')


def key():
    t = os.environ['INSTAGRAM_TOKEN'].strip()
    d = post.api('debug_token?input_token=' + urllib.parse.quote(t))['data']
    day = lambda n: dt.datetime.fromtimestamp(n, JST).strftime('%Y-%m-%d %H:%M') if n else 'never'
    return f"key: valid {d.get('is_valid')}, ends {day(d.get('expires_at'))}, data access ends {day(d.get('data_access_expires_at'))}, {', '.join(d.get('scopes', []))}"


def profile():
    return 'profile: ' + str({k: v for k, v in post.api(seen[0]['id'] + '?fields=name,media_count,followers_count').items() if k != 'id'})


def insights():
    return 'insights: ' + str([x['name'] for x in post.api(seen[0]['id'] + '/insights?metric=reach&period=day')['data']])


def tik():
    q = '{ account { organizations { id } } }'
    c = [x for o in tiktok.gql(q)['account']['organizations'] for x in tiktok.gql(
        'query($i: ChannelsInput!) { channels(input: $i) { name service type isDisconnected isLocked } }', i={'organizationId': o['id']})['channels']]
    return 'Buffer: ' + ', '.join(f"{x['service']} {x['name']} ({x['type']}{', disconnected' if x['isDisconnected'] or x['isLocked'] else ''})" for x in c)


def you():
    c = youtube.channel()
    return f"YouTube: {c['snippet']['title']} {c['snippet'].get('customUrl')}, {c['status']}"


def comments():
    c = youtube.channel()
    r = youtube.get('commentThreads', part='id', allThreadsRelatedToChannelId=c['id'], maxResults=5)
    return f"YouTube comments: readable, {len(r.get('items', []))}"


def numbers():
    d = dt.datetime.now(JST).date()
    q = urllib.parse.urlencode({'ids': 'channel==MINE', 'startDate': d - dt.timedelta(7), 'endDate': d, 'metrics': 'views,likes,shares'})
    r = youtube.send('https://youtubeanalytics.googleapis.com/v2/reports?' + q, headers=youtube.auth())[1]
    return 'YouTube numbers: readable, ' + ', '.join(h['name'] for h in r.get('columnHeaders', []))


what = open('g/check.txt').read().split()[0]  # the first word: instagram, tiktok or youtube
for f in {'instagram': (account, key, profile, insights), 'tiktok': (tik,), 'youtube': (you, comments, numbers)}[what]:
    try:
        note(f())
    except Exception as e:
        bad = 1
        note(f'{f.__name__}: {type(e).__name__}: {e}'.replace(os.environ.get('INSTAGRAM_TOKEN', '').strip() or '\0', '[key]'), 'error')
sys.exit(bad)
