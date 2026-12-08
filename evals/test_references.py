"""Check reference relocation, coverage, and review behavior at the CLI."""

import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

ROOT = Path(__file__).resolve().parents[1]
CLI = ROOT / 'skills/extract-app-model/scripts/check_references.py'


class ReferenceTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.directory = Path(temp.name)
        self.source = self.directory / 'source'
        self.source.mkdir()
        self.handler = self.source / 'handler.py'
        self.original = 'prologue\n' * 12 + 'allow := yes\nwork()\nreturn data\nend-handler\n'
        self.handler.write_text(self.original)
        registry = self.source / 'routes'
        registry.mkdir()
        self.route = registry / 'register.py'
        self.route.write_text('register handler\n')
        self.model_path = self.directory / 'app-model.json'
        self.ledger = self.directory / 'source-references.json'
        self.review = self.directory / 'review.json'
        self.model = {
            'app': {'revision': 'base', 'areas': []},
            'evidence': [
                {'id': 'handler', 'path': 'handler.py', 'locator': 'L14-L15', 'context': ['route']},
                {'id': 'route', 'path': 'routes/register.py', 'locator': 'register handler'},
            ],
            'concepts': [], 'relations': [],
            'workflows': [{
                'id': 'return-value', 'rows': [{'id': 'handle', 'evidence': ['handler']}],
                'coverage': {'entrypoints': ['route'], 'excluded': [], 'unresolved': [], 'entry_inventory': ['routes/*.py']},
            }],
        }
        self.write_model()

    def write_model(self):
        self.model_path.write_text(json.dumps(self.model))

    def call(self, command, *extra, code=0):
        result = subprocess.run([sys.executable, '-B', str(CLI), command, str(self.model_path), '--source',
                                 str(self.source), *map(str, extra)], capture_output=True, text=True)
        self.assertEqual(result.returncode, code, result.stdout + result.stderr)
        return result

    def check(self, changed=True):
        return json.loads(self.call('check', '--json', code=int(changed)).stdout)

    def approve(self, report):
        report['review_notes'] = {key: 'Compared source and verified the model outcome.' for key in report['findings']}
        self.review.write_text(json.dumps(report))

    def test_navigation_moves_and_requires_review(self):
        self.call('record')
        original_baseline = self.ledger.read_bytes()
        self.call('record', code=2)
        self.check(changed=False)
        self.handler.write_text('insert far away\n' + self.original)
        changed = self.check()
        finding = changed['findings']['evidence:handler']
        self.assertEqual(finding['reasons'], ['line-moved'])
        self.assertEqual(finding['after']['lines'], [15, 16])
        self.assertEqual(finding['before']['sha256'], finding['after']['sha256'])
        self.assertEqual(finding['affected'], ['rule:return-value/handle'])
        self.assertEqual(self.ledger.read_bytes(), original_baseline)
        self.call('refresh', code=2)
        self.approve(changed)
        self.call('refresh', '--review', self.review, code=2)
        self.model['evidence'][0]['locator'] = 'L15-L16'
        self.write_model()
        self.call('refresh', '--review', self.review, code=2)
        final = self.check()
        self.review.write_text(json.dumps(final))
        self.call('refresh', '--review', self.review, code=2)
        self.approve(final)
        self.call('refresh', '--review', self.review)
        self.check(changed=False)

    def test_context_and_entry_inventory_reach_owners(self):
        self.call('record')
        self.handler.write_text(self.original.replace('allow := yes', 'allow := no'))
        changed = self.check()['findings']
        self.assertEqual(changed['evidence:handler']['reasons'], ['nearby-context-changed'])
        self.handler.write_text(self.original)
        self.route.write_text('register handler\nnew-guard\n')
        changed = self.check()['findings']
        self.assertNotIn('evidence:handler', changed)
        self.assertIn('rule:return-value/handle', changed['evidence:route']['affected'])
        self.assertEqual(changed['entry-inventory:return-value']['files_changed'], ['routes/register.py'])
        self.route.write_text('register handler\n')
        (self.source / 'routes/new.py').write_text('register a second entry\n')
        changed = self.check()['findings']
        self.assertEqual(list(changed), ['entry-inventory:return-value'])
        self.assertEqual(changed['entry-inventory:return-value']['files_added'], ['routes/new.py'])

    def test_missing_or_ambiguous_clip_is_not_blessed(self):
        self.call('record')
        self.handler.write_text(self.original.replace('return data', 'return None'))
        finding = self.check()['findings']['evidence:handler']
        self.assertEqual(finding['reasons'], ['unresolved'])
        self.handler.write_text('first shift\n' + self.original + self.original)
        finding = self.check()['findings']['evidence:handler']
        self.assertIn('multiple copies', finding['after']['problem'])
        self.handler.unlink()
        finding = self.check()['findings']['evidence:handler']
        self.assertIn('source file missing', finding['after']['problem'])

    def test_markers_detect_a_changed_target_and_stale_review(self):
        self.model['evidence'][0]['markers'] = {'start': 'work()', 'end_before': 'end-handler'}
        self.write_model()
        self.call('record')
        self.handler.write_text(self.original.replace('return data', 'return None'))
        report = self.check()
        self.assertEqual(report['findings']['evidence:handler']['reasons'], ['content-changed'])
        self.approve(report)
        self.handler.write_text(self.original.replace('return data', 'return fallback'))
        self.call('refresh', '--review', self.review, code=2)
        self.approve(self.check())
        self.call('refresh', '--review', self.review)
        self.check(changed=False)


if __name__ == '__main__':
    unittest.main()
