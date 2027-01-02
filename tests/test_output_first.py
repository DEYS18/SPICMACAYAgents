"""What the coordinator asks for first is delivered first: a poster (or Request for Payment, or the guidelines) before the APR, then
the APR, the guidelines (programme still ahead) and the Request for Payment offered one at a time. An APR-first conversation is
unchanged. Also the cards on a new conversation."""
import os
import sys
import unittest
from datetime import date, timedelta

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import test_api  # noqa: E402
from test_skills import SkillTestCase  # noqa: E402

from app.agents import outputs_plan, prompts  # noqa: E402

BLOCK = 'WHAT TO DELIVER FIRST (the coordinator asked for'          # the plan's own block; the static notes only mention the name


class OutputFirstTests(SkillTestCase):
    def setUp(self):
        super().setUp()
        self.s.gov.set_setting('poster.require_main_artist_photo', False, 'test')
        self.future = (date.today() + timedelta(days=60)).strftime('%d-%m-%Y')

    def prompt(self):
        return prompts.system_prompt(self.s, self.st, self.s.registry)

    def plan(self):
        return outputs_plan.plan(self.s, self.st.draft)

    def fill_poster_details(self, when=None):
        self.run_tool('update_program', program_type='single', module='lec dem')
        self.run_tool('find_artist', name='Pt Ronu Mazumdar', role='main')
        self.run_tool('add_events', events=[{'date': when or self.future, 'institution': 'APS Ahmednagar', 'start_time': '8am-10am'}])

    def test_tracking_is_for_the_coordinators_own_words_only(self):
        d = self.st.draft
        d.set_recipe({'poster': True}, track=True)               # asked in conversation, apr not mentioned: the APR was only the default
        self.assertEqual((d.d['asked'], d.d['recipe']['apr'], d.d['recipe']['poster']), (['poster'], False, True))
        d.set_recipe({'payment_request': True})                  # ticked in the Details drawer: not part of the order
        self.assertEqual(d.d['asked'], ['poster'])
        d.skip_output('poster')
        self.assertEqual((d.d['asked'], d.d['skipped'], d.d['recipe']['poster']), ([], ['poster'], False))

    def test_the_default_conversation_is_unchanged(self):
        self.assertIsNone(self.plan())
        self.assertNotIn(BLOCK, self.prompt())
        self.assertIn('STILL NEEDED ONLY ONCE THEY BRING UP A PROGRAM', self.prompt())      # a bio or a bill is no reason to ask about an APR
        self.assertIn('OUTPUTS WANTED: not said yet', self.prompt())
        self.run_tool('set_outputs', apr=True)
        self.assertIn('STILL NEEDED BEFORE FILING', self.prompt())
        self.run_tool('set_outputs', apr=True)                    # asking for the APR first is the same as the default
        self.assertIsNone(self.plan())
        self.fill_poster_details()
        self.run_tool('add_coordinator', email='sabyasachi@spicmacay.com', role='filer')
        self.assertTrue(self.run_tool('review_program')['ready'])

    def test_a_poster_request_collects_details_then_delivers_the_poster_first(self):
        self.run_tool('set_outputs', poster=True, apr=False)
        pl = self.plan()
        self.assertEqual((pl['stage'], pl['output']), ('deliver', 'poster'))
        text = self.prompt()
        self.assertIn(BLOCK, text)
        self.assertIn('STILL NEEDED FOR THE POSTER', text)
        self.assertIn('Main artist', text)
        self.assertIn('do NOT call review_program or create_apr', text)
        self.assertEqual(prompts.suggestions(self.s, self.st), [])                      # nothing is pushed while collecting
        hold = self.run_tool('review_program')                                          # and the APR cannot be filed by mistake
        self.assertEqual((hold['ready'], hold.get('on_hold')), (False, True))
        self.fill_poster_details()
        self.assertEqual([n['message'] for n in self.plan()['needs'] if n['severity'] == 'required'], [])   # no coordinator email needed for a poster
        self.assertIn('nothing: go ahead and make it now', self.prompt())
        self.assertTrue(self.run_tool('generate_poster', event_index=0, proceed_without_photo=True)['ok'])

    def test_after_the_poster_the_apr_is_offered_then_guidelines_then_the_request_for_payment(self):
        self.run_tool('set_outputs', poster=True, apr=False)
        self.fill_poster_details()
        self.run_tool('generate_poster', event_index=0, proceed_without_photo=True)
        pl = self.plan()
        self.assertEqual((pl['stage'], pl['output']), ('offer', 'apr'))
        self.assertIn('Should I also file the Artist Payment Request (APR)', self.prompt())
        chips = prompts.suggestions(self.s, self.st)
        self.assertEqual([c['label'] for c in chips], ['Yes, file the APR too', 'Not now'])
        self.assertTrue(self.run_tool('review_program').get('on_hold'))                 # still not filed until they say yes
        self.run_tool('set_outputs', apr=True)                                          # they said yes
        self.assertEqual((self.plan()['stage'], self.plan()['output']), ('deliver', 'apr'))
        self.assertIn('STILL NEEDED BEFORE FILING', self.prompt())
        self.run_tool('add_coordinator', email='sabyasachi@spicmacay.com', role='filer')
        c = self.file()
        self.assertTrue(c['ok'], c)
        nxt = self.plan()                                                               # the programme is ahead: the guidelines are next
        self.assertEqual((nxt['stage'], nxt['output']), ('offer', 'guidelines'))
        self.assertIn('shall I email the pre-event guidelines to APS Ahmednagar', self.prompt())
        self.assertEqual([c['label'] for c in prompts.suggestions(self.s, self.st)], ['Yes, email the guidelines', 'Not now'])
        self.run_tool('skip_output', output='guidelines')
        self.assertEqual(self.plan()['output'], 'payment_request')
        self.assertIn('Request for Payment', ' '.join(c['label'] for c in prompts.suggestions(self.s, self.st)))
        self.run_tool('skip_output', output='payment_request')
        self.assertEqual(self.plan()['stage'], 'finished')
        self.assertEqual(prompts.suggestions(self.s, self.st), [])
        self.assertIn('Offer nothing more', self.prompt())

    def test_declining_the_apr_moves_on_and_a_past_programme_gets_no_guidelines_offer(self):
        self.run_tool('set_outputs', poster=True, apr=False)
        self.fill_poster_details(when='14-02-2025')
        self.run_tool('generate_poster', event_index=0, proceed_without_photo=True)
        self.assertEqual(self.plan()['output'], 'apr')
        self.run_tool('skip_output', output='apr')
        self.assertEqual(self.plan()['output'], 'payment_request')                      # the programme is past: no guidelines
        self.assertTrue(self.run_tool('review_program').get('on_hold'))                 # they said no to the APR

    def test_a_request_for_payment_first_needs_the_amount_not_the_apr_details(self):
        self.run_tool('set_outputs', payment_request=True, apr=False)
        self.fill_poster_details()
        needs = [n['message'] for n in self.plan()['needs']]
        self.assertEqual(needs, ['Contribution amount for the programme (or NIL)'])
        self.assertIn('STILL NEEDED FOR THE REQUEST FOR PAYMENT', self.prompt())
        self.run_tool('update_event', event_index=0, contribution='25,000')
        self.assertEqual(self.plan()['needs'], [])
        self.assertTrue(self.run_tool('payment_request_pdf')['ok'])                     # the PDF in their hands counts as delivered
        self.assertEqual((self.plan()['stage'], self.plan()['output']), ('offer', 'apr'))

    def test_guidelines_first_then_the_apr(self):
        self.run_tool('set_outputs', guidelines=True, apr=False)
        self.fill_poster_details()
        self.assertEqual(self.plan()['stage'], 'deliver')
        self.assertIn('prepare_guidelines', self.prompt())
        self.st.draft.d['outputs']['emails'] = [{'category': 'guidelines', 'to': 'x@y.in', 'ok': True, 'dry_run': True}]
        self.assertEqual((self.plan()['stage'], self.plan()['output']), ('offer', 'apr'))

    def test_two_things_asked_together_are_delivered_in_the_order_asked(self):
        self.run_tool('set_outputs', poster=True, apr=False)
        self.run_tool('set_outputs', payment_request=True)
        self.assertEqual(self.st.draft.d['asked'], ['poster', 'payment_request'])
        self.assertEqual(self.plan()['output'], 'poster')

    def test_a_switched_off_skill_is_never_offered(self):
        self.s.gov.set_setting('skills.guidelines.enabled', False, 'test')
        self.s.gov.set_setting('skills.payment_requests.enabled', False, 'test')
        self.run_tool('set_outputs', poster=True, apr=False)
        self.fill_poster_details()
        self.run_tool('generate_poster', event_index=0, proceed_without_photo=True)
        self.run_tool('skip_output', output='apr')
        self.assertEqual(self.plan()['stage'], 'finished')


class CardTapTests(unittest.TestCase):
    setUp, tearDown, act = test_api.ApiTests.setUp, test_api.ApiTests.tearDown, test_api.ApiTests.act            # the same app and client, without re-running its tests

    def test_tapping_a_poster_card_asks_for_the_poster_first(self):
        self.s.gov.set_setting('poster.require_main_artist_photo', False, 'test')
        j = self.act('start_recipe', {'key': 'poster'}).get_json()
        d = j['draft']
        self.assertEqual((d['recipe']['apr'], d['recipe']['poster'], d['asked']), (False, True, ['poster']))
        sent = str(self.llm.calls[-1])                                                  # what the model was told
        self.assertIn(BLOCK, sent)
        self.assertIn('STILL NEEDED FOR THE POSTER', sent)

    def test_the_apr_card_keeps_the_usual_flow_and_the_drawer_does_not_change_the_order(self):
        j = self.act('start_recipe', {'key': 'apr'}).get_json()
        self.assertEqual((j['draft']['recipe']['apr'], j['draft']['asked']), (True, ['apr']))
        self.assertNotIn(BLOCK, str(self.llm.calls[-1]))
        d = self.act('set_recipe', {'poster': True}).get_json()['draft']                 # ticked in the Details drawer
        self.assertEqual((d['recipe']['poster'], d['asked']), (True, ['apr']))

    def test_the_welcome_page_has_a_place_for_the_cards(self):
        js = open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'app', 'static', 'js', 'assistant.js'), encoding='utf-8').read()
        self.assertIn("id: 'start-cards'", js)
        self.assertIn('startFromCard', js)


if __name__ == '__main__':
    unittest.main()
