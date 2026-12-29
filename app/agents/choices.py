"""What is still to choose on a program (institutions and artists not matched to the directory yet), and the reply to a tap on a
"Which one did you mean?" card. A tap is saved by the app itself; the AI only takes over when nothing is left to choose, or when
there is nothing to tap for what is left. The new portal's assistant works the same way (apr-assistant/tap.ts)."""
from app.skills.core_skills import artist_chip, inst_chip


def _say(lang, texts):
    return texts.get(lang) or texts['en']


def next_choice(ctx) -> bool:
    """Show the card for the next thing to choose: an event's institution first, then an artist. False when there is none to show."""
    d = ctx.draft
    i = next((i for i, e in enumerate(d.d['events']) if not e.get('institution_id') and (e.get('institution_name') or '').strip()), None)
    if i is not None:
        e = d.d['events'][i]
        res = ctx.s.index.search_institutions(e['institution_name'], city=e.get('city'), state=e.get('state'))
        choices = res['campus_choices'] or res['matches'][:5]
        if choices:
            ctx.ui.candidates.append({'kind': 'institution', 'event_index': i, 'query': e['institution_name'], 'allow_add': True,
                                      'title': f"Event {i + 1}: which \"{e['institution_name']}\"?", 'items': [inst_chip(m, i) for m in choices]})
            return True
    todo = d.artists_to_match()
    if not todo:
        return False
    a, at = todo[0]
    matches = ctx.s.index.search_artists(a['name'], a.get('art_form'))['matches']
    shown = ([m for m in matches if m['score'] >= 0.7] or matches[:2])[:5]
    if shown:
        ctx.ui.candidates.append({'kind': 'artist', 'title': f"Which artist is \"{a['name']}\"?", 'role': a['role'], 'event_index': at,
                                  'query': a['name'], 'allow_add': True, 'items': [artist_chip(m, a['role'], at) for m in shown]})
    return bool(shown)


def still_to_choose(draft, lang) -> str:
    names = list(dict.fromkeys(e['institution_name'].strip() for e in draft.d['events']
                               if not e.get('institution_id') and (e.get('institution_name') or '').strip()))
    names += [a['name'] for a, _ in draft.artists_to_match()]
    if not names:
        return ''
    x = ', '.join(names)
    return _say(lang, {'en': f'Still to choose: {x}.', 'hi': f'अभी चुनना बाकी है: {x}।', 'hinglish': f'Abhi chunna baaki hai: {x}.',
                       'mr': f'अजून निवडायचे आहे: {x}.'})


def saved_text(res, lang) -> str:
    """What the tap saved, in one line."""
    sel = res['selected']
    n = sel['name']
    if 'institution_id' in sel:
        w = res['applied_to']
        return _say(lang, {'en': f'{n} is set for {w}.', 'hi': f'{n} तय हो गया ({w})।', 'hinglish': f'{n} set ho gaya ({w}).', 'mr': f'{n} निश्चित झाले ({w}).'})
    main = sel['role'] == 'main'
    text = _say(lang, {
        'en': f"{n} is on the program as {'the main artist' if main else 'an accompanying artist'}.",
        'hi': f"{n} कार्यक्रम में {'मुख्य कलाकार' if main else 'संगतकार'} के रूप में जुड़ गए।",
        'hinglish': f"{n} program mein {'mukhya kalakaar' if main else 'sangatkaar'} ke roop mein jud gaye.",
        'mr': f"{n} कार्यक्रमात {'मुख्य कलाकार' if main else 'साथीदार'} म्हणून जोडले गेले."})
    if res.get('art_form_options'):
        text += f" {n} is listed for {', '.join(res['art_form_options'])}: tell me which applies here."
    return text


def tap_reply(ctx, res, more_on_screen, lang):
    """The reply after a tapped choice is saved, with the next card unless others are still open on the screen. None: the AI carries on."""
    rest = still_to_choose(ctx.draft, lang)
    if not rest:
        return None
    if not (more_on_screen or next_choice(ctx)):
        res['advice'] = f"{res.get('advice') or ''} {rest} Not in the directory: ask whether to add them as new. Do not offer to file before that.".strip()
        return None
    return f'{saved_text(res, lang)}\n\n{rest}'
