"""Compare headword positions and text layers of the two official 2009 PDFs."""
import argparse
import csv
import hashlib
from collections import defaultdict
from difflib import SequenceMatcher
from pathlib import Path

import pymupdf

from hanarabong.models.tools import build_jeju_dictionary as book

BODY_PAGES = range(15, 901)
MARGINS = (63.8, 219.7)


def reference_columns(page, glyphs):
    """Read characters from the province PDF without using the education PDF parser."""
    columns = [defaultdict(list), defaultdict(list)]
    for block in page.get_text('rawdict', flags=pymupdf.TEXTFLAGS_RAWDICT & ~pymupdf.TEXT_PRESERVE_IMAGES)['blocks']:
        for line in block.get('lines', []):
            spans = line['spans']
            caption = all(s['size'] < 8.4 for s in spans) and any(
                'Dotum' in s['font'] and 7.7 < s['size'] < 8.3 for s in spans)
            if caption or any(s['size'] > 12 for s in spans):
                continue
            for span in spans:
                if span['font'] not in ('Dotum', 'HaansoftDotum', 'Batang', 'HaansoftBatang'):
                    continue
                for char in span['chars']:
                    x, y = char['origin']
                    if 81 < y < 576 and not char['c'].isspace():
                        baseline = round(y + (4 if span['size'] < 6.3 else 0))
                        columns[int(x >= 211)][baseline].append((x, char['c'], span['font'], span['size']))

    placements = []
    for item in page.get_image_info(xrefs=True):
        x, top, right, bottom = item['bbox']
        if not (item['xref'] and x >= 60 and 80 < top < 557 and 0 < right - x < 13 and 0 < bottom - top < 14):
            continue
        text, role = glyphs['forms'][str(item['xref'])]
        placements.append([item['xref'], round(x, 2), round(right, 2), round(bottom, 2)])
        if role != 'caption':
            rows = columns[int(x >= 211)]
            baseline = min(rows, key=lambda y: abs(y - (bottom - 1)))
            if abs(baseline - (bottom - 1)) > 3:
                raise ValueError(f'{page.number + 1}쪽 글자의 기준선 확인 필요')
            rows[baseline].append((x - .55, text, 'Dotum' if role == 'head' else 'Batang', 8.8))
    if sorted(placements) != sorted(glyphs['pages'].get(str(page.number + 1), [])):
        raise ValueError(f'{page.number + 1}쪽 글자 이미지 좌표가 달라짐')

    for column in columns:
        lines = []
        for y, chars in sorted(column.items()):
            if lines and y - lines[-1][0] <= 3:
                lines[-1][1].extend(chars)
            else:
                lines.append((y, list(chars)))
        yield [(y, sorted(chars, key=lambda char: char[0])) for y, chars in lines]


def text_key(text):
    return ''.join(c for c in book.decode(text) if not c.isspace() and c != book.HEAD_MARK
                   and not 0xF0000 <= ord(c) <= 0xFFFFD)


def unpaired(left, right):
    return [point for point in sorted(left)
            if not any(point[0] == column and abs(point[1] - y) <= 2 for column, y in right)]


def compare(primary, reference, folder):
    pages, differences, positions = [], [], []
    for number in BODY_PAGES:
        reference_starts, primary_starts = set(), set()
        primary_lines = list(book.page_lines(primary[number - 1]))
        for column, spans in primary_lines:
            first = spans[0]
            x, y = first['origin']
            if abs(x - MARGINS[column]) < 1.15 and 'Dotum' in first['font']:
                primary_starts.add((column, round(y + .55)))
        text_matches = []
        for column, rows in enumerate(reference_columns(reference[number - 1], book.glyph_map())):
            for y, chars in rows:
                x, _, font, size = chars[0]
                if abs(x - MARGINS[column]) < 1.15 and 'Dotum' in font and size > 8.3:
                    reference_starts.add((column, y))
            a = text_key(''.join(s['text'] for c, spans in primary_lines if c == column for s in spans))
            b = text_key(''.join(char[1] for _, chars in rows for char in chars))
            text_matches.append(a == b)
            if a != b:
                for op, i, j, k, h in SequenceMatcher(None, a, b, autojunk=False).get_opcodes():
                    if op != 'equal':
                        differences.append((number, column, op, a[max(0, i-7):i], a[i:j], b[k:h], a[j:j+7]))
        left, right = unpaired(primary_starts, reference_starts), unpaired(reference_starts, primary_starts)
        if left or right:
            positions.append((number, left, right))
        pages.append((number, len(primary_starts), len(reference_starts), len(left), len(right), *text_matches))

    folder.mkdir(parents=True, exist_ok=True)
    for name, header, rows in [
            ('pages', ['page', 'source_head_rows', 'reference_head_rows', 'primary_only', 'reference_only',
                       'left_text_equal', 'right_text_equal'], pages),
            ('character-diffs', ['page', 'column', 'operation', 'before', 'primary', 'reference', 'after'], differences),
            ('position-diffs', ['page', 'primary_only', 'reference_only'], positions)]:
        with (folder / (name + '.csv')).open('w', encoding='utf-8-sig', newline='') as file:
            writer = csv.writer(file)
            writer.writerow(header)
            writer.writerows(rows)
    print(f'{len(pages)} pages, {sum(p[1] for p in pages)} / {sum(p[2] for p in pages)} headword starts, '
          f'{len(positions)} pages with unmatched starts, {len(differences)} text-layer differences')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('reference', type=Path)
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    for path, expected in [(book.PDF, book.PDF_SHA), (args.reference, book.glyph_map()['reference_sha256'])]:
        if hashlib.sha256(path.read_bytes()).hexdigest() != expected:
            parser.error(f'공식 배포본 체크섬이 일치하지 않습니다. {path}')
    with pymupdf.open(book.PDF) as primary, pymupdf.open(args.reference) as reference:
        compare(primary, reference, args.output)
