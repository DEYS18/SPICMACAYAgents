"""
The Library: where the files coordinators give the assistant (artist photos, bio-data, bills) and the posters it makes can be found again.

  Artists           photos, bio-data and profile posters, grouped by artist
  Program posters   read from the programs themselves (event_list.image), so posters filed before this page existed are there too
  Finance           bills, with the program and voucher they were saved on, and cancelled cheques

Only what the portal's tables cannot say is recorded here (table library_items, next to the conversations). A failure to record never
stops an upload. Posters, photos and bio-data are open to everyone who may use the assistant. Bills and cheques are private: only signed-in
coordinators and administrators can open them, and, where signing in is not required, the browser that uploaded them.
"""
import json
import logging
import os
import re
from collections import OrderedDict
from datetime import datetime

from app.core import text_utils as tu
from app.core.dates import format_date

logger = logging.getLogger(__name__)
STATIC = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'static')
LABELS = {'artist_photo': 'Photo', 'profile_photo': 'Photo', 'bio': 'Bio-data', 'profile_poster': 'Profile poster', 'bill': 'Bill', 'cheque': 'Cancelled cheque'}
PRIVATE = ('bill', 'cheque')
ORDER = ['profile_poster', 'artist_photo', 'profile_photo', 'bio']
INLINE = {'.jpg': 'image/jpeg', '.jpeg': 'image/jpeg', '.png': 'image/png', '.webp': 'image/webp', '.pdf': 'application/pdf'}
PAGE = 60


def person_key(name):
    """"Pt. Ronu Majumdar" and "Ronu Majumdar ji" are one artist."""
    return ' '.join(tu.person_tokens(name or '')[0])


def record(ctx, kind, folder, file, **more):
    """Note one stored file. `more`: name (as uploaded), pdf, artist_id, artist_name, detail (dict)."""
    try:
        ctx.s.gov.add_library_item(kind=kind, folder=folder, file=file, conv_id=ctx.state.id, owner=ctx.actor.get('key') or '',
                                   added_by=ctx.actor.get('name') or ctx.actor.get('email') or '', **more)
    except Exception as e:
        logger.warning('Could not add %s to the library: %s', file, e)


def name_artist(ctx, artist_name, photos):
    """A profile poster was made: its photos, and the bio-data of this conversation that has no artist yet, are this artist's."""
    try:
        ctx.s.gov.name_library_artist(ctx.state.id, artist_name, photos)
    except Exception as e:
        logger.warning('Could not name the artist in the library: %s', e)


def bills_saved(ctx, proposal, voucher):
    try:
        for b in proposal['bills']:
            ctx.s.gov.update_library_bill(b['path'], event_id=str(proposal['event_id']), voucher=voucher,
                                          detail={'program': proposal.get('title'), 'amount': b.get('amount'), 'description': b.get('description'),
                                                  'reimburse': (proposal.get('payee') or {}).get('name')})
    except Exception as e:
        logger.warning('Could not mark bills as saved in the library: %s', e)


class MediaLibrary:
    def __init__(self, services):
        self.s = services

    # -- who may see what ------------------------------------------------------
    @staticmethod
    def may_see(item, viewer):
        if item['kind'] not in PRIVATE:
            return True
        return viewer.get('role') == 'admin' or bool(viewer.get('email')) or bool(item['owner'] and item['owner'] == viewer.get('key'))

    def item(self, item_id, viewer):
        """The item when it exists and this person may open it, else None."""
        it = self.s.gov.library_item(item_id)
        return it if it and self.may_see(it, viewer) else None

    def path(self, item, pdf=False):
        """(path on disk, type when a browser may show it, else None), or (None, None)."""
        name = item['pdf'] if pdf else item['file']
        if not name:
            return None, None
        if item['folder'] == 'artist_photos':
            p = os.path.join(STATIC, 'artist_photos', os.path.basename(name))
        else:
            try:
                p = self.s.files.path(item['folder'], name)
            except ValueError:
                return None, None
        return (p, INLINE.get(os.path.splitext(p)[1].lower())) if os.path.isfile(p) else (None, None)

    # -- the three sections ----------------------------------------------------
    def _items(self, kinds, viewer):
        out = []
        for it in self.s.gov.library_items(kinds):
            p, mime = self.path(it)
            if not p or not self.may_see(it, viewer):
                continue
            try:
                detail = json.loads(it['detail'] or '{}')
            except ValueError:
                detail = {}
            out.append(dict(it, label=LABELS.get(it['kind'], it['kind']), picture=bool(mime and mime.startswith('image/')), detail=detail,
                            when=format_date(it['created_at'][:10], '%d %b %Y')))
        return out

    def _older_photos(self, known):
        """Artist photos saved before the library existed: the file name is the artist's number in the directory."""
        folder = os.path.join(STATIC, 'artist_photos')
        names = [f for f in (os.listdir(folder) if os.path.isdir(folder) else []) if f not in known and re.fullmatch(r'\d+\.(?:jpg|jpeg|png)', f)]
        for f in names:
            row = None
            try:
                row = self.s.db and self.s.db.fetch_one('SELECT name, art_form FROM artists_list WHERE tid = %s', (int(f.split('.')[0]),))
            except Exception as e:
                logger.info('No artist for %s: %s', f, e)
            if row and row.get('name'):
                yield {'kind': 'artist_photo', 'label': LABELS['artist_photo'], 'picture': True, 'static': f'artist_photos/{f}', 'artist_name': row['name'],
                       'name': '', 'when': '', 'pdf': None, 'detail': {}}

    def artists(self, viewer, q=''):
        """[{'name', 'items'}], the most recent first; what has no artist yet comes first of all."""
        items = self._items(ORDER, viewer)
        items += list(self._older_photos({i['file'] for i in items if i['folder'] == 'artist_photos'}))
        groups = OrderedDict()
        for it in items:
            key = person_key(it['artist_name'])
            groups.setdefault(key, {'name': it['artist_name'] or '', 'items': []})['items'].append(it)
        want = tu.normalize(q or '').split()
        out = [g for g in groups.values() if all(w in tu.normalize(g['name'] + ' ' + ' '.join(i['name'] or '' for i in g['items'])) for w in want)]
        for g in out:
            g['items'].sort(key=lambda i: ORDER.index(i['kind']))
        return sorted(out, key=lambda g: bool(g['name']))

    def program_posters(self, q=''):
        """[{'title', 'when', 'place', 'artist', 'apr', 'pictures', 'dates'}] of filed programs, newest first. A circuit shares one poster: one entry."""
        db = self.s.db
        if not db:
            return []
        sql, params = ("SELECT e.id, e.title, e.image, e.start_date, e.city, a.name AS artist_name, COALESCE(i.institution_name, e.institution) AS institution "
                       "FROM event_list e LEFT JOIN artists_list a ON a.tid = e.artist LEFT JOIN institution_list i ON i.sid = "
                       "CASE WHEN e.institution REGEXP '^[0-9]+$' THEN e.institution END "
                       "WHERE e.status = 1 AND e.image LIKE %s"), ['%event_photos/%']
        for w in (q or '').split()[:6]:
            sql += ' AND (e.title LIKE %s OR a.name LIKE %s OR i.institution_name LIKE %s OR e.institution LIKE %s OR e.city LIKE %s)'
            params += [f'%{w}%'] * 5
        try:
            rows = db.fetch_all(sql + f' ORDER BY e.start_date DESC, e.id DESC LIMIT {PAGE * 3}', tuple(params)) or []
        except Exception as e:
            logger.warning('Could not read the program posters: %s', e)
            return []
        out = OrderedDict()
        for r in rows:
            pictures = [p.strip() for p in str(r['image'] or '').split(',') if self._is_picture(p.strip())]
            if not pictures:
                continue
            g = out.setdefault(tuple(pictures), {'title': r['title'] or r['institution'] or f"Program {r['id']}", 'artist': r['artist_name'] or '', 'event_ids': [],
                                                 'pictures': [{'static': p, 'label': 'Poster' if 'event_poster' in p else 'Photo'} for p in pictures], 'stops': []})
            g['event_ids'].append(r['id'])
            g['stops'].append(', '.join(x for x in (format_date(r['start_date'], '%d %b %Y'), r['institution'], r['city']) if x))
        found = list(out.values())[:PAGE]
        for g in found:
            g['apr'] = self._apr_of(g['event_ids'][-1])
        return found

    @staticmethod
    def _is_picture(path):
        """Only a picture that save_event_photos wrote: never any other path that happens to be in the column."""
        return bool(re.fullmatch(r'event_photos/[\w-]+/[\w.-]+\.(?:jpe?g|png|webp)', path, re.I)) and '..' not in path and \
            os.path.isfile(os.path.join(STATIC, *path.split('/')))

    def _apr_of(self, event_id):
        try:
            r = self.s.db.fetch_one('SELECT custom_apr, request_id FROM apr_payment_request WHERE event_id = %s', (str(event_id),)) or {}
            return r.get('custom_apr') or r.get('request_id') or ''
        except Exception:
            return ''

    def _note_older_cheques(self):
        """Cheques read before the library existed: cheque_<artist or institution>_<number>_<time>.jpg."""
        known = {i['file'] for i in self.s.gov.library_items(['cheque'], 5000)}
        folder = os.path.join(self.s.files.root, 'cheques')
        for f in os.listdir(folder):
            m = re.match(r'cheque_(artist|institution)_(\d+)_', f)
            if f in known or not m:
                continue
            sql = 'SELECT name FROM artists_list WHERE tid = %s' if m[1] == 'artist' else 'SELECT institution_name AS name FROM institution_list WHERE sid = %s'
            try:
                row = (self.s.db and self.s.db.fetch_one(sql, (int(m[2]),))) or {}
                day = datetime.fromtimestamp(os.path.getmtime(os.path.join(folder, f))).isoformat(timespec='seconds')
                self.s.gov.add_library_item(kind='cheque', folder='cheques', file=f, conv_id='', owner='', added_by='', artist_name=row.get('name'), created_at=day)
            except Exception as e:
                logger.info('Could not list the cheque %s: %s', f, e)

    def cheques(self, viewer, q=''):
        """Cancelled cheques, the newest first."""
        self._note_older_cheques()
        want = tu.normalize(q or '').split()
        return [i for i in self._items(['cheque'], viewer) if all(w in tu.normalize(i['artist_name'] or '') for w in want)]

    def bills(self, viewer, q=''):
        """[{'program', 'voucher', 'items'}], bills that are not saved on a program yet first."""
        groups = OrderedDict()
        want = tu.normalize(q or '').split()
        for it in self._items(['bill'], viewer):
            d = it['detail']
            text = tu.normalize(' '.join(str(x) for x in (d.get('program'), d.get('description'), d.get('vendor'), d.get('reimburse'), it['name'], it['voucher']) if x))
            if all(w in text for w in want):
                groups.setdefault(it['voucher'] or '', {'program': d.get('program') or '', 'event_id': it['event_id'], 'voucher': it['voucher'] or '',
                                                        'reimburse': d.get('reimburse') or '', 'items': []})['items'].append(it)
        return sorted(groups.values(), key=lambda g: bool(g['voucher']))
