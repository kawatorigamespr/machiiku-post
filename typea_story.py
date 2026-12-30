"""What happens on the way: situations, answers and spoken lines. Texts are Japanese, everything else is plain data.

Each video tells how yesterday's situation ended (the answer chosen by the comments, helped by the cheers), then
shows a new one and asks A or B. Nothing here is advice about real animals or real weather; it is a story.
"""
import copy
import typea_places as P
import typea_trip as trip
from typea_core import HUNGRY, dice

NORTH, TOHOKU = {'北海道'}, {'青森県', '岩手県', '宮城県', '秋田県', '山形県', '福島県'}
KANTO = {'茨城県', '栃木県', '群馬県', '埼玉県', '千葉県', '東京都', '神奈川県'}
CHUBU = {'新潟県', '富山県', '石川県', '福井県', '山梨県', '長野県', '岐阜県', '静岡県', '愛知県', '三重県'}
KANSAI = {'滋賀県', '京都府', '大阪府', '兵庫県', '奈良県', '和歌山県'}
CHUGOKU = {'鳥取県', '島根県', '岡山県', '広島県', '山口県'}
KYUSHU = {'福岡県', '佐賀県', '長崎県', '熊本県', '大分県', '宮崎県', '鹿児島県'}
SOUTH = {'沖縄県'}
HONSHU = TOHOKU | KANTO | CHUBU | KANSAI | CHUGOKU
MAIN = NORTH | HONSHU | KYUSHU
ALL = MAIN | SOUTH
CITIES = {'旭川市', '札幌市', '函館市', '青森市', '八戸市', '盛岡市', '仙台市', '福島市', '郡山市', '宇都宮市', 'さいたま市',
          '横浜市', '川崎市', '静岡市', '浜松市', '名古屋市', '岐阜市', '京都市', '大阪市', '神戸市', '姫路市', '岡山市',
          '福山市', '広島市', '北九州市', '福岡市', '熊本市', '鹿児島市', '那覇市'}
YEAR = set(range(1, 13))
WINTER, SPRING, SUMMER, AUTUMN = {12, 1, 2, 3}, {3, 4, 5}, {6, 7, 8, 9}, {9, 10, 11}

# id: where, months, background, props, headline, narrator, brother, A label, how A went, B label, how B went, safer, weight
# In "how it went" the line is spoken by the narrator. {} never appears: every line is recorded beforehand.
E = {}


def ev(id, where, months, bg, props, head, tell, say, a, a_end, b, b_end, safe, a_prop=None, b_prop=None, need=1.0, mood='surp'):
    E[id] = dict(where=where, months=months, bg=bg, props=props, head=head, tell=tell, say=say, safe=safe, need=need, mood=mood,
                 A=dict(label=a, end=a_end, prop=a_prop, by=None), B=dict(label=b, end=b_end, prop=b_prop, by=None))


ev('bear', NORTH | (HONSHU - {'千葉県', '茨城県'}), {4, 5, 6, 7, 8, 9, 10, 11}, 'forest', ['bear'], 'クマが出た！？', '森の中で、クマとばったり！',
   'うわっ！ど、どうしよう！', 'そっと回り道する', 'そーっと、そーっと。遠くの道から、無事に通りぬけた！',
   '係の人に来てもらう', '係の人が来てくれて、クマは山へ帰っていった！', 'A', None, 'ranger', 1.3)
ev('bear_sleep', NORTH | TOHOKU, WINTER, 'snow', ['bear'], 'ねむそうなクマ！？', '雪の森に、ねぼけたクマがあらわれた！',
   'お、起こしちゃった……？', 'そっと回り道する', '足音をしのばせて、ぶじに通りぬけた！',
   '係の人に来てもらう', '係の人が来てくれて、クマはまた、ねむりについた！', 'A', None, 'ranger', 1.3)
ev('fox', NORTH, YEAR, 'snow', ['fox'], 'キツネの道あんない', '雪の中から、キツネがひょっこり！',
   'きみ、このへんの道にくわしいの？', 'キツネについていく', 'キツネの近道は、ほんとうに近かった！',
   '地図のとおりに進む', '地図を見ながら、まよわず進めた！', 'B', 'fox', None, .8, 'look')
ev('blizzard', NORTH | TOHOKU, WINTER, 'snow', [], '前が見えない！', 'とつぜん、雪がはげしくなってきた！',
   'さむいけど、弟が待ってるんだ！', '小屋で休む', '小屋であたたまって、元気いっぱいで出発！',
   'ゆっくり進む', '一歩ずつ、ゆっくり。雪の道をぬけた！', 'A', 'camp', None, 1.2)
ev('snowman', NORTH | TOHOKU, WINTER, 'snow', ['snowman'], '道のまん中に、だれかいる！', '道のまん中に、大きな雪だるま！',
   'びっくりした。人かと思ったよ', '雪だるまと写真をとる', '弟に見せる写真が、また一枚ふえた！',
   'となりにもう一つ作る', '雪だるまの兄弟ができた！会いたくなっちゃうな。', 'A', 'snowman', 'snowman', .6, 'look')
ev('crane', NORTH, WINTER | {4, 10, 11}, 'snow', ['crane'], 'ツルのダンス！', '雪原で、ツルがダンスをしている！',
   'きれいだなあ。弟にも見せたい', 'いっしょにおどる', 'ツルと一緒に、くるくるダンス！心がぽかぽかになった！',
   '静かに見まもる', '静かに見まもったら、ツルがおじぎをしてくれた！', 'B', 'crane', 'crane', .6, 'happy')
ev('rain', ALL, {4, 5, 6, 7, 8, 9, 10, 11}, 'field', [], 'どしゃぶりの雨！', '空がまっ黒！どしゃぶりの雨がふってきた！',
   'うわあ、びしょびしょだ！', '雨やどりする', '雨やどりしていたら、空に大きな虹がかかった！',
   'カッパを借りて進む', '親切な人がカッパを貸してくれた！へっちゃらだ！', 'A', None, 'grandma', 1.0)
ev('wind', ALL, YEAR, 'coast', [], '風が強くて進めない！', '海から、ものすごい風がふいてきた！',
   'ま、前に、進めないーっ！', '岩かげで風を待つ', '風がやんだ！今のうちに、ダッシュ！',
   '低くなって歩く', '体を低くして、じりじり前進！やるね、兄ちゃん！', 'A', 'rocks', None, 1.0, 'tired')
ev('bridge', ALL, YEAR, 'forest', ['barrier'], '橋がわたれない！', 'この先の橋が、工事で通れない！',
   'えーっ、弟は、あっちなのに！', '別の橋をさがす', '少し遠回りして、赤い橋を見つけた！',
   '工事の人に聞く', '工事の人が、安全な道を教えてくれた！', 'B', 'bridge', 'staff', 1.1)
ev('river', MAIN, YEAR, 'field', ['river'], '川だ！橋がない！', '目の前に、つめたそうな川が！',
   'どうやって、わたろうかな', '飛び石をわたる', 'ぴょん、ぴょん、ぴょん！着地も、ばっちり！',
   '橋までもどる', '橋をわたって、ぬれずに、向こう岸へ！', 'B', 'river', 'bridge', 1.1, 'look')
ev('tree', MAIN, YEAR, 'forest', ['tree_down'], '木がたおれてる！', '大きな木が、道をふさいでいる！',
   'ぼくの力じゃ、びくともしないよ', '下をくぐる', 'しっぽをたたんで、するり！通りぬけ成功！',
   'みんなを呼ぶ', '森の仲間が集まって、よいしょ、よいしょ！道があいた！', 'B', None, 'boar', 1.1)
ev('rocks', ALL, YEAR, 'volcano', ['rocks'], '岩の道だ！', '道に、大きな岩がごろごろ！',
   'アスレチックみたいだなあ', 'よじのぼる', 'てっぺんから見たけしきは、最高だった！',
   '横の小道を行く', '横の小道で、お花畑を見つけた！', 'B', 'rocks', 'sun', 1.1, 'look')
ev('onigiri', MAIN, YEAR, 'field', ['grandma', 'onigiri'], 'おなかがすいた……', 'ぐーっ。おなかが、大きな音をたてた！',
   'いいにおいがするぞ？', 'おにぎりをもらう', 'おばあちゃんのおにぎりは、あったかい味がした！',
   'お手伝いしてからもらう', '畑のお手伝いのあとのおにぎりは、世界一おいしい！', 'A', 'onigiri', 'onigiri', .6, 'happy')
ev('tanuki', HONSHU | KYUSHU, YEAR, 'forest', ['tanuki'], 'タヌキがついてくる', 'うしろから、タヌキがついてくる！',
   'きみも、だれかに会いに行くの？', 'いっしょに歩く', 'タヌキと歌いながら、楽しく歩いた！',
   'おやつを分ける', 'おやつのお礼に、葉っぱのお守りをくれた！', 'A', 'tanuki', 'tanuki', .6, 'look')
ev('deer', NORTH | HONSHU | {'鹿児島県'}, YEAR, 'forest', ['deer'], 'シカにとおせんぼ！', '道のまん中で、シカがこっちを見ている！',
   'あのう、通してもらえますか？', 'ていねいにおじぎする', 'シカも、ぺこり。にこにこで通してくれた！',
   '通るまで待つ', 'のんびり待って、仲よくすれちがった！', 'B', 'deer', 'deer', .8, 'look')
ev('monkey', HONSHU - {'茨城県'} | {'鹿児島県', '宮崎県', '大分県'}, YEAR, 'onsen', ['monkey'], 'サルにスカーフを取られた！', '木の上のサルが、スカーフをひょいっ！',
   'あーっ！弟とおそろいのスカーフが！', 'まねっこで気を引く', 'まねっこ勝負に勝った！スカーフが、もどってきた！',
   'おもちゃと交換する', 'どんぐりのコマと交換成立！サルも大よろこび！', 'B', 'monkey', 'monkey', 1.1)
ev('boar', HONSHU | KYUSHU, YEAR, 'forest', ['boar'], 'イノシシが走ってくる！', 'どどどどっ！イノシシが走ってくる！',
   'わわわ、こっちに来る！', '高い所へ避難する', '安全な高い所から見ていたら、行ってしまった。ほっ。',
   '道をゆずる', '道をゆずったら、ありがとうって顔をしてた！', 'A', 'rocks', 'boar', 1.2)
ev('spa', TOHOKU | KANTO | CHUBU | KYUSHU, YEAR, 'onsen', ['spa'], '温泉を見つけた！', '湯気がもくもく。温泉のまちに着いた！',
   '足が、つかれたなあ', '足湯で休む', '足湯で、つかれがすーっと消えた！',
   '温泉まんじゅうを買う', 'おまんじゅうを一つ、弟のおみやげにした！', 'A', 'spa', 'grandma', .6, 'tired')
ev('city', HONSHU | {'福岡県', '熊本県', '鹿児島県'}, YEAR, 'city', ['kid'], '大きなまちで迷子！', 'ビルがいっぱい！道がわからない！',
   'あれ？さっきも、ここを通ったような', '駅の人に聞く', '駅の人が、地図を書いてくれた！',
   '空のにおいをたどる', '南のにおいをくんくん。ちゃんと大通りに出た！', 'A', 'staff', None, 1.0, 'look')
ev('kid', ALL, YEAR, 'city', ['kid'], '泣いている子がいる', '公園で、男の子が泣いている。',
   'どうしたの？弟も、よく泣いてたな', 'いっしょにお母さんをさがす', 'お母さんが見つかった！ありがとうって、なでてくれた！',
   'おもしろい顔をする', '男の子が、わらった！兄ちゃんは、笑わせるのも上手！', 'A', 'kid', 'kid', .8, 'look')
ev('cat', ALL, YEAR, 'port', ['cat'], '旅するネコ', '港で、旅をしているネコに出会った！',
   'きみは、どこから来たの？', '旅の話を聞く', 'ネコは、南の海の話をしてくれた！',
   '弟への手紙をたのむ', 'ネコが、手紙をとどけてくれるって！', 'A', 'cat', 'cat', .6, 'look')
ev('gull', ALL, YEAR, 'coast', ['gull'], 'カモメのおねがい', 'カモメが、帽子を落として困っている！',
   'ぼくが取ってきてあげる！', '木の枝で取る', '枝を使って、帽子をゲット！カモメが大よろこび！',
   '波が引くのを待つ', '波が引いた！安全に、帽子をひろえた！', 'B', 'gull', 'gull', .9, 'happy')
ev('duck', ALL, SPRING | {6}, 'field', ['duck'], 'アヒルの行列！', 'アヒルのひなが、一羽だけ、はぐれてしまった！',
   'いっしょに行こう。ぼくも兄ちゃんだから', '背中にのせる', 'ひなを背中にのせて、家族のところへ！',
   '声をかけて歩く', 'がー、がー！鳴きまねで、お母さんが気づいた！', 'B', 'duck', 'duck', .8, 'happy')
ev('sakura', HONSHU | KYUSHU, {3, 4}, 'field', ['sakura'], '桜がまんかい！', 'わあ、桜がまんかい！',
   '弟と、お花見したいなあ', '花びらを持っていく', '花びらを一枚、スカーフにはさんだ！',
   '写真をとる', '桜といっしょに、はい、チーズ！', 'A', 'sakura', 'sakura', .5, 'happy')
ev('sunflower', MAIN, {7, 8}, 'field', ['sun'], 'ひまわりの迷路！', 'ひまわり畑が、迷路になっている！',
   '前が見えないよう！', 'ジャンプで出口をさがす', 'ぴょーん！見えた、出口だ！',
   '太陽の方へ進む', '太陽を目印に、すいすいゴール！', 'B', 'sun', 'sun', .9, 'look')
ev('momiji', NORTH | HONSHU, AUTUMN, 'onsen', ['momiji'], 'もみじのトンネル', '赤いもみじのトンネルだ！',
   '落ち葉が、ふかふかだよ', '落ち葉にダイブ', 'ふっかふか！元気がもどってきた！',
   'きれいな葉をさがす', '弟とおそろいの、まっ赤な葉を二枚見つけた！', 'B', 'momiji', 'momiji', .5, 'happy')
ev('volcano', {'鹿児島県', '熊本県', '宮崎県', '大分県', '長崎県'}, YEAR, 'volcano', [], '山がもくもく！', '遠くの山から、煙がもくもく！',
   'すごい。地面が、あったかいね', '遠くからながめる', '安全な場所から見る山は、とってもかっこよかった！',
   'まちの人に聞く', 'まちの人が、安全な道を教えてくれた！', 'A', None, 'farmer', 1.0, 'look')
ev('horse', {'鹿児島県', '宮崎県', '熊本県', '長崎県', '北海道', '青森県'}, YEAR, 'field', ['horse'], '足のはやい友だち', '草原で、馬がかけっこをしている！',
   'ぼくだって、足には自信があるよ！', 'かけっこする', '負けたけど、友だちになれた！',
   'ならんで歩く', '馬とならんで、のんびり散歩。風が気持ちいい！', 'B', 'horse', 'horse', .7, 'happy')
ev('crab', ALL, YEAR, 'coast', ['crab'], 'カニのしょうぶ！', '砂浜で、カニがはさみをふりあげた！',
   'え、ぼくと勝負するの？', 'じゃんけんする', 'カニはチョキしか出せない！グーで勝ち！',
   'よこ歩きで勝負', 'よこ歩き勝負は、カニの勝ち！さすがだね！', 'A', 'crab', 'crab', .8, 'look')
ev('turtle', SOUTH | {'鹿児島県', '宮崎県'}, YEAR, 'tropic', ['turtle'], 'ウミガメに会った！', '白い砂浜で、大きなウミガメに会った！',
   '弟のこと、知ってる？', '弟のことを聞く', '弟は今日も、北の空を見ていたって！',
   '静かに見送る', 'ウミガメは、ゆっくり海へ帰っていった。またね！', 'B', 'turtle', 'turtle', .5, 'look')
ev('camp', MAIN, YEAR, 'forest', ['camp'], '夜の森で……', '夜になった。森は、まっくらだ。',
   '弟も、同じ星を見てるかな', '星を見てねる', '流れ星に、早く会えますようにって、おねがいした！',
   'たき火の番をする', 'たき火の火を見ながら、弟との思い出を話した。', 'A', None, 'camp', .6, 'miss')
ev('paw', ALL, YEAR, 'field', [], '足が、いたい……', 'たくさん歩いて、足がへとへと。',
   'ちょっとだけ、休んでもいいかな', 'ひるねする', 'ぐっすりねむって、元気がもどった！',
   'マッサージしてもらう', '親切なおばあちゃんが、足をもんでくれた！', 'A', None, 'grandma', .9, 'tired')
ev('festival', HONSHU | KYUSHU, {7, 8, 9, 10}, 'city', ['kid'], 'お祭りだ！', 'どんどん、ひゃらら！まちはお祭りだ！',
   'わあ、楽しそう！', 'おみこしをかつぐ', 'わっしょい、わっしょい！まちの人気者になった！',
   'たいこをたたく', 'どん、どん！弟にもとどけ、この音！', 'A', 'kid', 'farmer', .6, 'happy')
ev('fog', ALL, YEAR, 'coast', [], 'きりで、まっ白！', 'きりが出て、あたりは、まっ白！',
   'どっちが南だろう？', '灯台の光をめざす', '灯台の光が、道を教えてくれた！',
   'きりが晴れるのを待つ', 'きりが晴れたら、目の前は、きらきらの海！', 'B', None, None, 1.0, 'look')
ev('fisher', ALL, YEAR, 'port', ['fisher'], '漁師さんのおねがい', '漁師さんが、重い網に困っている！',
   'ぼくも、ひっぱるよ！', 'いっしょに引く', 'せーの、よいしょ！大漁だ！',
   '仲間を呼ぶ', 'カモメもネコも集まって、みんなで引っぱった！', 'A', 'fisher', 'cat', .8, 'happy')
ev('rabbit', NORTH | HONSHU, YEAR, 'snow', ['rabbit'], 'ウサギのわすれもの', 'ウサギが、かごをわすれて行っちゃった！',
   'まって、わすれものだよ！', '走って追いかける', '追いついた！お礼に、にんじんをもらった！',
   'ここで待つ', '待っていたら、もどってきた！うれしそう！', 'A', 'rabbit', 'rabbit', .7, 'happy')

RIDES = {  # travel questions: how he goes on. "by" moves him to the next station and is booked as a ride.
    'train': dict(bg='station', props=['staff'], head='駅に着いた！', tell='駅に着いた！電車なら、ぐっと弟に近づける！',
                  say='電車にするか、歩いていくか……', mood='look', safe='A',
                  A=dict(label='電車に乗る', end='電車に乗って、がたん、ごとん！弟に、ぐっと近づいた！', prop='train', by='train'),
                  B=dict(label='歩いて進む', end='自分の足で、一歩ずつ！景色も楽しみながら進んだ！', prop=None, by=None)),
    'bus': dict(bg=None, props=['bus'], head='バスが来た！', tell='南へ行くバスが、止まってくれた！',
                say='バスに乗っても、いいのかな？', mood='look', safe='A',
                A=dict(label='バスに乗る', end='バスにゆられて、びゅーん！弟に、ぐっと近づいた！', prop='bus', by='bus'),
                B=dict(label='歩いて進む', end='自分の足で、一歩ずつ！景色も楽しみながら進んだ！', prop=None, by=None)),
    'truck': dict(bg=None, props=['truck', 'farmer'], head='トラックのおじさん', tell='りんごを運ぶおじさんが、声をかけてくれた！',
                  say='南まで、乗せてくれるの？', mood='happy', safe='A',
                  A=dict(label='乗せてもらう', end='りんごの香りといっしょに、ぶぶーん！ぐっと南へ！', prop='truck', by='truck'),
                  B=dict(label='お礼を言って歩く', end='おじさんに手をふって、元気に歩きだした！', prop=None, by=None)),
}
SHIP = dict(bg='port', props=['ship'], head='海だ！この先は船！', tell='海に着いた！ここからは、船の旅だ！',
            say='海のむこうに、弟がいるんだ！', mood='look', safe='A',
            A=dict(label='デッキで海を見る', end='船で海をわたった！潮風のむこうに、弟が待ってる！', prop='ship', by='ship'),
            B=dict(label='船の中でひと休み', end='船でぐっすり。目がさめたら、海をわたっていた！', prop='ship', by='ship'))

GRADES = {  # result of an event: how it is called and what the narrator adds
    'great': ('大成功！', ['みんなの応援パワーで、大成功！', '応援が力になった！大成功！']),
    'good': ('成功！', ['無事に、のりこえた！', 'よし、うまくいった！']),
    'hard': ('苦戦したけど、クリア！', ['時間はかかったけど、なんとかクリア！', 'ちょっと苦戦！でも、あきらめなかった！']),
    'detour': ('回り道で前進！', ['少し回り道をして、安全に進んだ！', '急がば回れ！安全な道を選んだ！']),
    'help': ('助けてもらった！', ['そこへ、心強い助っ人が来てくれた！', '一人じゃない。助けてくれる人がいた！']),
}
HELPERS = ['grandma', 'farmer', 'kid', 'fisher', 'ranger']

HOOKS = {
    'near': '再会は、もうすぐ！', 'first': '兄弟犬は、会えるのか？', 'none': '兄ちゃんを、助けて！',
}
ANI_END = {
    'far': ['待ってろよ。兄ちゃんが、必ず行くからな！', '遠いけど、兄ちゃんはあきらめないぞ！', '今日も一歩、弟に近づいたぞ！', '弟に会えるまで、歩きつづけるよ！'],
    'mid': ['弟のにおいが、近くなった気がする！', 'ここまで来られたのは、みんなのおかげだ！', '半分をこえたぞ！待ってろよ！'],
    'near': ['もうすぐだ！もうすぐ会えるぞ！', '弟の声が、聞こえる気がする！'],
}
OTO_END = {
    'far': ['兄ちゃん、早く会いたいよ……', '兄ちゃん、いま、どこにいるの……？', '兄ちゃん、ぼく、待ってるからね……', '夜になると、さみしいんだ……'],
    'mid': ['兄ちゃん、だんだん近くなってる！', 'ぼく、ここで、ずっと待ってるよ！', '兄ちゃんに会ったら、いっぱい話すんだ！'],
    'near': ['兄ちゃん、もうすぐだね！', 'ドキドキして、ねむれないよ！'],
}
CALL = ['いいねで、兄ちゃんが十メートル！再投稿で、ごはんをあげてね！',
        'きみのいいねと再投稿が、二匹をつなぐ！',
        '弟に、会わせてあげよう！']
ASK = '次は、どうする？コメント欄の、AかBに、ハートを押してね！'
INTRO = ['日本のいちばん北と、いちばん南。', '遠くはなれた、兄弟の犬がいました。', 'これは、みんなの応援で、二匹を会わせる物語。',
         'ぼくは兄ちゃん！北海道の宗谷岬から、弟に会いに行くんだ！', '兄ちゃん……ぼく、日本のいちばん南の島で、待ってるよ……',
         'いいね一つで、兄ちゃんが十メートル進む！', '再投稿一つで、ごはんが一杯！スタミナ回復！', 'でも、歩くと、おなかがすくんだよなあ……',
         'コメントで、旅の進み方も決められる！']
REUNION = ['あれは……まさか……！', '兄ちゃん……？兄ちゃんだ！', '弟ー！', '兄ちゃーん！', 'やっと、やっと会えたね！', 'ずっと、待っててくれたんだな。ありがとう。',
           'みんなが、ここまで連れてきてくれたんだ！', 'みんな、ありがとう！', '日本のはしから、はしまで。兄ちゃんの旅は、これで、おしまい。',
           '応援してくれた、すべての人へ。ほんとうに、ありがとうございました！']


def likes_line(n):
    if n == 0:
        return 'いいねは、まだゼロ。でも、あきらめないぞ！'
    return f'いいね{n}件！{n * 10}メートル進んだぞ！' if n <= 120 else 'いいねが、こんなにたくさん！ぐんぐん進んだぞ！'


def reposts_line(n, stamina=100):
    """The elder brother about his meals. stamina: before the meals."""
    if n == 0:
        return 'おなかがすいて、ふらふらだ……。だれか、ごはんを……' if stamina <= HUNGRY else 'ごはんは、まだゼロ……。でも、まだ歩けるぞ！'
    return f'再投稿{n}件！ごはんがとどいた！もぐもぐ、おいしい！' if n <= 60 else '再投稿が、こんなにたくさん！おなかいっぱいだ！'


def place_line(place):
    return f"いま、{place['town']}にいるよ！" if place['pref'] else 'いま、海の上だよ！'


def stage(route, state):
    left = (state['oto']['s'] - state['ani']['s']) / route.length
    return 'near' if left < .06 else 'mid' if left < .55 else 'far'


def scenery(place, month, r):
    if place['pref'] in SOUTH:
        return r.choice(['tropic', 'tropic', 'coast'])
    if place['town'] in CITIES:
        return 'city'
    if month in WINTER - {3} and place['pref'] in NORTH | TOHOKU:
        return 'snow'
    if place['pref'] in KYUSHU:
        return r.choice(['volcano', 'field', 'coast'])
    return r.choice(['field', 'forest', 'coast'])


def next_situation(route, state, month):
    """The situation shown today. After a travel day come one or two days on foot: first what belongs to the place, then
    a fork, a rest, somebody he meets or an event. The same one does not come again within 25 days."""
    r = dice(state, 'situation')
    s = state['ani']['s']
    place = route.place(s)
    x = route.section(s, 1)
    bg = scenery(place, month, r)
    past = [d['question'] for d in state['days']]
    used = [q['id'] for q in past[-25:]]
    ever = {q['id'] for q in past}

    def new(id, kind, q, **k):
        return {'id': id, 'kind': kind, **q, 'bg': q['bg'] or bg, **k}

    def fresh(d):  # the one that was not seen for the longest time
        last = {k: max([i for i, q in enumerate(past) if q['id'] == k] or [-1]) for k in d}
        return r.choice([k for k in d if last[k] == min(last.values())])
    if x and x['kind'] == 'ship':
        id = 'ship1' if 'ship1' not in used else fresh(P.SEA)
        return new(id, 'ship', P.SEA[id])
    spot = route.spot(s)
    if spot in P.LOCAL and 'local ' + spot not in ever:
        return new('local ' + spot, 'local', P.LOCAL[spot])
    since = next((i for i, q in enumerate(reversed(past)) if q['kind'] == 'ride'), 99)
    called = next((i for i, q in enumerate(reversed(past)) if q['kind'] == 'sos'), 99)
    if len(past) >= P.SOS_FROM and called >= P.SOS_EVERY and since >= 1 and state['oto']['s'] - s > 100_000:
        q = P.call(state.get('bag', []), past, r)
        if q:
            return q
    if place['pref'] not in SOUTH and (since >= 2 or since == 1 and r.random() < .5):
        near = {**P.STATION, **P.ROAD}
        id = fresh(near)
        return new(id, 'ride', near[id])
    wet = month in WINTER and place['pref'] in NORTH | TOHOKU
    any_ = [k for k in P.ANY if k not in used]
    fit = [k for k, e in E.items() if place['pref'] in e['where'] and month in e['months'] and k not in used]
    if wet:  # nothing green while the ground is white
        fit = [k for k in fit if E[k]['bg'] in ('snow', 'port', 'coast', 'onsen', 'city')]
    else:
        fit = [k for k in fit if E[k]['bg'] != 'snow'] or fit
    if place['town'] in CITIES:
        fit = [k for k in fit if E[k]['bg'] in ('city', 'port', 'onsen')] or ([] if any_ else fit)
    if any_ and (not fit or r.random() < .5):
        id = r.choice(any_)
        return new(id, 'any', P.ANY[id])
    if not fit:
        fit = [k for k, e in E.items() if place['pref'] in e['where'] and month in e['months'] and k not in used[-5:]]
    local = [k for k in fit if len(E[k]['where']) < 20]  # what belongs to the region comes more often
    id = r.choice(local if local and r.random() < .6 else sorted(fit))
    q = copy.deepcopy({k: v for k, v in E[id].items() if k not in ('where', 'months')})
    for c in 'AB':
        if id + c in P.KEEPSAKE:
            q[c]['gift'] = list(P.KEEPSAKE[id + c])
    return {'id': id, 'kind': 'event', **q}


def grade(state, question, adopted):
    """Result of yesterday's event from the cheering power (likes + reposts of that day)."""
    if question['kind'] != 'event':
        return None
    r = dice(state, 'grade')
    done = [d for d in state['days'] if d.get('likes') is not None]
    power = done[-1]['likes'] + done[-1]['reposts']
    before = [d['likes'] + d['reposts'] for d in done[:-1]][-7:]
    usual = max(3, sum(before) / len(before) if before else 3)
    need = max(1, round(usual * question['need'] * r.uniform(.8, 1.2)))
    luck = power / need
    if luck >= 1.4:
        g = 'great'
    elif luck >= .8:
        g = 'good'
    elif luck >= .4:
        g = r.choice(['hard', 'detour'])
    else:
        g = r.choice(['help', 'help', 'detour'])
    return {'power': power, 'need': need, 'grade': g, 'title': GRADES[g][0], 'line': r.choice(GRADES[g][1]),
            'helper': r.choice(HELPERS) if g == 'help' else None}


def spoken(route):
    """Every line that can be spoken: (who, feeling, text). The recordings are made from this list."""
    out = [('nar', '', t) for t in INTRO[:3] + INTRO[5:7] + INTRO[8:]] + [('ani', 'tired', INTRO[7]), ('ani', 'happy', INTRO[3]), ('oto', 'sad', INTRO[4])]
    for q in [*E.values(), *RIDES.values(), SHIP]:
        out += [('nar', '', q['tell']), ('ani', q['mood'], q['say'])]
        out += [('nar', '', q[k]['end']) for k in 'AB'] + [('nar', '', f"{k}、{q[k]['label']}！") for k in 'AB']
    out += list(P.spoken()) + list(trip.spoken())
    out += [('nar', '', t) for g in GRADES.values() for t in g[1]] + [('nar', '', t) for t in [*CALL, ASK, *HOOKS.values()]]
    out += [('ani', 'happy', t) for v in ANI_END.values() for t in v]
    out += [('oto', 'sad' if k == 'far' else 'happy', t) for k, v in OTO_END.items() for t in v]
    out += [('ani', 'happy' if n else 'sad', likes_line(n)) for n in range(122)]
    out += [('ani', 'happy', reposts_line(n)) for n in range(62)] + [('ani', 'tired', reposts_line(0, 0))]
    towns = list(dict.fromkeys(place_line({'pref': p, 'town': t}) for _, p, t in route.places))
    out += [('ani', 'happy', t) for t in towns]
    who = ['ani', 'oto', 'ani', 'oto', 'oto', 'ani', 'ani', 'oto', 'nar', 'nar']
    out += [(w, 'happy' if w != 'nar' else '', t) for w, t in zip(who, REUNION)]
    return list(dict.fromkeys(out))
