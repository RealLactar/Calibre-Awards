# Nebula redesign investigation — 2026-11-11

Continuation completed 2026-11-12: fresh-cache lookup restored with the reviewed
exact-record SFWA supplement. See “Reviewed supplement and final verification”
below; the earlier failure evidence is retained as investigation history.

## Repository and prior decisions

Inspected AGENTS.md, local main 4818fba, fetched origin/main e882207,
open issues #3 and #4 (neither concerns Nebula), the Nebula parser/cache/tests,
README qualification guidance, and prior Nebula commits c79f6fc, dab3912,
6dda547, 95f9c95, 76caafe and 59a52f2. Remote main adds only .gitignore
exclusions relative to the local checkout. No commits, release builds, plugin
installation, publishing, version changes, or other award-source edits made.
Version 1.0.0 and approved-plugin submission remain on hold.

The prior design deliberately requires every configured category, contiguous
historical years, and winners (except the documented 1970 Short Story no-award
case). It preserves explicit linked authors over title/byline guesses, including
“24 Views of Mt. Fuji, by Hokusai”. Persistent cache version 2 already has a
verified Joe Haldeman attribution override for the missing author in the old
1990 The Hemingway Hoax row. These decisions remain intact.

## Live reproduction and supported public retrieval

`redesign_http_evidence.json` records requests made with the existing plugin's
headers, actual final URLs, HTTP status, body size, heading markup and absence
of old award_list/year markup. All six old category URLs returned HTTP 200 at
https://sfwa.org/nebulas/ with h1 “SFWA History and Nebula Awards Library”.
With caching disabled and RAM cleared, the original lookup for The Buffalo
Hunter Hunter / Stephen Graham Jones raised:

    NebulaSourceError: Nebula Best Novel archive had no year headings

Plain urllib's default headers initially received HTTP 403; the plugin's existing
headers received 200. No authentication, challenge solving, or access-control
bypass was used.

The homepage links to https://sfwa.org/nebulas/works/. Its public HTML year
form uses `select name="yr"` (1965–2025), and ordinary GET requests such as
https://sfwa.org/nebulas/works/?yr=2025 render a work-directory-table with
Work Title, Author(s), Category, Year, Status. Public category links likewise
use category and yr query parameters. This is the supported website UI,
not a promise of an API contract. No WordPress REST/admin-ajax endpoint is
used or assumed stable. Public rel=next links are supported defensively;
none appeared on the captured year tables. Pagination tests are synthetic.

`works_1965.html` through `works_2025.html` are UTF-8 excerpts fetched from
`https://sfwa.org/nebulas/works/?yr=YYYY` on this investigation date, retaining
the year selector and entire directory table, without unrelated scripts,
member UI, or footer. All 61 requests succeeded; 1,634 supported written-work
rows parsed (Novel 384, Novella 334, Novelette 382, Short Story 392, Poem 6,
Andre Norton 136). These are observations of SFWA's migrated records, not
an independently established claim of historical completeness.

## Initial retrieval migration and upstream gap (before supplement)

The live path now follows public cycle-year tables with two bounded retrieval
workers, explicit title and author links, exact cycle years, and work URLs.
It retains legacy category parsing and cache version/source URL identity so
validated existing disk caches remain readable. Public Finalist wording is
preserved; qualification remains REVIEW, as for Nominated, with rank None.
Winners still qualify. Other award sources and qualification rules are unchanged.

Redirects outside the Works directory, wrong cycles, malformed/truncated tables,
unknown categories/statuses, absent author links, pagination loops/failures,
missing years and missing winners fail closed. Records enter RAM/disk only
after all years/categories validate. Existing stale-cache fallback remains.

**Before the reviewed supplement, fresh-cache lookup was blocked by incomplete official data.**
The redesigned 1990 Works table omits The Hemingway Hoax / Joe Haldeman;
https://sfwa.org/nebulas/winners/?yr=1990 also lists only Novel, Novelette and
Short Story winners. The old nominated-work/hemingway-hoax/ and award-year/1990/
URLs both returned HTTP 200 at the generic new homepage. All other required
category-year winner checks passed against the captured archive.

The new path consequently raises:

    NebulaSourceError: Nebula archive was retrieved but no Best Novella Winner records could be parsed for year 1990

A final live fresh-cache lookup through the implemented code reproduced this
validation failure in 48.2 seconds and left zero RAM categories installed.

At that initial stage, no missing-winner exception, fabricated record, private endpoint, or automatic
merge of incomplete live data into a good cache was added. Offline tests assert
this failure installs no archive and leaves a validated cached file byte-for-byte
unchanged. Another test simulates a future upstream repair using the existing
verified historical fixture and demonstrates full archive validation succeeds.
That initial test injection was test-only. The continuation below adds the
explicitly requested, independently reviewed exact production supplement.

This initial finding required either restoration of the missing official record
or a separately reviewed historical supplement. The user then explicitly
requested that supplement using official historical evidence; implementation
and successful live verification are described below.

## 2026 ceremony / 2025 eligibility cycle verification

SFWA's announcement:
https://sfwa.org/2026/06/06/61st-annual-nebula-awards-winners/
identifies the June 6, 2026 ceremony as honoring works published in 2025.
The public Works table uses cycle year 2025:

- The Buffalo Hunter Hunter — Stephen Graham Jones — Novel — Winner.
- The River Has Roots — Amal El-Mohtar — Novella — Winner.
- Katabasis — R.F. Kuang — Novel — Finalist (nominee; REVIEW).
- Into the Wild Magic — Michelle Knudsen — Andre Norton Award — Winner.

The parser keeps 2025 rather than shifting records to ceremony year 2026.
The existing initials normalization matches Calibre author “R. F. Kuang”.

## Initial migration validation and limitations

Checks before the supplement:

- `py -3.14 -m unittest discover -s tests`: 2,561 passed in 37.898 seconds
  (system Python 3.14.7).
- `calibre-debug -c` with the repository added to sys.path and unittest discovery
  for `test_nebula*.py`: 92 passed in 2.942 seconds (embedded Python 3.14.10).
- `git diff --check`: passed.

All automated tests completed. The first embedded test invocation omitted the
repository from sys.path and failed imports; the corrected invocation above
passed. The first system invocation used default Python 3.15 and exposed legacy
test patches that assumed category-based live retrieval; those tests now
explicitly target the retained legacy loader, while redesigned retrieval has
its own tests. Final results above use Python 3.14. No GUI smoke test was run.
Tests are offline.
Current regression cases include current identities/statuses, historical data,
all captured years, title text containing “by”, multiple linked authors, Norton,
wrong-author rejection, public pagination, redirects, partial network failures,
missing years, bad rows, current upstream incompleteness and cache preservation.

Fresh archive retrieval requires 62 public requests (index plus 61 cycles), with
a maximum of two active requests and existing cache TTL/fallback. Website markup
and available year choices can change. The public tables expose no independent
per-year total or manifest; winner/year validation cannot prove that every
historical nominee survived migration. Interactive Calibre GUI testing and plugin
installation/release were not performed. Installed system Python is 3.14.7 and
Calibre embedded Python is 3.14.10, rather than the older versions in AGENTS.md.

## Reviewed supplement and final verification — 2026-11-12

The user explicitly authorized a supplement for this exact omission. Official
SFWA historical work and category pages were opened through the web reader and
confirm the result; their publisher/version distinction is documented in
[hemingway_provenance.md](hemingway_provenance.md). Historical content is
available in the reader's indexed view; current direct HTTP requests still
redirect to the redesigned homepage. This distinction is retained in the
provenance, rather than claiming those legacy HTTP responses contain the work.

The production supplement is a single named immutable record: The Hemingway
Hoax / Joe Haldeman / Nebula Award / Best Novella / 1990 / Winner, using the
original official work URL. Its result notes identify the shorter Asimov's
Magazine novella, distinguish it from the expanded novel, retain the second
SFWA provenance URL, and state that edition identity cannot be certified by
title and author alone. This record does not use generic subtitle matching.

Application requires all four known sibling nominees and no conflicting winner.
Restoration of the exact live record suppresses the supplement, preserving its
live URL; reapplication cannot duplicate it. Conflicting identity/status or a
larger partial retrieval fails closed. Existing coverage validation, winner
qualification, no-rank behavior, stale cache fallback, cache format/version,
and other award sources remain unchanged. Cache round-trip tests preserve
provenance/version notes. No general-purpose winner generation was introduced.

Final real-network verification is recorded in
[hemingway_live_verification.json](hemingway_live_verification.json). It started
with an empty RAM archive and a new empty temporary disk-cache directory.
Instrumentation delegated unchanged to real production HTTP retrieval; no
network responses were mocked or supplied by fixtures.

- 62 public HTTP requests succeeded, with no source failures.
- Cold lookup for The Hemingway Hoax / Joe Haldeman: 47.4336 seconds.
- 1,634 live records plus the exact reviewed supplement: 1,635 records validated
  and persisted successfully.
- Raw category/year checks found only one missing required winner: 1990 Best
  Novella. After supplementation, no other required winner gaps remained for
  Novel/Novella/Novelette/Short Story 1965–2025, Norton 2005–2025, and Poem 2025.
  The existing documented 1970 Short Story no-award exception remains unchanged.
- The Hemingway Hoax (1990 Novella Winner), Dune (1965 Novel Winner), The Buffalo
  Hunter Hunter (2025 Novel Winner), The River Has Roots (2025 Novella Winner),
  Katabasis (2025 Novel Finalist), and Into the Wild Magic (2025 Norton Winner)
  all returned the expected identities, source URLs, statuses, and unset ranks.
- Subsequent archive lookups took 8–11 ms; RAM reset followed by validated disk
  reload took 18.2 ms without another HTTP request. The explicitly novel-labelled
  query The Hemingway Hoax: A Novel returned no novella result.
- All live queries shared the archive from that one genuine cold load; they
  were not six separate network archive rebuilds.

Final automated checks:

- `py -3.14 -m unittest discover -s tests`: **2,567 passed**, 40.187 seconds.
- `calibre-debug -c` with repository sys.path and `test_nebula*.py` discovery:
  **98 passed**, 5.067 seconds.
- `git diff --check`: passed.

No automated tests were left unrun. No GUI smoke test, installation, commit,
release, or publishing was performed. Nebula fresh-cache lookup is restored for
the supported archive and validated cases. Remaining limits are slow cold loads,
future site changes, lack of an independent historical nominee-count manifest,
and inability to distinguish identically titled editions from title/author
metadata alone. This is not a claim of an exhaustive edition or nominee audit.
Version 1.0.0 and approved-plugin submission remain on hold.

This continuation changes awards/sources/nebula.py,
tests/test_nebula_redesign.py, and this report; it adds
hemingway_provenance.md and hemingway_live_verification.json in this directory.
The full uncommitted migration inventory follows.

## Exact changed paths

- awards/sources/nebula.py
- tests/test_nebula_architecture.py
- tests/test_nebula_cache.py
- tests/test_nebula_redesign.py
- tests/fixtures/nebula/README.md
- tests/fixtures/nebula/redesign_http_evidence.json
- tests/fixtures/nebula/hemingway_provenance.md
- tests/fixtures/nebula/hemingway_live_verification.json
- tests/fixtures/nebula/works_YYYY.html, one file for each integer year 1965–2025
  inclusive (61 exact consecutive filenames).

Exact filename inventory (69 modified/new files):

```text
awards/sources/nebula.py
tests/test_nebula_architecture.py
tests/test_nebula_cache.py
tests/test_nebula_redesign.py
tests/fixtures/nebula/README.md
tests/fixtures/nebula/redesign_http_evidence.json
tests/fixtures/nebula/hemingway_provenance.md
tests/fixtures/nebula/hemingway_live_verification.json
tests/fixtures/nebula/works_1965.html
tests/fixtures/nebula/works_1966.html
tests/fixtures/nebula/works_1967.html
tests/fixtures/nebula/works_1968.html
tests/fixtures/nebula/works_1969.html
tests/fixtures/nebula/works_1970.html
tests/fixtures/nebula/works_1971.html
tests/fixtures/nebula/works_1972.html
tests/fixtures/nebula/works_1973.html
tests/fixtures/nebula/works_1974.html
tests/fixtures/nebula/works_1975.html
tests/fixtures/nebula/works_1976.html
tests/fixtures/nebula/works_1977.html
tests/fixtures/nebula/works_1978.html
tests/fixtures/nebula/works_1979.html
tests/fixtures/nebula/works_1980.html
tests/fixtures/nebula/works_1981.html
tests/fixtures/nebula/works_1982.html
tests/fixtures/nebula/works_1983.html
tests/fixtures/nebula/works_1984.html
tests/fixtures/nebula/works_1985.html
tests/fixtures/nebula/works_1986.html
tests/fixtures/nebula/works_1987.html
tests/fixtures/nebula/works_1988.html
tests/fixtures/nebula/works_1989.html
tests/fixtures/nebula/works_1990.html
tests/fixtures/nebula/works_1991.html
tests/fixtures/nebula/works_1992.html
tests/fixtures/nebula/works_1993.html
tests/fixtures/nebula/works_1994.html
tests/fixtures/nebula/works_1995.html
tests/fixtures/nebula/works_1996.html
tests/fixtures/nebula/works_1997.html
tests/fixtures/nebula/works_1998.html
tests/fixtures/nebula/works_1999.html
tests/fixtures/nebula/works_2000.html
tests/fixtures/nebula/works_2001.html
tests/fixtures/nebula/works_2002.html
tests/fixtures/nebula/works_2003.html
tests/fixtures/nebula/works_2004.html
tests/fixtures/nebula/works_2005.html
tests/fixtures/nebula/works_2006.html
tests/fixtures/nebula/works_2007.html
tests/fixtures/nebula/works_2008.html
tests/fixtures/nebula/works_2009.html
tests/fixtures/nebula/works_2010.html
tests/fixtures/nebula/works_2011.html
tests/fixtures/nebula/works_2012.html
tests/fixtures/nebula/works_2013.html
tests/fixtures/nebula/works_2014.html
tests/fixtures/nebula/works_2015.html
tests/fixtures/nebula/works_2016.html
tests/fixtures/nebula/works_2017.html
tests/fixtures/nebula/works_2018.html
tests/fixtures/nebula/works_2019.html
tests/fixtures/nebula/works_2020.html
tests/fixtures/nebula/works_2021.html
tests/fixtures/nebula/works_2022.html
tests/fixtures/nebula/works_2023.html
tests/fixtures/nebula/works_2024.html
tests/fixtures/nebula/works_2025.html
```
