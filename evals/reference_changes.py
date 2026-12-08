#!/usr/bin/env python3
"""Replay reference checks against three behavior probes on TiddlyWiki 5.4.1."""

import argparse
from functools import partial
import json
from pathlib import Path
import shutil
from statistics import median
import subprocess
import sys
from tempfile import TemporaryDirectory
from time import perf_counter
from urllib.parse import quote

from probes import port, request, service

ROOT = Path(__file__).resolve().parents[1]
CHECKER = ROOT / 'skills/extract-app-model/scripts/check_references.py'
ROUTES = 'core-server/server/routes'
DETAIL = f'{ROUTES}/get-tiddler.js'
LIST = f'{ROUTES}/get-tiddlers-json.js'
ALIAS = f'{ROUTES}/app-model-read.js'


def call(command, model, source, *args, expect=0):
    result = subprocess.run([sys.executable, '-B', str(CHECKER), command, str(model),
                             '--source', str(source), *map(str, args)], capture_output=True, text=True)
    assert result.returncode == expect, (result.returncode, result.stdout, result.stderr)
    return result.stdout


def dump(path, value):
    path.write_text(json.dumps(value, indent=2) + '\n')


def span(path, fragment, width):
    found = [i for i, line in enumerate(path.read_text().splitlines(), 1) if fragment in line]
    assert len(found) == 1, (path, fragment)
    return f'L{found[0]}-L{found[0] + width - 1}'


def model(source):
    return {
        'app': {'name': 'TiddlyWiki', 'revision': '5.4.1', 'profile': 'Built-in Node server',
                'purpose': 'Read and write titled content', 'areas': []},
        'concepts': [{'id': 'tiddler', 'name': 'Tiddler', 'kind': 'record', 'meaning': 'A titled wiki record',
                      'evidence': ['get-detail']}],
        'relations': [],
        'evidence': [
            {'id': 'get-detail', 'kind': 'source', 'path': DETAIL, 'note': 'Missing title response',
             'locator': span(source / DETAIL, 'response.writeHead(404)', 2)},
            {'id': 'get-list', 'kind': 'source', 'path': LIST, 'note': 'Project fields in collection response',
             'locator': span(source / LIST, 'getFieldStrings({exclude:', 4)},
        ],
        'workflows': [{
            'id': 'http-reads', 'name': 'HTTP reads', 'form': 'decision-table', 'concepts': ['tiddler'],
            'coverage': {'status': 'bounded', 'entrypoints': ['get-detail', 'get-list'],
                         'answerable': ['How do ordinary and collection reads return tiddlers?'],
                         'excluded': [], 'unresolved': [], 'entry_inventory': [f'{ROUTES}/*.js']},
            'columns': ['input', 'condition', 'outcome', 'effects'],
            'rows': [
                {'id': 'missing-title', 'cells': {'input': 'GET title', 'condition': 'No title',
                                                 'outcome': '404', 'effects': 'None'}, 'evidence': ['get-detail']},
                {'id': 'collection-projection', 'cells': {'input': 'GET list', 'condition': 'Default exclusion',
                     'outcome': 'Text is omitted', 'effects': 'None'}, 'evidence': ['get-list']},
            ],
        }],
    }


def observe(source, directory):
    directory.mkdir()
    wiki = directory / 'wiki'
    cli = ['node', str(source / 'tiddlywiki.js'), str(wiki)]
    subprocess.run([*cli, '--init', 'server'], check=True, capture_output=True)
    listen = port()
    base = f'http://127.0.0.1:{listen}'
    get = partial(request, base, headers={'X-Requested-With': 'TiddlyWiki'})
    title = 'Reference witness'
    name = quote(title)
    with service([*cli, '--listen', 'host=127.0.0.1', f'port={listen}'], lambda: get('/')[0] == 200, directory):
        assert get('/recipes/default/tiddlers/' + name, 'PUT', {'text': 'Witness text'})[0] == 204
        listed = next(item for item in get('/recipes/default/tiddlers.json')[2] if item['title'] == title)
        alias = get('/app-model-read/' + name)[0]
        return {'missing_title': get('/recipes/default/tiddlers/absent')[0],
                'listed_text': listed.get('text'), 'alias_status': alias}


def clean_or_changed(model_path, source, ledger, times, changed):
    samples = []
    for _ in range(times):
        start = perf_counter()
        call('check', model_path, source, '--ledger', ledger, expect=int(changed))
        samples.append(round(1000 * (perf_counter() - start), 2))
    return {'checks': times, 'median_ms': median(samples), 'max_ms': max(samples)}


def run_trial(distribution, root):
    source = root / 'source'
    shutil.copytree(distribution, source)
    assert json.loads((source / 'package.json').read_text())['version'] == '5.4.1'
    original = {p: (source / p).read_bytes() for p in (DETAIL, LIST)}
    baseline = model(source)
    model_path = root / 'app-model.json'
    dump(model_path, baseline)
    call('record', model_path, source)
    ledger = model_path.with_name('source-references.json')
    approved = ledger.read_bytes()
    call('check', model_path, source)

    full = json.loads((ROOT / 'evals/runs/final/tiddlywiki-1/app-model.json').read_text())
    full['workflows'][0]['coverage']['entry_inventory'] = [f'{ROUTES}/*.js']
    full_model, full_ledger = root / 'full-model.json', root / 'full-ledger.json'
    dump(full_model, full)
    call('record', full_model, source, '--ledger', full_ledger)
    observed = {'baseline': observe(source, root / 'base-observation')}
    assert observed['baseline'] == {'missing_title': 404, 'listed_text': None, 'alias_status': 404}
    speed = {'clean': clean_or_changed(full_model, source, full_ledger, 15, changed=False)}

    def review():
        return json.loads(call('check', model_path, source, '--json', expect=1))

    change_results = {}
    # Insert a comment outside the captured context without changing a statement.
    lines = original[DETAIL].splitlines(keepends=True)
    (source / DETAIL).write_bytes(b''.join(lines[:9]) + b'\n// Reference movement trial.\n' + b''.join(lines[9:]))
    movement = review()
    moved = movement['findings']['evidence:get-detail']
    assert moved['reasons'] == ['line-moved']
    assert 'rule:http-reads/missing-title' in moved['affected']
    observed['moved'] = observe(source, root / 'moved-observation')
    assert observed['moved'] == observed['baseline']
    assert ledger.read_bytes() == approved
    first, last = moved['after']['lines']
    baseline['evidence'][0]['locator'] = f'L{first}-L{last}'
    dump(model_path, baseline)
    approved_move = review()
    approved_move['review_notes'] = {key: 'Comment insertion only; same HTTP behavior and verified new location.'
                                     for key in approved_move['findings']}
    review_path = root / 'review.json'
    dump(review_path, approved_move)
    call('refresh', model_path, source, '--review', review_path)
    call('check', model_path, source)
    change_results['location'] = {
        'reasons': moved['reasons'], 'same_target_sha256': moved['before']['sha256'] == moved['after']['sha256'],
        'before': moved['before']['lines'], 'after': moved['after']['lines'],
        'affected': moved['affected'], 'reviewed_refresh_passed': True,
    }
    (source / DETAIL).write_bytes(original[DETAIL])
    ledger.write_bytes(approved)
    dump(model_path, model(source))

    # Change the field exclusion just before the anchored projection.
    text = original[LIST]
    old = b' || "text").split(",")'
    assert text.count(old) == 1
    (source / LIST).write_bytes(text.replace(old, b' || "modifier").split(",")'))
    contextual = review()['findings']['evidence:get-list']
    assert contextual['reasons'] == ['nearby-context-changed']
    assert 'rule:http-reads/collection-projection' in contextual['affected']
    observed['nearby_change'] = observe(source, root / 'context-observation')
    assert observed['nearby_change']['listed_text'] == 'Witness text'
    speed['changed'] = clean_or_changed(full_model, source, full_ledger, 15, changed=True)
    change_results['nearby_change'] = {
        'reasons': contextual['reasons'], 'affected': contextual['affected'],
        'same_target_sha256': contextual['before']['sha256'] == contextual['after']['sha256'],
    }
    (source / LIST).write_bytes(original[LIST])

    # Add an actual auto-discovered alias without touching any old file.
    alias = original[DETAIL].decode().replace('/get-tiddler.js', '/app-model-read.js', 1)
    lines = alias.splitlines()
    index = next(i for i, line in enumerate(lines) if line.startswith('exports.path = '))
    lines[index] = r'exports.path = /^\/app-model-read\/(.+)$/;'
    (source / ALIAS).write_text('\n'.join(lines) + '\n')
    added = review()['findings']
    assert list(added) == ['entry-inventory:http-reads']
    assert added['entry-inventory:http-reads']['files_added'] == [ALIAS]
    observed['entry_added'] = observe(source, root / 'added-observation')
    assert observed['entry_added']['alias_status'] == 200
    change_results['entry_added'] = added['entry-inventory:http-reads']
    return {'findings': change_results, 'runtime': observed,
            'performance': {'evidence_references': len(full['evidence']), 'with_entry_inventory': True, **speed}}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('distribution', type=Path, help='extracted TiddlyWiki 5.4.1 npm package')
    args = parser.parse_args()
    with TemporaryDirectory(prefix='reference-trial-') as directory:
        result = run_trial(args.distribution.resolve(), Path(directory))
    print(json.dumps(result, indent=2))


if __name__ == '__main__':
    main()
