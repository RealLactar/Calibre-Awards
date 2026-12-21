"""Private, one-shot reproduction data for matching and write-back failures.

Saved and editor OPFs distinguish persisted metadata from unsaved input.
Custom fields and comments can contain arbitrary private information. JSON
keeps the exact lookup, preferences, matches and editor outcome. The scoped
log explains source behavior without exposing other checks. Never copy the
whole session log, library database, cover files, ebook files or web pages.
This unencrypted ZIP persists after cancellation or restart until deleted
or replaced. The user decides whether to share it. Keep the preferences
warning and README in sync with every change to the capture contents.
"""
from contextvars import ContextVar
from dataclasses import asdict
from datetime import datetime, timezone
from enum import Enum
import json
import os
from pathlib import Path
from tempfile import NamedTemporaryFile
from threading import Lock
from zipfile import BadZipFile, ZipFile, ZIP_DEFLATED

FILENAME = 'calibre-awards-book.zip'
FIELDS = ('title', 'title_sort', 'authors', 'author_sort', 'series', 'series_index',
          'publisher', 'languages', 'tags', 'identifiers', 'comments', 'rating',
          'pubdate', 'timestamp')
_lock = Lock()
_pending = None
_generation = 0
_status = ''
active = ContextVar('awards_book_case', default=None)


def arm(folder=None):
    global _pending
    with _lock:
        _pending = folder


def armed():
    return _pending is not None


def status():
    return _status


def take():
    global _pending, _generation, _status
    with _lock:
        if _pending is None:
            return None
        folder, _pending = _pending, None
        _generation += 1
        _status = 'Capturing one book…'
        return Case(folder / FILENAME, _generation)


def clear(folder):
    global _generation, _status, _pending
    with _lock:
        # Invalidate queued and in-flight captures even if deletion fails.
        _generation += 1
        _pending = None
        _status = ''
        if folder.is_symlink():
            raise OSError('Unsafe folder')
        (folder / FILENAME).unlink(missing_ok=True)


def shareable(folder):
    """Avoid offering the previous book while a new capture is pending or failed."""
    path = folder / FILENAME
    with _lock:
        if (_pending is not None or _status.startswith(('Capturing', 'Capture failed'))
                or folder.is_symlink() or path.is_symlink() or not path.is_file()):
            return None
        try:
            with ZipFile(path) as archive:
                if not {'case.json', 'check.log'}.issubset(archive.namelist()):
                    return None
                info = json.loads(archive.read('case.json'))
                if not isinstance(info, dict) or info.get('outcome') in (None, 'started'):
                    return None
        except (OSError, ValueError, RuntimeError, BadZipFile, KeyError):
            return None
        return path


def _json_value(value):
    if isinstance(value, Enum):
        return value.name
    if isinstance(value, datetime):
        return value.isoformat()
    if isinstance(value, (tuple, set, frozenset)):
        return list(value)
    return '<unsupported value>'


class Case:
    def __init__(self, path, generation):
        self.path = path
        self.generation = generation
        self.files = {}
        self.events = []
        self.data = dict(schema=1, utc=datetime.now(timezone.utc).isoformat(),
                         warnings=[], editor={}, custom={}, outcome='started')

    def capture(self, dialog, widget_key, serialize):
        """Run on the GUI thread. Serialize detached metadata copies only."""
        warnings = self.data['warnings']
        edited = None
        try:
            saved = dialog.db.new_api.get_metadata(dialog.book_id, get_cover=False,
                                                   get_user_categories=False)
            edited = saved.deepcopy_metadata()
            self.data['formats'] = list(saved.formats or ())
            original = saved.deepcopy_metadata()
            original.cover = None
            self.files['saved.opf'] = serialize(original)
        except Exception as exc:
            warnings.append('saved.opf: ' + type(exc).__name__)
        for field in FIELDS:
            try:
                value = getattr(dialog, field).current_val
                self.data['editor'][field] = value
                if edited is not None:
                    edited.set(field, value)
            except Exception as exc:
                warnings.append(field + ': ' + type(exc).__name__)
        for widget in getattr(dialog, 'custom_metadata_widgets', ()) or ():
            try:
                key = widget_key(widget)
                if not key or not key.startswith('#'):
                    continue
                kind = (getattr(widget, 'col_metadata', None) or {}).get('datatype')
                if kind == 'composite':
                    continue
                value = widget.getter()
                self.data['custom'][key] = dict(datatype=kind, value=value)
                if edited is not None:
                    if kind == 'series' and isinstance(value, tuple):
                        edited.set(key, value[0], extra=value[1])
                    else:
                        edited.set(key, value)
            except Exception as exc:
                warnings.append('custom column: ' + type(exc).__name__)
        if edited is not None:
            try:
                edited.cover = None
                self.files['editor.opf'] = serialize(edited)
            except Exception as exc:
                warnings.append('editor.opf: ' + type(exc).__name__)

    def results(self, report):
        try:
            self.data['matches'] = [asdict(a) for a in report.assessments]
            self.data['failed_sources'] = [dict(source=f.source_name, error=f.error_type)
                                           for f in report.failures]
        except Exception:
            self.data['warnings'].append('Incomplete result details')
        self.save(outcome='lookup completed')

    def save(self, **updates):
        global _status
        with _lock:
            if self.generation != _generation:
                return
        tmp = None
        try:
            self.data.update(updates)
            if self.path.parent.is_symlink():
                raise OSError('Unsafe folder')
            self.path.parent.mkdir(parents=True, exist_ok=True)
            with NamedTemporaryFile(dir=self.path.parent, delete=False) as stream:
                tmp = Path(stream.name)
                with ZipFile(stream, 'w', ZIP_DEFLATED) as archive:
                    for name, content in self.files.items():
                        archive.writestr(name, content)
                    archive.writestr('case.json', json.dumps(self.data, ensure_ascii=False,
                                     default=_json_value, indent=2))
                    archive.writestr('check.log', ''.join(json.dumps(e) + '\n' for e in self.events))
            with _lock:
                if self.generation == _generation:
                    os.replace(tmp, self.path)
                    tmp = None
                    _status = ('Partial capture. See warnings in case.json.' if self.data['warnings']
                               else 'Saved ' + FILENAME)
        except Exception:
            with _lock:
                if self.generation == _generation:
                    _status = 'Capture failed. Any existing ZIP is from an earlier check.'
        finally:
            if tmp:
                try:
                    tmp.unlink(missing_ok=True)
                except OSError:
                    pass
