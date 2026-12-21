# Calibre Awards

**1.0.0** · December 15, 2026

Open a book in calibre’s **Edit metadata** window and click **Check Awards**.
You’ll see which prizes the book won and where it made a shortlist or appeared
on a ballot. You can look up awards without adding a column to your library.

For example, a search for *Beloved* by Toni Morrison includes
`Winner - 1988 Pulitzer Prize - Fiction`. Hover over a result to see where
it came from and why the plugin selected it.

## Installation

Calibre Awards runs on calibre 6.0 or later on Windows, macOS and Linux.
You don’t need any extra Python packages.

1. Download [Calibre-Awards-1.0.0.zip](https://raw.githubusercontent.com/RealLactar/Calibre-Awards/main/dist/Calibre-Awards-1.0.0.zip) and leave it zipped.
   GitHub’s **Download ZIP** contains the source tree and won’t install as a plugin.
2. In calibre, open **Preferences → Plugins → Load plugin from file**.
3. Select the ZIP and restart calibre.

To upgrade, load the new ZIP the same way. Your settings and downloaded
award lists live in calibre’s configuration directory. To uninstall, select
**Calibre Awards** in **Preferences → Plugins** and click **Remove plugin**.

From a command prompt in the folder containing the ZIP, you can also install it with

```
calibre-customize -a Calibre-Awards-1.0.0.zip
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

### Sharing a diagnostic log

In **Calibre Awards preferences → Diagnostics**, enable debug logging and save.
Reproduce the issue, then use **Open log folder** to review `calibre-awards.log`.
Share the file manually with a description of the problem. Nothing is uploaded.
The file is under `plugins/calibre_awards/logs` in calibre’s configuration folder.
Use **Clear log** to remove earlier entries before a new test. Logging starts
off, stops when calibre exits or you turn it off, and retains up to 1 MiB on disk.

The log records UTC times, software versions, a random identifier per check,
source names, durations, result counts, request and cache counts, refresh decisions,
retry delays and categorized errors. It excludes book metadata, web addresses,
page contents, raw exception messages and library paths.

### Reproducing a book-specific problem

In Diagnostics select **Include full metadata for the next Check Awards only**
and save preferences. Run Check Awards on the affected book. After closing
the results, reopen Diagnostics and check the capture status. Use **Open log
folder** and review `calibre-awards-book.zip` before sharing it privately.
It replaces the previous bundle. **Delete book ZIP** removes it. Clearing
the session log does not delete the book. No capture is armed on restart.

The ZIP contains sensitive data including comments, custom fields, unique
identifiers, and potentially URLs or paths in those fields. It excludes
ebook and cover files. Do not post it on a public issue tracker.

- `saved.opf` contains the database record before the check.
- `editor.opf` overlays readable editable fields, including unsaved changes.
  Hidden fields retain their saved values. Composite values depend on the library.
- `case.json` records the input, column values, settings, source matches,
  qualification decisions, warnings and any applied selection. Applying a
  selection in the editor does not establish that the user saved the book.
- `check.log` contains events for this check only.

For reproduction, use an isolated test library with matching custom columns.
Create an empty book and apply the OPF metadata to that record. Compare
the editor fields and settings with case.json, including the original title
lookup field, then repeat the lookup. Inspect the JSON if a field does not
round-trip through OPF. Treat received metadata as untrusted. Never import
a support bundle into your personal library.

### Archive status

One optional refresh is available per check across all sources. A source marked
`budget_deferred` kept its saved data because that slot was taken. An overdue
entry is due for refresh and may still be usable. For example, one old author
page can leave an archive marked overdue after another page was refreshed.

After a slow check, open **Calibre Awards preferences → Award sources**.
The summary names the slowest source for the last completed lookup and
the slowest seen in this calibre session. These times include waiting,
downloading, parsing and matching. They reset when calibre closes.
The progress window names the final one or two sources still running.

The archive lines show local times. **Next due** is the earliest expiration,
not a scheduled download. An enabled source can refresh during an eligible
lookup. For archives saved in parts, **Last updated** is the newest entry.
**Last update duration** measures elapsed time from the first web request
through the final successful cache write in that lookup. Older archives show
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

Please [report bugs on GitHub](https://github.com/RealLactar/Calibre-Awards/issues).
Include your calibre and plugin versions, the title and author you searched
for, the award you expected, and any error message. If you use **Lookup title**,
include the title the plugin actually searched.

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
