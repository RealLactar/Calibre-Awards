"""National Book Foundation winners and finalists packaged with the plugin."""

from __future__ import annotations

import json
import re
import threading
import unicodedata
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urlsplit

from ..model import AwardResult

SOURCE_KEY = 'national_book_awards'
SOURCE_NAME = 'National Book Foundation'
SOURCE_HOME_URL = 'https://www.nationalbook.org/national-book-awards/years/'
AWARD_NAME = 'National Book Award'
CATEGORIES = (
    'Fiction', 'Nonfiction', 'Poetry', 'Translated Literature',
    "Young People's Literature",
)
FIRST_YEAR = 2018
LAST_YEAR = 2026
_ARCHIVE_PATH = 'awards/data/national_book_awards.json'
_PUNCTUATION = str.maketrans({'’': "'", '‘': "'", '“': '"', '”': '"',
                             '–': '-', '—': '-'})


class NationalBookAwardsSourceError(RuntimeError):
    """The packaged Foundation archive could not be read or validated."""


@dataclass(frozen=True, slots=True)
class _Record:
    result: AwardResult
    authors: frozenset[str]
    translators: frozenset[str]


_records: tuple[_Record, ...] | None = None
_reload_requested = True
_lock = threading.Lock()


def _key(value: str) -> str:
    return ' '.join(unicodedata.normalize('NFC', value).translate(
        _PUNCTUATION).casefold().split())


def _names(value: list) -> frozenset[str]:
    if not isinstance(value, list) or any(
        not isinstance(name, str) or not name.strip() or '&' in name
        for name in value
    ):
        raise ValueError('invalid name list')
    names = frozenset(map(_key, value))
    if len(names) != len(value):
        raise ValueError('duplicate contributor')
    return names


def _official_url(value: str) -> str:
    url = urlsplit(value)
    if (url.scheme != 'https' or url.netloc != 'www.nationalbook.org'
            or not url.path.strip('/') or value != value.strip()):
        raise ValueError('missing or invalid Foundation source URL')
    return value


def _parse_slate(slate: dict, year: int, category: str) -> tuple[_Record, ...]:
    source_url = _official_url(slate['source_url'])
    translated = category == 'Translated Literature'
    records = {}
    for row in slate['records']:
        status = row['status']
        if status not in {'Winner', 'Finalist'}:
            raise ValueError('unsupported distinction')
        authors = _names(row['authors'])
        contributor_names = row.get('translators', [])
        translators = _names(contributor_names)
        if not authors or bool(translators) != translated or authors & translators:
            raise ValueError('missing or inconsistent contributor roles')
        result = AwardResult(
            work_title=row['title'],
            work_author=' & '.join(row['authors']),
            award_name=AWARD_NAME,
            award_year=year,
            category=category,
            status=status,
            rank=None,
            source_name=SOURCE_NAME,
            source_url=_official_url(row.get('source_url', source_url)),
            source_details=tuple(f'Translated by {name}' for name in contributor_names),
        )
        identity = (_key(result.work_title), authors)
        previous = records.get(identity)
        if previous is not None and previous.translators != translators:
            raise ValueError('conflicting translation credits')
        if previous is None or (previous.result.status == 'Finalist' and status == 'Winner'):
            records[identity] = _Record(result, authors, translators)
    statuses = sorted(record.result.status for record in records.values())
    if statuses != ['Finalist'] * 4 + ['Winner']:
        raise ValueError(f'incomplete or inconsistent {year} {category} slate')
    return tuple(records.values())


def _parse_archive(payload: dict) -> tuple[_Record, ...]:
    if payload['schema'] != 1:
        raise ValueError('unsupported archive schema')
    missing = {(year, category) for year in range(FIRST_YEAR, LAST_YEAR + 1)
               for category in CATEGORIES}
    records = []
    for slate in payload['slates']:
        year, category = slate['year'], slate['category']
        if type(year) is not int or (year, category) not in missing:
            raise ValueError('unexpected or duplicate annual slate')
        missing.remove((year, category))
        records.extend(_parse_slate(slate, year, category))
    if missing:
        raise ValueError(f'missing annual slates: {sorted(missing)}')
    return tuple(records)


def _read_archive() -> bytes:
    load_resource = globals().get('get_resources')
    if load_resource is not None:
        return load_resource(_ARCHIVE_PATH)
    return (Path(__file__).resolve().parents[2] / _ARCHIVE_PATH).read_bytes()


def _get_records() -> tuple[_Record, ...]:
    global _records, _reload_requested
    with _lock:
        if _records is not None and not _reload_requested:
            return _records
        try:
            candidate = _parse_archive(json.loads(_read_archive()))
        except (OSError, ValueError, TypeError, KeyError, AttributeError) as exc:
            if _records is None:
                raise NationalBookAwardsSourceError(
                    f'National Book Awards archive could not be loaded: {exc}'
                ) from exc
        else:
            _records = candidate
        _reload_requested = False
        return _records


def _reset_runtime_state() -> None:
    """Queue revalidation while retaining the last successfully loaded archive."""
    global _reload_requested
    with _lock:
        _reload_requested = True


def lookup(title: str, author: str, series: str | None = None) -> list[AwardResult]:
    title_key = _key(title)
    author_parts = tuple(map(_key, re.split(r'\s+&\s+', author)))
    if not title_key or '' in author_parts:
        raise ValueError('title and author must be non-empty')
    credited = frozenset(author_parts)
    if len(credited) != len(author_parts):
        return []
    return [
        record.result for record in _get_records()
        if title_key == _key(record.result.work_title)
        and record.authors <= credited <= record.authors | record.translators
    ]
