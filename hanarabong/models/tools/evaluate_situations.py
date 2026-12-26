"""Compare situation translation drafts with the site's retrieval, before automatic review."""
import argparse
import csv
import hashlib
import json
from pathlib import Path
import random
from unittest.mock import patch

from sacrebleu.metrics import CHRF

from hanarabong.models import translation as tr


def evaluate(manifest, output):
    examples = json.loads(manifest.read_text())['evaluation']
    digest = hashlib.sha256(manifest.read_bytes()).hexdigest()
    results = []
    with output.open('x') as f:
        for direction in ('ko-je', 'je-ko'):
            src, dst = direction.split('-')
            turns = []
            for row in examples:
                # Capture the same first draft a learner request would send to the reviewer.
                # Keep the server and its model selector untouched in this offline evaluation.
                def first_draft(prompt, context, language, progress):
                    for ref in context['참고 용례']:
                        if tr.exact_key(ref['원문']) == tr.exact_key(row[src]) or tr.exact_key(ref['번역']) == tr.exact_key(row[dst]):
                            raise ValueError('Held-out example found in retrieval')
                    return tr.ollama_json(prompt, context, tr.SCHEMA).get('translation')

                with patch.object(tr, 'checked_draft', first_draft):
                    reply = tr.translate(row[src], direction)
                if reply['kind'] in ('corpus', 'word'):
                    raise ValueError('Held-out sentence matched an existing translation')
                turn = {'scene': row['scene'], 'turn': row['turn'], 'direction': direction,
                        'source': row[src], 'reference': row[dst], 'output': reply['text']}
                turns.append(turn)
                print(json.dumps(dict(model=tr.DRAFT_MODEL, dataset=digest, **turn), ensure_ascii=False), file=f, flush=True)
            score = CHRF().corpus_score([r['output'] for r in turns], [[r['reference'] for r in turns]]).score
            results.append((direction, len(turns), round(score, 2)))
            print(results[-1], flush=True)
    return results


def ballot(first, second, output):
    models = [[json.loads(line) for line in p.read_text().splitlines()] for p in (first, second)]
    rng = random.Random(821)
    answers = []
    context = {}
    folder = tr.PROJECT / 'data/aihub-71558/extracted/Validation/labels/dialogue'
    for scene in {r['scene'] for r in models[0]}:
        turns = json.loads((folder / f'{scene}.json').read_text())['transcription']['sentences']
        for i, turn in enumerate(turns):
            context[scene, int(turn['sentenceId'])] = turns[i-1] if i else {}
    with output.open('x', encoding='utf-8-sig', newline='') as f:
        writer = csv.writer(f)
        writer.writerow(['번호', '번역 방향', '같은 대화 번호', '직전 발화(감수 참고용)', '원문', '번역 A', '번역 B',
                         '뜻이 정확한 쪽(A/B/동등/둘 다 오류)', '말높이가 맞는 쪽', '실제로 쓸 만한 쪽', '이유 또는 자연스러운 다른 표현'])
        scenes = {}
        for i, pair in enumerate(zip(*models, strict=True), 1):
            a, b = pair
            if any(a[k] != b[k] for k in ('dataset', 'scene', 'turn', 'direction', 'source', 'reference')):
                raise ValueError('Cannot compare different test items')
            if rng.randrange(2):
                a, b = b, a
            scene = scenes.setdefault(a['scene'], len(scenes) + 1)
            previous = context[a['scene'], a['turn']].get('standard' if a['direction'] == 'ko-je' else 'dialect', '')
            writer.writerow([i, '표준어→제주어' if a['direction'] == 'ko-je' else '제주어→표준어',
                             scene, previous, a['source'], a['output'], b['output'], '', '', '', ''])
            answers.append({'번호': i, 'A': a['model'], 'B': b['model']})
    with output.with_suffix('.key.json').open('x') as f:
        json.dump(answers, f, ensure_ascii=False, indent=2)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    action = parser.add_mutually_exclusive_group(required=True)
    action.add_argument('--manifest', type=Path)
    action.add_argument('--ballot', nargs=2, type=Path)
    parser.add_argument('--output', required=True, type=Path)
    args = parser.parse_args()
    if args.manifest:
        evaluate(args.manifest, args.output)
    else:
        ballot(*args.ballot, args.output)
