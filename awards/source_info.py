"""Descriptions for Supported Award Sources, in the same order as the search list."""

from __future__ import annotations

from dataclasses import dataclass
from urllib.parse import urlparse

from .sources import (
    akutagawa,
    naoki,
    mao_dun,
    medicis,
    cwa_gold_dagger,
    dublin,
    diagram,
    bad_sex_fiction,
    balrog,
    booker,
    bram_stoker,
    edgar,
    international_booker,
    german_book_prize,
    hugo,
    ipaf,
    locus,
    miles_franklin,
    national_book_awards,
    national_book_critics_circle,
    nebula,
    newbery,
    nobel,
    pen_faulkner,
    pen_hemingway,
    prix_goncourt,
    pulitzer,
    romantic_novel_awards,
    womens_prize_fiction,
    world_fantasy,
    wolfson_history,
)

_IDENTITY_SCOPES = frozenset({'work', 'series', 'author'})
_SCOPE_LABELS = {
    'work': 'Work awards',
    'series': 'Series awards',
    'author': 'Author awards',
}


@dataclass(frozen=True, slots=True)
class SourceInfo:
    """Static help metadata for one award source.

    Categories and identity scopes describe current lookup capabilities.
    They do not change lookup, matching, or qualification.
    """

    key: str
    display_name: str
    categories: tuple[str, ...]
    identity_scopes: tuple[str, ...]
    homepage_url: str
    description: str
    limitation: str | None = None

    def __post_init__(self) -> None:
        if not self.key or not self.key.strip() or self.key != self.key.strip():
            raise ValueError('key must be a non-empty string')
        if (
            not self.display_name
            or not self.display_name.strip()
            or self.display_name != self.display_name.strip()
        ):
            raise ValueError('display_name must be a non-empty string')
        if not self.categories:
            raise ValueError('categories must contain at least one label')
        if any(not label or not str(label).strip() for label in self.categories):
            raise ValueError('categories must contain non-empty labels')
        if not self.identity_scopes:
            raise ValueError('identity_scopes must contain at least one scope')
        if any(scope not in _IDENTITY_SCOPES for scope in self.identity_scopes):
            raise ValueError(
                "identity_scopes values must be 'work', 'series', or 'author'"
            )
        if not self.homepage_url or not self.homepage_url.strip():
            raise ValueError('homepage_url must be a non-empty string')
        parsed = urlparse(self.homepage_url.strip())
        if parsed.scheme != 'https' or not parsed.netloc:
            raise ValueError('homepage_url must be an https URL')
        if not self.description or not self.description.strip():
            raise ValueError('description must be a non-empty string')
        if self.limitation is not None and not self.limitation.strip():
            raise ValueError('limitation must be None or a non-empty string')


def _pulitzer_categories() -> tuple[str, ...]:
    return tuple(category for category, _url in pulitzer._CATEGORY_URLS)


def _nebula_categories() -> tuple[str, ...]:
    labels: list[str] = []
    for config in nebula._AWARD_CONFIGS:
        if config.award_name == nebula.AWARD_NAME_NEBULA:
            labels.append(config.category)
        else:
            labels.append(f'{config.award_name} — {config.category}')
    return tuple(labels)


def _hugo_categories() -> tuple[str, ...]:
    return hugo._PARSED_CATEGORIES


def _locus_categories() -> tuple[str, ...]:
    return tuple(locus._SUPPORTED_CATEGORY_LABELS)


def _world_fantasy_categories() -> tuple[str, ...]:
    return world_fantasy._CANONICAL_CATEGORIES


def _bram_stoker_categories() -> tuple[str, ...]:
    return bram_stoker.SOURCEINFO_CATEGORIES


def _edgar_categories() -> tuple[str, ...]:
    return edgar.SOURCEINFO_CATEGORIES


def _romantic_novel_awards_categories() -> tuple[str, ...]:
    return romantic_novel_awards.SOURCEINFO_CATEGORIES


def _nobel_categories() -> tuple[str, ...]:
    return (nobel.CATEGORY_LITERATURE,)


def _booker_categories() -> tuple[str, ...]:
    return (booker.CATEGORY,)


def _international_booker_categories() -> tuple[str, ...]:
    return international_booker.SOURCEINFO_CATEGORIES


def _wolfson_history_categories() -> tuple[str, ...]:
    return wolfson_history.SOURCEINFO_CATEGORIES


def _german_book_prize_categories() -> tuple[str, ...]:
    return (german_book_prize.CATEGORY,)


def _prix_goncourt_categories() -> tuple[str, ...]:
    return (prix_goncourt.CATEGORY,)


def _miles_franklin_categories() -> tuple[str, ...]:
    return (miles_franklin.CATEGORY,)


def _womens_prize_fiction_categories() -> tuple[str, ...]:
    return (womens_prize_fiction.CATEGORY,)


def _nbcc_categories() -> tuple[str, ...]:
    return national_book_critics_circle._SOURCEINFO_CATEGORIES


def _pen_faulkner_categories() -> tuple[str, ...]:
    return (pen_faulkner.CATEGORY,)


def _pen_hemingway_categories() -> tuple[str, ...]:
    return (pen_hemingway.CATEGORY,)


def _ipaf_categories() -> tuple[str, ...]:
    return (ipaf.CATEGORY,)


def _newbery_categories() -> tuple[str, ...]:
    return (newbery.CATEGORY,)


def format_identity_scopes(scopes: tuple[str, ...]) -> str:
    """List the kinds of recipients covered by a source."""
    return ', '.join(_SCOPE_LABELS[scope] for scope in scopes)


def format_source_info(info: SourceInfo) -> str:
    """Return a plain-text help block for one source."""
    lines = [
        info.display_name,
        f'Categories: {", ".join(info.categories)}',
        f'Scope: {format_identity_scopes(info.identity_scopes)}',
        info.description.strip(),
    ]
    if info.limitation is not None:
        lines.append(f'Note: {info.limitation.strip()}')
    return '\n'.join(lines)


SOURCE_INFOS: tuple[SourceInfo, ...] = (
    SourceInfo(
        key='pulitzer',
        display_name='Pulitzer Prizes',
        categories=_pulitzer_categories(),
        identity_scopes=('work',),
        homepage_url=pulitzer.SOURCE_HOME_URL,
        description='Fiction and Novel awards from Pulitzer.org.',
        limitation=(
            'Pulitzer.org may block unattended retrieval. The plugin includes a snapshot '
            'of the official Novel and Fiction results through 2026. If a refresh fails, '
            'you can still search the saved records.'
        ),
    ),
    SourceInfo(
        key='nebula',
        display_name='Nebula Awards',
        categories=_nebula_categories(),
        identity_scopes=('work',),
        homepage_url=nebula.SOURCE_HOME_URL,
        description=(
            'Nebula and Andre Norton awards from the Science Fiction and Fantasy Writers '
            'Association.'
        ),
    ),
    SourceInfo(
        key='hugo',
        display_name='Hugo Awards',
        categories=_hugo_categories(),
        identity_scopes=('work', 'series'),
        homepage_url=hugo.SOURCE_HOME_URL,
        description=(
            'Hugo Awards for individual works and series. Older awards keep their '
            'original category names.'
        ),
    ),
    SourceInfo(
        key='locus',
        display_name='Locus Awards',
        categories=_locus_categories(),
        identity_scopes=('work',),
        homepage_url=locus.SFADB_ORIGIN,
        description=(
            'Ranked Locus literary awards from the Science Fiction Awards '
            'Database.'
        ),
    ),
    SourceInfo(
        key='world_fantasy',
        display_name='World Fantasy Awards',
        categories=_world_fantasy_categories(),
        identity_scopes=('work',),
        homepage_url=world_fantasy.SOURCE_HOME_URL,
        description=(
            'World Fantasy Awards for novels, novellas, short fiction and collections.'
        ),
    ),
    SourceInfo(
        key='balrog',
        display_name='Balrog Award',
        categories=balrog.CATEGORIES,
        identity_scopes=('work',),
        homepage_url=balrog.SOURCE_HOME_URL,
        description=(
            'Balrog literary awards from the Internet Speculative Fiction Database '
            '(ISFDB) copy at stoecker.eu.'
        ),
        limitation=(
            'The archive covers 1979–1985. Only winners are available for 1984 and 1985. '
            'Nominations start unchecked. The categories include Novel, Short Fiction, '
            'Short Story, Collection and Collection/Anthology.'
        ),
    ),
    SourceInfo(
        key='bram_stoker',
        display_name='Bram Stoker Awards',
        categories=_bram_stoker_categories(),
        identity_scopes=('work',),
        homepage_url=bram_stoker.SOURCE_HOME_URL,
        description=(
            'Horror Writers Association awards for horror and dark literature.'
        ),
        limitation=(
            'Results start in 1987 and use the publication year, one year before the '
            'announcement. Final Ballot entries appear as Finalists. Preliminary ballots, '
            'recommendations, screenplays and service awards are excluded. Ties can give '
            'a category more than one winner. Finalists have no ordinal rank.'
        ),
    ),
    SourceInfo(
        key='edgar',
        display_name='Edgar Awards',
        categories=_edgar_categories(),
        identity_scopes=('work',),
        homepage_url=edgar.SOURCE_HOME_URL,
        description=(
            'Edgar Awards from the Mystery Writers of America. Winners and Nominees '
            'include crime and mystery fiction and nonfiction.'
        ),
        limitation=(
            'The year is the ceremony year. Coverage starts in 1946, with only winners in '
            'some early years. Nominees have no published rank. The database includes '
            'Robert L. Fish nominees from 2024. Screen, stage, design, service and '
            'Special Edgar awards are excluded.'
        ),
    ),
    SourceInfo(
        key='romantic_novel_awards',
        display_name='Romantic Novel of the Year Awards',
        categories=_romantic_novel_awards_categories(),
        identity_scopes=('work',),
        homepage_url=romantic_novel_awards.SOURCE_HOME_URL,
        description=(
            "The Romantic Novelists' Association awards for published romantic fiction."
        ),
        limitation=(
            'The winners archive starts in 1960 and skips 1966 and 2011-2017. Shortlists '
            'start in 2018. Results keep the original category names and exclude industry '
            'honors and the Joan Hessayon Award.'
        ),
    ),
    SourceInfo(
        key='nobel',
        display_name='Nobel Award',
        categories=_nobel_categories(),
        identity_scopes=('author',),
        homepage_url=nobel.SOURCE_HOME_URL,
        description=(
            'The Nobel Prize in Literature goes to an author. The result shows [Author: '
            'Name] and the official English motivation. A citation can identify a work '
            'the committee named.'
        ),
        limitation=(
            'Editorial reading lists and biographies do not establish a prize for a book. '
            'The phrase "his epic of the Don" in the 1965 citation for Mikhail Sholokhov '
            'gives no specific title.'
        ),
    ),
    SourceInfo(
        key='booker',
        display_name='The Booker Prize',
        categories=_booker_categories(),
        identity_scopes=('work',),
        homepage_url=booker.SOURCE_HOME_URL,
        description=(
            'Booker Prize winners and shortlisted works from the official '
            'Booker Prize archive.'
        ),
        limitation='Longlisted-only works are not returned.',
    ),
    SourceInfo(
        key='international_booker',
        display_name='International Booker Prize',
        categories=_international_booker_categories(),
        identity_scopes=('work',),
        homepage_url=international_booker.SOURCE_HOME_URL,
        description=(
            'International Booker Prize winners and shortlisted books in translation from '
            '2016 through 2026.'
        ),
        limitation=(
            'The 2005-2015 prize honored an author’s body of work. Longlisted-only works '
            'are excluded. The 2027 Bukhman International Booker Prize falls outside this '
            'archive. Look in the notes for translator credits.'
        ),
    ),
    SourceInfo(
        key='wolfson_history',
        display_name='Wolfson History Prize',
        categories=_wolfson_history_categories(),
        identity_scopes=('work',),
        homepage_url=wolfson_history.SOURCE_HOME_URL,
        description=(
            'Wolfson History Prize winners from 1972 and shortlists from 2017. Some years '
            'have co-equal winners.'
        ),
        limitation=(
            'The archive skips 1988. Lifetime and distinguished-contribution honors are '
            'excluded. List positions do not imply rank. A shortlist may appear before a '
            'winner is announced.'
        ),
    ),
    SourceInfo(
        key='german_book_prize',
        display_name='Deutscher Buchpreis',
        categories=_german_book_prize_categories(),
        identity_scopes=('work',),
        homepage_url=german_book_prize.ARCHIVE_INDEX_URL,
        description=(
            'German Book Prize (Deutscher Buchpreis) winners and shortlisted '
            'novels from the official archive.'
        ),
        limitation='Longlisted-only works are not returned.',
    ),
    SourceInfo(
        key='prix_goncourt',
        display_name='Prix Goncourt',
        categories=_prix_goncourt_categories(),
        identity_scopes=('work',),
        homepage_url=prix_goncourt.SOURCE_HOME_URL,
        description=(
            'French fiction winners and finalists from the Académie Goncourt’s Prix '
            'Goncourt archive.'
        ),
        limitation=(
            'Winners start in 1903. Finalists come from the 3ème sélection beginning in '
            '2018. Books listed only in the first or second selection are not returned.'
        ),
    ),
    SourceInfo(
        key='miles_franklin',
        display_name='Miles Franklin Literary Award',
        categories=_miles_franklin_categories(),
        identity_scopes=('work',),
        homepage_url=miles_franklin.SOURCE_HOME_URL,
        description=(
            'Miles Franklin Literary Award winners and shortlisted novels from '
            'Perpetual’s archive.'
        ),
        limitation=(
            'Coverage starts in 2007. Pre-2007 winners are missing from this archive. A '
            'book must be labeled Finalist, Shortlist or Shortlisted to count as a '
            'finalist. The 2025 page combines the shortlist and longlist, so only the '
            'winner appears.'
        ),
    ),
    SourceInfo(
        key='womens_prize_fiction',
        display_name="Women's Prize for Fiction",
        categories=_womens_prize_fiction_categories(),
        identity_scopes=('work',),
        homepage_url=womens_prize_fiction.SOURCE_HOME_URL,
        description=(
            "Women's Prize for Fiction winners from the current and previous-prizes "
            'pages, with shortlists from the annual announcements.'
        ),
        limitation=(
            'Winners start in 1996, including the Orange Prize years. Shortlisted novels '
            "start in 2017. Longlisted entries alone, the Women's Prize for Non-Fiction "
            'and Discoveries are excluded.'
        ),
    ),
    SourceInfo(
        key='national_book_awards',
        display_name='National Book Awards',
        categories=national_book_awards.CATEGORIES,
        identity_scopes=('work',),
        homepage_url=national_book_awards.SOURCE_HOME_URL,
        description=(
            'National Book Foundation winners and finalists in all five categories from '
            '2018–2026.'
        ),
        limitation=(
            'Refresh reloads the shipped records. The list omits earlier years, longlists '
            'and honors for individuals.'
        ),
    ),
    SourceInfo(
        key='national_book_critics_circle',
        display_name='National Book Critics Circle Awards',
        categories=_nbcc_categories(),
        identity_scopes=('work',),
        homepage_url=national_book_critics_circle.SOURCE_HOME_URL,
        description=(
            'National Book Critics Circle winners and finalists, including the John '
            'Leonard Prize and the Gregg Barrios Book in Translation Prize.'
        ),
        limitation=(
            'The archive uses the book’s publication year. The ceremony follows later. '
            'Winners start in 1975 and finalists in 1976. Older entries keep category '
            'names such as General Nonfiction, Biography/Autobiography and '
            'Autobiography/Memoir. Longlisted-only entries, reviewing citations and '
            'fellowships are excluded.'
        ),
    ),
    SourceInfo(
        key='pen_faulkner',
        display_name='PEN/Faulkner Award for Fiction',
        categories=_pen_faulkner_categories(),
        identity_scopes=('work',),
        homepage_url=pen_faulkner.SOURCE_HOME_URL,
        description=(
            'PEN/Faulkner Award for Fiction winners and finalists, including novels, '
            'novellas and short-story collections.'
        ),
        limitation=(
            'Records start in 1981 and use the ceremony year. The finalists have no '
            'ordinal rank. Longlisted-only entries, PEN/Hemingway, PEN/Malamud and the '
            'Literary Champion award are excluded.'
        ),
    ),
    SourceInfo(
        key='pen_hemingway',
        display_name='PEN/Hemingway Award for Debut Novel',
        categories=_pen_hemingway_categories(),
        identity_scopes=('work',),
        homepage_url=pen_hemingway.SOURCE_HOME_URL,
        description=(
            'PEN/Hemingway Award for Debut Novel winners and finalists. Earlier winners '
            'include first books of fiction.'
        ),
        limitation=(
            'The list uses the ceremony year. Winners start in 1976 and finalists in '
            '2026, when the PEN/Faulkner Foundation took over. Earlier finalists, '
            'runners-up and honorable mentions are omitted. Longlisted-only entries and '
            'the PEN/Faulkner Award for Fiction, PEN/Malamud and Literary Champion awards '
            'are excluded. Finalists have no ordinal rank.'
        ),
    ),
    SourceInfo(
        key='ipaf',
        display_name='International Prize for Arabic Fiction',
        categories=_ipaf_categories(),
        identity_scopes=('work',),
        homepage_url=ipaf.SOURCE_HOME_URL,
        description=(
            'International Prize for Arabic Fiction winners and shortlisted novels. The '
            'prize supports translation of works written in Arabic.'
        ),
        limitation=(
            'The English archive starts in 2020 and lacks the 2008-2019 pages. '
            'Longlisted-only entries are omitted. Try the official English spelling if a '
            'later translation uses a different title. The plugin uses the published '
            'names without automatic transliteration. The shortlist has no ordinal rank.'
        ),
    ),
    SourceInfo(
        key='bad_sex_fiction', display_name='Bad Sex in Fiction Award',
        categories=bad_sex_fiction.CATEGORIES, identity_scopes=('work',),
        homepage_url=bad_sex_fiction.SOURCE_HOME_URL,
        description=(
            'Literary Review’s satirical prize for fiction.'
        ),
        limitation=(
            'The 1993–2019 list includes both 2019 winners. The magazine cancelled the '
            '2020 prize. The historical list fills early gaps and resolves a discrepancy '
            'over the 1994 and 1995 dates. Refresh reloads the bundled archive.'
        ),
    ),
    SourceInfo(
        key='diagram', display_name=diagram.AWARD_NAME,
        categories=diagram.CATEGORIES, identity_scopes=('work',),
        homepage_url=diagram.SOURCE_HOME_URL,
        description=(
            'The Bookseller’s prize for the oddest book title.'
        ),
        limitation=(
            'The plugin includes 42 winners from 1979–2025. The list lacks author or '
            'editor names for 1978, 1981 and 1982. There was no prize in 1987, 1991 or '
            '2017. Results use the award year, which can precede the announcement. '
            'Refresh reloads the bundled archive.'
        ),
    ),
    SourceInfo(
        key='newbery',
        display_name='John Newbery Medal',
        categories=_newbery_categories(),
        identity_scopes=('work',),
        homepage_url=newbery.SOURCE_HOME_URL,
        description=(
            'Newbery Medal winners and Honor Books from the American Library Association '
            '(ALA).'
        ),
        limitation=(
            'The archive covers 1930 through 2026.'
        ),
    ),
    SourceInfo(
        key='dublin', display_name=dublin.AWARD_NAME, categories=dublin.CATEGORIES,
        identity_scopes=('work',), homepage_url=dublin.SOURCE_HOME_URL,
        description='Novels in the Dublin Literary Award archive, including English translations.',
        limitation=(
            'Coverage starts in 1996 and includes the International IMPAC Dublin years. '
            'The 2013 longlist is empty. That year has one winner and nine other shortlisted novels. '
            'Nominated, Longlisted and Shortlisted books start unchecked for review. '
            'Use the English title and the author credited in the archive. '
            'A translator by themselves will not match.'
        ),
    ),
    SourceInfo(
        key='akutagawa', display_name=akutagawa.AWARD_NAME, categories=akutagawa.CATEGORIES,
        identity_scopes=('work',), homepage_url=akutagawa.SOURCE_HOME_URL,
        description='Japanese literary fiction. The winners list starts in 1935.',
        limitation=(
            'Nominations cover rounds 162 (second half of 2019) and 175 (first half of 2026). '
            'January announcements count toward the previous award year. '
            'You can search 12 works by English title. For the rest, use the Japanese title and author. '
            'A later collection or expanded edition may have a different title.'
        ),
    ),
    SourceInfo(
        key='naoki', display_name=naoki.AWARD_NAME, categories=naoki.CATEGORIES,
        identity_scopes=('work',), homepage_url=naoki.SOURCE_HOME_URL,
        description='Japanese popular fiction. The winners list starts in 1935.',
        limitation=(
            'Nominations cover round 175 (first half of 2026). '
            'You can search 5 works by English title. For the rest, use the Japanese title and author. '
            'Where the prize names several stories together, they share one entry. '
            'The High School Students’ Naoki Prize is a separate award.'
        ),
    ),
    SourceInfo(
        key='mao_dun', display_name=mao_dun.AWARD_NAME, categories=mao_dun.CATEGORIES,
        identity_scopes=('work',), homepage_url=mao_dun.SOURCE_HOME_URL,
        description='Chinese novels from the first 11 editions of the Mao Dun Literature Prize (1982–2023).',
        limitation=(
            'The year shown is the award year. Nominations cover only the 11th edition (2023). '
            'You can search 4 works by English title. For the rest, use the Chinese title and author. '
            'Nominees and honorary awards start unchecked. Check the volume or edition before '
            'saving a match for part of a trilogy or a revised text.'
        ),
    ),
    SourceInfo(
        key='medicis', display_name=medicis.AWARD_NAME, categories=medicis.CATEGORIES,
        identity_scopes=('work',), homepage_url=medicis.SOURCE_HOME_URL,
        description='Prix Médicis winners in French fiction, foreign fiction and essays.',
        limitation=(
            'French winners start in 1958, foreign winners in 1970 and essays in 1985. '
            'The archive skips essays for 1988 and 1993. It lists joint winners separately. '
            'The first selection for 2026 includes 18 French and 17 foreign novels. '
            'These appear as Selected and start unchecked. You can search 4 works by English title. '
            'For other books, use the French title. Check the volume when the prize names one.'
        ),
    ),
    SourceInfo(
        key='cwa_gold_dagger', display_name=cwa_gold_dagger.AWARD_NAME,
        categories=cwa_gold_dagger.CATEGORIES, identity_scopes=('work',),
        homepage_url=cwa_gold_dagger.SOURCE_HOME_URL,
        description='Crime Writers’ Association Gold Dagger winners and the earlier Crossed Red Herrings award.',
        limitation=(
            'Winners cover 1955–2026, including the 2021 winner listed on its own page. '
            'Coverage of Shortlisted, Longlisted and Highly Commended books is partial. They start unchecked. '
            'The undated shortlist entry for Bluebird, Bluebird is omitted. '
            'The 1963 winner also matches John le Carré. Other Daggers are separate awards.'
        ),
    ),
)
