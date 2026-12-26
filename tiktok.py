"""Schedule reels on TikTok through Buffer. Usage: tiktok.py check"""
import json, os, sys
import urllib.error, urllib.request


def call(url, data, headers):
    req = urllib.request.Request(url, data=data, headers={
        'Authorization': 'Bearer ' + os.environ['BUFFER_API_KEY'].strip(),
        'User-Agent': 'post-scheduler/1.0', **headers})
    try:
        with urllib.request.urlopen(req, timeout=120) as r:
            return json.load(r)
    except urllib.error.HTTPError as e:
        raise RuntimeError(f'HTTP {e.code}: {e.read().decode(errors="replace")[:600]}') from None


def gql(query, **variables):
    r = call('https://api.buffer.com', json.dumps({'query': query, 'variables': variables}).encode(),
             {'Content-Type': 'application/json'})
    if r.get('errors'):
        raise RuntimeError('graphql: ' + json.dumps(r['errors'], ensure_ascii=False)[:600])
    return r['data']


def note(text):
    """Shown on the run's page, which can be read without the log."""
    print('::notice::' + str(text).replace('%', '%25').replace('\r', ' ').replace('\n', ' '), flush=True)


def channel():
    seen = []
    for o in gql('{ account { organizations { id } } }')['account']['organizations']:
        seen.append('organization')
        for c in gql('query($i: ChannelsInput!) { channels(input: $i) { id name service type isDisconnected isLocked isQueuePaused } }',
                     i={'organizationId': o['id']})['channels']:
            seen.append(c['service'])
            if c['service'] == 'tiktok':
                return o['id'], c
    raise RuntimeError(f'no TikTok channel in Buffer; organizations and channels seen: {seen}')


def check():
    org, c = channel()
    note({k: v for k, v in c.items() if k != 'id'})
    q = gql('query($i: PostsInput!) { posts(first: 20, input: $i) { edges { node { status dueAt } } } }',
            i={'organizationId': org, 'filter': {'channelIds': [c['id']]}})
    note('posts: ' + json.dumps([e['node'] for e in q['posts']['edges'] or []]))
    t = gql('{ a: __type(name: "PostStatus") { enumValues { name } } b: __type(name: "ShareMode") { enumValues { name } }'
            ' c: __type(name: "PostPublishingError") { fields { name } } }')
    note(json.dumps(t))


if __name__ == '__main__':
    try:
        {'check': check}[sys.argv[1]]()
    except Exception as e:
        print('::error::' + str(e).replace('\n', ' '), flush=True)
        sys.exit(1)
