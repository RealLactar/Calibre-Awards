"""Search award sources concurrently and report matches in the order shown in preferences."""

from __future__ import annotations

from collections.abc import Callable, Iterable
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass

import time

from . import archive_status, cache, support_log
from .model import AwardResult
from .qualifier import QualificationResult, qualify_award_result
from .rank_cutoff import DEFAULT_MAX_QUALIFYING_RANK
from .registry import find_award_policy
from .source_registry import AWARD_SOURCES, AwardSource


@dataclass(frozen=True, slots=True)
class AwardAssessment:
    """One factual result paired with its qualification decision."""

    result: AwardResult
    qualification: QualificationResult


@dataclass(frozen=True, slots=True)
class SourceFailure:
    source_name: str
    error_type: str
    message: str


@dataclass(frozen=True, slots=True)
class SourceDiagnostic:
    source_name: str
    message: str


@dataclass(frozen=True, slots=True)
class AwardLookupReport:
    assessments: tuple[AwardAssessment, ...]
    failures: tuple[SourceFailure, ...]
    diagnostics: tuple[SourceDiagnostic, ...] = ()


@dataclass(frozen=True, slots=True)
class LookupProgress:
    """Counts only sources actually scheduled for this lookup."""

    completed_sources: int
    total_sources: int
    source_name: str | None


def _source_update_diagnostic(source, slot):
    if isinstance(slot, SourceFailure):
        return None
    # A missing status report must never discard a successful lookup.
    try:
        return _read_source_status(source)
    except Exception as exc:
        return SourceDiagnostic(
            source.display_name, f'Could not check update status ({type(exc).__name__}).'
        )


def _read_source_status(source):
    messages = []
    coverage = getattr(source.lookup, 'coverage_diagnostic', None)
    if coverage is not None:
        note = coverage()
        if note:
            messages.append(note)
    if cache.source_refresh_pending(source.key):
        messages.append(
            'Requested refresh did not complete. Previously retained data was used. '
            'The update remains pending until the next search.'
        )
    return SourceDiagnostic(source.display_name, ' '.join(messages)) if messages else None


ProgressCallback = Callable[[LookupProgress], None]


def assess_award_result(
    result: AwardResult,
    *,
    max_qualifying_rank: int = DEFAULT_MAX_QUALIFYING_RANK,
) -> AwardAssessment:
    """Qualify one factual AwardResult using any matching registry policy."""
    policy = find_award_policy(result)
    qualification = qualify_award_result(
        result,
        policy,
        max_qualifying_rank=max_qualifying_rank,
    )
    return AwardAssessment(result=result, qualification=qualification)


def _award_sources_for_keys(enabled_source_keys) -> tuple[AwardSource, ...]:
    """None means all sources. An empty selection means the reader turned them all off."""
    if enabled_source_keys is None:
        return AWARD_SOURCES
    allowed = frozenset(enabled_source_keys)
    return tuple(source for source in AWARD_SOURCES if source.key in allowed)


def lookup_awards(
    title: str,
    author: str,
    series: str | None = None,
    on_progress: ProgressCallback | None = None,
    *,
    enabled_source_keys=None,
    max_qualifying_rank: int = DEFAULT_MAX_QUALIFYING_RANK,
) -> AwardLookupReport:
    """Search the enabled sources and apply the rank cutoff to the matches."""
    cleaned_title = title.strip()
    cleaned_author = author.strip()
    if not cleaned_title:
        raise ValueError('title must be a non-empty string')
    if not cleaned_author:
        raise ValueError('author must be a non-empty string')
    cleaned_series = None if series is None else str(series).strip() or None
    return _lookup_awards_from_sources(
        cleaned_title,
        cleaned_author,
        _award_sources_for_keys(enabled_source_keys),
        series=cleaned_series,
        on_progress=on_progress,
        max_qualifying_rank=max_qualifying_rank,
    )


def _lookup_one_source(
    source: AwardSource,
    title: str,
    author: str,
    series: str | None,
    budget=None,
) -> list[AwardResult] | SourceFailure:
    if budget is not None:
        with cache.bind_lookup_budget(budget):
            return _lookup_one_source(source, title, author, series)
    try:
        return source.lookup(title, author, series=series)
    except Exception as exc:
        budget = cache._active_budget.get()
        if getattr(budget, 'trace', None):
            try:
                support_log.event(budget, 'error', source=source.key,
                                  reason=archive_status.failure_reason(exc))
            except Exception:
                pass
        return SourceFailure(
            source_name=source.display_name,
            error_type=type(exc).__name__,
            message=str(exc),
        )


def _lookup_awards_from_sources(
    title: str,
    author: str,
    sources: Iterable[AwardSource],
    series: str | None = None,
    on_progress: ProgressCallback | None = None,
    max_qualifying_rank: int = DEFAULT_MAX_QUALIFYING_RANK,
) -> AwardLookupReport:
    """Run sources in parallel. All workers in this search share one optional refresh."""
    source_list = tuple(sources)
    total = len(source_list)
    with cache.lookup_refresh_budget() as budget:
        support_log.begin(budget, total)
        if on_progress is not None:
            on_progress(
                LookupProgress(
                    completed_sources=0,
                    total_sources=total,
                    source_name=None,
                )
            )

        # Keep the list in display order even when the last source finishes first.
        slots: list[list[AwardResult] | SourceFailure | None] = [None] * total
        elapsed = [0.0] * total

        def timed_lookup(index, source):
            support_log.event(budget, 'source_started', source=source.key)
            start = time.monotonic()
            try:
                return _lookup_one_source(source, title, author, series, budget)
            finally:
                elapsed[index] = time.monotonic() - start

        if total:
            max_workers = total
            with ThreadPoolExecutor(max_workers=max_workers) as pool:
                future_map = {
                    pool.submit(timed_lookup, index, source): index
                    for index, source in enumerate(source_list)
                }
                completed = 0
                for future in as_completed(future_map):
                    index = future_map[future]
                    source = source_list[index]
                    slots[index] = future.result()
                    slot = slots[index]
                    support_log.event(budget, 'source_finished', source=source.key,
                                      ms=round(elapsed[index] * 1000),
                                      matches=None if isinstance(slot, SourceFailure) else len(slot))
                    completed += 1
                    if on_progress is not None:
                        on_progress(
                            LookupProgress(
                                completed_sources=completed,
                                total_sources=total,
                                source_name=source.display_name,
                            )
                        )

        archive_status.record_lookup({source.key: elapsed[i] for i, source in enumerate(source_list)})
        assessments: list[AwardAssessment] = []
        failures: list[SourceFailure] = []
        for slot in slots:
            if isinstance(slot, SourceFailure):
                failures.append(slot)
                continue
            if not slot:
                continue
            for result in slot:
                assessments.append(
                    assess_award_result(
                        result,
                        max_qualifying_rank=max_qualifying_rank,
                    )
                )
        support_log.event(budget, 'check_finished', results=len(assessments), failures=len(failures))
        return AwardLookupReport(
            assessments=tuple(assessments),
            failures=tuple(failures),
            diagnostics=tuple(diagnostic for source, slot in zip(source_list, slots)
                              if (diagnostic := _source_update_diagnostic(source, slot)) is not None),
        )
