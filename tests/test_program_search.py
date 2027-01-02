"""list_programs: an artist and a place together, a program number, and a word that is written differently in the database."""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from helpers import build_test_services  # noqa: E402

from app.agents.state import ConversationState  # noqa: E402
from app.skills.base import SkillContext  # noqa: E402


class ProgramSearchTests(unittest.TestCase):
    def setUp(self):
        s, db, _ = build_test_services()
        artist = db.fetch_one("SELECT tid, name FROM artists_list WHERE name LIKE '%% %%' LIMIT 1")
        place = db.fetch_one("SELECT sid, institution_name FROM institution_list WHERE institution_name LIKE '%% %%' LIMIT 1")
        self.artist, self.place = artist['name'], place['institution_name']
        for i, (title, a) in enumerate((('Concert', artist['tid']), ('Workshop', None))):
            db.execute_query("INSERT INTO event_list (id, title, start_date, status, event_status, artist, institution, city) VALUES (%s, %s, '2026-12-05', 1, 'Scheduled', %s, %s, 'Zirakpur')",
                       (9901 + i, title, a, str(place['sid'])), commit=True)
        ctx = SkillContext(s, ConversationState(), actor={'email': 'a@spicmacay.com'}, via='chat')
        self.find = lambda text: s.registry.execute('list_programs', {'search': text}, ctx)
        self.ids = lambda text: [p['event_id'] for p in self.find(text)['programs']]

    def test_artist_and_place_together(self):
        self.assertEqual(self.ids(f'{self.artist} at {self.place}'), [9901])
        self.assertEqual(self.ids(f'the {self.artist.split()[0]} program, Zirakpur'), [9901])

    def test_a_program_number(self):
        self.assertEqual(self.ids('9902'), [9902])
        self.assertEqual(self.ids('program #9902'), [9902])
        self.assertEqual(self.ids('99'), [])                       # part of a number is not that number

    def test_closest_first_when_one_word_is_unknown(self):
        r = self.find(f'{self.artist.split()[0]} Xyzzy Zirakpur')
        self.assertEqual([p['event_id'] for p in r['programs']][:2], [9901, 9902])
        self.assertIn('check with the coordinator', r['note'])
        self.assertEqual(self.ids('Xyzzy'), [])


if __name__ == '__main__':
    unittest.main()
