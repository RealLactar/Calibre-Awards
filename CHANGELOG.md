# Changelog

## 1.0.0 — release candidate

Calibre Awards now checks 31 award sources. Select an alternate lookup title
for translated editions, review matches and save selected awards to a custom
column. Existing installations continue to use Title by default.

- Add a Lookup title preference for translated editions. Choose a single-value text column such as Original title. Blank or unavailable values fall back to Title.

- Add the National Book Awards from a bundled National Book Foundation archive. All five current categories include official Winners and Finalists for 2018–2026. Coverage excludes earlier years, longlists, and person-level honors. Verified translator credits stay separate from authors. Refresh reloads the shipped archive and retains the last valid copy if reloading fails. New coverage requires a plugin update.

- Prix Médicis: report missing, empty, unreadable or invalid packaged title mappings as a clear source error with guidance to reinstall the complete plugin ZIP and restart Calibre, instead of failing while decoding a missing resource. The cause of the reported installed-resource retrieval failure remains unconfirmed.

- Newbery: accept historical ALA header credits that omit "by" but include an explicit publisher delimiter. Match Esther Hoskins Forbes to the official Esther Forbes credit only for the 1944 Johnny Tremain winning record, preserving ALA provenance and rejecting unrelated authors and records.

- Locus: keep empty HTTP-200 responses from individual SFADB author lookups out of the main results dialog while retaining a URL-specific diagnostic in Calibre's debug log. Empty responses remain indeterminate and uncached; validated fallback and other-source awards survive. Explicit author absence stays silent. Network, access, nonempty parsing/content and annual-page failures remain visible when no validated fallback applies.

- Locus: report empty HTTP-200 author/annual responses as content problems, not failed HTTP requests. Reject unrecognized author HTML without caching it; accept explicit SFADB author-absence messages as no records. Preserve valid author discovery and cache fallback. Live Anne Carson inspection on 2026-10-15 returned HTTP 200 with a zero-byte body, which does not establish author absence.

- Simplify shared selection rows: move routine provenance, scope and qualification prose to row/checkbox tooltips; retain visible REVIEW, identity warnings and source diagnostics, selection defaults and award-only writeback. Add a primary-evidence John le Carré alias limited to the exact 1963 CWA winning record, preserving the original source credit and URL.

- CWA Gold Dagger: recover reviewed and previously cached records omitted by unstable official pagination from their individually verified live result pages. Require reviewed identities as well as coverage counts; keep valid Build 017 fallback and pending refresh state when recovery fails.

- Add the main CWA Gold Dagger and its documented Crossed Red Herrings predecessor: verified winners 1955–2026 and partial explicit candidate distinctions. Exclude other Daggers, retain historical naming and official result provenance, validate paginated coverage, and preserve reliable refresh/fallback behavior.

- Add eleven primary-evidence English-title mappings across existing Akutagawa, Naoki, Mao Dun and Prix Médicis sources. Preserve exact original work identities, translator separation, source provenance and volume/revision confirmation; document excluded candidates and add offline production-lookup regressions.

- Extend Newbery Medal and Honor coverage through 2026 using the official annual ALA HTML announcements, cross-checked against the March 2026 cumulative PDF. Schema 2 requires complete 1930–2026 coverage; schema-1 caches remain explicitly incomplete historical fallback on update failure, with source-level diagnostics and preserved refresh state. Medal/Honor qualification and author/illustrator distinctions are unchanged; 1922–1929 remains out of scope.

### Reliability fixes (A1–A6)
- Keep single/bulk Preferences Refresh nonblocking during surviving retrieval; generation-scoped publication preserves newer requests and valid fallback.
- Require Dublin coverage through the reviewed 2026 floor and prevent regression below previously saved additional years.
- Scope optional refresh budgets to each overlapping lookup and propagate them to source and child-executor workers.
- Reconsider mutable-source RAM after TTL expiry or deferred refresh; cool down failed optional attempts for 60 seconds, while explicit requests retry.
- Report incomplete requested updates independently of award matches, without duplicating row warnings.
- Display factual edition/volume identity notes with a general confirmation caption; retain differing author evidence and unchecked defaults.

### Added
- Add Prix Médicis official French, foreign and essay winner history, including joint winners; all 35 novels in the 2026 first selection appear unchecked for REVIEW. Preserve French identities and category labels, add a verified The Mars Room mapping, and integrate background cache refresh with validated fallback retention.
- Add Mao Dun Literature Prize official winners and honorary awards for editions 1–11, edition 11 nominees and two reviewed English mappings; preserve award dates, eligibility periods and edition/volume identity.

- Add Naoki Prize official winner history, round 175 nominations and two reviewed English title/author mappings; preserve half-year dates, multi-story citations and unchecked nominee review.


- Akutagawa Prize: official Japanese winner history from 1935, joint winners and
  explicit no-award rounds, complete nominations for rounds 162 and 175,
  eight reviewed English winning-work mappings and one nominee mapping.
  Nominations appear unchecked for REVIEW. Original award year, half-year,
  round and work identity remain intact; persistent caching and safe Refresh.

- Dublin Literary Award: official winners, shortlists, longlists and nominations
  from 1996, including complete candidate lists beyond annual-page previews.
  Non-winners appear unchecked for REVIEW; each work/year keeps its strongest
  status. Sitemap discovery, persistent caching and safe refresh fallback.
  Dublin cache schema 2 replaces the earlier winner/shortlist-only cache.
  Translators are not treated as authors.

- Diagram Prize for Oddest Title of the Year: 42 reviewed annual winners
  (1979–2025), offline lookup, complete credited-author matching, Preferences
  and source-specific Refresh.

- Bad Sex in Fiction Award: 28 reviewed historical book winners (1993–2019),
  including both 2019 winners, offline lookup, source attribution and Preferences.

- Balrog Award literary-source coverage for 1979–1985 using the public ISFDB
  copy, with Winners and Nominations, conservative identity matching, cached
  archive retrieval, Preferences and source-specific Refresh.

- Refresh all enabled award sources with one confirmation in Preferences.
  Successful Refresh buttons show Refresh queued for the current preferences
  session; partial failures remain available for retry.

- Wolfson History Prize executable source, with Winner coverage from the
  official archive beginning in 1972 and official Shortlisted coverage
  from 2017

### Fixed

- Bulk Refresh reconciles retries when source selections change, includes newly
  selected sources, and skips requests already queued during the Preferences
  session. Individual retry success updates the bulk button and failure state.

- Nebula prefers separately linked nominee authors over compact citation text,
  preserving titles containing “, by ...”. Its cache version is now 2 so
  archives parsed with the older behavior are rebuilt without affecting other
  sources. Existing modern compact citations remain supported.

- Manual and bulk Refresh now retain validated saved fallback data until a
  replacement succeeds. Requests persist across restarts, bypass the ordinary
  stale-refresh budget, and track Locus author/annual entries independently.
  Failed updates remain pending and are identified in matched results.
- Bulk Refresh retries only failed sources still selected, and continues after
  a source raises an exception. Network and bundled-source messages now describe
  their different behavior accurately.
- Diagram's 2025 winner matches the organizer's verified alternate spelling,
  “Mid-century Montreal's,” without broadening title or author matching.

- Locus now reports SFADB hosting suspension pages as source failures instead
  of treating HTTP 200 responses with no award data as successful no-match
  lookups. Validated stale caches remain usable during failed refreshes.

## 0.3.0 beta - 2026-09-28

### Added

- Edgar Awards
- Romantic Novel of the Year Awards
- International Booker Prize
- Executable award-source count increased from 17 to 20
- Reviewed bundled Pulitzer Fiction/Novel snapshot, used when unattended
  retrieval is blocked
- Nobel Check Awards display of the official English prize motivation and
  of unusual prize statuses (declined, restricted)

### Changed

- Pulitzer cold start uses the reviewed official snapshot. Live refresh
  remains opportunistic. Pulitzer Refresh keeps last-known-good Pulitzer
  data and that snapshot.
- Nobel Literature results are always author-level. Works explicitly named
  in official motivations are citation annotations, not books that won the
  Nobel Prize.
- Nobel lookups follow additional API pages when needed. Saved Nobel cache
  from earlier releases is rebuilt.
- Category is optional in award output. A result with no category omits
  that placeholder and does not leave a fake marker or dangling separator.
- Preferences explains that Check Awards is hidden when no executable award
  sources are enabled.

### Fixed

- Progress-dialog Cancel explanation is no longer clipped
- Check Awards no longer appears when no executable sources are enabled
- Pulitzer Refresh confirmation and status text follow the Pulitzer source
  key rather than the display label

## 0.2.0 beta - 2026-09-01

### Added

Eleven new executable award sources since v0.1.1 (6 sources then, 17 now):

- John Newbery Medal
- The Booker Prize
- Deutscher Buchpreis
- Prix Goncourt
- Miles Franklin Literary Award
- Women's Prize for Fiction
- National Book Critics Circle Awards
- PEN/Faulkner Award for Fiction
- PEN/Hemingway Award for Debut Novel
- International Prize for Arabic Fiction
- Bram Stoker Awards

Also added:

- Persistent per-source award cache
- Per-source cache Refresh controls in Preferences
- In 0.2.0, Preferences listed the National Book Awards as informational because the Foundation's results pages blocked automated access.
- Source-specific qualification rules required by the new awards
  (for example Honor, Shortlisted, and selected Finalist policies)

### Changed

- Executable award-source count increased from 6 to 17
- Preferences now includes per-source Refresh
- Award-source lists in Preferences and Supported Award Sources scroll
  more reliably as the catalog grew
- Nobel source label presented as Nobel Award

### Known limitations

- Pulitzer.org may block unattended retrieval; the plugin uses a reviewed
  official Fiction/Novel snapshot through 2026 and does not bypass browser
  challenges. Live official refresh remains opportunistic.
- Some sources intentionally have partial historical finalist or shortlist
  coverage
- External website changes can temporarily affect lookups

See README.md for the full user-facing limitation list.

## 0.1.1 beta - 2026-08-26

- Support Calibre 6.0 and later

## 0.1.0 beta - 2026-08-25

First public beta / preview.

- Check Awards in the single-book Edit Metadata dialog
- Six executable sources: Pulitzer Prizes, Nebula Awards, Hugo Awards,
  Locus Awards, World Fantasy Awards, and Nobel Prize in Literature
- Optional write-back to a custom column
