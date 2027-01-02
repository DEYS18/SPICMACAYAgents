"""What each AI request starts with. OpenAI charges a tenth for a beginning it has just seen, so the beginning must not change."""
import json
import os
import sys
import unittest
from types import SimpleNamespace

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from helpers import FakeLLM, build_test_services  # noqa: E402

from app.agents import llm, prompts  # noqa: E402
from app.agents.orchestrator import window  # noqa: E402
from app.agents.state import ConversationState  # noqa: E402


def text(item):
    return item['content'][0]['text']


class RequestOrderTests(unittest.TestCase):
    def setUp(self):
        self.llm = FakeLLM()
        self.s, _, _ = build_test_services(self.llm)

    def test_the_draft_comes_last_and_the_beginning_stays_the_same(self):
        st = ConversationState()
        self.llm.push({'tool_calls': [('update_program', {'program_type': 'circuit', 'title': 'Winter circuit'})]}, {'content': 'Noted.'})
        self.s.orchestrator.run_turn(st, 'A winter circuit')
        st.language = 'hi'
        self.s.orchestrator.run_turn(st, 'And now?')
        a, b, c = self.llm.sent
        self.assertNotIn('instructions', a)
        for r in (a, b, c):
            self.assertEqual(r['input'][0], a['input'][0])
            self.assertEqual(json.dumps(r['tools']), json.dumps(a['tools']))
            self.assertEqual(r['input'][0]['content'][0]['prompt_cache_breakpoint'], {'mode': 'explicit'})
            self.assertEqual(r['input'][-1]['role'], 'developer')
            self.assertIn('CURRENT STATE', text(r['input'][-1]))
        # each request repeats the one before it, up to the current state
        self.assertEqual(b['input'][:len(a['input']) - 1], a['input'][:-1])
        self.assertNotIn('Winter circuit', text(a['input'][-1]))
        self.assertIn('Winter circuit', text(b['input'][-1]))
        self.assertIn('Reply in Hindi', text(c['input'][-1]))

    def test_nothing_that_changes_is_in_the_fixed_part(self):
        st = ConversationState()
        fixed, task, live = prompts.prompt_parts(self.s, st, self.s.registry)
        self.assertEqual(task, '')
        self.assertIn('- profile-poster:', fixed)
        self.assertIn('HOUSE RULES', fixed)
        for word in ('TODAY:', 'SIGNED-IN USER:', 'OUTPUTS WANTED:', 'STILL NEEDED', '\nDRAFT:'):
            self.assertNotIn(word, fixed)
            self.assertIn(word, live)
        st.capability, st.user = 'artist-bio', {'name': 'Asha'}
        again, task, _ = prompts.prompt_parts(self.s, st, self.s.registry)
        self.assertEqual(again, fixed)
        self.assertIn('CAPABILITY IN USE: Artist bio', task)
        self.s.gov.set_setting('assistant.original_playbook', False, 'test')
        short, _, live = prompts.prompt_parts(self.s, st, self.s.registry)
        self.assertIn('HOW TO TALK', short)
        self.assertNotIn('TODAY:', short)
        self.assertIn('SIGNED-IN USER: Asha', live)

    def test_capability_rules_are_sent_once(self):
        st = ConversationState()
        self.llm.push({'tool_calls': [('use_capability', {'name': 'artist-bio'})]}, {'content': 'Please share the bio-data.'})
        self.s.orchestrator.run_turn(st, 'Write a bio of Bharti Bandhu')
        second = self.llm.sent[1]['input']
        self.assertIn('no superlatives', text(second[1]))
        self.assertEqual(json.dumps(second, ensure_ascii=False).count('no superlatives'), 1)

    def test_chat_completions_keeps_the_same_order(self):
        f = FakeLLM([{'content': 'ok'}])
        llm.complete(f, model='gpt-4o', system='FIXED', task='RULES', live='STATE', messages=[{'role': 'user', 'content': 'hi'}])
        self.assertEqual([m['content'] for m in f.calls[0]['messages']], ['FIXED', 'RULES', 'hi', 'STATE'])

    def test_a_model_that_refuses_the_mark_still_answers(self):
        seen = []

        def create(**kw):
            seen.append(json.dumps(kw['input']))
            if 'prompt_cache_breakpoint' in seen[-1]:
                raise RuntimeError("Error code: 400 - Unknown parameter: 'input[0].content[0].prompt_cache_breakpoint'.")
            return SimpleNamespace(output=[], output_text='hi', usage=None)
        c = SimpleNamespace(responses=SimpleNamespace(create=create))
        for _ in range(2):
            r = llm.complete(c, model='gpt-6-test-mark', system='FIXED', messages=[{'role': 'user', 'content': 'hi'}])
            self.assertEqual(r.content, 'hi')
        self.assertEqual(len(seen), 3)                 # remembered: the second call is right at once
        self.assertIn('FIXED', seen[-1])

    def test_the_start_of_the_history_moves_in_steps(self):
        h = [{'role': 'user' if i % 2 == 0 else 'assistant', 'content': str(i)} for i in range(100)]
        first = [window(h[:n])[0]['content'] for n in range(41, 100)]
        self.assertEqual(sorted(set(first), key=int), ['0', '20', '40'])
        self.assertTrue(all(40 <= len(window(h[:n])) < 60 for n in range(40, 100)))


if __name__ == '__main__':
    unittest.main()
