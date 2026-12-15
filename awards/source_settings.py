"""Store disabled sources so newly added awards start enabled."""

from __future__ import annotations

from collections.abc import Mapping


def normalize_disabled_source_keys(value) -> tuple[str, ...]:
    """Clean up saved keys, keeping unknown names until we compare them with the registry."""
    if value is None:
        return ()
    if isinstance(value, str):
        key = value.strip()
        return (key,) if key else ()
    if isinstance(value, Mapping):
        return ()
    try:
        items = tuple(value)
    except TypeError:
        return ()
    seen: set[str] = set()
    keys: list[str] = []
    for item in items:
        if not isinstance(item, str):
            continue
        key = item.strip()
        if not key or key in seen:
            continue
        seen.add(key)
        keys.append(key)
    return tuple(keys)


def compute_enabled_source_keys(all_keys, disabled_keys) -> tuple[str, ...]:
    """Return all_keys order minus normalized disabled keys.

    Unknown disabled keys are ignored. Duplicate all_keys are collapsed.
    """
    disabled = set(normalize_disabled_source_keys(disabled_keys))
    seen: set[str] = set()
    enabled: list[str] = []
    for key in all_keys:
        if key in disabled or key in seen:
            continue
        seen.add(key)
        enabled.append(key)
    return tuple(enabled)
