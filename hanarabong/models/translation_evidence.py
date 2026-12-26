"""Check proposed translations against aligned corpus text and compare counted items."""
from collections import Counter
from contextlib import closing
from dataclasses import dataclass
from functools import lru_cache
import json
import re
import sqlite3
from hanarabong.paths import MODEL_RESOURCES
from hanarabong.models.translation_phrases import HARVEST


@lru_cache(maxsize=1)
def alignments():
    with (MODEL_RESOURCES / 'review_evidence.json').open() as file:
        return json.load(file)


def witness(row):
    return f"{row['source']} #{row['id']} 제주어 ‘{row['example_je']}’ / 표준어 ‘{row['example_ko']}’"


def term_at(text, term):
    return bool(re.search(r'(?<!\w)' + re.escape(term) +
                          r'(?=$|\W|(?:은|는|이|가|을|를|도|만|에|로|에게|한테|까지|부터|요)(?=$|\W))', text))


def related_forms(source, src):
    dst = 'ko' if src == 'je' else 'je'
    matched = [row for row in alignments() if row['kind'] == '문형' and term_at(source, row[src])]
    return ''.join(f" ‘{row[src]}’의 대응 표현 ‘{row[dst]}’도 보존하세요. {witness(row)}" for row in matched[:2])


# These unambiguous direct predicates can lose reported speech. Require an
# attested indirect counterpart AND the specific direct reading in the draft.
def report_issue(source, draft, src):
    if src == 'je':
        direct = {'잇엇젠': r'[있잇]었(?:다|어|고|지)', '준덴': r'주면', '엇덴': r'없(?:다|어|습니다)'}
        markers = r'다고|라[고는]|다는|단다|다네|다더|답니다|[었없였]대|더라고|[전말]했|들었|소문|[“”「」"]'
    else:
        direct = {'없다고': r'(?:엇|없)(?:다|어|수다)'}
        markers = r'[덴댄렌랜젠잰]|다고|[었없엇]대|[“”「」"]'
        source = re.sub(r'없대(?:요)?(?=$|[.!?\s])', '없다고', source)
    if re.search(markers, draft):
        return ''
    for row in alignments():
        pattern = direct.get(row[src])
        if pattern and term_at(source, row[src]) and re.search(pattern, draft):
            return f"원문의 전언을 직접 진술로 바꾸지 말고 다시 옮기세요. {witness(row)}"
    return ''


def confirmed_proposal(source, draft, src, span, value, index):
    if not isinstance(span, str) or not isinstance(value, str):
        return ''
    if not (0 < len(span) <= 48 and 0 < len(value) <= 48 and term_at(source, span)) or term_at(draft, value):
        return ''
    dst = 'ko' if src == 'je' else 'je'
    for row in alignments():
        if (row[src], row[dst]) == (span, value):
            return f"원문의 ‘{span}’에 대응하는 ‘{value}’의 문맥을 확인하세요. {witness(row)}"
    # A partial match on each side of a long utterance cannot verify alignment.
    # Accept additional replacements only for an entire, actually paired utterance.
    if not index or not index.is_file():
        return ''
    with closing(sqlite3.connect(index.as_uri() + '?mode=ro', uri=True)) as db:
        rows = db.execute(f'SELECT source,id,{dst}_key FROM pair WHERE {src}_key IN (?,?,?) LIMIT 24',
                          tuple(span.rstrip('.!?') + end for end in ('', '?', '!'))).fetchall()
    targets = {r[2].rstrip('!?') for r in rows}
    if rows and len(rows) < 24 and targets == {value.rstrip('.!?')}:
        return f"‘{span}’의 대응 용례는 ‘{value}’입니다. {rows[0][0]} #{rows[0][1]}"
    return ''


NUMERALS = {
    '한': 1, 'ᄒᆞᆫ': 1, '혼': 1, '일': 1, '두': 2, '이': 2, '세': 3, '석': 3, '싀': 3,
    '삼': 3, '네': 4, '넉': 4, '사': 4, '다섯': 5, '닷': 5, '오': 5, '여섯': 6, '육': 6,
    '일곱': 7, '칠': 7, '여덟': 8, '팔': 8, '아홉': 9, '구': 9, '열': 10, '십': 10,
}
UNITS = {'개': '개', '뒈': '되', '되': '되', '번': '번', '불': '번', '마리': '마리',
         '장': '장', '달': '달', '덜': '달', '명': '명', '사람': '명', '사름': '명',
         '킬로': '킬로', '키로': '킬로'}
# Match whole counters and their ordinary inflections, not substrings such as ‘개울’.
END = (r'(?=$|[^\w]|(?:짜리|정도|가량|쯤|밖에|뿐|씩|만|인데|이고|이라|이야|이면|이민|민|입니다|입니까|인가|'
       r'이나|을|를|에서|에|가|고|로|도|은|는|라|와|과|이|주게|마씨|예|야)(?:만|씩|도|는|을|를|고|다|요)?(?=$|\W))')
NUM = '|'.join(sorted(map(re.escape, NUMERALS), key=len, reverse=True))
UNIT = '|'.join(UNITS)
COUNT = re.compile(rf'(?<![\w.,~～/−–+-])(?P<number>[0-9]+|{NUM})\s*(?P<unit>{UNIT}){END}')
BARE = re.compile(r'(?<!\w)(하나|ᄒᆞ나|둘|셋|넷|다섯)(?=이고|이고요|를|을|가|이|라|$|[^\w])')
BARE_VALUES = {'하나': 1, 'ᄒᆞ나': 1, '둘': 2, '셋': 3, '넷': 4, '다섯': 5}
PARTICLES = re.compile(r'(?:으로|에서|에는|한테|은|는|을|를|이|가|에|도)$')
LAST_WORD = re.compile(r'([^\W_]+)\s*$')
APPROX = re.compile(r'^(?:쯤|가량|정도|\s+정도)')
AGRICULTURE = re.compile('검질|김매|김을|매기|밭|콩밧')
RANGE = re.compile(r'[0-9]\s*[-~～–/+.,]\s*[0-9]|(?:한두|두세|서너|너댓)|(?:에서|부터)\s*(?:[0-9]|한|두|세|네|다섯)')


@dataclass(frozen=True)
class Count:
    value: int
    unit: str
    owner: str
    span: str
    approximate: bool


@lru_cache(maxsize=2)
def names(language):
    return {row[language]: row['ko'] for row in alignments() if row['kind'] == '낱말'}


def counts(text, language):
    found = []
    for match in COUNT.finditer(text):
        number, unit = match.group('number', 'unit')
        # Skip demonstrative 이 and monetary 불; the selected 불 witness concerns weeding.
        if (number == '이' and unit not in ('키로', '킬로')) or (unit == '불' and not AGRICULTURE.search(text)):
            continue
        value = int(number) if number.isascii() and number.isdigit() else NUMERALS[number]
        found.append((match, value, UNITS[unit]))
    for match in BARE.finditer(text):
        if not any(m.start() <= match.start() < m.end() for m, _, _ in found):
            found.append((match, BARE_VALUES[match[1]], '개'))
    result = []
    prev = 0
    for match, value, unit in sorted(found, key=lambda r: r[0].start()):
        prefix = text[prev:match.start()]
        noun = LAST_WORD.search(prefix.rstrip())
        owner = ''
        if noun:
            word = noun[1]
            vocab = names(language)
            stem = word if word in vocab else PARTICLES.sub('', word)
            owner = vocab.get(stem, stem)
        result.append(Count(value, unit, owner, match[0], bool(APPROX.match(text[match.end():]))))
        prev = match.end()
    return result


@lru_cache(maxsize=2)
def count_examples(language):
    lookup = {}
    for row in alignments():
        if row['kind'] == '수량':
            match = COUNT.fullmatch(row[language])
            if match:
                key = (NUMERALS[match['number']], UNITS[match['unit']])
                if key not in lookup or row['je'] == row['ko']:
                    lookup[key] = row
                lookup[(key, row[language])] = row
    return lookup


def source_hints(source, src):
    """Short, direction-specific alignments. Never add unrelated facts from the witness."""
    dst = 'ko' if src == 'je' else 'je'
    matches = []
    lookup = count_examples(src)
    if not RANGE.search(source):
        for count in counts(source, src):
            key = (count.value, count.unit)
            row = lookup.get((key, count.span)) or lookup.get(key)
            if row:
                matches.append((count.span, row))
    has_quantity = bool(matches)
    for row in alignments():
        fragment = row[src]
        if row['kind'] == '문형':
            if term_at(source, fragment) or (fragment == '젠 허여' and re.search(r'[엇앗였했헷낫]젠 허여(?=$|\W)', source)):
                matches.append((fragment, row))
            elif fragment == '없다고 해' and re.search(r'없대(?:요)?(?=$|\W)', source):
                matches.append(('없대', row))
        elif has_quantity and row['kind'] == '낱말' and term_at(source, fragment):
            matches.append((fragment, row))
    return [{'원문 표현': span, '대응 표현': target, '출처': ref}
            for span, target, ref in dict.fromkeys((s, row[dst], f"{row['source']} #{row['id']}")
                                                  for s, row in matches)][:12]


# Parallel excerpts from the training index. Match the construction, including
# its context for ambiguous nouns, and show the model only the aligned excerpt.
CAUSE = re.compile(r'(?:되는|하는)\s+바람에')
EXPRESSION_EXAMPLES = {
    'ko': (
        (r'찾으러', '목적을 나타내는 말', '찾으러', 'ᄎᆞᆽ으레', 6704),
        (r'[가-힣]러\s+오래요(?=$|\W)|오라고\s*(?:했|하[셨시]|해)', '오라는 지시를 다른 사람이 전함', '가져오라고', '가져오렌', 72323),
        (r'다고\s*했(?:어요|습니다|어)(?=$|\W)', '말한 내용과 말한 때를 둘 다 보존', '만든다고 했었어', '만든덴 헤낫어', 97403),
        (r'빌려\s*주셨어요[.!]?$', '이미 남에게 빌려준 일을 공손하게 진술', '빌려 주셨어요', '빌어줍디다', 120262),
        (r'줬어[.!]?$', '과거 행동을 반말로 진술', '받아 줬어', '받아 줜', 106204),
        (r'까\s*봐(?:서)?(?=$|\W)', '일어날까 걱정해 대비하는 상황', '놓칠까 봐', '놓치카 부덴', 81229),
    ),
    'je': (
        (r'(?<!\w)펭이(?:[는가를도만]|(?=$|\W))', '놀이 도구', '펭이', '팽이', 66435),
        (r'(?<!\w)씰어(?=$|\W|뒁|근에)', '쓸어 내는 동작', '씰어뒁', '쓸어두어서', 60456),
        (r'(?<!\w)곱져(?=$|\W|불)', '무엇을 감추는 동작', '곱져', '숨겨', 14003),
        (r'^(?=.*(?:먹|드시|방어|생선|자리돔))(?=.*(?<!\w)훼(?:는|를|도|가|(?=$|\W)))', '음식에 쓰인 낱말', '방어훼', '방어회', 16492),
        (r'(?<!\w)귀[는가를도만](?=' + HARVEST + r')|(?:잡을\s*철|제철)[^.!?]{0,18}?\b귀[가도]\s+(?:하영|잡혀)',
         '채취하는 해산물', '귀', '성게', 110339),
        (r'[덴댄젠잰]\s*헤낫(?:어|주|저)', '다른 사람이 했던 말을 과거에 전함', '만든덴 헤낫어', '만든다고 했었어', 97403),
    ),
}


def expression_examples(source, src):
    return [{'뜻의 초점': meaning, '용례 원문': original, '용례 번역': target, '출처': f'JIT #{row_id}'}
            for pattern, meaning, original, target, row_id in EXPRESSION_EXAMPLES[src]
            if re.search(pattern, source)]


def quantity_issue(source, draft, src):
    # Abstain on ranges or conversions: the same amount can be split or expressed in a different unit.
    if not (COUNT.search(source) or BARE.search(source)) or RANGE.search(source) or RANGE.search(draft):
        return ''
    dst = 'ko' if src == 'je' else 'je'
    original, translated = counts(source, src), counts(draft, dst)
    lookup = count_examples(src)
    corrections = []
    for unit in dict.fromkeys(c.unit for c in original):
        left = [c for c in original if c.unit == unit]
        right = [c for c in translated if c.unit == unit]
        if len(left) == len(right):
            mismatch = Counter(c.value for c in left) != Counter(c.value for c in right)
            # Explicit ‘딱/정확히’ versus ‘쯤’ is stronger evidence than merely omitting a modifier.
            if len(left) == 1 and left[0].approximate != right[0].approximate and re.search('딱|정확히', source + draft):
                mismatch = True
            owners = {c.owner for c in left}
            if len(left) > 1 and '' not in owners and len(owners) == len(left):
                # Reordering clauses is fine. Compare by the bilingual noun, not its position.
                for c in left:
                    bound = [t.value for t in right if t.owner == c.owner]
                    if bound and bound != [c.value]:
                        mismatch = True
        else:
            # Only label a malformed capacity if the target still explicitly contains that counter.
            # Do not demand a literal count for a paraphrase, conversion, or an omitted counter.
            mismatch = (unit == '되' and len(original) == 1 and not translated
                        and re.search(r'(?<!\w)(?:되|뒈)(?:짜리|를|가|씩|의|만)?(?=$|\W)', draft))
        if not mismatch:
            continue
        # For a mixed group, do not issue an instruction that is supported for only one member.
        rows = [lookup.get(((c.value, unit), c.span)) or lookup.get((c.value, unit)) for c in left]
        if not all(rows):
            continue
        mappings = []
        for c, row in zip(left, rows):
            item = c.owner if c.owner in names('ko').values() else ''
            if not item and len(left) > 1 and any(t.owner == c.owner for t in right):
                item = c.owner
            mappings.append(f"{item} {c.value}{unit}{'쯤' if c.approximate else ''}".strip())
        owner_rows = [row for row in alignments() if row['kind'] == '낱말' and row['ko'] in {c.owner for c in left}]
        refs = ' / '.join(dict.fromkeys(witness(row) for row in rows + owner_rows))
        corrections.append(f"원문의 수량과 대상을 유지하세요({', '.join(mappings)}). 대응 용례: {refs}")
    return ' '.join(corrections)
