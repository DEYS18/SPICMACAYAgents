"""The Library page: the photos, bio-data, posters and bills given to or made by the assistant (app/services/media_library.py)."""
import os

from flask import Blueprint, abort, current_app, redirect, render_template, request, send_file

from app.core.auth import auth_mode, current_user, is_admin, require_assistant
from app.core.urls import relative
from app.routes.assistant_api import _actor
from app.services.expense_vouchers import rupees
from app.services.media_library import PRIVATE, MediaLibrary

bp = Blueprint('library', __name__)
TABS = [('artists', 'Artists'), ('posters', 'Program posters'), ('finance', 'Finance')]


def _library():
    return MediaLibrary(current_app.extensions['spicmacay'])


@bp.get('/assistant/library')
@require_assistant
def library_page():
    tab = request.args.get('tab')
    tab = tab if tab in dict(TABS) else 'artists'
    q, viewer, lib = (request.args.get('q') or '').strip()[:80], _actor(), _library()
    cheques = lib.cheques(viewer, q) if tab == 'finance' else []
    groups = lib.program_posters(q) if tab == 'posters' else lib.bills(viewer, q) if tab == 'finance' else lib.artists(viewer, q)
    user = current_user() or {}
    page = current_app.make_response(render_template('library.html', tabs=TABS, tab=tab, q=q, groups=groups, cheques=cheques, rupees=rupees, is_admin=is_admin(user),
                                                     signed_in=bool(user.get('email')), auth_mode=auth_mode()))
    page.headers['Cache-Control'] = 'private, no-store'
    return page


@bp.get('/assistant/library/file/<int:item_id>')
@require_assistant
def library_file(item_id):
    lib = _library()
    item = lib.item(item_id, _actor())
    path, mime = lib.path(item, request.args.get('pdf') == '1') if item else (None, None)
    if not path:
        abort(404)                          # the same answer for "not there" and "not yours"
    name = os.path.splitext(item['name'] or os.path.basename(path))[0] + os.path.splitext(path)[1]
    r = send_file(path, mimetype=mime or 'application/octet-stream', as_attachment=not mime or request.args.get('dl') == '1', download_name=name)
    r.headers['X-Content-Type-Options'] = 'nosniff'
    r.headers['Cache-Control'] = 'private, no-store'
    return r


@bp.post('/assistant/library/<int:item_id>/artist')
@require_assistant
def library_name_artist(item_id):
    """Say whose photo or bio-data this is, when no profile poster was made from it."""
    viewer, lib = _actor(), _library()
    item, name = lib.item(item_id, viewer), ' '.join((request.form.get('artist') or '').split())[:120]
    if not item or item['kind'] in PRIVATE or item['artist_name'] or not (viewer.get('role') == 'admin' or item['owner'] == viewer.get('key')):
        abort(404)
    if name:
        lib.s.gov.set_library_artist(item_id, name)
    return redirect(relative('/assistant/library'), 303)
