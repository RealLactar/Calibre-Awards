"""Book support bundles use only the one opted-in check."""
from copy import deepcopy
import json
from pathlib import Path
import tempfile
from types import SimpleNamespace as NS
import unittest
from zipfile import ZipFile

from awards import book_case, engine, support_log


class Metadata:
    formats = ('EPUB',)
    cover = 'private/cover.jpg'
    title = 'Saved title'

    def deepcopy_metadata(self):
        return deepcopy(self)

    def set(self, field, value, extra=None):
        setattr(self, field, value)
        if extra is not None:
            setattr(self, field + '_index', extra)


def serialize(obj):
    return json.dumps(vars(obj)).encode()


class CaseTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.addCleanup(support_log.configure)
        self.addCleanup(book_case.arm)
        self.folder = Path(temp.name)
        self.log = self.folder / 'session.log'
        self.saved = Metadata()
        self.dialog = NS(db=NS(new_api=NS(get_metadata=self.get_metadata)), book_id=7)
        for field in book_case.FIELDS:
            setattr(self.dialog, field, NS(current_val=None))
        self.dialog.title.current_val = 'Édited title'
        self.dialog.authors.current_val = ['Sappho', 'Anne Carson [trans.]']
        self.dialog.identifiers.current_val = {'isbn': '1234'}
        self.dialog.custom_metadata_widgets = [
            NS(key='#series', col_metadata={'datatype': 'series'}, getter=lambda: ('ABC', 2)),
            NS(key='#awards', col_metadata={'datatype': 'text'}, getter=lambda: ['Private'])]

    def get_metadata(self, book_id, **kwargs):
        self.assertEqual(book_id, 7)
        self.assertFalse(kwargs['get_cover'])
        return self.saved

    def test_one_check_and_separate_records(self):
        self.assertIsNone(book_case.take())
        support_log.configure(self.log)
        book_case.arm(self.folder)
        case = book_case.take()
        self.assertIsNone(book_case.take())
        case.capture(self.dialog, lambda w: w.key, serialize)
        case.save()
        self.assertEqual(self.saved.title, 'Saved title')
        self.assertEqual(self.saved.cover, 'private/cover.jpg')
        token = book_case.active.set(case)
        try:
            report = engine._lookup_awards_from_sources('Édited title', 'Sappho', [])
        finally:
            book_case.active.reset(token)
        case.results(report)
        engine._lookup_awards_from_sources('Other title', 'Other author', [])
        with ZipFile(case.path) as z:
            self.assertIsNone(z.testzip())
            self.assertEqual(set(z.namelist()), {'saved.opf', 'editor.opf', 'case.json', 'check.log'})
            self.assertEqual(json.loads(z.read('saved.opf')).get('title', Metadata.title), 'Saved title')
            edited = json.loads(z.read('editor.opf'))
            self.assertEqual(edited['title'], 'Édited title')
            self.assertEqual(edited['#series_index'], 2)
            self.assertIsNone(edited['cover'])
            data = json.loads(z.read('case.json'))
            self.assertEqual(data['custom']['#awards']['value'], ['Private'])
            self.assertEqual(data['warnings'], [])
            self.assertEqual(z.read('check.log').count(b'check_started'), 1)
        self.assertNotIn('Sappho', self.log.read_text())
        self.assertNotIn('Private', self.log.read_text())

    def test_deleted_or_replaced_capture_cannot_return(self):
        book_case.arm(self.folder)
        old = book_case.take()
        old.save()
        book_case.arm(self.folder)
        new = book_case.take()
        new.save(outcome='second')
        old.save(outcome='late')
        with ZipFile(new.path) as z:
            self.assertEqual(json.loads(z.read('case.json'))['outcome'], 'second')
        book_case.clear(self.folder)
        new.save()
        self.assertFalse(new.path.exists())

    def test_missing_database_keeps_editor_snapshot(self):
        book_case.arm(self.folder)
        case = book_case.take()
        self.dialog.db = None
        case.capture(self.dialog, lambda w: w.key, serialize)
        case.save()
        with ZipFile(case.path) as z:
            data = json.loads(z.read('case.json'))
            self.assertTrue(data['warnings'])
            self.assertEqual(data['editor']['identifiers'], {'isbn': '1234'})

    def test_share_only_completed_capture(self):
        self.assertIsNone(book_case.shareable(self.folder))
        book_case.arm(self.folder)
        case = book_case.take()
        case.save()
        self.assertIsNone(book_case.shareable(self.folder))
        case.save(outcome='lookup completed')
        self.assertEqual(book_case.shareable(self.folder), case.path)
        book_case.arm(self.folder)
        self.assertIsNone(book_case.shareable(self.folder))
        new = book_case.take()
        self.assertIsNone(book_case.shareable(self.folder))
        new.save(outcome='lookup failed')
        self.assertEqual(book_case.shareable(self.folder), new.path)
        new.path.write_bytes(b'broken')
        self.assertIsNone(book_case.shareable(self.folder))
        book_case.clear(self.folder)
        self.assertIsNone(book_case.shareable(self.folder))

    def test_one_book_only_includes_events_and_preserves_session_file(self):
        for existing in (False, True):
            if existing:
                self.log.write_text('previous session')
            book_case.arm(self.folder)
            case = book_case.take()
            case.capture(self.dialog, lambda w: w.key, serialize)
            token = book_case.active.set(case)
            try:
                source = NS(key='sample', display_name='Sample', lookup=lambda *a, **kw: [])
                report = engine._lookup_awards_from_sources('Test', 'Test', [source])
            finally:
                book_case.active.reset(token)
            case.results(report)
            with ZipFile(case.path) as z:
                self.assertEqual(set(z.namelist()), {'case.json', 'check.log', 'editor.opf', 'saved.opf'})
                events = [json.loads(line) for line in z.read('check.log').splitlines()]
                self.assertEqual([r['event'] for r in events],
                                 ['check_started', 'source_started', 'source_finished', 'check_finished'])
                self.assertTrue(all('utc' in r for r in events))
            before = case.path.read_bytes()
            self.assertIsNone(book_case.take())
            engine._lookup_awards_from_sources('Other', 'Other', [source])
            self.assertEqual(before, case.path.read_bytes())
            self.assertFalse(support_log.enabled())
            self.assertEqual(self.log.exists(), existing)
            if existing:
                self.assertEqual(self.log.read_text(), 'previous session')

    def test_session_failure_does_not_interrupt_capture(self):
        from unittest.mock import patch
        support_log.configure(self.log)
        book_case.arm(self.folder)
        case = book_case.take()
        token = book_case.active.set(case)
        try:
            with patch.object(support_log, '_write', side_effect=OSError('session log locked')):
                report = engine._lookup_awards_from_sources('Test', 'Test', [])
        finally:
            book_case.active.reset(token)
        case.results(report)
        self.assertTrue(support_log.failed())
        self.assertEqual([r['event'] for r in case.events], ['check_started', 'check_finished'])
