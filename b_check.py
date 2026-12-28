"""Looks which accounts the keys can see. Nothing is posted and nothing is written."""
import os, sys
import post, tiktok, youtube

bad = 0


def instagram():
    return 'Instagram: ' + ', '.join(a['username'] for a in post.api('me/assigned_instagram_accounts?fields=id,username')['data'])


def tik():
    q = '{ account { organizations { id } } }'
    c = [x for o in tiktok.gql(q)['account']['organizations'] for x in tiktok.gql(
        'query($i: ChannelsInput!) { channels(input: $i) { name service isDisconnected isLocked } }', i={'organizationId': o['id']})['channels']]
    return 'Buffer: ' + ', '.join(f"{x['service']} {x['name']}{' (disconnected)' if x['isDisconnected'] or x['isLocked'] else ''}" for x in c)


def you():
    return 'YouTube: ' + (youtube.channel()['snippet']['title'] if os.environ.get('YOUTUBE_KEY') else 'no key yet')


for f in (instagram, tik, you):
    try:
        tiktok.note(f())
    except Exception as e:
        bad = 1
        tiktok.note(f'{f.__name__}: {type(e).__name__}: {e}', 'error')
sys.exit(bad)
