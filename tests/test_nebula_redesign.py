"""Offline public Works archive regression tests; no network calls."""
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path
from unittest.mock import patch, MagicMock

from awards import cache
from awards.qualifier import qualify_award_result, QualificationDecision
from awards.sources import nebula

FIXTURES = Path(__file__).parent / 'fixtures' / 'nebula'


def page(year):
    return (FIXTURES / f'works_{year}.html').read_text(encoding='utf-8')


def offline_fetch(opener, url):
    year = int(url.split('yr=')[-1]) if 'yr=' in url else 2025
    return page(year)


class WorksTests(unittest.TestCase):
    def setUp(self):
        cache._reset_runtime_state()
        nebula._clear_caches_for_tests()
        # These captures are Works HTML. Route only the yearly acquisition
        # through its parser, keeping live aggregation and validation intact.
        yearly = patch.object(nebula, '_fetch_finalists_year',
                              side_effect=lambda year: nebula._fetch_works_year(year))
        yearly.start()
        self.addCleanup(yearly.stop)

    def tearDown(self):
        cache._reset_runtime_state()
        nebula._clear_caches_for_tests()

    def test_current_cycle_identities_and_qualification(self):
        _, records = nebula._parse_works_page(page(2025), 2025)
        for title, author, category, status in [
            ('The Buffalo Hunter Hunter', 'Stephen Graham Jones', 'Best Novel', 'Winner'),
            ('The River Has Roots', 'Amal El-Mohtar', 'Best Novella', 'Winner'),
            ('Katabasis', 'R.F. Kuang', 'Best Novel', 'Finalist'),
            ('Into the Wild Magic', 'Michelle Knudsen', nebula.NORTON_CATEGORY, 'Winner'),
        ]:
            record = next(r for r in records if r.work_title == title)
            self.assertEqual((record.work_author, record.category, record.status),
                             (author, category, status))
            self.assertEqual(record.award_year, 2025)
            self.assertTrue(nebula._record_matches(record, title, author))
            result = nebula._to_award_result(record)
            self.assertIsNone(result.rank)
            self.assertTrue(result.source_url.startswith(nebula.WORKS_URL + '?work='))
            self.assertEqual(qualify_award_result(result).decision,
                             QualificationDecision.QUALIFIES if status == 'Winner'
                             else QualificationDecision.REVIEW)
        katabasis = next(r for r in records if r.work_title == 'Katabasis')
        self.assertTrue(nebula._record_matches(katabasis, 'Katabasis', 'R. F. Kuang'))
        self.assertFalse(nebula._record_matches(katabasis, 'Katabasis', 'Stephen Graham Jones'))

    def test_historical_titles_and_structural_author_attribution(self):
        _, records = nebula._parse_works_page(page(1965), 1965)
        dune = next(r for r in records if r.work_title == 'Dune')
        self.assertEqual((dune.work_author, dune.status), ('Frank Herbert', 'Winner'))
        _, records = nebula._parse_works_page(page(1985), 1985)
        title = next(r for r in records if 'by Hokusai' in r.work_title)
        self.assertEqual(title.work_author, 'Roger Zelazny')
        _, records = nebula._parse_works_page(page(2005), 2005)
        self.assertTrue(any(r.award_name == nebula.NORTON_AWARD_NAME for r in records))

    def test_all_live_captured_years_parse_without_dropping_supported_rows(self):
        records = []
        for year in range(1965, 2026):
            records.extend(nebula._parse_works_page(page(year), year)[1])
        self.assertEqual(len(records), 1634)

    def test_actual_upstream_1990_gap_fails_closed_and_installs_nothing(self):
        with patch.object(nebula, '_fetch_html', side_effect=offline_fetch), patch.object(
            nebula, '_supplement_1990_novella', side_effect=lambda rows: rows
        ):
            with self.assertRaisesRegex(nebula.NebulaSourceError, 'Best Novella Winner.*1990'):
                nebula._load_live_archive()
        self.assertEqual(nebula._records_cache, {})

    def test_pagination_and_partial_failure(self):
        first = page(2025) + '<link rel="next" href="?yr=2025&amp;paged=2">'
        with patch.object(nebula, '_fetch_html', side_effect=[first, page(2025)]) as fetch:
            rows = nebula._fetch_works_year(2025)
        self.assertEqual(len(rows), 74)
        self.assertEqual(fetch.call_args_list[1].args[1], nebula.WORKS_URL + '?yr=2025&paged=2')
        with patch.object(nebula, '_fetch_html', side_effect=[first, nebula.NebulaSourceError('HTTP 503')]):
            with self.assertRaisesRegex(nebula.NebulaSourceError, '503'):
                nebula._fetch_works_year(2025)
        with patch.object(nebula, '_fetch_html', return_value=first):
            with self.assertRaisesRegex(nebula.NebulaSourceError, 'loop'):
                nebula._fetch_works_year(2025)

    def test_wrong_cycle_redirect_landing_and_truncation_rejected(self):
        for html in ['<h1>SFWA History and Nebula Awards Library</h1>',
                     page(2025).replace('</table>', '')]:
            with self.assertRaises(nebula.NebulaSourceError):
                nebula._parse_works_page(html, 2025)
        with self.assertRaisesRegex(nebula.NebulaSourceError, 'wrong cycle'):
            nebula._parse_works_page(page(2025), 2024)

    def test_missing_author_unknown_status_and_category_rejected(self):
        for html in [page(2025).replace('Stephen Graham Jones</a>', '</a>'),
                     page(2025).replace('Finalist</span>', 'Unknown</span>'),
                     page(2025).replace('<td>Novel</td>', '<td>Unknown</td>')]:
            with self.assertRaises(nebula.NebulaSourceError):
                nebula._parse_works_page(html, 2025)

    def test_year_selector_gaps_rejected(self):
        with patch.object(nebula, '_fetch_html', return_value=page(2025).replace('value="1990"', 'value=""')):
            with self.assertRaisesRegex(nebula.NebulaSourceError, 'selector'):
                nebula._load_live_archive()

    def test_complete_archive_can_install_when_missing_row_is_supplied(self):
        # Simulate an upstream repair, using the already verified legacy fixture.
        missing = nebula._parse_category_html(
            (FIXTURES / 'best_novella_1990.html').read_text(encoding='utf-8'),
            nebula._BEST_NOVELLA_CONFIG)[0]
        def year_rows(year):
            rows = nebula._parse_works_page(page(year), year)[1]
            return rows + ([missing] if year == 1990 else [])
        with patch.object(nebula, '_fetch_html', side_effect=offline_fetch), patch.object(
            nebula, '_fetch_works_year', side_effect=year_rows
        ):
            archive = nebula._load_live_archive()
        nebula._validate_cached_archive(archive)
        self.assertEqual(set(archive), {c.key for c in nebula._AWARD_CONFIGS})

    def test_actual_incomplete_refresh_preserves_good_disk_cache(self):
        from test_nebula_cache import _complete_archive
        with tempfile.TemporaryDirectory() as directory:
            cache.set_cache_directory(Path(directory).resolve())
            nebula._save_persistent_archive(_complete_archive())
            path = Path(directory) / 'nebula.json'
            original = path.read_bytes()
            def partial_fetch(opener, url):
                html = offline_fetch(opener, url)
                return html.replace('★ Winner', 'Finalist') if 'yr=2025' in url else html
            with patch.object(nebula.cache, 'cache_is_fresh', return_value=False), patch.object(
                nebula, '_fetch_html', side_effect=partial_fetch
            ):
                result = nebula.lookup('Dune', 'Frank Herbert')
            self.assertEqual(result[0].work_title, 'Dune')
            self.assertEqual(path.read_bytes(), original)

    def test_http_redirect_outside_works_is_rejected_with_actual_url(self):
        response = MagicMock()
        response.status = 200
        response.read.return_value = b'<h1>SFWA History and Nebula Awards Library</h1>'
        response.geturl.return_value = 'https://sfwa.org/nebulas/'
        opener = MagicMock()
        opener.open.return_value.__enter__.return_value = response
        with self.assertRaisesRegex(nebula.NebulaSourceError, 'redirected outside archive.*https://sfwa.org/nebulas/'):
            nebula._fetch_html(opener, nebula.WORKS_URL + '?yr=2025')

    def test_multiple_author_links_keep_order_and_identity(self):
        _, rows = nebula._parse_works_page(page(2019), 2019)
        row = next(r for r in rows if r.work_title == 'This Is How You Lose the Time War')
        self.assertEqual(row.work_author, 'Amal El-Mohtar and Max Gladstone')
        self.assertTrue(nebula._record_matches(row, row.work_title, 'Amal El-Mohtar & Max Gladstone'))
        self.assertFalse(nebula._record_matches(row, row.work_title, 'Amal El-Mohtar'))

    def test_reviewed_supplement_fills_only_exact_gap_and_has_official_provenance(self):
        _, records = nebula._parse_works_page(page(1990), 1990)
        novella = tuple(r for r in records if r.category == nebula.CATEGORY_BEST_NOVELLA)
        self.assertFalse(any(r.status == 'Winner' for r in novella))
        filled = nebula._supplement_1990_novella(novella)
        self.assertEqual(filled[:-1], novella)
        winner = filled[-1]
        self.assertEqual(winner, nebula._HEMINGWAY_1990)
        self.assertEqual(winner.source_url, 'https://nebulas.sfwa.org/nominated-work/hemingway-hoax/')
        self.assertEqual(nebula._HEMINGWAY_PROVENANCE[1], 'https://nebulas.sfwa.org/award/best-novella/page/3/')
        self.assertEqual(nebula._record_from_cache_dict(nebula._record_to_cache_dict(winner)), winner)
        result = nebula._to_award_result(winner)
        self.assertIn("Asimov's Magazine", result.notes)
        self.assertIn('not the expanded novel', result.notes)
        self.assertIn(nebula._HEMINGWAY_PROVENANCE[1], result.notes)
        self.assertIsNone(result.rank)
        self.assertEqual(qualify_award_result(result).decision, QualificationDecision.QUALIFIES)
        self.assertTrue(nebula._record_matches(winner, 'The Hemingway Hoax', 'Joe Haldeman'))
        self.assertFalse(nebula._record_matches(winner, 'The Hemingway Hoax: A Novel', 'Joe Haldeman'))
        self.assertFalse(nebula._record_matches(winner, 'The Hemingway Hoax', 'Ernest Hemingway'))

    def test_supplement_is_idempotent_and_restored_live_record_takes_precedence(self):
        _, records = nebula._parse_works_page(page(1990), 1990)
        novella = tuple(r for r in records if r.category == nebula.CATEGORY_BEST_NOVELLA)
        filled = nebula._supplement_1990_novella(novella)
        self.assertIs(nebula._supplement_1990_novella(filled), filled)
        live = replace(nebula._HEMINGWAY_1990, source_url=nebula.WORKS_URL + '?work=hemingway-hoax')
        restored = novella + (live,)
        self.assertIs(nebula._supplement_1990_novella(restored), restored)
        self.assertEqual(sum(r.work_title == 'The Hemingway Hoax' for r in restored), 1)

    def test_conflicting_identity_status_or_duplicates_fail_closed(self):
        _, records = nebula._parse_works_page(page(1990), 1990)
        novella = tuple(r for r in records if r.category == nebula.CATEGORY_BEST_NOVELLA)
        for extra in [
            (replace(nebula._HEMINGWAY_1990, work_author='Ernest Hemingway'),),
            (replace(nebula._HEMINGWAY_1990, status='Finalist'),),
            (replace(nebula._HEMINGWAY_1990, category='Best Novel'),),
            (nebula._HEMINGWAY_1990, nebula._HEMINGWAY_1990),
        ]:
            with self.subTest(extra=extra), self.assertRaises(nebula.NebulaSourceError):
                nebula._supplement_1990_novella(novella + extra)

    def test_supplement_cannot_mask_larger_1990_partial_retrieval(self):
        _, records = nebula._parse_works_page(page(1990), 1990)
        novella = tuple(r for r in records if r.category == nebula.CATEGORY_BEST_NOVELLA)
        for rows in [(), novella[:-1], novella + (replace(novella[0], status='Winner'),)]:
            with self.subTest(rows=rows), self.assertRaises(nebula.NebulaSourceError):
                nebula._supplement_1990_novella(rows)

    def test_full_archive_with_supplement_validates_and_persists(self):
        with tempfile.TemporaryDirectory() as directory:
            cache.set_cache_directory(Path(directory).resolve())
            with patch.object(nebula, '_fetch_html', side_effect=offline_fetch):
                result = nebula.lookup('The Hemingway Hoax', 'Joe Haldeman')
            self.assertEqual(len(result), 1)
            self.assertEqual(result[0].award_year, 1990)
            payload = nebula._load_persistent_archive()
            self.assertIsNotNone(payload)
            self.assertEqual(sum(len(rows) for rows in payload[0].values()), 1635)
            nebula._clear_caches_for_tests()
            with patch.object(nebula, '_fetch_html', side_effect=AssertionError('network')):
                self.assertEqual(nebula.lookup('The Hemingway Hoax', 'Joe Haldeman'), result)

    def test_other_missing_winners_still_fail_validation(self):
        with patch.object(nebula, '_fetch_html', side_effect=offline_fetch):
            archive = nebula._load_live_archive()
        for config in nebula._AWARD_CONFIGS:
            year = max(2000, config.first_year)
            records = tuple(r for r in archive[config.key]
                            if not (r.award_year == year and r.status == 'Winner'))
            with self.subTest(category=config.category), self.assertRaisesRegex(
                nebula.NebulaSourceError, 'Winner records'
            ):
                nebula._validate_category_coverage(config, records, set(range(config.first_year, 2026)))
