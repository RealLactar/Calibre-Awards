# Changelog

## 1.0.12 — diagnostic build (unreleased)

- Request visible pagination for newer Dublin lists that otherwise stop at 50 entries.
- Restore the missing Craig Silvey credit on the verified 2011 Dublin entry for *Jasper Jones*.
- Identify malformed Dublin cards by year, list, page, position and field without logging book data.

## 1.0.11 — diagnostic build (unreleased)

- Follow and validate Dublin list pages, retaining the saved archive on incomplete responses.
- Use saved data while one background worker rotates through eligible stale sources.
- Record ordered refresh decisions and counts per source. Session logs track background jobs separately.

## 1.0.10 — diagnostic build (unreleased)

- Separate one-book capture from session logging. The ZIP includes its own
  technical log even when session logging is off or a session write fails.
  Both options remain off by default.

## 1.0.9 — diagnostic build (unreleased)

- Default to compact award sources with colored indicators and status tooltips.
  Save **Show advanced source information** to keep detailed rows and slowest
  source timings visible. This preference is independent of diagnostics.

## 1.0.8 — diagnostic build (unreleased)

- Add **Clear all diagnostic files** with one confirmation. Stop logging,
  cancel book capture and remove the local log and book ZIP. Preserve award
  caches and exported copies. Identify any file that could not be deleted.

## 1.0.7 — diagnostic build (unreleased)

- Explain the purpose, contents, exclusions and retention of both local
  diagnostics in preferences and the README. Both start off.
- Copy a completed book ZIP to the clipboard as a file reference or save
  a separate copy for private support. Neither action uploads the file.
- The ZIP can include unsaved edits, comments and custom fields. Review
  before sharing and keep it out of public reports.

## 1.0.6 — diagnostic build (unreleased)

- Add one-book support ZIP capture, off by default, with saved and edited
  OPF metadata, lookup settings, results, selections and a scoped log.
- Keep private metadata out of the general session log.

## 1.0.5 — diagnostic build (unreleased)

- Add optional session debug logging with local folder and clear controls.
- Show how many saved entries are overdue in multi-entry archives.
  Automatic refresh limits and retry intervals are unchanged.

## 1.0.4 — diagnostic build (unreleased)

- Read SFWA’s yearly Nebula Finalists pages and validate winner badges and
  category coverage before replacing saved data.
- Recognize translator and editor credits for Nobel laureates. Show the role
  and leave those personal honors unchecked until selected.

## 1.0.3 — diagnostic build (unreleased)

- Follow the Miles Franklin archive to Perpetual Wealth, retain existing cache
  fallback and recognize the extra digit in the 2026 winner heading.
- Identify an unexpected archive page separately from download failures.

## 1.0.2 — diagnostic build (unreleased)

- Keep failure reasons when a lookup uses a saved archive. Delay repeated
  optional refreshes of the affected source without consuming another slot.
- Color the status markers and clarify mixed expiry dates and Pulitzer fallback.

## 1.0.1 — diagnostic build (unreleased)

- Show the archive state, last update, next due time and last update duration
  for each downloadable source in preferences.
- Identify the last one or two sources still running. Show the slowest source
  for the last check and the current session. Refresh policy is unchanged.

## 1.0.0 — 2026-12-15

### Checking a book

- **Lookup title** lets you search a column such as *Original title* while
  keeping a translated title in calibre. It uses unsaved edits and falls
  back to **Title** if the column is blank or missing.
- Hover over an award to see the source, notes and reason for the suggested
  selection. Warnings about authors, editions and volumes stay visible.
- Changing books or editing a search field discards results still on the way.
  Pressing Escape now has the same effect as clicking Cancel.
- An incomplete search explains when some records were unavailable. An error
  reading a source’s update status no longer hides results from other sources.

### Award coverage

- Added the National Book Awards, Wolfson History Prize, Dublin Literary Award,
  CWA Gold Dagger, Balrog Award, Diagram Prize, Bad Sex in Fiction Award,
  Akutagawa Prize, Naoki Prize, Mao Dun Literature Prize and Prix Médicis.
  The [coverage table](README.md#supported-awards) lists all 31 sources.
- Added English titles for 25 works across the Akutagawa, Naoki, Mao Dun and
  Médicis lists. Each title matches a specific work and author.
- Extended Newbery Medal and Honor coverage through 2026. Older saved lists
  still work through 2023 if the update fails. Fixed several historical author
  credits, including Esther Forbes.
- Updated Nebula searches for the redesigned site and restored a missing
  winner from the award’s published record. Titles containing “, by” now
  survive parsing when the page gives a separate author credit.
- Dublin now reads the complete lists behind the annual previews. Gold Dagger
  searches can recover records skipped by the archive’s page links.
- Locus recognizes SFADB outage pages and rejects empty or unrecognized pages
  before saving them. The 2025 Diagram Prize winner also matches the
  organizer’s alternate spelling.

### Updates and installation

- **Refresh all** queues updates for the enabled sources. If some requests
  fail, retrying skips the ones already queued. Pending requests survive a
  restart when disk caching is available.
- Refresh keeps the last usable copy until the new data passes validation.
  Overlapping searches can finish without losing a newer refresh request.
  Locus tracks author and annual pages separately.
- Damaged cache files and invalid rank settings no longer interrupt a lookup.
  Missing Médicis title files now prompt you to reinstall the plugin.
- The PowerShell build script handles folder names with spaces and apostrophes.

## 0.3.0 beta — 2026-09-28

- Added the Edgar Awards, Romantic Novel of the Year Awards and International
  Booker Prize, bringing the list to 20 sources.
- Included Pulitzer Novel and Fiction records so searches work when the
  Pulitzer site blocks downloads.
- Added Nobel Prize citations and information about declined or restricted
  prizes. Results identify the laureate even when the citation names a book.
  Searches now follow additional pages of Nobel results.
- Removed the extra separator when an award has no category. Fixed clipped
  progress text and hid **Check Awards** when all sources are turned off.

## 0.2.0 beta — 2026-09-01

- Added the John Newbery Medal, Booker Prize, Deutscher Buchpreis, Prix
  Goncourt, Miles Franklin Literary Award, Women’s Prize for Fiction,
  National Book Critics Circle Awards, PEN/Faulkner, PEN/Hemingway,
  International Prize for Arabic Fiction and Bram Stoker Awards.
- Added rules for Honor Books, shortlists and finalists. The National Book
  Awards appeared in preferences for information only at this point.
- Saved award data between sessions and added a **Refresh** button for each
  source. Made the longer list of sources scrollable.

## 0.1.1 beta — 2026-08-26

- Added support for calibre 6.0 and later.

## 0.1.0 beta — 2026-08-25

- Added **Check Awards** to the single-book metadata editor. The first six
  sources were Pulitzer, Nebula, Hugo, Locus, World Fantasy and Nobel.
- Added the option to save selected awards to a custom column.
