# Dublin Literary Award test pages

The [year index](https://dublinliteraryaward.ie/prize_years_type-sitemap.xml),
annual pages and complete candidate lists date from 4 October 2026. Each
annual extract keeps the original link, section headings, titles, authors
and book links. A full list replaces each preview in the annual extracts.

## Testing the previews

The site’s `fz0_loadTheLibraryMod` requests the full list from
`/wp-admin/admin-ajax.php?action=fz0_ajax_load_books_list_item_block&load_mode=ajax-load`
using the section’s category IDs and `display_limit=-1`.

`2026-preview.html` keeps the page limits and filters. The two responses
in `2026-longlist-all.html` and `2026-nominated-all.html` contain the complete
lists. Expect 69 nominations and 20 longlisted books, including the six
shortlisted works.

## Expected results

The pages span 1996–2026 and yield 3,608 distinct book and year combinations,
including 31 winners. Keep the strongest distinction for each book in a
given year. A win takes precedence over the shortlist, followed by the
longlist and then the nominations.

The 2013 page and the full response both report an empty longlist. Only the
winner and nine other shortlisted books appear for that year. Felicia
Berliner’s credit uses a WordPress author-post URL. Keep that link and
the site’s spelling of the English titles. A translator alone won’t match.
