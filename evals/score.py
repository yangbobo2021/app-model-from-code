#!/usr/bin/env python3
"""Recompute scores and release eligibility from archived semantic reviews."""

import argparse
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def read(path):
    return json.loads(path.read_text(encoding='utf-8'))


def summarize(round_path):
    cases = read(ROOT/'cases.json')
    review = read(round_path/'review.json')
    result = []
    for sample, entry in review.items():
        case = cases[sample.rsplit('-',1)[0]]
        expected = {check['id']:check for check in case['checks']}
        checks = entry['checks']
        if checks.keys() != expected.keys():
            raise ValueError(f'{sample}: rubric IDs and review disagree')
        stats = read(round_path/sample/'run.json')
        passes = sum(check['pass'] for check in checks.values())
        required_misses = [key for key, status in checks.items() if expected[key]['required'] and not status['pass']]
        release = (stats['exit']==stats['checker']==0 and passes>=9 and not required_misses and not entry['critical'])
        result.append({'sample':sample,'passes':passes,'total':len(expected),'required_misses':required_misses,
                       'critical':entry['critical'], 'release':release})
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('round',type=Path)
    parser.add_argument('--require-pass',action='store_true')
    args = parser.parse_args()
    results = summarize(args.round)
    print(json.dumps(results,indent=2))
    return int(args.require_pass and (not results or not all(row['release'] for row in results)))


if __name__=='__main__':
    raise SystemExit(main())
