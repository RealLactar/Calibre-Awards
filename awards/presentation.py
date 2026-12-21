"""Labels, selection defaults and identity warnings for Check Awards."""

from __future__ import annotations


def format_work_identity(title: str, author: str) -> str:
    """Return a compact visible identity: '<title> | <author>'."""
    return f'{title.strip()} | {author.strip()}'


def format_book_line(title: str, author: str) -> str:
    """Return the Book header line for the award-selection dialog."""
    return f'Book: {format_work_identity(title, author)}'


def format_series_line(series: str) -> str | None:
    """Return the Series header line, or None when series context is empty."""
    text = series.strip()
    if not text:
        return None
    return f'Series: {text}'


def result_identity_kind(result) -> str:
    """Return identity_kind, defaulting to work when absent."""
    kind = getattr(result, 'identity_kind', 'work')
    if kind == 'series':
        return 'series'
    if kind == 'author':
        return 'author'
    return 'work'


def lookup_has_series_award(lookup_series: str, assessments) -> bool:
    """True when series context is present and a series award is displayed."""
    if not lookup_series.strip():
        return False
    return any(
        result_identity_kind(item.result) == 'series'
        for item in assessments
    )


def format_author_award_caption(author: str) -> str:
    """Return the quiet author-award scope caption."""
    return (
        f'AUTHOR AWARD - Awarded to {author.strip()}, '
        'not specifically to this book.'
    )


# Display prose only. Cited-work state lives on AwardResult.is_specifically_cited_work.
CITED_WORK_SCOPE_NOTE = (
    'This work is explicitly cited in the Nobel Prize motivation.'
)


def format_cited_work_caption() -> str:
    """Return the quiet explicitly-cited-work scope caption."""
    return CITED_WORK_SCOPE_NOTE


def is_cited_work_result(result) -> bool:
    """A citation can name a book even when the prize went to its author."""
    return getattr(result, 'is_specifically_cited_work', False) is True


def format_possible_author_match_warning(result, lookup_author: str) -> str | None:
    """Explain what needs confirmation and show both authors when the names differ."""
    if getattr(result, 'identity_confirmation_required', False) is not True:
        return None
    source_author = (getattr(result, 'work_author', '') or '').strip()
    calibre_author = lookup_author.strip()
    note = (getattr(result, 'source_identity_note', '') or '').strip()
    warning = 'IDENTITY CONFIRMATION REQUIRED - ' + (note or 'Confirm this result before including it.')
    if source_author != calibre_author:
        warning += f' Source lists "{source_author}"; Calibre lists "{calibre_author}".'
    return warning


def default_award_row_checked(
    *,
    qualifies: bool,
    identity_confirmation_required: bool,
) -> bool:
    """Leave uncertain matches unchecked even when the award qualifies."""
    if identity_confirmation_required:
        return False
    return bool(qualifies)


def source_author_identity_if_different(
    lookup_author: str,
    source_author: str,
) -> str | None:
    """Return the official author spelling only when it visibly differs."""
    official = source_author.strip()
    if lookup_author.strip() == official:
        return None
    return official or None


def match_row_scope_lines(
    result,
    lookup_title: str,
    lookup_author: str,
    lookup_series: str = '',
) -> tuple[str, ...]:
    """Explain which work, series or author the source recognized."""
    warning = format_possible_author_match_warning(result, lookup_author)
    prefix = (warning,) if warning is not None else ()
    kind = result_identity_kind(result)
    work_title = getattr(result, 'work_title', '') or ''
    work_author = getattr(result, 'work_author', '') or ''
    if kind == 'author':
        role = getattr(result, 'contributor_role', None)
        if role:
            return prefix + (f'{role}: {work_author} (personal award)',)
        lines = [format_author_award_caption(work_author)]
        if is_cited_work_result(result):
            lines.append(format_cited_work_caption())
        source_author = source_author_identity_if_different(
            lookup_author,
            work_author,
        )
        if source_author is not None:
            lines.append(f'Source author: {source_author}')
        return prefix + tuple(lines)
    if kind == 'series':
        source_identity = source_identity_if_different(
            lookup_series,
            lookup_author,
            work_title,
            work_author,
        )
        if source_identity is None:
            return prefix
        return prefix + (f'Source series: {source_identity}',)
    lines: list[str] = []
    if is_cited_work_result(result):
        lines.append(format_cited_work_caption())
    source_identity = source_identity_if_different(
        lookup_title,
        lookup_author,
        work_title,
        work_author,
    )
    if source_identity is not None:
        lines.append(f'Source: {source_identity}')
    return prefix + tuple(lines)


def source_identity_if_different(
    lookup_title: str,
    lookup_author: str,
    source_title: str,
    source_author: str,
) -> str | None:
    """Show the original credit when its spelling differs from the lookup."""
    if (
        lookup_title.strip() == source_title.strip()
        and lookup_author.strip() == source_author.strip()
    ):
        return None
    return format_work_identity(source_title, source_author)
