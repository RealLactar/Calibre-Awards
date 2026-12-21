"""Award records as reported by the sources."""

from dataclasses import dataclass

_IDENTITY_KINDS = frozenset({'work', 'series', 'author'})


@dataclass(frozen=True, slots=True)
class AwardResult:
    """A single award credit before any selection rules apply.

    work_title names the recipient, which can be a book, series or author.
    A citation may mention a book while the award still belongs to its author.

    The editor shows notes and source_details in the tooltip. A result with
    identity_confirmation_required starts unchecked, even if it qualifies.
    source_identity_note explains what the reader needs to verify.
    """

    work_title: str
    work_author: str
    award_name: str
    award_year: int | None
    category: str | None
    status: str
    rank: int | None
    source_name: str
    source_url: str | None
    notes: str | None = None
    identity_kind: str = 'work'
    is_specifically_cited_work: bool = False
    identity_confirmation_required: bool = False
    source_identity_note: str | None = None
    source_details: tuple[str, ...] = ()
    contributor_role: str | None = None

    def __post_init__(self) -> None:
        if not self.work_title or not self.work_title.strip():
            raise ValueError('work_title must be a non-empty string')
        if not self.work_author or not self.work_author.strip():
            raise ValueError('work_author must be a non-empty string')
        if not self.award_name or not self.award_name.strip():
            raise ValueError('award_name must be a non-empty string')
        if not self.status or not self.status.strip():
            raise ValueError('status must be a non-empty string')
        if not self.source_name or not self.source_name.strip():
            raise ValueError('source_name must be a non-empty string')
        if self.rank is not None and self.rank <= 0:
            raise ValueError('rank must be greater than zero when set')
        if self.award_year is not None and self.award_year <= 0:
            raise ValueError('award_year must be greater than zero when set')
        kind = self.identity_kind.strip() if self.identity_kind else ''
        if kind not in _IDENTITY_KINDS:
            raise ValueError(
                "identity_kind must be 'work', 'series', or 'author'"
            )
        if kind != self.identity_kind:
            raise ValueError(
                "identity_kind must be 'work', 'series', or 'author'"
            )
        if self.contributor_role is not None and (
            self.contributor_role not in ('Translator', 'Editor') or kind != 'author'
            or not self.identity_confirmation_required or self.is_specifically_cited_work
        ):
            raise ValueError('Contributor awards require a role and manual confirmation')
        if not isinstance(self.is_specifically_cited_work, bool):
            raise ValueError('is_specifically_cited_work must be a bool')
        details = self.source_details
        if not isinstance(details, tuple) or isinstance(details, bool):
            raise ValueError('source_details must be a tuple of strings')
        for item in details:
            if not isinstance(item, str) or not item.strip() or item != item.strip():
                raise ValueError(
                    'source_details items must be non-empty stripped strings'
                )
        if not isinstance(self.identity_confirmation_required, bool):
            raise ValueError('identity_confirmation_required must be a bool')
        if self.identity_confirmation_required:
            note = self.source_identity_note
            if not isinstance(note, str) or not note.strip():
                raise ValueError(
                    'source_identity_note is required when '
                    'identity_confirmation_required is True'
                )
        elif self.source_identity_note is not None:
            raise ValueError(
                'source_identity_note requires identity_confirmation_required'
            )
