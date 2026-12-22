"""Serial, session-only refresh queue. Never access Qt or edit book metadata here."""
from collections import OrderedDict
from contextlib import contextmanager
from types import ModuleType
import sys
import threading
import time
from uuid import uuid4

from . import support_log

_lock = threading.Condition()
_queue = OrderedDict()
_running = None
_worker = None
_enabled = False
_disabled = set()


def configure(enabled, disabled=()):
    global _enabled, _disabled
    with _lock:
        _enabled = enabled
        _disabled = set(disabled)
        for key in list(_queue):
            if not enabled or key in _disabled:
                del _queue[key]


def offer(module, target):
    """Nominate only adapters that actually encountered usable expired data."""
    key = module.SOURCE_KEY
    with _lock:
        if not _enabled:
            return None
        if key in _disabled:
            return 'disabled'
        if _running == key:
            return 'in_progress'
        if key in _queue:
            return 'already_queued'
        _queue[key] = (module, target)
        return 'queued'


def pending(key):
    with _lock:
        return key == _running or key in _queue


def manual_priority(key):
    # Only explicit manual checks wait for an already-running fetch. Normal
    # book lookups never join the background worker or take its adapter lock.
    with _lock:
        _queue.pop(key, None)
        _lock.wait_for(lambda: _running != key)


def start():
    global _worker
    with _lock:
        if _worker is None and _queue:
            _worker = threading.Thread(target=_drain, name='Awards archive refresh', daemon=True)
            try:
                _worker.start()
            except RuntimeError:
                _worker = None
                _queue.clear()


def _drain():
    global _worker, _running
    while True:
        with _lock:
            if not _queue:
                _worker = _running = None
                return
            # New work joins the tail, even for a repeatedly overdue source.
            _running, (module, target) = _queue.popitem(last=False)
        try:
            _refresh(module, target)
        except Exception:
            # An adapter error must not stop the rest of the queue.
            pass
        finally:
            del module, target
            with _lock:
                _running = None
                _lock.notify_all()


@contextmanager
def _isolated(module):
    # Adapter globals hold RAM caches and locks. Load a private instance from
    # the installed plugin's own loader. No data files or downloaded code run.
    spec = module.__spec__
    alias = spec.name + '_refresh'
    other = ModuleType(alias)
    other.__package__ = module.__package__
    other.__file__ = module.__file__
    for name in ('get_resources', 'get_icons', 'load_translations'):
        if hasattr(module, name):
            setattr(other, name, getattr(module, name))
    sys.modules[alias] = other  # required by dataclasses and adapter guards
    try:
        exec(spec.loader.get_code(spec.name), other.__dict__)
        yield other
    finally:
        sys.modules.pop(alias, None)


def _load(adapter, target):
    if target:
        kind, url, author = target
        opener = adapter._build_opener()
        if kind == 'annual':
            return adapter._get_annual_records(opener, url)
        disk = adapter._load_persistent_author(url)
        from . import cache
        if disk and not cache.cache_is_fresh(disk[1]):
            adapter._try_optional_author_refresh(opener, url, author)
        return
    for name in ('_get_archive_records', '_get_records', '_get_all_records',
                 '_get_listing_records', '_get_laureates'):
        getter = getattr(adapter, name, None)
        if getter is not None:
            records = getter()
            if hasattr(adapter, '_try_get_selection_records'):
                adapter._try_get_selection_records(records)
            if hasattr(adapter, '_get_shortlisted_records'):
                adapter._get_shortlisted_records(records)
            return
    raise LookupError('Missing archive getter')


def _refresh(module, target):
    from . import cache
    key = module.SOURCE_KEY
    generation = cache._refresh_generation(key)
    if cache.source_refresh_pending(key) or cache.retry_seconds(key):
        return
    budget = cache._LookupRefreshBudget()
    if support_log.enabled():
        budget.trace = uuid4().hex[:12]
    started = time.monotonic()
    support_log.event(budget, 'background_started', source=key)
    op = dict(key=key, generation=generation, payloads={},
              attempted=False, budget=budget, background=True)
    token = cache._operation.set(op)
    with cache._runtime_lock:
        cache._background_operations[key] = op
    try:
        with cache.bind_lookup_budget(budget), _isolated(module) as adapter:
            _load(adapter, target)
    except Exception as error:
        cache.note_failure(key, error)
        support_log.event(budget, 'background_error', source=key, kind=type(error).__name__)
    finally:
        cache._operation.reset(token)
        with cache._runtime_lock:
            cache._background_operations.pop(key, None)
            if op.get('writes'):
                cache._changed.add(key)
        cache._finish_operation(op)
        support_log.event(budget, 'background_finished', source=key,
                          seconds=round(time.monotonic() - started, 3))
