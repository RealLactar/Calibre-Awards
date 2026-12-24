"""Read-only archive summaries and best-effort timing. No book data is logged."""
from __future__ import annotations

import json
import math
import re
import urllib.error
import sys
import threading
import time
from datetime import datetime, timedelta, timezone

from . import cache

_lock = threading.Lock()
_last = {}
_peak = {}


def record_lookup(times):
    with _lock:
        _last.clear()
        _last.update(times)
        for key, elapsed in times.items():
            _peak[key] = max(elapsed, _peak.get(key, 0))


def slowest(rows):
    with _lock:
        parts = []
        for label, values in (('Last check', _last), ('This session', _peak)):
            candidates = [(values[k], name) for k, name in rows if k in values]
            if candidates:
                seconds, source = max(candidates)
                parts.append(f'{label} — {source} ({seconds:.1f}s)')
        return 'Slowest source   ' + '   ·   '.join(parts) if parts else ''


def _read(path):
    try:
        value = json.loads(path.read_text(encoding='utf-8'))
        return value if isinstance(value, dict) else {}
    except (OSError, ValueError, RecursionError):
        return {}


def _timing_path(directory, key):
    return directory / '.timings' / (key + '.json')


def failure_reason(error):
    """Classify wrapped errors without persisting URLs, response bodies or titles."""
    causes = []
    while isinstance(error, BaseException) and len(causes) < 8:
        causes.append(error)
        error = error.__cause__ or error.__context__
    for exc in causes:
        if isinstance(exc, urllib.error.HTTPError):
            return f'HTTP {exc.code}'
        if isinstance(exc, TimeoutError) or isinstance(getattr(exc, 'reason', None), TimeoutError):
            return 'Request timed out'
    for exc in causes:
        if isinstance(exc, urllib.error.URLError):
            return 'Network connection failed'
    # Allow only archive coordinates and fixed failure categories. Never
    # include scraped titles, contributor names, URLs or free-form errors.
    detail = str(causes[0])
    if re.fullmatch(r'Dublin [0-9]{4} (Winner|Shortlisted|Longlisted|Nominated) '
                    r'page [0-9]{1,2} card [0-9]{1,4}: '
                    r'(title text|book link|missing author|author link|author text)', detail):
        return 'Parsing failed - ' + detail
    message = detail.lower()
    http = re.search(r'http(?: status)? +([45][0-9]{2})', message)
    if http:
        return 'HTTP ' + http[1]
    if 'timed out' in message or 'timeout' in message:
        return 'Request timed out'
    if 'redirect' in message:
        return 'Unexpected redirect'
    if 'year selector' in message:
        return 'Incomplete year selector'
    if isinstance(causes[0], OSError) and message == 'archive write':
        return 'Archive write failed'
    stages = []
    line = None
    for exc in causes:
        tb = exc.__traceback__
        while tb:
            frame = tb.tb_frame
            if '.sources.' in frame.f_globals.get('__name__', ''):
                stages.append(frame.f_code.co_name)
                line = tb.tb_lineno
            tb = tb.tb_next
    if '_require_archive_identity' in stages:
        return 'Unexpected archive page (history heading missing)'
    stage = next((s for s in reversed(stages) if s.startswith(('_validate', '_parse', '_fetch', '_load'))), '')
    if stage.startswith('_validate') or 'validation' in message or 'coverage' in message:
        reason = 'Archive validation failed'
    elif stage.startswith('_parse') or isinstance(causes[0], (UnicodeError, json.JSONDecodeError)):
        reason = 'Parsing failed'
    elif stage.startswith('_fetch') or isinstance(causes[0], OSError):
        reason = 'Download failed'
    else:
        reason = 'Source error'
    return reason + (f' ({stage or stages[-1]}, line {line})' if line else '')


def finish(operation):
    """Measure first request to final saved entry, including parsing and disk writes."""
    start = operation.get('request_start')
    directory = cache._configured_directory()
    key = operation['key']
    if start is None or directory is None or not cache._is_safe_source_key(key):
        return
    path = _timing_path(directory, key)
    data = _read(path)
    if 'saved_at' in operation:
        data = {'seconds': max(0, operation['saved_at'] - start),
                'generated': operation['saved_generation']}
    else:
        data['attempt'] = max(0, time.monotonic() - start)
    data.pop('failure', None)
    if 'failure' in operation:
        data['failure'] = operation['failure']
        data['attempt'] = max(0, time.monotonic() - start)
    cache._atomic_write_json(path.parent, path, cache._encode_cache_json(data),
                             tmp_prefix=key + '.')


def _stamp(dt):
    return dt.astimezone().strftime('%b %d, %Y %I:%M %p').replace(' 0', ' ')


def _seconds(value):
    if type(value) in (float, int) and 0 <= value < 1e9 and math.isfinite(value):
        return f'{value:.1f}s'
    return 'not recorded'


def _entries(directory, key):
    root = directory / (key + '.json')
    if root.is_file():
        yield root
    folder = directory / key
    if folder.is_dir() and not folder.is_symlink():
        for path in folder.glob('*/*.json'):
            if cache._is_managed_entry_filename(path.name) and not path.parent.is_symlink():
                yield path


def indicator(line):
    """Return the status color and a text equivalent for tooltips and screen readers."""
    if line.startswith('Disabled'):
        return '#888888', 'This source is excluded from book checks.'
    if line.startswith('Refresh queued'):
        return '#369af7', 'A refresh was requested for the next applicable check.'
    if line.startswith('Updating'):
        return '#369af7', 'An update is in progress.'
    if any(word in line for word in ('Update failed', 'Unusable', 'No usable')):
        return '#ef5350', 'An update failed or data is unusable. Saved data may still be available.'
    if line.startswith('Overdue'):
        return '#f39c25', 'Some saved data is due for refresh and may still be usable.'
    if line.startswith('Current'):
        return '#2dab65', 'The saved entries are within their refresh intervals.'
    if line.startswith('Bundled'):
        return '#b0bac5', 'Data is included with the plugin.'
    if line.startswith('No saved archive'):
        return '#b0bac5', 'No download has been saved yet.'
    return '#b0bac5', 'The archive status is not yet available.'


def describe(key, bundled=False):
    """Called on a worker. Keyed archives can contain independently expiring pages."""
    if bundled:
        return 'Bundled with Calibre Awards · Updated with the plugin'
    directory = cache._configured_directory()
    if directory is None or not cache._is_safe_source_key(key):
        return 'Archive status unavailable'
    latest = due = None
    now = datetime.now(timezone.utc)
    total = expired = 0
    damaged = False
    for path in _entries(directory, key):
        data = {} if path.is_symlink() else _read(path)
        version = data.get('source_cache_version')
        if path.parent == directory:
            module = sys.modules.get(f'{__package__}.sources.{key}')
            expected = getattr(module, 'CACHE_VERSION', version)
            valid = cache._validated_payload(data, key, expected)
        else:
            entry = data.get('entry_key')
            valid = (cache._is_usable_entry_key(entry)
                     and cache._entry_key_digest(entry) + '.json' == path.name
                     and cache._validated_keyed_payload(data, key, path.parent.name, entry, version))
        if not valid:
            damaged = True
            continue
        generated = cache._parse_generated_at(data['generated_at'])
        try:
            expires = generated + timedelta(seconds=data['ttl_seconds'])
        except OverflowError:
            damaged = True
            continue
        total += 1
        expired += int(expires <= now)
        latest = max(latest or generated, generated)
        due = min(due or expires, expires)
    if latest is None:
        parts = ['No usable archive' if damaged else 'No saved archive', 'Due on next applicable check']
    else:
        state = 'Overdue' if expired else 'Current'
        if expired and total > 1:
            state += f' ({expired} of {total} entries due)'
        parts = ['Unusable entries' if damaged else state, 'Last updated ' + _stamp(latest),
                 'Next due ' + _stamp(due)]
    if latest is None and key == 'pulitzer' and not damaged:
        parts = ['Bundled fallback available', 'No downloaded archive']
    if latest and due < latest:
        parts[1] = 'Newest entry ' + _stamp(latest)
        parts[2] = 'Oldest expiry ' + _stamp(due)
    if cache.source_refresh_pending(key) or cache.background.pending(key):
        parts.insert(0, 'Refresh queued')
    with cache._runtime_lock:
        active = cache._background_operations.get(key) or cache._active_operations.get(key, {})
        if 'request_start' in active:
            parts.insert(0, 'Updating')
    timing = _read(_timing_path(directory, key))
    if timing.get('failure'):
        parts.append('Update failed · ' + str(timing['failure'])[:100] +
                     ' (' + _seconds(timing.get('attempt')) + ')')
    elif 'attempt' in timing:
        parts.append('Last attempt saved no data (' + _seconds(timing['attempt']) + ')')
    remaining = cache.retry_seconds(key)
    if remaining and not cache.source_refresh_pending(key) and due and due <= datetime.now(timezone.utc):
        parts.append(f'Automatic retry in {math.ceil(remaining / 60)} min or later')
    duration = None
    if latest and cache._parse_generated_at(timing.get('generated')) == latest:
        duration = timing.get('seconds')
    parts.append('Last update duration ' + _seconds(duration))
    return ' · '.join(parts)
