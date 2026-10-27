"""A portal database without the custom_apr table (and with no AUTO_INCREMENT ids): filing used to fail with
"Table 'drupal.custom_apr' doesn't exist". By default the APR is now recorded in apr_payment_request alone."""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from test_manual_ids import strip_auto_ids  # noqa: E402
from test_skills import SkillTestCase  # noqa: E402


class NoCustomAprTests(SkillTestCase):
    def setUp(self):
        super().setUp()
        strip_auto_ids(self.db)
        self.db.conn.execute('DROP TABLE custom_apr')
        self.s.gov.set_setting('apr.write_portal_records', False, 'test')     # what a fresh install now does

    def test_the_default_is_off(self):
        from app.core.governance import _DEFAULTS
        self.assertIs(_DEFAULTS['apr.write_portal_records'], False)

    def test_circuit_files_without_the_custom_apr_table(self):
        self.circuit()
        c = self.file()
        self.assertTrue(c['ok'], c)
        self.assertEqual(c['apr_number'], '172')                       # numbered after apr_payment_request2's highest (171)
        rows = self.db.fetch_all('SELECT id, event_id, custom_apr, request_id FROM apr_payment_request ORDER BY id')
        self.assertEqual([r['id'] for r in rows], [1, 2, 3])
        self.assertEqual({r['custom_apr'] for r in rows}, {'172'})
        self.assertEqual(len({r['request_id'] for r in rows}), 1)
        self.assertEqual(self.db.count('event_list'), 3)
        self.assertEqual(self.db.count('event_series'), 0)

    def test_single_event_files_through_the_classic_path_too(self):
        from app.services import classic_bridge
        self.assertFalse(classic_bridge.use_portal_number(self.s.event_service))
        self.assertIsNone(classic_bridge.portal_single(self.s.event_service, 1, {}))


if __name__ == '__main__':
    unittest.main()
