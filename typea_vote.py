"""Writes the two comments under the brothers' film whose hearts are the votes: one for A, one for B.
The owner allowed exactly these two comments a day, on this account's own film. Nothing else is ever commented.
typea_poll.json: {item id: {"A": comment id, "B": comment id, "tries": n, "status": started | done | error}}"""
import datetime as dt, json, sys, time
import post

FILE = 'typea_poll.json'


def text(question, c):
    return f"{'🅰️' if c == 'A' else '🅱️'} {question[c]['label']}\nこっちがいい人は、このコメントの♡を押してね！（AかB、どちらか片方だけ・あしたの15:00まで）"


def write(polls, msg):
    (post.ROOT / FILE).write_text(json.dumps(polls, ensure_ascii=False, indent=1), encoding='utf-8')
    post.push([FILE], msg)


def run(now=None):
    post.refresh()
    day = post.load('typea_state.json')['days'][-1]
    key = f"typea-{day['date']}" + (f"-{day['again']}" if day.get('again') else '')
    media, now = post.load('state.json').get(key), now or dt.datetime.now(post.JST)
    end = dt.datetime.fromisoformat(day['date'] + 'T15:00:00+09:00') + dt.timedelta(days=1)
    polls = post.load(FILE)
    p = polls.get(key, {'tries': 0})
    if not media or media == 'started' or now >= end - dt.timedelta(hours=2):
        return 'not now'
    if p.get('status') in ('started', 'done') or p['tries'] >= 4:  # "started" and no end: unclear, so never written twice
        return p.get('status')
    p.update(status='started', tries=p['tries'] + 1)
    polls = {**dict(list(polls.items())[-30:]), key: p}
    write(polls, f'votes: start {key}')
    try:
        for c in 'BA':  # A last, so that it is on top
            if c not in p:
                p[c] = post.api(f'{media}/comments', {'message': text(day['question'], c)})['id']
                time.sleep(4)
        p['status'] = 'done'
    except RuntimeError as e:  # Instagram said no: nothing was written, so it may be tried again
        p.update(status='error', why=str(e)[:200])
    write(polls, f"votes: {p['status']} {key}")
    if p['status'] == 'done':
        post.notify(f"【兄弟犬の旅】{day['n']}日目の動画に、投票用のコメント（AとB）を書きました。\n\nインスタのアプリで、2つを長押しして「固定」すると、いつも上に出ます。")
    elif p['tries'] >= 4:
        post.notify('【兄弟犬の旅】投票用のコメントを書けませんでした。きょうは、文字で書かれた「A」「B」だけを数えます。')
    return p['status']


def hearts(key):
    """The hearts of the two comments now. A comment that was taken away counts 0; any other error is raised."""
    n = {'A': 0, 'B': 0}
    for c in 'AB':
        cid = post.load(FILE).get(key, {}).get(c)
        if cid:
            try:
                n[c] = int(post.api(f'{cid}?fields=like_count')['like_count'])
            except RuntimeError as e:
                if '"error_subcode":33' not in str(e).replace(' ', ''):
                    raise
    return n


if __name__ == '__main__':
    r = run()
    print(r)
    sys.exit(r == 'error')
