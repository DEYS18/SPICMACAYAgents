"""
What the coordinator asked for comes first.

Most conversations are about an APR, and nothing here changes that. But when a coordinator opens with something else (make a
poster, send a Request for Payment, send the pre-event guidelines) the assistant collects the details the same friendly way,
hands over exactly that first, and only then offers the rest, one question at a time:

    what was asked  ->  the APR  ->  the pre-event guidelines (programme still ahead)  ->  the Request for Payment

The order the coordinator asked in is kept in draft['asked'], and offers they declined in draft['skipped'] (see
ProgramDraft.set_recipe / skip_output). When the first thing asked for is the APR, or nothing is recorded, plan() returns None
and the assistant behaves exactly as before.
"""
from datetime import date

from app.core import dates as dt

LABEL = {'apr': 'the Artist Payment Request (APR)', 'poster': 'the poster', 'payment_request': 'the Request for Payment',
         'guidelines': 'the pre-event guidelines'}
SKILL = {'apr': 'apr', 'poster': 'posters', 'payment_request': 'payment_requests', 'guidelines': 'guidelines'}
OFFER_ORDER = ('apr', 'guidelines', 'payment_request')

ACTION = {
    'poster': "call generate_poster (it asks for the main artist's photo when none is on file) and hand the poster over",
    'payment_request': 'call prepare_payment_requests (the amounts are the contributions in the draft) and show the preview; '
                       'send only after a clear yes, with send_prepared_emails',
    'guidelines': 'call prepare_guidelines and show the preview; send only after a clear yes, with send_prepared_emails',
}


def future_events(draft):
    today = date.today()
    return [e for e in draft.d['events'] if (dt._as_date(e.get('date')) or date.min) > today]


def delivered(draft, key):
    out = draft.d.get('outputs') or {}
    if key == 'apr':
        return bool(out.get('apr'))
    if key == 'poster':
        return bool(out.get('posters'))
    if any(e.get('category') == key and e.get('ok') for e in out.get('emails') or []):
        return True
    return key == 'payment_request' and bool(out.get('rfp_pdfs'))


def _need(severity, message):
    return {'severity': severity, 'message': message}


def _event_needs(draft, key):
    evs, out = draft.d['events'], []
    if not evs:
        return [_need('required', 'Date and institution' + ('' if key == 'guidelines' else ' of the programme'))]
    for i, e in enumerate(evs, 1):
        label = f'event {i}' if len(evs) > 1 else 'the programme'
        if not e.get('date'):
            out.append(_need('required', f'Date for {label}'))
        if not e.get('institution_name'):
            out.append(_need('required', f'Institution for {label}'))
        elif not e.get('institution_id'):
            out.append(_need('required', f'Pick the matching institution for "{e["institution_name"]}" ({label}) or add it to the directory'))
        if key == 'payment_request' and e.get('contribution') in (None, '', 0):
            out.append(_need('required', f'Contribution amount for {label} (or NIL)'))
    return out


def _poster_needs(draft):
    d, evs, out = draft.d, draft.d['events'], []
    has_main = (all(any(a.get('role') == 'main' for a in draft.effective_artists(e)) for e in evs) if evs
                else any(a.get('role') == 'main' for a in draft.all_artists()))
    if not has_main:
        out.append(_need('required', 'Main artist'))
    if not d.get('module') and (not evs or any(not e.get('module') for e in evs)):
        out.append(_need('required', 'Module (for example Full Concert, Lecture Demonstration or Workshops)'))
    if evs and not (evs[0].get('start_time') or d.get('start_time')):
        out.append(_need('optional', 'Start time (printed on the poster)'))
    return out


def needs(draft, key):
    """What is still missing for one output, as [{'severity', 'message'}]. For the APR it is the usual list."""
    if key == 'apr':
        return [_need(i['severity'], i['message']) for i in draft.issues()]
    out = _event_needs(draft, key)
    if key == 'poster':
        out += _poster_needs(draft)
    if key == 'guidelines' and draft.d['events'] and not future_events(draft):
        out.append(_need('required', 'A programme date still ahead: the guidelines are only for upcoming programmes'))
    return out


def plan(services, draft):
    """None while the usual APR conversation applies, else {'stage': 'deliver'|'offer'|'finished', 'output': ..., ...}."""
    d = draft.d
    asked = list(d.get('asked') or [])
    if not asked or asked[0] == 'apr':
        return None
    skipped = set(d.get('skipped') or [])
    queue = [k for k in asked if k != 'apr'] + (['apr'] if 'apr' in asked else [])
    for k in queue:
        if not delivered(draft, k):
            return {'stage': 'deliver', 'output': k, 'queue': queue, 'needs': needs(draft, k)}
    for k in OFFER_ORDER:
        if k in queue or k in skipped or delivered(draft, k):
            continue
        if not services.registry.enabled(SKILL[k], services):
            continue
        if k == 'guidelines' and not future_events(draft):
            continue
        return {'stage': 'offer', 'output': k, 'queue': queue}
    return {'stage': 'finished', 'queue': queue}


def apr_on_hold(draft):
    """True while the coordinator asked for something else first and has not yet said yes to the APR."""
    asked = draft.d.get('asked') or []
    return bool(asked) and asked[0] != 'apr' and 'apr' not in asked


def offer_question(draft, key):
    if key == 'guidelines':
        ev = (future_events(draft) or [{}])[0]
        where = ev.get('institution_name') or 'the institution'
        when = ev.get('date_display') or ''
        return f"The programme is still ahead{' (' + when + ')' if when else ''}: shall I email the pre-event guidelines to {where}?"
    return {'apr': 'Should I also file the Artist Payment Request (APR) for this programme?',
            'payment_request': 'Shall I also send the institution the Request for Payment?'}[key]


YES = {'apr': 'call set_outputs with apr=true and carry on with the APR (the details are already in the draft: ask only for what '
              'is missing, then review_program)',
       'guidelines': 'call set_outputs with guidelines=true, then prepare_guidelines and show the preview',
       'payment_request': 'call set_outputs with payment_request=true, then prepare_payment_requests (ask for any contribution '
                          'still missing) and show the preview'}


def _deliver_text(pl):
    k = pl['output']
    if k == 'apr':
        return ["- They have said yes to the APR. File it the usual way now: ask only for what is still missing (the list above), "
                "then review_program, and create_apr after a clear yes."]
    return [f"- Give them {LABEL[k]} first. Collect the details the usual friendly way, in the same flow, but ask only what "
            f"{LABEL[k]} needs (the list above).",
            f"- Do NOT mention or start the APR, and do NOT call review_program or create_apr, until {LABEL[k]} has been given: "
            "the APR is offered afterwards.",
            f"- As soon as those details are in, {ACTION[k]}.",
            "- Then say what you have made, in a sentence."]


def _offer_text(draft, pl):
    k = pl['output']
    return ["- What they asked for is done. Now ask exactly one thing, once, in one short friendly sentence in their language: "
            f"\"{offer_question(draft, k)}\"",
            f"- Yes: {YES[k]}.",
            f"- No, or not now: call skip_output with output=\"{k}\"; the next offer follows on its own.",
            "- Ask nothing else in this message, and never push."]


def prompt_text(draft, pl):
    """The block appended to the system prompt while the plan applies."""
    if not pl:
        return ''
    done = ', '.join(LABEL[k] for k in pl['queue'] if delivered(draft, k) and k != 'apr') or 'nothing yet'
    asked = ' and then '.join(LABEL[k] for k in pl['queue'])
    out = ['', f"WHAT TO DELIVER FIRST (the coordinator asked for {asked}; delivered so far: {done}):"]
    if pl['stage'] == 'deliver':
        out += _deliver_text(pl)
    elif pl['stage'] == 'offer':
        out += _offer_text(draft, pl)
    else:
        out.append("- Everything asked for is done. Offer nothing more; answer anything else they ask.")
    return '\n'.join(out) + '\n'
