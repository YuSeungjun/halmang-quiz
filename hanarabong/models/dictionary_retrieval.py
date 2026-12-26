"""Lexical evidence for translation, with the survey site and each distinct sense preserved."""
import csv
import os
import re
import unicodedata
from collections import defaultdict
from functools import lru_cache

from hanarabong.catalog import CATALOG, PROJECT, read_json
from hanarabong.models.tools.download_dictionaries import CSV_PAGE
from hanarabong.models.book_lexicon import BOOK, read_dataset, word_indexes
from hanarabong.models.retrieval import analyzer
from hanarabong.vocabulary import PARTICLE

REGIONAL = '국립국어원 지역어 조사'
PROVINCE = '제주특별자치도 방언사전'
CSV = PROJECT / 'data/nikl-regional-vocabulary.csv'
DATASET = CSV.with_name('hanarabong-dictionary.jsonl')
HEAD = re.compile(r'[가-힣ᄀ-ᇿㆍ]+')
TOKENS = re.compile(r'[^\W_]+')
JEJU_COLUMNS = ('제주시 ', '서귀포시 ')
PROVINCE_URL = 'https://www.jeju.go.kr/culture/dialect/dictionary.htm?act=view&seq='


def book_mode():
    if not DATASET.is_file():
        return 'off'
    # Explicit 0 and 1 reproduce the two arms of the original comparison.
    return {'0': 'off', '1': 'full'}.get(os.environ.get('HANARABONG_BOOK_EXPERIMENT'), 'lookup')


def use_book():
    return book_mode() != 'off'


def survey_entries(path):
    with path.open(encoding='utf-8-sig', newline='') as file:
        reader = csv.DictReader(file)
        sites = [col for col in reader.fieldnames if col.startswith(JEJU_COLUMNS)]
        if not sites or '표준어' not in reader.fieldnames:
            raise ValueError('지역어 조사 CSV에서 표준어와 제주 조사지 열을 찾을 수 없습니다.')
        for row in reader:
            label = unicodedata.normalize('NFC', row['표준어']).strip()
            ko = re.sub(r'\([^()]*\)', '', label).strip()
            if not HEAD.fullmatch(ko):
                continue
            # The survey also elicits inflected prompts ("기슭에", "담그고")
            # but records lemma forms in those cells. They are not equivalent pairs.
            ending = analyzer().tokenize(ko)[-1]
            if ending.tag.startswith('J') or ending.tag in ('EC', 'ETM', 'ETN') or (
                    ending.tag == 'EF' and not ko.endswith('다')):
                continue
            places = defaultdict(list)
            for site in sites:
                for cell in row[site].split(','):
                    # Preserve the surveyed headword, not its parenthesized phonetic transcription.
                    je = unicodedata.normalize('NFC', re.sub(r'\(=[^()]*\)$', '', cell.strip()))
                    if HEAD.fullmatch(je):
                        places[je].append(site.split('(')[0])
            for je, locations in places.items():
                entry = dict(ko=ko, je=je, source=REGIONAL, url=CSV_PAGE, regions=list(dict.fromkeys(locations)))
                if label != ko:
                    entry['sense'] = label
                yield entry


@lru_cache(maxsize=1)
def indexes():
    by = {'ko': defaultdict(list), 'je': defaultdict(list)}
    redirects = defaultdict(set)
    if use_book():
        survey, _, _ = read_dataset(DATASET)
        for entry in survey:
            for lang in by:
                by[lang][entry[lang]].append(entry)
        if book_mode() == 'full':
            for lang, words in word_indexes(DATASET).items():
                for key, entries in words.items():
                    by[lang][key].extend(entries)
    elif CSV.is_file():
        for entry in survey_entries(CSV):
            for lang in by:
                by[lang][entry[lang]].append(entry)
    for row in read_json(CATALOG / 'sources.json')['dictionary']:
        je = unicodedata.normalize('NFC', row['siteName'])
        if not HEAD.fullmatch(je):
            continue
        gloss = re.sub(r'^(?:=[^\s.]+\.?\s*)+', '', row['contents'].strip()).strip().rstrip('.')
        if gloss.startswith('⇒'):
            redirects[je].add(gloss[1:].strip())
            continue
        # Some entries append etymology after the first definition.
        gloss = gloss.split('. ')[0].strip()
        if not gloss or len(gloss) > 64:
            continue
        entry = dict(ko=gloss, je=je, source=PROVINCE, url=PROVINCE_URL + str(row['seq']))
        by['je'][je].append(entry)
        if HEAD.fullmatch(gloss):
            by['ko'][gloss].append(entry)
    # Resolve one-hop official cross-references including homonyms at their target.
    for je, targets in redirects.items():
        for target in sorted(targets):
            for entry in by['je'].get(target, ()):
                if entry['source'] == PROVINCE and entry['je'] == target:
                    by['je'][je].append(dict(entry, je=je))
    return by


def options(term, src):
    dst = 'je' if src == 'ko' else 'ko'
    rows = sorted(indexes()[src].get(term, ()), key=lambda e: (
        e['source'] != REGIONAL, e['source'] != BOOK, bool(e.get('see')), -len(e.get('regions', ())), e[src] == e[dst]))
    distinct = {}
    for row in rows:
        key = (row[dst], row.get('sense', ''))
        if key not in distinct:
            distinct[key] = row
        elif row.get('book_examples') and 'book_examples' not in distinct[key]:
            distinct[key] = dict(distinct[key], book_examples=row['book_examples'], example_page=row['example_page'])
    return list(distinct.values())


def word_result(term, src, legacy):
    dst = 'je' if src == 'ko' else 'ko'
    choices = options(term, src)
    printed = word_indexes(DATASET)[src].get(term, ()) if book_mode() == 'lookup' else ()
    surveyed = any(e['source'] in (REGIONAL, BOOK) for e in choices)
    if not printed and legacy and (not surveyed or legacy['source'] != PROVINCE):
        return dict(kind='word', text=legacy[dst], sources=[legacy['source']], evidence=[legacy])
    if not printed and not surveyed:
        return None
    if legacy:
        choices = [legacy] + [e for e in choices if e[dst] != legacy[dst] or e['source'] != legacy['source']]
    if printed:
        # Prefer the taught or surveyed variant when the book also attests it.
        known = [e[dst] for e in choices]
        printed = sorted(printed, key=lambda e: (bool(e.get('see')), known.index(e[dst]) if e[dst] in known else len(known)))
        if (legacy and legacy['source'] != PROVINCE and printed[0][dst] == legacy[dst]
                and (src == 'ko' or all(e[dst] == legacy[dst] for e in printed))):
            citations = [printed[0], legacy]
            return dict(kind='word', text=printed[0][dst], sources=[e['source'] for e in citations], evidence=citations)
        choices = [*printed, *choices]
    # With no sentence, retain distinct senses (or survey variants) instead of
    # choosing the first corpus hit. Keep qualified Korean glosses in the answer.
    labels = list(dict.fromkeys(e.get('sense', e[dst]) if src == 'je' else e[dst] for e in choices))
    if src == 'ko' and not any('sense' in e for e in choices):
        labels = labels[:1]
    if printed:
        shown = set(labels[:5])
        choices = [e for e in choices if (e.get('sense', e[dst]) if src == 'je' else e[dst]) in shown]
    return dict(kind='word', text=' / '.join(labels[:5]),
                sources=list(dict.fromkeys(e['source'] for e in choices[:6])), evidence=choices[:6])


def sentence_candidates(text, src):
    keys = []
    index = indexes()[src]
    for word in TOKENS.findall(text):
        base = PARTICLE.sub('', word)
        term = word if word in index else base
        if term in index and (len(term) > 1 or term != word):
            keys.append(term)
    if src == 'ko':
        for token in analyzer().tokenize(text):
            if (token.tag.partition('-')[0] in ('VV', 'VA')
                    and (token.start == 0 or not text[token.start - 1].isalnum())):
                term = token.form + '다'
                if term in index:
                    keys.append(term)
    result = {}
    for term in dict.fromkeys(keys):
        choices = options(term, src)
        if choices:
            result[term] = choices[:4]
        if len(result) >= 6:
            break
    return result


def add_book_glosses(text, src, candidates, existing_terms):
    """Supplement free text only for unambiguous lexical gaps, never with example sentences."""
    dst = 'ko' if src == 'je' else 'je'
    book = word_indexes(DATASET)
    # For Korean input, only common nouns can introduce a new dictionary hint.
    nouns = {t.form for t in analyzer().tokenize(text) if t.tag == 'NNG'} if src == 'ko' else None
    known = {e[src] for e in existing_terms.values()}
    for word in TOKENS.findall(text):
        if len(candidates) >= 6:
            break
        term = word if word in book[src] else PARTICLE.sub('', word)
        if (len(term) < 2 or term in known or term in indexes()[src] or term in candidates or
                term in book[dst] or (nouns is not None and term not in nouns)):
            continue
        entries = book[src].get(term, ())
        if not entries or any(e['gloss_only'] for e in entries) or len({e[dst] for e in entries}) != 1:
            continue
        entry = next((e for e in entries if not e.get('see')), entries[0])
        # A verified equivalent can guide a noun or verb; its example has a different context.
        if HEAD.fullmatch(entry[dst]) and entry[dst] != term:
            candidates[term] = [entry]


def prompt_glosses(candidates, src):
    dst = 'ko' if src == 'je' else 'je'
    return {term: [dict(뜻=e.get('sense', e['ko'])[:130], 출처=e['source'],
                        **({} if e.get('gloss_only') else {'대응': e[dst][:100]}),
                        **({'쪽': e['page'], '설명형': e['gloss_only']} if e['source'] == BOOK else {}),
                        **({'조사지': e['regions'][:2]} if 'regions' in e else {})) for e in rows]
            for term, rows in candidates.items()}


def mixed_terms(text):
    """Keep an attested Jeju word when a Korean input already has Jeju endings."""
    words = TOKENS.findall(text)
    mixed = any(w.endswith(('이우다', '헴수다', '햄수다', '줍서', '옵서', '우꽈')) or
                (w.endswith('우다') and any(t.form == '우' and t.tag.startswith('N')
                                         for t in analyzer().tokenize(w))) for w in words)
    if not mixed:
        return {}
    result = {}
    for term, rows in sentence_candidates(text, 'je').items():
        if (len(term) > 1 and term not in indexes()['ko'] and all(term != e['ko'] for e in rows)
                and any(HEAD.fullmatch(e['ko']) for e in rows)):
            result[term] = rows
    return result


def sense_examples(db, text, candidates):
    """Look for the same headword and following action, allowing surveyed Jeju variants."""
    found = {}
    words = TOKENS.findall(text)
    for word, following in zip(words, words[1:]):
        term = word if word in candidates else PARTICLE.sub('', word)
        entries = candidates.get(term, ())
        if len(entries) < 2 or not any(e['source'] in (REGIONAL, BOOK) for e in entries):
            continue
        if len([w for w in words if w == term or PARTICLE.sub('', w) == term]) != 1:
            continue
        verb = next((t.form for t in analyzer().tokenize(following) if t.tag.partition('-')[0] == 'VV'), '')
        if not verb:
            continue
        for meaning in dict.fromkeys(e['ko'] for e in entries if HEAD.fullmatch(e['ko'])):
            key = fts_term(meaning)
            query = f'ko:"{key}"'
            if len(meaning) == 1:
                query = ' OR '.join([query, *(f'ko:"g{meaning}{p}"' for p in '을를이가은는')])
            variants = {term, *(e['je'] for e in options(meaning, 'ko') if e['source'] == REGIONAL)}
            rows = db.execute("""SELECT source,id,ko,je FROM pair WHERE id IN
                (SELECT rowid FROM search WHERE search MATCH ?) AND instr(ko,?)>0
                AND length(ko)<=85 AND source IN ('JIT','AI Hub') ORDER BY length(ko),id LIMIT 48""",
                              (query, verb[0]))
            for source, rowid, ko, je in rows:
                tokens = TOKENS.findall(ko)
                if (any((noun == meaning or PARTICLE.sub('', noun) == meaning)
                        and any(t.form == verb and t.tag.partition('-')[0] == 'VV' for t in analyzer().tokenize(action))
                        for noun, action in zip(tokens, tokens[1:])) and any(observed(je, v) for v in variants)):
                    found.setdefault(term, {})[meaning] = dict(원문=je, 번역=ko, 출처=f'{source} #{rowid}')
                    break
    return found


def select_senses(text, candidates, call, witnesses=None):
    selected = {}
    checked = 0
    for term, entries in candidates.items():
        meanings = list(dict.fromkeys(e['ko'] for e in entries if not e.get('gloss_only')))
        if len(meanings) < 2 or not any(e['source'] in (REGIONAL, BOOK) for e in entries):
            continue
        words = [w for w in TOKENS.finditer(text) if w[0] == term or PARTICLE.sub('', w[0]) == term]
        if len(words) != 1:
            continue
        attested = (witnesses or {}).get(term, {})
        if len(attested) == 1:
            selected[term] = next(iter(attested))
            continue
        start, end = words[0].span()
        particle = text[start + len(term):end]
        alternatives = {}
        for number, meaning in enumerate(meanings, 1):
            suffix = particle
            if '가' <= meaning[-1] <= '힣':
                coda = (ord(meaning[-1]) - ord('가')) % 28
                for closed, open_ in [('을', '를'), ('이', '가'), ('은', '는'), ('과', '와'), ('으로', '로')]:
                    if particle in (closed, open_):
                        suffix = closed if coda and not (closed == '으로' and coda == 8) else open_
                        break
            alternatives[number] = text[:start] + meaning + suffix + text[end:]
        schema = {'type': 'object', 'properties': {'단서': {'type': 'string', 'maxLength': 100},
                  '번호': {'type': 'integer', 'enum': [0, *alternatives]}}, 'required': ['단서', '번호']}
        answer = call('표준어 문장 후보 중 동작과 대상이 현실적으로 가장 자연스럽게 어울리는 문장을 고른다. '
                      '생소한 뜻은 추측하지 않는다. 단서에 판단 이유를 짧게 적고 최종 번호를 적는다. 단서가 없으면 0이다.',
                      {'후보': alternatives, '단어와 동작이 함께 쓰인 용례': attested}, schema)
        choice = answer.get('번호')
        if type(choice) is int and choice in alternatives and answer.get('단서'):
            selected[term] = meanings[choice - 1]
        checked += 1
        if checked == 2:
            break
    return selected


def observed(text, term):
    return any(word == term or PARTICLE.sub('', word) == term for word in TOKENS.findall(text))


def utterance_act(text):
    if re.search(r'[?？]', text):
        return '질문'
    if re.search(r'(?:줍[서써]|[하주]세요|십시오|헙서)[.!。！]*$', text):
        return '요청'
    return '진술'


def fts_term(word):
    return ('w' + word) if len(word) == 1 else ('g' + word[:2])


def standard_ending(db, text):
    match = re.search(r'([가-힣]{1,14}(?:어요|아요|습니다))[.!?。！？]*$', text)
    if not match:
        return None
    word = match[1]
    if not any(t.tag.startswith(('VV', 'VA', 'VX')) for t in analyzer().tokenize(word)):
        return None
    # Include compound verbs that attest the same final form ("들어맸어요").
    found = db.execute("""SELECT source,id FROM pair WHERE id IN
        (SELECT rowid FROM search WHERE search MATCH ?) AND ko_key LIKE ? ORDER BY length(ko),id LIMIT 1""",
                       ('ko:"' + fts_term(word) + '"', '%' + word)).fetchone()
    return {'어절': word, '출처': f'{found[0]} #{found[1]}'} if found else None


def shared_nouns(db, text, candidates):
    """Keep other nouns explicitly attested with the same particle on both sides."""
    result = {}
    for word in dict.fromkeys(TOKENS.findall(text)):
        noun = PARTICLE.sub('', word)
        if noun == word or len(noun) < 2:
            continue
        surveyed = noun in indexes()['je'] or noun in candidates
        if surveyed and word[len(noun):] not in ('에', '에서'):
            continue
        rows = db.execute("""SELECT source,id,je,ko FROM pair WHERE id IN (
            SELECT rowid FROM search WHERE search MATCH ?) AND je_key!=ko_key
            ORDER BY length(ko),id LIMIT 8""", (f'je:"w{word}" AND ko:"w{word}"',))
        matches = []
        for source, rowid, je, ko in rows:
            if word in TOKENS.findall(je) and word in TOKENS.findall(ko):
                matches.append(f'{source} #{rowid}')
        if len(matches) >= (2 if surveyed else 1):
            result[noun] = matches[0]
        if len(result) == 3:
            break
    return result


def parallel_examples(db, candidates, src, text):
    """Fetch examples that attest both sides of a surveyed word in real speech."""
    dst = 'ko' if src == 'je' else 'je'
    witnesses = []
    context_words = {PARTICLE.sub('', w) for w in TOKENS.findall(text)}
    act = utterance_act(text)
    for term, choices in candidates.items():
        for item in choices:
            target = item[dst]
            if item['source'] != REGIONAL or term == target or not HEAD.fullmatch(target):
                continue
            # A one-syllable word has no bigram. Use its whole-word FTS token.
            query = f'{src}:"{fts_term(term)}" AND {dst}:"{fts_term(target)}"'
            rows = db.execute(f"""SELECT source, {src}, {dst} FROM pair WHERE id IN (
                SELECT rowid FROM search WHERE search MATCH ? LIMIT 200)
                AND source IN ('JIT','AI Hub') AND length({src}) BETWEEN 5 AND 85
                AND length({dst})<=85 ORDER BY length({src}), id LIMIT 32""", (query,))
            for source, original, translated in rows:
                if (utterance_act(original) == act and utterance_act(translated) == act
                        and observed(original, term) and observed(translated, target)):
                    example_words = {PARTICLE.sub('', w) for w in TOKENS.findall(original)}
                    overlap = len((context_words & example_words) - {term})
                    # For a homonym, a lone overlapping headword cannot select the sense.
                    if src == 'je' and len(choices) > 1 and not overlap:
                        continue
                    witnesses.append((overlap, -len(original), source, original, translated))
    return [(s, a, b) for _, _, s, a, b in sorted(set(witnesses), reverse=True)[:2]]
