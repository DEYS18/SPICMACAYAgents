"""
Reimbursement bills on a program, kept as the official portal keeps them: an expense voucher for one payee, one row per bill, and the bill
files. Tables and column names follow the portal's own (`expense_vouchers`, `expense_rows`; its `files` / `entity_media` become one table
here), so the records can be moved there later. The tables are created the first time bills are saved; no existing table is changed.

In the portal a voucher belongs to an event group (uuid). Here `eventGroupId` holds the program's id in `event_list`.
"""
import logging
import re
import uuid
from datetime import date, datetime
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation

logger = logging.getLogger(__name__)
FOLDER = 'expense-voucher-receipts'           # the folder name the portal uses for these files
MAX_BILLS = 5                                 # the portal's limit of attachments on one voucher
MAX_BYTES = 10 * 1024 * 1024
# The portal's own list (finance/expense-purposes): code -> (name, Tally ledger)
CATEGORIES = {
    'SOUND_SYSTEM': ('Sound System', 'PROGRAMME_EXPENSES'), 'LIGHTING': ('Lighting', 'PROGRAMME_EXPENSES'),
    'STAGE_SETUP': ('Stage Setup', 'PROGRAMME_EXPENSES'), 'DECORATION': ('Decoration', 'PROGRAMME_EXPENSES'),
    'PHOTOGRAPHY_VIDEO': ('Photography & Video', 'PROGRAMME_EXPENSES'), 'FOOD_REFRESHMENTS': ('Food & Refreshments', 'PROGRAMME_EXPENSES'),
    'HOTEL': ('Hotel / Accommodation', 'PROGRAMME_EXPENSES'), 'MISCELLANEOUS': ('Miscellaneous', 'PROGRAMME_EXPENSES'),
    'LOCAL_TRAVEL': ('Local Travel', 'TRAVEL'), 'TICKETS': ('Tickets (Train/Flight)', 'TRAVEL'), 'FUEL': ('Fuel', 'TRAVEL'),
    'PRINTING': ('Printing', 'ADVERTISEMENT'), 'BANNERS_POSTERS': ('Banners & Posters', 'ADVERTISEMENT'),
    'SOCIAL_MEDIA_ADS': ('Social Media Ads', 'ADVERTISEMENT'), 'HALL_BOOKING': ('Hall / Venue Booking', 'HALL_BOOKING')}
_ENGINE = ' ENGINE=InnoDB DEFAULT CHARSET=utf8mb4'
TABLES = {
    'expense_vouchers': """CREATE TABLE IF NOT EXISTS expense_vouchers (
        id CHAR(36) NOT NULL PRIMARY KEY, voucherNumber INT, financialYear VARCHAR(20), voucherSuffix INT NOT NULL DEFAULT 0, eventGroupId VARCHAR(64),
        aprNumber VARCHAR(64), payeeType VARCHAR(20), payeePersonId VARCHAR(64), payeeName VARCHAR(200), totalAmount DECIMAL(10,2) NOT NULL,
        notes TEXT, archived TINYINT NOT NULL DEFAULT 0, createdAt DATETIME NOT NULL, updatedAt DATETIME NOT NULL, createdBy VARCHAR(190),
        updatedBy VARCHAR(190), UNIQUE (financialYear, voucherNumber, voucherSuffix))""",
    'expense_rows': """CREATE TABLE IF NOT EXISTS expense_rows (
        id CHAR(36) NOT NULL PRIMARY KEY, expenseVoucherId CHAR(36) NOT NULL, payeeType VARCHAR(20), payeePersonId VARCHAR(64),
        amount DECIMAL(10,2) NOT NULL, expenseCategory VARCHAR(60) NOT NULL, description TEXT, sheetNo VARCHAR(60), currency VARCHAR(10) NOT NULL
        DEFAULT 'INR', receiptNumber VARCHAR(60), archived TINYINT NOT NULL DEFAULT 0, createdAt DATETIME NOT NULL, updatedAt DATETIME NOT NULL,
        createdBy VARCHAR(190), updatedBy VARCHAR(190))""",
    'expense_voucher_files': """CREATE TABLE IF NOT EXISTS expense_voucher_files (
        id CHAR(36) NOT NULL PRIMARY KEY, expenseVoucherId CHAR(36) NOT NULL, purpose VARCHAR(40) NOT NULL DEFAULT 'attachments',
        weight INT NOT NULL DEFAULT 0, path VARCHAR(255) NOT NULL, name VARCHAR(255), title VARCHAR(255), mimeType VARCHAR(100), size INT,
        createdAt DATETIME NOT NULL, createdBy VARCHAR(190))"""}


class VoucherError(ValueError):
    """Something the coordinator can put right; the message says what."""


def amount_of(v):
    """"Rs. 1,250.00", "1250/-", 1250.5 -> Decimal; None when it is not plainly one positive amount."""
    t = re.sub(r'rs\.?|inr|\u20b9|/-|/=', '', str(v if v is not None else ''), flags=re.I).strip()
    if not re.fullmatch(r'(?:\d{1,8}|\d{1,3}(?:,\d{2,3})+)(?:\.\d{1,2})?', t):
        return None
    try:
        n = Decimal(t.replace(',', '')).quantize(Decimal('0.01'), ROUND_HALF_UP)
    except InvalidOperation:
        return None
    return n if n > 0 else None


def category_code(text):
    """The code of a category given by name or code, or None."""
    def plain(t):
        return ' '.join(w for w in re.split(r'[^a-z0-9]+', str(t or '').lower()) if w and w != 'and')
    key = plain(text)
    for code, (name, _) in CATEGORIES.items():
        if key and key in (plain(code), plain(name)):
            return code
    return None


def financial_year(day=None):
    """Indian financial year, April to March: 2026-27 (as the portal writes it)."""
    day = day or date.today()
    start = day.year if day.month >= 4 else day.year - 1
    return f'{start}-{(start + 1) % 100:02d}'


def rupees(n):
    """Rs 1,23,456.50, in Indian grouping."""
    whole, paise = f'{Decimal(str(n)):.2f}'.split('.')
    head, tail = whole[:-3], whole[-3:]
    groups = []
    while head:
        groups.insert(0, head[-2:])
        head = head[:-2]
    return 'Rs ' + ','.join(groups + [tail]) + '.' + paise


class ExpenseVouchers:
    def __init__(self, db, mysql=True):
        self.db, self.options, self._ready = db, _ENGINE if mysql else '', False

    def ensure_tables(self):
        if self._ready:
            return
        for name, ddl in TABLES.items():
            r = self.db.execute_query(ddl + self.options, commit=True)
            if not r or not r.get('success'):
                raise VoucherError(f"The table for expense vouchers could not be created ({name}): {(r or {}).get('error') or 'no answer'}. "
                                   'An administrator may need to allow the app to create it.')
        self._ready = True

    def for_program(self, event_id):
        """Vouchers already on a program, each with its rows and files. Nothing when no bill was ever saved here."""
        try:
            rows = self.db.fetch_all('SELECT * FROM expense_vouchers WHERE eventGroupId = %s AND archived = 0 ORDER BY createdAt, voucherNumber',
                                     (str(event_id),)) or []
            for v in rows:
                v['items'] = self.db.fetch_all('SELECT * FROM expense_rows WHERE expenseVoucherId = %s AND archived = 0', (v['id'],)) or []
                v['files'] = self.db.fetch_all('SELECT name, path, title FROM expense_voucher_files WHERE expenseVoucherId = %s ORDER BY weight',
                                               (v['id'],)) or []
            return rows
        except Exception as e:                                       # the tables do not exist yet
            logger.info('No expense vouchers to read: %s', e)
            return []

    def create(self, event_id, payee, bills, actor, notes=None, apr_number=None, today=None):
        """
        payee  {'type': 'volunteer' | 'artist', 'id': ..., 'name': ...}
        bills  [{'amount', 'category' (code), 'description', 'number'?, 'path', 'name', 'mime', 'size'}, ...], one to five
        Everything or nothing. Returns {'id', 'number', 'total'}.
        """
        if not 1 <= len(bills) <= MAX_BILLS:
            raise VoucherError(f'A voucher holds one to {MAX_BILLS} bills.')
        rows = []
        for b in bills:
            n = amount_of(b.get('amount'))
            if n is None or b.get('category') not in CATEGORIES:
                raise VoucherError(f"{b.get('name') or 'A bill'} needs an amount and a category.")
            rows.append((n, b))
        self.ensure_tables()
        total, now, fy, vid = sum(n for n, _ in rows), datetime.now().replace(microsecond=0), financial_year(today), str(uuid.uuid4())
        stamp = now.strftime('%Y-%m-%d %H:%M:%S')
        for attempt in range(5):
            try:
                number = self._write(vid, fy, event_id, payee, rows, str(total), actor, notes, apr_number, stamp)
                break
            except Exception as e:
                # two people saving at once: the unique key refuses the second number, so take the next one
                if attempt == 4 or not re.search(r'1062|duplicate|unique', str(e), re.I):
                    raise
        return {'id': vid, 'number': f'{number}, {fy}', 'total': total}

    def _write(self, vid, fy, event_id, payee, rows, total, actor, notes, apr_number, stamp):
        person = str(payee['id']) if payee.get('id') else None
        with self.db.transaction() as cur:
            cur.execute('SELECT MAX(voucherNumber) AS n FROM expense_vouchers WHERE financialYear = %s', (fy,))
            number = int((cur.fetchone() or {}).get('n') or 0) + 1
            cur.execute('INSERT INTO expense_vouchers (id, voucherNumber, financialYear, voucherSuffix, eventGroupId, aprNumber, payeeType, '
                        'payeePersonId, payeeName, totalAmount, notes, archived, createdAt, updatedAt, createdBy, updatedBy) '
                        'VALUES (%s,%s,%s,0,%s,%s,%s,%s,%s,%s,%s,0,%s,%s,%s,%s)',
                        (vid, number, fy, str(event_id), str(apr_number) if apr_number else None, payee.get('type'), person, payee.get('name'),
                         total, notes, stamp, stamp, actor, actor))
            for i, (n, b) in enumerate(rows):
                cur.execute('INSERT INTO expense_rows (id, expenseVoucherId, payeeType, payeePersonId, amount, expenseCategory, description, '
                            'receiptNumber, currency, archived, createdAt, updatedAt, createdBy, updatedBy) '
                            "VALUES (%s,%s,%s,%s,%s,%s,%s,%s,'INR',0,%s,%s,%s,%s)",
                            (str(uuid.uuid4()), vid, payee.get('type'), person, str(n), b['category'], b.get('description'), b.get('number'),
                             stamp, stamp, actor, actor))
                cur.execute('INSERT INTO expense_voucher_files (id, expenseVoucherId, weight, path, name, title, mimeType, size, createdAt, '
                            'createdBy) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)',
                            (str(uuid.uuid4()), vid, i, f"{FOLDER}/{b['path']}", b.get('name'), (b.get('description') or '')[:250], b.get('mime'),
                             b.get('size'), stamp, actor))
        return number
