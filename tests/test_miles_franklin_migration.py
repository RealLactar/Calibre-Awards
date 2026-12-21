"""Offline regression cases for the December 2026 Perpetual Wealth migration."""
from unittest import TestCase
from unittest.mock import patch
from tempfile import TemporaryDirectory
from pathlib import Path
from awards import cache, archive_status
from awards.sources import miles_franklin as m


class MigrationTests(TestCase):
    def setUp(self):
        year = patch.object(m, '_current_calendar_year', return_value=2026)
        year.start()
        self.addCleanup(year.stop)
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.addCleanup(cache._reset_runtime_state)
        self.addCleanup(m._reset_runtime_state)
        cache._reset_runtime_state()
        cache.set_cache_directory(directory.name)
        m._reset_runtime_state()
        self.file = Path(directory.name) / 'miles_franklin.json'
        self.records = tuple(m._record_for(y, 'Winner', 'Novel', 'Author')
                             for y in range(2007, 2026))
        self.legacy = [dict(m._record_to_cache_dict(r), source_url=m._LEGACY_HISTORY_URL)
                       for r in self.records]

    def test_new_address(self):
        self.assertEqual(m.HISTORY_URL, 'https://www.perpetualwealth.com.au/philanthropy/'
                         'milesfranklin/judges-and-history-of-recipients/')
        self.assertTrue(m._source_url_is_usable(m.HISTORY_URL))
        self.assertFalse(m._source_url_is_usable(m._LEGACY_HISTORY_URL))

    def test_heading(self):
        for heading in ('20226 Winner', '2026 Winner'):
            html = ('<h2>2026 Miles Franklin Literary Award</h2><button><span>' +
                    heading + '</span></button><p>Omar Musa</p><p>Fierceland</p>')
            rows = m._parse_archive_html(html).records
            self.assertEqual([(r.work_title, r.work_author, r.status) for r in rows],
                             [('Fierceland', 'Omar Musa', 'Winner')])
        self.assertFalse(m._parse_year_lines(2025, ['20226 Winner', 'Author', 'Novel']))

    def test_unrecognized_cache_link_rejected(self):
        self.legacy[0]['source_url'] = m._LEGACY_HISTORY_URL + 'unknown/'
        self.assertIsNone(m._records_from_cache_payload(
            dict(source_urls=[m._LEGACY_HISTORY_URL], records=self.legacy)))

    def test_old_cache_survives_wrong_page(self):
        cache.save_source_cache(m.SOURCE_KEY, m.CACHE_VERSION, records=self.legacy,
            source_urls=[m._LEGACY_HISTORY_URL], ttl_seconds=0,
            coverage=m._coverage_from_records(self.records))
        original = self.file.read_bytes()
        def error_page(url):
            self.assertEqual(url, m.HISTORY_URL)
            cache.note_request(m.SOURCE_KEY)
            return '<h1>Wealth Error Page</h1>'
        with patch.object(m, '_fetch_html', side_effect=error_page):
            self.assertEqual(m._get_archive_records(), self.records)
        self.assertEqual(self.file.read_bytes(), original)
        self.assertIn('Unexpected archive page', archive_status.describe(m.SOURCE_KEY))
