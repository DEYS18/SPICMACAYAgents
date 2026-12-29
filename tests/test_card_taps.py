"""Taps on the "Which one did you mean?" cards: saved by the app, one choice settles every event printed with that name, and the reply
says what is left. The new portal's assistant behaves the same (apr-assistant/tools/__tests__/tap.test.ts)."""
import json
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from helpers import FakeLLM, build_test_services  # noqa: E402

from app.assistant_setup import create_assistant_app  # noqa: E402
from app.skills.base import SkillContext  # noqa: E402


class CardTaps(unittest.TestCase):
    def setUp(self):
        self.llm = FakeLLM()
        self.s, self.db, self.tmp = build_test_services(self.llm)
        self.app = create_assistant_app(self.s)
        self.c = self.app.test_client()
        self.c.post('/api/assistant/start', json={})
        with self.c.session_transaction() as sess:
            self.cid = sess['conv_id']

    def program(self, *artists, events=5, printed='The Bombay IIT'):
        st = self.s.store.load(self.cid)
        st.draft.set_program({'program_type': 'virasat'})
        for _ in range(events):
            i, _ = st.draft.add_event({'date': '19-12-2026'})
            st.draft.update_event(i, {'institution_name': printed})
        for name, role, at in artists:
            st.draft.set_artist({'name': name}, role, at)
        self.s.store.save(st)

    def draft(self):
        return self.s.store.load(self.cid).draft

    def tap(self, cont=True, **payload):
        r = self.c.post('/api/assistant/action', json={'type': 'select_candidate', 'payload': payload, 'continue': cont})
        self.assertEqual(r.status_code, 200)
        return r.get_json()

    def places(self):
        return [e.get('institution_id') for e in self.draft().d['events']]

    def test_one_tap_settles_every_event_printed_with_the_name_without_the_ai(self):
        self.program(('Ravi Shankar', 'main', 0))
        j = self.tap(kind='institution', id=1, label='X', event_index=0, more_on_screen=True)     # the AI has nothing to say: it is not asked
        self.assertEqual(self.places(), [1] * 5)
        self.assertEqual(j['settled'], {'kind': 'institution', 'id': 1, 'said': None, 'events': [0, 1, 2, 3, 4]})
        self.assertIn('is set for events 1, 2, 3, 4, 5.', j['reply'])
        self.assertIn('Still to choose: Ravi Shankar.', j['reply'])
        self.assertEqual(j['ui']['candidates'], [])               # its card is on the screen already

    def test_the_next_card_comes_when_none_is_open(self):
        self.program(('Ravi Shankar', 'main', 0), events=2)
        j = self.tap(kind='institution', id=1, label='X', event_index=0)
        card = j['ui']['candidates'][0]
        self.assertEqual((card['kind'], card['query'], card['role'], card['event_index']), ('artist', 'Ravi Shankar', 'main', 0))

    def test_the_ai_goes_on_when_all_is_chosen_or_nothing_can_be_tapped(self):
        self.program(events=2)
        self.llm.push({'content': 'All set.'})
        self.assertEqual(self.tap(kind='institution', id=1, label='X', event_index=0)['reply'], 'All set.')
        self.program(('Xqzw Vbnmkl', 'main', 0), events=1)
        self.llm.push({'content': 'Shall I add them?'})
        j = self.tap(kind='institution', id=1, label='X', event_index=2)
        self.assertEqual((j['ui']['candidates'], j['reply']), ([], 'Shall I add them?'))
        self.assertIn('ask whether to add them as new', json.dumps(self.s.store.load(self.cid).history))

    def test_changing_a_choice(self):
        self.program(events=3)
        self.tap(cont=False, kind='institution', id=1, label='X', event_index=0)
        self.tap(cont=False, kind='institution', id=2, label='Y', event_index=2)                    # its own card: only that event
        self.assertEqual(self.places(), [1, 1, 2])
        self.tap(cont=False, kind='institution', id=3, label='Z', event_index=0, replaces='1')      # the card's choice changed: both follow
        self.assertEqual(self.places(), [3, 3, 2])
        st = self.s.store.load(self.cid)
        st.draft.set_artist({'name': 'Somnath Testwala'}, 'accompanying', 0)
        self.s.store.save(st)
        self.tap(cont=False, kind='artist', id=2, label='A', role='accompanying', event_index=0, said='Somnath Testwala')
        self.tap(cont=False, kind='artist', id=1, label='B', role='accompanying', event_index=0, said='Somnath Testwala', replaces='2')
        self.assertEqual([a['artist_id'] for a in self.draft().d['events'][0]['artists']], [1])

    def test_another_city_or_name_is_not_settled_along(self):
        self.program(events=3)
        st = self.s.store.load(self.cid)
        st.draft.update_event(0, {'city': 'Mumbai'})
        st.draft.update_event(1, {'city': 'Delhi'})
        st.draft.update_event(2, {'institution_name': 'Alumni Centre'})
        self.s.store.save(st)
        self.tap(kind='institution', id=1, label='X', event_index=0, more_on_screen=True)
        self.assertEqual(self.places(), [1, None, None])

    def test_a_failed_choice_claims_nothing(self):
        self.program(events=2)
        j = self.tap(cont=False, kind='institution', id=99999, label='Gone', event_index=0)
        self.assertIsNone(j['settled'])
        self.assertIn('No institution', j['reply'])

    def test_a_new_institution_settles_the_same_name_too(self):
        self.program(events=3, printed='Zenith Hall')
        st = self.s.store.load(self.cid)
        res = self.s.registry.execute('add_institution', {'name': 'Zenith Hall', 'city': 'Mumbai', 'event_index': 1, 'force': True},
                                      SkillContext(self.s, st, actor={}, via='button'))
        self.assertTrue(res['ok'], res)
        self.assertEqual({e['institution_id'] for e in st.draft.d['events']}, {res['institution_id']})


if __name__ == '__main__':
    unittest.main()
