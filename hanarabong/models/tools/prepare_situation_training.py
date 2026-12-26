"""Select recorded Jeju conversations and attested construction pairs for continued LoRA training."""
import argparse
from collections import Counter
from contextlib import closing
from difflib import SequenceMatcher
import hashlib
import json
from pathlib import Path
import random
import re
import sqlite3

from hanarabong.paths import MODEL_RESOURCES
from hanarabong.models.tools.train_translation import INDEX, PROJECT, clean, datasets, key


SEED = 1197
# Require the relevant form on both sides when sampling a grammar example.
FORMS = {name: (re.compile(ko), re.compile(je)) for name, ko, je in [
    ('전달 부탁', '달라고', '달[렌랜렝]'),
    ('직접 부탁', '주세요|주십시오|주시겠', '줍서|줍써|주십|주시[쿠커]'),
    ('의도 조건', '려면|려고\\s*하면', '[젠잰]\\s*[허하](?:민|믄|면)'),
    ('과거 진술', '했습니다|했어요', '[햇헷했](?:수|어|주)|[엇었앗]수'),
    ('단정·의무', '는 거다|는 겁니다|야 한다|야 합니다', '허는 거|거우다|거라|[해헤허]사'),
    ('추측', '(?:거|것)\\s*같', '닮|셍'),
    ('제안·의향', '갈래|먹을래|[갈할]까요|갑시다|합시다', '젠|카|[허호하가]게'),
    ('이유', '(?<!습)(?<!입)니까[,\\s]|되어서|돼서|해서', '[허하되뒈]난|뒈언|뒈엉'),
]}


def keys(row):
    return {key(row['ko']), key(row['je'])}


def labels_for(row):
    return {f'g:{row["grammar"]}', f'i:{row["intent"]}', *row['forms']} - {'g:', 'i:'}


def usable(ko, je):
    return (7 <= min(len(ko), len(je)) and max(len(ko), len(je)) <= 150
            and min(len(ko), len(je)) * 2 >= max(len(ko), len(je))
            and key(ko) != key(je) and not re.search(r'[#<>*…\x00-\x1f]', ko + je))


def situations(split, forbidden):
    folder = PROJECT / 'data/aihub-71558/extracted' / split / 'labels/dialogue'
    groups = []
    for path in sorted(folder.glob('*.json')):
        data = json.loads(path.read_text())
        script = data['script']
        tags = {field: {int(v['sentenceId']): v['tagType'] for v in data['annotation'][field]}
                for field in ('grammarTypes', 'intents')}
        rows = []
        for turn in data['transcription']['sentences']:
            ko, je = clean(turn['standard'] or ''), clean(turn['dialect'] or '')
            if not usable(ko, je) or {key(ko), key(je)} & forbidden:
                continue
            turn_id = int(turn['sentenceId'])
            rows.append(dict(ko=ko, je=je, turn=turn_id, source='AI Hub', scene=path.stem,
                             domain=script['domain'], grammar=tags['grammarTypes'].get(turn_id, ''),
                             intent=tags['intents'].get(turn_id, ''),
                             forms=[n for n, (a, b) in FORMS.items() if a.search(ko) and b.search(je)]))
        if len(rows) >= 4:
            groups.append((path.stem, script['value'], {s['speakerId'] for s in data['speaker']}, rows))
    return groups


def pick(groups, count, forbidden, rng, exclude_prompts=(), exclude_speakers=frozenset()):
    rng.shuffle(groups)
    chosen, prompts, speakers = [], set(), set()
    coverage = Counter()
    groups = [g for g in groups if g[1] not in exclude_prompts and not g[2] & exclude_speakers]
    for _ in range(count):
        best = None
        for index, (_, prompt, people, rows) in enumerate(groups):
            if people & speakers:
                continue
            available = [r for r in rows if not keys(r) & forbidden]
            quartet, labels, local_keys = [], set(), set()
            for _ in range(4):
                candidates = [r for r in available if not keys(r) & local_keys]
                if not candidates:
                    break
                row = max(candidates, key=lambda r: (
                    sum(1 / (1 + coverage[t]) for t in sorted(labels_for(r) - labels)),
                    -abs(len(r['ko']) - 48)))
                quartet.append(row)
                local_keys.update(keys(row))
                labels.update(labels_for(row))
            if len(quartet) < 4 or len({(r['intent'], r['grammar']) for r in quartet}) < 2:
                continue
            score = (prompt not in prompts, sum(1 / (1 + coverage[t]) for t in sorted(labels)),
                     -coverage['domain:' + rows[0]['domain']])
            if best is None or score > best[0]:
                best = (score, index, quartet, labels)
        if best is None:
            raise ValueError(f'Only {len(chosen) // 4} eligible situations for requested {count}')
        _, index, quartet, labels = best
        _, prompt, people, _ = groups.pop(index)
        prompts.add(prompt)
        speakers.update(people)
        coverage.update(labels)
        coverage['domain:' + quartet[0]['domain']] += 1
        chosen.extend(sorted(quartet, key=lambda r: r['turn']))
        for row in quartet:
            forbidden.update(keys(row))
    return chosen, prompts, speakers


def restore(selection, corpus):
    groups = []
    for split, field in [('Training', 'train'), ('Validation', 'evaluation')]:
        turns = {(scene, row['turn']): row for scene, _, _, rows in situations(split, set()) for row in rows}
        groups.append([turns[scene, n] for scene, ids in selection[field].items() for n in ids])
    jit = {hashlib.sha256((ko + '\0' + je).encode()).hexdigest(): (ko, je)
           for src, ko, je in corpus if src == 'JIT'}
    supplement = [dict(ko=jit[h][0], je=jit[h][1], source='JIT', forms=[form])
                  for form, hashes in selection['supplement'].items() for h in hashes]
    return groups[0], groups[1], supplement


def prepare(output, resample):
    rng = random.Random(SEED)
    previous, dev = datasets()
    excluded = {key(t) for _, ko, je in previous + dev for t in (ko, je)}
    # Reserve the previous JIT benchmark's whole official test split as well.
    for language in ('ko', 'je'):
        excluded.update(key(line) for line in (PROJECT / f'data/jit/{language}.test').read_text().splitlines())
    with closing(sqlite3.connect(INDEX.as_uri() + '?mode=ro', uri=True)) as db:
        corpus = db.execute('SELECT source,ko,je FROM pair ORDER BY id').fetchall()
    selection = None
    if resample:
        train, evaluation, supplement = select(corpus, excluded, rng)
    else:
        selection = json.loads((MODEL_RESOURCES / 'situation_selection_v2.json').read_text())
        train, evaluation, supplement = restore(selection, corpus)
    payload = dict(seed=SEED, train=train, supplement=supplement, evaluation=evaluation,
                   prior_data_sha256=hashlib.sha256(json.dumps([previous, dev], ensure_ascii=False).encode()).hexdigest())
    serialized = json.dumps(payload, ensure_ascii=False, indent=2)
    if selection and hashlib.sha256(serialized.encode()).hexdigest() != selection['manifest_sha256']:
        raise ValueError('Local transcripts or prior split changed since the v2 run')
    with output.open('x') as file:
        file.write(serialized)
    print('Train / supplement / evaluation', len(train), len(supplement), len(evaluation),
          'added JIT', dict(Counter(r['forms'][0] for r in supplement)))


def select(corpus, excluded, rng):
    indexed = {key(t) for _, ko, je in corpus for t in (ko, je)}
    evaluation, prompts, speakers = pick(situations('Validation', indexed | excluded), 10, set(), rng)
    for row in evaluation:
        excluded.update(keys(row))
    train, _, _ = pick(situations('Training', excluded), 40, excluded, rng, prompts, speakers)
    # The supplementary pool only uses JIT training rows. Speaker IDs are unavailable in JIT.
    pool = [(ko, je) for source, ko, je in corpus if source == 'JIT' and usable(ko, je)]
    rng.shuffle(pool)
    supplement = []
    for form, (src, dst) in FORMS.items():
        added = []
        for ko, je in pool:
            if not src.search(ko) or not dst.search(je) or {key(ko), key(je)} & excluded:
                continue
            if any(SequenceMatcher(None, key(ko), seen).ratio() > .87 for seen in added):
                continue
            supplement.append(dict(ko=ko, je=je, source='JIT', forms=[form]))
            added.append(key(ko))
            excluded.update((key(ko), key(je)))
            if len(added) == 20:
                break
        if not added:
            raise ValueError(f'No training examples for {form}')
    return train, evaluation, supplement


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', required=True, type=Path)
    parser.add_argument('--resample', action='store_true', help='Select a new split instead of restoring the frozen v2 split')
    args = parser.parse_args()
    prepare(args.output, args.resample)
