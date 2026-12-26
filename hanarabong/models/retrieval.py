"""Index standard Korean predicates and conversational context alongside the parallel texts."""
import fcntl
import os
import re
import sqlite3
import tempfile
from collections import Counter
from contextlib import closing
from difflib import SequenceMatcher
from functools import lru_cache
from pathlib import Path

# The side index is disposable. The authoritative translations stay in pair.
VERSION = '4-kiwi-0.22.2'
MAX_CLAUSES = 8
PUNCT = '.!?。！？'
TOPICS = {'아빠': '부모', '아버지': '부모', '엄마': '부모', '어머니': '부모',
          '같이': '동행', '함께': '동행', '먹': '식사', '드시': '식사', '식사': '식사'}
LESS_SPECIFIC = {'하', '되', '있', '없', '보', '것', '거', '수', '저', '나', '당신'}
INTENT_CONDITION = re.compile(r'(?:으?려면|려고\s*하면)(?=은?(?:\W|$)|요)')
QUOTED_REQUEST = re.compile(r'달라고(?=\s|하|해|했|할|$)')
JEJU_CONSTRUCTIONS = {'quotedrequest': re.compile(r'달[렌랜렝]'),
                      'intentcondition': re.compile(r'[젠잰]\s*[허하](?:민|면|믄)')}
EXPOSITORY_ENDINGS = {
    'explanation': re.compile(r'(?:는|던|[은한된진인간온난])\s*(?:것이다|거다|것입니다|겁니다)$'),
    'obligation': re.compile(r'야\s*(?:한다|된다|합니다|됩니다)$'),
    'definition': re.compile(r'(?:라는|다는|란|는)\s*(?:뜻|의미)(?:이다|입니다)$|(?:을|를)\s*(?:뜻|의미)(?:한다|합니다)$'),
}


def exposition(text):
    ending = text.rstrip().rstrip('.。!！').rstrip()
    return next((kind for kind, pattern in EXPOSITORY_ENDINGS.items() if pattern.search(ending)), None)


GIVING = re.compile(r'(?<!\w)(준다|주세요|주십시오)\s*[.!。！]*$')
GIVE_REQUEST = re.compile(r'(?:줍[서써슈]|주십시오|주시오|주세요)(?:예|양|게)?[.!。！]*$')
GIVE_STATEMENT = re.compile(r'준다(?:게)?[.!。！]*$')


def giving_examples(db, text):
    """Choose an attested sentence ending for describing a gift or asking for one."""
    results = []
    for clause in re.findall(r'[^.!?。！？]+[.!?。！？]*', text):
        match = GIVING.search(clause)
        if not match:
            continue
        word = match[1]
        statement = word == '준다'
        item = {'구절': clause.strip(), '기능': '주는 일을 설명하는 평서문' if statement else '달라는 부탁'}
        rows = db.execute("""SELECT source,id,ko,je FROM pair WHERE id IN
            (SELECT rowid FROM search WHERE search MATCH ?) AND ko_key LIKE ?
            AND ko_key!=je_key AND source IN ('JIT','AI Hub') ORDER BY length(ko),id LIMIT 32""",
                          ('ko:"w' + word + '"', '% ' + word))
        for source, rowid, ko, je in rows:
            a = re.split('[.!?。！？]', ko.rstrip(PUNCT))[-1].strip()
            b = re.split('[.!?。！？]', je.rstrip(PUNCT))[-1].strip()
            if (GIVE_STATEMENT if statement else GIVE_REQUEST).search(b):
                item.update(원문=a, 번역=b, 출처=f'{source} #{rowid}')
                break
        results.append(item)
    return results


def giving_issue(source, draft):
    # Check the corresponding sentence only. A speaker can describe one gift
    # and then ask for another in the same input.
    if not re.search(r'준다|주세요|주십시오', source):
        return ''
    originals = re.findall(r'[^.!?。！？]+[.!?。！？]*', source)
    targets = re.findall(r'[^.!?。！？]+[.!?。！？]*', draft)
    pairs = zip(originals, targets) if len(originals) == len(targets) else zip(originals[-1:], targets[-1:])
    for original, target in pairs:
        ending = GIVING.search(original)
        if ending and ending[1] == '준다' and GIVE_REQUEST.search(target.strip()):
            return '원문은 주는 일을 설명합니다. 이 문장의 말끝을 부탁형에서 평서형으로 고치세요.'
        if ending and ending[1] != '준다' and GIVE_STATEMENT.search(target.strip()):
            return '원문은 달라는 부탁입니다. 이 문장의 말끝에 요청과 높임을 보존하세요.'
    return ''


@lru_cache(maxsize=1)
def analyzer():
    from kiwipiepy import Kiwi
    return Kiwi(num_workers=1)


# The reporting particle belongs to the preceding utterance even without quotes.
REPORTING = re.compile(r'(?:라고|라며|라면서|라고는|라고도|라는|라니|하고|하며|하면서)(?=\s|$)')
WH_COPULA = re.compile(r'(?:어디|누구(?:\s*(?:거|것))?|언제|무엇|뭐|몇\s*시)(?:예요|에요|이에요|야|이야)$')
QUOTE_PAIRS = dict(zip('“‘「『(（"\'', '”’」』)）"\''))


def protected_offsets(text):
    stack, offsets = [], set()
    for i, char in enumerate(text):
        if stack and char == stack[-1]:
            offsets.add(i)
            stack.pop()
        elif char in QUOTE_PAIRS:
            stack.append(QUOTE_PAIRS[char])
        if stack:
            offsets.add(i)
    return offsets


def clauses(text):
    """Split unpunctuated turns at final endings, preserving direct quotations."""
    if any(c in text for c in '"“”‘’「」'):
        return [text]
    breaks = set()
    for token in analyzer().tokenize(text):
        end = token.start + token.len
        if token.tag == 'SF' or (token.tag == 'EF' and end < len(text) and text[end].isspace()
                                 and not REPORTING.match(text[end:].lstrip())):
            breaks.add(end)
    parts, start = [], 0
    for end in sorted(breaks | {len(text)}):
        piece = text[start:end].strip()
        if piece and piece.strip(PUNCT):
            parts.append(piece)
        start = end
    return parts


def restore_sentence_stops(text):
    """Recover boundaries between complete turns while keeping quoted speech together."""
    protected = protected_offsets(text)
    tokens = analyzer().tokenize(text)
    endings = []
    for i, token in enumerate(tokens):
        if token.end - 1 in protected:
            continue
        if token.tag == 'SF':
            endings.append((token.end, 'SF', ''))
            continue
        # Kiwi sometimes analyses the promise in "내가 갈게 너는 …" as a connective.
        promise = token.tag == 'EC' and token.form in ('ᆯ게', '을게') and re.match(
            r'\s+(?:너는|넌|너희는|당신은|저는|나는|우리는|우린)\s', text[token.end:])
        # Without a stop Kiwi can tag the same polite ending as connective,
        # or read the final 요 as a determiner modifying the following noun.
        polite = (token.tag == 'EC' and (token.form in ('어요', '아요', '여요', '에요', '예요')
                                         or text[:token.end].endswith('게요'))
                  or token.tag == 'MM' and token.form == '요' and i > 0
                  and tokens[i-1].tag == 'EC' and tokens[i-1].end == token.start)
        # -자 can introduce a consequence (문을 열자 개가 나왔다). Two
        # suggestions in succession instead repeat the imperative speech act.
        casual = token.tag == 'EC' and (
            token.form in ('ᆯ래', '을래')
            or token.form == '자' and re.fullmatch(r'[^.!?。！？]*자\s*[.!。！]?', text[token.end:])
            and not any(t.form in ('었', '았') and t.tag == 'EP' for t in tokens[i+1:])
            or token.end == len(text) and token.form in ('어', '아')
            or token.form == '어' and i and tokens[i-1].form in ('있', '없')
            and re.search(r'에(?:는|도)?\s+(?:있어|없어)$', text[:token.end])
            and (i+1 == len(tokens) or tokens[i+1].tag != 'VX'
                 or re.match(r'\s+\S+\s+때(?:\s|$)', text[token.end:])))
        if token.tag != 'EF' and not (promise or polite or casual):
            continue
        end = token.end
        if i+1 < len(tokens) and tokens[i+1].start == end and tokens[i+1].form == '요' and tokens[i+1].tag == 'JX':
            end = tokens[i+1].end
        endings.append((end, 'EF', token.form))

    pieces = []
    start = 0
    for i, (end, tag, form) in enumerate(endings):
        if tag == 'SF':
            pieces.append(text[start:end])
            start = end
            continue
        if end < len(text):
            if i+1 == len(endings) or endings[i+1][1] == 'SF' or not text[end:end+1].isspace():
                continue
            following = text[end:].lstrip()
            if not following[:1].isalnum() or REPORTING.match(following):
                continue
        turn = text[start:end]
        polite_request = turn.endswith('주실 수 있어요') and not any(
            start <= t.start < end and (t.tag == 'JKS' or t.tag == 'JX' and t.form in ('은', '는'))
            for t in tokens)
        # A casual past ending alone is ambiguous. A speaker still waiting at
        # a location supplies evidence for asking about the other's event.
        waiting = (re.search(r'(?:끝났어|도착했어|출발했어|시작했어|왔어)$', turn)
                   and not re.search(r'(?:나는|내가|우리가|우리는)\s', turn)
                   and re.match(r'\s+(?:나는|난|나)\s+아직\s+[^.!?]{1,24}(?:앞|밖|안|입구|역|집)(?:이?야|에)', text[end:]))
        request = form in ('ᆯ래', '을래', 'ᆯ래요', '을래요') and (
            re.search(r'(?<!\w)(?:너|넌|너는)\s', turn)
            or turn.endswith(('줄래', '줄래요')) and not re.search(r'(?<!\w)(?:나|나는|내가|난|나도)\s', turn))
        question = (form in ('ᆸ니까', '습니까', '나요', 'ᆫ가요', '은가요', '는가요', 'ᆯ까요', '을까요')
                    or WH_COPULA.search(turn)
                    or waiting or request
                    or turn.endswith('죠') and re.search(r'어떻게|어디|누구|언제|무엇', turn)
                    or re.fullmatch(r'\s*혹시\s+(?!몰라|해서)[^,.!?。！？]*셨어요', turn)
                    or polite_request)
        if question:
            mark = '?'
        elif end < len(text) and (form in ('ᆸ니다', '습니다', '네요', '군요', '는군요', 'ᆯ게', '을게',
                                            '어', '아', '야', '이야', '자', 'ᆯ래', '을래')
                                  or turn.endswith('요')):
            mark = '.'
        else:
            continue
        pieces.append(turn + mark)
        start = end
    return ''.join(pieces) + text[start:]


def copula_examples(db, text):
    """Find parallel examples for a nominal cause or polite predicate, across noun stems."""
    if not re.search(r'라서|입니다', text):
        return []
    tokens = analyzer().tokenize(text)
    examples = []
    seen = set()
    for noun, copula, ending in zip(tokens, tokens[1:], tokens[2:]):
        if copula.tag != 'VCP' or noun.tag not in ('NNG', 'NNP') or not copula.start:
            continue
        last = text[copula.start-1]
        if not re.fullmatch('[가-힣]', last):
            continue  # A number or acronym needs its pronunciation to choose the ending.
        end = ending.start + ending.len
        form = text[copula.start:end]
        if form in ('라서', '이라서') and ending.tag == 'EC' and re.match(r'[\s,，]+[^\s,.!?。！？]', text[end:]):
            meaning, target = '앞 구절이 뒤 구절의 이유', form[:-1] + '부난'
        elif form == '입니다' and ending.tag == 'EF' and re.match(r'\s*(?:[.!。！]|$)', text[end:]):
            meaning = '명사로 정중하게 설명하는 평서문'
            target = '이우다' if (ord(last) - 0xac00) % 28 else '우다'
        else:
            continue
        span = text[noun.start:end]
        if span in seen:
            continue
        seen.add(span)
        # Search by the ending's bigram. Prefer the same noun if available, then
        # a short example with a matching vowel/consonant ending on the noun.
        rows = db.execute("""SELECT id, source, ko, je FROM pair
            WHERE id IN (SELECT rowid FROM search WHERE search MATCH ?)
              AND rtrim(ko, '.!。！ ') LIKE ? AND rtrim(je, '.!。！ ') LIKE ?
            ORDER BY (rtrim(ko, '.!。！ ') LIKE ?) DESC, length(ko), frequency DESC, id
            LIMIT 24""", ('ko:"g' + form[:2] + '"', '%' + form, '%' + target, '%' + span))
        for row_id, source, ko, je in rows:
            if len(ko) > 75 or (target in ('우다', '라부난') and je.rstrip('.!。！ ').endswith('이' + target)):
                continue
            parts = [t for t in analyzer().tokenize(ko) if t.tag != 'SF']
            if len(parts) < 2 or parts[-2].tag != 'VCP' or parts[-1].form != ending.form:
                continue
            examples.append({'적용할 구절': span, '뜻의 초점': meaning, '용례 원문': ko,
                             '용례 번역': je, '명사를 그대로 쓸 때': text[noun.start:copula.start] + target,
                             '출처': f'{source} #{row_id}'})
            break
        if len(examples) >= MAX_CLAUSES:
            break
    return examples


def predicate_forms(text):
    """Keep the full written word and its analysis, including tense and honorifics."""
    tokens = analyzer().tokenize(text)
    forms = []
    for match in re.finditer(r'(?<!\w)[가-힣]+(?!\w)', text):
        parts = [t for t in tokens if match.start() <= t.start < match.end()]
        if not parts or parts[-1].tag not in ('EC', 'EF', 'ETM'):
            continue
        head = parts[0].tag.partition('-')[0]
        derived = head in ('NNG', 'NNP', 'XR') and any(t.tag in ('XSV', 'XSA') for t in parts[1:])
        if head not in ('VV', 'VA') and not derived:
            continue
        if any(t.tag == 'VX' and t.start >= match.end() and not text[match.end():t.start].strip()
               for t in tokens):
            continue  # 먹고 싶다 / 먹고 있다 need the following auxiliary.
        shape = tuple((t.form, t.tag) for t in parts)
        # A question (including an echoed fragment) may use the same written ending.
        question = text[match.end():].lstrip().startswith(('?', '？'))
        nearby = {t.form for t in tokens if t.sent_position == parts[0].sent_position
                  and 0 < abs(t.word_position - parts[0].word_position) <= 3
                  and t.tag.partition('-')[0] in ('NNG', 'NNP', 'VV', 'VA', 'MAG')
                  and t.form not in LESS_SPECIFIC}
        previous_noun = next((t.form for t in reversed(tokens) if t.sent_position == parts[0].sent_position
                              and t.word_position == parts[0].word_position - 1 and t.tag in ('NNG', 'NNP')), '')
        forms.append((match, shape, question, nearby, previous_noun))
    return forms


def predicate_examples(db, text, covered=()):
    """Retrieve attested inflections before examples that only share a topic."""
    examples = []
    word_counts = Counter(re.findall(r'\w+', text))
    searched = 0
    for match, shape, question, nearby, argument in predicate_forms(text):
        word = match[0]
        if word_counts[word] > 1 or any(p.start < match.end() and match.start() < p.end for p in covered):
            continue
        searched += 1
        # Use the existing whole-word index. Rank nearby vocabulary before
        # applying the candidate limit, then verify morphology in the actual sentence.
        anchors = sorted(nearby, key=lambda x: (-len(x), x))[:6]
        overlap = ' + '.join('(instr(ko, ?) > 0)' for _ in anchors) or '0.0'
        rows = db.execute(f"""SELECT id,source,ko,je,frequency FROM pair WHERE id IN
            (SELECT rowid FROM search WHERE search MATCH ?) AND source IN ('JIT','AI Hub')
            AND length(ko)<=90 AND length(je)<=110 AND ko_key!=je_key
            ORDER BY (rtrim(ko_key, '.!?。！？')=?) DESC, (instr(ko, ?) > 0) DESC,
                     ({overlap}) DESC, length(ko),frequency DESC,id LIMIT 24""",
                          ('ko:"w' + word + '"', word, argument, *anchors))
        best_score, best = (), None
        for rowid, source, ko, je, frequency in rows:
            direct = ko.strip(PUNCT + ' ') == word and bool(re.fullmatch(r'[가-힣ᄀ-ᇿㆍ]+', je.strip(PUNCT + ' ')))
            for found, other_shape, other_question, context, other_argument in predicate_forms(ko):
                if found[0] != word or shape != other_shape or question != other_question:
                    continue
                shared = nearby & context
                if not direct and (not (shared - {'안', '못'}) or shape[0][0] in LESS_SPECIFIC
                                   or (argument and argument != other_argument)
                                   or (nearby & {'안', '못'}) != (context & {'안', '못'})):
                    continue
                target = je.strip(PUNCT + ' ') if direct else aligned_predicate(word, shape[-1][0], ko, je)
                if not target or target == word:
                    continue
                score = (direct, not target.startswith(word), len(shared), -len(ko), frequency, -rowid)
                if score > best_score:
                    best_score = score
                    best = {'구절': word, '대응': target, '원문': ko, '번역': je, '출처': f'{source} #{rowid}'}
        if best:
            examples.append((best_score, best))
        if searched >= MAX_CLAUSES:
            break
    return [item for _, item in sorted(examples, key=lambda pair: pair[0], reverse=True)[:4]]


def aligned_predicate(word, ending, ko, je):
    """Identify the attested target token without borrowing another clause's ending."""
    source, target = re.findall(r'\w+', ko), re.findall(r'\w+', je)
    if source.count(word) != 1:
        return ''
    if ending in ('면', '으면'):
        matches = [w for w in target if re.fullmatch(re.escape(word[:-1]) + r'(?:민|믄)(?:은|이)?', w)]
        if len(matches) == 1:
            return matches[0]
    # Require an isolated one-word substitution between shared context (or
    # a sentence edge). Skip multiword replacements with uncertain alignment.
    for op, i, j, a, b in SequenceMatcher(None, source, target, autojunk=False).get_opcodes():
        if op == 'replace' and j == i+1 and b == a+1 and source[i] == word:
            return target[a]
    return ''


def predicate_issue(examples, draft, index):
    """Recheck a contracted stem before -민 when the selected pair supports the plain stem."""
    for item in examples:
        word, target = item['구절'], item.get('대응', '')
        if not word.endswith('면') or target != word[:-1] + '민':
            continue
        stem = word[:-1]
        contracted = analyzer().join([(stem, 'VV'), ('어', 'EC')])
        if contracted == stem:
            continue
        for form in re.findall(r'(?<!\w)' + re.escape(contracted) + r'민(?:이|은)?(?!\w)', draft):
            # A longer attested dialect variant is legitimate even if it differs from the short example.
            with closing(sqlite3.connect(index.as_uri() + '?mode=ro', uri=True)) as db:
                used = db.execute("""SELECT 1 FROM search JOIN pair ON pair.id=search.rowid
                    WHERE search MATCH ? AND source IN ('JIT','AI Hub') LIMIT 1""",
                                  (f'ko:"w{word}" AND je:"w{form}"',)).fetchone()
            if not used:
                return f"‘{form}’의 어간과 조건 어미를 다시 확인하세요. {item['출처']}에서 확인한 ‘{word}’의 대응은 ‘{target}’입니다."
    return ''


def final_inflection(text):
    """Compare predicate type, auxiliaries, tense, honorifics and final ending."""
    tokens = [t for t in analyzer().tokenize(text) if t.tag != 'SF']
    if not tokens or tokens[-1].tag != 'EF':
        return (), ''
    i = len(tokens) - 2
    while i >= 0 and tokens[i].tag == 'EP':
        i -= 1
    if i < 0:
        return (), ''
    stem = tokens[i]
    signature = (stem.tag.split('-')[0], stem.form if stem.tag == 'VX' else '',
                 tuple(t.form for t in tokens[i+1:]))
    start = stem.start if stem.tag in ('VCP', 'VCN', 'XSV', 'XSA', 'VX') else max(stem.end, tokens[i+1].start)
    return signature, text[start:tokens[-1].end]


def features(text, tokens):
    content, grammar = set(), set()
    last_ending = ''
    for i, token in enumerate(tokens):
        form, tag = token.form, token.tag.partition('-')[0]
        if tag in ('VV', 'VA'):
            content.add('v' + form)
        elif tag in ('NNG', 'NNP', 'SL', 'MAG', 'NP'):
            content.add('n' + form)
        if tag == 'XSV' and i and tokens[i-1].tag in ('NNG', 'NNP'):
            content.add('v' + tokens[i-1].form + form)
        if tag == 'VX' and form == '하' and i >= 2 and tokens[i-2].form in ('좋', '싫'):
            stem = tokens[i-2].form
            content.discard('v' + stem)
            content.add('v' + ('좋아하' if stem == '좋' else '싫어하'))
        if form in TOPICS:
            content.add('t' + TOPICS[form])
        if tag == 'EP' and ('었' in form or '았' in form or '였' in form):
            grammar.add('past')
        if tag == 'VX' and form == '있':
            grammar.add('ongoing')
        if (tag == 'MAG' and form in ('안', '못')) or (tag == 'VX' and form == '않'):
            grammar.add('negative')
        if tag == 'EF':
            last_ending = form
    if last_ending:
        polite = re.search(r'요$|니다$|니까$|시오$|십시오$', last_ending) or text.rstrip(PUNCT).endswith('요')
        grammar.add('polite' if polite else 'plain')
    if re.search(r'(?:[는간한된온란]대|[느다냐]고)(?:요)?[?？]$', text):
        grammar.add('reported')
    if INTENT_CONDITION.search(text):
        grammar.add('intentcondition')
    if QUOTED_REQUEST.search(text):
        grammar.add('quotedrequest')
    if re.search(r'(?:으러|[가보사먹으]러|으래)\s+가', text) or any(t.tag == 'EC' and t.form in ('러','으러') for t in tokens):
        grammar.add('purpose')
    if re.search(r'주\s*(?:시겠|실래|실 수|세요|십시오|겠니|겠어|겠냐|시렵)', text):
        grammar.add('request')
    if re.search(r'(?:을래|[갈볼할실을릴줄낼올]래|까요|을까|갈까|볼까)(?:요)?\s*[?？.!]?$', text):
        if last_ending and ('래' in last_ending or '까' in last_ending):
            grammar.add('volition')
    if ('t동행' in content and ('volition' in grammar or 'v가' in content or 'v오' in content)):
        grammar.add('together')
    if '?' in text or '？' in text or '습니까' in last_ending or 'request' in grammar:
        grammar.add('question')
    form = exposition(text)
    if form:
        grammar.add(form)
    return content, grammar


def index_path(base):
    return base.with_name('translation-context.sqlite3')


def signature(base):
    st = base.stat()
    return f'{VERSION}:{st.st_ino}:{st.st_mtime_ns}:{st.st_size}'


def build(base):
    path = index_path(base)
    with path.with_suffix('.lock').open('a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        version = signature(base)
        if path.exists():
            with closing(sqlite3.connect(path.as_uri() + '?mode=ro', uri=True)) as db:
                if db.execute('SELECT version FROM meta').fetchone() == (version,):
                    return
        with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as file:
            temp = Path(file.name)
        try:
            with closing(sqlite3.connect(base.as_uri() + '?mode=ro', uri=True)) as corpus, closing(sqlite3.connect(temp)) as db:
                db.execute('CREATE VIRTUAL TABLE context USING fts5(content, grammar)')
                db.execute('CREATE TABLE meta(version TEXT)')
                rows = corpus.execute('SELECT id,ko FROM pair WHERE je_key != ko_key AND length(ko)<=100 ORDER BY id')
                while batch := rows.fetchmany(1000):
                    documents = []
                    for (rowid, text), tokens in zip(batch, analyzer().tokenize([r[1] for r in batch])):
                        content, grammar = features(text, tokens)
                        documents.append((rowid, ' '.join(sorted(content)), ' '.join(sorted(grammar))))
                    db.executemany('INSERT INTO context(rowid,content,grammar) VALUES(?,?,?)', documents)
                db.execute("INSERT INTO context(context) VALUES('optimize')")
                db.execute('INSERT INTO meta VALUES(?)', (version,))
                db.commit()
            if signature(base) != version:
                raise RuntimeError('번역 색인이 갱신됐습니다. 문맥 색인 생성을 다시 실행하세요.')
            os.replace(temp, path)
        finally:
            temp.unlink(missing_ok=True)


def find_examples(db, base, text):
    """Search each clause, then compare its predicate, aspect, speech act and register."""
    db.execute('ATTACH DATABASE ? AS ctx', (index_path(base).as_uri() + '?mode=ro',))
    if db.execute('SELECT version FROM ctx.meta').fetchone() != (signature(base),):
        return []
    result = []
    parts = clauses(text)
    for part in (parts if len(parts) <= MAX_CLAUSES else parts[:4] + parts[-4:]):
        query, context = features(part, analyzer().tokenize(part))
        terms = {t for t in query if t[1:] not in LESS_SPECIFIC} or query
        if not terms:
            continue
        def disjunction(tokens):
            return '(' + ' OR '.join('"' + t.replace('"', '""') + '"' for t in sorted(tokens)) + ')'
        expression = 'content:' + disjunction(terms)
        queries = [expression]
        if context:
            queries.insert(0, expression + ' AND grammar:' + disjunction(context))
        verbs = {v for v in terms if v.startswith('v')}
        acts = context & {'request', 'reported', 'volition', 'purpose', 'quotedrequest', 'intentcondition'}
        if acts and verbs:
            queries.insert(0, 'content:' + disjunction(verbs) + ' AND grammar:' + disjunction(acts))
        for construction in sorted(acts & {'quotedrequest', 'intentcondition'}):
            queries.append('grammar:"' + construction + '"')
        form = exposition(part)
        if form:
            # A shared topic cannot turn an uncertain interview remark into a
            # suitable example for an assertion. Look up the construction itself.
            grammar_query = 'grammar:"' + form + '"'
            register = context & {'plain', 'polite'}
            if register:
                grammar_query += ' AND grammar:' + disjunction(register)
            queries = [expression + ' AND ' + grammar_query, grammar_query]
        candidates = {}
        for search in queries:
            rows = db.execute('''SELECT pair.id,source,ko,je,context.content,context.grammar
                FROM ctx.context JOIN pair ON pair.id=context.rowid WHERE context MATCH ?
                ORDER BY bm25(context, 3, 1) LIMIT 60''', (search,))
            for rowid, source, ko, je, words, tags in rows:
                overlap = set(words.split()) & terms
                flags = set(tags.split())
                weight = sum(4 if t.startswith('v') else 2 for t in overlap)
                if verbs and not overlap & verbs:
                    weight -= 6
                conflicts = {'negative', 'past', 'ongoing', 'request', 'together', 'volition', 'purpose', 'reported',
                             'quotedrequest', 'intentcondition'}
                weight += 2 * len(flags & context) - 3 * len((flags ^ context) & conflicts)
                weight += 4 * len(acts & flags) + (8 if form else 0)
                for construction, pattern in JEJU_CONSTRUCTIONS.items():
                    if construction in acts and construction in flags:
                        weight += 8 if pattern.search(je) else -4
                weight -= len(ko) // 25
                if {'plain', 'polite'} <= flags | context and not {'plain', 'polite'} & flags & context:
                    weight -= 3
                candidates[rowid] = (weight, len(overlap), -len(ko), source, ko, je)
        chosen = []
        ranked = sorted(candidates.values(), reverse=True)
        for score, _, _, source, ko, je in ranked:
            if score <= 0 or score < ranked[0][0] - 5:
                break
            if any(SequenceMatcher(None, ko, seen[1]).ratio() >= .83 for seen in chosen):
                continue
            chosen.append((source, ko, je))
            if len(chosen) == (4 if len(parts) == 1 else 2):
                break
        result.extend(chosen)
    return list(dict.fromkeys(result))


if __name__ == '__main__':
    from hanarabong.catalog import HERE
    build(HERE / 'runtime/translations.sqlite3')
