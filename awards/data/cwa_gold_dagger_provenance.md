# CWA Gold Dagger

The [Crime Writers’ Association](https://thecwa.co.uk/awards-and-competitions/the-daggers/gold-dagger/) dates the Crossed Red Herrings
Award to 1955 and the change to Gold Dagger to 1960. The archive also uses
*Crossed Herrings Dagger* and *KAA Gold Dagger*. Results keep the original
label. The separate translation prize began in 2006. Earlier translated
books that won the main prize still count.

## What the archive contains

On 8 October 2026 the [Gold archive](https://thecwa.co.uk/past-winners/?past_winners_awards%5B0%5D=gold) had 16 pages. The 188 cards
included two repeats and one entry without a year. The [earlier award](https://thecwa.co.uk/past-winners/?past_winners_awards%5B0%5D=gold-crossed-herrings)
added five winners. The CWA’s own [2021 result](https://thecwa.co.uk/past-winners/we-begin-at-the-end/) supplies Chris
Whitaker’s *We Begin at the End*, missing from the archive. The award home
page supplied the 2026 shortlist and 13-book longlist.

| Distinction | Distinct records in the first download |
| --- | ---: |
| Winner | 72 |
| Shortlisted | 90 |
| Longlisted | 29 |
| Highly Commended | 3 |
| Total | 194 |

There’s one winner each year from Winston Graham’s [*The Little Walls*](https://thecwa.co.uk/past-winners/the-little-walls/)
in 1955 to Abigail Dean’s [*The Death of Us*](https://thecwa.co.uk/past-winners/the-death-of-us/) in 2026. The candidate
lists cover parts of 2004–2026. Attica Locke’s [*Bluebird, Bluebird*](https://thecwa.co.uk/past-winners/bluebird-bluebird/)
has no date on either page, so the plugin omits it.

## Why the same pages can give different counts

Following the links from [page 2](https://thecwa.co.uk/past-winners/page/2/?past_winners_awards%5B0%5D=gold) onward a second time returned
191 distinct records. Eight from the first download had disappeared and
five new shortlist entries had appeared. All eight missing books still had
individual CWA result pages. Checking those pages brought the total to 199.

The [coverage list](cwa_gold_dagger_coverage.json) records the expected years,
books and distinctions. When a book drops out of the page listings, the
plugin checks its own CWA page for the title, author, year, award and status.
It does the same for extra books found on a previous download. A longlist
entry that only appears in an announcement must still be in that announcement.
Missing records or a lower distinction prevent the update from replacing the
saved archive. The [test pages](../../tests/fixtures/cwa_gold_dagger/README.md)
reproduce both downloads.

## Matching authors and results

The CWA lists both SA Cosby and S. A. Cosby. Spacing and periods between
initials don’t change the match. When an entry appears twice, a win takes
precedence over the shortlist, and the shortlist takes precedence over the
longlist. Only winners start checked. The CWA gives no numeric places.

On 9 October 2026 the [1963 winner page](https://thecwa.co.uk/past-winners/the-spy-who-came-in-from-the-cold/) credited *The Spy Who
Came in from the Cold* to **John le Carr**. The [author’s bibliography](https://johnlecarre.com/books/the-spy-who-came-in-from-the-cold)
names John le Carré and dates the book to September 1963. [Penguin](https://www.penguin.co.uk/books/179112/the-spy-who-came-in-from-the-cold-by-carre-john-le/9780241978955)
credits the same author on the paperback dated 4 August 2016, ISBN
9780241978955. The plugin accepts John le Carré for this entry alone.
The tooltip shows the credit as it appears on the CWA page.
