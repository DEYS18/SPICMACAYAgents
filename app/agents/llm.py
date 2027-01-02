"""
Every call to the OpenAI API goes through here, so the assistant works across model families.

- GPT-4o and GPT-4.1 take `temperature`.
- GPT-5.x and GPT-6 are reasoning models: they take a reasoning effort, and accept `temperature` /
  `top_p` only when the effort is "none" (OpenAI model guidance, 2026).
- GPT-5.6 and GPT-6 need the Responses API to think while using tools (Chat Completions answers 400 unless
  the effort is "none"); GPT-5.5 and earlier support tools in Chat Completions. With assistant.api = "auto"
  the right one is picked from the model name.
If a model still rejects an optional parameter, it is dropped, the call retried, and the model
remembered so the error is not repeated.
"""
import logging
import re
import threading

logger = logging.getLogger(__name__)
REASONING_PREFIXES = ('gpt-5', 'gpt-6', 'o1', 'o3', 'o4')
RESPONSES_PREFIXES = ('gpt-5.6', 'gpt-6')
OPTIONAL = ('temperature', 'top_p', 'reasoning_effort', 'reasoning', 'safety_identifier', 'response_format', 'text',
            'include', 'store', 'parallel_tool_calls', 'max_tokens', 'tool_choice')
CACHE_MARK = 'prompt_cache_breakpoint'
_unsupported, _lock = {}, threading.Lock()


def is_reasoning(model):
    return (model or '').strip().lower().startswith(REASONING_PREFIXES)


def use_responses(model, api='auto'):
    if api in ('chat', 'responses'):
        return api == 'responses'
    return (model or '').strip().lower().startswith(RESPONSES_PREFIXES)


def _marked(kwargs):
    """The parts of the request that carry a cache mark."""
    return [p for i in kwargs.get('input') or [] if isinstance(i, dict) and isinstance(i.get('content'), list)
            for p in i['content'] if isinstance(p, dict) and CACHE_MARK in p]


def _drop(kwargs, name):
    if name == CACHE_MARK:
        for part in _marked(kwargs):
            part.pop(CACHE_MARK)
    else:
        kwargs.pop(name, None)


def _offending(err, kwargs):
    msg = str(err)
    low = msg.lower()
    if CACHE_MARK in low and _marked(kwargs):
        return CACHE_MARK
    for name in re.findall(r"['\"`]([a-z_][a-z0-9_.]*)['\"`]", low):
        base = name.split('.')[0]
        if base in kwargs and base in OPTIONAL:
            return base
    if any(w in low for w in ('unsupported', 'not supported', 'unrecognized', 'unknown parameter', 'does not support')):
        for p in OPTIONAL:
            if p in kwargs and p in low:
                return p
    return None


def call_with_fallback(fn, model, kwargs, attempts=4):
    with _lock:
        for p in _unsupported.get(model, ()):
            _drop(kwargs, p)
    for _ in range(attempts):
        try:
            return fn(**kwargs)
        except Exception as e:
            p = _offending(e, kwargs)
            if not p:
                raise
            logger.warning('Model %s rejected %r; retrying without it', model, p)
            if p == 'max_tokens':
                kwargs['max_completion_tokens'] = kwargs.pop('max_tokens')
            else:
                _drop(kwargs, p)
            with _lock:
                _unsupported.setdefault(model, set()).add(p)
    return fn(**kwargs)


def dropped_params(model):
    return sorted(_unsupported.get(model, ()))


class Result:
    def __init__(self, content, tool_calls, usage, raw, items=None):
        self.content, self.tool_calls, self.usage, self.raw, self.items = content or '', tool_calls, usage, raw, items or []


def usage_numbers(usage):
    """(input, output, cached) tokens from either API's usage object."""
    if not usage:
        return 0, 0, 0
    g = (lambda o, k: getattr(o, k, None) if not isinstance(o, dict) else o.get(k))
    inp = g(usage, 'prompt_tokens') or g(usage, 'input_tokens') or 0
    out = g(usage, 'completion_tokens') or g(usage, 'output_tokens') or 0
    det = g(usage, 'prompt_tokens_details') or g(usage, 'input_tokens_details')
    cached = (g(det, 'cached_tokens') or 0) if det else 0
    return int(inp or 0), int(out or 0), int(cached or 0)


def _part(p):
    if p.get('type') == 'image_url':
        img = p.get('image_url') or {}
        return {'type': 'input_image', 'image_url': img.get('url'), 'detail': img.get('detail', 'auto')}
    if p.get('type') == 'text':
        return {'type': 'input_text', 'text': p.get('text', '')}
    return p


def to_response_items(messages):
    items = []
    for m in messages:
        role = m.get('role')
        if role == 'tool':
            items.append({'type': 'function_call_output', 'call_id': m['tool_call_id'], 'output': m.get('content') or ''})
        elif role == 'assistant' and m.get('tool_calls'):
            if m.get('content'):
                items.append({'role': 'assistant', 'content': m['content']})
            for tc in m['tool_calls']:
                items.append({'type': 'function_call', 'call_id': tc['id'], 'name': tc['function']['name'],
                              'arguments': tc['function'].get('arguments') or '{}'})
        else:
            content = m.get('content')
            items.append({'role': role, 'content': [_part(p) for p in content] if isinstance(content, list) else (content or '')})
    return items


def _dump(item):
    if isinstance(item, dict):
        return item
    for attr in ('model_dump', 'to_dict', 'dict'):
        if hasattr(item, attr):
            try:
                return getattr(item, attr)(exclude_none=True) if attr == 'model_dump' else getattr(item, attr)()
            except TypeError:
                return getattr(item, attr)()
    return dict(vars(item))


def complete(client, *, model, messages, system=None, tools=None, temperature=0.3, effort='low', json_mode=False,
             user_key=None, api='auto', extra_items=None, task=None, live=None):
    """One model call, whichever API and model family. `tools` use the Chat Completions shape.

    OpenAI charges a tenth for the part of a request that starts exactly like an earlier one, so the order matters: the tools,
    `system` (the same text for everybody), `task` (the rules of the capability in use), the conversation, and last `live` (the
    draft and everything else that changes from one call to the next)."""
    reasoning = is_reasoning(model)
    if use_responses(model, api):
        # GPT-5.6 and later reuse a beginning only up to a mark or the end of a message, and `instructions` cannot carry a mark:
        # the fixed text therefore travels as the first developer message, marked at its end.
        dev = (lambda text, mark=False: {'role': 'developer', 'content': [
            dict({'type': 'input_text', 'text': text}, **({CACHE_MARK: {'mode': 'explicit'}} if mark else {}))]})
        kwargs = {'model': model, 'store': False, 'input':
                  ([dev(system, use_responses(model))] if system else []) + ([dev(task)] if task else [])
                  + to_response_items(messages) + list(extra_items or []) + ([dev(live)] if live else [])}
        if tools:
            kwargs['tools'] = [{'type': 'function', 'name': t['function']['name'], 'description': t['function'].get('description', ''),
                                'parameters': t['function']['parameters']} for t in tools]
        if reasoning:
            if effort and effort != 'auto':
                kwargs['reasoning'] = {'effort': effort}
            kwargs['include'] = ['reasoning.encrypted_content']
        if temperature is not None and (not reasoning or effort == 'none'):
            kwargs['temperature'] = temperature
        if json_mode:
            kwargs['text'] = {'format': {'type': 'json_object'}}
        if user_key:
            kwargs['safety_identifier'] = user_key
        resp = call_with_fallback(client.responses.create, model, kwargs)
        items = [_dump(i) for i in (getattr(resp, 'output', None) or [])]
        calls = [{'id': i.get('call_id'), 'name': i.get('name'), 'arguments': i.get('arguments') or '{}'}
                 for i in items if i.get('type') == 'function_call']
        text = getattr(resp, 'output_text', None) or ''.join(
            c.get('text', '') for i in items if i.get('type') == 'message' for c in (i.get('content') or []) if isinstance(c, dict))
        return Result(text, calls, getattr(resp, 'usage', None), resp, items)
    say = (lambda text: [{'role': 'system', 'content': text}] if text else [])
    kwargs = {'model': model, 'messages': say(system) + say(task) + list(messages) + say(live)}
    if tools:
        kwargs.update(tools=tools, tool_choice='auto')
    if reasoning and effort and effort != 'auto':
        kwargs['reasoning_effort'] = effort
    if temperature is not None and (not reasoning or effort == 'none'):
        kwargs['temperature'] = temperature
    if json_mode:
        kwargs['response_format'] = {'type': 'json_object'}
    if user_key:
        kwargs['safety_identifier'] = user_key
    resp = call_with_fallback(client.chat.completions.create, model, kwargs)
    msg = resp.choices[0].message
    calls = [{'id': c.id, 'name': c.function.name, 'arguments': c.function.arguments or '{}'} for c in (getattr(msg, 'tool_calls', None) or [])]
    return Result(msg.content, calls, getattr(resp, 'usage', None), resp)


def describe_ai_error(e):
    """(kind, message for the person) for an error from the OpenAI API. The raw error belongs in the log only."""
    status = getattr(e, 'status_code', None) or getattr(getattr(e, 'response', None), 'status_code', None)
    body, code = getattr(e, 'body', None), ''
    if isinstance(body, dict):
        err = body.get('error') if isinstance(body.get('error'), dict) else body
        code = str(err.get('code') or err.get('type') or '')
    text = str(e)
    low = text.lower()
    if not status:
        m = re.search(r'error code:\s*(\d{3})', low)
        status = int(m.group(1)) if m else None
    if not code:
        m = re.search(r"['\"]code['\"]:\s*['\"]([a-z_]+)['\"]", text)
        code = m.group(1) if m else ''
    if status == 401 or code in ('invalid_api_key', 'token_invalidated', 'invalid_authentication', 'account_deactivated') \
            or ('api key' in low and any(w in low for w in ('invalid', 'incorrect', 'revoked'))):
        return 'auth', ("The AI service rejected this server's API key" + (f' ({code})' if code else '') +
                        ". An administrator needs to put a new OPENAI_API_KEY in the server's .env file and restart the app.")
    if code == 'insufficient_quota' or 'insufficient_quota' in low or 'exceeded your current quota' in low:
        return 'quota', ('The OpenAI account has run out of credit or reached its spending limit. '
                         'An administrator needs to add credit or raise the limit at platform.openai.com.')
    if status == 429 or code == 'rate_limit_exceeded':
        return 'rate', 'The AI service is busy right now. Please try again in a minute.'
    if status == 404 or code == 'model_not_found':
        return 'model', ('The AI model set for this server is not available to its API key. '
                         'An administrator can choose another one in Admin > Settings > Assistant.')
    if status == 403:
        return 'forbidden', "The AI service refused this server's request (403). An administrator should check the OpenAI project's permissions."
    if any(w in low for w in ('timed out', 'timeout', 'connection', 'name resolution', 'getaddrinfo', 'temporarily unavailable')) \
            or (status or 0) >= 500:
        return 'network', "The AI service couldn't be reached just now. Please try again shortly."
    return 'other', 'The AI service returned an error. Please try again; if it keeps happening, an administrator can check the server log.'


def record_ai_result(gov, ok, kind=None, message=None):
    """The latest AI outcome, shown in Admin > Overview."""
    try:
        from datetime import datetime
        gov.cache_set('ai:health', {'ok': bool(ok), 'kind': kind, 'message': message, 'at': datetime.now().isoformat(timespec='seconds')})
    except Exception:
        pass


def install_compat_shim():
    """Make the classic assistant and guides work with GPT-5.x / GPT-6 too: drop temperature/top_p for
    reasoning models, rename max_tokens, and retry without any optional parameter a model rejects."""
    try:
        from openai.resources.chat.completions import Completions
    except Exception:
        return False
    if getattr(Completions.create, '_sm_compat', False):
        return True
    original = Completions.create

    def create(self, *args, **kwargs):
        model = kwargs.get('model', '')
        if is_reasoning(model):
            if kwargs.get('tools') and use_responses(model):
                kwargs['reasoning_effort'] = 'none'      # the only effort these models take with tools on this API
            if kwargs.get('reasoning_effort') != 'none':
                kwargs.pop('temperature', None)
                kwargs.pop('top_p', None)
            if 'max_tokens' in kwargs and 'max_completion_tokens' not in kwargs:
                kwargs['max_completion_tokens'] = kwargs.pop('max_tokens')
        return call_with_fallback(lambda **kw: original(self, *args, **kw), model, kwargs)
    create._sm_compat = True
    Completions.create = create
    return True
