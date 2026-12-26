"""Run one side of the dictionary comparison in a fresh process."""
import argparse
import csv
import json
import os
import sys
from pathlib import Path
from time import monotonic

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[2]
sys.path.insert(0, str(PROJECT))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('arm', choices=['csv', 'book'])
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    os.environ['HANARABONG_BOOK_EXPERIMENT'] = '1' if args.arm == 'book' else '0'
    os.environ['HANARABONG_TRANSLATION_MODEL'] = 'hanarabong-qwen3:32b-jeju-v2'
    from hanarabong.models import translation

    if args.arm == 'book' and not translation.dictionaries.use_book():
        parser.error('검수한 JSONL을 먼저 생성하세요.')
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with (HERE / 'translations.csv').open(encoding='utf-8-sig', newline='') as cases, \
            args.output.open('w', encoding='utf-8') as out:
        for case in csv.DictReader(cases):
            start = monotonic()
            result = translation.translate(case['입력'], case['방향'])
            row = dict(id=int(case['번호']), arm=args.arm, direction=case['방향'], input=case['입력'],
                       model=translation.DRAFT_MODEL, seconds=round(monotonic()-start, 2), result=result)
            print(json.dumps(row, ensure_ascii=False), file=out, flush=True)
            print(f"{case['번호']} {result['kind']}", flush=True)


if __name__ == '__main__':
    main()
