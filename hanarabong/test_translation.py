"""Regression cases for dictionary routing and the generated-sentence review."""
import csv
import unittest
import sqlite3
import sys
import tempfile
from contextlib import closing
from pathlib import Path
from unittest.mock import patch

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from hanarabong.models import translation as tr


class TranslationTest(unittest.TestCase):
    def test_estimates_use_the_adnominal_construction_and_the_speakers_register(self):
        for source, target in (
                ('비가 올 거 같아', '올 거 닮아'), ('빨리 떠난 것 같아요', '거 닮아예'),
                ('기분이 좋은 것 같습니다', '거 닮수다'), ('선생님인것같아', '거 닮아'),
                ('불이 켜진 거 같습니다?', '거 닮수과'), ('가격이 같아', 'ᄀᆞᇀ아'),
                ('무게가 똑같아요', '똑ᄀᆞᇀ아예'), ('물결은 비단 같아', 'ᄀᆞᇀ아')):
            with self.subTest(source=source):
                spans = tr.phrases.parts(source, 'ko')
                self.assertEqual([p.target.strip() for p in spans if p.accepted_ending], [target])
        for s in ('내 것 같아', '비슷한 것 같아서 골랐어', '같은 상자 안에 있어', '보이는 것 같지 않아'):
            self.assertFalse(any(p.accepted_ending for p in tr.phrases.parts(s, 'ko')))
        self.assertFalse(tr.phrases.parts('비가 올 거 닮아', 'je'))

    def test_estimate_validation_checks_each_ending_and_keeps_visibility_negative(self):
        parts, missing = tr.phrases.parts, tr.phrases.missing
        spans = parts('안 보이는 것 같아. 저쪽에서는 보이는 것 같아요?', 'ko')
        self.assertFalse(missing('안 보이는 거 닮아. 저디서는 보이는 거 닮아마씨?', spans))
        for incorrect in ('안 보이는 거 닮아예. 저디서는 보이는 거 닮아마씨?',
                          '잘 보이는 거 닮아. 저디서는 안 보이는 거 닮아마씨?',
                          '안 보이는 거 닮아. 저디서는 보이는 거 닮아예.',
                          '안 보이는 것 같아. 저디서는 보이는 거 닮아마씨?'):
            self.assertTrue(missing(incorrect, spans), incorrect)
        decimal = parts('길이는 1.5미터인 것 같습니다.', 'ko')
        self.assertFalse(missing('길이는 일 미터 반인 거 닮수다.', decimal))
        self.assertFalse(missing('겐디, 비 옴직 해염쑤다.', parts('그런데 비가 올 것 같습니다.', 'ko')))
        forecast = parts('저녁에는 비가 올 것 같아.', 'ko')
        self.assertTrue(missing('저녁에는 비가 온 거 닮아.', forecast))
        self.assertFalse(missing('저녁에는 비가 올 거 닮아.', forecast))

    def test_predicate_retrieval_uses_a_complete_form_and_nearby_meaning(self):
        r = tr.retrieval
        with closing(sqlite3.connect(tr.INDEX.as_uri() + '?mode=ro', uri=True)) as db:
            sentence = '음식점에서 밥을 먹고 나오면 바로 감귤을 하나씩 준다'
            rows = r.predicate_examples(db, sentence, tr.phrases.parts(sentence, 'ko'))
            self.assertEqual({x['구절']: x['대응'] for x in rows}, {'나오면': '나오민', '먹고': '먹곡'})
            for row in rows:
                source, rowid = row['출처'].split(' #')
                self.assertEqual(db.execute('SELECT source,ko,je FROM pair WHERE id=?', (rowid,)).fetchone(),
                                 (source, row['원문'], row['번역']))
            contextual = r.predicate_examples(db, '많이 걸으면 다리가 아파요.')
            walk = next(x for x in contextual if x['구절'] == '걸으면')
            self.assertIn('다리', walk['원문'])
            self.assertIn(walk['대응'], walk['번역'])
            rain = next(x for x in r.predicate_examples(db, '비가 오면 집에서 책을 읽어요.') if x['구절'] == '오면')
            self.assertIn('비', rain['원문'])
            self.assertEqual(rain['대응'], '오민')
            door = next(x for x in r.predicate_examples(db, '문을 열고 바람을 쐬었어요.') if x['구절'] == '열고')
            self.assertIn('문', door['원문'])
            self.assertIn(door['대응'], door['번역'])
            self.assertFalse(r.predicate_examples(db, '신기한 가면.'))
            self.assertFalse(r.predicate_examples(db, '먹고 싶어요.'))
            # Tense, honorific and final question must match in the source.
            def shape(text):
                return [(sig, question) for _, sig, question, _, _ in r.predicate_forms(text)]
            self.assertNotEqual(shape('갔어요.'), shape('가요.'))
            self.assertNotEqual(shape('가요.'), shape('가요?'))
            self.assertNotEqual(shape('왔으면'), shape('오셨으면'))

    def test_retry_and_review_share_the_attested_predicate(self):
        src = '음식점에서 밥을 먹고 나오면 바로 감귤을 하나씩 준다'
        wrong = '음식점에서 밥을 먹곡 나와민이 바로 감귤을 ᄒᆞ나씩 준다게'
        good = wrong.replace('나와민이', '나오민')
        with closing(sqlite3.connect(tr.INDEX.as_uri() + '?mode=ro', uri=True)) as db:
            rows = tr.retrieval.predicate_examples(db, src, tr.phrases.parts(src, 'ko'))
        self.assertIn('나오민', tr.retrieval.predicate_issue(rows, wrong, tr.INDEX))
        self.assertFalse(tr.retrieval.predicate_issue(rows, wrong.replace('나와민이', '나오민이'), tr.INDEX))
        self.assertFalse(tr.retrieval.predicate_issue(rows, good, tr.INDEX))
        calls = []
        def model(prompt, data, schema, *args, **kwargs):
            calls.append(data)
            if '전체 원문' in data:
                return {'part_1': '음식점에서 밥을 먹곡 나오민 바로 감귤을'}
            if '입력 문장' in data:
                return {'translation': wrong.replace('ᄒᆞ나씩', 'ᄀᆞ나씩')}
            return dict.fromkeys(tr.CHECKS, True)
        with patch.object(tr, 'ollama_json', side_effect=model):
            self.assertEqual(tr.translate(src, 'ko-je')['text'], good)
        self.assertEqual(len(calls), 3)
        self.assertTrue(all(c['동사·어미 일치 용례'] == rows for c in calls))
        self.assertFalse(any('나와가민이' in r['번역'] for r in calls[0]['참고 용례']))

    def test_regional_words_retain_only_jeju_sites_and_both_senses(self):
        d = tr.dictionaries
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'regional.csv'
            with path.open('w', newline='', encoding='utf-8-sig') as file:
                csv.writer(file).writerows([
                    ['표준어', '강원 원주시(05년)', '제주시 건입동(04년)', '서귀포시 표선면(07년)'],
                    ['벼', '메벼', '나록', '나룩, 나록'],
                    ['돛배', '풍선배', '(기저형 없음)', '돗배, 나룩'],
                    ['기슭에', '', '지슬', '(기저형 없음)'],
                    ['오이', '', '물웨(=물뤠)', '오이']])
            with patch.object(d, 'CSV', path), patch.object(d, 'DATASET', path.with_suffix('.jsonl')):
                d.indexes.cache_clear()
                try:
                    row = tr.translate('나룩', 'je-ko')
                    self.assertEqual(set(row['text'].split(' / ')), {'벼', '돛배'})
                    self.assertTrue(all(e['regions'] == ['서귀포시 표선면'] for e in row['evidence']))
                    self.assertEqual(tr.translate('벼', 'ko-je')['text'], '나록')
                    self.assertNotIn('메벼', d.indexes()['je'])
                    self.assertIn('물웨', d.indexes()['je'])
                    self.assertNotIn('기슭에', d.indexes()['ko'])
                    choices = d.sentence_candidates('나룩을 탔어요.', 'je')
                    self.assertIn('나룩', choices)
                    self.assertEqual(d.select_senses('나룩을 탔어요.', choices, lambda *a, **kw: {'번호': 2, '단서': '탔어요'}),
                                     {'나룩': '돛배'})
                    self.assertEqual(d.select_senses('나룩을 탔어요.', choices, lambda *a, **kw: {'번호': 9, '단서': '탔어요'}), {})
                finally:
                    d.indexes.cache_clear()

    def test_giving_preserves_a_statement_and_a_subsequent_request(self):
        check = tr.retrieval.giving_issue
        self.assertTrue(check('밥을 먹으면 귤을 준다.', '밥 먹으민 귤 줍서.'))
        self.assertTrue(check('귤을 주세요.', '귤 준다게.'))
        self.assertFalse(check('귤을 준다. 물도 주세요.', '귤 준다게. 물도 줍서.'))
        self.assertFalse(check('귤을 준다고 했어.', '귤 준덴 헷어.'))
        spans = tr.phrases.parts('귤을 하나씩 준다.', 'ko')
        self.assertEqual(tr.phrases.missing('귤을 하나썩 준다게.', spans), [])
        self.assertTrue(tr.phrases.missing('귤을 혼직 줍서.', spans))

    def test_homonym_uses_parallel_action_when_survey_spelling_varies(self):
        d = tr.dictionaries
        entries = [dict(je='지슬', ko=meaning, source=d.REGIONAL) for meaning in ('감자', '기슭')]
        source = '지슬을 삶아서 먹었어요.'
        with closing(sqlite3.connect(':memory:')) as db:
            db.execute('CREATE TABLE pair(id INTEGER PRIMARY KEY, source,ko,je)')
            db.execute('CREATE VIRTUAL TABLE search USING fts5(ko,je)')
            db.execute("INSERT INTO pair VALUES(1,'JIT','감자 삶아서.','지실 ᄉᆞᆱ앙은에.')")
            db.execute('INSERT INTO search(rowid,ko,je) VALUES(1,?,?)', (' '.join(tr.tokens('감자 삶아서.')), ''))
            with patch.object(d, 'options', return_value=[dict(je='지실', source=d.REGIONAL)]):
                matches = d.sense_examples(db, source, {'지슬': entries})
        self.assertEqual(matches['지슬']['감자']['출처'], 'JIT #1')
        self.assertEqual(d.select_senses(source, {'지슬': entries}, self.fail, matches), {'지슬': '감자'})

    def test_mixed_input_keeps_the_existing_dialect_word(self):
        d = tr.dictionaries
        self.assertIn('짓', [e['ko'] for e in d.mixed_terms('사는 처데는 바보우다.')['처데']])
        self.assertEqual(d.mixed_terms('다음 문장을 외우다.'), {})
        self.assertNotIn('잇다', d.sentence_candidates('감귤 맛잇다', 'ko'))

    def test_condition_reason_and_relayed_request(self):
        original = '이거 혼자 다 하려면 너무 벅차니까, 친구들한테도 좀 도와달라고 해'
        guides = tr.clause_guides(original)
        hints = guides[0]['참고 표현']
        self.assertEqual([hints[key] for key in ('하려면', '벅차니까', '도와달라고 해')],
                         ['허젠 허민', '부치난', '도와달렌 헙서'])
        draft = '이거 혼자 다 허젠 허민 너미 부치난, 친구들한테도 좀 도와달렌 헙서.'
        self.assertEqual(tr.check_clauses(guides, draft), '')
        self.assertEqual(tr.check_clauses(guides, draft.replace('부치난', '버치난')), '')
        for bad in (original.replace('너무', '너미'), draft.replace('도와달렌 헙서', '도와줍서'),
                    draft.replace('허젠 허민', ''), draft.replace('부치난', ''), draft.replace('좀', '예')):
            self.assertTrue(tr.check_clauses(guides, bad), bad)
        other = tr.clause_guides('이 짐을 혼자 정리하려면 힘에 부치니까 동생한테도 좀 옮겨 달라고 해.')
        self.assertEqual(other[0]['참고 표현']['옮겨 달라고 해'], '옮겨 달렌 헙서')
        self.assertEqual(other[0]['참고 표현']['정리하려면'], '정리허젠 허민')
        self.assertFalse(tr.relay_advice('민수는 혼자 하려면 벅차니까 친구한테 도와달라고 해.'))
        self.assertFalse(tr.relay_advice('할머니가 엄마에게 차를 달라고 하세요.'))
        self.assertFalse(tr.relay_advice('친구한테 도와달라고 했어.'))
        self.assertNotIn('부치난', tr.clause_guides('편지를 부치니까 우표를 달라고 하세요.')[0]['참고 표현'].values())

    def test_mixed_register_keeps_past_emotion_and_casual_invitation(self):
        self.assertFalse(tr.clause_guides('길이 두 갈래?'))
        self.assertFalse(tr.polite_offers('길이 두 갈래요?'))
        guides = tr.clause_guides('사랑해요 저는 당신을 좋아하고 있었어요 아빠도 마트 같이 갈래? 허허')
        draft = tr.align_pronouns(guides, '소랑해요 저는 당신을 좋아햇수다 아방도 마트 고치 가젠? 허허')
        self.assertEqual(draft, '소랑헴수다. 저는 당신을 좋아햇수다. 아방도 마트 고치 가젠? 허허')
        self.assertEqual(tr.check_clauses(guides, draft), '')
        self.assertIn('대상', tr.check_clauses(guides, draft.replace('당신을', '날')))
        self.assertIn('과거', tr.check_clauses(guides, draft.replace('좋아햇수다', '좋아헴수다')))
        self.assertIn('반말', tr.check_clauses(guides, draft.replace('가젠?', '갈 거꽈?')))

    def test_context_index_ranks_senses_and_detects_a_replaced_catalog(self):
        from hanarabong.models import retrieval
        rows = [('여긴 두 갈래.', '이딘 두 갈래.'), ('너도 같이 밭에 갈래?', '느도 고치 바티 가젠?'),
                ('방문 있었어요?', '방문 잇엇어예?'), ('아주 좋아했어요.', '막 좋아햇수다.'),
                ('본인 요구대로 하는 거다.', '본인 요구대로 허는 거다.'),
                ('이름을 표시하는 게 중요한 것 같아.', '이름을 표시허는 게 중요헌 거 닮아.'),
                ('굿하려고 하면.', '굿허젠 허민.'), ('아기 봐 달라고 하는 거 아니?', '애기 봐 달렌 허는 거 아니?'),
                ('좀 도와주세요.', '좀 도와줍서.')]
        with tempfile.TemporaryDirectory() as folder:
            base = Path(folder) / 'pairs.sqlite3'
            with closing(sqlite3.connect(base)) as db:
                db.execute('CREATE TABLE pair(id INTEGER PRIMARY KEY, source, ko, je, ko_key, je_key)')
                db.executemany("INSERT INTO pair(source,ko,je,ko_key,je_key) VALUES('fixture',?,?,?,?)",
                               [(ko, je, ko, je) for ko, je in rows])
                db.commit()
            retrieval.build(base)
            def examples(text):
                with closing(sqlite3.connect(base.as_uri() + '?mode=ro', uri=True)) as db:
                    return [ko for _, ko, _ in retrieval.find_examples(db, base, text)]
            self.assertEqual(examples('아빠도 마트 같이 갈래?')[0], rows[1][0])
            self.assertNotIn(rows[0][0], examples('아빠도 같이 갈래?'))
            self.assertEqual(examples('저는 당신을 좋아하고 있었어요.')[0], rows[3][0])
            self.assertEqual(examples('길이 두 갈래야?')[0], rows[0][0])
            self.assertEqual(examples('중요한 것은 같은 이름을 표시하는 것이다.'), [rows[4][0]])
            related = examples('혼자 하려면 어려우니까 아기를 봐 달라고 해.')
            self.assertIn(rows[6][0], related)
            self.assertIn(rows[7][0], related)
            with closing(sqlite3.connect(base)) as db:
                db.execute('UPDATE pair SET ko="changed" WHERE id=1')
                db.commit()
            self.assertEqual(examples('같이 갈래?'), [])

    def test_explanation_rejects_a_cosmetic_ending_and_new_uncertainty(self):
        source = ('문장을 번역할 때 가장 중요한 것은 번역 방향을 바꿔도 언어 제목 방향 전환 안내 듣기 버튼에 '
                  '같은 이름이 표시되게 하는 것이다.')
        context = {'입력 문장': source, '참고 용례': [], '어휘 풀이': {}, '설명 문체': tr.EXPOSITORY_GUIDE}
        with patch.object(tr, 'ollama_json', side_effect=AssertionError):
            for ending in ('것이당', '거다.', '거 닮아.', '것 같아요.'):
                self.assertTrue(tr.check_sentence(context, source.replace('것이다.', ending), 'ko-je'), ending)
        with patch.object(tr, 'ollama_json', side_effect=[{'translation': source[:-2] + '당'},
                                                         {'translation': source.replace('것이다.', '거 닮아.')}]):
            self.assertIsNone(tr.checked_draft('번역', context, 'ko-je', lambda *_: None))
        self.assertEqual(tr.check_exposition('본인 요구대로 하는 것이다.', '본인 요구대로 허는 거다.'), '')
        self.assertEqual(tr.check_exposition('같은 이름인 것 같아.', '같은 이름인 거 닮아.'), '')
        self.assertIsNone(tr.retrieval.exposition('갈 것이다.'))

    def test_explanation_without_a_context_index_still_filters_examples(self):
        original = '한 사람이 번역할 때 같은 이름이 표시되게 하는 것이다.'
        self.assertEqual(tr.expository_inflections(original), {'번역할': '번역헐', '표시되게': '표시뒈게', '하는': '허는'})
        with tempfile.TemporaryDirectory() as folder:
            base = Path(folder) / 'pairs.sqlite3'
            with closing(sqlite3.connect(base)) as db:
                db.execute('CREATE TABLE pair(id INTEGER PRIMARY KEY, source, ko, je, ko_key, je_key, frequency)')
                db.execute('CREATE VIRTUAL TABLE search USING fts5(ko, je)')
                rows = [('JIT', '본인 요구대로 하는 거다.', '본인 요구대로 허는 거다.'),
                        ('AI Hub', '같은 이름인 것 같아.', '같은 이름인 거 닮아.')]
                for rowid, (source, ko, je) in enumerate(rows, 1):
                    db.execute('INSERT INTO pair VALUES(?,?,?,?,?,?,1)', (rowid, source, ko, je, ko, je))
                    db.execute('INSERT INTO search(rowid,ko) VALUES(?,?)', (rowid, ' '.join(tr.tokens(ko))))
                db.commit()
            with patch.object(tr, 'INDEX', base), patch.object(tr, 'checked_draft', return_value=None) as generate:
                result = tr.translate(original, 'ko-je')
        context = generate.call_args.args[1]
        self.assertEqual(result['kind'], 'unverified')
        self.assertIn('설명 문체', context)
        self.assertEqual([row['원문'] for row in context['참고 용례']], [rows[0][1]])

    def test_unpunctuated_conversation_keeps_requests_and_invitations_separate(self):
        clauses = ['사랑해요', '저는 지금부터 당신에게 고백하려고 합니다', '제 고백을 받아주시겠어요',
                   '고백을 받고 고기국수라도 먹으러 가실래요?']
        guides = tr.clause_guides(' '.join(clauses))
        self.assertEqual([g['원문'] for g in guides], clauses)
        opening = '소랑합니다. 지금부터 고백허젠 헴수다. '
        request = '내 고백 받아줄 거꽈? '
        invitation = '받고 나민 고기국수라도 먹으레 갈 거꽈?'
        self.assertEqual(tr.check_clauses(guides, opening + request + invitation), '')
        self.assertIn('부탁', tr.check_clauses(guides, opening + '내 고백을 받아카마씨? ' + invitation))
        self.assertIn('이동', tr.check_clauses(guides, opening + request + '고기국수라도 먹으카마씨?'))
        self.assertIn('낮춰', tr.check_clauses(guides, opening.replace('지금부터', '지금부터 니당게') + request + invitation))

    def test_guides_use_the_action_from_each_request(self):
        guides = tr.clause_guides('제 사진을 봐주시겠어요?같이 영화 보러 갈래요?')
        self.assertEqual(len(guides), 2)
        self.assertIn('봐 주시쿠과?', guides[0]['기능'])
        self.assertIn('이동', tr.check_clauses(guides, '제 사진 봐 주시쿠과? 고치 영화 보카마씨?'))
        self.assertEqual(tr.check_clauses(guides, '제 사진 봐 주시쿠과? 고치 영화 보레 가카마씨?'), '')
        self.assertFalse(tr.clause_guides('동생이 “같이 영화 보러 갈래요?” 하고 물었어요.'))
        self.assertFalse(tr.clause_guides('동문시장에서 만나서 고기국수라도 먹을래요?'))

    def test_formal_past_and_reason_survive_missing_sentence_stop(self):
        original = ('안녕하세요 저는 백종원입니다. 흑백요리사에 심사위원으로 참여했습니다 '
                    '이번 제주도 특집에 참여하게 되어서 굉장히 영광입니다.')
        guides = tr.clause_guides(original)
        self.assertEqual([g['원문'] for g in guides], ['안녕하세요', '저는 백종원입니다.',
                         '흑백요리사에 심사위원으로 참여했습니다', '이번 제주도 특집에 참여하게 되어서 굉장히 영광입니다.'])
        for with_stop in (original.replace('했습니다 ', '했습니다. '), original.replace('안녕하세요 ', '안녕하세요, ')):
            self.assertEqual(len(tr.clause_guides(with_stop)), 4)
        self.assertEqual(guides[2]['참고 표현']['참여했습니다'], '참여헷수다')
        self.assertEqual(guides[3]['참고 표현']['참여하게 되어서'], '참여허게 뒈언')
        draft = '안녕허우꽈? 백종원이우다. 흑백요리사에 심사위원으로 참여헷수다. 이번 제주도 특집에 참여허게 뒈언 굉장히 영광이우다.'
        self.assertEqual(tr.check_clauses(guides, draft), '')
        self.assertIn('조건', tr.check_clauses(guides, draft.replace('참여헷수다', '참여허민')))
        self.assertIn('동사', tr.check_clauses(guides, draft.replace('참여허게', '참여게')))
        self.assertIn('문장', tr.check_clauses(guides, draft.replace('참여헷수다.', '참여허민')))

    def test_formal_past_guides_allow_an_original_condition_and_other_verbs(self):
        guides = tr.clause_guides('시간이 되면 늘 연습했습니다 발표하게 돼서 기쁩니다.')
        self.assertEqual(guides[0]['참고 표현']['연습했습니다'], '연습헷수다')
        self.assertEqual(tr.check_clauses(guides, '시간이 뒈민 늘 연습헷수다. 발표허게 뒈언 기쁩네다.'), '')
        self.assertTrue(tr.polite_past('선물을 받았습니다.'))
        self.assertFalse(tr.polite_past('사람이 있습니다.'))
        self.assertFalse(tr.polite_past('참여했습니다?'))
        self.assertFalse(tr.clause_guides('행사에 참여하면 기쁩니다.'))

    def test_pronouns_are_restored_only_for_the_matching_noun_in_its_clause(self):
        guides = tr.clause_guides('지금부터 당신에게 부탁하려고 합니다. 제 사진을 봐주시겠어요?')
        self.assertEqual(tr.align_pronouns(guides, '지금부터 당신게 부탁허젠 헴수다. 저게 사진 봐 주시쿠과?'),
                         '지금부터 당신에게 부탁허젠 헴수다. 제 사진 봐 주시쿠과?')
        omitted = '지금부터 부탁허젠 헴수다. 사진 봐 주시쿠과?'
        self.assertEqual(tr.align_pronouns(guides, omitted), omitted)
        self.assertEqual(tr.align_pronouns(guides, '저게 뭐우꽈?'), '저게 뭐우꽈?')
        direct = tr.clause_guides('저는 지금부터 당신에게 부탁하려고 합니다. 제 사진을 봐주시겠어요?')
        self.assertEqual(tr.align_pronouns(direct, '지금부터 저가 당신게 부탁허젠 헴수다. 사진 봐 주시쿠과?'), omitted)

    def test_contradictory_review_triggers_a_retry(self):
        context = {'입력 문장': '도와주세요.', '어휘 풀이': {}, '참고 용례': []}
        report = {key: True for key in tr.CHECKS}
        report['feedback'] = '청자에게 부탁하는 어미로 바꾸세요.'
        with patch.object(tr, 'ollama_json', return_value=report):
            issue = tr.check_sentence(context, '도와줍서.', 'ko-je')
            self.assertIn('다시 번역', issue)
            self.assertNotIn(report['feedback'], issue)

    def test_count_and_hearsay_are_checked_again_after_retry(self):
        context = {'입력 문장': '닷 뒈 먹는 하르방 잇엇젠 허여.', '어휘 풀이': {}, '참고 용례': []}
        bad = {'translation': '땅 되 먹는 할아버지 있었고 해.'}
        for second in ('두 되 먹는 할아버지가 있었다고 해.', '다섯 되 먹는 할아버지가 있었어.'):
            with patch.object(tr, 'ollama_json', side_effect=[bad, {'translation': second}]) as calls:
                self.assertIsNone(tr.checked_draft('번역', context, 'je-ko', lambda *_: None))
                hint = calls.call_args_list[1].args[1]['다시 번역할 때 고칠 점']
                self.assertIn('다섯 되', hint)
                self.assertIn('있었다고', hint)
        good = '다섯 되 먹는 할아버지가 있었다고 해.'
        with patch.object(tr, 'ollama_json', side_effect=[bad, {'translation': good}, dict.fromkeys(tr.CHECKS, True)]):
            self.assertEqual(tr.checked_draft('번역', context, 'je-ko', lambda *_: None), good)

    def test_quantity_binding_allows_reordering_but_catches_repeated_or_swapped_items(self):
        source = '지슬은 두 개고 감저는 세 개라.'
        for bad in ('감자는 셋이고 고구마는 두 개야.', '감자는 두 개고 감자는 세 개야.'):
            issue = tr.evidence.quantity_issue(source, bad, 'je')
            self.assertIn('감자 2개, 고구마 3개', issue)
            self.assertIn('지슬', issue)
        for good in ('고구마는 세 개고 감자는 두 개야.', '감자는 둘이고 고구마는 3개야.'):
            self.assertFalse(tr.evidence.quantity_issue(source, good, 'je'))
        self.assertFalse(tr.evidence.quantity_issue('닷 뒈짜리야.', '반 말짜리야.', 'je'))
        self.assertFalse(tr.evidence.quantity_issue('두세 개를 가져와.', '서너 개를 가졍 와.', 'ko'))

    def test_only_attested_reviewer_replacements_reach_the_next_draft(self):
        context = {'입력 문장': '지슬을 가져와.', '어휘 풀이': {}, '참고 용례': []}
        report = dict.fromkeys(tr.CHECKS, True)
        report.update(meaning=False, source_span='지슬', replacement='고구마', feedback='고구마로 바꾸세요.')
        with patch.object(tr, 'ollama_json', return_value=report):
            issue = tr.check_sentence(context, '그걸 가져와.', 'je-ko')
            self.assertNotIn('고구마', issue)
            report['replacement'] = '감자'
            self.assertIn('감자', tr.check_sentence(context, '그걸 가져와.', 'je-ko'))
        self.assertFalse(tr.evidence.confirmed_proposal('지슬감저를 캐.', '무를 캐.', 'je', '지슬', '감자', tr.INDEX))

    def test_source_hints_identify_the_correct_direction_and_corpus(self):
        for language, source, expected in (
            ('je', '닷 뒈 먹는 하르방 잇엇젠 허여.', ('닷 뒈', '다섯 되')),
            ('ko', '다섯 되 먹는 할아버지가 있었다고 해.', ('다섯 되', '닷 뒈')),
        ):
            hints = tr.evidence.source_hints(source, language)
            cited = {(h['원문 표현'], h['대응 표현']): h['출처'] for h in hints}
            self.assertEqual(cited[expected], 'JIT #74366')
        self.assertEqual(tr.evidence.source_hints('지금 출발할까요?', 'ko'), [])

    def test_additional_corpus_proposal_requires_an_unambiguous_alignment(self):
        with tempfile.TemporaryDirectory() as folder:
            index = Path(folder) / 'corpus.sqlite3'
            with closing(sqlite3.connect(index)) as db:
                db.execute('CREATE TABLE pair(source, id, je_key, ko_key)')
                db.execute("INSERT INTO pair VALUES ('fixture', 1, '예문', '첫 풀이')")
                db.commit()
                def proposal():
                    return tr.evidence.confirmed_proposal('예문', '다른 풀이', 'je', '예문', '첫 풀이', index)
                self.assertIn('첫 풀이', proposal())
                db.execute("INSERT INTO pair VALUES ('fixture', 2, '예문', '둘째 풀이')")
                db.commit()
                self.assertEqual(proposal(), '')

    def test_ambiguous_terms_only_receive_examples_in_the_matching_context(self):
        examples = tr.evidence.expression_examples
        self.assertTrue(examples('요즘 잡을 철이라 귀가 하영 나.', 'je'))
        self.assertFalse(examples('오른쪽 귀가 아파.', 'je'))
        self.assertFalse(examples('해녀의 오른쪽 귀가 아파.', 'je'))
        self.assertFalse(examples('철수가 귀를 다쳤어.', 'je'))
        self.assertFalse(examples('훼손된 소라를 먹었어.', 'je'))
        self.assertTrue(examples('선생님이 받으러 오래요.', 'ko'))
        self.assertFalse(examples('여기는 생각보다 오래요.', 'ko'))
        self.assertFalse(tr.evidence.CAUSE.search('불어오는 바람에 잎이 흔들린다.'))

    def test_request_split_inside_the_verb_triggers_retranslation(self):
        context = {'입력 문장': '자루를 묶어 주세요.', '어휘 풀이': {}, '참고 용례': []}
        with patch.object(tr, 'ollama_json', side_effect=AssertionError):
            self.assertIn('한 문장', tr.check_sentence(context, '자루를 묶엉.주세.', 'ko-je'))

    def test_phrase_scope_keeps_tense_negation_and_the_right_noun(self):
        def mapping(text, language):
            return tr.phrases.translations(text, tr.phrases.parts(text, language))
        self.assertEqual(mapping('지난번에 안 간덴 헤낫어.', 'je'),
                         {'안 간덴 헤낫어': '안 간다고 했었어'})
        self.assertEqual(mapping('신문을 보는덴 헤낫어.', 'je'), {'보는덴 헤낫어': '본다고 했었어'})
        self.assertEqual(mapping('전등을 켜요. 몇 시에 나왔어요?', 'ko'), {'몇 시': '멧 시'})
        self.assertEqual(mapping('복도 조명을 켤 거예요.', 'ko'), {'복도': '복도', '켤 거예요': '켤 거우다'})
        self.assertFalse(mapping('해녀의 귀가 아파. 율이도 아파.', 'je'))
        self.assertEqual(mapping('귀가 아픈 해녀가 귀를 잡는 철이야.', 'je'), {'귀를': '성게를'})
        self.assertEqual(mapping('두부를 서껑 허믄 좋아.', 'je'), {'서껑 허믄': '섞으면'})
        self.assertFalse(tr.phrases.missing('두부를 섞어서 하면 좋아.',
                                          tr.phrases.parts('두부를 서껑 허믄 좋아.', 'je')))

    def test_outing_constructions_keep_the_action_and_question_register(self):
        def mapping(text):
            return tr.phrases.translations(text, tr.phrases.parts(text, 'ko'))
        self.assertEqual(mapping('공원가서 차도 마실래?'), {'공원가서': '공원에 강', '마실래': '마시젠'})
        self.assertEqual(mapping('비가 그치면 도서관에 가서 책도 볼래?'),
                         {'그치면': '그치민', '도서관에 가서': '도서관에 강', '볼래': '보젠'})
        self.assertEqual(mapping('포구로 가는 첫 배가 몇 시에 떠나요?'),
                         {'가는 첫 배': '가는 첫 배', '몇 시': '멧 시', '떠나요': '떠나마씨'})
        self.assertEqual(mapping('내일은 안 마실래요.'), {'안 마실래요': '안 마시쿠다'})
        self.assertFalse(mapping('내일은 안 마실래요?'))
        self.assertFalse(mapping('저는 차를 마실래요. 먼저 마시라고 했어요.'))
        self.assertFalse(mapping('바람이 불면 커튼을 걷을래요?'))
        self.assertFalse(mapping('이 둘은 몇 시간 차이야.'))
        self.assertFalse(tr.phrases.missing('도서관에 강 책도 보젠?', tr.phrases.parts('도서관에 가서 책도 볼래?', 'ko')))

    def test_outing_gloss_is_removed_only_when_all_its_uses_are_covered(self):
        def capture(prompt, context, *args, **kwargs):
            self.context = context
            return '문맥 확인용'
        with patch.object(tr, 'checked_draft', side_effect=capture):
            tr.translate('이우테우 해변가서 회도 먹고 소주도 마실래?', 'ko-je')
            self.assertNotIn('마시다', self.context.get('사전 후보', {}))
            self.assertEqual(self.context['구절 번역']['마실래'], '마시젠')
            tr.translate('물을 마시고 차도 마실래?', 'ko-je')
            self.assertIn('마시다', self.context.get('사전 후보', {}))

    def test_retry_restores_a_missing_action_and_checks_the_complete_result(self):
        original = '이디만 씰어, 이디만.'
        context = {'입력 문장': original, '어휘 풀이': {}, '참고 용례': [], '구절 번역': {'씰어': '쓸어'}}
        replies = [{'translation': '여기만 해, 여기만.'}, {'part_1': '여기만', 'part_2': '여기만'},
                   dict.fromkeys(tr.CHECKS, True)]
        with patch.object(tr, 'ollama_json', side_effect=replies) as model:
            result = tr.checked_draft('번역', context, 'je-ko', lambda *_: None)
        self.assertEqual(result, '여기만 쓸어, 여기만.')
        self.assertTrue(model.call_args_list[1].kwargs['translation_model'])
        self.assertEqual(model.call_args_list[-1].args[1]['번역문'], result)
        with patch.object(tr, 'ollama_json', side_effect=[replies[0], {'part_1': '여기만'}]):
            self.assertIsNone(tr.checked_draft('번역', context, 'je-ko', lambda *_: None))

    def test_introduction_and_invitation_need_grounded_korean_endings(self):
        original = '안녕하세요 저는 한지민입니다. 시장에서 만나서 점심 먹을래요?'
        notes = tr.conversation_patterns(original)
        context = {'입력 문장': original, '회화 문형': notes, '참고 용례': [], '어휘 풀이': {}}
        self.assertEqual(len(notes), 3)
        with patch.object(tr, 'ollama_json', side_effect=AssertionError):
            self.assertIn('말조각', tr.check_sentence(context, '안녕하세요 저 죠 한지민이우다. 점심 먹을래요?', 'ko-je'))
            self.assertIn('어미', tr.check_sentence(context, '안녕허우꽈? 한지민이우다. 점심 먹을래요?', 'ko-je'))
        self.assertFalse(tr.conversation_patterns('그는 “밥 먹을래요?”라고 물었다.'))
        self.assertFalse(tr.conversation_patterns('저는 오늘 집에서 먹을래요.'))

    def test_menu_name_and_offered_alternative_survive_review(self):
        original = '남문시장에서 비빔국수라도 먹을래요?'
        anchors = [place or dish for place, dish in tr.OUTING_NAMES.findall(original)]
        self.assertEqual(anchors, ['남문시장', '비빔국수라도'])
        context = {'입력 문장': original, '회화 문형': tr.conversation_patterns(original), '보존할 명칭': anchors}
        with patch.object(tr, 'ollama_json', side_effect=AssertionError):
            self.assertIn('비빔국수라도', tr.check_sentence(context, '남문시장에서 비빔국수 먹으카마씨?', 'ko-je'))

    def test_greeting_may_be_a_question_before_a_declaration(self):
        original = '안녕하세요. 저는 김민준입니다.'
        context = {'입력 문장': original, '회화 문형': tr.conversation_patterns(original), '참고 용례': [], '어휘 풀이': {}}
        answers = [{'translation': '안녕허우꽈. 김민준이우다.'}, {key: True for key in tr.CHECKS}]
        with patch.object(tr, 'ollama_json', side_effect=answers):
            result = tr.checked_draft('번역', context, 'ko-je', lambda *_: None)
        self.assertEqual(result, '안녕허우꽈? 김민준이우다.')

    def test_dictionary_works_without_database_or_model(self):
        with patch.object(tr, 'INDEX', None), patch.object(tr, 'ollama_json', side_effect=AssertionError):
            for word in ('하르방', '하르버지', '하라바지', '하르바지'):
                self.assertEqual(tr.translate(word, 'je-ko')['text'], '할아버지')
            result = tr.translate('할아버지.', 'ko-je')
            self.assertEqual((result['kind'], result['text']), ('word', '하르방'))
            self.assertTrue(any('하르버지' in e.get('variants', []) for e in result['evidence']))
            self.assertEqual(tr.translate('어서 오십시오.', 'ko-je')['kind'], 'corpus')

    def test_retry_corrects_question_ending_and_preserves_progress(self):
        context = {'입력 문장': '할아버지가 집에 오셨어요.', '어휘 풀이': {}, '참고 용례': []}
        answers = [{'translation': '하르방이 집에 와수과.'}, {'translation': '하르방이 집에 와수다.'},
                   {key: True for key in tr.CHECKS}]
        with patch.object(tr, 'ollama_json', side_effect=answers) as model:
            events = []
            result = tr.checked_draft('번역', context, 'ko-je', lambda n, _: events.append(n))
            self.assertEqual(result, '하르방이 집에 와수다.')
            self.assertEqual(events, sorted(events))
            self.assertIn('고칠 점', ' '.join(model.call_args_list[1].args[1]))

    def test_repeated_failure_withholds_draft(self):
        context = {'입력 문장': '할아버지가 왔다.', '어휘 풀이': {}, '참고 용례': []}
        failed = {key: key != 'meaning' for key in tr.CHECKS}
        answers = [{'translation': '할망이 왓수다.'}, failed] * 2
        failure = {}
        with patch.object(tr, 'ollama_json', side_effect=answers) as model:
            self.assertIsNone(tr.checked_draft('번역', context, 'ko-je', lambda *_: None, failure=failure))
            self.assertEqual(model.call_count, 4)
            self.assertEqual(failure['reason'], 'review')

    def test_copied_sentences_are_retried_and_checked_individually(self):
        original = '대기실에서 번호표를 챙겼어요. 문손잡이를 당겨 주세요.'
        copied = {'translation': '대기실에서 번호표를 챙겼어요! 문손잡이를 당경 줍서.'}
        context = {'입력 문장': original, '참고 용례': [], '어휘 풀이': {}}
        failure = {}
        with patch.object(tr, 'ollama_json', side_effect=[copied, copied]) as model:
            self.assertIsNone(tr.checked_draft('번역', context, 'ko-je', lambda *_: None, failure=failure))
            self.assertEqual(failure['reason'], 'source_copy')
            feedback = model.call_args_list[1].args[1]['다시 번역할 때 고칠 점']
            self.assertIn('대기실에서 번호표를 챙겼어요', feedback)
        corrected = '대기실에서 번호표를 챙겻수다. 문손잡이를 당경 줍서.'
        with patch.object(tr, 'ollama_json', side_effect=[
            copied, {'translation': corrected}, dict.fromkeys(tr.CHECKS, True),
        ]):
            self.assertEqual(tr.checked_draft('번역', context, 'ko-je', lambda *_: None), corrected)
        self.assertTrue(tr.copied_korean_sentences('지금 예약했어요 내일 갈게요', '지금 예약했어요. 낼 가쿠다.'))
        self.assertTrue(tr.copied_korean_sentences('도안을 다시 출력했어요.', '도안을 다시출력했어요！'))

    def test_introduction_retries_every_copied_clause_together(self):
        source = '안녕하세요 저는 유승준입니다 이번에 전학오게 되었습니다 잘 부탁드립니다.'
        prefix = '안녕허우꽈? 유승준이우다.'
        partial = prefix + ' 이번에 전학오게 되었습니다. 잘 부탁드립니다.'
        corrected = prefix + ' 이번에 전학 오게 뒈엇수다. 잘 부탁드림수다.'
        copies = ['이번에 전학오게 되었습니다', '잘 부탁드립니다.']
        self.assertEqual(tr.copied_korean_sentences(source, partial), copies)
        context = {'입력 문장': source, '어휘 풀이': {}, '참고 용례': []}
        with patch.object(tr, 'ollama_json', side_effect=[
                {'translation': partial}, {'translation': corrected}, dict.fromkeys(tr.CHECKS, True)]) as model:
            self.assertEqual(tr.checked_draft('번역', context, 'ko-je', lambda *_: None), corrected)
            retry = model.call_args_list[1].args[1]['다시 번역할 때 고칠 점']
            for clause in copies:
                self.assertIn(clause, retry)
            self.assertNotIn('유승준', retry)
        self.assertNotIn('추천드림수다', tr.ending_example('대문을 두드립니다.'))

    def test_missing_stops_reach_retrieval_and_generation_the_same_as_written_stops(self):
        source = '나는 백종원입니다 고기국수가 참 맛있네요 한 그릇만 더 주세요'
        partial = source.replace('입니다 ', '입니다. ')
        punctuated = partial.replace('네요 ', '네요. ')
        with patch.object(tr, 'checked_draft', return_value='백종원이우다. 맛좋지예. 혼 그릇만 더 줍서.') as generate:
            for sentence in (source, partial, punctuated):
                self.assertEqual(tr.translate(sentence, 'ko-je')['kind'], 'model')
        contexts = [call.args[1] for call in generate.call_args_list]
        self.assertEqual(contexts[0]['입력 문장'], punctuated)
        self.assertEqual(contexts, [contexts[0]] * 3)
        self.assertIn('백종원이우다', str(contexts[0]['부분 용례']))

    def test_stops_respect_quotes_connectives_and_explicit_punctuation(self):
        restore = tr.retrieval.restore_sentence_stops
        for text in ('그는 “참 맛있네요 한 그릇 더 주세요”라고 말했다.',
                     '맛있네요 하고 말했어요.', '괜찮습니다 라고 답했습니다.',
                     '지금 갑니다만 좀 늦겠습니다.', '고마워요 선생님', '알겠습니다 선생님',
                     '가겠다고 했으니까 천천히 준비하세요.', '음식이 맛있네요? 더 주문할까요?'):
            self.assertEqual(restore(text), text)
        self.assertEqual(restore('지금 몇 시입니까 버스가 떠났네요 다음 차를 기다릴게요.'),
                         '지금 몇 시입니까? 버스가 떠났네요. 다음 차를 기다릴게요.')
        self.assertEqual(restore('평점은 3.5입니다 오늘 또 올랐네요!'), '평점은 3.5입니다. 오늘 또 올랐네요!')

    def test_spoken_turns_keep_their_boundaries_and_question_mood(self):
        restore = tr.retrieval.restore_sentence_stops
        pairs = [
            ('저는 먼저 떠날게요 짐은 천천히 챙기세요', '저는 먼저 떠날게요. 짐은 천천히 챙기세요'),
            ('내가 먼저 맡을게 너희는 조금 쉬어', '내가 먼저 맡을게. 너희는 조금 쉬어'),
            ('봄이면 새싹이 나요 봄나물도 많아요', '봄이면 새싹이 나요. 봄나물도 많아요'),
            ('저는 제주에 살아요 혹시 길을 잃으셨어요', '저는 제주에 살아요. 혹시 길을 잃으셨어요?'),
            ('지금 어디예요 지도 좀 같이 봐 주실 수 있어요', '지금 어디예요? 지도 좀 같이 봐 주실 수 있어요?'),
            ('어머니는 빌려 주실 수 있어요', '어머니는 빌려 주실 수 있어요'),
            ('친구가 도와주실 수 있어요', '친구가 도와주실 수 있어요'),
            ('혹시 몰라 우산을 챙기셨어요', '혹시 몰라 우산을 챙기셨어요'),
        ]
        for source, expected in pairs:
            with self.subTest(source=source):
                self.assertEqual(restore(source), expected)
                self.assertEqual(restore(expected), expected)

    def test_unmarked_quotation_stays_attached_to_the_reporting_verb(self):
        quote = '직원은 알겠습니다 하고 대답했습니다'
        text = tr.retrieval.restore_sentence_stops(quote + ' 저는 밖에서 기다렸습니다')
        self.assertEqual(text, quote + '. 저는 밖에서 기다렸습니다')
        self.assertEqual(tr.retrieval.clauses(quote), [quote])
        self.assertEqual([g['원문'] for g in tr.clause_guides(text)], [quote + '.', '저는 밖에서 기다렸습니다'])

    def test_casual_questions_and_clauses_preserve_user_punctuation(self):
        restore = tr.retrieval.restore_sentence_stops
        cases = [
            ('공연은 끝났어 나는 아직 회관 앞이야', '공연은 끝났어? 나는 아직 회관 앞이야'),
            ('공연은 끝났어. 나는 아직 회관 앞이야', '공연은 끝났어. 나는 아직 회관 앞이야'),
            ('공연은 끝났어 나는 이제 들어가', '공연은 끝났어. 나는 이제 들어가'),
            ('이 신발 누구 거야 끈이 풀렸어', '이 신발 누구 거야? 끈이 풀렸어'),
            ('이 장갑 좀 잡아 줄래 손이 시려', '이 장갑 좀 잡아 줄래? 손이 시려'),
            ('친구가 “금방 와”라고 했어요 나는 문 앞에 있어', '친구가 “금방 와”라고 했어요. 나는 문 앞에 있어'),
            ('집에 있어 본 적 있어', '집에 있어 본 적 있어'),
            ('문을 닫자 종이가 떨어졌다', '문을 닫자 종이가 떨어졌다'),
            ('지도를 접어 줘', '지도를 접어 줘'),
        ]
        for original, expected in cases:
            with self.subTest(original=original):
                self.assertEqual(restore(original), expected)
                self.assertEqual(restore(expected), expected)

    def test_existence_check_aligns_present_and_absent_per_utterance(self):
        src = '책은 방에 있어. 펜은 방에 없어.'
        self.assertTrue(tr.existence_issue(src, '책은 방에 엇어. 펜은 방에 잇어.'))
        self.assertFalse(tr.existence_issue(src, '책은 방에 잇어. 펜은 방에 엇어.'))
        self.assertFalse(tr.existence_issue('밖에 없어.', '밖에 안 잇어.'))
        self.assertFalse(tr.existence_issue('책은 없어도 볼 수 있어.', '책은 어서도 볼 수 이서.'))
        context = {'입력 문장': '열쇠는 서랍에 있어.'}
        with patch.object(tr, 'ollama_json') as model:
            self.assertIn('뒤집혔', tr.check_sentence(context, '열쉐는 서랍에 엇어.', 'ko-je'))
            model.assert_not_called()

    def test_retry_slots_preserve_quotes_around_reported_speech(self):
        source = '할머니가 “금방 와”라고 말하셨어요. 저는 내려놨어요.'
        def generate(prompt, data, schema, **kwargs):
            slots = data['번역할 구간']
            self.assertEqual(list(slots.values()), ['금방 와', '라고 말하셨어요', '저는'])
            return dict(zip(slots, ['“금방 오라”', '렌 하셧수다', '나는']))
        draft = tr.phrases.complete_in_parts(source, tr.phrases.parts(source, 'ko'), 'ko-je', '', generate)
        self.assertEqual(draft, '할망이 “금방 오라”렌 하셧수다. 나는 내려놧어마씨.')
        self.assertEqual(tr.outer_sentences('그가 “갈까? 말까?”라고 물었다. 나는 웃었다.'),
                         ['그가 “갈까? 말까?”라고 물었다.', '나는 웃었다.'])

    def test_boundary_review_rejects_a_merge_but_accepts_an_undotted_request(self):
        source = '지금 어디예요? 입구에서 기다려 주세요'
        with patch.object(tr, 'ollama_json', return_value=dict.fromkeys(tr.CHECKS, True)) as review:
            context = {'입력 문장': source, '참고 용례': [], '어휘 풀이': {}}
            self.assertTrue(tr.check_sentence(context, '지금 어디마씨 입구에서 기다려 줍서', 'ko-je'))
            review.assert_not_called()
            self.assertFalse(tr.check_sentence(context, '지금 어디마씨? 입구에서 기다려 줍서', 'ko-je'))
        self.assertEqual(tr.sentence_moods('문을 열어 줍서'), ['statement'])

    def test_phrase_retry_keeps_names_and_stops_outside_model_slots(self):
        text = '오늘부터 일합니다. 제 이름은 서진입니다. 잘 부탁드립니다'
        context = {'구절별 문맥': tr.clause_guides(text), '부분 용례': [
            {'적용할 구절': '서진입니다', '명사를 그대로 쓸 때': '서진이우다'}]}
        def generate(prompt, data, schema, **kwargs):
            self.assertEqual(data['번역할 구간'], {'part_1': '오늘부터'})
            return {'part_1': '오늘부터'}
        result = tr.phrases.complete_in_parts(text, tr.phrases.parts(text, 'ko'), 'ko-je', '',
                                              generate, confirmed=tr.confirmed_retry_clauses(context))
        self.assertEqual(result, '오늘부터 일헴수다. 제 이름은 서진이우다. 잘 부탁드림수다')

    def test_introduction_preserves_the_result_statement_and_polite_request(self):
        guides = tr.clause_guides('이번에 전학 오게 되었습니다. 잘 부탁드립니다.')
        self.assertEqual(len(guides), 2)
        self.assertIn('과거', guides[0]['기능'])
        self.assertEqual(guides[1]['참고 표현']['잘 부탁드립니다'], '잘 부탁드림수다')
        self.assertTrue(tr.check_clauses(guides, '이번에 전학 옵서. 잘 부탁드림수다.'))
        self.assertTrue(tr.check_clauses(guides, '이번에 전학 옵서 뒈엇수다. 잘 부탁드림수다.'))
        self.assertTrue(tr.check_clauses(guides, '이번에 전학 오게 뒈엇수다. 잘 부탁드려.'))
        self.assertFalse(tr.check_clauses(guides, '이번에 전학 오게 뒈엇수다. 잘 부탁드림수다.'))
        work = tr.clause_guides('이번에 일하게 되었습니다.')
        self.assertTrue(tr.check_clauses(work, '이번에 일게 뒈엇수다.'))

    def test_copy_retry_looks_up_the_same_inflected_ending_and_mood(self):
        self.assertIn('두 개라', tr.ending_example('주머니에 열쇠가 두 개야.'))
        question = tr.ending_example('열쇠가 두 개야?')
        self.assertNotIn('두 개라.”', question)

    def test_an_unseen_final_word_can_borrow_an_attested_inflection(self):
        self.assertIn('프로그램이우다', tr.ending_example('오래 준비한 프로그램입니다.'))
        self.assertIn('했습니다.', tr.ending_example('입장 기록을 백업했습니다.'))
        self.assertFalse(tr.ending_example('새 프로그램입니다?'))
        grammar = lambda s: tr.retrieval.final_inflection(s)[0]
        self.assertNotEqual(grammar('등록합니다.'), grammar('등록했습니다.'))
        self.assertNotEqual(grammar('등록했습니다.'), grammar('등록하셨습니다.'))
        self.assertNotEqual(grammar('등록입니다.'), grammar('등록이 아닙니다.'))

    def test_nominal_cause_and_polite_statement_use_actual_parallel_rows(self):
        with closing(sqlite3.connect(tr.INDEX.as_uri() + '?mode=ro', uri=True)) as db:
            examples = tr.retrieval.copula_examples(db, '동네 방송이라서 애써 준비한 프로그램입니다.')
            self.assertEqual([e['명사를 그대로 쓸 때'] for e in examples], ['방송이라부난', '프로그램이우다'])
            for ex in examples:
                source, number = ex['출처'].split(' #')
                row = db.execute('SELECT source, ko, je FROM pair WHERE id=?', (number,)).fetchone()
                self.assertEqual(row, (source, ex['용례 원문'], ex['용례 번역']))
            vowel = tr.retrieval.copula_examples(db, '휴가라서 가져온 자료입니다.')
            self.assertEqual([e['명사를 그대로 쓸 때'] for e in vowel], ['휴가라부난', '자료우다'])
            for s in ('사과를 골라서 먹어요.', '마음이 놓입니다.', '책이 아닙니다.', '책입니다?'):
                self.assertEqual(tr.retrieval.copula_examples(db, s), [])

    def test_genuinely_shared_language_and_names_can_be_kept(self):
        with tempfile.TemporaryDirectory() as folder:
            index = Path(folder) / 'shared.db'
            with closing(sqlite3.connect(index)) as db:
                db.execute('CREATE TABLE pair(ko_key, je_key)')
                db.execute("INSERT INTO pair VALUES ('같이 가', '같이 가')")
                db.commit()
            with patch.object(tr, 'INDEX', index):
                for shared in ('같이 가.', '제주공항 2층', '네.', '제주시, 서귀포시'):
                    self.assertEqual(tr.copied_korean_sentences(shared, shared), [])
                context = {'입력 문장': '도안을 다시 출력했어요.', '참고 용례': [], '어휘 풀이': {}}
                with patch.object(tr, 'ollama_json', return_value=dict.fromkeys(tr.CHECKS, True)):
                    self.assertEqual(tr.check_sentence(context, context['입력 문장'], 'je-ko'), '')

    def test_reported_command_direct_request_and_past_report(self):
        def render(s):
            return list(tr.phrases.translations(s, tr.phrases.parts(s, 'ko')).values())
        self.assertIn('오렌 하션마씨', render('관장님이 일찍 오라고 하셨어요.'))
        self.assertIn('들어옵서', render('손님, 이쪽으로 들어오세요.'))
        self.assertIn('오렌 헤마씨', render('안내소에서 배지를 받으러 오래요.'))
        self.assertIn('고친덴 헷수다', render('언니가 다음 주에 문을 고친다고 했어요.'))
        self.assertFalse(render('어머니가 지금 들어오세요.'))
        self.assertFalse(render('조리 시간이 생각보다 오래요.'))
        self.assertFalse(render('음료 이름은 카카오라고 하셨어요.'))
        self.assertFalse(render('내가 강아지를 맡아 줄래.'))


if __name__ == '__main__':
    unittest.main()
