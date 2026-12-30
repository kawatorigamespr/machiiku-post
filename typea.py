"""Reel type A, once a day: count yesterday's reel at 15:00 JST, move the brothers, make today's film, hand it to post.py.

The numbers are written to typea_state.json and pushed before anything is computed from them, so a run that stops
half way is simply continued by the next one: nothing is counted twice and nothing is guessed.
Usage: typea.py run
"""
import copy, datetime as dt, json, os, pathlib, subprocess, sys, time, traceback
import post, typea_core as C, typea_story as T, typea_trip as trip
import typea_vote

ROOT = pathlib.Path(__file__).resolve().parent
JST = post.JST
STATE = ROOT / 'typea_state.json'
OPEN, CLOSE = dt.time(16, 0), dt.time(15, 0)
GIVE_UP = dt.timedelta(hours=2, minutes=20)  # after 15:00; later there is no time left to post today
MEDIA = 'typea-media'  # a branch that only holds the films of the last days
RAW = f'https://raw.githubusercontent.com/kawatorigamespr/machiiku-post/{MEDIA}/'
KEEP = 6
STATS_FROM = '2027-01-01'  # TikTok and YouTube get the films from this day on


def moment(date, t):
    return dt.datetime.combine(dt.date.fromisoformat(date), t, JST)


def item_id(day):
    return f"typea-{day['date']}" + (f"-{day['again']}" if day.get('again') else '')


def git(*a, **k):
    return subprocess.run(['git', *a], cwd=ROOT, check=True, text=True, capture_output=True, **k).stdout.strip()


def push(files, msg):
    git('add', *files)
    if not git('status', '--porcelain', '--', *files):
        return
    git('commit', '-m', msg)
    for n in range(5):
        try:
            git('pull', '--rebase')
            git('push')
            return
        except subprocess.CalledProcessError as e:
            print('push:', e.stderr[-400:], flush=True)
            time.sleep(5 * (n + 1))
    raise RuntimeError('the state could not be saved on GitHub')


def write(name, data):
    p = ROOT / name
    q = p.with_suffix('.tmp')
    q.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding='utf-8')
    json.loads(q.read_text(encoding='utf-8'))
    q.replace(p)


def tries(f, until, pause=90, most=99):
    """Again and again until the given time, `most` times."""
    for n in range(1, most + 1):
        try:
            return f()
        except (RuntimeError, OSError, KeyError, ValueError) as e:
            print('again after:', e, flush=True)
            wait = post.pause_minutes(e) * 60 or pause
            if n == most or dt.datetime.now(JST) + dt.timedelta(seconds=wait) > until:
                raise
            time.sleep(wait)


def count(media, start, end, key=''):
    """Likes and reposts now, votes by the time each comment was written. Names are used here only and never kept."""
    m = post.api(f'{media}?fields=like_count,reposts_count,comments_count,timestamp')
    now = dt.datetime.now(JST)
    likes, reposts = int(m['like_count']), int(m['reposts_count'])  # a missing number is an error, not a zero
    out, path = [], f'{media}/comments?fields=text,timestamp,username,from&limit=50'
    for _ in range(200):
        r = post.api(path)
        for c in r.get('data', []):
            who = (c.get('from') or {}).get('id') or c.get('username') or c['id']
            at = dt.datetime.strptime(c['timestamp'], '%Y-%m-%dT%H:%M:%S%z')
            if c.get('username') != post.USER:
                out.append((who, at, c.get('text', '')))
        after = (r.get('paging') or {}).get('cursors', {}).get('after')
        if not after or not (r.get('paging') or {}).get('next'):
            break
        path = f'{media}/comments?fields=text,timestamp,username,from&limit=50&after={after}'
        time.sleep(.5)
    v = C.tally(out, start, end)
    h = typea_vote.hearts(key)
    return {'likes': likes, 'reposts': reposts, 'votes': {c: v[c] + h[c] for c in 'AB'}, 'hearts': h, 'ignored_comments': v['ignored'],
            'comments': int(m.get('comments_count', 0)), 'read_at': now.isoformat(timespec='seconds')}


def caption(day, state):
    q, a = day['question'], day['now']
    rest = '' if state['status'] != 'running' else f"""🅰️ {q['A']['label']}
🅱️ {q['B']['label']}
コメント欄の🅰️か🅱️の♡を押して、次の行動を決めてください！（どちらか片方・しめきりは、あしたの15:00）
「A」「B」と書いてもOKです

"""
    head = '【再会】ついに、兄弟が会えました！' if state['status'] != 'running' else q['head']
    n = day['n']
    if state['status'] != 'running':
        story = f'{n - 1}日間、応援してくれたみなさん、本当にありがとうございました🐕🐕'
    elif n == 1:
        story = '日本のいちばん北にいる兄ちゃんと、いちばん南にいる弟。\nみんなの応援で、2匹を会わせる物語が始まります🐕'
    else:
        story = q['tell'] + ('\n🆕 今日から、いいねの数で、行ける所が変わります！' if n == trip.FIRST else f"\n🆕 今日から、いいね{day['goal']}個で隣の町へ！" if day['goal'] != day['goal_before'] else '')
    sent = f"（弟にとどけた物：{len(state['sent'])}こ）" if state.get('sent') else ''
    steps = '\n'.join(f'・{a}：{b}' for a, b in trip.table(day.get('goal', trip.GOAL)))
    return f"""【旅の{n}日目】{head}

{story}

{rest}❤️ いいね1つで、兄ちゃんが10m進みます。さらに、数で行ける所が変わります
{steps}
🔁 再投稿1つで、兄ちゃんにごはん1杯（スタミナ＋{C.MEAL}%）
🐾 移動した日は、おなかがすいてスタミナ−{C.TIRE}%
🎒 AでもBでも、進むきょりは同じ！ おみやげは、再会の日に弟へわたします

📍兄ちゃん：{a['ani']['pref']}{a['ani']['town']}
📍弟：{a['oto']['pref']}{a['oto']['town']}（ずっと待っています）
🍚 兄ちゃんのスタミナ：{a['ani']['stamina']}%
🎁 かばんの中のおみやげ：{len(state.get('bag', []))}こ{sent}
2匹をつなぐ道は、あと{a['route_m'] / 1000:,.1f}km

日本地図の街づくりゲームを開発中のアカウントがお届けする、毎日16:00の連続アニメです。
※物語はフィクションです。乗り物の窓から出るなどの場面は、まねしないでください。
地図：© OpenStreetMap contributors／国土地理院 標高タイル
声：AivisSpeech（morioki・kokuren_voice・コハク）

#兄弟犬の日本縦断 #犬 #3Dアニメ #日本地図 #僕らの町育成ゲーム"""


def publish_file(film):
    """Put the film on the media branch, which keeps only the last few and has no history."""
    keep = []
    try:
        git('fetch', '--depth', '1', '--filter=blob:none', 'origin', MEDIA)
        keep = [l for l in git('ls-tree', 'FETCH_HEAD').splitlines() if not l.endswith('\t' + film.name)]
    except subprocess.CalledProcessError:
        pass
    keep = sorted(keep, key=lambda l: l.split('\t')[1])[-(KEEP - 1):]
    blob = git('hash-object', '-w', str(film))
    tree = git('mktree', '--missing', input='\n'.join([*keep, f'100644 blob {blob}\t{film.name}']) + '\n')
    commit = git('commit-tree', tree, '-m', film.name)
    git('push', '-f', 'origin', f'{commit}:refs/heads/{MEDIA}')
    return RAW + film.name


def verify(film, seconds):
    """The film must be complete before anybody sees it."""
    import typea_film
    r = subprocess.run([typea_film.ffmpeg(), '-v', 'error', '-i', str(film), '-map', '0:v', '-map', '0:a', '-f', 'null', '-'], capture_output=True, text=True)
    head = subprocess.run([typea_film.ffmpeg(), '-i', str(film)], capture_output=True, text=True).stderr
    h, m, s = head.split('Duration: ')[1].split(',')[0].split(':')
    length = int(h) * 3600 + int(m) * 60 + float(s)
    if r.returncode or r.stderr.strip() or '1080x1920' not in head or abs(length - seconds) > .5 or film.stat().st_size < 1_000_000:
        raise RuntimeError(f'the film is not good: {length:.1f}s {film.stat().st_size} {r.stderr[-300:]}')


def new_day(route, state, date):
    before, goal = state.get('goal', trip.GOAL), trip.review(state)
    state['goal'] = goal
    state['days'].append({'n': len(state['days']) + 1, 'date': date, 'goal': goal, 'goal_before': before,
                          'question': T.next_situation(route, state, int(date[5:7])) if state['status'] == 'running' else state['days'][-1]['question'],
                          'now': C.snapshot(route, state)})
    return state['days'][-1]


def make_film(route, state, folder):
    import typea_film
    film = typea_film.make(route, state)
    out = pathlib.Path(folder) / f"{item_id(state['days'][-1])}.mp4"
    film.write(out)
    verify(out, film.t)
    if film.missing:
        print('no recording for', film.missing, flush=True)
    return out


def enter(day, url, cap, date):
    """Add the film to the three schedules. An item that is there already is left alone."""
    config, files = post.load('config.json'), ['plan.json']
    plan = post.load('plan.json')
    n = (dt.date.fromisoformat(date) - dt.date.fromisoformat(config['start_date'])).days + 1
    if not any(i['id'] == item_id(day) for i in plan):
        plan.append({'id': item_id(day), 'day': n, 'time': '16:00', 'type': 'reel', 'files': [url], 'caption': cap})
        write('plan.json', plan)
    if date >= STATS_FROM:
        other = cap.replace('コメント欄の🅰️か🅱️の♡を押して、', '投票は、Instagram（@machi_iku.game）で！').replace('\n「A」「B」と書いてもOKです', '') \
            .replace('❤️ いいね1つで', '※応援と投票の数は、Instagramの分を数えます。\n❤️ いいね1つで')
        at = f'{date} 16:00'
        for name in ('tiktok_plan.json', 'youtube_plan.json'):
            p = [i for i in post.load(name) if i['at'] != at]
            i = {'at': at, 'file': url, 'caption': other, 'live': True}
            if name.startswith('you'):
                i['title'] = f"【旅の{day['n']}日目】{day['question']['head']} #兄弟犬 #3Dアニメ"[:100]
            write(name, sorted(p + [i], key=lambda x: x['at']))
            files.append(name)
    return files


def start_others(date):
    """The schedulers are started now: a push made by a workflow does not start them."""
    for w in ['post.yml'] + (['tiktok.yml', 'youtube.yml'] if date >= STATS_FROM else []):
        for n in range(3):
            try:
                dispatch(w)
                break
            except OSError as e:
                print(w, 'not started:', e, flush=True)
                time.sleep(10)


def dispatch(w):
    import urllib.request
    req = urllib.request.Request(f"https://api.github.com/repos/{os.environ['GITHUB_REPOSITORY']}/actions/workflows/{w}/dispatches",
                                 json.dumps({'ref': 'main'}).encode(), {'Authorization': 'Bearer ' + os.environ['GH_TOKEN'], 'Accept': 'application/vnd.github+json'})
    urllib.request.urlopen(req, timeout=30).close()


def run(folder='/tmp'):
    post.refresh()
    state = post.load('typea_state.json')
    now = dt.datetime.now(JST)
    today = now.date().isoformat()
    last = state['days'][-1]
    if state['status'] == 'finished':
        print('the journey is over')
        return
    if last['date'] >= today:
        if item_id(last) not in post.load('state.json') and moment(last['date'], CLOSE) <= now:
            start_others(today)  # made already, but not posted yet
        print('nothing to do for', today)
        return
    close = moment(today, CLOSE)
    if now < close - dt.timedelta(minutes=100) or now > close + GIVE_UP:
        print('not the time')
        return
    if now < close:
        print('waiting until 15:00', flush=True)
        time.sleep((close - now).total_seconds())
        post.refresh()
        state = post.load('typea_state.json')
        last = state['days'][-1]
    until = close + dt.timedelta(minutes=70)

    media = post.load('state.json').get(item_id(last))
    if media == 'started':  # Instagram did not say whether it went live: look at the profile, once
        media = tries(lambda: find(last), until)
    if not media:
        repeat(state, last, today)
        return
    if 'likes' not in last:
        opened, end = moment(last['date'], OPEN), moment(last['date'], CLOSE) + dt.timedelta(days=1)
        r = tries(lambda: count(media, opened, end, item_id(last)), until)
        late = dt.datetime.fromisoformat(r['read_at']) > end + dt.timedelta(minutes=75)
        last.update(r, media_id=media, posted_at=opened.isoformat(), cutoff=end.isoformat(), count_status='late' if late else 'done')
        write('typea_state.json', state)
        push(['typea_state.json'], f"typea: counted day {last['n']}")
        print('counted', r['likes'], r['reposts'], r['votes'], flush=True)

    route = C.Route()
    work = copy.deepcopy(state)
    day = C.settle(route, work, last['likes'], last['reposts'], last['votes'])
    day['grade'] = T.grade(work, day['question'], day['adopted'])
    C.check(route, work)
    new = new_day(route, work, today)
    new['film_status'] = 'made'
    if work['status'] == 'reunited':
        work['status'] = 'reunited'
    film = tries(lambda: make_film(route, work, folder), close + dt.timedelta(minutes=130), 20, 3)
    url = tries(lambda: publish_file(film), close + dt.timedelta(minutes=140), 20, 5)
    cap = caption(new, work)
    files = enter(new, url, cap, today)
    if work['status'] == 'reunited':
        work['status'] = 'finished'
    write('typea_state.json', work)
    push(['typea_state.json', *files], f"typea: film of day {new['n']}")
    start_others(today)
    m = day['move']
    post.notify(f"【兄弟犬の旅】{new['n']}日目の動画ができました（16:00に投稿）。\n\n前日の数：いいね{last['likes']}件、再投稿{last['reposts']}件、投票 A {last['votes']['A']}票・B {last['votes']['B']}票\n"
                f"兄ちゃん：応援で{m['ani_cheer']}m、乗り物で{m['ani_ride'] / 1000:.1f}km\n次の目標：いいね{new['goal']}個で隣の町\nスタミナ：{m['stamina'][0]}% → {m['stamina'][2]}%（ごはん{m['meals']}杯）\nおみやげ：{len(work.get('bag', []))}こ\n残り：{day['after']['route_m'] / 1000:,.1f}km"
                + ('\n\n※15:00から大きくおくれて数えたため、しめきり後のいいねが入っているかもしれません。' if last['count_status'] == 'late' else ''))


def find(day):
    """The id of the film on the profile, or None when it is certainly not there."""
    ig = post.account()
    for m in post.api(ig + '/media?fields=id,caption,timestamp&limit=15')['data']:
        if m.get('caption', '').startswith(f"【旅の{day['n']}日目】"):
            return m['id']
    return None


def repeat(state, last, today):
    """Yesterday's film never went live. The journey waits: the same film is posted today."""
    old = item_id(last)
    plan = post.load('plan.json')
    item = next(i for i in plan if i['id'] == old)
    last.update(date=today, again=last.get('again', 0) + 1)
    files = enter(last, item['files'][0], item['caption'], today)
    write('typea_state.json', state)
    push(['typea_state.json', *files], f"typea: day {last['n']} again")
    start_others(today)
    post.notify(f"【兄弟犬の旅】{last['n']}日目の動画が前日に投稿されていなかったので、今日の16:00に投稿します。旅は進めていません。")


if __name__ == '__main__':
    try:
        run()
    except Exception as e:
        traceback.print_exc()
        text = str(getattr(e, 'stderr', '') or e)[-500:]
        print('::error::' + f'{type(e).__name__}: {text}'.replace('\n', ' '), flush=True)
        now = dt.datetime.now(JST)
        if now.time() > dt.time(15, 40):  # earlier than this another run tries again by itself
            post.notify(f'【兄弟犬の旅】エラーで、今日の動画がまだできていません。旅の記録は変えていません。自動でもう一度試します。\n\n{type(e).__name__}: {text[:300]}')
        sys.exit(1)
