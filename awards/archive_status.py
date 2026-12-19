"""Read-only archive summaries and best-effort timing. No book data is logged."""
from __future__ import annotations

import json
import math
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


def describe(key, bundled=False):
    """Called on a worker. Keyed archives can contain independently expiring pages."""
    if bundled:
        return 'Bundled with Calibre Awards · Updated with the plugin'
    directory = cache._configured_directory()
    if directory is None or not cache._is_safe_source_key(key):
        return 'Archive status unavailable'
    latest = due = None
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
        latest = max(latest or generated, generated)
        due = min(due or expires, expires)
    if latest is None:
        parts = ['No usable archive' if damaged else 'No saved archive', 'Due on next applicable check']
    else:
        state = 'Overdue' if due <= datetime.now(timezone.utc) else 'Current'
        parts = ['Unusable entries' if damaged else state, 'Last updated ' + _stamp(latest),
                 'Next due ' + _stamp(due)]
    if cache.source_refresh_pending(key):
        parts.insert(0, 'Refresh queued')
    with cache._runtime_lock:
        active = cache._active_operations.get(key, {})
        if 'request_start' in active:
            parts.insert(0, 'Updating')
    timing = _read(_timing_path(directory, key))
    if 'attempt' in timing:
        parts.append('Last attempt saved no data (' + _seconds(timing['attempt']) + ')')
    duration = None
    if latest and cache._parse_generated_at(timing.get('generated')) == latest:
        duration = timing.get('seconds')
    parts.append('Last update duration ' + _seconds(duration))
    return ' · '.join(parts)
