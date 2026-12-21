"""Offline tests for preferences and timings. No web requests."""
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from awards import archive_status as status, cache
from awards.sources import booker
from awards.engine import lookup_awards


class ArchiveStatusTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.addCleanup(cache._reset_runtime_state)
        self.addCleanup(booker._reset_runtime_state)
        self.root = Path(temp.name)
        cache._reset_runtime_state()
        cache.set_cache_directory(self.root)
        self.now = datetime.now(timezone.utc).replace(microsecond=0)
        self.args = dict(records=[{}], coverage={}, source_urls=[], ttl_seconds=86400,
                         generated_at=self.now)
        self.source = SimpleNamespace(SOURCE_KEY='sample', _reset_runtime_state=lambda: None)

    def save(self):
        cache.save_source_cache('sample', 1, **self.args)

    def run_source(self, fn):
        return cache.source_runtime_guard(self.source, fn)()

    def record(self):
        clock = [100.]
        def refresh():
            cache.note_request('sample')
            clock[0] += 2
            cache.note_request('sample')
            clock[0] += 1.2
            self.save()
            clock[0] += 8
        with patch.object(cache.time, 'monotonic', side_effect=lambda: clock[0]):
            self.run_source(refresh)

    def test_first_request_to_last_write_only(self):
        self.record()
        self.run_source(lambda: None)
        line = status.describe('sample')
        self.assertTrue(line.endswith('Last update duration 3.2s'), line)
        self.assertIn('Current', line)
        self.assertIn('Next due ' + status._stamp(self.now+timedelta(days=1)), line)

    def test_old_archive(self):
        self.save()
        self.assertIn('Last update duration not recorded', status.describe('sample'))

    def test_failed_attempt_retains_previous_success(self):
        self.record()
        self.run_source(lambda: cache.note_request('sample'))
        line = status.describe('sample')
        self.assertIn('saved no data', line)
        self.assertIn('Last update duration 3.2s', line)

    def test_mixed_expiries(self):
        for i in (0, 2):
            args = dict(self.args, generated_at=self.now-timedelta(days=i))
            cache.save_cache_entry('sample', 'year', str(i), 1, **args)
        line = status.describe('sample')
        self.assertIn('Overdue', line)
        self.assertIn('1 of 2 entries due', line)
        self.assertIn('Newest entry '+status._stamp(self.now), line)
        self.assertIn('Oldest expiry '+status._stamp(self.now-timedelta(days=1)), line)

    def test_state(self):
        self.assertIn('Bundled', status.describe('diagram', True))
        self.assertIn('No saved archive', status.describe('sample'))
        (self.root/'sample.json').write_text('{')
        self.assertIn('No usable archive', status.describe('sample'))
        cache.request_source_refresh('sample')
        self.assertIn('Refresh queued', status.describe('sample'))

    def test_status_io_is_optional(self):
        with patch.object(status, 'finish', side_effect=OSError):
            self.record()
        self.assertIn('Current', status.describe('sample'))

    def test_failed_network_does_not_store_book_details(self):
        booker._reset_runtime_state()
        with patch.object(booker.urllib.request, 'urlopen', side_effect=OSError('offline')):
            lookup_awards('Unpublished title', 'Anonymous author', enabled_source_keys=('booker',))
        data = (self.root/'.timings'/'booker.json').read_text()
        self.assertIn('attempt', data)
        self.assertNotIn('Unpublished', data)
        self.assertNotIn('Anonymous', data)

    def test_session_peak_survives_next_lookup(self):
        with patch.object(status, '_peak', {}), patch.object(status, '_last', {}):
            status.record_lookup({'a':37, 'b':0.2})
            status.record_lookup({'b':0.1})
            summary = status.slowest([('a','First'), ('b','Second')])
            self.assertIn('Last check — Second (0.1s)', summary)
            self.assertIn('This session — First (37.0s)', summary)

    def test_old_source_version_is_not_current(self):
        cache.save_source_cache('booker', booker.CACHE_VERSION + 1, **self.args)
        self.assertIn('No usable archive', status.describe('booker'))

    def simulate_timeout(self):
        cache.note_request('sample')
        cache.note_failure('sample', TimeoutError('private title'))

    def test_wrapped_network_errors(self):
        from urllib.error import HTTPError, URLError
        for inner, expected in [(HTTPError('private', 403, 'blocked', {}, None), 'HTTP 403'),
                                (URLError(TimeoutError()), 'Request timed out'),
                                (URLError('private'), 'Network connection failed')]:
            outer = ValueError('private')
            outer.__cause__ = inner
            self.assertEqual(status.failure_reason(outer), expected)

    def test_labels(self):
        import json
        self.assertEqual(status.failure_reason(json.JSONDecodeError('x', 'x', 0)), 'Parsing failed')
        self.assertIn('validation', status.failure_reason(ValueError('coverage incomplete')))
        self.assertIn('year selector', status.failure_reason(ValueError('Incomplete year selector')))

    def test_retry_ladder_and_other_sources(self):
        with patch.object(cache.time, 'monotonic', return_value=0) as clock:
            for delay in (900, 3600, 21600, 21600):
                self.run_source(self.simulate_timeout)
                self.assertEqual(cache.retry_seconds('sample'), delay)
                clock.return_value += delay - 1
                with cache.lookup_refresh_budget():
                    self.assertFalse(cache.try_claim_stale_refresh('sample'))
                    self.assertTrue(cache.try_claim_stale_refresh('other'))
                clock.return_value += 1
                self.assertTrue(cache.try_claim_stale_refresh('sample'))

    def test_manual_refresh_bypasses_delay_and_success_resets(self):
        self.save()
        self.run_source(self.simulate_timeout)
        self.assertFalse(cache.try_claim_stale_refresh('sample'))
        cache.request_source_refresh('sample')
        self.assertTrue(cache.try_claim_stale_refresh('sample'))
        self.run_source(self.simulate_timeout)
        self.assertFalse(cache.try_claim_stale_refresh('sample'))
        cache.request_source_refresh('sample')
        self.assertTrue(cache.try_claim_stale_refresh('sample'))
        self.record()
        self.assertEqual(cache.retry_seconds('sample'), 0)
        self.assertNotIn('failed', status.describe('sample'))

    def test_attempt_without_exception_is_neutral(self):
        self.run_source(lambda: cache.note_request('sample'))
        self.assertNotIn('failed', status.describe('sample'))
        self.assertEqual(cache.retry_seconds('sample'), 0)

    def test_fallback_reports_real_adapter_failures(self):
        from awards.sources import nebula, miles_franklin
        for module in (nebula, miles_franklin):
            key = module.SOURCE_KEY
            module._reset_runtime_state()
            self.addCleanup(module._reset_runtime_state)
            def offline():
                cache.note_request(key)
                raise TimeoutError('private title')
            records = {} if module is nebula else ()
            with patch.object(module, '_load_persistent_archive', return_value=(records, {})), \
                    patch.object(module, '_load_live_archive', side_effect=offline):
                if module is nebula:
                    with patch.object(module, '_install_ram_records'):
                        self.assertEqual(module._get_archive_records(), records)
                else:
                    self.assertEqual(module._get_archive_records(), records)
            line = status.describe(key)
            self.assertIn('Request timed out', line)
            self.assertNotIn('private', line)


class IndicatorTests(unittest.TestCase):
    def test_status_colors_and_explanations(self):
        for line, color, phrase in (
            ('Current', '#2dab65', 'within'),
            ('Overdue (1 of 2 entries due)', '#f39c25', 'due'),
            ('Overdue · Update failed', '#ef5350', 'failed'),
            ('Refresh queued · Overdue · Update failed', '#369af7', 'requested'),
            ('Updating · Overdue', '#369af7', 'progress'),
            ('Disabled · Refresh queued · Update failed', '#888888', 'excluded'),
            ('No usable archive', '#ef5350', 'unusable'),
            ('Bundled fallback available', '#b0bac5', 'included'),
            ('No saved archive', '#b0bac5', 'download'),
        ):
            with self.subTest(line=line):
                actual, description = status.indicator(line)
                self.assertEqual(actual, color)
                self.assertIn(phrase, description)
