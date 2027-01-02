"""What a message itself changes before the assistant answers (the same rules as the portal's state/said.ts and capabilities/switch.ts):

 - a plain date and time in the sentence ("... at IIT Delhi on 12 January 2027 at 6 pm") is kept until the program has an event,
   then fills that event's BLANK date and time. It never changes a value that is there; several dates, a deadline or a question are
   left to the assistant.
 - asking for an APR, or calling a tool that builds or files the program, ends a capability such as the donor report.
"""
import re

from app.core.dates import MONTHS, parse_date, parse_time

MAX_TEXT, MAX_AGE = 1500, 4
_MONTH = '|'.join(re.escape(w) for w in sorted(MONTHS, key=len, reverse=True))
_L = r'[^\W\d_]|[\u0900-\u097f]'                              # a letter or an Indian-script sign
_YEAR = r'(?:[\s,]*\d{4})?'
_DATE = re.compile(
    r'(?<!\d)\d{4}-\d{1,2}-\d{1,2}(?!\d)'
    r'|(?<![\d/.-])\d{1,2}[-/.]\d{1,2}[-/.]\d{2,4}(?![\d/.-])'
    rf'|(?<!\d)\d{{1,2}}(?:st|nd|rd|th)?(?:\s+of)?[\s-]*(?:{_MONTH})(?!{_L}){_YEAR}'
    rf'|(?<!\w)(?:{_MONTH})(?!{_L})\s+\d{{1,2}}(?:st|nd|rd|th)?(?![\d:.]|\s*[ap]\.?m){_YEAR}', re.I)
_MANY_BEFORE = re.compile(r'\d{1,2}(?:st|nd|rd|th)?\s*(?:,|&|-|\u2013|\u2014|to|and|till|until|se|aur|ani|से|और|आणि)\s*$', re.I)
_MANY_AFTER = re.compile(r'^\s*(?:to|till|until|-|\u2013|\u2014|se|से)\s*\d', re.I)
_NOT_THE_DAY = re.compile(r'\b(?:by|before|since|until|till|deadline|due|from|born|dated|after)\b[\s:]*(?:on\s+|the\s+)*$', re.I)
_MER = r'(?:a\.?\s?m\b\.?|p\.?\s?m\b\.?|baje|बजे|वाजता)'
_CLOCK = r'\d{1,2}(?:\s*[:.]\s*\d{2})?'
_TIME = re.compile(rf'(?<![\d:.])(?:{_CLOCK}\s*{_MER}?\s*(?:-|\u2013|\u2014|to|till|until|se|से)\s*)?{_CLOCK}\s*{_MER}'
                   r'|(?<![\d:.])(?:[01]?\d|2[0-3]):[0-5]\d(?![\d:])', re.I)
_PERIOD = re.compile(r'(subah|सुबह|morning|shaam|sham|शाम|evening|dopahar|दोपहर|afternoon|raat|रात|night)', re.I)
_APR_WORD = re.compile(r'\baprs?\b|एपीआर', re.I)
_PROGRAM_WORD = re.compile(
    r'\b(?:programmes?|programs?|concerts?|events?|performances?|recitals?|workshops?|lec-?dems?|lecture|demonstrations?|baithaks?|'
    r'intensives?|circuits?|virasat|posters?|screenings?|karyakram|kaaryakram)\b|कार्यक्रम|कॉन्सर्ट|पोस्टर', re.I)
_OTHER_WORK = re.compile(
    r'\b(?:reports?|letters?|mous?|minutes|mom|press|sandesh|captions?|bios?|bio-?data|profile|bills?|reimburse\w*|vouchers?|reels?|'
    r'e-?mails?|mails?|forms?|registrations?|drive|inbox)\b', re.I)
_ASKS = re.compile(r'^\s*(?:which|what|who|when|where|why|how|is|are|was|were|did|does|do|has|have|can|could|show|list|find|search)\b|\?\s*$', re.I)
_APR_AS_MONTH = re.compile(r'(?<!\w)apr(?!\w)', re.I)


def _about_a_program(t):
    if _ASKS.search(t):
        return False
    apr = bool(_APR_WORD.search(t))
    if _OTHER_WORK.search(t):
        return apr and asks_for_apr(t)           # "bills for the APR of 12 January" is not about a new program
    if apr:
        return True
    return bool(_PROGRAM_WORD.search(t)) or len(t) <= 60


def read_said(text, today=None):
    """{'date', 'start_time'?, 'end_time'?} the sentence plainly says, or None."""
    t = (text or '').strip()
    if not t or len(t) > MAX_TEXT or t.startswith('[') or not _about_a_program(t):
        return None
    # "APR 12-01-2027": the word APR is the request here, not April (April keeps its number in front: "12 Apr")
    t = _APR_AS_MONTH.sub(lambda m: m[0] if re.search(r'\d\s*(?:st|nd|rd|th)?[\s-]*$', t[:m.start()], re.I) else '   ', t)
    found = []
    for m in _DATE.finditer(t):
        if _MANY_BEFORE.search(t[:m.start()]) or _MANY_AFTER.search(t[m.end():]) or _NOT_THE_DAY.search(t[:m.start()]):
            return None
        d = parse_date(m[0], today)
        if d:
            found.append((d.iso, m.start(), m.end()))
    if len({f[0] for f in found}) != 1:
        return None
    said, rest = {'date': found[0][0]}, t
    for _, a, b in reversed(found):
        rest = rest[:a] + ' ' + rest[b:]
    times = [m[0] for m in _TIME.finditer(rest)]
    if len(times) == 1:
        period = _PERIOD.search(rest)
        p = parse_time(f"{times[0]} {period[0] if period else ''}".strip())
        if p:
            said['start_time'] = p['start']
            if p['end']:
                said['end_time'] = p['end']
    return said


def fill_said(state):
    """Put what was said into the only event of the draft, where it is blank, and forget it. With no event yet it waits."""
    said, evs = state.said, state.draft.d['events']
    if not said or not evs:
        return
    state.said = None
    if len(evs) > 1:
        return
    ev, fields = evs[0], {}
    if not ev.get('date'):
        fields['date'] = said['date']
    if ev.get('date') in (None, '', said['date']) and not ev.get('start_time') and said.get('start_time'):
        fields['start_time'] = said['start_time']
        if said.get('end_time') and not ev.get('end_time'):
            fields['end_time'] = said['end_time']
    if fields:
        state.draft.update_event(0, fields)


def said_text(state):
    s = getattr(state, 'said', None)
    if not s:
        return ''
    time = f", {s['start_time']}" + (f" to {s['end_time']}" if s.get('end_time') else '') if s.get('start_time') else ''
    return (f"\nSAID BY THE COORDINATOR, not in the draft yet: date {s['date']}{time}. Do not ask for it again; it goes into the event "
            'as soon as there is one.')


# ── going back to APR work ───────────────────────────────────────────────────
APR = 'apr'
APR_WORK_TOOLS = {'update_program', 'add_events', 'update_event', 'remove_event', 'review_program', 'create_apr', 'preview_apr_pdf', 'batch_file'}
_WANTS_APR = re.compile(
    r'\b(?:file|filing|submit|create|make|prepare|start|open|raise|fill|begin|book)\b[^.?!\n]{0,40}\baprs?\b'
    r'|\b(?:new|another|next)\s+aprs?\b|\baprs?\b\s+(?:for|banana|banani|banao|file|bhar|daal|karna|karni)'
    r'|(?:एपीआर|APR)\s*(?:बना|भर|फ़?ाइल|दाखिल|करा|तयार)', re.I)
_NOT_NOW = re.compile(r"\b(?:don'?t|do not|without|not|before|after|once|already|was|were)\b[^.?!\n]{0,25}\baprs?\b", re.I)
_QUESTION = re.compile(r'^\s*(?:which|what|who|when|where|why|how|is|are|was|were|did|does|do|has|have|show|list|find)\b', re.I)


def asks_for_apr(text):
    """"File an APR for ...": a plain request to make one, not a question about APRs nor a mention in passing."""
    t = (text or '').strip()
    return bool(t) and len(t) <= MAX_TEXT and not t.startswith('[') and not _QUESTION.search(t) and not _NOT_NOW.search(t) \
        and bool(_WANTS_APR.search(t))


def _apr_or_none(services):
    return APR if services.setting(f'capabilities.{APR}.enabled', True) else None


def leave_finished_capability(services, state, tool_name):
    """A tool that builds or files the program ends the capability in use, unless that capability lists the tool as its own."""
    active = getattr(state, 'capability', None)
    if not active or active == APR or tool_name not in APR_WORK_TOOLS:
        return
    lib = getattr(services, 'library', None)
    it = lib.get(active) if lib else None
    if not it or tool_name not in it['tools']:
        state.capability = _apr_or_none(services)


def on_message(services, state, text, today=None):
    said = read_said(text, today)
    if said:
        state.said = said
        fill_said(state)
    elif state.said:
        age = state.said.get('age', 0) + 1
        state.said = dict(state.said, age=age) if age < MAX_AGE else None
    if getattr(state, 'capability', None) not in (None, APR) and asks_for_apr(text):
        state.capability = _apr_or_none(services)
