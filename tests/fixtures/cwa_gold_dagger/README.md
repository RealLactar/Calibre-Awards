# Gold Dagger test pages

The excerpts below come from the CWA pages downloaded on 8 October 2026.
Line breaks between tags make the HTML easier to read. The tests also
remove them to check pagination on a compressed page.

- page-1.html: https://thecwa.co.uk/past-winners/?past_winners_awards%5B0%5D=gold
- page-N.html (2–16): https://thecwa.co.uk/past-winners/page/N/?past_winners_awards%5B0%5D=gold
  (N is the actual number). Retain section.books and nav.pagination, including
  titles, author credits, distinction/year and individual result links.
- predecessor.html: https://thecwa.co.uk/past-winners/?past_winners_awards%5B0%5D=gold-crossed-herrings
  Retain section.books and any pagination (none in the captured response).
- home.html: https://thecwa.co.uk/awards-and-competitions/the-daggers/gold-dagger/
- detail.html: https://thecwa.co.uk/past-winners/the-death-of-us/
- supplement-2021.html: https://thecwa.co.uk/past-winners/we-begin-at-the-end/
- detail-1955.html: https://thecwa.co.uk/past-winners/the-little-walls/
- detail-1963.html: https://thecwa.co.uk/past-winners/the-spy-who-came-in-from-the-cold/
- undated.html: https://thecwa.co.uk/past-winners/bluebird-bluebird/

The detail pages keep the main element. Leave the missing date on
*Bluebird, Bluebird* and the truncated John le Carr credit as they appear
on the site. The [coverage notes](../../../awards/data/cwa_gold_dagger_provenance.md)
give the 194 initial results and the breakdown by distinction.

## When entries move between pages

`shifting-page-N.html` contains the books and pagination from a second
download of pages 2–12. That run found 191 entries, including five new
shortlist records, but missed eight from the first download. For each
missing book, `recover-SLUG.html` keeps the main element from
`https://thecwa.co.uk/past-winners/SLUG/`. After checking those pages
the parser should return 199 results.

## The 1963 winner

`le-carre-bibliography.html` preserves the [author’s bibliography](https://johnlecarre.com/books/the-spy-who-came-in-from-the-cold)
as checked on 9 October 2026. It credits John le Carré and dates the novel to
September 1963. The CWA excerpts retain the spelling in the original listing.
