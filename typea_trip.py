"""How far he gets on a day. The vote decides what he takes or does, the likes decide how far it brings him:

0 likes: he oversleeps. A few: something happens and he gets off after likes x 10 m. More: a kind truck takes him 5 km
further. The goal of the week: the next town. Twice the goal: an express to the town after that. Twenty times: a plane, meant to be
very rare.
No network and no clock here. Lines are Japanese; every one is recorded beforehand (see spoken).
"""
import math

GOAL = 5          # likes that bring him to the next town, until the first review
LIFT = 5_000      # metres by the kind truck
REVIEW = 7        # days between two looks at the goal
FIRST = 3         # the day on which the likes got this meaning
LADDER = [3, 4, 5, 7, 10, 15, 20, 30, 50, 70, 100, 150, 200, 300, 500, 700, 1000, 1500, 2000, 3000, 5000, 7000, 10000]
HOPS = {'town': 1, 'express': 2, 'plane': 5}
SKY = 20          # times the goal for the plane: a rare, special day (the user wants it hard to reach)


def middle(goal):
    """The least number of likes for the truck."""
    return max(2, math.ceil(goal * .6))


def tier(likes, goal):
    return ('sleep' if likes == 0 else 'plane' if likes >= SKY * goal else 'express' if likes >= 2 * goal else 'town' if likes >= goal
            else 'truck' if likes >= middle(goal) else 'mishap')


def table(goal):
    """[(likes, what happens)] for the caption and the pictures."""
    m = middle(goal)
    span = lambda a, b: f'{a}個' if a == b else f'{a}〜{b}個'
    return [(span(1, m - 1), 'ドタバタで途中下車'), (span(m, goal - 1), 'トラックで5km'), (f'{goal}個', '隣の町に到着！'),
            (f'{goal * 2}個', '特急で2つ先の町！'), (f'{goal * SKY}個', '飛行機でひとっ飛び！')]


def review(state):
    """The goal for the new day (not yet in the state): once a week a little above the average of the last seven days."""
    goal, n = state.get('goal', GOAL), len(state['days']) + 1
    if n <= FIRST or (n - FIRST) % REVIEW:
        return goal
    likes = [min(d['likes'], 4 * goal) for d in state['days'] if d.get('likes') is not None][-REVIEW:]  # one lucky day does not decide alone
    want = sum(likes) / len(likes) * 1.1
    new = next((g for g in LADDER if g > want), LADDER[-1])
    return goal if new < goal and want > new * .93 else new  # a little less is no reason to change it


# id: title, what he cries, what comes of it, prop, way out (jump from the window, step off), and where it can happen
MISHAPS = {
    'bear': ('クマが乗ってきた！', 'わっ！クマが、乗ってきた！に、にげろー！', '窓から、ぴょーん！あわてて、途中で降りちゃった！', 'bear', 'jump'),
    'bag': ('袋が飛んだ！', 'ああっ！おみやげの袋が、風で飛んだ！', 'たいへん！途中で降りて、袋を追いかけた！', 'bag', 'jump'),
    'belly': ('おなかが……', 'いてて……。おなかが、いたくなってきた……', '途中で降りて、ひと休み。もう、すっかり元気！', None, 'step'),
    'nap': ('ぐうぐう……', 'むにゃむにゃ……はっ！着いた！降ります！', 'ねぼけて降りたら、まだ、すぐ近くだった！', None, 'step'),
    'wrong': ('反対向き！？', 'あれ？これ、反対向きに走ってるよ！', 'あわてて降りて、走って、もどってきた！', None, 'step'),
    'onigiri': ('ころころーっ！', 'ああっ！おにぎりが、ころころーっ！', 'おにぎりを追いかけて、外へ飛び出しちゃった！', 'onigiri', 'jump'),
    'grandma': ('忘れ物だよー！', 'おばあちゃーん！忘れ物だよー！', '忘れ物をとどけに、途中で降りた！おばあちゃん、にっこり！', 'grandma', 'step'),
    'sheep': ('ヒツジの大行列！', 'えっ！ヒツジの、大行列！？', '道がふさがって、動けない！ここからは、歩いて行こう！', 'sheep', 'step'),
    'statue': ('弟だ！？', 'あっ！弟だ！おーい、おーい！', '飛び出してみたら……弟にそっくりな、石の置き物だった！', 'statue', 'jump'),
    'sneeze': ('はっくしょーん！', 'はっ、はっ……はっくしょーん！', 'くしゃみのいきおいで、窓から、ぽーん！', None, 'jump'),
    'monkey': ('切符が！', 'ああっ！おサルさんに、切符を取られた！', 'おサルさんを追いかけて、途中で降りちゃった！', 'monkey', 'jump'),
    'bread': ('いいにおい……', 'くんくん……いいにおい！パン屋さんだ！', 'においにさそわれて、ふらふらと、途中で降りちゃった！', 'bread', 'step'),
}
SOUTH = {'沖縄県'}
NO_BEAR = {'沖縄県', '福岡県', '佐賀県', '長崎県', '熊本県', '大分県', '宮崎県', '鹿児島県', '千葉県', '茨城県'}
NO_MONKEY = {'沖縄県', '北海道'}


def pick(state, place, r):
    """The mishap that was not seen for the longest time and is possible here. The bear comes first."""
    ok = [k for k in MISHAPS if not (k == 'bear' and place['pref'] in NO_BEAR or k == 'monkey' and place['pref'] in NO_MONKEY or k == 'bag' and not state.get('bag'))]
    past = [d['move'].get('mishap') for d in state['days'] if d.get('move')]
    if not any(past) and 'bear' in ok:
        return 'bear'
    last = {k: max([i for i, m in enumerate(past) if m == k] or [-1]) for k in ok}
    return r.choice([k for k in ok if last[k] == min(last.values())])


GO = 'さあ、しゅっぱつ！……と、思ったら！'
SLEEP = ('nar', '夢の中で、弟と遊んでいたら……朝ねぼう！'), ('ani', 'ああーっ！乗りおくれたあ！')
TRUCK = ('nar', 'そこへ、親切なトラック！ぐーんと先まで、乗せてくれた！')
TOWN = ('nar', 'いいねパワーで、最後まで乗れた！'), ('ani', 'やったあ！隣の町に、着いたぞ！')
EXPRESS = ('nar', 'いいねパワーで、特急に乗れた！二つ先の町まで、びゅーん！')
PLANE = ('nar', 'いいねが、すごい数！飛行機で、空を、ひとっ飛び！'), ('ani', 'うわあ、たかーい！弟の島も、見えるかな！')
NEARLY = 'あと一個で、隣の町だった……！くやしいー！'
NEWS = ('いいねの数で、どこまで行けるかが、決まるよ！', 'AかBで、何をするかを選んでね！進むきょりは、どっちも同じ！')
SAID = 60  # up to this many likes there is a recording of the sentence


def after_all(likes):
    return f'いいね{likes}件！結局、今日は、{likes * 10}メートル進んだ！'


def new_goal(goal):
    return f'今日から、いいね{goal}個で、隣の町まで行けるよ！'


def spoken():
    yield from [('nar', '', GO), ('nar', '', SLEEP[0][1]), ('ani', 'surp', SLEEP[1][1]), ('nar', '', TRUCK[1]), ('nar', '', TOWN[0][1]), ('ani', 'happy', TOWN[1][1]),
                ('nar', '', EXPRESS[1]), ('nar', '', PLANE[0][1]), ('ani', 'happy', PLANE[1][1]), ('ani', 'sad', NEARLY)]
    for k, m in MISHAPS.items():
        yield 'ani', 'tired' if k == 'belly' else 'happy' if k in ('statue', 'bread', 'grandma') else 'surp', m[1]
        yield 'nar', '', m[2]
    yield from [('nar', '', t) for t in NEWS]
    yield from [('ani', 'happy', after_all(n)) for n in range(1, SAID + 1)]
    yield from [('nar', '', new_goal(g)) for g in LADDER]
