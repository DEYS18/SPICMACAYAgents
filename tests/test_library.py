"""The Library page: what was uploaded or made can be found again, and only by the people who may see it (app/services/media_library.py)."""
import base64
import io
import json
import os
import re
import shutil
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from helpers import FakeLLM, build_test_services  # noqa: E402
from PIL import Image  # noqa: E402
from test_profile_poster import LONG_ARTIST, LONG_FORM, photo  # noqa: E402

from app.assistant_setup import create_assistant_app  # noqa: E402
from app.services import media_library, pdf_service, poster_service  # noqa: E402

BILL = {'is_bill': True, 'vendor': 'Meru Cabs', 'bill_number': 'M-88', 'date': '12/01/2027', 'total': '1250', 'currency': 'INR', 'for_what': 'Taxi', 'unclear': []}


class LibraryTests(unittest.TestCase):
    def setUp(self):
        os.environ.pop('AUTH_MODE', None)
        self.static = tempfile.mkdtemp(prefix='smstatic-')          # never the project's own static folder
        self.addCleanup(shutil.rmtree, self.static, ignore_errors=True)
        for target, name, value in ((media_library, 'STATIC', self.static), (poster_service, '_ARTIST_PHOTO_DIR', os.path.join(self.static, 'artist_photos')),
                                    (pdf_service, 'EVENT_PHOTOS_DIR', os.path.join(self.static, 'event_photos'))):
            p = mock.patch.object(target, name, value)
            p.start()
            self.addCleanup(p.stop)
        self.llm = FakeLLM()
        self.s, self.db, _ = build_test_services(self.llm)
        self.db.dialect = 'sqlite'
        self.app = create_assistant_app(self.s)
        self.c = self.person()

    def person(self, **user):
        """A browser; with user details, a signed-in one."""
        c = self.app.test_client()
        if user:
            with c.session_transaction() as sess:
                sess['user'] = user
        c.post('/api/assistant/start', json={})
        return c

    def up(self, c, kind, raw, name, mime='image/jpeg', **more):
        r = c.post('/api/assistant/upload', json=dict({'kind': kind, 'data': 'data:x;base64,' + base64.b64encode(raw).decode(), 'mime': mime, 'filename': name}, **more))
        self.assertEqual(r.status_code, 200)
        return r.get_json()

    def page(self, c, tab='artists', q=''):
        r = c.get(f'/assistant/library?tab={tab}&q={q}')
        self.assertEqual(r.status_code, 200)
        return r.get_data(as_text=True)

    def ids(self, kind):
        return [i['id'] for i in self.s.gov.library_items([kind])]

    def status(self, c, item_id):
        return c.get(f'/assistant/library/file/{item_id}').status_code

    def test_artist_material_is_grouped_once_the_poster_is_made(self):
        self.llm.push({'content': 'Please add a photo.'})
        self.up(self.c, 'bio_material', b'Dr. Manju Elangbam, Manipuri dancer, trained at the Academy in Imphal.', 'about manju.txt', 'text/plain')
        self.up(self.c, 'profile_photo', photo(), 'm.jpg')
        before = self.page(self.c)
        self.assertIn('Artist not named yet', before)
        self.assertIn('about manju.txt', before)
        self.llm.push({'tool_calls': [('make_profile_poster', {'artist_name': 'Dr. Manju Elangbam', 'art_form': 'Manipuri', 'artist_text': LONG_ARTIST,
                                                                'art_form_text': LONG_FORM})]},
                      {'content': json.dumps({'wrong': []})}, {'content': json.dumps({'head': None})}, {'content': 'Here it is.'})
        self.c.post('/api/assistant/chat', json={'message': 'make it'})
        after = self.page(self.c)
        self.assertNotIn('Artist not named yet', after)
        self.assertEqual(after.count('<h2>Dr. Manju Elangbam</h2>'), 1)
        self.assertEqual(re.findall(r'class="tile-title">([^<]+)<', after), ['Profile poster', 'Photo', 'Bio-data'])
        poster = self.ids('profile_poster')[0]
        self.assertEqual(Image.open(io.BytesIO(self.c.get(f'/assistant/library/file/{poster}').data)).size, (2304, 3456))
        pdf = self.c.get(f'/assistant/library/file/{poster}?pdf=1')
        self.assertEqual((pdf.mimetype, pdf.data[:4]), ('application/pdf', b'%PDF'))
        self.assertIn('Dr. Manju Elangbam', self.page(self.c, q='elangbam'))
        self.assertIn('Nothing matches', self.page(self.c, q='somebody'))

    def test_who_may_see_what(self):
        self.llm.push({'content': 'ok'}, {'content': json.dumps(BILL)}, {'content': 'ok'})
        self.up(self.c, 'bio_material', b'Bio-data of an artist, with the phone number 98200 00000 in it.', 'bio.txt', 'text/plain')
        self.up(self.c, 'bill', b'\xff\xd8bill', 'taxi.jpg')
        self.up(self.c, 'profile_photo', photo(), 'p.jpg')
        bio, bill, pic = (self.ids(k)[0] for k in ('bio', 'bill', 'profile_photo'))
        stranger, asha, admin = self.person(), self.person(email='asha@x.org', name='Asha', role='coordinator'), self.person(email='', name='Admin', role='admin')
        self.assertEqual([[self.status(c, i) for i in (bio, bill, pic)] for c in (self.c, stranger, asha, admin)],
                         [[200, 200, 200], [200, 404, 200], [200, 200, 200], [200, 200, 200]])
        self.assertIn('taxi', json.dumps([i['name'] for i in self.s.gov.library_items(['bill'])]))
        self.assertIn('No bills yet', self.page(stranger, 'finance'))
        for c in (asha, admin):
            self.assertIn('Rs 1,250.00', self.page(c, 'finance'))
        self.assertIn('bio.txt', self.page(stranger))
        self.assertNotIn('Rs 1,250.00', self.page(asha) + self.page(asha, 'posters'))
        self.assertEqual(self.status(self.c, 9999), 404)

    def test_bills_show_their_program_and_voucher(self):
        self.db.execute_query("INSERT INTO event_list (id, title, start_date, institution, city, artist, status, event_status) "
                              "VALUES (501, 'Kathak at IIT Bombay', '2027-01-12', '1', 'Mumbai', '9', 1, 'Pending')", commit=True)
        self.llm.push({'content': json.dumps(BILL)}, {'content': 'ok'})
        self.up(self.c, 'bill', b'\xff\xd8bill', 'taxi.jpg')
        self.assertIn('Not saved on a program yet', self.page(self.c, 'finance'))
        fid = self.s.gov.library_items(['bill'])[0]['file']
        self.llm.push({'tool_calls': [('propose_save_bills', {'program_id': '501', 'payee_name': 'Asha Rao', 'bills': [{'file_id': fid, 'amount': 1200, 'category': 'Local Travel'}]})]},
                      {'content': 'Please check.'})
        card = self.c.post('/api/assistant/chat', json={'message': 'yes'}).get_json()['ui']['cards'][0]
        self.c.post('/api/assistant/action', json={'type': 'confirm', 'payload': {'confirmation_id': card['confirmation_id']}})
        html = self.page(self.c, 'finance')
        for words in ('<h3>Kathak at IIT Bombay</h3>', 'Expense voucher 1, ', 'Asha Rao', 'Rs 1,200.00', 'Meru Cabs'):
            self.assertIn(words, html)
        self.assertNotIn('Not saved on a program yet', html)

    def test_program_posters_come_from_the_programs(self):
        paths = pdf_service.save_event_photos([{'bytes': photo(), 'filename': 'event_poster.jpg'}], 601)
        for eid, day, inst in ((601, '2026-12-05', '1'), (602, '2026-12-06', '9 Hills School')):       # a circuit shares its poster
            self.db.execute_query("INSERT INTO event_list (id, title, image, start_date, institution, city, artist, status, event_status) "
                                  "VALUES (%s, 'Uma Dogra circuit', %s, %s, %s, 'Mumbai', '9', 1, 'Pending')", (eid, ','.join(paths), day, inst), commit=True)
        for eid, image in ((603, 'event_photos/../../secret.jpg'), (604, 'event_photos/1/missing.jpg'), (605, None)):
            self.db.execute_query("INSERT INTO event_list (id, title, image, start_date, status, event_status) VALUES (%s, 'Hidden', %s, '2026-12-07', 1, 'Pending')",
                                  (eid, image), commit=True)
        html = self.page(self.person(), 'posters')
        self.assertEqual(html.count('class="tile"'), 1)
        for words in ('Uma Dogra circuit', 'Indian Institute of Technology Bombay', '9 Hills School', f'static/{paths[0]}'):
            self.assertIn(words, html)
        self.assertNotIn('Hidden', html)
        self.assertNotIn('St Xavier', html)                       # "9 Hills School" is a name, not institution number 9
        self.assertIn('Uma Dogra circuit', self.page(self.c, 'posters', 'dogra'))
        self.assertIn('Nothing matches', self.page(self.c, 'posters', 'sitar'))

    def test_an_artists_photo_and_those_kept_before(self):
        self.up(self.c, 'artist_photo', photo(), 'r.jpg', target={'artist_id': 1, 'name': 'Ronu Majumdar', 'role': 'main'})
        self.up(self.c, 'artist_photo', photo(), 'r2.jpg', target={'artist_id': 1, 'name': 'Ronu Majumdar', 'role': 'main'})
        self.assertEqual(len(self.ids('artist_photo')), 1)        # the new photo replaces the old one on disk too
        poster_service.save_artist_photo(photo(), 9)              # saved before the library existed
        html = self.page(self.c)
        self.assertEqual([html.count(f'<h2>{n}</h2>') for n in ('Ronu Majumdar', 'Uma Dogra')], [1, 1])
        self.assertEqual(self.status(self.c, self.ids('artist_photo')[0]), 200)

    def test_cheques_are_private_and_older_ones_are_listed(self):
        self.s.files.save('cheques', 'cheque_artist_9_20260101.jpg', photo())           # read before the library existed
        self.llm.push({'content': json.dumps({'account_holder': 'Ronu Majumdar', 'account_number': '12345678901', 'ifsc': 'x', 'bank_name': 'SBI'})}, {'content': 'ok'})
        self.up(self.c, 'cheque', photo(), 'c.jpg', target={'entity': 'artist', 'id': 1, 'name': 'Ronu Majumdar'})
        stranger, asha = self.person(), self.person(email='asha@x.org', name='Asha', role='coordinator')
        for c, names in ((self.c, [1, 0]), (stranger, [0, 0]), (asha, [1, 1])):
            html = self.page(c, 'finance')
            self.assertEqual([html.count(f'<p class="tile-note">{n}</p>') for n in ('Ronu Majumdar', 'Uma Dogra')], names)
            self.assertNotIn('12345678901', html)
        self.assertEqual(len(self.ids('cheque')), 2)                # listing again adds nothing
        self.assertEqual([self.status(stranger, i) for i in self.ids('cheque')], [404, 404])
        self.assertEqual([self.status(asha, i) for i in self.ids('cheque')], [200, 200])

    def test_naming_an_artist_by_hand(self):
        self.up(self.c, 'profile_photo', photo(), 'p.jpg')
        i = self.ids('profile_photo')[0]
        self.assertEqual(self.person().post(f'/assistant/library/{i}/artist', data={'artist': 'Wrong Name'}).status_code, 404)
        self.assertEqual(self.c.post(f'/assistant/library/{i}/artist', data={'artist': '<b>Uma</b> Dogra'}).status_code, 303)
        html = self.page(self.c)
        self.assertIn('&lt;b&gt;Uma&lt;/b&gt; Dogra', html)
        self.assertNotIn('Artist not named yet', html)

    def test_what_a_browser_could_run_is_only_downloaded(self):
        self.llm.push({'content': 'ok'})
        self.up(self.c, 'bio_material', b'<script>alert(1)</script> a long enough text about one artist and the art form', 'x.txt', 'text/html')
        ids = self.ids('bio')
        self.assertEqual(len(ids), 1)
        r = self.c.get(f'/assistant/library/file/{ids[0]}')
        self.assertIn('attachment', r.headers['Content-Disposition'])
        self.assertEqual((r.mimetype, r.headers['X-Content-Type-Options']), ('application/octet-stream', 'nosniff'))

    def test_signing_in_is_needed_when_the_assistant_needs_it(self):
        os.environ['AUTH_MODE'] = 'email_otp'
        self.addCleanup(os.environ.pop, 'AUTH_MODE', None)
        r = self.app.test_client().get('/assistant/library')
        self.assertEqual(r.status_code, 302)
        self.assertIn('login', r.headers['Location'])

    def test_a_library_failure_never_stops_an_upload(self):
        with mock.patch.object(self.s.gov, 'add_library_item', side_effect=RuntimeError('disk full')):
            self.assertIn('Photo saved', self.up(self.c, 'profile_photo', photo(), 'p.jpg')['reply'])

    def test_the_menu_links_to_it(self):
        self.assertIn('assistant/library"', self.c.get('/assistant').get_data(as_text=True))


if __name__ == '__main__':
    unittest.main()
