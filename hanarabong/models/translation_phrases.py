"""Constrain short, context-specific spans of a generated translation."""
import re
from dataclasses import dataclass

from .retrieval import analyzer


@dataclass(frozen=True)
class Rule:
    source: str
    target: str
    witnesses: tuple
    context: str = ''


# Witness IDs refer to the local parallel training index. Some inflected phrases combine
# a lexical example with a separate example of the required tense/register.
END = r'(?=$|[.!?。！？,\s])'
STATEMENT = r'(?=\s*(?:[.!。！]|$))'
QUESTION = r'(?=\s*[?？])'
HARVEST = r'\s+(?:(?:이제|아직|한창)\s+)*(?:(?:헐|잡을|잡는|딸)\s*철|잡[는을아]|채취)'
LIVESTOCK = r'밭일|외양간|목장|송아지|ᄆᆞᆯ'
RULES = {
    'ko': (
        Rule(r'(?<!\w)어두워서' + END, '어두웡', (161577, 67691), r'보이|보여|보지\s*못'),
        Rule(r'(?<!\w)있어' + STATEMENT, '잇어', (35737,), r'에(?:는|도)?\s+있어'),
        Rule(r'(?<!\w)없어' + STATEMENT, '엇어', (1075,), r'에(?:는|도)?\s+없어'),
        Rule(r'(?<!\w)있을까요' + QUESTION, '이시카마씨', (21142, 22623)),
        Rule(r'(?<!\w)누구\s*거예요' + QUESTION, '누게 거마씨', (8936, 41323)),
        Rule(r'(?<!\w)누구(?=\s*거야\s*[?？])', '누게', (8936,)),
        Rule(r'(?<!\w)뜨거우니' + END, '뜨거우난', (127105, 32648), r'식힌|식혀|식히'),
        Rule(r'(?<!\w)물어보려고요' + STATEMENT, '물어보젠예', (40707,)),
        Rule(r'(?<!\w)아무리\s+찾아도' + END, '암만 ᄎᆞᆽ아도', (66635, 18963)),
        Rule(r'(?<!\w)안\s+보여서' + END, '안 보영', (100442,)),
        Rule(r'(?<!\w)열쇠([가는은를도만]?)' + END, r'열쉐\1', (11908, 70061)),
        Rule(r'(?<!\w)닫아(?=\s+줄래\s*[?？])', '더꺼', (20423,), r'문|창'),
        Rule(r'(?<!\w)날아가' + STATEMENT, 'ᄂᆞᆯ아감저', (93738, 119420),
             r'(?:바람|강풍)에\s.+(?:이|가)\s+날아가'),
        Rule(r'(?<!\w)끝났어' + QUESTION, '끗낫어', (77573, 123171)),
        Rule(r'(?<!\w)(도착|출발|예약)했어' + QUESTION, r'\1헷어', (120535, 52368)),
        Rule(r'(?<!\w)(앞|밖|안)이야' + STATEMENT, r'\1이라', (149352, 37118)),
        Rule(r'(?<!\w)열어(?=\s+봐[.!。！]*$)', 'ᄋᆢᆯ아', (83927, 32202), r'문|상자|뚜껑|창'),
        Rule(r'(?<!\w)꺼내\s+써' + STATEMENT, '꺼내 쓰라', (167241, 153953)),
        Rule(r'(?<!\w)담가\s+두세요' + STATEMENT, '담아 둡서', (99817, 86615), r'물에'),
        Rule(r'(?<!\w)둘까요' + QUESTION, '두카마씨', (86615, 11550)),
        Rule(r'(?<!\w)내려놨어요' + STATEMENT, '내려놧어마씨', (62875, 139153)),
        Rule(r'(?<=["”’」』])라고\s+하셨어요' + STATEMENT, '렌 하셧수다', (74781, 78877, 109830)),
        Rule(r'(?<!\w)할머니가(?=\s+["“‘「『])', '할망이', (15624, 86193)),
        Rule(r'(?<!\w)널었어' + STATEMENT, '널엇저', (1551, 126412), r'빨래|수건|옷|보리'),
        Rule(r'(?<!\w)던져\s*줘' + STATEMENT, '데껴 줘', (87823, 108707)),
        Rule(r'(?<!\w)(올라가|내려가|쉬)자' + STATEMENT, r'\1게', (240, 242, 64097)),
        Rule(r'(?<!\w)마시고' + END, '마시고', (143582,), r'(?:물|차|커피)(?:을|를|도)?\s.+자[.!。！]*$'),
        Rule(r'(?<!\w)어떻게\s+재죠' + QUESTION, '어떵 재는 거마씨', (123250, 45155, 41323),
             r'무게|길이|치수'),
        Rule(r'(?<!\w)무게를(?=\s+어떻게\s+재)', '무게를', (59223, 45155)),
        # Spoken questions and requests can now be recovered before phrase lookup.
        Rule(r'(?<!\w)몇\s*시(?:입니까|예요|에요)' + QUESTION, '멧 시마씨', (83283, 64725)),
        Rule(r'(?<!\w)어디예요' + QUESTION, '어디마씨', (98998,)),
        Rule(r'(?<=도 )됩니까' + QUESTION, '뒈마씨', (37521,)),
        Rule(r'(?<=면 )됩니까' + QUESTION, '뒈마씨', (121613, 37521)),
        Rule(r'(?<!\w)(도착|출발|근무|일)합니다' + STATEMENT, r'\1헴수다', (120535, 9997, 145599)),
        Rule(r'(?<!\w)떠났습니다' + STATEMENT, '떠낫수다', (120935, 166201)),
        Rule(r'(?<!\w)무겁네요' + STATEMENT, '무거와예', (61214, 8866),
             r'(?:상자|가방|짐|물건|돌|책)(?:이|가|은|는|도)\s'),
        Rule(r'(?<!\w)알려\s*주세요' + STATEMENT, 'ᄀᆞᆯ아 줍서', (87789, 91256),
             r'시간|일정|방법|이름|번호|장소|소식|주소'),
        Rule(r'(?<!\w)두고\s+왔어요' + STATEMENT, '두고 왓수다', (51294, 126794)),
        Rule(r'(?<!\w)보셨어요' + QUESTION, '보션마씨', (10897, 65431), r'혹시'),
        Rule(r'(?<!\w)알겠습니다(?=\s+(?:하고|라고)\s+(?:대답|답|말))', '알아지쿠다', (95881,)),
        Rule(r'(?<!\w)하고\s+대답했습니다' + STATEMENT, '헹 대답헷수다', (131503, 86438)),
        Rule(r'(?<!\w)잡으세요' + STATEMENT, '잡읍서', (152538,), r'손(?:을|도|만)?\s+잡으세요'),
        Rule(r'(?<!\w)(전화|연락)하겠습니다' + STATEMENT, r'\1허쿠다', (151638,)),
        Rule(r'(?<!\w)옮기겠습니다' + STATEMENT, '옮기쿠다', (85671, 4998)),
        Rule(r'(?<!\w)받을게요' + STATEMENT, '받으쿠다', (33226, 41595, 151638)),
        Rule(r'(?<!\w)기다려\s*주세요' + STATEMENT, '기다려 줍서', (128084, 34669)),
        Rule(r'(?<!\w)걸을까요' + QUESTION, '걸으카마씨', (136641, 163832), r'같이|함께|우리'),
        Rule(r'(?<!\w)그쳤네요' + STATEMENT, '그쳣수다예', (131204, 53295, 94518),
             r'(?:비|눈|바람)(?:가|이|도|는|은)\s'),
        Rule(r'(?<!\w)아이들은' + END, '아이덜은', (72291, 111683), r'(?:으세요|세요|십시오)[.!。！]*$'),
        Rule(r'(?<!\w)자리에(?=\s+앉)', '자리에', (18155, 22374)),
        # Directional 가서 after a destination, including informal omitted spacing/particles.
        Rule(r'(?<!\w)([가-힣]*(?:해변|포구|시장|공원|식당|박물관|도서관|정류장))(?:에\s*|\s*)가서' + END,
             r'\1에 강', (107825, 129578)),
        Rule(r'(?<!\w)가는\s+(?:(?:마지막|첫|다음)\s+)?(?:버스|배|차|기차|전철)(?=(?:에서|에도|에|[가이은는을를도])?(?:\W|$))',
             r'\g<0>', (61017, 86513)),
        Rule(r'(?<!\w)떠나요' + QUESTION, '떠나마씨', (65, 28631, 95034),
             r'몇\s*시에'),
        # Casual intention (-젠?) and joint suggestion (-카 / -카마씨?) have different endings.
        # The witnesses attest the stems and constructions, not every composed question.
        *(Rule(r'(?<!\w)' + source + r'래' + QUESTION, target + '젠', (lexical, 129578))
          for source, target, lexical in [('마실', '마시', 157666), ('들를', '들르', 139902),
                                           ('볼', '보', 129578)]),
        Rule(r'(?<!\w)안\s+마실래요(?=\s*[.。!！])', '안 마시쿠다', (157666, 136593)),
        *(Rule(r'(?<!\w)' + source + r'까요' + QUESTION, target + '카마씨', (lexical, 4605))
          for source, target, lexical in [('만날', '만나', 114137), ('볼', '보', 129578)]),
        Rule(r'(?<!\w)걸을래요' + QUESTION, '걸으카마씨', (136641, 163832), r'같이|함께|우리'),
        Rule(r'(?<!\w)걸을까' + QUESTION, '걸으카', (136641, 168244), r'같이|함께|우리'),
        Rule(r'(?<!\w)나갈까' + QUESTION, '나가카', (76160, 168244)),
        Rule(r'(?<!\w)(그치|잦아들)면' + END, r'\1민', (5411, 2869), r'비[가는도]|바람[이은도]|눈[이은도]'),
        Rule(r'(?<!\w)(산책|구경|운동|청소|공부)도\s+하고' + END, r'\1도 허곡', (157760, 48949)),
        Rule(r'(?<!\w)만나자' + STATEMENT, '만나게', (131503, 242), r'에서|같이|함께|우리'),
        Rule(r'(?<!\w)몇\s*시(?=에\b)', '멧 시', (83283, 111436)),
        Rule(r'(?<!\w)가야\s*해요' + QUESTION, '가야 뒈마씨', (75536, 47417)),
        Rule(r'(?<!\w)주실\s*수\s*있어요' + QUESTION, '주실 수 잇수과', (40510, 86522, 13311)),
        Rule(r'(?<!\w)주시고' + END, '주시곡', (140692, 121102), r'주세요|주십시오'),
        Rule(r'(?<!\w)뜨거우니까' + END, '뜨거우니까', (32648,), r'식혀|식히|불어|식을'),
        Rule(r'(?<!\w)(회[를도는]?)\s*떠(?=\s*주)', r'\1 떠', (38975,)),
        Rule(r'(?<!\w)나눠(?=\s+(?:먹|마[시실신셔셨]))', '갈랑', (160828, 71075)),
        Rule(r'(?<!\w)웃으셨어요' + STATEMENT, '웃으셧수다', (93770, 109830)),
        Rule(r'(?<!\w)기다렸어' + STATEMENT, '기다련', (132271,)),
        Rule(r'(?<!\w)도착했는데' + END, '도착헷는디', (35911, 46649)),
        Rule(r'(?<!\w)닫혔어' + STATEMENT, '닫현', (155334, 88604, 104093), r'(?:문|창)(?:이|은|도)\s'),
        Rule(r'(?<=지 )못했어요' + STATEMENT, '못헷수다', (115212, 132015)),
        Rule(r'(?<!\w)더\s+좋아요' + STATEMENT, '더 좋아마씨', (127856,)),
        Rule(r'(?<!\w)하나씩' + END, 'ᄒᆞ나씩', (55996, 80443)),
        Rule(r'(?<!\w)준다' + STATEMENT, '준다게', (121701,)),
        Rule(r'(?<!\w)사촌([이가은을도]?)' + END, r'사춘\1', (25923, 67911)),
        Rule(r'(?<!\w)못\s*봤어' + STATEMENT, '못 봔', (88041, 72006)),
        Rule(r'(?<!\w)봤어' + STATEMENT, '봣어', (49237,)),
        Rule(r'(?<!\w)보낸(?=\s+(?:영상|편지|사진|문자|소포|선물))', '보낸', (144003, 121507)),
        Rule(r'(?<!\w)제주(?=\s+(?:사진|여행|풍경|관광|사람))', '제주', (114759,)),
        Rule(r'(?<=만 )사고' + END, '사곡', (86152,), r'사지\s*마' + STATEMENT),
        Rule(r'(?<!\w)사지\s*마' + STATEMENT, '사지 말아', (149999, 91228)),
        Rule(r'(?<!\w)고양이(를|가|는|도|만)' + END, r'고냉이\1', (361, 93695)),
        Rule(r'(?<!\w)(맡아|돌봐|잡아|빌려)\s*줄래' + QUESTION, r'\1 줄 수 이서', (112502, 95383)),
        Rule(r'(?<!\w)((?:들어|가져|찾아|돌아|다녀|따라|올라|내려|건너|나)?오)라고\s+하셨어요' + STATEMENT,
             r'\1렌 하션마씨', (72323, 3612, 66466)),
        Rule(r'(?<!\w)하셨어요' + QUESTION, '하션마씨', (3612, 94181)),
        Rule(r'(?<!\w)들어오세요' + STATEMENT, '들어옵서', (9340,), r'(?:선생님|어르신|손님|사장님|여러분)\s*[,，]'),
        Rule(r'(?<!\w)오래요' + STATEMENT, '오렌 헤마씨', (72323, 20101), r'[가-힣]+러\s+오래요' + STATEMENT),
        Rule(r'(?<!\w)찾으러(?=\s+오래요)', 'ᄎᆞᆽ으레', (6704,)),
        Rule(r'(?<!\w)받으러(?=\s+오래요)', '받으레', (107390,)),
        Rule(r'(?<!\w)(고친|만든|읽는|먹는|간|온)다고\s+했(?:어요|습니다)' + STATEMENT,
             r'\1덴 헷수다', (80660, 97403, 86438, 84859)),
        Rule(r'(?<!\w)넣어\s*주세요' + STATEMENT, '놔 줍서', (144442, 34669)),
        Rule(r'주세요' + STATEMENT, '줍서', (34669, 46785)),
        Rule(r'(?<!\w)다녀요' + STATEMENT, '뎅겨마씨', (72462,)),
        Rule(r'(?<!\w)있어요' + STATEMENT, '잇어예', (515, 80826),
             r'(?:개|묶음|자루|장|권|봉지|상자)(?:가|이)?\s+있어요' + STATEMENT),
        Rule(r'(?<!\w)(저장|확인|반납)했어요' + STATEMENT, r'\1헨마씨', (59856, 44616, 143070, 57390)),
        Rule(r'(?<!\w)단추([가는를도만]?)' + END, r'단치\1', (53125,)),
        Rule(r'(?<!\w)떨어졌어' + STATEMENT, '떨어젼', (82349,)),
        Rule(r'(?<!\w)넣었어' + STATEMENT, '놘', (102082, 120307, 88041)),
        Rule(r'(?<!\w)기다릴게' + STATEMENT, '기다리켜', (9189, 161598)),
        Rule(r'(?<!\w)알려\s*줘' + STATEMENT, 'ᄀᆞᆯ아 줘', (87789,),
             r'(?:도착|출발|확정)(?:하|되)면\s+알려\s*줘'),
        Rule(r'(?<!\w)따로' + END, 'ᄄᆞ로', (24947,)),
        Rule(r'(?<!\w)수건이랑' + END, '수건이영', (111400,)),
        Rule(r'(?<!\w)반납하면' + END, '반납허민', (143070, 56788)),
        Rule(r'(?<!\w)골랐고' + END, '골랏고', (147811, 62072)),
        Rule(r'(?<!\w)골랐어' + STATEMENT, '골랏어', (147811, 42544)),
        Rule(r'(?<!\w)문을\s+닫았다는데' + END, '문을 더껏댄 허는디', (8685, 154749)),
        Rule(r'(?<!\w)어디서\s+사죠' + QUESTION, '어디서 사민 뒈마씨', (147719, 8259),
             r'(?:물|음식|표|책|빵|약|옷|우표)(?:은|는|을|를)\s+어디서\s+사죠'),
        Rule(r'(?<!\w)뜯지도(?=\s+않았어요)', 'ᄐᆞᆮ지도', (91213, 1121)),
        Rule(r'(?<=지도 )않았어요' + STATEMENT, '안 헷수다', (1121, 114439)),
        Rule(r'(?<!\w)복도(?=\s+(?:불|전등|조명|창문|전구|바닥|천장))', '복도', (141086,)),
        Rule(r'(?<!\w)켰어요' + QUESTION, '켰수과', (6270, 9939),
             r'(?<!\w)(?:전등|등|조명)(?:을|도|만)?\s+켰어요'),
        Rule(r'(?<!\w)켰어요' + STATEMENT, '싸낫수다', (54382, 11138), r'(?:촛불|횃불|등잔불)(?:을|도|만)?\s+켰어요'),
        Rule(r'(?<!\w)켰어요' + STATEMENT, '켰수다', (6270, 11138), r'(?<!\w)(?:전등|등|조명)(?:을|도|만)?\s+켰어요'),
        Rule(r'(?<!\w)켤\s*거예요' + STATEMENT, '켤 거우다', (6270, 4079),
             r'(?:전등|등|조명|불)(?:을|도|만)?\s+켤\s*거예요'),
        Rule(r'(?<!\w)싸\s*(?:뒀어|두었어)' + STATEMENT, '쌍 놔둬서이', (36829, 109095), r'종이|신문지|수건|보자기|천으로|포장지|포대기'),
        Rule(r'(?<!\w)깨질까\s*봐' + END, '벌러지카부덴', (76561,), r'그릇|도자기|항아리|유리|사발|접시'),
        Rule(r'(?<!\w)누구였는지\s*알아요' + QUESTION, '누구였는지 알암수과', (599, 119642)),
        Rule(r'(?<=는지 )알아요' + QUESTION, '알암수과', (119642,)),
        Rule(r'줬어요' + STATEMENT, '줜마씨', (134136, 56512)),
        Rule(r'(?<=도 )돼요' + STATEMENT, '뒈여예', (66115,)),
        Rule(r'(?<!\w)나왔어요' + STATEMENT, '나왓수다', (60142,)),
        Rule(r'(?<!\w)빌려\s*달라고\s*했(?:어요|습니다)' + STATEMENT, '빌려 달렌 헷수다', (154309, 86438)),
        Rule(r'달라고\s*했(?:어요|습니다)' + STATEMENT, '달렌 헷수다', (66956, 86438)),
        Rule(r'(?<!\w)([가-힣]*(?:상자|가방|봉투|바구니|병|통)[은는])(?=\s*(?:한|두|세|네|다섯|\d+)\s*개지만)', r'\1', (73302, 88748)),
        Rule(r'(?<!\w)하나뿐이야' + STATEMENT, '하나밖에 엇어', (45652,)),
    ),
    'je': (
        # Standard Korean uses 본다고/준다고 for these vowel-stem verbs.
        *(Rule(r'(?<!\w)(안\s+|못\s+)?(?:' + forms + r')덴\s*헤낫어' + END,
               r'\1' + stem + '다고 했었어', (row_id, 97403))
          for forms, stem, row_id in [('보는|본', '본', 123193), ('주는|준', '준', 20741),
                                      ('사는|산', '산', 113882), ('파는|판', '판', 46845)]),
        Rule(r'(?<!\w)(안\s+|못\s+)?(시킨|만든|간|온|먹는|닫는|읽는|받는|웃는|먹인|고친|키운|찾는)덴\s*헤낫어' + END, r'\1\2다고 했었어', (97403, 112165)),
        Rule(r'(?<!\w)헐\s+거라' + STATEMENT, '할 거야', (102178,)),
        Rule(r'(?<!\w)헌덴\s*헤낫어' + END, '한다고 했었어', (112165,)),
        Rule(r'(?<!\w)지지곡' + END, '지지고', (52712,), r'지짐|빙떡|부침|전병'),
        Rule(r'(?<!\w)씰어' + END, '쓸어', (60456,)),
        Rule(r'(?<!\w)귀([는가를도만])(?=' + HARVEST + ')', r'성게\1', (110339,)),
        Rule(r'(?<!\w)귀([는가를도만])((?:\s+(?:이제|아직|한창))*)\s+헐\s+철([이가은을]?)' + END,
             r'성게\1\2 채취할 철\3', (110339, 80277)),
        Rule(r'(?<!\w)서껑\s+허믄' + END, '섞으면', (69831, 96888)),
        Rule(r'(?<!\w)서껑' + END, '섞어서', (3973,)),
        Rule(r'(?<!\w)ᄌᆞᆷ질이' + END, '가늘게', (77735,)),
        Rule(r'(?<!\w)체\s*썰\s*듯' + END, '채 썰 듯', (99297,), r'ᄌᆞᆷ질|당근|감저|무우|오이'),
        Rule(r'(?<!\w)못\s*헙니께' + QUESTION, '못하잖아요', (95310, 25988)),
        Rule(r'(?<!\w)소도' + END, '소도', (14705, 71162), LIVESTOCK),
        Rule(r'(?<!\w)ᄆᆞᆯ도' + END, '말도', (71162,), r'(?<!\w)(?:소|쉐)도'),
        Rule(r'(?<!\w)허곡' + END, '하고', (48949,), r'(?<!\w)(?:소|쉐)도.*ᄆᆞᆯ도'),
        Rule(r'(?<!\w)아이\s+뒈면은\s+양\s+(자라는|늘어나는|줄어드는|익는|부화하는)\s+[률율]([이을은도]?)' + END,
             r'안 되면 \1 비율\2', (45539, 32253, 127033), r'발효|숙성|부화'),
        Rule(r'(?<!\w)(자라는|늘어나는|줄어드는|깨지는|익는|성장하는)\s+[률율]([이을은도]?)' + END,
             r'\1 비율\2', (127033,)),
        Rule(r'(?<!\w)[률율]([이을은도]?)' + END, r'비율\1', (127033,), r'(?:는|지는|되는)\s+[률율]'),
        Rule(r'(?<!\w)더디곡' + END, '더디고', (60170, 48949), r'자라|성장|[률율]'),
        Rule(r'(?<!\w)(안\s+)?하드래도' + END, r'\1하더라도', (99100,)),
        Rule(r'(?<!\w)식게([를는가도]?)' + END, r'제사\1', (82714,)),
    ),
}


@dataclass(frozen=True)
class Part:
    start: int
    end: int
    target: str
    witnesses: tuple
    sentence: int = 0
    accepted_ending: str = ''


SENTENCE = re.compile(r'(?:[^.!?。！？]|(?<=\d)\.(?=\d))+[.!?。！？]*')
QUOTES = '"“”‘’「」『』'
SLOT_BOUNDARY = re.compile(r'(?<=[.!?。！？])(?=\s)|(?=[' + QUOTES + r'])|(?<=[' + QUOTES + r'])')

# These are attested sentence endings. Anchor alternatives to the end of their
# own sentence so a casual 닮아 cannot pass by matching the start of 닮아예.
LIKE_END = re.compile(r'같(습니다|아요|아)(?=\s*[.!?。！？]*$)')
HEDGE_ENDINGS = {
    '아': ('거 닮아', (160819, 57978, 16508), r'(?:거|것)닮아'),
    '아요': ('거 닮아예', (71071, 135735, 49451), r'(?:거|것)(?:닮아(?:예|마씨|마씸|마씀)|닮수다(?:예)?)'),
    '습니다': ('거 닮수다', (165030, 133794), r'(?:거|것)(?:닮수다(?:예)?|닮읍디다|같수다)'),
}
SIMILAR_ENDINGS = {
    '아': ('ᄀᆞᇀ아', (39994, 15901), r'(?:ᄀᆞᇀ아|닮아)'),
    '아요': ('ᄀᆞᇀ아예', (93422, 101810), r'(?:ᄀᆞᇀ아예|(?:닮|같)아(?:마씨|예)|같수다)'),
    '습니다': ('같수다', (127121, 133962), r'(?:같수다(?:게)?|닮수다)'),
}
# The parallel rows preserve these modifiers with 닮다. Keep the modifier
# in the same retry slot as the ending so that 올 cannot become 온.
SHARED_MODIFIERS = {'올': 5147, '온': 96367, '오는': 168324, '갈': 134070,
                    '간': 153474, '가는': 134608, '안 보이는': 158488, '잘 안 보이는': 160819}
MODIFIER_END = re.compile(r'(?<!\w)(올|온|오는|갈|간|가는|(?:잘\s*)?안\s*보이는)\s*$')


def final_like(clause, offset, sentence):
    ending = LIKE_END.search(clause)
    if not ending:
        return None
    tokens = analyzer().tokenize(clause[:ending.end()])
    adjective = next((i for i, t in enumerate(tokens) if t.form == '같' and t.start == ending.start()
                      and t.tag.startswith('VA')), None)
    emphatic = any(t.form == '똑같' and t.start == ending.start()-1 for t in tokens)
    question = bool(re.search(r'[?？]', clause[ending.end():]))
    hedge = (adjective is not None and adjective >= 2 and tokens[adjective-2].tag == 'ETM'
             and tokens[adjective-1].tag == 'NNB' and tokens[adjective-1].form in ('것', '거'))
    if hedge:
        start = tokens[adjective-1].start
        before_noun = clause[:start]
        target, ids, accepted = HEDGE_ENDINGS[ending[1]]
        if question and ending[1] != '아':
            if ending[1] == '습니다':
                target = '거 닮수과'
            accepted = r'(?:거|것)닮(?:수과|아예|아마씨)'
            ids += (32012, 49451)
        modifier = MODIFIER_END.search(before_noun)
        if modifier:
            start = modifier.start()
            word = re.sub(r'(잘|안)\s*', r'\1 ', modifier[1])
            target = word + ' ' + target
            ids += (SHARED_MODIFIERS[word],)
            modifier_forms = word.replace(' ', '').replace('안보이는', r'(?:안(?:보이는|뵈는)|보이지(?:않는|아니한))')
            accepted = modifier_forms + '(?:' + accepted + ')'
        if not question and ending[1] == '습니다' and re.search(r'비가\s+올\s*$', before_noun):
            accepted += r'|옴직해염쑤다'
            ids += (194,)
    elif emphatic or (adjective is not None and adjective > 0
                      and (tokens[adjective-1].tag in ('NNG', 'NNP', 'JKS')
                           or tokens[adjective-1].form in ('와', '과', '랑', '이랑', '하고'))):
        start = ending.start() - int(emphatic)
        target, ids, accepted = SIMILAR_ENDINGS[ending[1]]
        if question and ending[1] == '습니다':
            target, accepted = '같아마씨', r'(?:같|닮)아마씨'
            ids += (39138,)
        if emphatic:
            target, accepted = '똑' + target, '똑' + accepted
    else:
        return None
    if hedge and start and not clause[start-1].isspace():
        target = ' ' + target
    punctuation = '[?？]+$' if question else '[.!。！]*$'
    return Part(offset + start, offset + ending.end(), target, ids, sentence, '(?:' + accepted + ')' + punctuation)


def parts(text, src):
    found = []
    for sentence, clause in enumerate(SENTENCE.finditer(text)):
        matches = []
        if src == 'ko' and (ending := final_like(clause[0], clause.start(), sentence)):
            matches.append(ending)
        for rule in RULES[src]:
            if rule.context and not re.search(rule.context, clause[0]):
                continue
            for m in re.finditer(rule.source, clause[0]):
                matches.append(Part(clause.start() + m.start(), clause.start() + m.end(),
                                    m.expand(rule.target), rule.witnesses))
        for part in sorted(matches, key=lambda p: (p.start, -p.end)):
            if not found or part.start >= found[-1].end:
                found.append(part)
    return found


def translations(text, spans):
    return {text[s.start:s.end]: s.target for s in spans}


EQUIVALENTS = {
    '어두웡': r'어두(?:엉|와근엥|왕)',
    '잇어': r'있어|이서|이시여',
    '엇어': r'없어|어시여',
    '이시카마씨': r'이시코예|잇을까마씨|잇인고(?:예|마씨)',
    '누게거마씨': r'누게(?:의)?거(?:우꽈|우과|마씀)',
    '널엇저': r'널엇어|널엇져',
    'ᄂᆞᆯ아감저': r'(?:날|ᄂᆞᆯ)아(?:감저|간다게)',
    '마시고': r'마시곡|마셩',
    '아이덜은': r'(?:아이|애|아)(?:들|덜)은',
    '그쳣수다예': r'그[쳣쳤](?:네(?:예|마씨)|수다|어예)|그쳔마씨',
    '걸으카마씨': r'걸으카(?:예|마씀|마씸)',
    '받으쿠다': r'받을게(?:예|마씨)|받으쿠(?:마씨|다예)',
    '무거와예': r'무거(?:와|워)(?:마씨|마씀|마씸|수다)|무겁수다',
    '기다려줍서': r'기다려(?:줍써|줍슈)',
    '멧시': r'몇시',
    '가는마지막버스': r'가는막차|(?:방면|행)(?:의)?막차',
    '떠나마씨': r'떠남수[과꽈]|떠나는거(?:우[꽈과]|마씨)',
    '안마시쿠다': r'안마실(?:게예|래예)|마시지(?:안|않)(?:으)?쿠다',
    '더좋아마씨': r'더좋(?:수다|아마씸|아예|아부러마씨)',
    '못헷수다': r'못(?:했수다|헤서마씀|헨마씨)',
    '닫현': r'닫혓어|닫혔어|닫혀(?:이서|잇어)',
    '도착헷는디': r'도착[헷햇했](?:는디|신디|는데)',
    'ᄒᆞ나씩': r'(?:하나|ᄒᆞ나)(?:씩|썩)|(?:한|ᄒᆞᆫ|혼)(?:개|낫)(?:씩|썩)',
    '못봔': r'못봣어|못봐서',
    '사지말아': r'사지마(?=[.!。！]|$)|사지말라',
    '고냉이를': r'고넹이를',
    '들어옵서': r'들어옵써',
    '잇어예': r'잇수다|있수다|이서마씨|잇어마씨',
    '줍서': r'줍써|줍슈',
    '섞어서': r'섞어|섞고|섞은뒤|혼합해',
    '섞으면': r'섞어서하면|섞어하면|혼합하면',
    '못하잖아요': r'못하잖습니까|못하지않습니까',
    '나왓수다': r'나왔수다|나완마씨|나왓습주',
    '달렌헷수다': r'달[렌랜](?:했|헷|헤낫|해낫)수다|달[렌랜](?:허|합)디다',
    '쌍놔둬서이': r'쌍놔뒀어|쌍놔둬서',
}


def missing(draft, spans):
    compact = ''.join(draft.split())
    absent = []
    sentences = [m[0].strip() for m in SENTENCE.finditer(draft)]
    for span in spans:
        if span.accepted_ending:
            if span.sentence >= len(sentences) or not re.search(
                    span.accepted_ending, ''.join(sentences[span.sentence].split())):
                absent.append(span.target.strip())
            continue
        target = ''.join(span.target.split())
        alternative = EQUIVALENTS.get(target)
        if target not in compact and not (alternative and re.search(alternative, compact)):
            absent.append(span.target)
    return absent


def complete_in_parts(text, spans, language, draft, call, predicate_examples=(), *, confirmed=None):
    """On a dropped phrase, regenerate only the gaps, with the entire utterance in view."""
    template = []
    gaps = {}
    slots = {}
    starts = [0] + [span.end for span in spans]
    ends = [span.start for span in spans] + [len(text)]
    for i, (start, end) in enumerate(zip(starts, ends)):
        # A quote and the reporting particle after it must remain separate:
        # the model translates both sides, while the template owns the marks.
        for gap in SLOT_BOUNDARY.split(text[start:end]):
            lexical = re.search(r'\w(?:.*\w)?', gap, re.DOTALL)
            if lexical and confirmed and lexical[0] in confirmed:
                template.extend((gap[:lexical.start()], confirmed[lexical[0]], gap[lexical.end():]))
            elif lexical:
                name = f'part_{len(gaps) + 1}'
                gaps[name] = lexical[0]
                slots[name] = len(template) + 1
                template.extend((gap[:lexical.start()], '', gap[lexical.end():]))
            else:
                template.append(gap)
        if i < len(spans):
            template.append(spans[i].target)
    if gaps:
        schema = {'type': 'object', 'properties': {k: {'type': 'string'} for k in gaps},
                  'required': list(gaps), 'additionalProperties': False}
        context = {'전체 원문': text, '직전 번역': draft,
                   '이미 옮긴 구절': translations(text, spans), '번역할 구간': gaps}
        prompt = (f'{language} 번역한다. 전체 원문으로 문맥을 판단하고 각 part의 내용만 그 칸에 번역한다. '
                  '이미 옮긴 구절은 다른 칸에 쓰지 않는다. 각 구간의 문장 기능과 말끝을 유지한다.')
        if predicate_examples:
            context['동사·어미 일치 용례'] = predicate_examples
            prompt += ' 각 구간의 동사와 어미가 실제 용례와 같은 뜻이면 거기에 나오는 활용형을 살린다.'
        filled = call(prompt, context, schema, translation_model=True)
        if set(filled) != set(gaps) or any(not isinstance(v, str) or not v.strip() for v in filled.values()):
            return ''
        for name, slot in slots.items():
            value = filled[name].strip().strip(QUOTES).strip()
            following = template[slot + 1].lstrip()
            if following and following[0] in '.,!?。！？':
                value = value.rstrip('.,!?。！？')
            if not value:
                return ''
            template[slot] = value
    return ''.join(template)
