#!/usr/bin/env python3
"""Record, compare, and explicitly refresh approved model source references."""

import argparse
from collections import defaultdict
from functools import cached_property
from hashlib import sha256
import json
import os
from pathlib import Path, PurePosixPath
import sys
from tempfile import NamedTemporaryFile

from check_model import distinct_object, fields, index, line_range, require, source_path, string

CONTEXT_LINES = 8
FORMAT_VERSION = 1


def fingerprint(data):
    return sha256(data).hexdigest()


def json_fingerprint(data):
    return fingerprint(json.dumps(data, sort_keys=True, separators=(',', ':')).encode('utf-8'))


def read_json(path):
    return json.loads(path.read_text(encoding='utf-8'), object_pairs_hook=distinct_object)


class Unresolved(ValueError):
    """A source reference cannot be matched unambiguously."""


class SourceFile:
    def __init__(self, data):
        self.data = data
        self.digest = fingerprint(data)

    @cached_property
    def lines(self):
        return self.data.splitlines(keepends=True)

    @cached_property
    def line_index(self):
        rows = defaultdict(list)
        for line, content in enumerate(self.lines, 1):
            rows[fingerprint(content)].append(line)
        return rows

    def unique_line(self, token):
        encoded = token.encode('utf-8')
        if b'\n' in encoded or b'\r' in encoded:
            raise ValueError('source locator tokens must fit on one line')
        hits = [number for number, line in enumerate(self.lines, 1) if encoded in line]
        if len(hits) != 1:
            reason = 'ambiguous' if hits else 'missing'
            raise Unresolved(f'{reason} token {token!r}')
        return hits[0]

    def capture(self, first, last):
        if not 1 <= first <= last <= len(self.lines):
            raise Unresolved(f'line range L{first}-L{last} is outside the file')
        before = self.lines[max(0, first - 1 - CONTEXT_LINES):first - 1]
        after = self.lines[last:last + CONTEXT_LINES]
        return {
            'file_sha256': self.digest,
            'lines': [first, last],
            'sha256': fingerprint(b''.join(self.lines[first - 1:last])),
            'first_line_sha256': fingerprint(self.lines[first - 1]),
            'context_before_sha256': fingerprint(b''.join(before)),
            'context_after_sha256': fingerprint(b''.join(after)),
        }

    def rewind(self, previous):
        first, last = previous['lines']
        if last <= len(self.lines):
            current = self.capture(first, last)
            if current['sha256'] == previous['sha256']:
                return current
        width = last - first
        matches = []
        for start in self.line_index.get(previous['first_line_sha256'], ()):
            if start + width <= len(self.lines):
                candidate = self.capture(start, start + width)
                if candidate['sha256'] == previous['sha256']:
                    matches.append(candidate)
                    if len(matches) > 1:
                        raise Unresolved('multiple copies of the previous range; set precise markers or a verified locator')
        if not matches:
            raise Unresolved('previous range not found; inspect the file and set a verified locator or markers')
        return matches[0]


class Sources:
    def __init__(self, source):
        self.root = source.resolve()
        require(self.root.is_dir(), 'source root must be a directory')
        self.files = {}
        self.inventories = {}

    def file(self, name):
        if name not in self.files:
            path = source_path(self.root, name)
            if not path.is_file():
                raise Unresolved(f'source file missing: {name}')
            self.files[name] = SourceFile(path.read_bytes())
        return self.files[name]

    def inventory(self, patterns):
        key = tuple(patterns)
        if key not in self.inventories:
            matched = {}
            for pattern in patterns:
                for path in self.root.glob(pattern):
                    if path.is_file():
                        name = path.relative_to(self.root).as_posix()
                        if name not in matched:
                            matched[name] = self.file(name).digest
            self.inventories[key] = dict(sorted(matched.items()))
        return self.inventories[key]


def string_list(items, name):
    require(isinstance(items, list) and all(map(string, items)), f'{name}: expected a string array')
    require(len(set(items)) == len(items), f'{name}: duplicate entries')
    return items


def inputs(model):
    require(isinstance(model, dict), 'model must be an object')
    fields(model.get('app'), ('revision',), 'app')
    evidence = index(model, 'evidence', 'model')
    owners = defaultdict(list)
    inventories = {}
    for identifier, item in evidence.items():
        fields(item, ('path', 'locator'), identifier)
        refs = string_list(item.get('context', []), f'{identifier}.context')
        require(all(ref in evidence and ref != identifier for ref in refs), f'{identifier}: invalid context reference')
        if 'markers' in item:
            fields(item['markers'], ('start', 'end_before'), f'{identifier}.markers')
            require(line_range(item['locator']) is not None, f'{identifier}: markers require a line locator')

    def bind(refs, owner):
        refs = string_list(refs, owner)
        stack = list(refs)
        visited = set()
        while stack:
            ref = stack.pop()
            require(ref in evidence, f'{owner}: unknown evidence {ref}')
            if ref not in visited:
                visited.add(ref)
                owners[ref].append(owner)
                stack.extend(evidence[ref].get('context', []))

    for group, kind in (('areas', 'area'), ('concepts', 'concept'), ('relations', 'relation')):
        scope = model['app'] if group == 'areas' else model
        for key, item in index(scope, group, kind).items():
            bind(item['evidence'], f'{kind}:{key}')
    for key, workflow in index(model, 'workflows', 'model').items():
        workflow_owner = f'workflow:{key}'
        coverage = workflow['coverage']
        bind(coverage['entrypoints'], workflow_owner)
        for field in ('excluded', 'unresolved'):
            for item in coverage[field]:
                bind(item['inspect'], workflow_owner)
        for row_id, row in index(workflow, 'rows', workflow_owner).items():
            bind(row['evidence'], f'rule:{key}/{row_id}')
        if 'entry_inventory' in coverage:
            patterns = string_list(coverage['entry_inventory'], f'{workflow_owner}.entry_inventory')
            require(patterns, f'{workflow_owner}: entry inventory cannot be empty')
            for pattern in patterns:
                path = PurePosixPath(pattern)
                require(not path.is_absolute() and '..' not in path.parts and '\\' not in pattern,
                        f'{workflow_owner}: inventory patterns must be repository-relative')
            inventories[key] = sorted(patterns)
    return evidence, {key: sorted(set(items)) for key, items in owners.items()}, inventories


def definition(item):
    return {key: item[key] for key in ('path', 'locator', 'markers') if key in item}


def locate(file, spec, previous):
    locator = spec['locator']
    span = line_range(locator)
    if 'markers' in spec:
        markers = spec['markers']
        first = file.unique_line(markers['start'])
        last = file.unique_line(markers['end_before']) - 1
        return file.capture(first, last)
    if span is None:
        line = file.unique_line(locator)
        return file.capture(line, line)
    if previous is not None and previous['reference'] == spec:
        return file.rewind(previous)
    return file.capture(*span)


def snapshot(model, source, baseline=None):
    sources = Sources(source)
    evidence, owners, inventories = inputs(model)
    entries = {}
    old_entries = baseline['references'] if baseline else {}
    for key, item in evidence.items():
        spec = definition(item)
        previous = old_entries.get(key)
        metadata = {'reference': spec, 'affected': owners.get(key, [])}
        try:
            file = sources.file(spec['path'])
            if previous and previous['reference'] == spec and file.digest == previous.get('file_sha256'):
                captured = previous
            else:
                captured = locate(file, spec, previous)
            entries[key] = {**captured, **metadata}
        except Unresolved as exc:
            entries[key] = {**metadata, 'problem': str(exc)}
    return {
        'format_version': FORMAT_VERSION,
        'model_revision': model['app']['revision'],
        'references': entries,
        'entry_inventories': {key: {'patterns': patterns, 'files': sources.inventory(patterns)}
                              for key, patterns in inventories.items()},
    }


def differences(old, new):
    findings = {}
    left, right = old['references'], new['references']
    for key in sorted(left.keys() | right.keys()):
        before, after = left.get(key, {}), right.get(key, {})
        reasons = []
        if not before:
            reasons.append('reference-added')
        if not after:
            reasons.append('reference-removed')
        if 'problem' in after:
            reasons.append('unresolved')
        elif before and after:
            if before['reference'] != after['reference']:
                reasons.append('locator-changed')
            if before['lines'] != after['lines']:
                reasons.append('line-moved')
            if before['sha256'] != after['sha256']:
                reasons.append('content-changed')
            if any(before[f'context_{side}_sha256'] != after[f'context_{side}_sha256'] for side in ('before', 'after')):
                reasons.append('nearby-context-changed')
        if before and after and before['affected'] != after['affected']:
            reasons.append('model-dependencies-changed')
        if reasons:
            findings[f'evidence:{key}'] = {
                'reasons': reasons,
                'affected': sorted(set(before.get('affected', ())) | set(after.get('affected', ()))),
                'before': before,
                'after': after,
            }
    left, right = old['entry_inventories'], new['entry_inventories']
    for key in sorted(left.keys() | right.keys()):
        before, after = left.get(key, {}), right.get(key, {})
        if before == after:
            continue
        first, second = before.get('files', {}), after.get('files', {})
        findings[f'entry-inventory:{key}'] = {
            'reasons': ['entry-inventory-changed'],
            'affected': [f'workflow:{key}'],
            'patterns_before': before.get('patterns', []),
            'patterns_after': after.get('patterns', []),
            'files_added': sorted(second.keys() - first.keys()),
            'files_removed': sorted(first.keys() - second.keys()),
            'files_changed': sorted(name for name in first.keys() & second.keys() if first[name] != second[name]),
        }
    return findings


def publishable(state):
    problems = []
    for key, item in state['references'].items():
        if 'problem' in item:
            problems.append(f"{key}: {item['problem']}")
            continue
        locator = line_range(item['reference']['locator'])
        if locator is not None and list(locator) != item['lines']:
            first, last = item['lines']
            updated = f'L{first}' if first == last else f'L{first}-L{last}'
            problems.append(f'{key}: update model locator to {updated}, then regenerate the review')
    require(not problems, '\n'.join(problems))


def save(path, value, overwrite):
    with NamedTemporaryFile(mode='w', encoding='utf-8', dir=path.parent, delete=False) as file:
        temporary = Path(file.name)
        json.dump(value, file, indent=2, ensure_ascii=False, sort_keys=True)
        file.write('\n')
    try:
        if overwrite:
            os.replace(temporary, path)
        else:
            os.link(temporary, path)
    finally:
        temporary.unlink(missing_ok=True)


def report(model, baseline, current):
    findings = differences(baseline, current)
    return {
        'review_token': json_fingerprint([model, baseline, current]),
        'review_notes': {},
        'references_checked': len(current['references']),
        'inventories_checked': len(current['entry_inventories']),
        'findings': findings,
    }


def show(result):
    for key, change in result['findings'].items():
        print(f"{key}  {', '.join(change['reasons'])}")
        print(f"  Affected {', '.join(change['affected']) or '(no model consumers)'}")
        if key.startswith('evidence:'):
            for side in ('before', 'after'):
                item = change[side]
                if item:
                    print(f"  {side} {item['reference']['path']} {item.get('lines', item.get('problem'))}")
        else:
            for label in ('files_added', 'files_removed', 'files_changed'):
                if change[label]:
                    print(f"  {label} {', '.join(change[label])}")
    print(f"{result['references_checked']} references, {result['inventories_checked']} entry inventories, "
          f"{len(result['findings'])} need review")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command', choices=('record', 'check', 'refresh'))
    parser.add_argument('model', type=Path)
    parser.add_argument('--source', type=Path, required=True)
    parser.add_argument('--ledger', type=Path, help='defaults to source-references.json beside the model')
    parser.add_argument('--json', action='store_true', help='emit a JSON check or review report')
    parser.add_argument('--review', type=Path, help='JSON report with review_notes completed for refresh')
    args = parser.parse_args()
    ledger = args.ledger or args.model.with_name('source-references.json')
    try:
        require(args.model.resolve() != ledger.resolve(), 'model and ledger must use distinct paths')
        model = read_json(args.model)
        if args.command == 'record':
            state = snapshot(model, args.source)
            publishable(state)
            save(ledger, state, overwrite=False)
            print(f'Recorded {len(state["references"])} references in {ledger}')
            return 0
        baseline = read_json(ledger)
        require(isinstance(baseline, dict) and baseline.get('format_version') == FORMAT_VERSION,
                'unsupported reference ledger version')
        require(all(isinstance(baseline.get(key), dict) for key in ('references', 'entry_inventories')),
                'invalid reference ledger: references and entry_inventories must be objects')
        current = snapshot(model, args.source, baseline)
        result = report(model, baseline, current)
        if args.command == 'check':
            if args.json:
                print(json.dumps(result, indent=2, ensure_ascii=False))
            else:
                show(result)
            return int(bool(result['findings']))
        require(args.review is not None, 'refresh requires --review with a completed JSON report')
        review = read_json(args.review)
        require(isinstance(review, dict) and review.get('review_token') == result['review_token'],
                'source, ledger or model changed since review')
        notes = review.get('review_notes')
        require(isinstance(notes, dict) and notes.keys() == result['findings'].keys() and all(map(string, notes.values())),
                'each finding requires a review note')
        publishable(current)
        save(ledger, current, overwrite=True)
        print(f'Refreshed {len(current["references"])} reviewed references in {ledger}')
        return 0
    except (OSError, ValueError, KeyError, TypeError) as exc:
        print(f'Reference check failed: {exc}', file=sys.stderr)
        return 2


if __name__ == '__main__':
    raise SystemExit(main())
