#!/usr/bin/env python3
"""Check an extracted app model and optionally produce its Markdown view."""

import argparse
import json
from pathlib import Path, PurePosixPath
import re
import sys

FORMS = {
    'state-machine': ('from', 'trigger', 'guard', 'to', 'effects'),
    'decision-table': ('input', 'condition', 'outcome', 'effects'),
    'sequence': ('order', 'actor', 'action', 'outcome'),
    'data-flow': ('order', 'input', 'operation', 'output'),
    'invariant': ('condition', 'invariant', 'violation'),
}
ID = re.compile(r'[a-z0-9]+(?:-[a-z0-9]+)*')
CARDINALITIES = {'1', '0..1', '0..*', '1..*', 'unknown'}


def require(condition, context):
    if not condition:
        raise ValueError(context)


def distinct_object(pairs):
    result = dict(pairs)
    require(len(result) == len(pairs), 'duplicate JSON object key')
    return result


def string(value):
    return isinstance(value, str) and bool(value.strip())


def fields(obj, names, at):
    require(isinstance(obj, dict), f'{at} must be an object')
    for name in names:
        require(string(obj.get(name)), f'{at}.{name} must be a nonempty string')


def collection(obj, name, at):
    array = obj.get(name)
    require(isinstance(array, list), f'{at}.{name} must be an array')
    return array


def index(obj, name, at):
    result = {}
    for item in collection(obj, name, at):
        fields(item, ('id',), f'{at}.{name} item')
        key = item['id']
        require(ID.fullmatch(key) and key not in result, f'{at}.{name}: invalid or duplicate id {key!r}')
        result[key] = item
    return result


def references(payload, field, valid, at, minimum=1):
    values = collection(payload, field, at)
    require(len(values) >= minimum and all(isinstance(x, str) and x in valid for x in values),
            f'{at}.{field}: expected {minimum} or more valid references')


def source_path(source, name):
    relative = PurePosixPath(name)
    require(not relative.is_absolute() and '..' not in relative.parts and '\\' not in name,
            f'{name}: source path must be repository-relative')
    path = (source / name).resolve()
    try:
        path.relative_to(source)
    except ValueError as exc:
        raise ValueError(f'{name}: source path leaves the root') from exc
    return path


def line_range(locator):
    span = re.fullmatch(r'L(\d+)(?:-L(\d+))?', locator)
    return (int(span[1]), int(span[2] or span[1])) if span else None


def check_location(anchor, source, cache):
    name = anchor['path']
    path = source_path(source, name)
    if path not in cache:
        require(path.is_file(), f"{anchor['id']}: source file missing: {name}")
        cache[path] = path.read_text(encoding='utf-8', errors='replace')
    text = cache[path]
    locator = anchor['locator']
    span = line_range(locator)
    if span:
        first, last = span
        require(1 <= first <= last <= len(text.splitlines()), f"{anchor['id']}: invalid line range {locator}")
    else:
        require(locator in text, f"{anchor['id']}: token {locator!r} was not found in {name}")


def validate(model, source):
    require(isinstance(model, dict), 'model must be an object')
    app = model.get('app')
    fields(app, ('name','purpose','revision','profile'), 'app')
    anchors = index(model, 'evidence', 'model')
    concepts = index(model, 'concepts', 'model')
    relations = index(model, 'relations', 'model')
    workflows = index(model, 'workflows', 'model')
    areas = index(app, 'areas', 'app')
    require(all((anchors, concepts, workflows, areas)), 'evidence, concepts, workflows and areas must be nonempty')
    require(len(concepts) < 2 or relations, 'describe relationships between the app concepts')
    cache = {}
    for key, anchor in anchors.items():
        fields(anchor, ('kind','path','locator','note'), key)
        require(anchor['kind'] in ('source','test-source','observed'), f'{key}: invalid evidence kind')
        check_location(anchor, source, cache)
    for key, area in areas.items():
        fields(area, ('name','purpose'), key)
        references(area,'evidence',anchors,key)
    for key, concept in concepts.items():
        fields(concept, ('name','kind','meaning'), key)
        references(concept,'evidence',anchors,key)
    for key, relation in relations.items():
        fields(relation, ('from','to','relationship'), key)
        require(relation['from'] in concepts and relation['to'] in concepts, f'{key}: invalid relationship endpoint')
        bounds = relation.get('cardinality')
        directions = ('targets_per_source','sources_per_target')
        fields(bounds, directions, f'{key}.cardinality')
        require(all(bounds[d] in CARDINALITIES for d in directions), f'{key}: invalid cardinality')
        references(relation,'evidence',anchors,key)
    for key, workflow in workflows.items():
        fields(workflow, ('name','form'), key)
        references(workflow,'concepts',concepts,key)
        require(workflow['form'] in FORMS, f'{key}: unknown workflow form')
        coverage = workflow.get('coverage')
        fields(coverage, ('status',), f'{key}.coverage')
        require(coverage['status'] in ('partial','bounded'), f'{key}: invalid coverage status')
        references(coverage,'entrypoints',anchors,key)
        questions = collection(coverage,'answerable',key)
        require(questions and all(map(string,questions)), f'{key}: list answerable questions')
        for group in ('excluded','unresolved'):
            for item in collection(coverage,group,key):
                fields(item, ('question',), key)
                references(item,'inspect',anchors,key)
        columns = collection(workflow,'columns',key)
        require(all(isinstance(c,str) and ID.fullmatch(c) for c in columns) and len(set(columns))==len(columns)
                and set(FORMS[workflow['form']]).issubset(columns), f'{key}: malformed or incomplete formal columns')
        rows = index(workflow,'rows',key)
        require(rows, f'{key}: formal table is empty')
        for row_id, row in rows.items():
            cells = row.get('cells')
            fields(cells,columns,f'{key}.{row_id}.cells')
            require(cells.keys()==set(columns), f'{key}.{row_id}: cells and columns disagree')
            references(row,'evidence',anchors,f'{key}.{row_id}')
    return {'areas':len(areas), 'concepts':len(concepts), 'relations':len(relations),
            'workflows':len(workflows), 'rows':sum(len(w['rows']) for w in workflows.values()), 'anchors':len(anchors)}


def table(headers, rows):
    def row(items):
        return '| ' + ' | '.join(str(item).replace('|', r'\|').replace('\n',' ') for item in items) + ' |'
    return [row(headers), row(['---']*len(headers)), *(row(items) for items in rows)]


def markdown(model):
    def labels(ids):
        return ', '.join(f'[{key}](#evidence-{key})' for key in ids)
    app = model['app']
    lines = [f"# {app['name']}", '', app['purpose'], '', f"Revision `{app['revision']}`. Profile {app['profile']}", '',
             '## Business areas', '']
    lines += table(('Area','Purpose','Evidence'), ((a['name'],a['purpose'],labels(a['evidence'])) for a in app['areas']))
    lines += ['', '## Ontology', '']
    lines += table(('Concept','Kind','Meaning','Evidence'), ((f"{c['name']} (`{c['id']}`)",c['kind'],c['meaning'],labels(c['evidence']))
                                                               for c in model['concepts']))
    lines += [''] + table(('From','Relationship','To','Targets per source','Sources per target','Evidence'),
        ((r['from'],r['relationship'],r['to'],r['cardinality']['targets_per_source'],r['cardinality']['sources_per_target'],
          labels(r['evidence'])) for r in model['relations']))
    for workflow in model['workflows']:
        coverage = workflow['coverage']
        lines += ['', f"## {workflow['name']}", '', f"Coverage `{coverage['status']}` for the following questions.", '']
        lines += [f'- {q}' for q in coverage['answerable']]
        lines += ['', f"Entrypoints {labels(coverage['entrypoints'])}.", '']
        columns = workflow['columns']
        lines += table(('Rule',*columns,'Evidence'),
            ((r['id'],*(r['cells'][c] for c in columns),labels(r['evidence'])) for r in workflow['rows']))
        for label in ('excluded','unresolved'):
            if coverage[label]:
                lines += ['', f'### {label.title()}', '']
                lines += [f"- {item['question']} See {labels(item['inspect'])}." for item in coverage[label]]
    lines += ['', '## Evidence', '']
    lines += [f"- <a id=\"evidence-{e['id']}\"></a>`{e['path']}:{e['locator']}` ({e['kind']}). {e['note']}"
              for e in model['evidence']]
    return '\n'.join(lines) + '\n'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('model', type=Path)
    parser.add_argument('--source', type=Path, required=True)
    parser.add_argument('--markdown', type=Path)
    args = parser.parse_args()
    try:
        model = json.loads(args.model.read_text(encoding='utf-8'), object_pairs_hook=distinct_object)
        summary = validate(model,args.source.resolve())
        if args.markdown:
            args.markdown.write_text(markdown(model),encoding='utf-8')
    except (OSError, ValueError) as exc:
        print(f'Model check failed: {exc}',file=sys.stderr)
        return 1
    print(json.dumps(summary,sort_keys=True))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
