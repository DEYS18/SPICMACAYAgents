"""
The SPIC MACAY artist profile poster (12 x 18 in), drawn in code from text and photos the assistant has prepared.

The layout is the standing profile-poster format: yellow sheet and panel, red rounded frame, the Society's name in the top band and
the core purpose in the bottom band, logo, artist's name, one rounded strip of photos with the heads level, two sections (the artist,
then the art form) as points separated by a round dot, and the footer. Nothing here calls an AI: the same input always gives the same
poster. All measures are in units of a 1152 x 1728 sheet.
"""
import io
import os
import re

from PIL import Image, ImageDraw, ImageFont, ImageOps

W, H = 1152, 1728
TOP = 'SOCIETY FOR THE PROMOTION OF INDIAN CLASSICAL MUSIC AND CULTURE AMONGST YOUTH'
BOTTOM = 'HAVE EVERY CHILD EXPERIENCE THE INSPIRATION AND MYSTICISM EMBODIED IN INDIAN AND WORLD HERITAGE'
WEB, MAIL = 'www.spicmacay.org', 'info@spicmacay.com'
YELLOW, RED, INK, WHITE = '#fff200', '#da2128', '#231f20', '#ffffff'
STRIP = (48, 434, 1056, 550)                    # x, y, width, height of the photo strip
TEXT_X, TEXT_W, TEXT_END = 96, 960, H - 158
LEADING, SECTION_GAP = 1.153, 18
MAX_SIZE, MIN_SIZE = 34.0, 19.0                 # below 19 the text is too small to read on a wall
MAX_PHOTOS = 3
DOT = '\u25cf'                                  # drawn as a circle: the text font has no such letter
_STATIC = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'static')
_FONTS = {'bold': 'Cabin_700Bold.ttf', 'text': 'Cabin_500Medium.ttf', 'name': 'LibreBaskerville_700Bold.ttf', 'band': 'Tinos_700Bold.ttf'}


class PosterError(ValueError):
    """Something the coordinator can put right; the message says what."""


def _font(kind, size):
    return ImageFont.truetype(os.path.join(_STATIC, 'fonts', 'profile_poster', _FONTS[kind]), size)


def _cmap():
    if not hasattr(_cmap, 'chars'):
        try:
            from fontTools.ttLib import TTFont
            _cmap.chars = set(TTFont(os.path.join(_STATIC, 'fonts', 'profile_poster', _FONTS['text'])).getBestCmap())
        except Exception:
            _cmap.chars = None
    return _cmap.chars


def missing_characters(text):
    """Characters the format's fonts cannot print (Indian scripts for now): a short sample, or ''."""
    chars = _cmap()
    bad = [c for c in text if not c.isspace() and c != DOT and (ord(c) not in chars if chars else ord(c) > 0x2122)]
    return ''.join(dict.fromkeys(bad))[:12]


def tidy(text):
    """House punctuation: points separated by one dot, '&' for a standing 'and', no doubled dots or stray line breaks."""
    t = re.sub(r'\s*[\r\n]+\s*(?:[-*\u2022\u25cf]\s*)?', ' \u25cf ', (text or '').strip())
    t = re.sub(r'^\s*[-*]\s+', '', t)
    t = re.sub(r'\s*[\u2022\u25cf]\s*', ' \u25cf ', t)
    t = re.sub(r'(?:\s*\u25cf\s*){2,}', ' \u25cf ', t)
    t = re.sub(r'(?<= )and(?= )', '&', t)
    t = re.sub(r'\.\s*(?=\u25cf)', ' ', t)
    return re.sub(r'\s+', ' ', t).strip(' \u25cf').strip()


# Remarks about the work, which must never be printed (the same list as the portal's poster/profile.ts).
_REMARKS = [re.compile(p, re.I) for p in (
    r'\bto[- ]check\b|\bto be (?:re-?)?(?:checked|confirmed|verified|added)\b',
    r'\b(?:should|must|needs? to|please|kindly|may)\s+(?:be\s+)?(?:re-?)?(?:check|verif|confirm)',
    r"\b(?:not|never|n't)\s+(?:been\s+)?(?:stated|specified|mentioned|provided|supplied|documented)\b",
    r'\b(?:no|without)\s+(?:further|more|other|additional)\s+(?:details?|information)\b|\bfurther details\b',
    r'\b(?:the|this|supplied|provided|given|available|source|poster)\s+(?:poster\s+|source\s+)?(?:material|bio-?data|source text|document)s?\b',
    r'\bknowledgeable reader\b|\bbefore (?:circulat|printing|publication)',
    r'\bplaceholder\b|\bTBC\b|\bTBD\b|\blorem ipsum\b|\[[^\]]*\]',
    r'\bart-form (?:section|details?)\b|\bthis (?:section|poster|text)\b')]
MIN_TEXT, MIN_POINTS = 300, 3


def text_problems(section, text, final=False, can_be_final=True):
    """What is wrong with a section's text before it is drawn; the texts are printed exactly as written.
    can_be_final: the material may have nothing more to give (not so for an art form, which general knowledge can fill)."""
    points = [re.sub(r'^\s*[-*]\s+', '', p).strip() for p in re.split(r'[\r\n\u2022\u25cf]+', text or '')]
    points = [p for p in points if p]
    out, remarks = [], [p for p in points if any(r.search(p) for r in _REMARKS)]
    if remarks:
        out.append(f'{section}: These are remarks about the work, not text for the poster. Take them out and put the doubt in to_check: '
                   + '; '.join(f'"{r[:140]}"' for r in remarks))
    length = len(' \u25cf '.join(points))
    if len(points) < MIN_POINTS and length > 160:
        out.append(f'{section}: Write it as short points, each on one fact, separated by " \u25cf ".')
    if length < MIN_TEXT and not final:
        out.append(f'{section}: Only {length} characters: aim for 550 to 900. ' + (
            'Add more from the material. Only if there is truly nothing more, call again with short_text_is_final = true.' if can_be_final else
            'This section is about the art form: add well-established general knowledge, and list it in to_check.'))
    return out


def _lines(title, text, size):
    bold, norm, gap = _font('bold', size), _font('text', size), size * .24
    words = [(w, True) for w in title.split()] + ([('\u25cf', False)] if title and text else []) + [(w, False) for w in text.split()]
    out, line, width = [], [], 0.0
    for w, b in words:
        m = size * .6 if w == DOT else (bold if b else norm).getlength(w)
        if line and width + gap + m > TEXT_W:
            out.append((line, width, False))
            line, width = [], 0.0
        width += (gap if line else 0) + m
        line.append((w, b, m))
    if line:
        out.append((line, width, True))
    return out


def fit(sections, top):
    """(font size, lines per section) at the largest size that fits above the footer, or None when even the smallest does not."""
    size = MAX_SIZE
    while size >= MIN_SIZE:
        ls = [_lines(t, x, size) for t, x in sections]
        if sum(len(s) for s in ls) * size * LEADING + SECTION_GAP * (len(ls) - 1) <= TEXT_END - top:
            return size, ls
        size -= .5
    return None


def excess(sections, top):
    """Roughly how many characters to cut for the text to fit at the smallest size."""
    ls = [_lines(t, x, MIN_SIZE) for t, x in sections]
    have = int((TEXT_END - top - SECTION_GAP * (len(ls) - 1)) / (MIN_SIZE * LEADING))
    need = sum(len(s) for s in ls)
    chars = sum(len(t) + len(x) for t, x in sections)
    return max(0, int(chars * (need - have) / max(need, 1)) + 20)


# ── photos ───────────────────────────────────────────────────────────────────
def _slots(photos):
    """One box per photo across the strip, wider photos getting a little more room."""
    x0, y, w, h = STRIP
    weights = [min(1.35, max(.8, p['im'].width / p['im'].height)) for p in photos]
    out, x = [], x0
    for i, p in enumerate(photos):
        bw = x0 + w - x if i == len(photos) - 1 else round(w * weights[i] / sum(weights))
        out.append({'p': p, 'x': x, 'y': y, 'w': bw, 'h': h, 'base': max(bw / p['im'].width, h / p['im'].height)})
        x += bw
    return out


def level_heads(slots):
    """Crop so every known head has the same height and sits on the same line, without ever leaving a gap in a box.
    `head` is (x, y, w, h) as fractions of the photo. A photo without one keeps a plain crop, a little above centre."""
    for s in slots:
        s['zoom'], s['cx'], s['cy_px'] = 1.0, .5, None
    known = [s for s in slots if s['p'].get('head')]
    if known:
        h = known[0]['h']
        sizes = [s['base'] * s['p']['im'].height * s['p']['head'][3] for s in known]
        goal = min(h * .62, max(max(sizes), h * .42))
        lo, hi = -1e9, 1e9
        for s, size in zip(known, sizes):
            hx, hy, hw, hh = s['p']['head']
            s['zoom'] = min(3.0, max(1.0, goal / size))
            ph = s['p']['im'].height * s['base'] * s['zoom']
            s['head_mid'] = (hy + hh / 2) * ph
            s['cx'] = hx + hw / 2
            lo, hi = max(lo, h - ph + s['head_mid']), min(hi, s['head_mid'])
        line = min(hi, max(lo, h * .1 + goal / 2))
        for s in known:
            s['cy_px'] = line                                    # where the head's centre goes, inside the box
    for s in slots:
        sc = s['base'] * s['zoom']
        pw, ph = s['p']['im'].width * sc, s['p']['im'].height * sc
        s['ox'] = min(0.0, max(s['w'] - pw, s['w'] / 2 - s['cx'] * pw))
        want = s['cy_px'] - s['head_mid'] if s['cy_px'] is not None else s['h'] / 2 - .42 * ph
        s['oy'] = min(0.0, max(s['h'] - ph, want))
        s['scale'] = sc
    return slots


def _frame(d, k, l, t, r, b, fill):
    """A rectangle with the format's soft corners (cubic curves with both controls in the corner)."""
    c, n, pts = 96, 24, []
    corners = [((r - c, t), (r, t), (r, t + c)), ((r, b - c), (r, b), (r - c, b)), ((l + c, b), (l, b), (l, b - c)), ((l, t + c), (l, t), (l + c, t))]
    for a, q, z in corners:
        for i in range(n + 1):
            u = i / n
            pts.append(tuple(((1 - u) ** 3 * a[j] + 3 * u * (1 - u) * q[j] + u ** 3 * z[j]) * k for j in (0, 1)))
    d.polygon(pts, fill=fill)


def _centred(d, k, text, kind, size, max_w, cx, cy, fill):
    f = _font(kind, size * k)
    w = f.getlength(text)
    if w > max_w * k:
        f = _font(kind, size * k * max_w * k / w)
    d.text((cx * k, cy * k), text, font=f, fill=fill, anchor='mm')


def _heading(s):
    return re.sub(r'\s+', ' ', (s or '').strip()).upper()


def draw(artist_name, sections, photos, scale=2.0):
    """
    artist_name  as it should be printed
    sections     [(heading, text), ...]: the artist, then the art form
    photos       [{'im': PIL image, 'head': (x, y, w, h) fractions or None}, ...], one to three
    Returns (PIL image, text size). Raises PosterError when it cannot be done well.
    """
    name = re.sub(r'\s+', ' ', (artist_name or '').strip())
    secs = [(_heading(t), tidy(x)) for t, x in sections if (t or '').strip() or (x or '').strip()]
    if not name:
        raise PosterError("The artist's name is missing.")
    if not secs or any(not x for _, x in secs):
        raise PosterError('Each section needs its text.')
    if not photos:
        raise PosterError('At least one photo is needed.')
    if len(photos) > MAX_PHOTOS:
        raise PosterError(f'The strip holds up to {MAX_PHOTOS} photos.')
    bad = missing_characters(name + ''.join(t + x for t, x in secs))
    if bad:
        raise PosterError(f'These characters cannot be printed in the poster fonts yet: {bad}. Write the text in English (Latin letters).')
    top = STRIP[1] + STRIP[3] + 36
    fitted = fit(secs, top)
    if not fitted:
        raise PosterError(f'The text is too long for the poster: cut about {excess(secs, top)} characters, whole points first.')
    size, lines = fitted
    k = scale
    img = Image.new('RGB', (round(W * k), round(H * k)), YELLOW)
    d = ImageDraw.Draw(img)
    _frame(d, k, 24.3, 24.3, W - 24.3, H - 24.3, RED)
    _frame(d, k, 36.8, 68.7, W - 36.8, H - 68.7, YELLOW)
    _centred(d, k, TOP, 'band', 20.5, 976, W / 2, 47, WHITE)
    _centred(d, k, BOTTOM, 'band', 20.5, 956, W / 2, H - 45, WHITE)
    logo = Image.open(os.path.join(_STATIC, 'img', 'brand', 'profile_poster_logo.png')).convert('RGBA')
    s = min(570 / logo.width, 197 / logo.height) * k
    logo = logo.resize((round(logo.width * s), round(logo.height * s)), Image.LANCZOS)
    img.paste(logo, (round(W / 2 * k - logo.width / 2), round(187 * k - logo.height / 2)), logo)
    _centred(d, k, name, 'name', 68, 1010, W / 2, 362, INK)

    sx, sy, sw, sh = STRIP
    strip = Image.new('RGB', (round(sw * k), round(sh * k)), YELLOW)
    for b in level_heads(_slots(photos)):
        im, sc = b['p']['im'], b['scale']
        box = (-b['ox'] / sc, -b['oy'] / sc, (b['w'] - b['ox']) / sc, (b['h'] - b['oy']) / sc)
        box = (max(0, box[0]), max(0, box[1]), min(im.width, box[2]), min(im.height, box[3]))
        left, right = round((b['x'] - sx) * k), round((b['x'] - sx + b['w']) * k)
        strip.paste(im.resize((right - left, round(sh * k)), Image.LANCZOS, box=box), (left, 0))
    mask = Image.new('L', strip.size, 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, strip.width - 1, strip.height - 1), round(48 * k), fill=255)
    img.paste(strip, (round(sx * k), round(sy * k)), mask)

    bold, norm, y = _font('bold', size * k), _font('text', size * k), top + size * .9
    for sec in lines:
        for words, width, last in sec:
            gap = size * .24 if last or len(words) < 2 else size * .24 + (TEXT_W - width) / (len(words) - 1)
            x = TEXT_X
            for w, b, m in words:
                if w == DOT:
                    mx, my, r = x + size * .3, y - size * .33, size * .21
                    d.ellipse(((mx - r) * k, (my - r) * k, (mx + r) * k, (my + r) * k), fill=INK)
                else:
                    d.text((x * k, y * k), w, font=bold if b else norm, fill=RED if b else INK, anchor='ls')
                x += m + gap
            y += size * LEADING
        y += SECTION_GAP
    d.rectangle((288 * k, (H - 141) * k, 864 * k, (H - 138.4) * k), fill=INK)
    f = _font('bold', 29 * k)
    a, c = f.getlength(WEB) / k, f.getlength(MAIL) / k
    x = W / 2 - (a + c + 34) / 2
    d.text((x * k, (H - 103) * k), WEB, font=f, fill=INK, anchor='ls')
    cx, cy = (x + a + 17) * k, (H - 112) * k
    d.ellipse((cx - 7 * k, cy - 7 * k, cx + 7 * k, cy + 7 * k), fill=RED)
    d.text(((x + a + 34) * k, (H - 103) * k), MAIL, font=f, fill=INK, anchor='ls')
    return img, size


def open_photo(raw):
    """A photo from bytes, turned the right way up; PosterError when it is not a usable picture."""
    try:
        im = ImageOps.exif_transpose(Image.open(io.BytesIO(raw))).convert('RGB')
    except Exception:
        raise PosterError('One of the photos could not be read: please send it as JPG or PNG.')
    if min(im.size) < 200:
        raise PosterError(f'One of the photos is too small to print ({im.width} x {im.height} pixels): please send a larger one.')
    im.thumbnail((3000, 3000), Image.LANCZOS)
    return im


def soft_photos(photos):
    """1-based numbers of photos that will look soft at 12 x 18 in (under about 100 dots per inch once cropped)."""
    return [i + 1 for i, s in enumerate(level_heads(_slots(photos))) if 1 / s['scale'] < 100 / 96]


def to_jpg(img, quality=92):
    out = io.BytesIO()
    img.save(out, 'JPEG', quality=quality, subsampling=0, dpi=(img.width / 12,) * 2)
    return out.getvalue()


def to_pdf(img):
    """One 12 x 18 in page."""
    out = io.BytesIO()
    img.save(out, 'PDF', resolution=img.width / 12, quality=93)
    return out.getvalue()
