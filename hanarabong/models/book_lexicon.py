"""Read the combined dictionary without loading a PDF library in the web server."""
import json
import re
from collections import defaultdict
from functools import lru_cache

from hanarabong.models.tools.download_dictionaries import PDF_PAGE

BOOK = '제주어사전 (2009)'
BOOK_URL = PDF_PAGE.replace('/view.jje', '/download.jje') + '&command=update&fileSid=91602'
KOREAN = r'[가-힣ᄀ-ᇿㆍ]+'
GLOSS = re.compile(r'(' + KOREAN + r'(?:-' + KOREAN + r')*)(?:\([㐀-鿿豈-﫿ㆍ]+\))?')
EXAMPLE_LABEL = re.compile(r'^\((?:속|관|속담|관용)\)\s*')


def example_key(text):
    return ' '.join(text.split()).rstrip('.。').strip()


@lru_cache(maxsize=1)
def read_dataset(path):
    survey, entries = [], []
    records = defaultdict(list)
    exact = {'je': defaultdict(list), 'ko': defaultdict(list)}
    with path.open(encoding='utf-8') as file:
        for line in file:
            row = json.loads(line)
            if row['source'] != BOOK:
                survey.extend(row['entries'])
            elif not row['issues'] and row['je'] and not row['headword'].startswith('-') and not row['headword'].endswith('-'):
                records[row['je']].append(row)

    def senses(row, trail):
        for sense in row['senses']:
            if sense['definition']:
                yield row, sense, sense['examples'], row['page']
            for target in ([] if sense['definition'] else
                           [sense['redirect']] if sense.get('redirect') else sense.get('aliases', [])):
                target = re.sub(r'\([㐀-鿿豈-﫿ㆍ]+\)', '', target)
                match = re.fullmatch(r'([가-힣ᄀ-ᇿㆍ -]+?)(\d*)', target)
                if not match:
                    continue
                key = match[1].replace('-', '').strip()
                if key in trail or len(trail) >= 8:
                    continue
                for linked in records.get(key, []):
                    if match[2] and linked['homonym'] != int(match[2]):
                        continue
                    for canonical, info, examples, page in senses(linked, trail | {key}):
                        yield canonical, info, sense['examples'] or examples, row['page'] if sense['examples'] else page

    for key, rows in records.items():
        for row in rows:
            for canonical, sense, examples, examples_page in senses(row, {key}):
                definition = sense['definition']
                head = definition.split('.', 1)[0].strip()
                match = GLOSS.fullmatch(head)
                # Keep descriptions as descriptions. A reverse lookup needs an
                # explicitly printed standard Korean equivalent.
                ko = match[1].replace('-', '') if match else definition
                entry = dict(je=key, ko=ko, definition=definition, source=BOOK, page=row['page'],
                             url=BOOK_URL + '#page=' + str(row['page']), gloss_only=not bool(match))
                if canonical is not row:
                    entry.update(see=canonical['headword'], see_page=canonical['page'])
                if row['homonym']:
                    entry['homonym'] = row['homonym']
                pairs = []
                for example in examples:
                    pair = {k: EXAMPLE_LABEL.sub('', example[k]).strip() for k in ('je', 'ko')}
                    if all(2 <= len(v) <= 300 for v in pair.values()) and pair not in pairs:
                        pairs.append(pair)
                if pairs:
                    entry['book_examples'] = pairs[:2]
                    entry['example_page'] = examples_page
                entries.append(entry)
            # Index authored parallel examples once, at the page where they appear.
            for sense in row['senses']:
                for pair in sense['examples']:
                    pair = {k: EXAMPLE_LABEL.sub('', pair[k]).strip() for k in ('je', 'ko')}
                    if all(2 <= len(v) <= 300 for v in pair.values()):
                        for src in exact:
                            exact[src][example_key(pair[src])].append((row['page'], key, pair))
    return survey, entries, exact


@lru_cache(maxsize=1)
def word_indexes(path):
    by = {'ko': defaultdict(list), 'je': defaultdict(list)}
    for entry in read_dataset(path)[1]:
        by['je'][entry['je']].append(entry)
        if not entry['gloss_only']:
            by['ko'][entry['ko']].append(entry)
    return by


def exact_example(path, text, src, dst):
    if not path.is_file():
        return None
    rows = read_dataset(path)[2][src].get(example_key(text), [])
    if not rows or len({example_key(pair[dst]) for _, _, pair in rows}) != 1:
        return None
    page, headword, pair = rows[0]
    citation = dict(**pair, headword=headword, source=BOOK, page=page, url=BOOK_URL + '#page=' + str(page))
    return dict(kind='corpus', text=pair[dst], sources=[BOOK], evidence=[citation])
