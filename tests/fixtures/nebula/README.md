# Nebula archive test pages

On 11 November 2026 the old SFWA category links all led to the
[Nebula home page](https://sfwa.org/nebulas/). It returned HTTP 200 but
had none of the year headings the old parser expected.

## Annual lists

The [Works directory](https://sfwa.org/nebulas/works/) has a year selector.
For example, [2025](https://sfwa.org/nebulas/works/?yr=2025) shows the title,
authors, category, year and status for each work.

The files `works_1965.html` through `works_2025.html` keep the selector and
the full table from `https://sfwa.org/nebulas/works/?yr=YYYY`. The tests
supply their own next-page links because the 61 saved pages had none.

| Category | Rows in the saved pages |
| --- | ---: |
| Novel | 384 |
| Novella | 334 |
| Novelette | 382 |
| Short Story | 392 |
| Poem | 6 |
| Andre Norton | 136 |
| Total | 1,634 |

The four fiction categories start in 1965, Andre Norton in 2005 and poetry
in 2025. There was no Short Story winner in 1970. The parser checks for
missing years and winners before replacing the saved archive. Those checks
can’t detect every missing nomination.

## The missing 1990 winner

Both the 1990 directory and the [winners page](https://sfwa.org/nebulas/winners/?yr=1990)
omit the Best Novella winner. The [note on *The Hemingway Hoax*](hemingway_provenance.md)
explains the one extra entry. Including it brings the total to 1,635.
Keep the omission in the saved HTML so the tests continue to exercise it.

## Which year to expect

The [June 2026 ceremony](https://sfwa.org/2026/06/06/61st-annual-nebula-awards-winners/)
honored works published in 2025. The directory gives the award year as
2025 for *The Buffalo Hunter Hunter*, *The River Has Roots* and *Into the
Wild Magic*. *Katabasis* is a finalist. The search accepts both R.F. Kuang
and R. F. Kuang.
