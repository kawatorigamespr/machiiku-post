"""The choices of the journey since day 3: both answers bring the elder brother equally far. They differ in the way, in whom
he meets and in the present he carries to his brother. A present is [picture in typea/art/prop, name]; core.settle packs it.

go: metres walked on that day whatever is chosen ('ride' questions and ships go to the next station or port instead).
"""
WALK = 10_000


def side(label, end, gift=None, prop=None, by=None, sky=None):
    return dict(label=label, end=end, prop=prop or (gift[0] if gift else None), by=by, gift=list(gift) if gift else None, sky=sky)


def two(head, tell, say, a, b, bg=None, props=(), mood='look', sky=None):
    return dict(bg=bg, props=list(props), head=head, tell=tell, say=say, mood=mood, sky=sky, safe='A', A=side(*a[:2], **a[2]), B=side(*b[:2], **b[2]))


o = lambda label, end, *gift, **k: (label, end, dict(gift=gift or None, **k))

# At a station of the route (the name of the mark without 駅 and 港). Shown once, on the first day there.
LOCAL = {
    '稚内': two('北の港で、より道', '出発の前に、北の港をひとまわり！', '海のにおいがするぞ！',
              o('駅でスタンプを押す', '旅のスタンプ帳が、一ページうまった！', 'stamp', '旅のスタンプ帳'),
              o('港で貝がらをさがす', '港のはしっこで、まっ白な貝がらを見つけた！', 'shell', '北の海の貝がら'), 'port', ['gull']),
    '豊富': two('ちょっと、ひと休み', '日本でいちばん北の、温泉郷に着いた！', '足が、つかれたなあ',
              o('温泉でひと休み', '湯気につつまれて、ぽっかぽか！宿の人が、手ぬぐいをくれた！', 'towel', '温泉の手ぬぐい', prop='spa'),
              o('牛乳でひと休み', 'こくのある牛乳に、しっぽがぶんぶん！牧場の人が、一本くれた！', 'milk', '牧場の牛乳'), 'snow', ['spa'], 'tired'),
    '音威子府': two('分かれ道だ！', '森と川の村で、道が二つに分かれている！', '左かな？右かな？',
                o('左・川ぞいの道', '川ぞいの道で、つるつるの、きれいな石をひろった！', 'stone', '川のきれいな石'),
                o('右・森の道', '森の道で、木のスプーンを作る人に会った！一つ、くれたよ！', 'spoon', '木のスプーン', prop='farmer'), 'snow', ['wakare']),
    '名寄': two('夜の、より道', 'もち米の里に、夜がきた！', 'まだ、ねむくないぞ！',
              o('もちつきを手伝う', 'ぺったん、ぺったん！つきたてのおもちを、分けてくれた！', 'mochi', 'つきたてのおもち'),
              o('星をながめる', '空いっぱいの星！星の形のかざりを、弟のために作ったよ！', 'star', '星のかざり'), 'snow', ['farmer'], 'happy', 'night'),
    '旭川': two('どっちへ行こう？', '大きなまち、旭川に着いた！', '行きたい所が、いっぱいだ！',
              o('動物園でペンギンに会う', 'ペンギンといっしょに、てくてく！絵はがきを、一枚えらんだ！', 'card', 'ペンギンの絵はがき', prop='penguin'),
              o('ラーメンの湯気をたどる', '湯気のむこうに、あつあつのラーメン！お店の人が、どんぶりをくれた！', 'ramen', '赤いどんぶり'), 'snow', ['staff']),
    '滝川': two('まっ白な坂だ！', 'グライダーのまちに着いた！空も坂も、まっ白だ！', 'ちょっと、遊んでいこうかな',
              o('そりですべる', 'びゅーん！楽しかった！小さな木のそりを、もらったよ！', 'sled', '小さな木のそり'),
              o('紙ひこうきをとばす', 'すーっと、南へとんだ！いちばんとんだ紙ひこうきを、弟に！', 'plane', '紙ひこうき'), 'snow', ['snowman'], 'happy'),
    '岩見沢': two('おばあちゃんのおねがい', '雪が、どっさり！おばあちゃんが、こまっている！', 'ぼくに、まかせて！',
               o('雪かきを手伝う', 'きれいになった！お礼に、手あみのマフラーをもらった！', 'muffler', '手あみのマフラー', prop='grandma'),
               o('お茶の相手をする', 'むかしの汽車の話を聞いて、古い切符をもらった！', 'ticket', 'むかしの切符', prop='grandma'), 'snow', ['grandma']),
    '札幌': two('大きなまちに着いた！', '札幌に着いた！雪のまちは、にぎやかだ！', 'どこを見ようかな',
              o('時計台のかねを聞く', 'かーん、かーん！小さなかねを、おみやげにした！', 'bell', '小さなかね', prop='clock'),
              o('雪で、弟を作る', '弟にそっくりな、雪の犬ができた！写真を、かばんに入れた！', 'photo', '雪の犬の写真'), 'city', ['kid']),
    '苫小牧': two('港の、より道', '貝のおいしい港まちに着いた！', 'いいにおいがするぞ？',
               o('貝の市場をのぞく', '市場の人が、大きな貝がらをくれた！', 'hokki', '大きな貝がら', prop='fisher'),
               o('スケートをしてみる', 'つるーん！ころんでも、最後まですべって、メダルをもらった！', 'medal', 'スケートのメダル'), 'port', ['fisher']),
    '東室蘭': two('海が、夕やけだ！', '海のまちが、夕やけにそまった！', '弟も、見てるかなあ',
               o('岬から海を見る', '岬の風は、弟の島へつづいている！白い羽を、ひろったよ！', 'feather', '岬の白い羽'),
               o('工場の明かりを見る', '工場の明かりが、宝石みたい！きらきらの絵はがきを、えらんだ！', 'yakei', '夜景の絵はがき'), 'coast', ['gull'], 'miss', 'evening'),
    '長万部': two('カニのまちだ！', 'カニで名高い、海べのまちに着いた！', 'カニさん、いるかな？',
               o('漁師さんを手伝う', 'よいしょ、よいしょ！お礼に、カニのお守りをもらった！', 'crabcharm', 'カニのお守り', prop='fisher'),
               o('浜で宝さがし', '波が、青いガラスのかけらを、とどけてくれた！', 'glass', '海のガラス'), 'coast', ['crab']),
    '八雲': two('木の熊が、たくさん！', '木ぼりの熊で知られるまちに着いた！', 'わあ、かっこいい！',
              o('木ぼりを教わる', 'こつ、こつ、こつ。兄ちゃんの、木の熊ができた！', 'woodbear', '手作りの木の熊'),
              o('牧場で牛に会う', '牛さんと、なかよし！牧場の人が、バターをくれた！', 'butter', '牧場のバター', prop='cow'), 'snow', ['woodbear']),
    '森': two('いいにおいの駅', '駅のまわりが、いいにおい！', 'くんくん。おなかがすいてきた！',
             o('いかめしを食べる', 'もっちもち！もう一つは、弟の分だ！', 'ikameshi', 'いかめし'),
             o('山を見てひと休み', '雪の山が、かっこいい！かるくて、ふしぎな石を見つけた！', 'karuishi', '山の、かるい石'), 'station', ['staff'], 'happy'),
    '函館': two('海のむこうは、本州！', '函館に着いた！海のむこうは、もう本州だ！', '北海道と、おわかれか……',
              o('朝市をひとまわり', '朝市は、大にぎわい！イカのぬいぐるみを、見つけた！', 'squid', 'イカのぬいぐるみ', prop='fisher'),
              o('山から夜景を見る', 'まちの明かりが、宝石箱みたい！ガラスのランプを、おみやげに！', 'lamp', 'ガラスのランプ'), 'port', ['fisher'], 'miss', 'evening'),
    '青森': two('ついに、本州だ！', '海をわたって、青森に着いた！', 'ここからは、本州だ！',
              o('りんごの箱をはこぶ', 'よいしょ！お手伝いのお礼は、まっ赤なりんご！', 'apple', 'まっ赤なりんご', prop='farmer'),
              o('祭りのたいこをたたく', 'どん、どん！祭りの人が、きれいな鈴をくれた！', 'suzu', '祭りの鈴', prop='taiko'), 'port', ['farmer'], 'happy'),
    '野辺地': two('静かな、海べのまち', '海べの、静かなまちに着いた！', 'どっちも、気になるなあ',
               o('古い灯ろうの港へ', 'むかし、船をみちびいた明かり！小さな灯ろうを、もらった！', 'lantern', '小さな灯ろう'),
               o('雪をふせぐ林へ', '林の中は、風がなくて、しずか。木のお守りを、もらった！', 'charm', '木のお守り', prop='staff'), 'coast', ['wakare']),
    '八戸': two('にぎやかな、港まち', '港まち、八戸に着いた！', 'おなかも、すいたなあ',
              o('木の馬に色をぬる', 'まっ赤な、かっこいい馬ができた！弟に、乗せてあげたい！', 'woodhorse', '赤い木の馬'),
              o('朝の市場へ行く', 'あつあつのおつゆで、ぽっかぽか！丸いおせんべいを、もらった！', 'senbei', '丸いおせんべい', prop='fisher'), 'port', ['cat']),
}

ANY = {  # everywhere
    'way1': two('また、分かれ道！', '看板の前で、道が左右に分かれている！', 'どっちも、楽しそうだぞ！',
                o('左・お店の道', 'お店の人が、にこにこ。あめ玉を、ふくろに入れてくれた！', 'candy', 'お店のあめ玉', prop='grandma'),
                o('右・海が見える道', '海が、きらきら！波うちぎわで、貝がらを見つけた！', 'shell', '波うちぎわの貝がら'), None, ['wakare']),
    'way2': two('左？それとも、右？', '丘の下で、道が二つに分かれている！', 'においでは、わからないなあ',
                o('左・丘の上の道', '丘の上から、南の空が見えた！鳥が、羽を落としていった！', 'feather', '鳥の羽'),
                o('右・小川の道', '小川が、さらさら。ハートの形の石を、見つけた！', 'heartstone', 'ハートの形の石'), None, ['wakare']),
    'way3': two('大通りか、うら道か', 'まちの角で、兄ちゃんが、まよっている！', 'どっちに、行ってみよう？',
                o('にぎやかな大通り', '通りの写真屋さんが、一枚とってくれた！', 'photo', '旅の写真', prop='kid'),
                o('静かなうら道', 'うら道の小さな工房で、鈴をもらった！いい音だ！', 'suzu', 'ちいさな鈴', prop='cat'), 'city', ['wakare']),
    'rest1': two('つかれたから、休けい！', 'たくさん歩いて、足がくたくた！', 'ちょっと、休もうかな',
                 o('カフェでひと休み', 'カフェの人が、ほねの形のビスケットをくれた！', 'biscuit', 'ほねのビスケット', prop='staff'),
                 o('公園でひと休み', 'ベンチで、うとうと。子どもが、折り紙をくれた！', 'origami', '折り紙の犬', prop='kid'), 'city', [], 'tired'),
    'rest2': two('ひと休みの時間だ！', 'お店のならぶ通りに、やってきた！', '弟にも、何か買っていこう！',
                 o('パン屋さんへ', 'やきたてだ！犬の形のパンを、二つえらんだ！', 'bread', '犬の形のパン'),
                 o('本屋さんへ', '海の絵本を見つけた！弟に、読んであげよう！', 'book', '海の絵本'), 'city', [], 'happy'),
    'rest3': two('夕がたの、より道', '夕やけのまちで、兄ちゃんのおなかが鳴った！', 'もうすぐ、夜だなあ',
                 o('おふろ屋さんへ', 'いいお湯だった！ふかふかの手ぬぐいを、もらった！', 'towel', 'ふかふかの手ぬぐい', prop='grandma'),
                 o('おかし屋さんへ', 'なつかしいおかしが、いっぱい！まんじゅうを、二つえらんだ！', 'manju', '二つのまんじゅう'), 'onsen', [], 'tired', 'evening'),
    'meet1': two('重そうな荷物！', 'おばあちゃんが、荷物をかかえて、ふうふう！', 'ぼくが、手伝うよ！',
                 o('荷物を運ぶ', '助かったよ、ありがとう！お礼に、みかんをもらった！', 'mikan', 'あまいみかん', prop='grandma'),
                 o('手を引いて歩く', 'ゆっくり、ゆっくり。お礼に、手あみのぼうしをもらった！', 'hat', '手あみのぼうし', prop='grandma'), None, ['grandma']),
    'meet2': two('郵便屋さんの落とし物', '郵便屋さんが、手紙を落として行った！', 'たいへん！とどけなくちゃ！',
                 o('走って追いかける', 'まにあった！お礼に、きれいな便せんをくれた！', 'letter', 'きれいな便せん', prop='staff'),
                 o('大きな声でよぶ', 'わおーん！気づいてくれた！お礼は、ぴかぴかのバッジ！', 'medal', 'ぴかぴかのバッジ', prop='staff'), None, ['staff'], 'surp'),
    'meet3': two('いっしょに遊ぼう！', '男の子が、いっしょに遊ぼうって！', 'ちょっとだけ、だよ！',
                 o('ボールで遊ぶ', '思いっきり走った！弟と遊んでって、ボールをくれた！', 'ball', '青いボール', prop='kid'),
                 o('しゃぼん玉で遊ぶ', 'ふわふわ、きらきら！しゃぼん玉のびんを、くれたよ！', 'bubbles', 'しゃぼん玉', prop='kid'), None, ['kid'], 'happy'),
    'meet4': two('道ばたの、やおやさん', '道ばたに、小さなやおやさん！', '人手が、足りないみたいだぞ',
                 o('店番を手伝う', 'いらっしゃいませ！お礼に、大きなにんじんをもらった！', 'carrot', '大きなにんじん', prop='farmer'),
                 o('やさいを運ぶ', 'よいしょ、よいしょ！お礼に、おべんとうをもらった！', 'bento', 'やおやさんのおべんとう', prop='farmer'), None, ['farmer']),
}

# Presents in the events that are older than this file: event and answer -> present
KEEPSAKE = {'snowmanA': ('yukiph', '雪だるまの写真'), 'spaB': ('manju', '温泉まんじゅう'), 'sakuraA': ('petal', '桜の花びら'),
            'momijiB': ('leaf', 'おそろいのもみじ'), 'tanukiB': ('leaf', '葉っぱのお守り'), 'rabbitA': ('carrot', 'ウサギのにんじん')}

t_ = lambda label, end, by='train', *gift, **k: (label, end, dict(by=by, gift=gift or None, **k))
STATION = {  # travel questions by train
    'go1': two('列車が来た！', '駅に、南へ行く列車が入ってきた！', 'どこに、すわろうかな',
               t_('いちばん前の車両', 'いちばん前は、とくとう席！線路のむこうに、南の空！'),
               t_('窓ぎわの席', '流れるけしきを見ていたら、もう、次のまち！'), 'station', ['staff']),
    'go2': two('列車？バス？', '駅の前に、列車とバスがならんでいる！', 'どっちも、南へ行くんだって！',
               t_('列車で、がたんごとん', 'がたん、ごとん！心地よくゆれて、ぐっと南へ！'),
               t_('バスで、のんびり', 'バスは、のんびり、ゆらゆら。ぐっと南へ！', 'bus'), 'station', ['bus']),
    'go3': two('何時の列車に乗る？', '駅の時こく表を、兄ちゃんが見ている！', '朝かな？夕がたかな？',
               t_('朝いちばんの列車', '朝日の中を、しゅっぱつ！まどの外が、きらきらだ！', sky='morning'),
               t_('夕やけの列車', '夕やけの中を、がたん、ごとん。空が、まっかだ！', sky='evening'), 'station', ['staff']),
    'go4': two('列車で、何をする？', '列車が、ゆっくり走りだした！', '次のまちまで、長いぞ！',
               t_('駅のおべんとうを買う', 'おべんとうを、二つ買った！一つは、弟の分！', 'train', 'bento', '駅のおべんとう'),
               t_('旅の人とおしゃべり', 'となりの席のおばあちゃんが、あめ玉をくれた！', 'train', 'candy', '旅のあめ玉'), 'station', ['grandma'], 'happy'),
}
ROAD = {  # travel questions by road
    'go5': two('トラックのおじさん', 'りんごを運ぶおじさんが、乗せてくれるって！', 'やったあ！よろしくね！',
               t_('いっしょに歌う', 'おじさんと、大合唱！歌っていたら、もう、次のまち！', 'truck'),
               t_('地図の係をする', '次を、右です！地図の係も、大かつやく！', 'truck'), None, ['truck', 'farmer'], 'happy'),
    'go6': two('バス？トラック？', 'バスとトラックが、いっしょに止まってくれた！', 'えっ、二つも？',
               t_('バスに乗る', '大きなバスで、びゅーん！まどの外を、山が流れていく！', 'bus'),
               t_('トラックに乗る', 'りんごの香りと、いっしょに出発！ぐっと南へ！', 'truck'), None, ['bus'], 'surp'),
    'go7': two('バスが来たぞ！', '南へ行くバスが、止まってくれた！', 'どの席に、しようかな',
               t_('いちばん後ろの席', 'いちばん後ろは、広びろ！まちに手をふって、南へ！', 'bus'),
               t_('いちばん前の席', 'いちばん前は、道がよく見える！弟のいる、南へ！', 'bus'), None, ['bus']),
}
SEA = {
    'ship1': two('海だ！この先は船！', '海に着いた！ここからは、船の旅だ！', '海のむこうに、弟がいるんだ！',
                 t_('デッキで海を見る', '船で海をわたった！潮風のむこうに、弟が待ってる！', 'ship'),
                 t_('船の中でひと休み', '船でぐっすり。目がさめたら、海をわたっていた！', 'ship'), 'port', ['ship']),
    'ship2': two('船長さんに会った！', '船の上で、船長さんに会った！', 'かっこいいぼうしだなあ',
                 t_('船長さんを手伝う', 'よーそろー！お礼に、船のバッジをもらった！', 'ship', 'medal', '船のバッジ'),
                 t_('イルカをさがす', 'いた！イルカがジャンプ！写真も、ばっちり！', 'ship', 'iruka', 'イルカの写真'), 'port', ['ship', 'fisher']),
    'ship3': two('船の、夜がきた', '船の上に、夜がきた！', '弟も、同じ空を見てるかな',
                 t_('星をながめる', '海の上は、星がいっぱい！星のかざりを、作ったよ！', 'ship', 'star', '海の星のかざり'),
                 t_('船の人と歌う', '船の人と、大合唱！小さな貝の笛を、もらった！', 'ship', 'shell', '貝の笛'), 'port', ['ship'], 'miss', 'night'),
    'ship4': two('島が、見えてきた！', '波のむこうに、島が見えてきた！', 'あの島のむこうかな！',
                 t_('船の先頭へ行く', '風が、びゅーん！弟のにおいが、するかも！', 'ship'),
                 t_('弟へ手紙を書く', 'もうすぐ行くよ！気持ちをこめて、手紙を書いた！', 'ship', 'letter', '兄ちゃんの手紙'), 'port', ['ship'], 'happy'),
}
BAG = ['弟へのおみやげが、またふえたぞ！', '弟、よろこぶかな！', 'かばんに、大事にしまったよ！']
NEWS = ['今日から、旅が、もっと楽しくなるよ！', 'AでもBでも、進むきょりは同じ！好きなほうを、選んでね！', '選んだおみやげは、再会の日に、弟へわたすんだ！']
OPEN = [('ani', 'happy', 'これ、ぜんぶ、おまえへのおみやげだ！'), ('oto', 'happy', 'わあ！こんなに！ぜんぶ、宝物にするね！')]


# The younger brother calls for help. The elder one looks into his bag, takes it to the post office, and it arrives.
# id: headline, what the little one calls, which presents help, his thanks
NEEDS = {
    'hungry': ('おなかすいたよお！', '兄ちゃーん、おなかすいたよお……', 'milk mochi ikameshi apple senbei biscuit bread candy mikan carrot bento manju butter', 'もぐもぐ……おいしい！兄ちゃん、ありがとう！'),
    'cold': ('さむいよお！', '兄ちゃーん、夜の風が、さむいよお……', 'muffler hat towel', 'わあ、あったかい！兄ちゃん、ありがとう！'),
    'lonely': ('さびしいよお！', '兄ちゃーん、ひとりは、さびしいよお……', 'photo card yakei iruka yukiph letter squid woodbear', '兄ちゃんが、そばにいるみたい！ありがとう！'),
    'bored': ('たいくつだよお！', '兄ちゃーん、することがなくて、たいくつだよお……', 'ball bubbles plane origami book woodhorse sled', 'わーい、楽しい！兄ちゃん、ありがとう！'),
    'dark': ('くらくて、こわいよお！', '兄ちゃーん、くらくて、こわいよお……', 'lamp lantern star charm crabcharm suzu bell', 'もう、こわくないよ！兄ちゃん、ありがとう！'),
}
CALLED = '南の島の弟から、声がとどいた！'
PANIC = 'えっ、たいへんだ！ど、どうしよう！'
IDEA = 'そうだ！かばんの中に、何かあるかも！'
FOUND = 'あった！これなら、ぴったりだ！'
POST = '郵便局へ、ダッシュ！これを、弟にとどけてください！'
CARRY = '兄ちゃんの荷物は、海をこえて、南の島へ！'
RELIEF = 'よかったあ……。ほっとしたよ！'
WITH = ('手紙もそえて送る', '似顔絵もそえて送る')  # when only one thing fits
SOS_EVERY, SOS_FROM = 6, 6  # days


def call(bag, past, r):
    """The question of a day on which the little brother needs something, or None when nothing in the bag would help."""
    fit = {}
    for k, (_, _, pics, _) in NEEDS.items():
        d = {b['name']: b for b in bag if b['pic'] in pics.split()}
        if d:
            fit[k] = list(d.values())
    if not fit:
        return None
    asked = [q['id'][4:] for q in past if q['kind'] == 'sos']
    two_ = [k for k in fit if len(fit[k]) > 1 and k not in asked[-2:]]  # better when there is something to choose
    some = two_ or [k for k in fit if k not in asked[-2:]] or list(fit)
    last = {k: max([i for i, a in enumerate(asked) if a == k] or [-1]) for k in some}
    k = r.choice([k for k in some if last[k] == min(last.values())])
    head, say, _, thanks = NEEDS[k]
    if len(fit[k]) > 1:
        c = r.sample(fit[k], 2)
        A, B = (dict(side(b['name'] + 'を送る', thanks), send=b['n'], pic=b['pic']) for b in c)
    else:
        b = fit[k][0]
        A, B = (dict(side(w, thanks), send=b['n'], pic=b['pic']) for w in WITH)
    return dict(id='sos ' + k, kind='sos', go=WALK, bg='tropic', props=[], head=head, tell=CALLED, say=say, mood='surp', sky=None, safe='A', A=A, B=B)


def sendable():
    pics = ' '.join(v[2] for v in NEEDS.values()).split()
    g = [q[c]['gift'] for d in (LOCAL, ANY, STATION, ROAD, SEA) for q in d.values() for c in 'AB'] + list(KEEPSAKE.values())
    return list(dict.fromkeys(x[1] for x in g if x and x[0] in pics))


def spoken():
    yield from [('nar', '', CALLED), ('ani', 'surp', PANIC), ('ani', 'happy', IDEA), ('ani', 'happy', FOUND), ('ani', 'happy', POST), ('nar', '', CARRY), ('ani', 'happy', RELIEF)]
    for _, say, _, thanks in NEEDS.values():
        yield from [('oto', 'sad', say), ('oto', 'happy', thanks)]
    for s in [n + 'を送る' for n in sendable()] + list(WITH):
        yield from [('nar', '', f'{k}、{s}！') for k in 'AB']
    for q in [*LOCAL.values(), *ANY.values(), *STATION.values(), *ROAD.values(), *SEA.values()]:
        yield from [('nar', '', q['tell']), ('ani', q['mood'], q['say'])]
        for k in 'AB':
            yield from [('nar', '', q[k]['end']), ('nar', '', f"{k}、{q[k]['label']}！")]
    yield from [('ani', 'happy', t) for t in BAG]
    yield from [('nar', '', t) for t in NEWS[:2]]
    yield 'ani', 'happy', NEWS[2]
    yield from OPEN
