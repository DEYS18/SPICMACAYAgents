"""What a message itself changes: a stated date and time, and the return to APR work (app/agents/turn.py)."""
import os
import sys
import unittest
from datetime import date

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from helpers import FakeLLM, build_test_services  # noqa: E402

from app.agents import prompts, turn  # noqa: E402
from app.agents.state import ConversationState  # noqa: E402

TODAY = date(2027, 1, 2)
SAID = {'date': '2027-01-12', 'start_time': '18:00'}


class SaidTests(unittest.TestCase):
    def test_reads_one_plain_date_and_time(self):
        for t in ('File an APR for Sunayana Hazarilal, Kathak, at IIT Delhi on 12 January 2027 at 6 pm.',
                  'APR for Uma Dogra, KV 2 Colaba, 12th Jan 2027, 6pm',
                  'Concert by Pt. Ronu Majumdar on January 12, 2027 at 6:00 p.m. at IIT Bombay',
                  'APR 12-01-2027 18:00 DPS 45 Gurgaon',
                  'APR banana hai, 12 January 2027, shaam 6 baje, IIT Delhi',
                  'File an APR for Uma Dogra at KV 2 on 12 January 2027 at 6 pm and prepare the emails',
                  '12 January 2027, 6 pm'):
            self.assertEqual(turn.read_said(t, TODAY), SAID, t)
        self.assertEqual(turn.read_said('Workshop at NID on 12 January 2027, 10 am to 12 pm', TODAY),
                         {'date': '2027-01-12', 'start_time': '10:00', 'end_time': '12:00'})
        self.assertEqual(turn.read_said('APR for a concert at IIT Delhi on 12 January 2027', TODAY), {'date': '2027-01-12'})

    def test_leaves_anything_unclear_to_the_assistant(self):
        for t in ('APR for concerts on 12, 13 and 14 January 2027 at three schools', 'Circuit from 4 to 6 December 2026 in Pune',
                  'Circuit: 12 January 2027 at KV 1, 13 January 2027 at KV 2', 'File the APR by 12 January 2027',
                  'APR for a concert at IIT Delhi at 6 pm', 'APR for a concert at 12 schools, contribution 25,000',
                  'Which programs are on 12 January 2027?', 'Show me the concerts on 12 January 2027',
                  'Upload the bills for the APR of 12 January 2027', 'Make a donor report for the concert on 12 January 2027', '[Tapped: file on 12 January 2027]', '', None):
            self.assertIsNone(turn.read_said(t, TODAY), t)

    def test_fills_only_the_blanks_of_the_only_event(self):
        st = ConversationState()
        st.said = dict(SAID)
        turn.fill_said(st)
        self.assertEqual(st.said, SAID)
        self.assertIn('date 2027-01-12, 18:00', turn.said_text(st))
        st.draft.add_event({})
        turn.fill_said(st)
        ev = st.draft.d['events'][0]
        self.assertEqual((ev['date'], ev['start_time'], st.said, turn.said_text(st)), ('2027-01-12', '18:00', None, ''))
        st.said = {'date': '2027-02-01', 'start_time': '10:00'}
        turn.fill_said(st)
        self.assertEqual((ev['date'], ev['start_time']), ('2027-01-12', '18:00'))
        two = ConversationState()
        two.draft.add_event({}), two.draft.add_event({})
        two.said = dict(SAID)
        turn.fill_said(two)
        self.assertEqual([e['date'] for e in two.draft.d['events']], [None, None])

    def test_is_forgotten_after_a_few_messages_and_survives_saving(self):
        s, _ = self._services()
        st = ConversationState()
        turn.on_message(s, st, 'File an APR for a concert on 12 January 2027 at 6 pm', TODAY)
        self.assertEqual(ConversationState(data=st.to_dict()).said, SAID)
        for _i in range(3):
            turn.on_message(s, st, 'hello', TODAY)
        self.assertIsNotNone(st.said)
        turn.on_message(s, st, 'hello', TODAY)
        self.assertIsNone(st.said)

    @staticmethod
    def _services():
        llm = FakeLLM()
        return build_test_services(llm)[0], llm


class BackToAprTests(unittest.TestCase):
    def setUp(self):
        self.llm = FakeLLM()
        self.s = build_test_services(self.llm)[0]

    def test_a_plain_request(self):
        for t in ('Now file an APR for Sunayana Hazarilal at IIT Delhi on 12 January 2027 at 6 pm', 'new APR', 'ab ek APR banana hai',
                  'APR \u092c\u0928\u093e\u0928\u093e \u0939\u0948', 'APR for Uma Dogra at DPS Gurgaon'):
            self.assertTrue(turn.asks_for_apr(t), t)
        for t in ('Which APRs are pending?', 'Show the APR for IIT Delhi', 'Make a reel before we file the APR',
                  "Don't file the APR yet, make the poster first", 'Make the donor report for SBI Payments', '', None):
            self.assertFalse(turn.asks_for_apr(t), t)

    def test_the_message_or_a_program_tool_ends_the_report(self):
        st = self.s.store.new()
        st.capability = 'donor-report'
        turn.on_message(self.s, st, 'Add the Pune programmes too', TODAY)
        self.assertEqual(st.capability, 'donor-report')
        turn.leave_finished_capability(self.s, st, 'find_artist')
        self.assertEqual(st.capability, 'donor-report')
        turn.leave_finished_capability(self.s, st, 'add_events')
        self.assertEqual(st.capability, 'apr')
        st.capability = 'event-poster'
        turn.leave_finished_capability(self.s, st, 'add_events')
        self.assertEqual(st.capability, 'event-poster')
        turn.on_message(self.s, st, 'Now file an APR for IIT Delhi', TODAY)
        self.assertEqual(st.capability, 'apr')

    def test_in_a_whole_turn(self):
        from app.agents.orchestrator import Orchestrator
        st = self.s.store.new()
        st.capability = 'donor-report'
        self.llm.push({'tool_calls': [('add_events', {'events': [{'venue': 'Seminar Hall'}]})]})
        self.llm.push({'content': 'Noted.'})
        Orchestrator(self.s, self.s.registry).run_turn(st, 'Now file an APR for a Kathak concert on 12 January 2027 at 6 pm')
        ev = st.draft.d['events'][0]
        self.assertEqual((ev['date'], ev['start_time'], st.capability), ('2027-01-12', '18:00', 'apr'))
        self.assertNotIn('SAID BY THE COORDINATOR', prompts.system_prompt(self.s, st, self.s.registry))


if __name__ == '__main__':
    unittest.main()
