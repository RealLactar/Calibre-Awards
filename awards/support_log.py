"""Opt-in session timings for diagnosing slow checks, retries and failed sources.

Only pass technical fields to event(). Timestamps and a per-check random ID
tie concurrent workers together. Counts and fixed error categories suffice
for timing issues. Never pass book data, raw exceptions, URLs or paths here.
These records persist locally across sessions up to 1 MiB. An armed book
capture also receives its own check's events. Neither writer sends files.
"""
from . import book_case
from collections import Counter
import json
import os
from pathlib import Path
import sys
import threading
from datetime import datetime, timezone
from uuid import uuid4

_lock = threading.Lock()
_path = None
_error = False
_LIMIT = 1024 * 1024


def path_for(config_dir):
    return Path(config_dir) / 'plugins' / 'calibre_awards' / 'logs' / 'calibre-awards.log'


def enabled():
    return _path is not None


def failed():
    return _error


def _write(path, row):
    if path.parent.is_symlink() or path.is_symlink():
        raise OSError('Unsafe log location')
    row.setdefault('utc', datetime.now(timezone.utc).isoformat(timespec='milliseconds'))
    data = (json.dumps(row, separators=(',', ':')) + '\n').encode('ascii')
    if len(data) > _LIMIT:
        raise OSError('Oversized event')
    with path.open('a+b') as stream:
        if stream.tell() + len(data) > _LIMIT:
            stream.seek(-min(stream.tell(), _LIMIT // 2), os.SEEK_END)
            stream.readline()
            tail = stream.read()
            stream.seek(0)
            stream.truncate()
            if len(tail) + len(data) <= _LIMIT:
                stream.write(tail)
        stream.write(data)


def configure(path=None, plugin='', calibre=''):
    global _path, _error
    with _lock:
        _path = None
        _error = False
        if path is not None:
            path.parent.mkdir(parents=True, exist_ok=True)
            _write(path, dict(event='enabled', plugin=plugin, calibre=calibre,
                              os=sys.platform, python=sys.version.split()[0]))
            _path = path


def clear(path):
    with _lock:
        if path.parent.is_symlink() or path.is_symlink():
            raise OSError('Unsafe log location')
        path.unlink(missing_ok=True)


def clear_all(log_path):
    """Stop diagnostics and remove only the two managed files, even on partial failure."""
    configure()
    failures = []
    try:
        book_case.clear(log_path.parent)
    except OSError:
        failures.append(book_case.FILENAME)
    try:
        clear(log_path)
    except OSError:
        failures.append(log_path.name)
    return failures


def event(budget, name, **fields):
    global _path, _error
    if not getattr(budget, 'trace', None):
        return
    with _lock:
        row = dict(event=name, check=budget.trace, **fields)
        # The private ZIP owns its events independently of the session file.
        # A missing or unwritable session log must never truncate a capture.
        if budget.capture is not None:
            row['utc'] = datetime.now(timezone.utc).isoformat(timespec='milliseconds')
            budget.capture.events.append(row)
        if _path is not None:
            try:
                _write(_path, row)
            except Exception:
                _path = None
                _error = True


def begin(budget, count):
    budget.capture = book_case.active.get()
    if enabled() or budget.capture is not None:
        budget.trace = uuid4().hex[:12]
        event(budget, 'check_started', sources=count)


def cache_result(op):
    budget = op.get('budget')
    if not getattr(budget, 'trace', None):
        return
    event(budget, 'cache', source=op['key'], refresh=op.get('decision', 'none'),
          refresh_attempts=op.get('refresh_attempts', []),
          refresh_counts=dict(Counter(op.get('refresh_attempts', ()))),
          requests=op.get('requests', 0), writes=op.get('writes', 0),
          failure=op.get('failure'), retry_seconds=op.get('retry_seconds', 0),
          entries_seen=len(op['payloads']), due_seen=op['due_seen'])
