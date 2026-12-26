# Changelog

## 1.1.0 — 2026-12-26

- Search usable saved archives immediately while a background worker updates overdue sources in turn. Failed updates keep the saved data and pause before retrying. Missing archives and manual refreshes can still take time.
- See which sources are still running. Hover over the colored indicators in preferences for archive status, or enable advanced information for dates, durations and errors.
- Troubleshoot with an optional session log or capture just the next book in a support ZIP. Both start off. No files are sent automatically. Review the ZIP privately before sharing because it can include comments, custom fields and unsaved edits. Clear diagnostic files without deleting award archives.
- Update Nebula, Miles Franklin and Dublin archive readers, including Dublin pagination and the missing Craig Silvey credit for *Jasper Jones*.
- Identify Nobel laureates credited as translators or editors. These personal honors show the contributor’s role and start unchecked.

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
