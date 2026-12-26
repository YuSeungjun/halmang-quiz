"""Regression checks for the reference PDF corrections and experiment switch."""
import json
import os
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from hanarabong.models import book_lexicon
from hanarabong.models import dictionary_retrieval as lexical
from hanarabong.models import translation


@unittest.skipUnless(lexical.DATASET.is_file(), 'build the audited learner dictionary first')
class BookAuditTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with lexical.DATASET.open(encoding='utf-8') as file:
            cls.records = [row for line in file if (row := json.loads(line))['source'] == lexical.BOOK]
        cls.words = {row['headword']: row for row in cls.records}

    def test_old_script_in_headwords_and_definitions(self):
        for head, page, phrase in [('ᄁᆞᆫᄁᆞᆫ', 147, '근심하는 모양'),
                                   ('ᄇᆞᆼ댕이', 478, '콩-바구미'), ('ᄋᆢᇁ', 726, '옆. 근처.')]:
            with self.subTest(head=head):
                row = self.words[head]
                self.assertEqual(row['page'], page)
                self.assertIn(phrase, row['text'])
                self.assertFalse(row['issues'])

    def test_photo_caption_and_printed_cross_reference(self):
        self.assertEqual(self.words['글겡이2']['text'], '갈퀴. [전역]')
        source = self.words['갯-ᄀᆞᆺ']
        self.assertEqual(source['senses'][0]['aliases'], ['개-ᄀᆞᆺ'])
        entries = book_lexicon.read_dataset(lexical.DATASET)[1]
        found = [r for r in entries if r['je'] == source['je']]
        self.assertTrue(any(r.get('see') == '개-ᄀᆞᆺ' and r['page'] == source['page'] for r in found))

    def test_unclear_hanja_excluded_from_search(self):
        pending = [r for r in self.records if r['issues']]
        self.assertEqual([(r['page'], r['headword']) for r in pending], [(282, '등-바데')])
        entries = book_lexicon.read_dataset(lexical.DATASET)[1]
        self.assertFalse(any(r['je'] == '등바데' for r in entries))

    def test_source_example_and_modes(self):
        with patch.dict(os.environ):
            os.environ.pop('HANARABONG_BOOK_EXPERIMENT', None)
            self.assertEqual(lexical.book_mode(), 'lookup')
        for value, expected in [('0', 'off'), ('1', 'full')]:
            with patch.dict(os.environ, HANARABONG_BOOK_EXPERIMENT=value):
                self.assertEqual(lexical.book_mode(), expected)
        result = book_lexicon.exact_example(lexical.DATASET, '멜도 베설 싯나.', 'je', 'ko')
        self.assertEqual((result['text'], result['evidence'][0]['page']), ('멸치도 창자가 있다.', 363))

    def test_production_lookup_precedes_model_and_other_examples(self):
        with patch.dict(os.environ):
            os.environ.pop('HANARABONG_BOOK_EXPERIMENT', None)
            with patch.object(translation, 'reviewed_example', side_effect=AssertionError), \
                    patch.object(translation, 'ollama_json', side_effect=AssertionError):
                for query, direction, expected, page in [
                        ('할아버지', 'ko-je', '하르방', 869), ('ᄀᆞᆯ개비', 'je-ko', '개구리', 127),
                        ('멜도 베설 싯나.', 'je-ko', '멸치도 창자가 있다.', 363),
                        ('멸치도 창자가 있다.', 'ko-je', '멜도 베설 싯나.', 363)]:
                    result = translation.translate(query, direction)
                    self.assertEqual((result['text'], result['evidence'][0]['page']), (expected, page))
            self.assertIsNone(book_lexicon.exact_example(lexical.DATASET, '가매기 똥 케우리듯 ᄒᆞᆫ다.', 'je', 'ko'))

    def test_free_text_only_adds_missing_unambiguous_equivalent(self):
        with patch.dict(os.environ):
            os.environ.pop('HANARABONG_BOOK_EXPERIMENT', None)
            lexical.indexes.cache_clear()
            self.addCleanup(lexical.indexes.cache_clear)
            for sentence, lang, expected in [
                    ('밭에서 ᄀᆞᆯ개비를 봤어요.', 'je', {'ᄀᆞᆯ개비': '개구리'}),
                    ('동생에게 물을 주고 문을 닫았어요.', 'ko', {}),
                    ('아이가 굴메를 타고 놀았어요.', 'je', {}),
                    ('불빛이 벨롱벨롱 빛나요.', 'je', {})]:
                choices = lexical.sentence_candidates(sentence, lang)
                lexical.add_book_glosses(sentence, lang, choices, translation.sentence_terms(sentence, lang))
                dst = 'je' if lang == 'ko' else 'ko'
                self.assertEqual({k: e[dst] for k, rows in choices.items() for e in rows if e['source'] == lexical.BOOK}, expected)
