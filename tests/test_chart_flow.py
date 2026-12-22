"""Exercise the integrated chart endpoints with a synthetic clock and no models."""
from tempfile import TemporaryDirectory
from unittest import TestCase

from learning.server import create_app


class ChartFlow(TestCase):
    def setUp(self):
        d = TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.now = 1_800_000_000
        self.app = create_app(d.name, clock=lambda: self.now)
        self.app.testing = True
        self.c = self.app.test_client()
        self.c.get('/api/state')
        self.c.post('/api/reset', json={'confirm': True})
        self.enrol()

    def enrol(self):
        self.assertEqual(self.c.post('/api/path', json={'course': 'data'}).status_code, 200)

    def post(self, kind, action='start', code=200, **fields):
        r = self.c.post('/api/charts', json=dict(fields, kind=kind, action=action))
        self.assertEqual(r.status_code, code, r.get_json())
        return r.get_json()

    def test_five_activities_cannot_change_grades(self):
        before = self.c.get('/api/state').json
        cases = [('experiment', {'start': 80, 'choice': 1}, True),
                 ('diagnosis', {'first': 1, 'second': 2}, None),
                 ('teach', {'claim':'rose','evidence':'ends','change':5}, True),
                 ('mission', {'action':0,'reason':2}, False),
                 ('revision', 0, True)]
        for kind, answer, expected in cases:
            if kind == 'revision':
                self.now += 6*3600-1
                self.assertIsNone(self.post(kind)['task'])
                self.now += 1
            task = self.post(kind)
            self.assertFalse({'hint','answer'} & task['task'].keys())
            token = task['token']
            self.post(kind, 'submit', 400, token=token, answer=False)
            item = self.post(kind, 'submit', token=token, answer=answer)
            self.assertIs(item['result']['correct'], expected, kind)
            self.post(kind, 'submit', 400, token=token, answer=answer)
        self.assertEqual(before, self.c.get('/api/state').json)
        stats = self.c.get('/api/charts').json
        self.assertEqual(sum(len(g['attempts']) for g in stats['profile']['skills']),5)

    def test_review_hint_cannot_be_reset_in_second_tab(self):
        first = self.post('experiment')
        self.post('experiment','submit',token=first['token'],answer={'start':80,'choice':1})
        self.now += 86400
        old = self.post('revision')
        self.post('revision','hint',token=old['token'])
        other = self.post('experiment')
        self.post('experiment','submit',token=other['token'],answer={'start':0,'choice':0})
        self.post('revision','submit',400,token=old['token'],answer=1)
        new = self.post('revision')
        self.assertEqual(old['task'],new['task'])
        self.assertTrue(new['hint'])
        outcome = self.post('revision','submit',token=new['token'],answer=1)
        self.assertTrue(outcome['helped'])
        self.assertEqual(outcome['reviews'][0]['due'],self.now+43200)

    def test_reset_and_browser_isolation(self):
        other = self.app.test_client()
        other.get('/api/state')
        other.post('/api/path',json={'course':'data'})
        token = self.post('experiment')['token']
        self.assertEqual(other.post('/api/charts',json={'kind':'experiment','action':'hint','token':token}).status_code,400)
        self.c.post('/api/reset',json={'confirm':True})
        self.post('experiment',code=400)
        self.enrol()
        self.post('experiment','hint',400,token=token)
        self.assertFalse(self.c.get('/api/charts').json['reviews'])
        for budget in (True,-1,0,86401):
            self.post('','budget',400,seconds=budget)

    def test_partial_progress_and_help_change_plan(self):
        self.c.post('/api/view',json={'lesson':'baseline','position':20,'ranges':[[0,20]]})
        short = self.post('','budget',seconds=10)
        self.assertEqual(short['plan']['steps'][0]['href'],'#watch/baseline/2/20/28')
        first = self.post('experiment')
        self.post('experiment','hint',token=first['token'])
        self.post('experiment','submit',token=first['token'],answer={'start':80,'choice':1})
        result = self.post('','budget',seconds=30)
        self.assertEqual(result['profile']['skills'][0]['status'],'hinted')
        self.assertEqual(result['plan']['steps'][0]['href'],'#charts/experiment')
        again = self.post('experiment')
        self.post('experiment','submit',token=again['token'],answer={'start':66,'choice':2})
        result = self.c.get('/api/charts').json
        self.assertEqual(result['profile']['skills'][0]['status'],'no_hint_recorded')
        self.assertIn('#watch/rates',result['plan']['steps'][0]['href'])
