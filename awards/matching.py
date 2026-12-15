"""Title comparisons shared by the award sources."""

from __future__ import annotations

import re

_STANDALONE_AMPERSAND_RE = re.compile(r'\s+&\s+')


def normalize_title_conjunctions(value: str) -> str:
    """Treat a standalone ampersand as ‘and’. Leave names such as AT&T intact."""
    return _STANDALONE_AMPERSAND_RE.sub(' and ', value)
