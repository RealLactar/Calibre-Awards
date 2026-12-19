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
        self.assertIn('Last updated '+status._stamp(self.now), line)
        self.assertIn('Next due '+status._stamp(self.now-timedelta(days=1)), line)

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
