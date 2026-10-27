"""A portal database whose id columns have no AUTO_INCREMENT: filing a circuit used to fail with
"Field 'id' doesn't have a default value". The ids are then MAX(id)+1, as the previous version did."""
import os
import re
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from test_skills import SkillTestCase  # noqa: E402

NO_AUTO = ('event_series', 'event_list', 'apr_payment_request', 'custom_apr')


def strip_auto_ids(db):
    """Recreate the tables with `id INTEGER NOT NULL` (no default, no rowid alias), so an INSERT without an id fails
    the way MariaDB does, and answer the information_schema question the way MariaDB would."""
    for t in NO_AUTO:
        ddl = db.fetch_one("SELECT sql FROM sqlite_master WHERE name = %s", (t,))['sql']
        rows = db.fetch_all(f'SELECT * FROM {t}')
        db.conn.execute(f'DROP TABLE {t}')
        db.conn.execute(re.sub(r'id INTEGER PRIMARY KEY( AUTOINCREMENT)?', 'id INTEGER NOT NULL', ddl, count=1))
        for r in rows:
            cols = ','.join(r)
            db.conn.execute(f'INSERT INTO {t} ({cols}) VALUES ({",".join("?" * len(r))})', tuple(r.values()))
    plain = db.fetch_all

    def fetch_all(sql, params=None):
        if 'information_schema.COLUMNS' in sql:
            return [{'extra': ''}]
        return plain(sql, params)
    db.fetch_all = fetch_all


class ManualIdTests(SkillTestCase):
    def setUp(self):
        super().setUp()
        strip_auto_ids(self.db)

    def test_circuit_files_when_ids_have_no_auto_increment(self):
        self.circuit()
        c = self.file()
        self.assertTrue(c['ok'], c)
        self.assertEqual(c['apr_number'], '208')                      # custom_apr continues after 207
        self.assertEqual([r['id'] for r in self.db.fetch_all('SELECT id FROM event_list ORDER BY id')], [1, 2, 3])
        self.assertEqual(self.db.fetch_one('SELECT id, event_id FROM event_series'), {'id': 1, 'event_id': '1,2,3'})
        self.assertEqual([r['id'] for r in self.db.fetch_all('SELECT id FROM apr_payment_request ORDER BY id')], [1, 2, 3])

    def test_a_second_filing_continues_the_ids(self):
        self.circuit()
        self.file()
        from app.agents.state import ConversationState
        from app.skills.base import SkillContext
        self.st = ConversationState()
        self.ctx = SkillContext(self.s, self.st, actor={'email': 'sabyasachi@spicmacay.com'}, via='button')
        self.circuit()
        rv = self.run_tool('review_program')
        self.assertTrue(rv['ready'], rv)
        self.assertTrue(self.run_tool('create_apr', confirmation_id=rv['confirmation_id'])['ok'])
        self.assertEqual(self.db.fetch_one('SELECT MAX(id) AS m FROM event_list')['m'], 6)
        self.assertEqual(self.db.fetch_one('SELECT COUNT(DISTINCT id) AS n FROM event_list')['n'], 6)


if __name__ == '__main__':
    unittest.main()
