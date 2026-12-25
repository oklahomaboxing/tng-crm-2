import unittest
import test_tng_assistant as fixtures
from app.models import Member

class PilotTests(unittest.TestCase):
    setUp = fixtures.TngAssistantTests.setUp
    tearDown = fixtures.TngAssistantTests.tearDown
    headers = fixtures.TngAssistantTests.headers
    event_data = fixtures.TngAssistantTests.event_data
    path = '/api/tng-ai/v1/ask'

    def test_access(self):
        payload = dict(question='tickets')
        self.assertEqual(self.client.post(self.path, json=payload).status_code, 401)
        for role in ('staff', 'member', 'fighter', 'rep'):
            self.assertEqual(self.client.post(self.path, headers=self.headers(role), json=payload).status_code, 403)

    def test_report_parity_and_followup(self):
        self.event_data()
        for q in ('tickets','members','briefing','fight card','priorities'):
            args = dict(headers=self.headers(), json=dict(question=q))
            result = self.client.post(self.path, **args)
            self.assertEqual(result.status_code, 200)
            self.assertIn('no-store',result.headers['cache-control'])
            self.assertNotIn('PRIVATE BUYER', result.text)
            self.assertEqual(result.json()['answer'], self.client.post('/api/assistant/briefing', **args).json()['answer'])
        follow = self.client.post(self.path, headers=self.headers(), json=dict(question='more',previous_topic='tickets'))
        self.assertEqual(follow.json()['topic'],'tickets')

    def test_no_action(self):
        before = self.db.query(Member).count()
        result = self.client.post(self.path, headers=self.headers(),json=dict(question='delete members'))
        self.assertEqual(result.json()['topic'], 'help')
        self.assertEqual(self.db.query(Member).count(),before)

    def test_command_mode(self):
        self.event_data()
        def ask(q, previous=None):
            result = self.client.post(self.path, headers=self.headers(), json=dict(
                question=q, concise=True, previous_topic=previous))
            self.assertEqual(result.status_code, 200, result.text)
            return result.json()
        self.assertIn('sir', ask('Jarvis, brief me')['answer'])
        self.assertEqual(ask('Hey Jarvis, open the fight card')['navigate'], 'Promoter')
        self.assertNotIn('navigate', ask('open members and delete them'))
        self.assertIn('3 tickets', ask('ticket sales')['answer'])
        self.assertIn('Fall Brawl', ask('details','tickets')['answer'])
        self.assertIn('Fall Brawl', ask('fight card')['answer'])
        self.assertIn('priority', ask('what needs my attention')['answer'])
        self.assertIn('service', ask('Jarvis')['answer'])
