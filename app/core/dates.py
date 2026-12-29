"""
Dates and times the way coordinators actually say them (reviewer comment DC1).

Accepts 15-10-2026, 15/10/26, 15 Oct 2026, October 15th, "next Friday", "kal",
"१५ अक्टूबर" and more. Always returns ISO for storage plus an unambiguous read-back
("15 Oct 2026 (Thu)"). Numeric dates are read day-first, as is usual in India.
"""
import re
from dataclasses import dataclass, asdict
from datetime import date, datetime, timedelta
from typing import Optional

_MONTH_WORDS = {
    1: ['jan', 'january', 'janvari', 'जनवरी'], 2: ['feb', 'february', 'farvari', 'फरवरी', 'फ़रवरी'],
    3: ['mar', 'march', 'मार्च'], 4: ['apr', 'april', 'अप्रैल', 'एप्रिल'], 5: ['may', 'मई'],
    6: ['jun', 'june', 'जून'], 7: ['jul', 'july', 'जुलाई', 'जुलै'], 8: ['aug', 'august', 'अगस्त', 'ऑगस्ट'],
    9: ['sep', 'sept', 'september', 'सितंबर', 'सितम्बर', 'सप्टेंबर'],
    10: ['oct', 'october', 'अक्टूबर', 'अक्तूबर', 'ऑक्टोबर'],
    11: ['nov', 'november', 'नवंबर', 'नवम्बर', 'नोव्हेंबर'], 12: ['dec', 'december', 'दिसंबर', 'दिसम्बर', 'डिसेंबर'],
}
MONTHS = {w: m for m, ws in _MONTH_WORDS.items() for w in ws}
_MONTH_RE = '|'.join(sorted((re.escape(w) for w in MONTHS), key=len, reverse=True))
_WD_WORDS = {
    0: ['monday', 'mon', 'somvar', 'somwar', 'सोमवार'], 1: ['tuesday', 'tue', 'tues', 'mangalvar', 'mangalwar', 'मंगलवार'],
    2: ['wednesday', 'wed', 'budhvar', 'budhwar', 'बुधवार'],
    3: ['thursday', 'thu', 'thur', 'thurs', 'guruvar', 'guruwar', 'गुरुवार', 'बृहस्पतिवार'],
    4: ['friday', 'fri', 'shukravar', 'shukrawar', 'शुक्रवार'], 5: ['saturday', 'sat', 'shanivar', 'shaniwar', 'शनिवार'],
    6: ['sunday', 'sun', 'ravivar', 'raviwar', 'itvar', 'itwar', 'रविवार', 'इतवार'],
}
WEEKDAYS = {w: d for d, ws in _WD_WORDS.items() for w in ws}
_TODAY = {'today', 'aaj', 'आज', 'tonight'}
_TOMORROW = {'tomorrow', 'tmrw', 'tmr', 'kal', 'कल'}
_DAY_AFTER = {'parso', 'parson', 'परसों', 'परसो'}
_NEXT = {'next', 'agle', 'agla', 'अगले', 'अगला'}
_LAST = {'last', 'pichhle', 'pichle', 'पिछले', 'previous'}
_DEV_DIGITS = str.maketrans('०१२३४५६७८९', '0123456789')


@dataclass
class ParsedDate:
    iso: str
    display: str
    ambiguous: bool = False
    note: str = ''

    def to_dict(self):
        return asdict(self)


def display_date(d) -> str:
    d = _as_date(d)
    return f"{d.day} {d.strftime('%b %Y (%a)')}" if d else ''


def format_date(value, fmt: str = '%d-%b-%Y') -> str:
    d = _as_date(value)
    return d.strftime(fmt) if d else (str(value) if value else '')


def _as_date(value) -> Optional[date]:
    if value is None or value == '':
        return None
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    try:
        return datetime.strptime(str(value).strip()[:10], '%Y-%m-%d').date()
    except ValueError:
        return None


def _result(d: date, ambiguous=False, note='') -> ParsedDate:
    return ParsedDate(d.isoformat(), display_date(d), ambiguous, note)


def _make(y, m, d, today, ambiguous=False, note=''):
    if y is None:
        best = None
        for yy in (today.year - 1, today.year, today.year + 1):
            try:
                cand = date(yy, m, d)
            except ValueError:
                continue
            key = (abs((cand - today).days), cand < today)
            if best is None or key < best[0]:
                best = (key, cand)
        return _result(best[1], ambiguous, note) if best else None
    try:
        return _result(date(y, m, d), ambiguous, note)
    except ValueError:
        return None


def _year(s):
    if not s:
        return None
    y = int(s)
    return y + 2000 if y < 100 else y


def _prep(text: str) -> str:
    s = str(text).strip().lower().translate(_DEV_DIGITS)
    s = re.sub(r'(\d+)\s*(st|nd|rd|th)\b', r'\1', s)
    s = re.sub(r'(\d)\s+of\s+', r'\1 ', s)
    s = s.replace(',', ' ')
    return re.sub(r'\s+', ' ', s).strip()


def _relative(s: str, today: date) -> Optional[ParsedDate]:
    toks = s.split()
    padded = f' {s} '
    if ' day after tomorrow ' in padded:
        return _result(today + timedelta(days=2))
    if any(t in _DAY_AFTER for t in toks):
        return _result(today + timedelta(days=2), True, 'परसों/parso can also mean the day before yesterday.')
    if ' day before yesterday ' in padded:
        return _result(today - timedelta(days=2))
    if any(t in _TODAY for t in toks):
        return _result(today)
    if 'yesterday' in toks:
        return _result(today - timedelta(days=1))
    if any(t in _TOMORROW for t in toks):
        amb = any(t in ('kal', 'कल') for t in toks)
        return _result(today + timedelta(days=1), amb, 'कल/kal can also mean yesterday.' if amb else '')
    m = re.search(r'(?:in|after)\s+(\d{1,3})\s+days?', s) or \
        re.search(r'(\d{1,3})\s+(?:din|दिन)\s+(?:baad|bad|बाद)', s)
    if m:
        return _result(today + timedelta(days=int(m.group(1))))
    if re.search(r'\d', s):
        return None
    for i, t in enumerate(toks):
        if t in WEEKDAYS:
            wd, mod = WEEKDAYS[t], (toks[i - 1] if i else '')
            delta = (wd - today.weekday()) % 7
            if mod in _LAST:
                return _result(today - timedelta(days=(7 - delta) % 7 or 7))
            if mod in _NEXT:
                delta = delta or 7
                nxt = today + timedelta(days=delta)
                return _result(nxt, True, f'Taken as the coming one; the following week would be {display_date(nxt + timedelta(days=7))}.')
            return _result(today + timedelta(days=delta))
    return None


def parse_date(text, today: Optional[date] = None) -> Optional[ParsedDate]:
    if text is None or text == '':
        return None
    if isinstance(text, (date, datetime)):
        return _result(_as_date(text))
    today = today or date.today()
    s = _prep(text)
    rel = _relative(s, today)
    if rel:
        return rel
    m = re.search(r'(?<!\d)(\d{4})[-/.](\d{1,2})[-/.](\d{1,2})(?!\d)', s)
    if m:
        return _make(int(m[1]), int(m[2]), int(m[3]), today)
    m = re.search(r'(?<!\d)(\d{1,2})[-/.](\d{1,2})[-/.](\d{2,4})(?!\d)', s)
    if m:
        d, mo, y = int(m[1]), int(m[2]), _year(m[3])
        note = ''
        if mo > 12 and d <= 12:
            d, mo, note = mo, d, 'Read as month/day because the second number is above 12.'
        amb = d <= 12 and mo <= 12 and d != mo
        return _make(y, mo, d, today, amb, note or ('Read day-first (Indian style).' if amb else ''))
    yr = r'(?:\s*[-/ .]?\s*(\d{4}|\d{2}(?![\d:.]|\s*[ap]\.?m)))?'
    m = re.search(rf'(?<!\d)(\d{{1,2}})\s*[-/ .]?\s*({_MONTH_RE})(?![a-z])\.?' + yr, s)
    if m:
        return _make(_year(m[3]), MONTHS[m[2]], int(m[1]), today)
    m = re.search(rf'(?<![a-z])({_MONTH_RE})(?![a-z])\.?\s*[-/ ]?\s*(\d{{1,2}})(?!\d)(?:\s*[-/ ]?\s*(\d{{4}}))?', s)
    if m:
        return _make(_year(m[3]), MONTHS[m[1]], int(m[2]), today)
    m = re.search(r'(?<!\d)(\d{1,2})[-/.](\d{1,2})(?![-/.\d])', s)
    if m:
        d, mo = int(m[1]), int(m[2])
        if mo > 12 and d <= 12:
            d, mo = mo, d
        return _make(None, mo, d, today, d <= 12 and mo <= 12 and d != mo, 'Read day-first (Indian style).')
    return None


# ── Times ────────────────────────────────────────────────────────────────────
_T = r'(\d{1,2})(?:\s*[:.]\s*(\d{2}))?\s*(a\.?\s?m\.?|p\.?\s?m\.?|hrs|baje|बजे)?'
_AM_WORDS = ('subah', 'सुबह', 'morning')
_PM_WORDS = ('shaam', 'sham', 'शाम', 'evening', 'dopahar', 'दोपहर', 'afternoon')
_NIGHT_WORDS = ('raat', 'रात', 'night')          # "raat 9" is 9 pm, but "raat 2" and "12 midnight" are early morning


def _mer(tok):
    if not tok:
        return None
    t = tok.replace('.', '').replace(' ', '')
    return 'am' if t.startswith('a') else 'pm' if t.startswith('p') else None


def _to24(h, mi, mer, period):
    h, mi = int(h), int(mi or 0)
    if h > 23 or mi > 59:
        return None
    amb = False
    if mer is None and period == 'night':
        period = 'am' if h == 12 or h < 5 else 'pm'
    mer = mer or period
    if mer == 'pm' and h < 12:
        h += 12
    elif mer == 'am' and h == 12:
        h = 0
    elif mer is None and 1 <= h <= 11:
        amb = True
        if h <= 6:
            h += 12
    return h, mi, amb


def _minutes(hhmm) -> Optional[int]:
    try:
        h, mi = str(hhmm).split(':')[:2]
        return int(h) * 60 + int(mi)
    except ValueError:
        return None


def _nearest(h, mi, other, after):
    """The clock time h:mi, printed without am or pm, as the first one after `other` (a start), or the last one before it (an end)."""
    base = (int(h) % 12) * 60 + int(mi or 0)
    best = min((base, base + 720), key=lambda x: ((x - other if after else other - x) - 1) % 1440)
    return best // 60, best % 60


def _open(h, mer, period):
    return mer is None and period is None and 1 <= int(h) <= 12


def format_time(hhmm, style: str = '12h') -> str:
    if not hhmm:
        return ''
    try:
        t = datetime.strptime(str(hhmm)[:5], '%H:%M')
    except ValueError:
        return str(hhmm)
    if style == '24h':
        return t.strftime('%H:%M')
    return t.strftime('%I:%M %p').lstrip('0').lower()


def _period(s):
    return next((p for p, words in (('am', _AM_WORDS), ('pm', _PM_WORDS), ('night', _NIGHT_WORDS)) if any(w in s for w in words)), None)


def _span(t1, t2, p1, p2):
    """Two (hour, minute, am/pm) readings that belong together: the one that says am or pm settles the one that does not.
    "11 to 1 am" starts at 11 pm, "7 pm to 1" ends at 1 am, "6 to 8" ends at 8 pm."""
    b = _to24(*t2, p2)
    if t2[2] and _open(t1[0], t1[2], p1) and b:
        a = (*_nearest(t1[0], t1[1], b[0] * 60 + b[1], after=False), False) if int(t1[1] or 0) <= 59 else None
    else:
        a = _to24(*t1, p1)
    if a and b and _open(t2[0], t2[2], p2):
        b = (*_nearest(t2[0], t2[1], a[0] * 60 + a[1], after=True), b[2])
    return a, b


def _hhmm(t):
    return f'{t[0]:02d}:{t[1]:02d}'


def parse_time(text) -> Optional[dict]:
    if not text:
        return None
    s = _prep(text)
    period = _period(s)
    m = re.search(_T + r'\s*(?:-|\u2013|\u2014|to|till|until|se|से)\s*' + _T, s)
    if m:
        # A word such as "evening" or "raat" says when it starts; the end is then simply the next such time.
        a, b = _span((m[1], m[2], _mer(m[3])), (m[4], m[5], _mer(m[6])), period, None)
        if a and b:
            start, end = _hhmm(a), _hhmm(b)
            return {'start': start, 'end': end, 'ambiguous': a[2] or (b[2] and period is None),
                    'display': f'{format_time(start)} \u2013 {format_time(end)}'}
    m = re.search(_T, s)
    if m:
        a = _to24(m[1], m[2], _mer(m[3]), period)
        if a:
            start = _hhmm(a)
            return {'start': start, 'end': None, 'ambiguous': a[2], 'display': format_time(start)}
    return None


def parse_times(start, end, known_start=None, known_end=None) -> tuple:
    """A start and an end given as two values, read together: (start, end), each as parse_time gives it or None.
    `known_start` and `known_end` are the HH:MM times on record. One of them sent back unchanged stays exactly as it is
    ("02:00" is 2 am), and an end given alone is read as the first such time after the start on record."""
    start = format_time(known_start) if start and str(start) == known_start else start
    end = format_time(known_end) if end and str(end) == known_end else end
    a, b = parse_time(start), parse_time(end)
    if not b or b['end'] or (a and a['end']):
        return a, b
    s1, s2 = _prep(start) if a else None, _prep(end)
    m2, p2 = re.search(_T, s2), _period(s2)
    t2 = (m2[1], m2[2], _mer(m2[3]))
    if a:
        m1 = re.search(_T, s1)
        x, y = _span((m1[1], m1[2], _mer(m1[3])), t2, _period(s1), p2)
        a = dict(a, start=_hhmm(x), ambiguous=x[2], display=format_time(_hhmm(x)))
        b = dict(b, start=_hhmm(y), display=format_time(_hhmm(y)))
    elif _open(t2[0], t2[2], p2) and _minutes(known_start) is not None:
        t = _hhmm(_nearest(t2[0], t2[1], _minutes(known_start), after=True))
        b = dict(b, start=t, display=format_time(t))
    return a, b


def _poster_date(raw, near, today, year=None) -> tuple:
    """(date, was its year printed with it). A date without a year takes the poster's `year` ("2026", or a season such as
    "2026-27", April to March); when the poster has none, it is the date closest to `near` (another date on it), else to today."""
    s = ' '.join(w for w in str(raw or '').replace(',', ' ').split() if w.lower().strip('.()') not in WEEKDAYS)
    a, b = parse_date(s, date(2001, 7, 1)), parse_date(s, date(2011, 7, 1))
    if not (a and b and a.iso[:4] != b.iso[:4]):
        return parse_date(s, today), True
    y = re.search(r'(?<!\d)(20\d\d)(?:\s*[-/\u2013]\s*(?:20)?(\d\d)(?!\d))?', str(year or ''))
    if not y:
        return parse_date(s, near or today), False
    yy = int(y[1]) + (int(y[1]) % 100 + 1 == int(y[2] or -1) and int(a.iso[5:7]) < 4)
    d = parse_date(f'{yy}{a.iso[4:]}')
    if d and near and (near - date.fromisoformat(d.iso)).days > 180:         # 30 December, then 2 January
        d = parse_date(f'{yy + 1}{a.iso[4:]}')
    return d, False


def _year_note(day: ParsedDate, weekday) -> str:
    note = f'The poster prints no year: read as {day.iso[:4]}, the closest to today. Check the year.'
    wd = next((WEEKDAYS[w] for w in re.split(r'[\s,.()/-]+', str(weekday or '').lower()) if w in WEEKDAYS), None)
    d = date.fromisoformat(day.iso)
    if wd is None or d.weekday() == wd:
        return note
    says, is_ = _WD_WORDS[wd][0].capitalize(), _WD_WORDS[d.weekday()][0].capitalize()
    note += f' The poster says {says}, but {d.day} {d.strftime("%b %Y")} is a {is_}'
    for y in (d.year - 1, d.year + 1):
        other = parse_date(f'{y}-{d.month}-{d.day}')
        if other and date.fromisoformat(other.iso).weekday() == wd:
            return note + f'; it is a {says} in {y}.'
    return note + '.'


def poster_sessions(events, today: Optional[date] = None, year=None) -> list:
    """The dates and times of a poster's sessions, in the order printed: [{date, end_date, start, end, moved, notes}], HH:MM and ISO.
    `year` is the one printed elsewhere on the poster, such as in its title. When it prints none, its first date is the one
    closest to today, and its other dates are the ones closest to that.
    An overnight programme is printed under the evening's date, so a session that starts after midnight and follows that
    evening's sessions belongs to the next calendar day. `notes` says what was assumed, for the coordinator to check."""
    out, prev, today = [], None, today or date.today()
    printed = (_poster_date(e.get(k), None, today) for e in events or [] for k in ('date', 'end_date'))
    near = next((date.fromisoformat(d.iso) for d, has_year in printed if d and has_year), None)
    guessed = near is None and not re.search(r'(?<!\d)20\d\d', str(year or ''))          # no year anywhere on the poster
    for e in events or []:
        (day, _), (st, en) = _poster_date(e.get('date'), near, today, year), parse_times(e.get('start_time'), e.get('end_time'))
        near = near or (date.fromisoformat(day.iso) if day else None)
        last = _poster_date(e.get('end_date'), date.fromisoformat(day.iso) if day else near, today)[0]
        start, end = (st or {}).get('start'), en['start'] if en else (st or {}).get('end')
        m, place, notes, moved = _minutes(start) if start else None, str(e.get('institution') or '').strip().lower(), [], False
        for raw, t in ((e.get('start_time'), st), (e.get('end_time'), en)):
            if t and t['ambiguous']:
                notes.append(f'The time {str(raw).strip()} has no am or pm on the poster: read as {t["display"]}, check it.')
        if day and guessed:
            notes.append(_year_note(day, f"{e.get('weekday') or ''} {e.get('date')}"))
        iso, night = day.iso if day else None, False
        if day and m is not None and not (e.get('end_date') and str(e['end_date']) != str(e.get('date'))):
            if prev and prev['day'] == iso and (not place or not prev['place'] or place == prev['place']):
                moved = (m < 4 * 60 and prev['m'] >= 17 * 60) or (prev['moved'] and prev['m'] <= m < 6 * 60)
            if moved:
                iso = (date.fromisoformat(iso) + timedelta(days=1)).isoformat()
                notes.append(f'The {format_time(start)} session is printed with the evening of {day.display}, so it is on '
                             f'{display_date(iso)}: check the date.')
            elif m < 4 * 60 and prev and prev['day'] and (prev['night'] and prev['day'] == iso or prev['m'] >= 17 * 60 and
                                                          date.fromisoformat(iso) - date.fromisoformat(prev['day']) == timedelta(days=1)):
                night = True                                  # the poster itself prints the new day after midnight
            elif m < 4 * 60:
                notes.append(f'This session starts at {format_time(start)} on {day.display}: check that the poster does not mean the night after.')
        prev = {'day': day.iso if day else None, 'm': -1 if m is None else m, 'place': place, 'moved': moved, 'night': night}
        out.append({'date': iso, 'end_date': last.iso if last else None, 'start': start, 'end': end, 'moved': moved, 'notes': notes})
    return out


def time_range_display(start, end=None, style='12h') -> str:
    if not start:
        return ''
    return format_time(start, style) + (f' - {format_time(end, style)}' if end else '')
