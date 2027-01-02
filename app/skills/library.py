"""
The capability library. Each capability is a folder in skill_library/ holding a SKILL.md: a small header (name, title,
when to use it, inputs, tools) and the house rules for doing that kind of work well. The assistant sees only the index;
when a request matches, it calls use_capability, and from then on that capability's rules travel in the system prompt of
the conversation. The same files are used by the portal's Supatra assistant, so both behave alike.

Rules live in the .md files (editable without code); everything that renders, stores or sends stays in the tools.
"""
import logging
import os
import re
import threading

from app.skills.base import Skill, tool

logger = logging.getLogger(__name__)
S = {'type': 'string'}
NAME_RE = re.compile(r'^[a-z][a-z0-9-]{1,40}$')
STATUSES = {'ready': 'ready', 'needs-renderer': 'text only for now: the file output is not connected yet',
            'needs-connector': 'guidance only for now: the connection it needs is not set up yet'}
BODY_CAP = 6000
APP = 'standalone'


def default_dir():
    return os.getenv('SKILL_LIBRARY_DIR') or os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))),
                                                           'skill_library')


def parse(text):
    """(header dict, body) from a SKILL.md. The header is a small, fixed subset of YAML: `key: value` and `key:` + `  - item` lists."""
    if not text.startswith('---'):
        raise ValueError('the file must start with a --- header')
    try:
        head, body = text[3:].split('\n---', 1)
    except ValueError:
        raise ValueError('the header is not closed with ---')
    meta, key = {}, None
    for raw in head.splitlines():
        if not raw.strip() or raw.lstrip().startswith('#'):
            continue
        m = re.match(r'^\s+-\s*(.*)$', raw)
        if m and key:
            meta.setdefault(key, [])
            if not isinstance(meta[key], list):
                raise ValueError(f'"{key}" has both a value and a list')
            meta[key].append(m.group(1).strip())
            continue
        m = re.match(r'^([a-z_]+):\s*(.*)$', raw)
        if not m:
            raise ValueError(f'cannot read the header line: {raw.strip()[:60]}')
        key = m.group(1)
        if m.group(2).strip():
            meta[key] = m.group(2).strip()
        else:
            meta[key] = []
    return meta, body.strip()


def _inputs(items):
    out = []
    for it in items or []:
        parts = [p.strip() for p in it.split('|')]
        if not parts[0]:
            continue
        out.append({'key': parts[0], 'required': len(parts) > 1 and parts[1].lower() == 'required',
                    'help': parts[2] if len(parts) > 2 else ''})
    return out


def load(path):
    meta, body = parse(open(path, encoding='utf-8').read())
    name = meta.get('name') or ''
    if not NAME_RE.match(name if isinstance(name, str) else ''):
        raise ValueError('name must be lower-case letters, digits and dashes')
    if name != os.path.basename(os.path.dirname(path)):
        raise ValueError(f'name "{name}" must match its folder')
    for k in ('title', 'when'):
        if not isinstance(meta.get(k), str) or not meta[k]:
            raise ValueError(f'"{k}" is required')
    status = meta.get(f'status_{APP}') or meta.get('status') or 'ready'       # one app may be behind the other
    if status not in STATUSES:
        raise ValueError(f'status must be one of {", ".join(STATUSES)}')
    # A tool line may end with "| portal" or "| standalone": that tool exists in only one of the two apps.
    tools = [t.split('|')[0].strip() for t in (meta.get('tools') or [])
             if len(t.split('|')) == 1 or t.split('|')[1].strip().lower() == APP]
    return {'name': name, 'title': meta['title'], 'when': meta['when'], 'status': status, 'inputs': _inputs(meta.get('inputs')),
            'tools': tools, 'body': body}


class Library:
    """Reads the folder once and again whenever a file changes, so an edited rule is live without a restart."""
    def __init__(self, directory=None):
        self.dir, self._lock, self._stamp, self._items, self.problems = directory or default_dir(), threading.Lock(), None, {}, []

    def _scan(self):
        files = []
        if os.path.isdir(self.dir):
            for n in sorted(os.listdir(self.dir)):
                p = os.path.join(self.dir, n, 'SKILL.md')
                if os.path.isfile(p):
                    files.append((p, os.path.getmtime(p)))
        return files

    def items(self):
        files = self._scan()
        with self._lock:
            if files != self._stamp:
                items, problems = {}, []
                for p, _ in files:
                    try:
                        it = load(p)
                        items[it['name']] = it
                    except Exception as e:                       # one bad file must not take the others down
                        problems.append(f'{os.path.basename(os.path.dirname(p))}: {e}')
                        logger.warning('Capability file %s ignored: %s', p, e)
                self._stamp, self._items, self.problems = files, items, problems
            return self._items

    def get(self, name):
        return self.items().get((name or '').strip().lower())

    def describe(self, known_tools=()):
        known = set(known_tools)
        return [{'name': it['name'], 'title': it['title'], 'when': it['when'], 'status': it['status'], 'inputs': it['inputs'],
                 'tools': it['tools'], 'not_connected': [t for t in it['tools'] if t not in known]} for it in self.items().values()]


def _known_tools(ctx_or_services, registry=None):
    s = getattr(ctx_or_services, 's', ctx_or_services)
    reg = registry or getattr(s, 'registry', None)
    return {t['function']['name'] for t in reg.tool_specs(s)} if reg else set()


def enabled(services, name):
    return bool(services.setting(f'capabilities.{name}.enabled', True))


def index_text(services):
    """The index of capabilities: the same in every call, so it belongs to the fixed part of the prompt."""
    lib = getattr(services, 'library', None)
    if not lib:
        return ''
    items = [it for it in lib.items().values() if enabled(services, it['name'])]
    if not items:
        return ''
    lines = ['', '', 'CAPABILITIES (beyond APR work). When a request matches one, call use_capability with its name BEFORE doing the '
             'work, then follow its rules. If none matches, carry on as usual. One capability is in use at a time; call '
             'use_capability again when the coordinator moves to a different kind of work.']
    lines += [f"- {it['name']}: {it['when']}" + ('' if it['status'] == 'ready' else f" ({STATUSES[it['status']]})") for it in items]
    return '\n'.join(lines)


def active_text(services, state, registry=None):
    """The full rules of the capability in use, or ''."""
    lib = getattr(services, 'library', None)
    active = lib.get(getattr(state, 'capability', None)) if lib else None
    if not active or not enabled(services, active['name']):
        return ''
    known = _known_tools(services, registry)
    missing = [t for t in active['tools'] if t not in known]
    lines = ['', '', f"CAPABILITY IN USE: {active['title']} ({active['name']})",
             "Look at the coordinator's latest message first. If it asks for a different kind of work, call use_capability for that kind "
             '(or end_capability for anything not on the list) BEFORE anything else, and ignore the rules below. If it is the same work, '
             'follow them exactly, the format included.', active['body'][:BODY_CAP]]
    if missing:
        lines.append(f"Tools this capability names that are NOT available here: {', '.join(missing)}. Do not call them or claim "
                     f"their result; follow the capability's \"until ... is connected\" rule and say plainly what cannot be made yet.")
    return '\n'.join(lines)


class CapabilitySkill(Skill):
    key, title, core = 'capabilities', 'Capabilities', True
    description = 'Chooses the right set of house rules for the kind of work asked for (posters, bios, forms, reports, letters...).'

    @tool('use_capability', 'Switch to a capability from the CAPABILITIES list before doing that kind of work. Puts its rules '
          'into your instructions and returns the inputs it needs and which of its tools are available here.', {'name': S}, required=('name',))
    def use_capability(self, ctx, name):
        lib = getattr(ctx.s, 'library', None)
        it = lib.get(name) if lib else None
        if not it or not enabled(ctx.s, it['name']):
            names = ', '.join(sorted(n for n in (lib.items() if lib else {}) if enabled(ctx.s, n)))
            return {'ok': False, 'error': f'No capability called "{name}". Available: {names or "none"}.'}
        ctx.state.capability = it['name']
        if not getattr(ctx.state, 'title', None) and not ctx.draft.d.get('title'):
            ctx.state.auto_title = it['title']
        known = _known_tools(ctx)
        return {'ok': True, 'capability': it['name'], 'title': it['title'], 'status': STATUSES[it['status']],
                'inputs': it['inputs'], 'tools_available': [t for t in it['tools'] if t in known],
                'tools_not_connected': [t for t in it['tools'] if t not in known],
                'rules': f'Now in your instructions, under CAPABILITY IN USE: {it["title"]}. Follow them now, before you reply: when a file they are about is attached, read it first.'}

    @tool('end_capability', 'Leave the capability in use and return to ordinary APR work.', {})
    def end_capability(self, ctx):
        ctx.state.capability = None
        return {'ok': True}
