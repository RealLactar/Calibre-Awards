# Reviewed SFWA supplement: The Hemingway Hoax (1990 Best Novella)

Reviewed on 2026-11-12 for the specific migration omission, as explicitly
requested by the repository maintainer. This is a factual supplement, not a
rule that generates winners when an archive has gaps.

## Official primary sources verified through the web reader

- https://nebulas.sfwa.org/nominated-work/hemingway-hoax/
  The official work page names Joe Haldeman in its description, identifies
  Asimov’s Magazine as publisher, and labels the work Winner, Best Novella,
  1990. It distinguishes the shorter award-winning text from the longer novel.
  The reader reported a crawl three weeks before this review.
- https://nebulas.sfwa.org/award/best-novella/page/3/
  The official category archive lists the same work under 1990 as the winner,
  with Asimov’s Magazine as publisher. The row omits its author; author evidence
  comes from the official work page, consistent with the pre-existing keyed
  author correction in nebula.py and best_novella_1990.html.
- https://nebulas.sfwa.org/award-year/1990/
  The official annual page lists the other four Novella nominees but omits the
  winner. The redesigned Works table for 1990 exhibits the same omission.

These are reviewed paraphrases, not raw-response HTML fixtures. No secondary
award database supplies the supplement. Direct urllib requests with existing
plugin headers to all three historical URLs on the review date returned HTTP
200 at https://sfwa.org/nebulas/, containing neither the work nor author.
Thus historical primary content was available through the web reader’s indexed
view, not through the plugin’s current live HTTP path. No access controls were
bypassed. The supplement does not depend on those URLs being fetchable at runtime.

## Exact record and edition scope

Title: The Hemingway Hoax. Author: Joe Haldeman. Award: Nebula Award.
Category: Best Novella. Award cycle: 1990. Status: Winner. Rank: unset.
Primary source URL: the official nominated-work page above. Corroborating
source URL: the official category page above. Awarded version: the shorter
novella published in Asimov’s Magazine, not the expanded novel.

AwardResult notes preserve that version distinction and corroborating URL,
including after a disk-cache round trip. The title/author-only lookup cannot
identify editions with identical metadata; its result describes the awarded
novella and does not certify the user's file as that version. This one record
requires exact normalized title matching, so subtitle equivalence cannot attach
the novella result to an explicitly novel-labelled query.

## Application and conflict rules

Only the 1990 Best Novella collection is supplemented, after public retrieval
of all archive years and before unchanged coverage validation. The four official
sibling nominees must all be present: Bones / Pat Murphy; Fool to Believe /
Pat Cadigan; Mr. Boy / James Patrick Kelly; Weatherman / Lois McMaster Bujold.
If an exact live winner is restored, it is retained with its live source URL
and no supplement is added. Reapplication is idempotent. Conflicting author,
status, category, duplicate work records, an unexpected existing winner, or
incomplete sibling coverage fail closed. No other category/year gap is repaired.
