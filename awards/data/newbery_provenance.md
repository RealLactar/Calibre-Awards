# John Newbery Medal and Honor Books

The American Library Association pages checked on 7 October 2026 contain
427 entries from 1930 through 2026. There are 97 Medal winners and 330
Honor Books. Both distinctions start checked in the editor.

| ALA listing | Records |
| --- | --- |
| [1930–1991](https://www.ala.org/awards/books-media/john-newbery-medal-1) | 278 |
| [1992–2003](https://www.ala.org/awards/books-media/john-newbery-medal) | 48 |
| [2004–2023](https://www.ala.org/awards/books-media/john-newbery-medal-2) | 85 |
| [2024 announcement](https://www.ala.org/news/2024/01/american-library-association-announces-2024-youth-media-award-winners) | 1 Medal, 5 Honors |
| [2025 announcement](https://www.ala.org/news/2025/01/american-library-association-announces-2025-youth-media-award-winners) | 1 Medal, 4 Honors |
| [2026 announcement](https://www.ala.org/news/2026/01/american-library-association-announces-2026-youth-media-award-winners) | 1 Medal, 4 Honors |

The sixteen recent entries agree with page 1 of the [ALA’s March 2026 list](https://www.ala.org/sites/default/files/2026-03/newbery-medals-honors-1922-present.pdf).
The plugin reads the HTML announcements and stops at the Caldecott heading.
A credit must say “written by” or “written and illustrated by.” An illustrator
credit alone won’t match Shawn Harris, Junyi Wu, Daniel Miyares or Marcin Minor.

## Why both Esther Forbes and Esther Hoskins Forbes match

The [1944 entry for *Johnny Tremain*](https://www.ala.org/winner/johnny-tremain) credits Esther Forbes.
Page 120 of the [publisher’s fall 2011 catalog](https://edelweiss-assets.abovethetreeline.com/HM/pdfs/hmhjuv_cat_fall2011.pdf) names Esther Hoskins
Forbes for ISBN 978-0-547-61432-8 and uses Esther Forbes in the biography.
Both names match this entry alone. The result keeps the ALA credit.

Some older headings omit “by.” The parser accepts that form when the
publisher credit starts with “, and published by” and skips the About section.
The [saved heading](../../tests/fixtures/newbery/detail_johnny_tremain.html)
documents the 31 October 2026 correction.

## Updating the archive

The current cache format checks all six pages and the yearly counts above.
An older cache ending in 2023 remains usable if an update fails. The editor
reports the missing years even when there are no matches, and the next
eligible search retries the download. The plugin checks older author credits
on demand and keeps them in memory only.
