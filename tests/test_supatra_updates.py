"""The enhancements first made in the new portal's version of the assistant and brought back here (December 2026), checked against
this portal's own tables: names and short forms, city and state, screenings without an artist, who gets the APR email and what is
said about it, who signs, whose bank account, provisional artists, and the link back to the portal."""
import io
import os
import smtplib
import sys
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from helpers import build_test_services  # noqa: E402
from test_skills import SkillTestCase  # noqa: E402

from app.core.invites import build_ics  # noqa: E402
from app.core.mailer import Mailer  # noqa: E402
from app.routes.assistant_api import _action_reply  # noqa: E402
from app.search import places  # noqa: E402
from app.skills.batch import BatchPlanner  # noqa: E402
from app.skills.output_skills import _apr_email, apply_poster_extraction, apr_context  # noqa: E402


def pdf_text(data):
    from pypdf import PdfReader
    return ' '.join(' '.join(p.extract_text() for p in PdfReader(io.BytesIO(data)).pages).split())


class Updates(SkillTestCase):
    def screening(self, **event):
        self.run_tool('update_program', program_type='single', module='Cinema Classic')
        self.run_tool('add_events', events=[dict({'date': '14-02-2027', 'institution': 'APS Ahmednagar', 'start_time': '10am-12pm',
                                                  'film': 'Pather Panchali', 'contribution': '5000'}, **event)])
        self.run_tool('add_coordinator', email='sabyasachi@spicmacay.com', role='filer')

    def concert(self):
        self.run_tool('update_program', program_type='single', module='Full Concert')
        self.run_tool('find_artist', name='Ronu Majumdar', role='main')
        self.run_tool('add_events', events=[{'date': '14-02-2027', 'institution': 'APS Ahmednagar', 'start_time': '6pm', 'contribution': '5000'}])
        self.run_tool('add_coordinator', email='sabyasachi@spicmacay.com', role='filer')

    def mails(self, category='apr_confirmation'):
        return [a['details'] for a in self.s.gov.list_audit(100) if a['action'].startswith('email.') and a['target'] == category]

    # ── searching ────────────────────────────────────────────────────────────
    def test_titles_endings_and_glued_endings_are_ignored(self):
        for said in ('Ronu Majumdar ji', 'Panditji Ronu Majumdar', 'Ronuji Majumdar', 'Sangeet Samrat Ronu Majumdar', 'Ronu bhai Majumdar'):
            best = self.s.index.search_artists(said)['best']
            self.assertEqual((best or {}).get('tid'), 1, said)

    def test_the_start_of_a_name_offers_choices(self):
        for said, name in (('Kal', 'Kalpesh Sachala'), ('Faiy', 'Padma Shri Ustad Faiyaz Wasifuddin Dagar'), ('Deshp', 'Vidushi Ashwini Bhide Deshpande')):
            r = self.run_tool('find_artist', name=said, role='main')
            self.assertEqual((r['matches'][0]['name'], self.st.draft.d['main_artist']), (name, None))
            self.assertIn(name, [i['label'] for i in self.ctx.ui.candidates[-1]['items']])

    def add_inst(self, sid, name, city, state='Delhi'):
        self.db.execute_query('INSERT INTO institution_list (sid, institution_name, city, state, status) VALUES (%s,%s,%s,%s,1)', (sid, name, city, state), commit=True)
        self.s.index.invalidate()

    def test_short_forms_and_full_names_are_one_institution(self):
        self.add_inst(50, 'National School of Drama', 'New Delhi')
        self.add_inst(51, 'SRCC, Delhi', 'Delhi')
        self.assertEqual(self.s.index.search_institutions('NSD')['matches'][0]['sid'], 50)
        self.assertEqual(self.s.index.search_institutions('Shri Ram College of Commerce')['matches'][0]['sid'], 51)
        before = self.db.count('institution_list')
        for name, sid in (('NSD', 50), ('Shri Ram College of Commerce', 51)):
            r = self.run_tool('add_institution', name=name, city='Delhi', state='Delhi')
            self.assertEqual((r['ok'], r['possible_duplicate']['sid']), (False, sid))
        self.assertEqual(self.db.count('institution_list'), before)

    def test_a_short_form_needs_the_other_words_to_fit(self):
        self.add_inst(52, 'Indian Institute of Technology Delhi', 'New Delhi')
        self.assertEqual(self.s.index.search_institutions('IIT Bombay')['best']['sid'], 1)
        self.assertEqual(self.s.index.search_institutions('IIT Delhi')['best']['sid'], 52)
        self.add_inst(53, 'IIT BHILAI', 'BHILAI', 'Chhattisgarh')
        r = self.s.index.search_institutions('IIT Goa')               # not in the directory: never another IIT instead
        self.assertIsNone(r['best'])
        self.assertLess(next((m['score'] for m in r['matches'] if m['sid'] == 53), 0), 0.86)
        self.assertTrue(self.run_tool('add_institution', name='IIT Goa', city='Ponda', state='Goa')['ok'])

    # ── city and state ───────────────────────────────────────────────────────
    def test_the_state_comes_from_the_city_or_is_asked(self):
        self.assertEqual(places.fill_state('Bombay', '')[0], 'Maharashtra')
        self.assertEqual(places.fill_state('Aurangabad', ''), ('', None))
        self.assertEqual(self.run_tool('lookup_city_state', city='Nashik')['state'], 'Maharashtra')
        self.assertTrue(self.run_tool('lookup_city_state', city='Aurangabad')['ambiguous'])
        with mock.patch.object(self.s.enricher, 'fetch', return_value=[{'display_name': 'Sawantwadi, India', 'address': {'town': 'Sawantwadi', 'state': 'Maharashtra'}}]):
            self.assertEqual(self.run_tool('lookup_city_state', city='Sawantwadi')['state'], 'Maharashtra')

    def test_a_new_artist_needs_a_city_and_is_stored_with_its_state(self):
        self.ctx.via = 'llm'
        n = self.db.count('artists_list')
        r = self.run_tool('add_artist', name='Rameshwar Testkulkarni', art_form='Tabla', role='accompanying')
        self.assertEqual((r['ok'], r['missing'], self.db.count('artists_list')), (False, ['city', 'state'], n))
        r = self.run_tool('add_artist', name='Rameshwar Testkulkarni', art_form='Tabla', role='accompanying', city='Nashik')
        self.assertTrue(r['ok'], r)
        row = self.db.fetch_one('SELECT city, enter_state, added_by FROM artists_list WHERE tid = %s', (r['artist_id'],))
        self.assertEqual((row['city'], row['enter_state'], row['added_by']), ('Nashik', 'Maharashtra', 'AI-PROV'))

    # ── screenings ───────────────────────────────────────────────────────────
    def test_a_screening_is_filed_with_its_film_and_no_artist(self):
        self.screening()
        out = self.file()
        self.assertTrue(out['ok'], out)
        ev = self.db.fetch_one('SELECT * FROM event_list WHERE id = %s', (out['event_ids'][0],))
        self.assertEqual((ev['title'], ev['artist'], ev['event_category']), ('Cinema Classic: Pather Panchali', '', '1'))
        self.assertEqual(self.db.count('apr_payment_request'), 1)
        text = pdf_text(self.s.files.read('apr', self.st.draft.d['outputs']['apr']['pdf_file']))
        self.assertIn('Cinema Classic: Pather Panchali', text)

    def test_a_filed_screening_still_works_on_the_other_screens(self):
        self.screening()
        eid = self.file()['event_ids'][0]
        es = self.s.event_service
        self.assertTrue(es.get_event_for_payment(eid) and es.get_event_for_resend(eid) and es.get_event_for_guidelines(eid))
        self.assertIn(eid, [r['id'] for r in es.search_events({})])
        for args in ({}, {'event_ids': [eid], 'amounts': [{'event_id': eid, 'amount': 5000}]}):
            r = self.run_tool('payment_request_pdf', **args)
            self.assertTrue(r['ok'], r)
            text = pdf_text(self.s.files.read('rfp', r['documents'][0]['pdf_url'].rsplit('/', 1)[-1]))
            self.assertIn('Cinema Classic: Pather Panchali', text)
            self.assertNotIn(' of Rs', text)

    def test_a_screening_asks_for_the_film_and_nothing_else_loses_its_artist(self):
        self.screening(film=None)
        r = self.run_tool('review_program')
        self.assertEqual((r['ready'], r['missing']), (False, ['Film being screened at event 1']))
        self.run_tool('update_event', event_index=0, film='Jalsaghar')
        self.assertTrue(self.run_tool('review_program')['ready'])
        self.run_tool('update_event', event_index=0, module='Full Concert')
        self.assertIn('Main artist', self.run_tool('review_program')['missing'])

    def test_review_says_when_the_portal_already_has_it(self):
        for build in (self.screening, self.concert):
            self.run_tool('reset_draft')
            build()
            self.assertFalse(any('already filed' in w for w in self.run_tool('review_program')['warnings']))
            self.file()
            self.run_tool('reset_draft')
            build()
            self.assertTrue(any('already filed' in w for w in self.run_tool('review_program')['warnings']))

    # ── accompanying artists ─────────────────────────────────────────────────
    def test_an_unmatched_accompanist_is_never_dropped_silently(self):
        self.concert()
        apply = {'program_type': 'single', 'main_artist': {'name': 'Ronu Majumdar', 'art_form': 'Flute'},
                 'accompanying': [{'name': 'Somnath Testwala', 'art_form': 'Tabla'}], 'events': []}
        apply_poster_extraction(self.ctx, apply)
        r = self.run_tool('review_program')
        self.assertFalse(r['ready'])
        self.assertTrue(any('Somnath Testwala is not matched' in m for m in r['missing']), r)
        self.run_tool('select_artist', artist_id=2, role='accompanying', said='Somnath Testwala')
        self.assertEqual([(a['artist_id'], a['name']) for a in self.st.draft.d['accompanying']], [(2, 'Ajeet Pathak')])
        out = self.file()
        self.assertEqual(self.db.fetch_one('SELECT accompanying_artist FROM event_list WHERE id = %s', (out['event_ids'][0],))['accompanying_artist'], '2')

    def test_choosing_an_artist_settles_the_same_name_with_and_without_a_title(self):
        d = self.st.draft
        d.set_artist({'name': 'Pt. Ajeet Pathak'}, 'accompanying')
        d.add_event({'date': '14-02-2027'})
        d.set_artist({'name': 'Ajeet Pathak'}, 'main', 0)
        self.run_tool('select_artist', artist_id=2, role='accompanying')
        self.assertEqual([a['artist_id'] for a in d.d['accompanying']], [2])
        self.assertEqual({(a['artist_id'], a['role']) for a in d.d['events'][0]['artists']}, {(2, 'main'), (2, 'accompanying')})

    def test_a_double_bill_gives_each_session_its_own_artist(self):
        apply_poster_extraction(self.ctx, {'program_type': 'single', 'main_artist': {'name': 'Ronu Majumdar; Uma Dogra'}, 'accompanying': [], 'events': [
            {'date': '2027-02-14', 'institution': 'APS Ahmednagar', 'module': 'Concert', 'artist': 'Ronu Majumdar', 'accompanying': [{'name': 'Ajeet Pathak'}]},
            {'date': '2027-02-14', 'institution': 'APS Ahmednagar', 'module': 'Concert', 'artist': 'Uma Dogra'}]})
        self.assertEqual([[a['name'] for a in e['artists']] for e in self.st.draft.d['events']], [['Ronu Majumdar', 'Ajeet Pathak'], ['Uma Dogra']])

    # ── sessions after midnight ──────────────────────────────────────────────
    NIGHT = {'program_type': 'virasat', 'title': 'Overnight', 'host_institution': {'name': 'APS Ahmednagar'}, 'events': [
        {'date': '2027-02-14', 'start_time': '7:00 pm', 'end_time': '9:00 pm', 'institution': 'APS Ahmednagar', 'module': 'Concert', 'artist': 'Ronu Majumdar'},
        {'date': '2027-02-14', 'start_time': '12:00', 'end_time': '1:55 am', 'institution': 'APS Ahmednagar', 'module': 'Concert', 'artist': 'Uma Dogra'},
        {'date': '2027-02-14', 'start_time': '2:00 am', 'end_time': '3:55 am', 'institution': 'APS Ahmednagar', 'module': 'Concert', 'artist': 'Ajeet Pathak'}]}
    WANT = [('2027-02-14', '19:00', '21:00'), ('2027-02-15', '00:00', '01:55'), ('2027-02-15', '02:00', '03:55')]

    def test_an_overnight_poster_keeps_am_and_moves_the_date(self):
        when = lambda evs: [(e['date'], e['start_time'], e['end_time']) for e in evs]              # noqa: E731
        out = apply_poster_extraction(self.ctx, self.NIGHT)
        self.assertEqual(when(self.st.draft.d['events']), self.WANT)
        self.assertIn('check the date', out['summary']['events'][1]['notes'][0])
        self.run_tool('update_event', event_index=2, start_time='02:00', end_time='04:30')         # the time on record, sent back
        self.assertEqual(when(self.st.draft.d['events'])[2], ('2027-02-15', '02:00', '04:30'))

    def test_an_overnight_poster_in_a_batch(self):
        planner = BatchPlanner(self.s)
        plan = planner.build([{'pid': 'p1', 'data': self.NIGHT}], [])
        prog = plan['programs'][0]
        self.assertEqual([(e['date'], e['start_time'], e['end_time']) for e in planner.to_draft(prog, []).d['events']], self.WANT)
        self.assertEqual(sum('check the date' in w for w in prog['warnings']), 2)

    def test_who_accompanies_whom_is_not_guessed(self):
        acc = [{'name': f'Player Number{c}', 'art_form': 'Tabla'} for c in 'ABCDEFGH']
        prog = lambda data: BatchPlanner(self.s).build([{'pid': 'p1', 'data': data}], [])['programs']    # noqa: E731
        both = dict(self.NIGHT, main_artist={'name': 'Ronu Majumdar'}, accompanying=acc)
        self.assertEqual(sum('who accompanies whom' in w for p in prog(both) for w in p['warnings']), 1)
        one = dict(both, events=both['events'][:1])
        self.assertFalse(any('who accompanies whom' in w for p in prog(one) for w in p['warnings']))
        apply_poster_extraction(self.ctx, dict(one, program_type='single'))
        self.assertEqual(len(self.st.draft.d['accompanying']), 8)                                  # none dropped after the sixth

    def test_the_invite_ends_the_next_day(self):
        ics, _ = build_ics([{'date': '2027-02-14', 'start_time': '22:00', 'end_time': '02:00', 'summary': 'x'}], 'APR-1')
        self.assertIn(b'DTSTART:20270214T163000Z\r\nDTEND:20270214T203000Z', ics)
        ics, _ = build_ics([{'date': '2027-02-14', 'start_time': '22:00', 'end_time': '21:00', 'summary': 'x'}], 'APR-1')
        self.assertIn(b'DTEND:20270214T183000Z', ics)                                              # a slip, not a 23-hour concert

    # ── the APR email ────────────────────────────────────────────────────────
    def test_the_recipients_are_shown_and_used(self):
        self.concert()
        r = self.run_tool('review_program')
        self.assertEqual(r['mail'], {'to': ['sabyasachi@spicmacay.com'], 'cc': ['smhighereducation@spicmacay.com']})
        self.assertEqual(self.ctx.ui.cards[-1]['mail'], r['mail'])
        self.assertFalse(self.run_tool('set_apr_mail', to=['not an email'])['ok'])
        self.assertTrue(self.run_tool('set_apr_mail', to=['new@example.org'], cc=['boss@example.org', 'NEW@example.org'])['ok'])
        self.assertIn('changed after the review', self.run_tool('create_apr', confirmation_id=r['confirmation_id'])['error'])
        out = self.file()
        want = (['new@example.org'], ['boss@example.org', 'smhighereducation@spicmacay.com'])
        self.assertEqual((out['emailed_to'], out['copied_to']), want)
        self.assertEqual((self.mails()[0]['to'], self.mails()[0]['cc']), want)

    def test_an_empty_list_goes_back_to_the_coordinators(self):
        self.concert()
        self.run_tool('set_apr_mail', to=['new@example.org'])
        self.assertEqual(self.run_tool('set_apr_mail', to=[])['mail']['to'], ['sabyasachi@spicmacay.com'])

    def test_a_failed_email_is_said_to_have_failed(self):
        self.concert()
        with mock.patch.object(self.s.mailer, 'send', return_value={'ok': False, 'error': 'mailbox server down'}):
            out = self.file()
        reply = _action_reply(out)
        self.assertIn('did not go out', reply)
        self.assertIn('mailbox server down', reply)
        self.assertNotIn('has been emailed', reply)
        self.assertIn('It has been emailed to a@b.org (copy to c@d.org).', _action_reply(
            {'apr_number': '1', 'pdf_url': 'x', 'email': 'sent', 'emailed_to': ['a@b.org'], 'copied_to': ['c@d.org']}))

    def test_a_broken_template_or_pdf_does_not_undo_the_filing_or_the_mail(self):
        self.concert()
        with mock.patch.object(self.s.pdf, 'render_apr', side_effect=RuntimeError('font missing')), \
                mock.patch.object(self.s.renderer, 'render_email', side_effect=RuntimeError('bad template')):
            out = self.file()
        self.assertTrue(out['ok'], out)
        self.assertIn('font missing', out['problems'][0])
        self.assertEqual((self.db.count('event_list'), len(self.mails())), (1, 1))
        self.assertIn('already been filed', self.run_tool('create_apr', confirmation_id=self.st.new_confirmation('create_apr', rev=self.st.draft.d['rev']))['error'])
        self.assertIn('PDF could not be made', _action_reply(out))

    def test_the_built_in_email_escapes_what_people_typed(self):
        self.concert()
        self.st.draft.d['title'] = '<script>x</script>'
        with mock.patch.object(self.s.renderer, 'render_email', side_effect=RuntimeError('bad')):
            html = _apr_email(self.ctx, apr_context(self.ctx, {'number': '9', 'request_id': 'r'}))['html']
        self.assertNotIn('<script>', html)

    # ── signatures, bank accounts, provisional artists ───────────────────────
    def test_the_request_for_payment_is_signed_by_the_coordinator(self):
        self.concert()
        self.run_tool('add_coordinator', email='banashree.roy@spicmacay.com', role='filer', chapter='Guwahati')
        def text():
            url = self.run_tool('payment_request_pdf')['documents'][0]['pdf_url']
            return pdf_text(self.s.files.read('rfp', url.rsplit('/', 1)[-1]))
        t = text()
        self.assertIn('(Banashree Roy)', t)
        self.assertIn('Coordinator, Guwahati', t)
        self.assertNotIn('Sabyasachi Dey', t)
        self.st.draft.d['coordinators'] = []
        self.assertIn('(Sabyasachi Dey)', text())              # nobody known: the fallback from the settings

    def test_each_artist_has_their_own_account(self):
        self.concert()
        self.run_tool('select_artist', artist_id=2, role='accompanying')
        self.run_tool('select_artist', artist_id=9, role='accompanying')
        acc = dict(entity='artist', account_number='123456789012', ifsc_code='SBIN0000300')
        self.assertIn('Which artist', self.run_tool('save_bank_details', **acc)['error'])
        self.assertTrue(self.run_tool('save_bank_details', artist_name='Ajeet Pathak ji', **acc)['ok'])
        got = {r['tid']: r['account_number'] for r in self.db.fetch_all('SELECT tid, account_number FROM artists_list WHERE tid IN (1, 2, 9)')}
        self.assertEqual(got, {1: '', 2: '123456789012', 9: ''})
        self.assertFalse(self.run_tool('save_bank_details', artist_name='Somebody Else', **acc)['ok'])
        self.run_tool('request_cheque_upload', role='accompanying', artist_name='Uma Dogra')
        self.assertEqual(self.st.awaiting['id'], 9)

    def test_a_provisional_artist_is_marked_in_the_apr_and_the_email(self):
        self.concert()
        self.run_tool('add_artist', name='Meera Testiyer', art_form='Tabla', role='accompanying', city='Pune')
        ctx = apr_context(self.ctx, {'number': '9', 'request_id': 'r'})
        self.assertEqual([a['details'] for a in ctx['artists']], ['', 'Provisional, not confirmed'])
        html = _apr_email(self.ctx, dict(ctx, coordinator={}, has_poster=False, has_calendar=False, calendar_events=0))['html']
        self.assertEqual(html.count('not yet confirmed by the Artist Care Group'), 1)


class MailServerTests(unittest.TestCase):
    def setUp(self):
        gov = mock.Mock()
        gov.get_setting.return_value = False
        self.mailer = Mailer({'host': 'mail.test', 'port': 587, 'user': 'u', 'password': 'p'}, gov, 'unused')

    def send(self, smtp):
        with mock.patch('app.core.mailer.smtplib.SMTP', smtp), mock.patch('app.core.mailer.time.sleep'):
            return self.mailer.send(to=['a@example.org'], subject='s', html='<p>x</p>')

    def test_reaching_the_server_is_tried_again(self):
        good = mock.MagicMock()
        good.__enter__.return_value = good
        smtp = mock.Mock(side_effect=[ConnectionRefusedError('no'), good])
        self.assertTrue(self.send(smtp)['ok'])
        self.assertEqual((smtp.call_count, good.send_message.call_count), (2, 1))

    def test_sending_and_a_wrong_password_are_never_repeated(self):
        for where, err in (('send_message', smtplib.SMTPServerDisconnected('gone')), ('login', smtplib.SMTPAuthenticationError(535, b'bad'))):
            server = mock.MagicMock()
            server.__enter__.return_value = server
            getattr(server, where).side_effect = err
            smtp = mock.Mock(return_value=server)
            self.assertFalse(self.send(smtp)['ok'])
            self.assertEqual(smtp.call_count, 1, where)


class UpgradeAndScreenTests(unittest.TestCase):
    def test_only_unedited_templates_move_to_the_new_wording(self):
        from app.core.default_templates import DEFAULT_TEMPLATES
        from app.core.template_history import V24
        s, _, _ = build_test_services()
        for key, body in (('email.apr_confirmation', V24['email.apr_confirmation']), ('email.login_code', 'Our own words {{ code }}')):
            s.gov.save_template(key, body, kind='email', title='t', subject='s', meta={}, actor='test', note='', activate=True)
        s.gov.seed_templates(DEFAULT_TEMPLATES)
        self.assertEqual(s.gov.get_template('email.apr_confirmation')['body'], DEFAULT_TEMPLATES['email.apr_confirmation']['body'])
        self.assertEqual(s.gov.get_template('email.login_code')['body'], 'Our own words {{ code }}')

    def test_the_page_has_the_name_and_a_safe_link_back(self):
        from app.assistant_setup import _portal_url, create_assistant_app
        s, _, _ = build_test_services()
        app = create_assistant_app(s)
        page = lambda: app.test_client().get('/assistant').get_data(as_text=True)                  # noqa: E731
        html = page()
        self.assertIn('<h1>Supatra - Assistant</h1>', html)
        self.assertEqual(html.count('href="https://spicmacay.in"'), 2)
        for bad in ('', 'javascript:alert(1)'):
            s.gov.set_setting('org.portal_url', bad, 'test')
            self.assertEqual(_portal_url(s), '')
            self.assertNotIn('portal-link', page())


del SkillTestCase
if __name__ == '__main__':
    unittest.main()
