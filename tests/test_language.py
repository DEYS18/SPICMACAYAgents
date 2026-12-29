"""Language core: dates (DC1), Indian names and scripts, institutions and campuses (DC3, DC4,
DC10), money, governance and document rendering."""
import os
import sys
import tempfile
import unittest
from datetime import date

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from helpers import ARTISTS, INSTITUTIONS  # noqa: E402

from app.core import dates as dt, text_utils as tu  # noqa: E402
from app.core.default_templates import DEFAULT_TEMPLATES, sample_context  # noqa: E402
from app.core.governance import Governance  # noqa: E402
from app.core.rendering import PdfRenderer, TemplateRenderer, org_context  # noqa: E402
from app.search.resolver import DirectoryIndex  # noqa: E402

T = date(2026, 10, 9)
A = [{'tid': a[0], 'name': a[1], 'art_form': a[2], 'city': a[3], 'state': a[4]} for a in ARTISTS]
I = [{'sid': i[0], 'institution_name': i[1], 'city': i[2], 'state': i[3]} for i in INSTITUTIONS]


class DateTests(unittest.TestCase):
    def check(self, text, iso, amb=None):
        p = dt.parse_date(text, T)
        self.assertIsNotNone(p, text)
        self.assertEqual(p.iso, iso, text)
        if amb is not None:
            self.assertEqual(p.ambiguous, amb, text)

    def test_any_format_dc1(self):
        for text, iso in [('15-10-2026', '2026-10-15'), ('15/10/26', '2026-10-15'), ('2026-10-15', '2026-10-15'),
                          ('15 Oct 2026', '2026-10-15'), ('15-Oct-2026', '2026-10-15'), ('October 15th, 2026', '2026-10-15'),
                          ('15th of October', '2026-10-15'), ('१५ अक्टूबर २०२६', '2026-10-15'), ('12/25/2026', '2026-12-25')]:
            self.check(text, iso)

    def test_relative_and_spoken(self):
        self.check('kal', '2026-10-10', amb=True)
        self.check('3 din baad', '2026-10-12')
        self.check('next Friday', '2026-10-16', amb=True)
        self.check('day after tomorrow', '2026-10-11')

    def test_day_first_and_read_back(self):
        self.check('05-06-2026', '2026-06-05', amb=True)
        self.assertEqual(dt.parse_date('15-10-2026', T).display, '15 Oct 2026 (Thu)')

    def test_times(self):
        for text, want in {'6:30 pm': ('18:30', None), '10am-12pm': ('10:00', '12:00'), '08:00am - 10:00am': ('08:00', '10:00'),
                           '4-6pm': ('16:00', '18:00'), 'shaam 6 baje': ('18:00', None)}.items():
            r = dt.parse_time(text)
            self.assertEqual((r['start'], r['end']), want, text)
        self.assertTrue(dt.parse_time('10:00')['ambiguous'])

    def test_early_morning_and_ranges(self):
        for text, want in {'12:00 to 1:55 am': ('00:00', '01:55'), '2:00 am - 3:55 am': ('02:00', '03:55'), '11 to 1 am': ('23:00', '01:00'),
                           '7 pm to 1': ('19:00', '01:00'), '10 pm - 12': ('22:00', '00:00'), '6 to 8': ('18:00', '20:00'),
                           '9 to 11 am': ('09:00', '11:00'), '12 to 1 pm': ('12:00', '13:00'), '22:00-02:00': ('22:00', '02:00'),
                           '09:00-17:00': ('09:00', '17:00'), 'subah 11 se 1': ('11:00', '13:00'), 'raat 10 se 2': ('22:00', '02:00'),
                           'raat 2 baje': ('02:00', None), 'raat 9': ('21:00', None), '12 midnight': ('00:00', None), '12 noon': ('12:00', None),
                           'dopahar 2': ('14:00', None), '4 pm': ('16:00', None)}.items():
            r = dt.parse_time(text)
            self.assertEqual((r['start'], r['end']), want, text)

    def test_a_start_and_an_end_are_read_together(self):
        for args, want in {('12:00', '1:55 am'): ('00:00', '01:55'), ('6:30 pm', '8:30'): ('18:30', '20:30'), ('19:00:00', '21:00:00'): ('19:00', '21:00'),
                           ('2:00 am', '3:55 am'): ('02:00', '03:55'), ('7:00 pm', None): ('19:00', None), (None, '8:30', '18:30'): (None, '20:30'),
                           ('02:00', '03:55', '02:00', '03:55'): ('02:00', '03:55'), ('4-6pm', None): ('16:00', None)}.items():
            self.assertEqual(tuple(x and x['start'] for x in dt.parse_times(*args)), want, args)

    def test_sessions_after_midnight_are_on_the_next_day(self):
        def read(*rows):
            return [(s['date'], s['start']) for s in dt.poster_sessions([dict(zip(('date', 'start_time', 'end_time', 'institution', 'end_date'), r)) for r in rows], T)]
        night = [('2026-10-12', '7:00 pm', '9:00 pm'), ('2026-10-12', '12:00', '1:55 am'), ('2026-10-12', '2:00 am', '3:55 am'), ('2026-10-12', '4:00 am', '6:00 am'),
                 ('2026-10-13', '7:00 pm', '9:00 pm')]
        self.assertEqual(read(*night), [('2026-10-12', '19:00'), ('2026-10-13', '00:00'), ('2026-10-13', '02:00'), ('2026-10-13', '04:00'), ('2026-10-13', '19:00')])
        self.assertEqual(read(('2026-12-31', '10 pm'), ('2026-12-31', '12:30 am'))[1], ('2027-01-01', '00:30'))
        # Left alone: a date already moved, morning yoga listed after a concert, another institution, and a night session on its own.
        self.assertEqual(read(('2026-10-12', '7 pm'), ('2026-10-13', '12:30 am'))[1][0], '2026-10-13')
        self.assertEqual(read(('2026-10-12', '7 pm'), ('2026-10-12', '4:30 am'))[1][0], '2026-10-12')
        self.assertEqual(read(('2026-10-12', '7 pm', None, 'IIT Delhi'), ('2026-10-12', '1 am', None, 'IIT Bombay'))[1][0], '2026-10-12')
        alone = dt.poster_sessions([{'date': '2026-10-12', 'start_time': '1 am'}], T)[0]
        self.assertEqual(alone['date'], '2026-10-12')
        self.assertIn('night after', alone['notes'][0])
        self.assertEqual(read((None, None), ('nonsense', 'nonsense')), [(None, None), (None, None)])
        # A poster that prints the new day itself after midnight needs no note.
        self.assertFalse(any(s['notes'] for s in dt.poster_sessions([{'date': d, 'start_time': t} for d, t in (
            ('2026-10-12', '10 pm'), ('2026-10-13', '12 am'), ('2026-10-13', '2 am'))], T)))

    def test_a_poster_without_a_year(self):
        now = date(2026, 12, 28)

        def read(year, *rows):
            return [(s['date'], s['end_date']) for s in dt.poster_sessions([dict(zip(('date', 'end_date'), r)) for r in rows], now, year)]
        self.assertEqual(read(None, ('15 January',)), [('2027-01-15', None)])                       # the closest to today
        self.assertEqual(read(None, ('20 November',)), [('2026-11-20', None)])                      # a concert just past
        self.assertEqual(read('null', ('30 December', '2 January')), [('2026-12-30', '2027-01-02')])
        self.assertEqual(read(None, ('2025-03-29',), ('30 March',)), [('2025-03-29', None), ('2025-03-30', None)])
        self.assertEqual(read('2025', ('29 March',), ('20 December',)), [('2025-03-29', None), ('2025-12-20', None)])
        self.assertEqual(read(2025, ('30 December',), ('2 January',)), [('2025-12-30', None), ('2026-01-02', None)])
        self.assertEqual(read('2025-26', ('20 November',), ('15 January',)), [('2025-11-20', None), ('2026-01-15', None)])
        note = lambda **e: ' '.join(dt.poster_sessions([e], now, e.pop('year', None))[0]['notes'])  # noqa: E731
        self.assertIn('Check the year', note(date='15 January'))
        self.assertIn('19 Feb 2027 is a Friday; it is a Thursday in 2026', note(date='19 February', weekday='Thursday'))
        self.assertIn('says Thursday', note(date='15 जनवरी', weekday='गुरुवार'))
        self.assertNotIn('says', note(date='Friday, 19th February'))
        self.assertEqual(note(date='15 January', year='2026') + note(date='2026-01-15'), '')


class SearchTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        flags = [{'entity': 'artist', 'name': 'Ravi Shankar', 'art_form': 'Sitar', 'flag': 'deceased'}]
        cls.idx = DirectoryIndex(lambda: A, lambda: I, flags_provider=lambda: flags)

    def best(self, q, af=None):
        r = self.idx.search_artists(q, af)
        return r['best']['name'] if r['best'] else None

    def best_inst(self, q, city=None):
        r = self.idx.search_institutions(q, city=city)
        return r['best']['institution_name'] if r['best'] else None

    def test_spelling_variants_and_titles(self):
        self.assertEqual(self.best('Pt Ronu Mazumdar'), 'Ronu Majumdar')
        self.assertEqual(self.best('Shahid Pervez'), 'Ustad Shahid Parvez Khan')
        self.assertEqual(self.best('Faiyaz Dagar'), 'Padma Shri Ustad Faiyaz Wasifuddin Dagar')

    def test_indian_scripts(self):
        self.assertEqual(self.best('रोनू मजूमदार'), 'Ronu Majumdar')
        self.assertEqual(self.best('अजीत पाठक'), 'Ajeet Pathak')

    def test_deceased_and_similar_names_dc3(self):
        r = self.idx.search_artists('Pandit Ravi Shankar')
        self.assertIsNone(r['best'])
        self.assertTrue(r['ambiguous'])
        self.assertIn('deceased', r['matches'][0]['flags'])
        self.assertEqual(self.best('Ravi Shankar', 'Tabla'), 'Ravi Shankar Mishra')

    def test_several_art_forms_dc10(self):
        self.assertEqual(self.idx.search_artists('Ashwini Bhide')['matches'][0]['art_forms'], ['Vocal', 'Harmonium'])

    def test_institution_abbreviations(self):
        for q, want in [('IIT Bombay', 'Indian Institute of Technology Bombay'), ('IITB', 'Indian Institute of Technology Bombay'),
                        ('DPS Nashik', 'Delhi Public School'), ('St. Xavier’s College, Mumbai', "St Xavier's College"),
                        ('KV 2 Colaba', 'Kendriya Vidyalaya No. 2')]:
            self.assertEqual(self.best_inst(q), want, q)

    def test_campuses_dc4(self):
        r = self.idx.search_institutions('BITS Pilani')
        self.assertIsNone(r['best'])
        self.assertEqual({m['city'] for m in r['campus_choices']}, {'Pilani', 'Goa', 'Hyderabad'})
        self.assertEqual(self.best_inst('BITS Pilani', city='Goa'), 'BITS Pilani Goa Campus')


class MoneyTests(unittest.TestCase):
    def test_indian_grouping_and_words(self):
        self.assertEqual(tu.inr(675000), '6,75,000')
        self.assertEqual(tu.inr('1,23,45,678'), '1,23,45,678')
        self.assertEqual(tu.amount_in_words(6000), 'Rupees Six Thousand Only')
        self.assertEqual(tu.amount_in_words(2250000), 'Rupees Twenty Two Lakh Fifty Thousand Only')
        self.assertEqual(tu.mask_account('10773571902'), 'XXXXXXX1902')


class GovernanceAndRenderingTests(unittest.TestCase):
    def setUp(self):
        self.gov = Governance(os.path.join(tempfile.mkdtemp(), 'g.db'))
        self.gov.seed_templates(DEFAULT_TEMPLATES)
        self.r = TemplateRenderer(self.gov)
        self.org = org_context(self.gov.get_setting)

    def test_versions_and_rollback(self):
        v = self.gov.save_template('email.payment_request', 'NEW', subject='S', actor='t')
        self.assertEqual((v, self.gov.get_template('email.payment_request')['body']), (2, 'NEW'))
        self.gov.activate_template('email.payment_request', 1, 't')
        self.assertEqual(self.gov.get_template('email.payment_request')['version'], 1)
        self.assertTrue(any(a['action'] == 'template.activated' for a in self.gov.list_audit()))

    def test_sandbox_and_syntax_errors(self):
        self.assertFalse(self.r.validate("{{ ''.__class__.__mro__[1].__subclasses__() }}", ctx={})['ok'])
        bad = self.r.validate('{% if %}', ctx={})
        self.assertFalse(bad['ok'])
        self.assertEqual(bad['line'], 1)

    def test_every_email_renders(self):
        for key, t in DEFAULT_TEMPLATES.items():
            if t['kind'] == 'email':
                msg = self.r.render_email(key, sample_context(self.org))
                self.assertTrue(msg['subject'] and 'SPIC MACAY' in msg['html'] and msg['text'], key)

    def test_documents_survive_any_characters(self):
        pdf = PdfRenderer(self.r.text)
        ctx = sample_context(self.org, 'circuit')
        ctx['events'][0]['institution'] = "St. Xavier’s College — Fort\nContact: Fr. D’Souza – 98200"
        ctx['artists'].append({'role': 'Accompanying', 'name': 'Kalpesh Sāchala', 'art_form': 'Flute', 'phone': '', 'details': '₹ advance'})
        for v in ('single', 'circuit', 'virasat'):
            self.assertTrue(pdf.render_apr(self.r.layout(f'layout.apr.{v}'), ctx).startswith(b'%PDF'), v)
        rctx = dict(ctx, invoice_date='15 Oct 2026', line_items=[{'sl': 1, 'description': 'Concert', 'date': '16 Feb 2026', 'amount': 'Rs 10,000'}])
        self.assertTrue(pdf.render_rfp(self.r.layout('layout.rfp'), rctx).startswith(b'%PDF'))


if __name__ == '__main__':
    unittest.main()
