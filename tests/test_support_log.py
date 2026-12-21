import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from awards import cache, engine, support_log as log


class SupportLogTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.addCleanup(cache._reset_runtime_state)
        self.addCleanup(log.configure)
        self.path = log.path_for(Path(folder.name))
        self.module = SimpleNamespace(SOURCE_KEY='example', _reset_runtime_state=lambda: None)

    def search(self):
        def lookup(title, author, series):
            cache.try_claim_stale_refresh('example')
            cache.note_request('example')
            raise TimeoutError('https://private/' + title + author + series)
        source = SimpleNamespace(key='example', display_name='Example',
                                 lookup=cache.source_runtime_guard(self.module, lookup))
        return engine._lookup_awards_from_sources('SecretTitle', 'SecretName', [source], 'SecretSeries')

    def test_default_off(self):
        self.assertFalse(log.enabled())
        self.search()
        self.assertFalse(self.path.parent.exists())

    def test_privacy_and_disable(self):
        log.configure(self.path, '1.0.5', '9.21')
        self.search()
        text = self.path.read_text()
        self.assertNotIn('Secret', text)
        self.assertNotIn('https:', text)
        self.assertNotIn(str(self.path.parent), text)
        rows = [json.loads(line) for line in text.splitlines()]
        self.assertEqual(rows[-1]['failures'], 1)
        row, = [r for r in rows if r['event'] == 'cache']
        self.assertEqual(row['refresh'], 'automatic')
        self.assertEqual(row['requests'], 1)
        self.assertEqual(row['failure'], 'Request timed out')
        log.configure()
        self.search()
        self.assertEqual(text, self.path.read_text())
        log.clear(self.path)
        self.assertFalse(self.path.exists())

    def test_write_failure_isolated(self):
        log.configure(self.path)
        with patch.object(log, '_write', side_effect=OSError('disk full')):
            self.assertEqual(len(self.search().failures), 1)
        self.assertTrue(log.failed())
        self.assertFalse(log.enabled())

    def test_size_limit(self):
        log.configure(self.path)
        with patch.object(log, '_LIMIT', 1024):
            for _ in range(5):
                self.search()
        self.assertLessEqual(self.path.stat().st_size, 1024)
        rows = [json.loads(line) for line in self.path.read_text().splitlines()]
        self.assertEqual(rows[-1]['event'], 'check_finished')

    def test_parallel_refresh_decisions(self):
        def make_source(key):
            module = SimpleNamespace(SOURCE_KEY=key, _reset_runtime_state=lambda: None)

            def lookup(title, author, series):
                cache.try_claim_stale_refresh(key)
                return []

            return SimpleNamespace(key=key, display_name=key,
                                   lookup=cache.source_runtime_guard(module, lookup))

        log.configure(self.path)
        engine._lookup_awards_from_sources('title', 'author', [make_source('a'), make_source('b')])
        events = [json.loads(line) for line in self.path.read_text().splitlines()]
        self.assertCountEqual([r['refresh'] for r in events if r['event'] == 'cache'],
                              ['automatic', 'budget_deferred'])
        self.assertEqual(len({r['check'] for r in events if 'check' in r}), 1)

    def test_clear_all_stops_logging_and_invalidates_capture(self):
        from awards import book_case
        log.configure(self.path)
        book_case.arm(self.path.parent)
        case = book_case.take()
        case.save()
        book_case.arm(self.path.parent)
        exported = self.path.parent / 'export.zip'
        exported.write_bytes(case.path.read_bytes())
        archive = self.path.parent.parent / 'source_cache' / 'nebula.json'
        archive.parent.mkdir()
        archive.write_bytes(b'archive')
        self.assertEqual(log.clear_all(self.path), [])
        self.assertFalse(book_case.armed())
        self.assertFalse(log.enabled())
        case.save(outcome='late result')
        self.search()
        self.assertFalse(case.path.exists())
        self.assertFalse(self.path.exists())
        self.assertTrue(exported.is_file())
        self.assertEqual(archive.read_bytes(), b'archive')
        self.assertEqual(log.clear_all(self.path), [])

    def test_clear_all_reports_partial_failure_and_attempts_both(self):
        from awards import book_case
        log.configure(self.path)
        book_case.arm(self.path.parent)
        case = book_case.take()
        case.path.mkdir()
        self.assertEqual(log.clear_all(self.path), [case.path.name])
        self.assertFalse(self.path.exists())
        case.path.rmdir()
        book_case.arm(self.path.parent)
        case = book_case.take()
        case.save()
        self.path.mkdir()
        self.assertEqual(log.clear_all(self.path), [self.path.name])
        self.assertFalse(case.path.exists())
