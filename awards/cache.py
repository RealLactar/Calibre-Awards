"""Keep the last usable archive for each award source.

The plugin supplies the cache directory. With no directory, lookups use
memory only. Most sources use one JSON file. Sources that fetch individual
pages can store them under <source_key>/<entry_kind>/.

Write each replacement to a temporary file before calling os.replace.
A failed download or write should leave the previous copy available.
The GUI queues expired archives and refreshes one source at a time.
A refresh requested in preferences takes priority over that limit.
"""

from __future__ import annotations

from . import background, support_log

import hashlib
import json
import os
import re
import tempfile
import threading
from contextlib import contextmanager
from contextvars import ContextVar
from functools import wraps
import time
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path

CACHE_FORMAT_VERSION = 1
_SOURCE_KEY_RE = re.compile(r'^[A-Za-z][A-Za-z0-9_-]*$')
_ENTRY_FILENAME_RE = re.compile(r'^[0-9a-f]{64}\.json$')
_ENVELOPE_FIELDS = frozenset({
    'cache_format_version',
    'source_key',
    'source_cache_version',
    'generated_at',
    'ttl_seconds',
    'source_urls',
    'record_count',
    'coverage',
    'records',
})
_KEYED_ENVELOPE_FIELDS = _ENVELOPE_FIELDS | frozenset({
    'entry_kind',
    'entry_key',
})

_config_lock = threading.Lock()
_cache_directory: Path | None = None
_budget_lock = threading.Lock()
_active_budget = ContextVar('award_lookup_budget', default=None)
_operation = ContextVar('award_source_operation', default=None)
_runtime_states = {}
_active_operations = {}
_background_operations = {}
_changed = set()
_source_gates = {}
# Each failure postpones only the optional refresh of an existing archive.
_retry_windows = {}
_RETRY_DELAYS = (900, 3600, 21600)
_runtime_lock = threading.RLock()


class _LookupRefreshBudget:
    """One optional stale-refresh claim, held for an entire lookup."""

    __slots__ = ('_claimed', '_lock', 'trace', 'capture')

    def __init__(self) -> None:
        self.capture = None
        self.trace = None
        self._claimed = False
        self._lock = threading.Lock()

    def try_claim(self) -> bool:
        with self._lock:
            if self._claimed:
                return False
            self._claimed = True
            return True


def set_cache_directory(path: str | os.PathLike[str] | None) -> None:
    """Set or clear the persistent cache directory.

    None disables disk caching. A configured path must be absolute; this
    module never creates files outside that directory.
    """
    global _cache_directory
    resolved = None if path is None else _require_absolute_directory(path)
    with _config_lock:
        _cache_directory = resolved


def source_cache_directory(config_dir: str | os.PathLike[str]) -> Path:
    """Return ``{config_dir}/plugins/calibre_awards/source_cache``.

    The plugin layer supplies Calibre's config_dir. This helper does not
    import Calibre or create the directory.
    """
    return _require_absolute_directory(
        Path(os.fspath(config_dir)) / 'plugins' / 'calibre_awards' / 'source_cache'
    )


def configure_from_config_dir(config_dir: str | os.PathLike[str]) -> None:
    """Point the cache at the standard plugin source-cache directory."""
    set_cache_directory(source_cache_directory(config_dir))


def _reset_runtime_state() -> None:
    """Clear the cache and refresh state between tests."""
    background.configure(False)
    _changed.clear()
    _retry_windows.clear()
    _memory_refresh_requests.clear()
    _memory_refresh_generations.clear()
    set_cache_directory(None)
    with _budget_lock:
        _active_budget.set(None)
        _runtime_states.clear()
        _active_operations.clear()


@contextmanager
def lookup_refresh_budget():
    """Share one optional refresh among the workers in a search. Restore the outer budget on exit."""
    budget = _LookupRefreshBudget()
    token = _active_budget.set(budget)
    try:
        yield budget
    finally:
        _active_budget.reset(token)
        background.start()


@contextmanager
def bind_lookup_budget(budget):
    token = _active_budget.set(budget)
    try:
        yield
    finally:
        _active_budget.reset(token)


def _decision(operation, value):
    # Preserve each claim in order, including deferred entries after a save.
    with _runtime_lock:
        operation.setdefault('refresh_attempts', []).append(value)
        previous = operation.get('decision', value)
        operation['decision'] = value if previous == value else 'mixed'


def try_claim_stale_refresh(source_key=None, *, target=None) -> bool:
    """Reserve the search’s optional refresh for an expired but usable archive.

    Missing archives need a download anyway. Manual requests and standalone
    lookups can refresh without using this allowance.
    """
    operation = _operation_for(source_key) if source_key is not None else _operation.get()
    if source_key is not None:
        pending = source_refresh_pending(source_key)
        with _runtime_lock:
            window = _retry_windows.get(source_key)
        if window and time.monotonic() < window[0]:
            # A newly queued manual refresh has its own generation.
            if not pending or _refresh_generation(source_key) == window[2]:
                if operation is not None:
                    _decision(operation, 'retry_wait')
                return False
        if pending:
            if operation is not None and operation.get('background'):
                _decision(operation, 'superseded')
                return False
            if operation is not None:
                _decision(operation, 'manual')
            return True
    budget = _active_budget.get()
    if budget is None and operation is not None:
        budget = operation['budget']
    if budget is not None and operation is not None and 'adapter' in operation:
        decision = background.offer(operation['adapter'], target)
        if decision:
            _decision(operation, decision)
            return False
    allowed = True if budget is None else budget.try_claim()
    if operation is not None:
        _decision(operation, 'automatic' if allowed else 'budget_deferred')
    if allowed and operation is not None:
        operation['attempted'] = True
    return allowed


def load_source_cache(
    source_key: str,
    source_cache_version: int,
) -> dict | None:
    """Return a validated cache envelope, or None on miss/incompatibility.

    Stale-but-valid files still load. Version mismatches and corrupt JSON
    are misses, not exceptions.
    """
    if not _is_safe_source_key(source_key):
        return None
    if not _is_usable_version(source_cache_version):
        return None
    directory = _configured_directory()
    if directory is None:
        return None
    path = _cache_path(directory, source_key)
    try:
        payload = json.loads(path.read_text(encoding='utf-8'))
    except (OSError, ValueError, RecursionError):
        return None
    return _observe_payload(_validated_payload(payload, source_key, source_cache_version))


def save_source_cache(
    source_key: str,
    source_cache_version: int,
    *,
    records,
    source_urls,
    coverage,
    ttl_seconds: int,
    generated_at: datetime | None = None,
) -> None:
    """Replace the archive atomically. Keep the previous file if the write fails."""
    key = _require_safe_source_key(source_key)
    version = _require_usable_version(source_cache_version)
    record_list = _require_records(records)
    urls = _require_source_urls(source_urls)
    ttl = _require_ttl_seconds(ttl_seconds)
    coverage_value = _require_json_value(coverage, field_name='coverage')
    generated = _require_generated_at(generated_at)
    payload = {
        'cache_format_version': CACHE_FORMAT_VERSION,
        'coverage': coverage_value,
        'generated_at': _format_generated_at(generated),
        'record_count': len(record_list),
        'records': record_list,
        'source_cache_version': version,
        'source_key': key,
        'source_urls': urls,
        'ttl_seconds': ttl,
    }
    if not _publication_allowed(key):
        return
    _observe_payload(payload)
    encoded = _encode_cache_json(payload)
    directory = _configured_directory()
    if directory is None:
        _complete_refresh_target(key, key + '.json')
        return
    if _atomic_write_json(
        directory, _cache_path(directory, key), encoded, tmp_prefix=f'{key}.',
    ):
        _note_saved(key, payload)
        _complete_refresh_target(key, key + '.json')
    else:
        note_failure(key, OSError('archive write'))


def load_cache_entry(
    source_key: str,
    entry_kind: str,
    entry_key: str,
    source_cache_version: int,
) -> dict | None:
    """Check the stored key as well as the filename. Expired entries can still serve as a fallback."""
    if not _is_safe_source_key(source_key):
        return None
    if not _is_safe_entry_kind(entry_kind):
        return None
    if not _is_usable_entry_key(entry_key):
        return None
    if not _is_usable_version(source_cache_version):
        return None
    directory = _configured_directory()
    if directory is None:
        return None
    path = _entry_cache_path(directory, source_key, entry_kind, entry_key)
    if path is None:
        return None
    try:
        payload = json.loads(path.read_text(encoding='utf-8'))
    except (OSError, ValueError, RecursionError):
        return None
    return _observe_payload(_validated_keyed_payload(
        payload,
        source_key,
        entry_kind,
        entry_key,
        source_cache_version,
    ))


def save_cache_entry(
    source_key: str,
    entry_kind: str,
    entry_key: str,
    source_cache_version: int,
    *,
    records,
    source_urls,
    coverage,
    ttl_seconds: int,
    generated_at: datetime | None = None,
) -> None:
    """Atomically write one keyed cache entry.

    Programmer errors raise. Filesystem errors leave any previous good file
    in place and do not propagate.
    """
    key = _require_safe_source_key(source_key)
    kind = _require_safe_entry_kind(entry_kind)
    logical_key = _require_entry_key(entry_key)
    version = _require_usable_version(source_cache_version)
    record_list = _require_records(records)
    urls = _require_source_urls(source_urls)
    ttl = _require_ttl_seconds(ttl_seconds)
    coverage_value = _require_json_value(coverage, field_name='coverage')
    generated = _require_generated_at(generated_at)
    payload = {
        'cache_format_version': CACHE_FORMAT_VERSION,
        'coverage': coverage_value,
        'entry_key': logical_key,
        'entry_kind': kind,
        'generated_at': _format_generated_at(generated),
        'record_count': len(record_list),
        'records': record_list,
        'source_cache_version': version,
        'source_key': key,
        'source_urls': urls,
        'ttl_seconds': ttl,
    }
    if not _publication_allowed(key):
        return
    _observe_payload(payload)
    encoded = _encode_cache_json(payload)
    directory = _configured_directory()
    if directory is None:
        _complete_refresh_target(key, f'{key}/{kind}/{_entry_key_digest(logical_key)}.json')
        return
    final_path = _entry_cache_path(directory, key, kind, logical_key)
    if final_path is None:
        return
    if _atomic_write_json(
        final_path.parent, final_path, encoded,
        tmp_prefix=f'{_entry_key_digest(logical_key)[:8]}.',
    ):
        _note_saved(key, payload)
        _complete_refresh_target(key, f'{key}/{kind}/{_entry_key_digest(logical_key)}.json')
    else:
        note_failure(key, OSError('archive write'))


def invalidate_cache_entry(
    source_key: str,
    entry_kind: str,
    entry_key: str,
) -> None:
    """Remove one keyed entry file. Missing files and unsafe keys are no-ops."""
    if not _is_safe_source_key(source_key):
        return
    if not _is_safe_entry_kind(entry_kind):
        return
    if not _is_usable_entry_key(entry_key):
        return
    directory = _configured_directory()
    if directory is None:
        return
    path = _entry_cache_path(directory, source_key, entry_kind, entry_key)
    if path is None:
        return
    try:
        path.unlink()
    except OSError:
        pass


def invalidate_source_cache(source_key: str) -> bool:
    """Remove one source’s files. Return False if any of its cache files remain."""
    if not _is_safe_source_key(source_key):
        return True
    directory = _configured_directory()
    if directory is None:
        return True
    archive_path = _cache_path(directory, source_key)
    _unlink_quietly(archive_path)
    keyed_cleared = _invalidate_keyed_source_tree(directory / source_key)
    return (not _is_existing_file(archive_path)) and keyed_cleared


def invalidate_all_source_caches() -> None:
    """Remove the plugin’s archives and individual entries, leaving unrelated files alone."""
    directory = _configured_directory()
    if directory is None or not directory.is_dir():
        return
    try:
        names = os.listdir(directory)
    except OSError:
        return
    for name in names:
        path = directory / name
        stem, ext = os.path.splitext(name)
        if ext == '.json' and _is_safe_source_key(stem) and path.is_file():
            try:
                path.unlink()
            except OSError:
                pass
            continue
        if path.is_dir() and _is_safe_source_key(name):
            _invalidate_keyed_source_tree(path)


def cache_is_fresh(payload: dict, *, now: datetime | None = None) -> bool:
    """Treat invalid data and entries at or past expiry as stale."""
    if payload_refresh_requested(payload):
        return False
    generated = _parse_generated_at(
        payload.get('generated_at') if isinstance(payload, dict) else None
    )
    ttl = _optional_ttl_seconds(
        payload.get('ttl_seconds') if isinstance(payload, dict) else None
    )
    if generated is None or ttl is None:
        return False
    current = _require_utc_datetime(now, field_name='now') if now is not None else (
        datetime.now(timezone.utc)
    )
    try:
        return current < generated + timedelta(seconds=ttl)
    except OverflowError:
        return False


def _configured_directory() -> Path | None:
    with _config_lock:
        return _cache_directory


def _require_absolute_directory(path: str | os.PathLike[str]) -> Path:
    text = os.fspath(path)
    if not isinstance(text, str) or not text.strip():
        raise ValueError('cache directory must be an absolute path')
    directory = Path(text)
    if not directory.is_absolute():
        raise ValueError('cache directory must be an absolute path')
    return directory


def _is_safe_source_key(source_key: str) -> bool:
    return isinstance(source_key, str) and bool(_SOURCE_KEY_RE.fullmatch(source_key))


def _require_safe_source_key(source_key: str) -> str:
    if not _is_safe_source_key(source_key):
        raise ValueError(
            'source_key must be a letter followed by letters, digits, '
            'underscores, or hyphens'
        )
    return source_key


def _is_safe_entry_kind(entry_kind: str) -> bool:
    return _is_safe_source_key(entry_kind)


def _require_safe_entry_kind(entry_kind: str) -> str:
    if not _is_safe_entry_kind(entry_kind):
        raise ValueError(
            'entry_kind must be a letter followed by letters, digits, '
            'underscores, or hyphens'
        )
    return entry_kind


def _is_usable_entry_key(entry_key: str) -> bool:
    return (
        isinstance(entry_key, str)
        and bool(entry_key)
        and entry_key == entry_key.strip()
    )


def _require_entry_key(entry_key: str) -> str:
    if not _is_usable_entry_key(entry_key):
        raise ValueError('entry_key must be a non-empty string without surrounding whitespace')
    return entry_key


def _entry_key_digest(entry_key: str) -> str:
    return hashlib.sha256(entry_key.encode('utf-8')).hexdigest()


def _is_usable_version(value) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def _require_usable_version(value) -> int:
    if not _is_usable_version(value):
        raise ValueError('source_cache_version must be an int')
    return value


def _require_records(records) -> list:
    if isinstance(records, list):
        return records
    if isinstance(records, tuple):
        return list(records)
    raise ValueError('records must be a list or tuple')


def _require_source_urls(source_urls) -> list[str]:
    if isinstance(source_urls, (str, bytes, bytearray)):
        raise ValueError('source_urls must be a sequence of strings')
    try:
        items = list(source_urls)
    except TypeError as exc:
        raise ValueError('source_urls must be a sequence of strings') from exc
    urls: list[str] = []
    for item in items:
        if not isinstance(item, str) or not item.strip() or item != item.strip():
            raise ValueError('source_urls must contain non-empty strings')
        urls.append(item)
    return urls


def _require_ttl_seconds(value) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        raise ValueError('ttl_seconds must be an int greater than or equal to zero')
    return value


def _optional_ttl_seconds(value) -> int | None:
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        return None
    return value


def _require_json_value(value, *, field_name: str):
    try:
        json.dumps(value)
    except (TypeError, ValueError) as exc:
        raise ValueError(f'{field_name} must be JSON-serializable') from exc
    return value


def _require_generated_at(value: datetime | None) -> datetime:
    if value is None:
        return datetime.now(timezone.utc).replace(microsecond=0)
    return _require_utc_datetime(value, field_name='generated_at')


def _require_utc_datetime(value: datetime, *, field_name: str) -> datetime:
    if not isinstance(value, datetime):
        raise ValueError(f'{field_name} must be a timezone-aware UTC datetime')
    if value.tzinfo is None:
        raise ValueError(f'{field_name} must be a timezone-aware UTC datetime')
    return value.astimezone(timezone.utc)


def _format_generated_at(value: datetime) -> str:
    utc = value.astimezone(timezone.utc).replace(microsecond=0)
    return utc.isoformat().replace('+00:00', 'Z')


def _parse_generated_at(value) -> datetime | None:
    if not isinstance(value, str) or not value.strip():
        return None
    text = value.strip()
    if text.endswith('Z'):
        text = text[:-1] + '+00:00'
    try:
        parsed = datetime.fromisoformat(text)
        if parsed.tzinfo is None:
            return None
        return parsed.astimezone(timezone.utc)
    except (ValueError, OverflowError):
        return None


def _cache_path(directory: Path, source_key: str) -> Path:
    return directory / f'{source_key}.json'


def _entry_cache_path(
    directory: Path,
    source_key: str,
    entry_kind: str,
    entry_key: str,
) -> Path | None:
    filename = f'{_entry_key_digest(entry_key)}.json'
    path = directory / source_key / entry_kind / filename
    if not _path_is_within(path, directory):
        return None
    return path


def _path_is_within(path: Path, directory: Path) -> bool:
    try:
        path.resolve().relative_to(directory.resolve())
    except ValueError:
        return False
    return True


def _encode_cache_json(payload: dict) -> bytes:
    return json.dumps(
        payload,
        ensure_ascii=False,
        sort_keys=True,
        indent=2,
    ).encode('utf-8') + b'\n'


def _atomic_write_json(directory, final_path, encoded, *, tmp_prefix) -> bool:
    tmp_path = None
    try:
        directory.mkdir(parents=True, exist_ok=True)
        fd, tmp_path = tempfile.mkstemp(prefix=tmp_prefix, suffix='.json.tmp', dir=str(directory))
        with os.fdopen(fd, 'wb') as handle:
            handle.write(encoded)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(tmp_path, final_path)
        return True
    except OSError:
        if tmp_path is not None:
            try:
                os.unlink(tmp_path)
            except OSError:
                pass
        return False


def _is_managed_entry_filename(name: str) -> bool:
    return bool(_ENTRY_FILENAME_RE.fullmatch(name))


def _unlink_quietly(path: Path) -> None:
    try:
        path.unlink()
    except OSError:
        pass


def _is_existing_file(path: Path) -> bool:
    try:
        return path.is_file()
    except OSError:
        return True


def _managed_keyed_files_remain(source_dir: Path) -> bool:
    """Check for hashed JSON entries that survived cleanup."""
    if not source_dir.is_dir():
        return False
    try:
        names = os.listdir(source_dir)
    except OSError:
        return True
    for name in names:
        kind_dir = source_dir / name
        if not kind_dir.is_dir() or not _is_safe_entry_kind(name):
            continue
        try:
            filenames = os.listdir(kind_dir)
        except OSError:
            return True
        for filename in filenames:
            if not _is_managed_entry_filename(filename):
                continue
            if _is_existing_file(kind_dir / filename):
                return True
    return False


def _invalidate_keyed_source_tree(source_dir: Path) -> bool:
    """Delete only recognized entry files and remove directories once empty."""
    if not source_dir.is_dir():
        return True
    try:
        names = os.listdir(source_dir)
    except OSError:
        return not _managed_keyed_files_remain(source_dir)
    for name in names:
        kind_dir = source_dir / name
        if not kind_dir.is_dir() or not _is_safe_entry_kind(name):
            continue
        try:
            filenames = os.listdir(kind_dir)
        except OSError:
            continue
        for filename in filenames:
            if not _is_managed_entry_filename(filename):
                continue
            path = kind_dir / filename
            if not path.is_file():
                continue
            _unlink_quietly(path)
        try:
            os.rmdir(kind_dir)
        except OSError:
            pass
    try:
        os.rmdir(source_dir)
    except OSError:
        pass
    return not _managed_keyed_files_remain(source_dir)


def _validated_payload(
    payload,
    source_key: str,
    source_cache_version: int,
) -> dict | None:
    if not isinstance(payload, dict):
        return None
    if set(payload) != _ENVELOPE_FIELDS:
        return None
    version = payload.get('cache_format_version')
    if not _is_usable_version(version) or version != CACHE_FORMAT_VERSION:
        return None
    if payload.get('source_key') != source_key:
        return None
    if payload.get('source_cache_version') != source_cache_version:
        return None
    if not _is_usable_version(payload.get('source_cache_version')):
        return None
    generated = _parse_generated_at(payload.get('generated_at'))
    if generated is None:
        return None
    ttl = _optional_ttl_seconds(payload.get('ttl_seconds'))
    if ttl is None:
        return None
    urls = payload.get('source_urls')
    if not isinstance(urls, list) or any(
        not isinstance(item, str) or not item.strip() or item != item.strip()
        for item in urls
    ):
        return None
    records = payload.get('records')
    if not isinstance(records, list):
        return None
    record_count = payload.get('record_count')
    if not _is_usable_version(record_count) or record_count != len(records):
        return None
    if 'coverage' not in payload:
        return None
    try:
        json.dumps(payload['coverage'])
    except (TypeError, ValueError):
        return None
    return payload


def _validated_keyed_payload(
    payload,
    source_key: str,
    entry_kind: str,
    entry_key: str,
    source_cache_version: int,
) -> dict | None:
    if not isinstance(payload, dict):
        return None
    if set(payload) != _KEYED_ENVELOPE_FIELDS:
        return None
    version = payload.get('cache_format_version')
    if not _is_usable_version(version) or version != CACHE_FORMAT_VERSION:
        return None
    if payload.get('source_key') != source_key:
        return None
    if payload.get('entry_kind') != entry_kind:
        return None
    if payload.get('entry_key') != entry_key:
        return None
    if payload.get('source_cache_version') != source_cache_version:
        return None
    if not _is_usable_version(payload.get('source_cache_version')):
        return None
    generated = _parse_generated_at(payload.get('generated_at'))
    if generated is None:
        return None
    ttl = _optional_ttl_seconds(payload.get('ttl_seconds'))
    if ttl is None:
        return None
    urls = payload.get('source_urls')
    if not isinstance(urls, list) or any(
        not isinstance(item, str) or not item.strip() or item != item.strip()
        for item in urls
    ):
        return None
    records = payload.get('records')
    if not isinstance(records, list):
        return None
    record_count = payload.get('record_count')
    if not _is_usable_version(record_count) or record_count != len(records):
        return None
    if 'coverage' not in payload:
        return None
    try:
        json.dumps(payload['coverage'])
    except (TypeError, ValueError):
        return None
    return payload

# Keep the refresh queue separate from the data it replaces. Remove each
# file from the queue only after its replacement has been saved.
_refresh_lock = threading.RLock()
_memory_refresh_requests = {}
_memory_refresh_generations = {}


def _refresh_path(directory, source_key):
    return directory / (source_key + '.refresh-request')


def _read_refresh_targets(source_key):
    directory = _configured_directory()
    if directory is None:
        return set(_memory_refresh_requests.get(source_key, ()))
    try:
        data = json.loads(_refresh_path(directory, source_key).read_text(encoding='utf-8'))
        if not isinstance(data, dict):
            return set()
        if data.get('source_key') != source_key or data.get('version') != 1:
            return set()
        targets = data['targets']
        if not isinstance(targets, list) or not all(isinstance(t, str) for t in targets):
            return set()
        return set(targets)
    except (OSError, ValueError, TypeError, KeyError, RecursionError):
        return set()


def _write_refresh_targets(source_key, targets, generation=None):
    directory = _configured_directory()
    if directory is None:
        _memory_refresh_requests[source_key] = set(targets)
        if generation is not None:
            _memory_refresh_generations[source_key] = generation
        return True
    path = _refresh_path(directory, source_key)
    if not targets:
        try:
            path.unlink(missing_ok=True)
            return True
        except OSError:
            return False
    return _atomic_write_json(directory, path, _encode_cache_json({
        'version': 1, 'source_key': source_key, 'targets': sorted(targets),
        'generation': generation or _refresh_generation(source_key),
    }), tmp_prefix=source_key + '.refresh.')


def request_source_refresh(source_key):
    """Record which files need updating. Keep the old data until a replacement is ready."""
    key = _require_safe_source_key(source_key)
    with _refresh_lock:
        if _read_refresh_targets(key):
            return _write_refresh_targets(key, _read_refresh_targets(key), uuid.uuid4().hex)
        directory = _configured_directory()
        targets = set()
        if directory is not None:
            archive = _cache_path(directory, key)
            if archive.is_file():
                targets.add(archive.relative_to(directory).as_posix())
            source_dir = directory / key
            if source_dir.is_dir():
                for kind in source_dir.iterdir():
                    if kind.is_dir() and _is_safe_entry_kind(kind.name):
                        for path in kind.iterdir():
                            if path.is_file() and _is_managed_entry_filename(path.name):
                                targets.add(path.relative_to(directory).as_posix())
        return _write_refresh_targets(key, targets or {'*'}, uuid.uuid4().hex)


def source_refresh_pending(source_key):
    if not _is_safe_source_key(source_key):
        return False
    with _refresh_lock:
        return bool(_read_refresh_targets(source_key))


def payload_refresh_requested(payload):
    """Whether this particular archive/keyed entry is a manual refresh target."""
    if not isinstance(payload, dict):
        return False
    key = payload.get('source_key')
    if not _is_safe_source_key(key):
        return False
    if 'entry_kind' in payload:
        if (not _is_safe_entry_kind(payload['entry_kind'])
                or not _is_usable_entry_key(payload.get('entry_key'))):
            return False
        target = f"{key}/{payload['entry_kind']}/{_entry_key_digest(payload['entry_key'])}.json"
    else:
        target = key + '.json'
    with _refresh_lock:
        pending = _read_refresh_targets(key)
        return '*' in pending or target in pending


def _complete_refresh_target(source_key, target):
    # Called only after a validated source record was successfully published.
    with _refresh_lock:
        if not _publication_allowed(source_key):
            return
        pending = _read_refresh_targets(source_key)
        if not pending:
            return
        pending.discard('*')
        pending.discard(target)
        _write_refresh_targets(source_key, pending)

def _refresh_generation(source_key):
    directory = _configured_directory()
    if directory is None:
        return _memory_refresh_generations.get(source_key)
    try:
        return json.loads(_refresh_path(directory, source_key).read_text(encoding='utf-8')).get('generation')
    except (OSError, ValueError, AttributeError, RecursionError):
        return None


def _operation_for(source_key):
    operation = _operation.get()
    if operation is not None and operation['key'] == source_key:
        return operation
    # Workers fetching individual years share the source's active operation.
    with _runtime_lock:
        return _background_operations.get(source_key) or _active_operations.get(source_key)


def _publication_allowed(source_key):
    operation = _operation_for(source_key)
    return operation is None or operation['key'] != source_key or _refresh_generation(source_key) in (None, operation['generation'])


def note_failure(key, error):
    """Retain a short reason even when a source falls back to its old data."""
    try:
        operation = _operation_for(key)
        if operation is not None and 'request_start' in operation:
            from .archive_status import failure_reason
            operation.setdefault('failure', failure_reason(error))
    except Exception:
        # A diagnostic must never break a source's fallback.
        pass


def retry_seconds(key):
    with _runtime_lock:
        window = _retry_windows.get(key)
    return max(0, window[0] - time.monotonic()) if window else 0


def _update_retry_window(operation):
    key = operation['key']
    with _runtime_lock:
        if 'failure' in operation:
            previous = _retry_windows.get(key)
            level = min(previous[1] + 1, len(_RETRY_DELAYS) - 1) if previous else 0
            _retry_windows[key] = (time.monotonic() + _RETRY_DELAYS[level],
                                   level, operation['generation'])
        elif 'saved_at' in operation:
            _retry_windows.pop(key, None)


def note_request(key):
    """Year and detail workers share the first network timestamp for this source."""
    with _runtime_lock:
        operation = _operation_for(key)
        if operation is not None:
            operation['requests'] = operation.get('requests', 0) + 1
            operation.setdefault('request_start', time.monotonic())


def _note_saved(key, payload):
    operation = _operation_for(key)
    if operation is not None and 'request_start' in operation:
        operation['writes'] = operation.get('writes', 0) + 1
        operation['saved_at'] = time.monotonic()
        operation['saved_generation'] = max(operation.get('saved_generation', ''), payload['generated_at'])


def _observe_payload(payload):
    operation = _operation_for(payload.get('source_key')) if isinstance(payload, dict) else None
    if isinstance(payload, dict) and operation is not None and payload.get('source_key') == operation['key']:
        target = (payload.get('entry_kind'), payload.get('entry_key'))
        operation['payloads'][target] = payload
    return payload


def _finish_operation(operation):
    key = operation["key"]
    if 'request_start' in operation:
        try:
            _update_retry_window(operation)
            from . import archive_status
            archive_status.finish(operation)
        except Exception:
            # Diagnostic storage must never discard results or strand a lock.
            pass
    if getattr(operation['budget'], 'trace', None):
        try:
            operation['retry_seconds'] = int(retry_seconds(key))
            operation['due_seen'] = sum(not cache_is_fresh(p)
                                        for p in operation['payloads'].values())
            support_log.cache_result(operation)
        except Exception:
            # Logging cannot interfere with releasing this source.
            pass


def source_runtime_guard(module, function):
    """Check for expired data on the worker to keep the preferences dialog responsive."""
    gate = _source_gates.setdefault(module.SOURCE_KEY, threading.RLock())
    def run(*args, **kwargs):
        key = module.SOURCE_KEY
        active = _operation.get()
        if active is not None and active['key'] == key:
            return function(*args, **kwargs)
        if source_refresh_pending(key):
            background.manual_priority(key)
        generation = _refresh_generation(key)
        with _runtime_lock:
            changed = key in _changed
            _changed.discard(key)
            state = _runtime_states.get(key)
        pending = source_refresh_pending(key)
        stale = state is not None and any(not cache_is_fresh(p) for p in state['payloads'].values())
        eligible = stale and time.monotonic() >= state['retry_after']
        if eligible and (retry_seconds(key) or background.pending(key)):
            eligible = False
        if changed or pending or eligible or (state is not None and state['generation'] != generation):
            module._reset_runtime_state()
            if key == 'pulitzer' and pending:
                module.mark_official_refresh_requested()
        operation = {'key': key, 'generation': generation, 'payloads': {}, 'attempted': False, 'budget': _active_budget.get(), 'adapter': module}
        if pending:
            operation['decision'] = 'manual'
        elif stale and not eligible:
            operation['decision'] = 'in_progress' if background.pending(key) else 'retry_wait'
        token = _operation.set(operation)
        with _runtime_lock:
            _active_operations[key] = operation
        try:
            return function(*args, **kwargs)
        except Exception as error:
            note_failure(key, error)
            raise
        finally:
            _finish_operation(operation)
            _operation.reset(token)
            with _runtime_lock:
                _active_operations.pop(key, None)
            if _refresh_generation(key) not in (None, generation):
                module._reset_runtime_state()
                with _runtime_lock:
                    _runtime_states.pop(key, None)
            elif operation['payloads']:
                remains_stale = any(not cache_is_fresh(p) for p in operation['payloads'].values())
                retry_after = time.monotonic() + 60 if remains_stale and operation['attempted'] else 0
                with _runtime_lock:
                    _runtime_states[key] = dict(payloads=operation['payloads'], generation=_refresh_generation(key), retry_after=retry_after)
    @wraps(function)
    def guarded(*args, **kwargs):
        active = _operation.get()
        if active is not None and active['key'] == module.SOURCE_KEY:
            return function(*args, **kwargs)
        with gate:
            return run(*args, **kwargs)
    return guarded


def _coordinated_publication(function):
    @wraps(function)
    def publish(*args, **kwargs):
        # Only JSON publication is locked, never retrieval or source parsing.
        with _refresh_lock:
            return function(*args, **kwargs)
    return publish


save_source_cache = _coordinated_publication(save_source_cache)
save_cache_entry = _coordinated_publication(save_cache_entry)


def try_reset_source_runtime(module, reset):
    """Clear idle RAM immediately, but defer if any retrieval lock is held."""
    gate = _source_gates.setdefault(module.SOURCE_KEY, threading.RLock())
    locks = [gate] + [value for name, value in vars(module).items()
                      if name.endswith('lock') and hasattr(value, 'acquire')]
    acquired = []
    try:
        for lock in locks:
            if not lock.acquire(blocking=False):
                return False
            acquired.append(lock)
        reset()
        with _runtime_lock:
            _runtime_states.pop(module.SOURCE_KEY, None)
        return True
    finally:
        for lock in reversed(acquired):
            lock.release()
