# Calibre Awards

**1.1.0** · December 26, 2026

Open a book in calibre’s **Edit metadata** window and click **Check Awards**.
You’ll see which prizes the book won and where it made a shortlist or appeared
on a ballot. You can look up awards without adding a column to your library.

For example, a search for *Beloved* by Toni Morrison includes
`Winner - 1988 Pulitzer Prize - Fiction`. Hover over a result to see where
it came from and why the plugin selected it.

## What’s new in 1.1.0

Check Awards can search a saved archive while an update downloads in the
background. The next check uses the updated data once it’s ready. First-time
downloads and manual refreshes can still take longer. Hover over a status dot
in preferences to see the last update and next due date.

Optional [diagnostics](#diagnostics-and-privacy) help troubleshoot slow
checks or unexpected matches. Both options start off. A one-book ZIP may
contain private metadata, including comments and unsaved edits. Review it
before sharing privately.

## Installation

Calibre Awards runs on calibre 6.0 or later on Windows, macOS and Linux.
You don’t need any extra Python packages.

1. Download [Calibre-Awards-1.1.0.zip](https://raw.githubusercontent.com/RealLactar/Calibre-Awards/main/dist/Calibre-Awards-1.1.0.zip) and leave it zipped.
   GitHub’s **Download ZIP** contains the source tree and won’t install as a plugin.
2. In calibre, open **Preferences → Plugins → Load plugin from file**.
3. Select the ZIP and restart calibre.

To upgrade, load the new ZIP the same way. Your settings and downloaded
award lists live in calibre’s configuration directory. To uninstall, select
**Calibre Awards** in **Preferences → Plugins** and click **Remove plugin**.

From a command prompt in the folder containing the ZIP, you can also install it with

```
calibre-customize -a Calibre-Awards-1.1.0.zip
```

## Checking a book

Select one book and open **Edit metadata**. **Check Awards** uses the title
and authors you see in the editor, including changes you haven’t saved.
Some awards also use the series name. The **Calibre Awards** toolbar or menu
item opens the list of supported sources.

The first search may take a while. Later searches can reuse downloaded lists.
**Cancel** or **Esc** dismisses the search. Requests already in progress may
finish in the background. If you switch books or change the search fields
while a lookup is running, run it again for the updated entry.

A check mark is a suggestion. The rules vary by award. For instance, a Newbery
Honor counts as a distinction in its own right. A Dublin shortlist entry starts
unchecked. You can change any selection when saving awards.

- **Review** means you decide whether to include the result.
- **Identity confirmation required** means you should check the author, edition
  or volume. The plugin leaves that row unchecked. A missing middle initial
  can be enough to trigger this warning.
- A series award names the series. A Nobel Prize in Literature belongs to
  the laureate, even when the prize citation mentions the book.
  Credits such as `Sappho / Anne Carson [trans.]` and `Anne Carson (Editor)`
  show the contributor’s role and start unchecked. Selecting one records the
  personal honor with that role, including when your template omits the
  category. Your author metadata stays unchanged.

## Searching by original title

Suppose you file *The Hobbit* as *Хобит* and keep the English title in a
column called **Original title**. You can use the English title for award
searches and keep the Serbian title in your templates and searches.

1. Open **Preferences → Plugins → Calibre Awards → Customize plugin**.
2. Under **Lookup title**, select your single-value text column, for example
   **Original title** (`#original_title`).
3. Apply the setting and run **Check Awards**.

Each search uses one title. If the column is empty or unavailable, the plugin
uses **Title**, the default. The setting follows the column’s lookup name
across libraries. Neither title changes. Spelling and author credits can still
affect a match, especially for translated editions.

## Saving awards

Saving is off by default. To keep awards in your library, create a custom
column of type **Comma separated text, like tags** and restart calibre if
prompted. A column set up for names won’t work here.

In **Customize plugin**, select **Write selected awards to a custom column**
and choose the destination. **Append** keeps what’s there and skips duplicate
entries, ignoring differences in case. **Replace** removes the old values
and keeps only the selected awards. Use it with a column reserved for awards.

Click **Write Selected** to put the checked entries into the editor. You can
still make changes there. **OK** saves the book and **Cancel** discards the
edits. If a formatted entry contains a comma, calibre would split it into two
values, so the plugin skips that entry and tells you which one it skipped.

The default **Award output template** is

```
<placement> - <year> <award> - <category>
```

You can rearrange or omit these fields. If a category is missing, the default
template drops the trailing dash. Keep `<category>` if you want to retain
author and series labels. `<placement>` shows a published rank, such as
`3rd`, or the source’s wording, such as `Winner` or `Honor`.

The rank cutoff defaults to 5. Choose a number from 1 to 100. It applies only
when the source gives a rank. A book’s position in a list says nothing about
its placing. **Restore rank & output defaults** resets just the cutoff and the
template.

## Supported awards

The plugin checks **31 award sources**. You can turn individual sources off
in **Customize plugin**. If you turn them all off, **Check Awards** disappears.
New sources start enabled. Open **Calibre Awards** on the toolbar or menu
for the full list of categories and gaps in coverage.

| Award source | Coverage | Results |
| --- | --- | --- |
| Pulitzer Prizes | Novel 1918–1947 and Fiction 1948–2026 | Winner, Fiction Finalist from 1980 |
| Nebula Awards | Fiction from 1965, Andre Norton from 2005, poetry where listed | Winner, Nominated |
| Hugo Awards | From 1953, including series awards. The 1954 page covers Retro Hugos only | Winner, Finalist, Best Novel ranks for selected years |
| Locus Awards | Literary categories in the Science Fiction Awards Database (SFADB) | Published ranks |
| World Fantasy Awards | Novel and Short Fiction from 1975, Novella from 1982, Collection from 1988 | Winner, Nominee |
| Balrog Award | 1979–1985. Winners only for 1984 and 1985 | Winner, Nomination |
| Bram Stoker Awards | Publication years from 1987 | Winner, Finalist on the final ballot |
| Edgar Awards | Mystery and crime books and stories from 1946. Some early years list winners only | Winner, Nominee |
| Romantic Novel of the Year Awards | Winners from 1960, except 1966 and 2011–2017. Shortlists from 2018 | Winner, Shortlisted |
| Nobel Award | Nobel Prize in Literature | Laureate and prize citation |
| The Booker Prize | From 1969 | Winner, Shortlisted |
| International Booker Prize | Translated books, 2016–2026 | Winner, Shortlisted |
| Wolfson History Prize | Winners from 1972 except 1988, shortlists from 2017 | Winner, Shortlisted |
| Deutscher Buchpreis | From 2005 | Winner, Shortlisted |
| Prix Goncourt | Winners from 1903, third selection from 2018 | Winner, Finalist |
| Miles Franklin Literary Award | From 2007. The 2025 page mixes the shortlist and longlist, so only the winner is included for that year | Winner, Finalist |
| Women's Prize for Fiction | Winners from 1996 including the Orange Prize years, shortlists from 2017 | Winner, Shortlisted |
| National Book Awards | All five categories, 2018–2026 | Winner, Finalist |
| National Book Critics Circle Awards | Winners from 1975, finalists from 1976 | Winner, Finalist |
| PEN/Faulkner Award for Fiction | From 1981 | Winner, Finalist |
| PEN/Hemingway Award for Debut Novel | Winners from 1976, finalists from 2026 | Winner, Finalist |
| International Prize for Arabic Fiction | English-language prize pages from 2020 | Winner, Shortlisted |
| Bad Sex in Fiction Award | 1993–2019, including both 2019 winners | Winner |
| Diagram Prize for Oddest Title of the Year | 42 titles with known authors or editors, 1979–2025 | Winner |
| John Newbery Medal | 1930–2026 | Winner, Honor |
| Dublin Literary Award | From 1996, including the IMPAC years. The 2013 archive has the winner and nine other shortlisted books | Winner, Shortlisted, Longlisted, Nominated |
| Akutagawa Prize | Winners from 1935, nominations for rounds 162 and 175 | Winner, Nominated |
| Naoki Prize | Winners from 1935, nominations for round 175 | Winner, Nominated |
| Mao Dun Literature Prize | Editions 1–11 (1982–2023), nominees for edition 11 | Winner, Honorary award, Nominated |
| Prix Médicis | French fiction from 1958, foreign fiction from 1970, essays from 1985, first selection for 2026 | Winner, Selected |
| CWA Gold Dagger | Winners 1955–2026 including the Crossed Red Herrings, some candidate lists from 2004 | Winner, Shortlisted, Longlisted, Highly Commended |

## Missing results and updates

Check the spelling of the title and author first. A translation may be listed
under a different title. The plugin recognizes [selected English editions](awards/data/english_title_mapping_review_2026-10-07.md)
for four prizes. It doesn’t translate titles automatically.

If a website is unavailable, the other sources can still return matches.
Check the messages below the results to see which sources couldn’t finish.
A search with no matches only tells you what the available records contain.

### Diagnostics and privacy

**Both options start off. No diagnostic file is sent automatically.** You can
report a bug without either file. Choose the least detail needed in **Calibre
Awards preferences → Diagnostics**. Save the settings before reproducing the
problem. The plugin writes unencrypted files under `plugins/calibre_awards/logs`
in calibre’s configuration folder. **Open log folder** takes you there.
Anyone with access to that folder, including backup or sync software, may
be able to read them.

Ordinary award searches may send title, author or series information to award
sites over HTTPS. They also maintain local source caches and timing summaries
when debugging is off. Turning on diagnostics adds local records. It does
not send a support report or give the developer access to your library.

**Clear all diagnostic files** asks once, then immediately stops logging,
cancels book capture and deletes both `calibre-awards.log` and
`calibre-awards-book.zip`. Canceling preferences afterward cannot undo it.
If a file is locked, the plugin identifies which file it could not remove.
Award archives, routine timing summaries, exported copies and previously
shared attachments remain. The individual delete buttons are still available.

#### Slow checks, failed sources or overdue entries

Enable **debug logging** to create `calibre-awards.log`. It records checks
until you turn it off and save, or close calibre.

| Recorded | Why |
| --- | --- |
| Plugin, calibre and Python versions and OS family | Identify compatibility problems |
| UTC timestamps and a random ID for each check | Group concurrent events and measure delays |
| Source keys, timings, request, write, cache, match and failure counts | Locate the slow or unsuccessful step |
| Refresh decisions, retry delays, error categories and sometimes HTTP codes or code locations | Explain skipped updates and distinguish network, parsing and validation problems |

The session log excludes titles, authors, identifiers, metadata values,
library paths, URLs, response bodies and raw exception messages. Counts and
times can still reveal when you used the plugin. The log keeps up to 1 MiB
and drops older entries as it fills. It can include earlier sessions.
**Clear log** deletes it immediately. If logging stays on, later checks can
create a new one.

#### Missing or incorrect matches and write-back issues

Select **Capture the next book only (full metadata and diagnostics)** and
save. Check the affected book next. Even if you cancel or the lookup fails,
this uses the one capture. Its technical events go inside the ZIP. With this
option alone, the separate session log is neither created nor updated.
Select both options only if you also want session logging to continue
after that book. Each checkbox works independently.

To disarm an unused capture, uncheck the option and save.

**Treat `calibre-awards-book.zip` as private.** It can include sensitive
comments, custom fields, unique identifiers, source links and any personal
information, paths or URLs embedded in your metadata. There is no automatic
redaction of those values.

| ZIP entry | Contents and purpose |
| --- | --- |
| `saved.opf` | The saved record in calibre’s metadata format, so the developer can recreate the starting entry in a test library. |
| `editor.opf` | A copy with readable editor fields overlaid, so unsaved changes can be compared with the saved entry. Hidden fields retain saved values. Calculated fields depend on the library. |
| `case.json` | Versions, format names, title, authors, sort fields, series and number, identifiers, publisher, languages, tags, dates, rating, comments and readable custom fields. Includes the actual lookup input, enabled sources, rank limit, title and output settings, matches, qualification reasons, selected values and available write-back details to trace how a result reached the editor. |
| `check.log` | Technical events for that check so timing and errors can be linked to the book without including other checks. |

The plugin does not attach ebook or cover files, the library database,
other book records, the full session log or downloaded web pages. These
are unnecessary for replaying metadata matching. A capture can be partial.
Check the status in Diagnostics and the warnings in `case.json`. The ZIP
records what happened in the editor, not whether you later saved those edits.

#### Sending a book ZIP for analysis

1. Close the award results, reopen **Diagnostics** and use **Open log folder**.
   Review the ZIP contents and confirm the title in `case.json`. Never post
   the ZIP in a public GitHub issue or forum.
2. Click **Copy book ZIP** and paste into a private chat that accepts files.
   Check that the ZIP appears as an attachment before sending. If paste
   fails, drag the ZIP from the log folder or use **Save ZIP as…** and attach
   that copy. Include what you expected and what happened.
3. The clipboard references the local file. Paste before another capture
   replaces it. A new capture replaces the previous ZIP when successfully
   written. Closing calibre, canceling the edit or clearing the log leaves
   the ZIP on disk. **Delete book ZIP** removes the plugin’s copy and cancels
   pending capture. Delete exported copies separately.

If you prefer to keep the metadata private, share a description or reproduce
the issue on a test entry with sensitive details removed.

For reproduction, use an isolated test library with matching custom columns.
Create an empty book and apply the OPF metadata to that record. Compare
the editor fields and settings with case.json, including the original title
lookup field, then repeat the lookup. Inspect the JSON if a field does not
round-trip through OPF. Treat received metadata as untrusted. Never import
a support bundle into your personal library.

For Dublin lists, the plugin requests page controls even when the website hides them.
Dublin identity errors report the award year, list, page, card number and
problem field. Page 0 means the year page, and card numbers start at 1.
These details locate a malformed source entry without logging names, titles
or links. The 2011 archive has a blank author label for *Jasper Jones*.
Calibre Awards restores Craig Silvey from the earlier archive only when the
year, title and both official links match. Other missing identities stop the
update and preserve the previous archive.

### Archive status

**Check Awards** uses a usable saved archive immediately. When it encounters
expired data, the GUI queues that source for a background update. Starting
calibre alone does not download archives. A missing or unusable archive can
still delay a first check if the source needs live data. Bundled fallbacks
remain available where supported.

One worker handles sources in arrival order. Each source gets one optional
refresh per turn, which may require several web requests. Later checks can
queue more expired entries at the back. Checking another book uses saved
data while an update runs. It neither restarts the update nor revises an
earlier result. Check again to see newly saved data. A manual Refresh takes
priority over queued work and its next applicable check may wait for an
active download. Disabling a source removes waiting work. Closing calibre
discards the queue. In-flight requests may finish.

For troubleshooting, **check.log** in a one-book ZIP records refresh decisions
during that check. The ordered `refresh_attempts` and totals in `refresh_counts`
distinguish queued, already queued, active, automatic, manual, retry and
budget decisions. A mixed outcome preserves earlier decisions. To follow
downloads beyond the check, enable session logging before checking the book.
The session log records background starts, finishes, timings, source keys,
request and write counts and error categories under separate random IDs.
Background jobs never append to the book ZIP. The queue holds no book files
or metadata snapshots. Locus temporarily retains the relevant page URL and,
for author validation, the author name in memory. Neither goes in the
technical log. The queue uses the same source sites as normal lookups.

An overdue
entry is due for refresh and may still be usable. For example, one old author
page can leave an archive marked overdue after another page was refreshed.

In **Calibre Awards preferences → Award sources**, hover over a status dot
or source name for details. Green means current, amber means due for refresh,
red indicates an error, and blue indicates a queued or active refresh.
Gray marks disabled, bundled or unavailable data. Hover for the exact state.

Enable **Show advanced source information** to see dates, durations, overdue
counts, failures and retry details below the sources. The list starts compact.
Save preferences to remember the view across sessions. Switching views
does not change source selection, start downloads or enable diagnostics.
The summary names the slowest source for the last completed lookup and
the slowest seen in this calibre session. These times include waiting,
downloading, parsing and matching. They reset when calibre closes.
The progress window names the final one or two sources still running.

The archive lines show local times. **Next due** is the earliest expiration,
not a scheduled download. An enabled source can refresh during an eligible
lookup. For archives saved in parts, **Last updated** is the newest entry.
**Last update duration** measures elapsed time from the first web request
through the final successful cache write in that update. Older archives show
“not recorded” until an update is measured. Attempts with no saved data
are shown separately. Timings are stored locally without book or author names.
Reopen preferences to see changes after another search.

In 1.0.2, an update error leaves the previous usable archive available.
The status line identifies the error category. HTTP errors show the response
code when available. A request without a saved entry can simply mean that an
author did not match. This alone does not trigger a failure delay.
During the session, optional refreshes for a failing source wait 15 minutes,
then one hour, then six hours between attempts. A new manual refresh can
override this. Missing data may still be requested. No timer starts a download.
Green indicates current data, orange overdue, red a failure or damaged data,
blue a pending or running refresh, gray a disabled source and light gray a
bundled or absent archive. For mixed dates, the newest entry and oldest
expiry can belong to different files.

Use **Refresh** beside a source in preferences, or **Refresh all** for the
checked sources. The next search tries to download fresh data. If an update
fails, the plugin keeps the last usable copy and retries later. Refreshing
never changes awards you’ve saved in your library.

The National Book Awards, Diagram Prize and Bad Sex in Fiction Award lists
ship with the plugin. Refresh reloads those lists. New entries come with a
plugin update. The Pulitzer source also includes a copy of the official
records through 2026 in case the website blocks a download.

## Privacy and support

The plugin contacts award sites over HTTPS. Depending on the source, a request
may include the author, title or series. Calibre Awards has no analytics,
account or API key.

[GitHub issues](https://github.com/RealLactar/Calibre-Awards/issues) are
public. Include the calibre and plugin versions, expected award and observed
behavior. Use a public example where possible. Review and redact error
messages. **Keep private book ZIPs out of public reports.** See
[Diagnostics and privacy](#diagnostics-and-privacy) for optional local logs,
what they contain, how to share privately and how to delete them.

## Sources and credits

Calibre Awards is an independent plugin by Agris Taurins. It has no affiliation
with calibre or the award organizations. Award names and source material belong
to their respective owners.

The Balrog records come from the [public ISFDB copy](https://isfdb.stoecker.eu/).
The ISFDB team provides them under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).
The plugin parses the records and normalizes titles and names for matching.

The source notes document gaps, alternate titles and credits for the
[National Book Awards](awards/data/national_book_awards_provenance.md),
[Newbery Medal](awards/data/newbery_provenance.md),
[Gold Dagger](awards/data/cwa_gold_dagger_provenance.md),
[Diagram Prize](awards/data/diagram_provenance.md) and
[Bad Sex in Fiction Award](awards/data/bad_sex_provenance.md).

Calibre Awards is licensed under [GPL-3.0-or-later](LICENSE).
