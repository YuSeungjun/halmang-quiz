"""Build the UTF-8 learner dictionary from the pinned 2009 edition and the NIKL survey."""
import csv
import hashlib
import json
import os
import re
import tempfile
import unicodedata
from collections import Counter, defaultdict
from functools import lru_cache
from pathlib import Path

import hypua2jamo
import pymupdf

from hanarabong.paths import MODEL_RESOURCES
from hanarabong.models.dictionary_retrieval import BOOK, CSV, DATASET, JEJU_COLUMNS, REGIONAL, survey_entries

PDF = CSV.with_name('jeju-dictionary-2009.pdf')
PDF_SHA = '62594281406878144a0bfc94975c0b84ca185ee01f7daa42b93ec1cfe6402496'
CIRCLED = '①②③④⑤⑥⑦⑧⑨⑩⑪⑫⑬⑭⑮'
PRIVATE = re.compile('[\ue000-\uf8ff\ufffd]')
HEAD_MARK = '\uf000'
OLD = '〈옛말〉'
REGIONS = re.compile(r'\[([^\[\]]{1,80})\]')
HEADER = re.compile(r'^\s*(?:<[^<>]{1,14}>\s*)+')
DOMAINS = re.compile(r'<([^<>]{1,14})>')
PARENS = re.compile(r'\([^()]*\)')
SPACES = re.compile(r'\s+')


def decode(value):
    return unicodedata.normalize('NFC', hypua2jamo.translate(value))


@lru_cache(maxsize=1)
def glyph_map():
    return json.loads((MODEL_RESOURCES / 'book_image_glyphs.json').read_text())


def restore_glyphs(spans, placed):
    # MuPDF can place a synthetic space where a painted glyph was omitted.
    # Split the original span at the glyph without deleting surrounding spaces.
    result = []
    for span in spans:
        if 'chars' not in span:
            result.append(span)
            continue
        groups = defaultdict(list)
        for ch in span['chars']:
            center = (ch['bbox'][0] + ch['bbox'][2]) / 2
            if ch['c'].isspace() and any(x-.15 <= center <= end+.15 for _, x, end, _ in placed):
                continue
            groups[sum(x < center for _, x, _, _ in placed)].append(ch)
        for chars in groups.values():
            result.append(dict(span, origin=chars[0]['origin'], text=''.join(c['c'] for c in chars)))
    for ref, x, _, bottom in placed:
        text, role = glyph_map()['forms'][str(ref)]
        if role != 'caption':
            result.append(dict(text=text, font='Dotum' if role == 'head' else 'Batang',
                               size=8.8, origin=(x-.55, bottom-1.45)))
    return sorted(result, key=lambda s: s['origin'][0])


def grouped_rows(pieces):
    baseline, row = None, []
    for y, x, spans in sorted(pieces, key=lambda p: p[:2]):
        if baseline is None or y - baseline > 1:
            if row:
                yield baseline, row
            baseline, row = y, []
        row.extend(spans)
    if row:
        yield baseline, row


def page_lines(page):
    # The 2009 book uses two fixed columns. A subset of lines is split into
    # several PDF text objects, including superscript homonym numbers.
    fragments = [[], []]
    images = glyph_map()['pages'].get(str(page.number+1), [])
    layout = 'rawdict' if images else 'dict'
    for block in page.get_text(layout, flags=pymupdf.TEXTFLAGS_DICT & ~pymupdf.TEXT_PRESERVE_IMAGES)['blocks']:
        for line in block.get('lines', []):
            spans = line['spans']
            large = [s for s in spans if s['size'] >= 8.4]
            if not large and any('Dotum' in s['font'] and 7.8 < s['size'] < 8.2 for s in spans):
                continue  # illustration caption
            if max(s['size'] for s in spans) > 12:
                continue  # alphabet section title
            x, y = (large or spans)[0]['origin']
            if not large and all(s['size'] < 6 for s in spans):
                y += 4
            if 80 < y < 580:
                fragments[int(x >= 211)].append((y, spans[0]['origin'][0], spans))
    for col, pieces in enumerate(fragments):
        # Associate each painted glyph with exactly one baseline in its column.
        rows = list(grouped_rows(pieces))
        painted = defaultdict(list)
        for item in images:
            if int(item[1] >= 211) != col or glyph_map()['forms'][str(item[0])][1] == 'caption':
                continue
            near = min((y for y, _ in rows), key=lambda y: abs(y - (item[3]-1.45)))
            if abs(near - (item[3]-1.45)) > 3:
                raise ValueError(f'{page.number+1}쪽 이미지 글자의 행을 확인하세요.')
            painted[near].append(item)
        for baseline, row in rows:
            yield col, restore_glyphs(row, painted[baseline])


def book_entries(doc):
    record = None
    for index in range(14, 900):  # First headword 가 through the last ㅎ page, prior to the appendix.
        for column, spans in page_lines(doc[index]):
            margin = (63.8, 219.7)[column]
            first = spans[0]
            indent = first['origin'][0] - margin
            marker = next((i for i, s in enumerate(spans) if HEAD_MARK in s['text']), None)
            at_margin = abs(indent) < 1
            # Missing glyphs in the printed font sometimes leave a gap even
            # before the first extractable character. Retain those rows for review.
            starts = (at_margin and 'Dotum' in first['font']) or (
                not at_margin and marker is not None and ('Dotum' in first['font'] or not first['text'].strip()))
            if (record and not at_margin and record['head'].count('(') > record['head'].count(')')
                    and 'Dotum' in first['font'] and marker is not None):
                record['head'] += ''.join(s['text'] for s in spans[:marker])
                spans = spans[marker:]
            elif starts:
                if record:
                    yield finish(record)
                boundary = marker
                if boundary is None:
                    boundary = next((i for i, s in enumerate(spans)
                                     if 'Dotum' not in s['font'] and s['text'].strip() not in ('ㆍ',)), len(spans))
                head = ''.join(s['text'] for s in spans[:boundary]).strip()
                record = {'head': head, 'chunks': [], 'page': index + 1, 'page_end': index + 1,
                          'issues': [] if at_margin else ['표제어 앞 글자 확인']}
                spans = spans[boundary:]
            elif not record:
                continue
            elif 'Dotum' in first['font'] and not first['text'].isspace():
                record['issues'].append('표제어 줄 경계 확인')
            record['page_end'] = index + 1
            record['chunks'].append(''.join(OLD if s['text'].strip() == '고' and 7 < s['size'] < 8
                                            else s['text'].replace(HEAD_MARK, '') for s in spans))
    if record:
        yield finish(record)


def example_pair(fragment):
    # The final top-level parentheses contain the standard Korean parallel text.
    # An opening parenthesis may also occur earlier in a proverb or a quotation.
    end = fragment.rstrip(' .').rstrip()
    if not end.endswith(')'):
        return None
    depth = 0
    for index in range(len(end) - 1, -1, -1):
        if end[index] == ')':
            depth += 1
        elif end[index] == '(':
            depth -= 1
            if not depth:
                je, ko = end[:index].strip(), end[index + 1:-1].strip()
                if je and ko and re.search('[가-힣]', ko):
                    return {'je': je, 'ko': ko}
                break
    return None


def finish(record):
    head = decode(record['head']).strip()
    key = PARENS.sub('', head).strip()
    number = re.search(r'(\d+)$', key)
    if number:
        key = key[:number.start()].strip()
    key = key.replace('-', '').strip()
    body = SPACES.sub(' ', decode(''.join(record['chunks']))).strip()
    issues = record['issues']
    if not key or '(' in key or ')' in key or PRIVATE.search(head + body):
        issues.append('글자 복원 확인')
    senses = []
    # Keep the original continuous text as well as its parsed meanings and examples.
    for fragment in re.split('[' + CIRCLED + ']', body):
        if not fragment.strip():
            continue
        regions = [place for group in REGIONS.findall(fragment) for place in group.split()]
        modern = fragment.split(OLD, 1)[0]
        without_tail, equal, aliases = modern.partition('=')
        cleaned = REGIONS.sub('', without_tail).strip()
        domain = HEADER.match(cleaned)
        domains = DOMAINS.findall(domain[0]) if domain else []
        if domain:
            cleaned = cleaned[domain.end():].strip()
        cleaned, arrow, target = cleaned.partition('→')
        pieces = re.split('[＊*]', cleaned)
        definition = pieces[0].strip()
        examples = [pair for piece in pieces[1:] if (pair := example_pair(piece))]
        sense = dict(definition=definition, examples=examples, regions=list(dict.fromkeys(regions)))
        if domains:
            sense['domains'] = domains
        if arrow:
            sense['redirect'] = target.strip().rstrip('.')
        if equal:
            sense['aliases'] = [a.strip() for a in aliases.rstrip(' .').split(',') if a.strip()]
        if sense['definition'] or sense.get('redirect') or sense.get('aliases') or examples:
            senses.append(sense)
    if not senses:
        issues.append('뜻풀이 경계 확인')
    return {'source': BOOK, 'page': record['page'], 'page_end': record['page_end'], 'headword': head,
            'je': key, 'homonym': int(number[1]) if number else None, 'senses': senses, 'text': body,
            'issues': list(dict.fromkeys(issues))}


def survey_records():
    usable = defaultdict(list)
    for entry in survey_entries(CSV):
        usable[entry.get('sense', entry['ko'])].append(entry)
    with CSV.open(encoding='utf-8-sig', newline='') as file:
        reader = csv.DictReader(file)
        sites = [k for k in reader.fieldnames if k.startswith(JEJU_COLUMNS)]
        for row in reader:
            label = unicodedata.normalize('NFC', row['표준어']).strip()
            observations = {site: row[site] for site in sites if row[site].strip() not in ('', '(기저형 없음)')}
            if observations:
                yield {'source': REGIONAL, 'survey_id': row['항목번호'], 'ko': label,
                       'observations': observations, 'entries': usable[label]}


def main():
    if hashlib.sha256(PDF.read_bytes()).hexdigest() != PDF_SHA:
        raise ValueError('쪽과 판형이 다른 PDF입니다. 2009년 개정·증보판 파일을 확인하세요.')
    stats = Counter()
    with tempfile.NamedTemporaryFile(mode='w', encoding='utf8', dir=DATASET.parent, delete=False) as handle:
        temp = Path(handle.name)
    try:
        with pymupdf.open(PDF) as doc, temp.open('w', encoding='utf8') as out:
            for record in book_entries(doc):
                print(json.dumps(record, ensure_ascii=False), file=out)
                stats['book'] += 1
                stats['review'] += bool(record['issues'])
                stats['examples'] += sum(len(s['examples']) for s in record['senses'])
            for record in survey_records():
                print(json.dumps(record, ensure_ascii=False), file=out)
                stats['survey_rows'] += 1
                stats['survey_pairs'] += len(record['entries'])
        if stats['book'] != 25365 or not stats['survey_pairs']:
            raise ValueError(f'사전 추출 결과를 확인하세요. {stats}')
        os.replace(temp, DATASET)
        print(dict(stats), DATASET.stat().st_size, flush=True)
    finally:
        temp.unlink(missing_ok=True)


if __name__ == '__main__':
    main()
