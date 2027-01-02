"""The capability library (skill_library/*/SKILL.md): read, offered to the model as an index, switched on by a tool,
carried in the system prompt from then on, and shown in the coordinator's session list."""
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from helpers import FakeLLM, build_test_services  # noqa: E402

from app.agents import prompts  # noqa: E402
from app.agents.state import ConversationState  # noqa: E402
from app.skills import library  # noqa: E402
from app.skills.base import SkillContext  # noqa: E402

GOOD = '---\nname: demo\ntitle: Demo\nwhen: Someone wants a demo.\nstatus: ready\ninputs:\n  - who | required | the person\n  - why | optional |\ntools:\n  - find_artist\n  - not_a_tool\n---\n# Demo\nDo it well.\n'


class LibraryFileTests(unittest.TestCase):
    def test_every_shipped_file_is_valid(self):
        lib = library.Library()
        items = lib.items()
        self.assertEqual(lib.problems, [])
        for name in ('apr', 'event-poster', 'profile-poster', 'artist-bio', 'accompanying-artists', 'registration-form',
                     'reimbursement-bills', 'donor-report', 'press-and-sandesh', 'letters-and-proposals', 'minutes-of-meeting',
                     'emails-and-captions', 'programme-planning', 'reel', 'drive-and-inbox'):
            self.assertIn(name, items)
            self.assertLessEqual(len(items[name]['body']), library.BODY_CAP)
            self.assertTrue(any(i['required'] for i in items[name]['inputs']), name)

    def test_tools_named_as_ready_exist(self):
        s, _, _ = build_test_services()
        known = {t['function']['name'] for t in s.registry.tool_specs(s)}
        for it in s.library.items().values():
            if it['status'] == 'ready':
                self.assertEqual([t for t in it['tools'] if t not in known], [], it['name'])

    def test_header_parsing_and_bad_files(self):
        meta, body = library.parse(GOOD)
        self.assertEqual(meta['tools'], ['find_artist', 'not_a_tool'])
        self.assertTrue(body.startswith('# Demo'))
        for bad in ('no header', '---\nname: x\n', '---\nname: Demo\ntitle: t\nwhen: w\n---\nb'):
            d = tempfile.mkdtemp()
            os.makedirs(os.path.join(d, 'demo'))
            open(os.path.join(d, 'demo', 'SKILL.md'), 'w').write(bad)
            lib = library.Library(d)
            self.assertEqual(lib.items(), {})
            self.assertEqual(len(lib.problems), 1)

    def test_an_edited_file_is_picked_up(self):
        d = tempfile.mkdtemp()
        os.makedirs(os.path.join(d, 'demo'))
        p = os.path.join(d, 'demo', 'SKILL.md')
        open(p, 'w').write(GOOD)
        lib = library.Library(d)
        self.assertIn('Do it well.', lib.get('demo')['body'])
        open(p, 'w').write(GOOD.replace('Do it well.', 'Do it better.'))
        os.utime(p, (os.path.getmtime(p) + 5,) * 2)
        self.assertIn('Do it better.', lib.get('demo')['body'])


class CapabilityFlowTests(unittest.TestCase):
    def setUp(self):
        self.llm = FakeLLM()
        self.s, _, _ = build_test_services(llm=self.llm)

    def test_index_is_in_the_prompt_and_rules_only_once_chosen(self):
        st = ConversationState()
        text = prompts.system_prompt(self.s, st, self.s.registry)
        self.assertIn('CAPABILITIES (beyond APR work)', text)
        self.assertIn('- profile-poster:', text)
        self.assertNotIn('CAPABILITY IN USE', text)
        self.assertNotIn('1080 x 1920', text)
        r = self.s.registry.execute('use_capability', {'name': 'reel'}, SkillContext(self.s, st))
        self.assertTrue(r['ok'])
        self.assertEqual(r['tools_not_connected'], ['make_reel'])
        self.assertTrue(any(i['key'] == 'photos' and i['required'] for i in r['inputs']))
        text = prompts.system_prompt(self.s, st, self.s.registry)
        self.assertIn('CAPABILITY IN USE: Reel or short video', text)
        self.assertIn('1080 x 1920', text)
        self.assertIn('NOT available here: make_reel', text)
        self.s.registry.execute('end_capability', {}, SkillContext(self.s, st))
        self.assertNotIn('CAPABILITY IN USE', prompts.system_prompt(self.s, st, self.s.registry))

    def test_unknown_and_switched_off(self):
        st = ConversationState()
        r = self.s.registry.execute('use_capability', {'name': 'nope'}, SkillContext(self.s, st))
        self.assertFalse(r['ok'])
        self.assertIn('artist-bio', r['error'])
        self.s.gov.set_setting('capabilities.reel.enabled', False, 'test')
        self.assertFalse(self.s.registry.execute('use_capability', {'name': 'reel'}, SkillContext(self.s, st))['ok'])
        self.assertNotIn('- reel:', prompts.system_prompt(self.s, st, self.s.registry))

    def test_a_turn_switches_and_the_next_model_call_carries_the_rules(self):
        st = self.s.store.new({'email': 'a@spicmacay.com', 'name': 'A'})
        self.llm.push({'tool_calls': [('use_capability', {'name': 'artist-bio'})]}, {'content': 'Please share the bio-data.'})
        res = self.s.orchestrator.run_turn(st, 'Write a bio of Bharti Bandhu')
        self.assertEqual(res['capability'], {'name': 'artist-bio', 'title': 'Artist bio'})
        second = self.llm.calls[1]['messages'][0]['content']
        self.assertIn('CAPABILITY IN USE: Artist bio', second)
        self.assertIn('no superlatives', second)
        self.s.store.save(st)
        again = self.s.store.load(st.id)
        self.assertEqual(again.capability, 'artist-bio')

    def test_sessions_list_rename_and_search(self):
        a = self.s.store.new({'email': 'a@spicmacay.com'})
        a.capability, a.auto_title = 'donor-report', 'Donor and CSR report'
        self.s.store.save(a)
        b = self.s.store.new({'email': 'b@spicmacay.com'})
        self.s.store.save(b)
        mine = self.s.gov.recent_conversations('a@spicmacay.com')
        self.assertEqual([(c['title'], c['capability']) for c in mine], [('Donor and CSR report', 'donor-report')])
        self.assertFalse(self.s.gov.rename_conversation(a.id, 'b@spicmacay.com', 'Stolen'))
        self.assertTrue(self.s.gov.rename_conversation(a.id, 'a@spicmacay.com', 'SBI report 2026-27'))
        self.assertEqual(self.s.gov.recent_conversations('a@spicmacay.com')[0]['title'], 'SBI report 2026-27')
        self.assertEqual(len(self.s.gov.recent_conversations('a@spicmacay.com', query='sbi')), 1)
        self.assertEqual(self.s.gov.recent_conversations('a@spicmacay.com', query='yamini'), [])
        self.assertEqual(self.s.store.load(a.id).title, 'SBI report 2026-27')


if __name__ == '__main__':
    unittest.main()
