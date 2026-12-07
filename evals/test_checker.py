"""Verify the checker catches errors independently of agent-produced models."""

from copy import deepcopy
import importlib.util
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

CHECKER = Path(__file__).resolve().parents[1] / 'skills/extract-app-model/scripts/check_model.py'
SPEC = importlib.util.spec_from_file_location('check_model', CHECKER)
CHECK = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(CHECK)


class ModelCheckTest(unittest.TestCase):
    def setUp(self):
        directory = TemporaryDirectory(prefix='app-model-check-')
        self.addCleanup(directory.cleanup)
        self.source = Path(directory.name).resolve()
        (self.source / 'app.txt').write_text('register action\ncall returns done\n')
        ref = ['entry']
        self.model = {
            'app': {'name':'Example','purpose':'Operate one task','revision':'fixture','profile':'Local',
                    'areas':[{'id':'tasks','name':'Tasks','purpose':'Manage a task','evidence':ref}]},
            'evidence': [{'id':'entry','kind':'source','path':'app.txt','locator':'L1-L2','note':'Handler'}],
            'concepts': [{'id':'task','name':'Task','kind':'entity','meaning':'Work item','evidence':ref},
                         {'id':'operator','name':'Operator','kind':'actor','meaning':'Person who completes the task','evidence':ref}],
            'relations': [{'id':'works','from':'operator','to':'task','relationship':'completes',
                           'cardinality':{'targets_per_source':'0..*','sources_per_target':'unknown'},'evidence':ref}],
            'workflows': [{'id':'complete','name':'Complete','form':'decision-table','concepts':['task','operator'],
                           'coverage':{'status':'bounded','entrypoints':ref,'answerable':['What is the outcome?'],
                                       'excluded':[{'question':'What if a plugin is installed?','inspect':ref}], 'unresolved':[]},
                           'columns':['input','condition','outcome','effects'],
                           'rows':[{'id':'activate','evidence':ref,'cells':{'input':'task','condition':'open',
                                                                          'outcome':'done','effects':'mark task'}}]}],
        }

    def test_valid_model_and_readable_view(self):
        self.assertEqual(CHECK.validate(self.model,self.source)['rows'],1)
        view = CHECK.markdown(self.model)
        self.assertIn('## Ontology',view)
        self.assertIn('[entry](#evidence-entry)',view)
        self.assertIn('## Complete',view)

    def test_invalid_inputs(self):
        def dangling(model):
            model['relations'][0]['to']='unmodeled'

        def missing(anchor):
            anchor['evidence'][0]['locator']='L3'

        def escape(model):
            model['evidence'][0]['path']='../outside.txt'

        def open_scope(model):
            model['workflows'][0]['coverage']['excluded'][0]['inspect']=[]

        def incomplete(model):
            del model['workflows'][0]['rows'][0]['cells']['effects']

        for mutate, message in [(dangling,'endpoint'),(missing,'range'),(escape,'repository-relative'),
                                (open_scope,'references'),(incomplete,'effects')]:
            with self.subTest(mutate=mutate.__name__):
                model = deepcopy(self.model)
                mutate(model)
                with self.assertRaisesRegex(ValueError,message):
                    CHECK.validate(model,self.source)

    def test_duplicate_json_keys_are_rejected(self):
        with self.assertRaisesRegex(ValueError,'duplicate'):
            CHECK.distinct_object([('rules',1),('rules',2)])


if __name__=='__main__':
    unittest.main()
