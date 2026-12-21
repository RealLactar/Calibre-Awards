"""Read the SFWA Finalists directory one year at a time.

Check every year and category before replacing a saved archive. Keep the
older category parsers for historical pages and version 2 cache records.
"""

from __future__ import annotations

import re
import threading
import unicodedata
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass
from html.parser import HTMLParser
from http.cookiejar import CookieJar
from urllib.parse import urljoin, urlsplit

from .. import cache
from ..matching import normalize_title_conjunctions
from ..model import AwardResult

TIMEOUT_SECONDS = 30
FINALISTS_URL = 'https://sfwa.org/nebulas/finalists/'
SOURCE_HOME_URL = FINALISTS_URL
SOURCE_KEY = 'nebula'
# Version 1 could mistake a title's ", by ..." for its author, even when
# the archive provided a separate nominee-author link. Reparse that archive.
CACHE_VERSION = 2
# Stagger weekly updates so several archives don’t expire together.
CACHE_BASE_TTL_SECONDS = 7 * 24 * 60 * 60
CACHE_REFRESH_OFFSET_SECONDS = 0
CACHE_TTL_SECONDS = CACHE_BASE_TTL_SECONDS + CACHE_REFRESH_OFFSET_SECONDS

CATEGORY_BEST_NOVEL = 'Best Novel'
CATEGORY_BEST_NOVELLA = 'Best Novella'
CATEGORY_BEST_NOVELETTE = 'Best Novelette'
CATEGORY_BEST_SHORT_STORY = 'Best Short Story'
CATEGORY_BEST_POEM = 'Best Poem'
NORTON_AWARD_NAME = 'Andre Norton Award'
NORTON_CATEGORY = 'Middle Grade and Young Adult Fiction'
AWARD_NAME_NEBULA = 'Nebula Award'

BEST_NOVEL_URL = 'https://nebulas.sfwa.org/award/best-novel/'
BEST_NOVELLA_URL = 'https://nebulas.sfwa.org/award/best-novella/'
BEST_NOVELETTE_URL = 'https://nebulas.sfwa.org/award/best-novelette/'
BEST_SHORT_STORY_URL = 'https://nebulas.sfwa.org/award/best-short-story/'
BEST_POEM_URL = 'https://nebulas.sfwa.org/award/best-poem/'
NORTON_URL = 'https://nebulas.sfwa.org/award/andre-norton-award/'

_BROWSER_HEADERS = {
    'User-Agent': (
        'Mozilla/5.0 (Windows NT 10.0; Win64; x64) '
        'AppleWebKit/537.36 (KHTML, like Gecko) '
        'Chrome/122.0.0.0 Safari/537.36'
    ),
    'Accept': (
        'text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8'
    ),
    'Accept-Language': 'en-US,en;q=0.9',
    'Accept-Encoding': 'identity',
}

_NEXT_LINK_RE = re.compile(
    r'<link[^>]+rel=["\']next["\'][^>]*href=["\']([^"\']+)["\']'
    r'|<link[^>]+href=["\']([^"\']+)["\'][^>]*rel=["\']next["\']',
    re.IGNORECASE,
)
_H2_YEAR_RE = re.compile(r'<h2[^>]*>\s*(\d{4})\s*</h2>', re.IGNORECASE)
_COMPACT_CITATION_RE = re.compile(
    r'^(?P<title>.+?),\s*by\s+(?P<author>.+?)(?:\s*\((?P<publisher>.*)\))?\s*$',
    re.IGNORECASE | re.DOTALL,
)
_INITIALS_SPACE_RE = re.compile(r'\b([A-Za-z])\.\s+')
_QUOTE_CHARS = '"“”\'‘’«»'
_CALIBRE_AMP_PLACEHOLDER = '\uffff'
_UNSAFE_AUTHOR_ROLE_RE = re.compile(
    r'\b(?:'
    r'with|translated\s+by|edited\s+by|editors?|introduction\s+by'
    r')\b',
    re.IGNORECASE,
)
_GENERATIONAL_SUFFIX_RE = re.compile(
    r'^(?:Jr\.?|Sr\.?|II|III|IV)$',
    re.IGNORECASE,
)
# Official Best Novella 1990 archive row omits the nominee-author link.
# The official nominated-work page identifies The Hemingway Hoax as a
# work by Joe Haldeman and as Winner, Best Novella in 1990.
_MISSING_AUTHOR_OVERRIDES: dict[tuple[str, int, str], str] = {
    (
        CATEGORY_BEST_NOVELLA,
        1990,
        'https://nebulas.sfwa.org/nominated-work/hemingway-hoax/',
    ): 'Joe Haldeman',
}


class NebulaSourceError(RuntimeError):
    """Raised when the official Nebula site blocks or fails retrieval."""


@dataclass(frozen=True, slots=True)
class _NebulaAwardConfig:
    key: str
    archive_url: str
    award_name: str
    category: str
    status_labels: tuple[str, ...]
    first_year: int
    winner_year_optional: bool = False
    no_work_winner_years: frozenset[int] = frozenset()


@dataclass(frozen=True, slots=True)
class _ParsedRecord:
    award_year: int
    award_name: str
    category: str
    status: str
    work_title: str
    work_author: str
    source_url: str | None


# SFWA's new directory omits the 1990 novella winner. The older work page
# names Haldeman and the category page credits Asimov's Magazine.
# See tests/fixtures/nebula/hemingway_provenance.md for the edition details.
_HEMINGWAY_PROVENANCE = (
    'https://nebulas.sfwa.org/nominated-work/hemingway-hoax/',
    'https://nebulas.sfwa.org/award/best-novella/page/3/',
)
_HEMINGWAY_1990 = _ParsedRecord(
    award_year=1990,
    award_name=AWARD_NAME_NEBULA,
    category=CATEGORY_BEST_NOVELLA,
    status='Winner',
    work_title='The Hemingway Hoax',
    work_author='Joe Haldeman',
    source_url=_HEMINGWAY_PROVENANCE[0],
)
_HEMINGWAY_VERSION_NOTE = (
    "Awarded work: the shorter novella version published in Asimov's Magazine, "
    'not the expanded novel. Title and author alone do not verify the edition. '
    'Reviewed historical SFWA supplement; corroborating category archive: '
    + _HEMINGWAY_PROVENANCE[1]
)


_PARSED_STATUSES = frozenset({'Winner', 'Nominated', 'Finalist'})
_RECORD_CACHE_FIELDS = (
    'award_year',
    'award_name',
    'category',
    'status',
    'work_title',
    'work_author',
    'source_url',
)


_BEST_NOVEL_CONFIG = _NebulaAwardConfig(
    key='best-novel',
    archive_url=BEST_NOVEL_URL,
    award_name=AWARD_NAME_NEBULA,
    category=CATEGORY_BEST_NOVEL,
    status_labels=(CATEGORY_BEST_NOVEL,),
    first_year=1965,
)
_BEST_NOVELLA_CONFIG = _NebulaAwardConfig(
    key='best-novella',
    archive_url=BEST_NOVELLA_URL,
    award_name=AWARD_NAME_NEBULA,
    category=CATEGORY_BEST_NOVELLA,
    status_labels=(CATEGORY_BEST_NOVELLA,),
    first_year=1965,
)
_BEST_NOVELETTE_CONFIG = _NebulaAwardConfig(
    key='best-novelette',
    archive_url=BEST_NOVELETTE_URL,
    award_name=AWARD_NAME_NEBULA,
    category=CATEGORY_BEST_NOVELETTE,
    status_labels=(CATEGORY_BEST_NOVELETTE,),
    first_year=1965,
)
_BEST_SHORT_STORY_CONFIG = _NebulaAwardConfig(
    key='best-short-story',
    archive_url=BEST_SHORT_STORY_URL,
    award_name=AWARD_NAME_NEBULA,
    category=CATEGORY_BEST_SHORT_STORY,
    status_labels=(CATEGORY_BEST_SHORT_STORY,),
    first_year=1965,
    # Official 1970 archive lists a starred "No award" row, not a work.
    no_work_winner_years=frozenset({1970}),
)
_BEST_POEM_CONFIG = _NebulaAwardConfig(
    key='best-poem',
    archive_url=BEST_POEM_URL,
    award_name=AWARD_NAME_NEBULA,
    category=CATEGORY_BEST_POEM,
    status_labels=(CATEGORY_BEST_POEM,),
    first_year=2025,
)
_NORTON_CONFIG = _NebulaAwardConfig(
    key='norton',
    archive_url=NORTON_URL,
    award_name=NORTON_AWARD_NAME,
    category=NORTON_CATEGORY,
    status_labels=(
        'Andre Norton Nebula Award for Middle Grade and Young Adult Fiction',
        'The Andre Norton Award for Middle Grade and Young Adult Fiction',
        'Andre Norton Award for Young Adult Science Fiction and Fantasy',
    ),
    first_year=2005,
    # Some Norton winner lines omit the year.
    winner_year_optional=True,
)
_AWARD_CONFIGS: tuple[_NebulaAwardConfig, ...] = (
    _BEST_NOVEL_CONFIG,
    _BEST_NOVELLA_CONFIG,
    _BEST_NOVELETTE_CONFIG,
    _BEST_SHORT_STORY_CONFIG,
    _BEST_POEM_CONFIG,
    _NORTON_CONFIG,
)


def _build_opener() -> urllib.request.OpenerDirector:
    return urllib.request.build_opener(
        urllib.request.HTTPCookieProcessor(CookieJar())
    )


def _read_response_body(response) -> str:
    return response.read().decode('utf-8', errors='replace')


def _fetch_html(opener: urllib.request.OpenerDirector, url: str) -> str:
    request = urllib.request.Request(url, headers=dict(_BROWSER_HEADERS))
    try:
        cache.note_request(SOURCE_KEY)
        with opener.open(request, timeout=TIMEOUT_SECONDS) as response:
            status = getattr(response, 'status', None) or response.getcode()
            html = _read_response_body(response)
            final_url = response.geturl()
            if url.startswith((FINALISTS_URL, WORKS_URL)) and (
                urlsplit(final_url).scheme != 'https' or
                urlsplit(final_url).netloc != 'sfwa.org'
                or urlsplit(final_url).path != urlsplit(url).path
            ):
                raise NebulaSourceError(
                    f'Nebula directory redirected outside archive: {url} -> {final_url}'
                )
    except urllib.error.HTTPError as exc:
        try:
            body = _read_response_body(exc)
            raise NebulaSourceError(
                f'Nebula request failed with HTTP {exc.code} for {url}'
                + (f': {body[:200].strip()}' if body.strip() else '')
            ) from exc
        finally:
            exc.close()
    except urllib.error.URLError as exc:
        raise NebulaSourceError(
            f'Nebula request failed for {url}: {exc.reason}'
        ) from exc

    if status != 200:
        raise NebulaSourceError(
            f'Nebula request failed with HTTP {status} for {url}'
        )
    return html


def _next_page_url(html: str) -> str | None:
    match = _NEXT_LINK_RE.search(html)
    if not match:
        return None
    return match.group(1) or match.group(2)


def _fetch_category_pages(
    opener: urllib.request.OpenerDirector,
    config: _NebulaAwardConfig,
) -> list[tuple[str, str]]:
    """Return list of (page_url, html) following official rel=next links."""
    pages: list[tuple[str, str]] = []
    url: str | None = config.archive_url
    seen: set[str] = set()
    while url and url not in seen:
        seen.add(url)
        html = _fetch_html(opener, url)
        pages.append((url, html))
        nxt = _next_page_url(html)
        url = urljoin(url, nxt) if nxt else None
    if not pages:
        raise NebulaSourceError(
            f'Nebula {config.category} archive returned no pages'
        )
    return pages


_pages_cache: dict[str, tuple[tuple[str, str], ...]] = {}
_records_cache: dict[str, tuple[_ParsedRecord, ...]] = {}
_category_locks: dict[str, threading.Lock] = {}
_category_locks_guard = threading.RLock()
_archive_lock = threading.RLock()
# Limit simultaneous requests to SFWA.
_MAX_CATEGORY_WORKERS = 2


def _reset_runtime_state() -> None:
    """Clear in-process caches. Does not delete disk cache."""
    _pages_cache.clear()
    _records_cache.clear()


def _clear_caches_for_tests() -> None:
    """Reset process caches. Tests only; not public plugin API."""
    _reset_runtime_state()


def _lock_for_category(key: str) -> threading.Lock:
    with _category_locks_guard:
        lock = _category_locks.get(key)
        if lock is None:
            lock = threading.RLock()
            _category_locks[key] = lock
        return lock


def _load_category(
    config: _NebulaAwardConfig,
) -> tuple[tuple[tuple[str, str], ...], tuple[_ParsedRecord, ...]]:
    """Fetch/parse/validate one category; cache pages and records together.

    Per-category locks prevent duplicate simultaneous loads of the same archive.
    Failed retrieval is not written into the success caches.
    """
    lock = _lock_for_category(config.key)
    with lock:
        cached_records = _records_cache.get(config.key)
        cached_pages = _pages_cache.get(config.key)
        if cached_records is not None:
            return cached_pages if cached_pages is not None else (), cached_records
        if cached_pages is not None:
            records_list = _records_from_pages(config, cached_pages)
            _validate_category_archive(config, cached_pages, records_list)
            records = tuple(records_list)
            _records_cache[config.key] = records
            return cached_pages, records
        opener = _build_opener()
        pages = tuple(_fetch_category_pages(opener, config))
        records_list = _records_from_pages(config, pages)
        _validate_category_archive(config, pages, records_list)
        records = tuple(records_list)
        _pages_cache[config.key] = pages
        _records_cache[config.key] = records
        return pages, records


def _get_category_pages(config: _NebulaAwardConfig) -> tuple[tuple[str, str], ...]:
    """Return cached archive pages for one configured award."""
    pages, _records = _load_category(config)
    return pages


def _get_category_records(
    config: _NebulaAwardConfig,
) -> tuple[_ParsedRecord, ...]:
    _pages, records = _load_category(config)
    return records


def _get_best_novel_pages() -> tuple[tuple[str, str], ...]:
    """Return cached Best Novel pages, fetching once per process on success."""
    return _get_category_pages(_BEST_NOVEL_CONFIG)


def _fetch_best_novel_pages(
    opener: urllib.request.OpenerDirector,
) -> list[tuple[str, str]]:
    return _fetch_category_pages(opener, _BEST_NOVEL_CONFIG)


def _collapse_ws(text: str) -> str:
    return re.sub(r'\s+', ' ', text).strip()


def _join_authors(authors: list[str]) -> str:
    cleaned = [_collapse_ws(author) for author in authors if _collapse_ws(author)]
    if not cleaned:
        return ''
    if len(cleaned) == 1:
        return cleaned[0]
    if len(cleaned) == 2:
        return f'{cleaned[0]} and {cleaned[1]}'
    return f'{", ".join(cleaned[:-1])} and {cleaned[-1]}'


def _is_no_award_title(title: str) -> bool:
    return _collapse_ws(title).casefold() in {'no award', 'no awards'}


def _strip_wrapping_quotes(text: str) -> str:
    cleaned = _collapse_ws(text)
    while cleaned and cleaned[0] in _QUOTE_CHARS:
        cleaned = cleaned[1:].lstrip()
        if cleaned and cleaned[-1] in _QUOTE_CHARS:
            cleaned = cleaned[:-1].rstrip()
    if cleaned and cleaned[-1] in _QUOTE_CHARS and cleaned[0] not in _QUOTE_CHARS:
        cleaned = cleaned[:-1].rstrip()
    return _collapse_ws(cleaned)


def _parse_compact_citation(text: str) -> tuple[str, str] | None:
    match = _COMPACT_CITATION_RE.match(_collapse_ws(text))
    if not match:
        return None
    title = _strip_wrapping_quotes(match.group('title') or '')
    author = _collapse_ws(match.group('author') or '')
    if not title or not author:
        return None
    return title, author


def _winner_label_re(label: str, *, year_optional: bool) -> re.Pattern[str]:
    suffix = r'(?:\s+in\s+\d{4})?' if year_optional else r'\s+in\s+\d{4}'
    return re.compile(
        r'Winner,\s*' + re.escape(label) + suffix,
        re.IGNORECASE,
    )


def _nominated_label_re(label: str) -> re.Pattern[str]:
    return re.compile(
        r'Nominated for\b.*?' + re.escape(label),
        re.IGNORECASE | re.DOTALL,
    )


def _category_status(li_text: str, config: _NebulaAwardConfig) -> str | None:
    """Return Winner/Nominated from this award's wording only.

    Star icons are ignored: other awards on the same row may be starred.
    """
    labels = tuple(
        sorted(config.status_labels, key=len, reverse=True)
    )
    for label in labels:
        if _winner_label_re(
            label, year_optional=config.winner_year_optional
        ).search(li_text):
            return 'Winner'
    for label in labels:
        if _nominated_label_re(label).search(li_text):
            return 'Nominated'
    return None


def _best_novel_status(li_text: str) -> str | None:
    """Return Winner/Nominated from Best Novel-specific wording only."""
    return _category_status(li_text, _BEST_NOVEL_CONFIG)


def _extract_title_author(
    em_text: str,
    work_link_text: str,
    authors: list[str],
) -> tuple[str, str] | None:
    author_joined = _join_authors(authors)
    # Historical listings identify the author structurally. A title may
    # itself contain ", by ...", so do not treat that text as a citation
    # when separate nominee links already supply the byline.
    stripped_link = _strip_wrapping_quotes(work_link_text)
    if em_text and author_joined:
        return _strip_wrapping_quotes(em_text), author_joined
    if stripped_link and author_joined:
        return stripped_link, author_joined

    candidates = []
    if em_text:
        candidates.append(em_text)
    if stripped_link and stripped_link not in candidates:
        candidates.append(stripped_link)
    if work_link_text and work_link_text not in candidates:
        candidates.append(work_link_text)

    for candidate in candidates:
        compact = _parse_compact_citation(candidate)
        if compact is not None:
            return compact
        compact = _parse_compact_citation(_strip_wrapping_quotes(candidate))
        if compact is not None:
            return compact

    # Keep the title when the author link is missing. A known credit such as
    # Joe Haldeman for The Hemingway Hoax can still complete the record.
    title_only = ''
    if em_text:
        title_only = _strip_wrapping_quotes(em_text)
    elif stripped_link:
        title_only = stripped_link
    if title_only and not _is_no_award_title(title_only):
        return title_only, ''
    return None


class _NebulaCategoryParser(HTMLParser):
    """Parse one configured Nebula/Norton archive page."""

    def __init__(self, config: _NebulaAwardConfig) -> None:
        super().__init__(convert_charrefs=True)
        self.config = config
        self.records: list[_ParsedRecord] = []
        self._year: int | None = None
        self._in_h2 = False
        self._h2_parts: list[str] = []
        self._in_award_list = False
        self._award_list_depth = 0
        self._in_li = False
        self._li_depth = 0
        self._in_em = False
        self._in_author_link = False
        self._in_work_link = False
        self._li_parts: list[str] = []
        self._em_parts: list[str] = []
        self._author_parts: list[str] = []
        self._work_link_parts: list[str] = []
        self._work_href: str | None = None
        self._seen: set[tuple[int, str, str, str, str, str | None]] = set()

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        attr = {name: (value or '') for name, value in attrs}
        classes = attr.get('class', '').split()

        if tag == 'h2':
            self._in_h2 = True
            self._h2_parts = []
            return

        if tag == 'ul' and 'award_list' in classes:
            self._in_award_list = True
            self._award_list_depth = 1
            return

        if self._in_award_list and tag == 'ul':
            self._award_list_depth += 1

        if self._in_award_list and tag == 'li' and not self._in_li:
            self._in_li = True
            self._li_depth = 1
            self._li_parts = []
            self._em_parts = []
            self._author_parts = []
            self._work_link_parts = []
            self._work_href = None
            self._in_em = False
            self._in_author_link = False
            self._in_work_link = False
            return

        if self._in_li and tag == 'li':
            self._li_depth += 1

        if self._in_li and tag == 'em':
            self._in_em = True

        if self._in_li and tag == 'a':
            href = attr.get('href', '')
            if '/nominated-work/' in href and self._work_href is None:
                self._work_href = urljoin(self.config.archive_url, href)
                self._in_work_link = True
            if '/nominees/' in href:
                self._in_author_link = True
                self._author_parts.append('\0')

    def handle_endtag(self, tag: str) -> None:
        if tag == 'h2' and self._in_h2:
            heading = _collapse_ws(''.join(self._h2_parts))
            if re.fullmatch(r'\d{4}', heading):
                self._year = int(heading)
            self._in_h2 = False
            self._h2_parts = []
            return

        if self._in_li and tag == 'em' and self._in_em:
            self._in_em = False
            return

        if self._in_li and tag == 'a' and self._in_work_link:
            self._in_work_link = False
            return

        if self._in_li and tag == 'a' and self._in_author_link:
            self._in_author_link = False
            return

        if self._in_li and tag == 'li':
            self._li_depth -= 1
            if self._li_depth <= 0:
                self._finish_li()
                self._in_li = False
                self._li_depth = 0
            return

        if self._in_award_list and tag == 'ul':
            self._award_list_depth -= 1
            if self._award_list_depth <= 0:
                self._in_award_list = False
                self._award_list_depth = 0

    def handle_data(self, data: str) -> None:
        if self._in_h2:
            self._h2_parts.append(data)
        if self._in_li:
            self._li_parts.append(data)
            if self._in_em:
                self._em_parts.append(data)
            if self._in_work_link:
                self._work_link_parts.append(data)
            if self._in_author_link:
                self._author_parts.append(data)

    def _finish_li(self) -> None:
        if self._year is None:
            return

        li_text = _collapse_ws(''.join(self._li_parts))
        status = _category_status(li_text, self.config)
        if status is None:
            return

        em_text = _collapse_ws(''.join(self._em_parts))
        work_link_text = _collapse_ws(''.join(self._work_link_parts))
        authors = [
            _collapse_ws(part)
            for part in ''.join(self._author_parts).split('\0')
            if _collapse_ws(part)
        ]
        parsed = _extract_title_author(em_text, work_link_text, authors)
        if parsed is None:
            return
        title, author = parsed
        if not title or _is_no_award_title(title):
            return
        author = _author_with_official_override(
            category=self.config.category,
            award_year=self._year,
            source_url=self._work_href,
            parsed_author=author,
        )

        key = (
            self._year,
            self.config.category,
            status,
            title.casefold(),
            author.casefold(),
            self._work_href,
        )
        if key in self._seen:
            return
        self._seen.add(key)
        self.records.append(
            _ParsedRecord(
                award_year=self._year,
                award_name=self.config.award_name,
                category=self.config.category,
                status=status,
                work_title=title,
                work_author=author,
                source_url=self._work_href,
            )
        )


_NebulaBestNovelParser = _NebulaCategoryParser


def _parse_category_html(
    html: str, config: _NebulaAwardConfig
) -> list[_ParsedRecord]:
    parser = _NebulaCategoryParser(config)
    parser.feed(html)
    parser.close()
    return parser.records


def _parse_best_novel_html(html: str) -> list[_ParsedRecord]:
    return _parse_category_html(html, _BEST_NOVEL_CONFIG)


def _records_from_pages(
    config: _NebulaAwardConfig,
    pages: tuple[tuple[str, str], ...] | list[tuple[str, str]],
) -> list[_ParsedRecord]:
    records: list[_ParsedRecord] = []
    seen: set[tuple[int, str, str, str, str, str | None]] = set()
    for _page_url, html in pages:
        for record in _parse_category_html(html, config):
            key = (
                record.award_year,
                record.category,
                record.status,
                record.work_title.casefold(),
                record.work_author.casefold(),
                record.source_url,
            )
            if key in seen:
                continue
            seen.add(key)
            records.append(record)
    return records


def _displayed_years(
    pages: tuple[tuple[str, str], ...] | list[tuple[str, str]],
) -> set[int]:
    years: set[int] = set()
    for _page_url, html in pages:
        years.update(int(year) for year in _H2_YEAR_RE.findall(html))
    return years


def _validate_category_archive(
    config: _NebulaAwardConfig,
    pages: tuple[tuple[str, str], ...] | list[tuple[str, str]],
    records: list[_ParsedRecord],
) -> None:
    displayed = _displayed_years(pages)
    _validate_category_coverage(config, records, displayed)


def _validate_category_coverage(
    config: _NebulaAwardConfig,
    records: list[_ParsedRecord] | tuple[_ParsedRecord, ...],
    displayed_years: set[int],
) -> None:
    if not displayed_years:
        raise NebulaSourceError(
            f'Nebula {config.category} archive had no year headings'
        )
    latest = max(displayed_years)
    if latest < config.first_year:
        raise NebulaSourceError(
            f'Nebula {config.category} archive latest year {latest} '
            f'is before first year {config.first_year}'
        )
    expected = set(range(config.first_year, latest + 1))
    missing_headings = sorted(expected - displayed_years)
    if missing_headings:
        extra = (
            f' (+{len(missing_headings) - 1} more)'
            if len(missing_headings) > 1
            else ''
        )
        raise NebulaSourceError(
            'Nebula archive was retrieved but '
            f'{config.category} year heading(s) were missing: '
            f'{missing_headings[0]}{extra}'
        )
    unexpected = sorted(year for year in displayed_years if year < config.first_year)
    if unexpected:
        raise NebulaSourceError(
            f'Nebula {config.category} archive included unexpected year '
            f'{unexpected[0]}'
        )

    by_year: dict[int, list[_ParsedRecord]] = {year: [] for year in expected}
    for record in records:
        if record.category != config.category:
            raise NebulaSourceError(
                'Nebula archive produced an unexpected category: '
                f'{record.category!r}'
            )
        if record.award_name != config.award_name:
            raise NebulaSourceError(
                'Nebula archive produced an unexpected award name: '
                f'{record.award_name!r}'
            )
        if record.award_year in by_year:
            by_year[record.award_year].append(record)

    missing_records = [
        year for year, year_records in by_year.items() if not year_records
    ]
    if missing_records:
        extra = (
            f' (+{len(missing_records) - 1} more)'
            if len(missing_records) > 1
            else ''
        )
        raise NebulaSourceError(
            'Nebula archive was retrieved but no '
            f'{config.category} records could be parsed for year '
            f'{missing_records[0]}{extra}'
        )

    missing_winners = [
        year
        for year, year_records in by_year.items()
        if year not in config.no_work_winner_years
        and not any(record.status == 'Winner' for record in year_records)
    ]
    if missing_winners:
        extra = (
            f' (+{len(missing_winners) - 1} more)'
            if len(missing_winners) > 1
            else ''
        )
        raise NebulaSourceError(
            'Nebula archive was retrieved but no '
            f'{config.category} Winner records could be parsed for year '
            f'{missing_winners[0]}{extra}'
        )


def _normalize_text(value: str) -> str:
    text = unicodedata.normalize('NFKC', value)
    text = (
        text.replace('\u2018', "'")
        .replace('\u2019', "'")
        .replace('\u201c', '"')
        .replace('\u201d', '"')
        .replace('\u00b4', "'")
        .replace('`', "'")
    )
    text = _collapse_ws(text)
    text = text.casefold()
    text = _INITIALS_SPACE_RE.sub(r'\1.', text)
    return text


def _titles_match(query_title: str, record_title: str) -> bool:
    query_norm = normalize_title_conjunctions(_normalize_text(query_title))
    record_norm = normalize_title_conjunctions(_normalize_text(record_title))
    if query_norm == record_norm:
        return True

    query_has_subtitle = ':' in query_norm
    record_has_subtitle = ':' in record_norm
    if query_has_subtitle == record_has_subtitle:
        return False

    query_base = (
        query_norm.split(':', 1)[0].strip() if query_has_subtitle else query_norm
    )
    record_base = (
        record_norm.split(':', 1)[0].strip() if record_has_subtitle else record_norm
    )
    return bool(query_base) and query_base == record_base


def _author_with_official_override(
    *,
    category: str,
    award_year: int,
    source_url: str | None,
    parsed_author: str,
) -> str:
    """Fill a known empty author from an exact official-page identity.

    Applied only when the archive row parsed no author. A non-empty
    official author is never replaced.
    """
    if parsed_author or not source_url:
        return parsed_author
    return _MISSING_AUTHOR_OVERRIDES.get(
        (category, award_year, source_url),
        parsed_author,
    )


def _split_calibre_author_query(query_author: str) -> tuple[str, ...]:
    """Invert Calibre authors_to_string: split on ' & ', restore '&&' to '&'."""
    protected = query_author.replace('&&', _CALIBRE_AMP_PLACEHOLDER)
    people: list[str] = []
    for piece in protected.split(' & '):
        restored = piece.replace(_CALIBRE_AMP_PLACEHOLDER, '&').strip()
        if restored:
            people.append(restored)
    return tuple(people)


def _glue_generational_suffixes(parts: list[str]) -> list[str]:
    glued: list[str] = []
    for part in parts:
        piece = part.strip()
        if not piece:
            continue
        if glued and _GENERATIONAL_SUFFIX_RE.fullmatch(piece):
            glued[-1] = f'{glued[-1]}, {piece}'
            continue
        glued.append(piece)
    return glued


def _split_official_author_list(author: str) -> tuple[str, ...] | None:
    """Parse a simple official person list, or None if the string is unsafe.

    Role phrases such as "with" or "edited by" are not guessed into authors.
    A missing author is left empty unless a keyed override supplies it.
    """
    text = _collapse_ws(author)
    if not text:
        return None
    if _UNSAFE_AUTHOR_ROLE_RE.search(text):
        return None
    unified = re.sub(r'\s*,\s*and\s+', ', ', text, flags=re.IGNORECASE)
    unified = re.sub(r'\s+and\s+', ', ', unified, flags=re.IGNORECASE)
    parts = _glue_generational_suffixes(
        [piece.strip() for piece in unified.split(',')]
    )
    if not parts:
        return None
    return tuple(parts)


def _authors_match(query_author: str, record_author: str) -> bool:
    if _normalize_text(query_author) == _normalize_text(record_author):
        return True
    query_people = _split_calibre_author_query(query_author)
    record_people = _split_official_author_list(record_author)
    if not query_people or record_people is None:
        return False
    if len(query_people) != len(record_people):
        return False
    return all(
        _normalize_text(query_person) == _normalize_text(record_person)
        for query_person, record_person in zip(
            query_people, record_people, strict=True
        )
    )


def _is_hemingway_1990(record: _ParsedRecord) -> bool:
    return (
        record.award_year == 1990
        and record.award_name == AWARD_NAME_NEBULA
        and record.category == CATEGORY_BEST_NOVELLA
        and record.status == 'Winner'
        and _normalize_text(record.work_title) == _normalize_text(_HEMINGWAY_1990.work_title)
        and _normalize_text(record.work_author) == _normalize_text(_HEMINGWAY_1990.work_author)
    )


def _supplement_1990_novella(
    records: tuple[_ParsedRecord, ...],
) -> tuple[_ParsedRecord, ...]:
    """Fill the documented 1990 gap only while SFWA omits the winner from its directory."""
    cycle = [r for r in records if r.award_year == 1990]
    candidates = [r for r in cycle if (
        _normalize_text(r.work_title) == _normalize_text(_HEMINGWAY_1990.work_title)
        or r.source_url == _HEMINGWAY_1990.source_url
    )]
    if candidates:
        if len(candidates) != 1 or not _is_hemingway_1990(candidates[0]):
            raise NebulaSourceError('Nebula 1990 Novella supplement conflicts with live identity/status')
        return records
    siblings = {
        ('Bones', 'Pat Murphy'),
        ('Fool to Believe', 'Pat Cadigan'),
        ('Mr. Boy', 'James Patrick Kelly'),
        ('Weatherman', 'Lois McMaster Bujold'),
    }
    observed = {(r.work_title, r.work_author) for r in cycle
                if r.category == CATEGORY_BEST_NOVELLA
                and r.award_name == AWARD_NAME_NEBULA
                and r.status in {'Finalist', 'Nominated'}}
    if not siblings.issubset(observed) or any(r.status == 'Winner' for r in cycle):
        raise NebulaSourceError('Nebula 1990 Novella supplement requires the verified omission shape')
    return records + (_HEMINGWAY_1990,)


def _record_matches(record: _ParsedRecord, title: str, author: str) -> bool:
    # The novella and expanded novel share a title. Do not apply subtitle
    # equivalence to this version-sensitive historical result.
    if _is_hemingway_1990(record) and _normalize_text(title) != _normalize_text(record.work_title):
        return False
    return _titles_match(title, record.work_title) and _authors_match(
        author, record.work_author
    )


def _to_award_result(record: _ParsedRecord) -> AwardResult:
    return AwardResult(
        work_title=record.work_title,
        work_author=record.work_author,
        award_name=record.award_name,
        award_year=record.award_year,
        category=record.category,
        status=record.status,
        rank=None,
        source_name='Nebula Awards',
        source_url=record.source_url,
        notes=_HEMINGWAY_VERSION_NOTE if _is_hemingway_1990(record) else None,
    )


def _record_to_cache_dict(record: _ParsedRecord) -> dict:
    return {
        'award_year': record.award_year,
        'award_name': record.award_name,
        'category': record.category,
        'status': record.status,
        'work_title': record.work_title,
        'work_author': record.work_author,
        'source_url': record.source_url,
    }


def _record_from_cache_dict(data) -> _ParsedRecord | None:
    if not isinstance(data, dict) or set(data) != set(_RECORD_CACHE_FIELDS):
        return None
    award_year = data.get('award_year')
    if isinstance(award_year, bool) or not isinstance(award_year, int) or award_year <= 0:
        return None
    award_name = data.get('award_name')
    category = data.get('category')
    status = data.get('status')
    work_title = data.get('work_title')
    work_author = data.get('work_author')
    source_url = data.get('source_url')
    if not isinstance(award_name, str) or not award_name.strip() or award_name != award_name.strip():
        return None
    if not isinstance(category, str) or not category.strip() or category != category.strip():
        return None
    if status not in _PARSED_STATUSES:
        return None
    if not isinstance(work_title, str) or not work_title.strip() or work_title != work_title.strip():
        return None
    if not isinstance(work_author, str) or work_author != work_author.strip():
        return None
    if source_url is not None:
        if (
            not isinstance(source_url, str)
            or not source_url.strip()
            or source_url != source_url.strip()
        ):
            return None
    return _ParsedRecord(
        award_year=award_year,
        award_name=award_name,
        category=category,
        status=status,
        work_title=work_title,
        work_author=work_author,
        source_url=source_url,
    )


def _configs_by_category() -> dict[str, _NebulaAwardConfig]:
    return {config.category: config for config in _AWARD_CONFIGS}


def _archive_source_urls() -> tuple[str, ...]:
    return (FINALISTS_URL,)


def _coverage_from_records(
    by_category: dict[str, tuple[_ParsedRecord, ...]],
) -> dict:
    categories = []
    for config in _AWARD_CONFIGS:
        records = by_category[config.key]
        years = [record.award_year for record in records]
        categories.append(
            {
                'key': config.key,
                'award_name': config.award_name,
                'category': config.category,
                'first_year': config.first_year,
                'min_year': min(years) if years else None,
                'max_year': max(years) if years else None,
                'record_count': len(records),
            }
        )
    return {'categories': categories}


def _ram_records_by_category() -> dict[str, tuple[_ParsedRecord, ...]] | None:
    snapshot: dict[str, tuple[_ParsedRecord, ...]] = {}
    for config in _AWARD_CONFIGS:
        records = _records_cache.get(config.key)
        if records is None:
            return None
        snapshot[config.key] = records
    return snapshot


def _install_ram_records(
    by_category: dict[str, tuple[_ParsedRecord, ...]],
) -> None:
    for config in _AWARD_CONFIGS:
        _records_cache[config.key] = by_category[config.key]


def _validate_cached_archive(
    by_category: dict[str, tuple[_ParsedRecord, ...]],
) -> None:
    known = _configs_by_category()
    if set(by_category) != {config.key for config in _AWARD_CONFIGS}:
        raise NebulaSourceError('Nebula persistent cache is missing a category')
    for config in _AWARD_CONFIGS:
        records = by_category[config.key]
        for record in records:
            if record.category != config.category:
                raise NebulaSourceError(
                    'Nebula archive produced an unexpected category: '
                    f'{record.category!r}'
                )
            if record.award_name != config.award_name:
                raise NebulaSourceError(
                    'Nebula archive produced an unexpected award name: '
                    f'{record.award_name!r}'
                )
            if record.category not in known:
                raise NebulaSourceError(
                    'Nebula archive produced an unexpected category: '
                    f'{record.category!r}'
                )
            if record.status not in _PARSED_STATUSES:
                raise NebulaSourceError(
                    'Nebula archive produced an unexpected status: '
                    f'{record.status!r}'
                )
        displayed = {record.award_year for record in records}
        _validate_category_coverage(config, records, displayed)


def _records_from_cache_payload(
    payload: dict,
) -> dict[str, tuple[_ParsedRecord, ...]] | None:
    expected_urls = list(_archive_source_urls())
    legacy_urls = [config.archive_url for config in _AWARD_CONFIGS]
    if payload.get('source_urls') not in (expected_urls, legacy_urls):
        return None
    raw_records = payload.get('records')
    if not isinstance(raw_records, list):
        return None
    known = _configs_by_category()
    grouped: dict[str, list[_ParsedRecord]] = {
        config.key: [] for config in _AWARD_CONFIGS
    }
    for item in raw_records:
        record = _record_from_cache_dict(item)
        if record is None:
            return None
        config = known.get(record.category)
        if config is None or record.award_name != config.award_name:
            return None
        grouped[config.key].append(record)
    by_category = {
        key: tuple(records) for key, records in grouped.items()
    }
    try:
        _validate_cached_archive(by_category)
    except NebulaSourceError:
        return None
    return by_category


def _load_persistent_archive() -> (
    tuple[dict[str, tuple[_ParsedRecord, ...]], dict] | None
):
    payload = cache.load_source_cache(SOURCE_KEY, CACHE_VERSION)
    if payload is None:
        return None
    records = _records_from_cache_payload(payload)
    if records is None:
        return None
    return records, payload


def _save_persistent_archive(
    by_category: dict[str, tuple[_ParsedRecord, ...]],
) -> None:
    records = []
    for config in _AWARD_CONFIGS:
        records.extend(
            _record_to_cache_dict(record) for record in by_category[config.key]
        )
    try:
        cache.save_source_cache(
            SOURCE_KEY,
            CACHE_VERSION,
            records=records,
            source_urls=_archive_source_urls(),
            coverage=_coverage_from_records(by_category),
            ttl_seconds=CACHE_TTL_SECONDS,
        )
    except OSError:
        pass


WORKS_URL = 'https://sfwa.org/nebulas/works/'


class _WorksParser(HTMLParser):
    """Read only the public work directory; never split titles into bylines."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.years = set()
        self.in_years = False
        self.in_table = False
        self.cells = None
        self.cell = None
        self.rows = []
        self.links = []
        self.next_url = None
        self.author_names = []
        self.author_text = None

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == 'select' and attrs.get('name') == 'yr':
            self.in_years = True
        if tag == 'option' and self.in_years:
            value = attrs.get('value', '')
            if re.fullmatch(r'\d{4}', value):
                self.years.add(int(value))
        if tag in {'a', 'link'} and 'next' in attrs.get('rel', '').split():
            self.next_url = attrs.get('href')
        if tag == 'table' and 'work-directory-table' in attrs.get('class', '').split():
            self.in_table = True
        if self.in_table and tag == 'tr':
            self.cells, self.links, self.author_names = [], [], []
        if self.in_table and tag == 'td':
            self.cell = []
        if self.cell is not None and tag == 'a':
            self.links.append((len(self.cells), attrs.get('href', '')))
            if len(self.cells) == 1:
                self.author_text = []

    def handle_data(self, data):
        if self.cell is not None:
            self.cell.append(data)
        if self.author_text is not None:
            self.author_text.append(data)

    def handle_endtag(self, tag):
        if tag == 'a' and self.author_text is not None:
            self.author_names.append(_collapse_ws(''.join(self.author_text)))
            self.author_text = None
        if tag == 'select':
            self.in_years = False
        if tag == 'td' and self.cell is not None:
            self.cells.append(_collapse_ws(''.join(self.cell)))
            self.cell = None
        if tag == 'tr' and self.in_table and self.cells:
            self.rows.append((self.cells, self.links, self.author_names))
            self.cells = None
        if tag == 'table':
            self.in_table = False


def _parse_works_page(html, year):
    parser = _WorksParser()
    parser.feed(html)
    parser.close()
    configs = dict(zip(
        ('Novel', 'Novella', 'Novelette', 'Short Story', 'Poem', 'Andre Norton Award'),
        _AWARD_CONFIGS, strict=True,
    ))
    records = []
    if not parser.rows or parser.in_table:
        raise NebulaSourceError(f'Nebula Works {year} returned no directory rows')
    for cells, links, authors in parser.rows:
        if len(cells) != 5 or cells[3] != str(year):
            raise NebulaSourceError(f'Nebula Works {year} malformed row or wrong cycle')
        title, author, category, _, status = cells
        config = configs.get(category)
        if config is None:
            if category in {'Game Writing', 'Comics', 'Ray Bradbury Award', 'Dramatic Presentation', 'Script'}:
                continue
            raise NebulaSourceError(f'Nebula Works unknown category: {category!r}')
        if _is_no_award_title(title) and year in config.no_work_winner_years:
            continue
        status = status.removeprefix('★').strip()
        work_links = [href for index, href in links if index == 0]
        author_links = [href for index, href in links if index == 1]
        if (not title or not author or not authors or not all(authors)
                or status not in {'Winner', 'Finalist'}
                or len(work_links) != 1 or not author_links
                or any(not urljoin(WORKS_URL, href).startswith(
                    'https://sfwa.org/nebulas/finalists/?author='
                ) for href in author_links)):
            raise NebulaSourceError(f'Nebula Works {year} incomplete work identity/status')
        source_url = urljoin(WORKS_URL, work_links[0])
        if not source_url.startswith(WORKS_URL + '?work='):
            raise NebulaSourceError(f'Nebula Works {year} unexpected work URL')
        # Author cells contain explicit author links and separators, not publishers.
        author = _join_authors(authors)
        records.append(_ParsedRecord(year, config.award_name, config.category,
                                     status, title, author, source_url))
    return parser, records


def _fetch_works_year(year):
    url = f'{WORKS_URL}?yr={year}'
    seen = set()
    records = []
    opener = _build_opener()
    while url:
        if url in seen or len(seen) >= 100:
            raise NebulaSourceError('Nebula Works pagination loop')
        if not url.startswith(WORKS_URL + '?'):
            raise NebulaSourceError('Nebula Works pagination left public directory')
        seen.add(url)
        parser, parsed = _parse_works_page(_fetch_html(opener, url), year)
        records.extend(parsed)
        url = urljoin(url, parser.next_url) if parser.next_url else None
    return records


_FINALIST_CATEGORIES = dict(zip(
    ('Novel', 'Novella', 'Novelette', 'Short Story', 'Poem', 'Andre Norton Award'),
    _AWARD_CONFIGS, strict=True,
))
_OTHER_CATEGORIES = {'Game Writing', 'Comics', 'Ray Bradbury Award', 'Dramatic Presentation', 'Script'}


class _FinalistsParser(HTMLParser):
    """Read one SFWA finalist cycle. Only explicit winner badges confer a win."""

    def __init__(self, year):
        super().__init__(convert_charrefs=True)
        self.year = year
        self.main = self.closed = self.heading = self.section = False
        self.category = None
        self.depth = 0
        self.capture = None
        self.records = []
        self.seen_categories = set()

    def fail(self, reason):
        raise NebulaSourceError(f'Nebula Finalists {self.year}: {reason}')

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        classes = (attrs.get('class') or '').split()
        if tag == 'main' and attrs.get('id') == 'finalists-main-stage':
            if self.main or self.closed:
                self.fail('duplicate archive')
            self.main = True
        if not self.main:
            return
        if tag == 'section' and 'finalist-category-cluster' in classes:
            if self.section:
                self.fail('unclosed category')
            self.section = True
            self.category = None
        if tag == 'div' and 'finalist-entry-row' in classes:
            if self.depth or not self.category or not self.section:
                self.fail('misplaced row')
            self.winner = 'is-winner-row' in classes
            self.badge = False
            self.title = ''
            self.authors = []
            self.depth = 1
        elif tag == 'div' and self.depth:
            self.depth += 1
        field = None
        if tag == 'h1':
            field = 'heading'
        elif tag == 'h2' and 'finalist-cluster-title' in classes:
            field = 'category'
        elif tag == 'a' and self.depth and self.category in _FINALIST_CATEGORIES:
            link = urljoin(FINALISTS_URL, attrs.get('href') or '')
            if 'work-title-link' in classes:
                if not link.startswith(WORKS_URL + '?work=') or not urlsplit(link).query[5:]:
                    self.fail('unexpected title link')
                field = 'title'
            elif link.startswith(FINALISTS_URL + '?author='):
                field = 'author'
            elif 'winner-badge' in classes:
                if link != f'https://sfwa.org/nebulas/winners/?yr={self.year}':
                    self.fail('wrong winner cycle')
                field = 'badge'
            elif not link.startswith('https://sfwa.org/nebulas/publishers/?publisher='):
                self.fail('unexpected credit link')
        if field:
            if self.capture:
                self.fail('nested field')
            self.capture = (tag, field, [])

    def handle_data(self, data):
        if self.capture:
            self.capture[2].append(data)

    def handle_endtag(self, tag):
        if not self.main:
            return
        if self.capture and tag == self.capture[0]:
            _, field, pieces = self.capture
            self.capture = None
            value = _collapse_ws(''.join(pieces))
            if not value:
                self.fail('empty ' + field)
            if field == 'heading':
                if value != f'{self.year} Nebula Award Finalists':
                    self.fail('wrong year heading')
                self.heading = True
            elif field == 'category':
                if value not in _FINALIST_CATEGORIES and value not in _OTHER_CATEGORIES:
                    self.fail('unknown category')
                if value in self.seen_categories or not self.section:
                    self.fail('unexpected category header')
                self.seen_categories.add(value)
                self.category = value
            elif field == 'title':
                if self.title:
                    self.fail('duplicate title')
                self.title = value
            elif field == 'author':
                self.authors.append(value)
            elif field == 'badge':
                if value.lstrip('★ ').casefold() != 'winner':
                    self.fail('unexpected badge')
                self.badge = True
        if tag == 'div' and self.depth:
            self.depth -= 1
            if not self.depth and self.category in _FINALIST_CATEGORIES:
                config = _FINALIST_CATEGORIES[self.category]
                if not self.title or not self.authors or self.winner != self.badge:
                    self.fail('incomplete work, credit or winner marker')
                self.records.append(_ParsedRecord(
                    self.year, config.award_name, config.category,
                    'Winner' if self.winner else 'Finalist', self.title,
                    _join_authors(self.authors), f'{FINALISTS_URL}?yr={self.year}',
                ))
        if tag == 'section' and self.section:
            if self.depth or not self.category:
                self.fail('incomplete category')
            self.section = False
            self.category = None
        if tag == 'main':
            self.closed, self.main = True, False


def _parse_finalists(html, year):
    parser = _FinalistsParser(year)
    parser.feed(html)
    parser.close()
    if (not parser.heading or not parser.closed or parser.section or parser.depth
            or parser.capture or not parser.records):
        parser.fail('missing or incomplete directory')
    return parser.records


def _fetch_finalists_year(year):
    return _parse_finalists(_fetch_html(_build_opener(), f'{FINALISTS_URL}?yr={year}'), year)


def _load_live_archive() -> dict[str, tuple[_ParsedRecord, ...]]:
    # Use the year selector on the public Finalists page.
    html = _fetch_html(_build_opener(), FINALISTS_URL)
    index = _WorksParser()
    index.feed(html)
    years = index.years
    if not years or min(years) != 1965 or max(years) < 2025 or years != set(range(1965, max(years) + 1)):
        raise NebulaSourceError('Nebula Finalists year selector is incomplete')
    grouped = {config.key: [] for config in _AWARD_CONFIGS}
    by_category = _configs_by_category()
    with ThreadPoolExecutor(max_workers=_MAX_CATEGORY_WORKERS) as pool:
        for records in pool.map(_fetch_finalists_year, sorted(years)):
            for record in records:
                grouped[by_category[record.category].key].append(record)
    result = {key: tuple(records) for key, records in grouped.items()}
    result[_BEST_NOVELLA_CONFIG.key] = _supplement_1990_novella(
        result[_BEST_NOVELLA_CONFIG.key]
    )
    for config in _AWARD_CONFIGS:
        _validate_category_coverage(config, result[config.key],
                                    set(range(config.first_year, max(years) + 1)))
    # Install only after every year and category has passed validation.
    _install_ram_records(result)
    return result


def _load_legacy_archive() -> dict[str, tuple[_ParsedRecord, ...]]:
    loaded: dict[str, tuple[_ParsedRecord, ...] | Exception] = {}
    max_workers = min(_MAX_CATEGORY_WORKERS, len(_AWARD_CONFIGS))
    with ThreadPoolExecutor(max_workers=max_workers) as pool:
        future_map = {
            pool.submit(_get_category_records, config): config
            for config in _AWARD_CONFIGS
        }
        for future in as_completed(future_map):
            config = future_map[future]
            try:
                loaded[config.key] = future.result()
            except Exception as exc:
                loaded[config.key] = exc
    by_category: dict[str, tuple[_ParsedRecord, ...]] = {}
    for config in _AWARD_CONFIGS:
        value = loaded[config.key]
        if isinstance(value, Exception):
            raise value
        by_category[config.key] = value
    return by_category


def _get_archive_records() -> dict[str, tuple[_ParsedRecord, ...]]:
    """Try memory and disk first. If a refresh fails, keep the last complete archive."""
    with _archive_lock:
        ram = _ram_records_by_category()
        if ram is not None:
            return ram
        disk = _load_persistent_archive()
        if disk is not None:
            records, payload = disk
            if cache.cache_is_fresh(payload):
                _install_ram_records(records)
                return records
            if not cache.try_claim_stale_refresh(SOURCE_KEY):
                _install_ram_records(records)
                return records
        else:
            records = None
        try:
            live = _load_live_archive()
        except Exception as refresh_error:
            cache.note_failure(SOURCE_KEY, refresh_error)
            if records is not None:
                _install_ram_records(records)
                return records
            raise
        _save_persistent_archive(live)
        return live


def lookup(title: str, author: str, series: str | None = None) -> list[AwardResult]:
    """Look up Nebula written-work and Andre Norton Award results."""
    cleaned_title = title.strip()
    cleaned_author = author.strip()
    if not cleaned_title:
        raise ValueError('title must be a non-empty string')
    if not cleaned_author:
        raise ValueError('author must be a non-empty string')

    matches: list[AwardResult] = []
    seen_results: set[tuple[int, str, str, str, str, str, str | None]] = set()
    loaded = _get_archive_records()
    for config in _AWARD_CONFIGS:
        for record in loaded[config.key]:
            if not record.work_author:
                continue
            if not _record_matches(record, cleaned_title, cleaned_author):
                continue
            key = (
                record.award_year,
                record.award_name,
                record.category,
                record.status,
                record.work_title.casefold(),
                record.work_author.casefold(),
                record.source_url,
            )
            if key in seen_results:
                continue
            seen_results.add(key)
            matches.append(_to_award_result(record))
    return matches


import sys as _runtime_sys
from ..cache import source_runtime_guard as _runtime_guard
lookup = _runtime_guard(_runtime_sys.modules[__name__], lookup)
_get_archive_records = _runtime_guard(_runtime_sys.modules[__name__], _get_archive_records)
