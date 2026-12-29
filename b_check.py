"""Looks which accounts the keys can see. Nothing is posted and nothing is written."""
import datetime as dt, os, sys, urllib.parse
import post, tiktok, youtube

bad = 0


def instagram():
    return 'Instagram: ' + ', '.join(a['username'] for a in post.api('me/assigned_instagram_accounts?fields=id,username')['data'])


def key():
    """When the Instagram key ends. The key itself is never shown."""
    t = os.environ['INSTAGRAM_TOKEN'].strip()
    d = post.api('debug_token?input_token=' + urllib.parse.quote(t))['data']
    day = lambda n: dt.datetime.fromtimestamp(n, tiktok.JST).strftime('%Y-%m-%d %H:%M') if n else 'never'
    return f"Instagram key: valid {d.get('is_valid')}, ends {day(d.get('expires_at'))}, data access ends {day(d.get('data_access_expires_at'))}, {', '.join(d.get('scopes', []))}"


def tik():
    q = '{ account { organizations { id } } }'
    c = [x for o in tiktok.gql(q)['account']['organizations'] for x in tiktok.gql(
        'query($i: ChannelsInput!) { channels(input: $i) { name service isDisconnected isLocked } }', i={'organizationId': o['id']})['channels']]
    return 'Buffer: ' + ', '.join(f"{x['service']} {x['name']}{' (disconnected)' if x['isDisconnected'] or x['isLocked'] else ''}" for x in c)


def you():
    return 'YouTube: ' + (youtube.channel()['snippet']['title'] if os.environ.get('YOUTUBE_KEY') else 'no key yet')


for f in (instagram, key, tik, you):
    try:
        tiktok.note(f())
    except Exception as e:
        bad = 1
        tiktok.note(f'{f.__name__}: {type(e).__name__}: {e}'.replace(os.environ.get('INSTAGRAM_TOKEN', '').strip() or '\0', '[key]'), 'error')
sys.exit(bad)
