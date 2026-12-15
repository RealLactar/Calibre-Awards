"""Read the rank preference. The qualifier validates its own inputs separately."""

DEFAULT_MAX_QUALIFYING_RANK = 5
MIN_MAX_QUALIFYING_RANK = 1
MAX_MAX_QUALIFYING_RANK = 100


def normalize_max_qualifying_rank(value) -> int:
    """Accept whole numbers from 1 to 100, including values saved as strings."""
    if isinstance(value, bool) or value is None:
        return DEFAULT_MAX_QUALIFYING_RANK
    if isinstance(value, int):
        if MIN_MAX_QUALIFYING_RANK <= value <= MAX_MAX_QUALIFYING_RANK:
            return value
        return DEFAULT_MAX_QUALIFYING_RANK
    if isinstance(value, str):
        text = value.strip()
        digits = text[1:] if text.startswith('-') else text
        if not text or not digits.isdecimal():
            return DEFAULT_MAX_QUALIFYING_RANK
        try:
            parsed = int(text)
        except ValueError:
            # Python limits the length of decimal strings it will convert.
            return DEFAULT_MAX_QUALIFYING_RANK
        if MIN_MAX_QUALIFYING_RANK <= parsed <= MAX_MAX_QUALIFYING_RANK:
            return parsed
        return DEFAULT_MAX_QUALIFYING_RANK
    return DEFAULT_MAX_QUALIFYING_RANK
