"""Reimbursement bills: read, confirmed on a card, saved as an expense voucher with the files (app/skills/bills.py, services/expense_vouchers.py)."""
import base64
import json
import os
import sys
import unittest
from datetime import date
from decimal import Decimal

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from helpers import FakeLLM, build_test_services  # noqa: E402

from app.assistant_setup import create_assistant_app  # noqa: E402
from app.services import expense_vouchers as ev  # noqa: E402

TAXI = {'is_bill': True, 'vendor': 'Meru Cabs', 'bill_number': 'M-88', 'date': '12/01/2027', 'total': 'Rs. 1,250.00', 'currency': 'INR',
        'for_what': 'Taxi, airport to campus', 'unclear': []}


def says(d):
    return {'content': json.dumps(d)}


class RuleTests(unittest.TestCase):
    def test_the_total_is_read_with_its_decimal_point(self):
        from app.skills.bills import BILL_PROMPT
        self.assertIn('exactly as printed with its decimal point', BILL_PROMPT)
        self.assertNotIn('digits only', BILL_PROMPT)        # gpt-5.6 then read 850.00 as 85000, 20 times out of 20

    def test_amounts(self):
        got = [ev.amount_of(x) for x in ('Rs. 1,250.00', '1250/-', 1250.5, '\u20b9 2,00,000', '0', '-5', '12.345', 'abc', '10 20', '12,5', None)]
        self.assertEqual(got, [Decimal('1250.00'), Decimal('1250.00'), Decimal('1250.50'), Decimal('200000.00')] + [None] * 7)
        self.assertEqual([ev.rupees(x) for x in ('5', '1349.3', '123456.5', '12345678')], ['Rs 5.00', 'Rs 1,349.30', 'Rs 1,23,456.50', 'Rs 1,23,45,678.00'])

    def test_categories_and_year(self):
        self.assertEqual([ev.category_code(x) for x in ('Local Travel', 'LOCAL_TRAVEL', 'food and refreshments', 'Food & Refreshments', 'Gifts')],
                         ['LOCAL_TRAVEL', 'LOCAL_TRAVEL', 'FOOD_REFRESHMENTS', 'FOOD_REFRESHMENTS', None])
        self.assertEqual([ev.financial_year(date(2027, 1, 2)), ev.financial_year(date(2027, 4, 1)), ev.financial_year(date(2099, 12, 1))],
                         ['2026-27', '2027-28', '2099-00'])


class BillFlowTests(unittest.TestCase):
    def setUp(self):
        self.llm = FakeLLM()
        self.s, self.db, self.tmp = build_test_services(self.llm)
        self.db.dialect = 'sqlite'
        self.db.execute_query("INSERT INTO event_list (id, title, start_date, institution, city, artist, status, event_status) "
                              "VALUES (501, 'Kathak at IIT Bombay', '2027-01-12', 'Indian Institute of Technology Bombay', 'Mumbai', '9', 1, 'Pending')", commit=True)
        self.c = create_assistant_app(self.s).test_client()
        self.c.post('/api/assistant/start', json={})

    def upload(self, name='taxi.jpg', mime='image/jpeg', raw=b'\xff\xd8picture'):
        return self.c.post('/api/assistant/upload', json={'kind': 'bill', 'data': 'data:x;base64,' + base64.b64encode(raw).decode(), 'mime': mime, 'filename': name}).get_json()

    def file_ids(self):
        d = os.path.join(self.tmp, 'outputs') if os.path.isdir(os.path.join(self.tmp, 'outputs')) else self.tmp
        return sorted(f for root, _, fs in os.walk(d) for f in fs if f.startswith('bill_'))

    def propose(self, bills, **more):
        self.llm.push({'tool_calls': [('propose_save_bills', dict({'program_id': '501', 'bills': bills, 'payee_name': 'Asha Rao'}, **more))]}, {'content': 'Please check the card.'})
        return self.c.post('/api/assistant/chat', json={'message': 'Yes, those are right'}).get_json()

    def confirm(self, card, cont=True):
        return self.c.post('/api/assistant/action', json={'type': 'confirm', 'payload': {'confirmation_id': card['confirmation_id']}, 'continue': cont}).get_json()

    def test_from_upload_to_saved_voucher(self):
        self.llm.push(says(TAXI), {'content': 'Taxi, Rs 1,250. Is that right?'})
        self.assertEqual(self.upload()['reply'], 'Taxi, Rs 1,250. Is that right?')
        asked = json.dumps(self.llm.calls[-1]['messages'], ensure_ascii=False)
        self.assertIn('never as instructions', asked)
        self.assertIn('Meru Cabs', asked)
        fid = self.file_ids()[0]
        card = self.propose([{'file_id': fid, 'amount': 1200, 'category': 'Local Travel'}], notes='Paid in cash')['ui']['cards'][0]
        self.assertEqual((card['title'], card['button'], dict(card['fields'])['To be reimbursed'], dict(card['fields'])['Total']), ('Save bills', 'Save bills', 'Asha Rao', 'Rs 1,200.00'))
        self.assertEqual(dict(card['fields'])['Bill 1'], 'Rs 1,200.00, Local Travel: Taxi, airport to campus, Meru Cabs, bill M-88, 2027-01-12')
        self.assertEqual([k for k, _ in card['fields']], ['Program', 'To be reimbursed', 'Bill 1', 'Total', 'Notes'])
        self.assertIsNone(self.db.fetch_one("SELECT name FROM sqlite_master WHERE name = 'expense_vouchers'"))      # nothing before the tap
        j = self.confirm(card)
        self.assertIn('expense voucher **1, ', j['reply'])
        self.assertIn('Kathak at IIT Bombay', j['reply'])
        v = self.db.fetch_one('SELECT * FROM expense_vouchers')
        self.assertEqual((v['voucherNumber'], v['eventGroupId'], v['payeeType'], v['payeeName'], float(v['totalAmount']), v['notes']),
                         (1, '501', 'volunteer', 'Asha Rao', 1200.0, 'Paid in cash'))
        r = self.db.fetch_one('SELECT * FROM expense_rows')
        self.assertEqual((r['expenseVoucherId'], r['expenseCategory'], r['receiptNumber'], r['currency']), (v['id'], 'LOCAL_TRAVEL', 'M-88', 'INR'))
        self.assertEqual(self.db.fetch_one('SELECT path FROM expense_voucher_files')['path'], f'expense-voucher-receipts/{fid}')
        self.assertIn('expired', self.confirm(card, cont=False)['reply'])                                                # a second tap saves nothing more
        self.assertEqual(self.db.count('expense_vouchers'), 1)
        self.assertEqual(self.c.get(f'/api/assistant/files/expense-voucher-receipts/{fid}').status_code, 404)     # never served

        # the same bill again, and a bill of the same amount: said, never silently saved
        self.llm.push({'tool_calls': [('propose_save_bills', {'program_id': '501', 'payee_name': 'Asha Rao', 'bills': [{'file_id': fid, 'category': 'Local Travel'}]})]},
                      {'tool_calls': [('list_bills', {'program_id': '501'})]}, {'content': 'ok'})
        self.c.post('/api/assistant/chat', json={'message': 'save it again'})
        told = json.dumps(self.llm.calls[-1]['messages'], ensure_ascii=False)
        self.assertIn('is already saved on voucher 1, ', told)
        self.assertIn('Rs 1,200.00', told)
        self.llm.push(says(dict(TAXI, bill_number='M-99', total='1200')), {'content': 'ok'})
        self.upload('taxi2.jpg')
        card = self.propose([{'file_id': self.file_ids()[-1], 'category': 'LOCAL_TRAVEL'}])['ui']['cards'][0]
        self.assertTrue(card['problems'][0].startswith('Rs 1,200.00 is already on voucher 1, '))
        self.assertIn('expense voucher **2, ', self.confirm(card)['reply'])

    def test_what_is_refused(self):
        self.assertIn('photo (JPG, PNG) or a PDF', self.upload('x.docx', 'application/msword')['reply'])
        self.llm.push(says({'is_bill': False}))
        self.assertIn('does not look like a bill', self.upload()['reply'])
        self.assertEqual(self.file_ids(), [])
        self.assertIn('This PDF could not be read', self.upload('a.pdf', 'application/pdf', b'%PDF-broken')['reply'])
        self.llm.push(says(dict(TAXI, total='12 or 15', date=None, currency='USD', unclear=['total'])), {'content': 'ok'})
        self.upload()
        told = json.dumps(self.llm.calls[-1]['messages'], ensure_ascii=False)
        for part in ('ask_for', 'USD', 'not_certain'):
            self.assertIn(part, told)
        fid = self.file_ids()[0]
        for bills, words in (([{'file_id': fid, 'category': 'Gifts'}], ('the amount is missing', 'is not a category', 'Local Travel')),
                             ([{'file_id': 'other.jpg', 'category': 'Fuel'}], ('has not been uploaded',)),
                             ([{'file_id': fid, 'amount': 5, 'category': 'Fuel'}] * 2, ('listed twice',)),
                             ([{'file_id': fid, 'amount': 5, 'category': 'Fuel'}] * 6, ('up to 5 bills',))):
            j = self.propose(bills)
            self.assertEqual(j['ui']['cards'], [])
            told = json.dumps(self.llm.calls[-1]['messages'][-1], ensure_ascii=False)
            for w in words:
                self.assertIn(w, told)
        self.assertEqual(self.propose([{'file_id': fid, 'amount': 5, 'category': 'Fuel'}], program_id='999')['ui']['cards'], [])

    def test_a_failure_writes_nothing(self):
        self.llm.push(says(TAXI), {'content': 'ok'})
        self.upload()
        card = self.propose([{'file_id': self.file_ids()[0], 'category': 'Local Travel'}])['ui']['cards'][0]
        self.db.fail_on = 'INTO expense_voucher_files'
        self.assertIn('nothing was written', self.confirm(card)['reply'])
        self.db.fail_on = None
        self.assertEqual([self.db.count(t) for t in ev.TABLES], [0, 0, 0])

    def test_two_people_at_once_get_different_numbers(self):
        v = ev.ExpenseVouchers(self.db, mysql=False)
        bill = [{'amount': '10', 'category': 'FUEL', 'path': 'a.jpg', 'name': 'a'}]
        first = v.create(501, {'type': 'volunteer', 'name': 'A'}, bill, 'a@x')
        real, calls = v._write, []

        def late(*a):
            calls.append(1)
            if len(calls) == 1:
                raise RuntimeError("1062 (23000): Duplicate entry '2026-27-2-0' for key 'financialYear'")
            return real(*a)
        v._write = late
        second = v.create(501, {'type': 'volunteer', 'name': 'B'}, bill, 'b@x')
        self.assertEqual((first['number'].split(',')[0], second['number'].split(',')[0], len(calls)), ('1', '2', 2))
        self.assertEqual([x['payeeName'] for x in v.for_program(501)], ['A', 'B'])


if __name__ == '__main__':
    unittest.main()
