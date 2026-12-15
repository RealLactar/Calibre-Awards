"""Exercise the actual editor helpers without importing Calibre or Qt."""
import ast
from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import Mock

ROOT = Path(__file__).resolve().parents[1]


def load_helpers(filename, names, namespace):
    tree = ast.parse((ROOT / filename).read_text(encoding='utf-8'))
    tree.body = [node for node in tree.body
                 if isinstance(node, ast.FunctionDef) and node.name in names]
    exec(compile(tree, filename, 'exec'), namespace)


class LookupTitleTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.helpers = {}
        load_helpers('config.py', {'is_lookup_title_column', '_eligible_fields'}, cls.helpers)
        load_helpers('edit_metadata_hook.py', {
            '_widget_lookup_name', '_find_custom_widget', '_lookup_title',
        }, cls.helpers)

    def setUp(self):
        self.helpers['prefs'] = {'lookup_title_field': '#original'}
        self.widget = SimpleNamespace(
            field_name='#original', col_metadata={'datatype': 'text', 'is_multiple': {}},
            getter=Mock(return_value='  The Hobbit  '), setter=Mock(),
        )
        self.dialog = SimpleNamespace(title=SimpleNamespace(current_val=' Хобит '),
                                      custom_metadata_widgets=[self.widget])

    def lookup(self):
        return self.helpers['_lookup_title'](self.dialog)

    def test_default_ignores_custom_field(self):
        self.helpers['prefs']['lookup_title_field'] = ''
        self.assertEqual(self.lookup(), 'Хобит')
        self.widget.getter.assert_not_called()

    def test_live_edits_without_writeback(self):
        self.assertEqual(self.lookup(), 'The Hobbit')
        self.widget.getter.return_value = 'Čarobni breg'
        self.assertEqual(self.lookup(), 'Čarobni breg')
        self.assertEqual(self.dialog.title.current_val, ' Хобит ')
        self.widget.setter.assert_not_called()

    def test_blank_or_unreadable(self):
        for value in (None, '   ', ['unexpected']):
            self.widget.getter.return_value = value
            self.assertEqual(self.lookup(), 'Хобит')
        self.widget.getter.side_effect = RuntimeError()
        self.assertEqual(self.lookup(), 'Хобит')

    def test_changed_library(self):
        self.widget.field_name = '#other'
        self.assertEqual(self.lookup(), 'Хобит')
        self.widget.field_name = '#original'
        self.widget.col_metadata['is_multiple'] = {'ui_to_list': ','}
        self.assertEqual(self.lookup(), 'Хобит')
        self.widget.getter.assert_not_called()

    def test_column_choices(self):
        fields = Mock()
        fields.custom_field_metadata.return_value = {
            '#original': dict(self.widget.col_metadata, name='Original title'),
            '#awards': {'datatype': 'text', 'is_multiple': True},
            '#date': {'datatype': 'datetime'},
            '#formula': {'datatype': 'composite'},
        }
        choices = self.helpers['_eligible_fields'](fields, self.helpers['is_lookup_title_column'])
        self.assertEqual(choices, [('#original', 'Original title')])


class LookupLifetimeTests(unittest.TestCase):
    def setUp(self):
        class Receiver:
            def __init__(self, parent):
                self._parent = parent

            def parent(self):
                return self._parent

        self.dialog = SimpleNamespace(
            title=SimpleNamespace(current_val='A book'), book_id=21,
            authors=SimpleNamespace(current_val=['A writer']),
            series=SimpleNamespace(current_val=''),
        )
        tree = ast.parse((ROOT / 'edit_metadata_hook.py').read_text(encoding='utf-8'))
        tree.body = [node for node in tree.body if
                     isinstance(node, (ast.ClassDef, ast.FunctionDef)) and node.name in
                     {'_lookup_inputs', '_LookupUiReceiver', '_LookupProgressDialog'}]
        self.selection = Mock()
        self.write = Mock(return_value='')
        self.error = Mock()
        namespace = dict(
            QObject=Receiver, QDialog=SimpleDialog, pyqtSignal=Mock(),
            authors_to_string=' & '.join, _lookup_title=lambda d: d.title.current_val,
            _award_output_template=Mock(), _writeback_can_write=Mock(return_value=True),
            _writeback_status_text=Mock(), AwardSelectionDialog=self.selection,
            _apply_selected_award_writeback=self.write, error_dialog=self.error,
        )
        exec(compile(tree, 'edit_metadata_hook.py', 'exec'), namespace)
        self.progress_class = namespace['_LookupProgressDialog']
        self.receiver = namespace['_LookupUiReceiver'](
            Mock(), 'A book', 'A writer', '', self.dialog, Mock()
        )
        self.report = SimpleNamespace(assessments=('award',))
        self.selection.return_value.exec.return_value = 1

    def test_same_book_can_accept_results(self):
        self.receiver.handle_succeeded(self.report)
        self.write.assert_called_once()

    def test_different_edition_with_identical_metadata(self):
        self.dialog.book_id += 1
        self.receiver.handle_succeeded(self.report)
        self.receiver.handle_failed('offline')
        self.selection.assert_not_called()
        self.error.assert_not_called()

    def test_edited_search_inputs_suppress_results(self):
        for field, value in (('title', 'Other'), ('authors', ['Other']), ('series', 'Other')):
            widget = getattr(self.dialog, field)
            before, widget.current_val = widget.current_val, value
            self.receiver.handle_succeeded(self.report)
            widget.current_val = before
        self.selection.assert_not_called()

    def test_recheck_after_the_selection_dialog(self):
        def accept():
            self.dialog.book_id += 1
            return 1

        self.selection.return_value.exec.side_effect = accept
        self.receiver.handle_succeeded(self.report)
        self.selection.assert_called_once()
        self.write.assert_not_called()

    def test_escape_discards_results(self):
        progress = Mock(_waiting=True, _canceled=False)
        progress.waiting_canceled.emit.side_effect = self.receiver.mark_canceled
        progress.cancel_waiting.side_effect = lambda: self.progress_class.cancel_waiting(progress)
        self.progress_class.reject(progress)
        self.receiver.handle_succeeded(self.report)
        self.receiver.handle_failed('offline')
        self.selection.assert_not_called()
        self.error.assert_not_called()


class SimpleDialog:
    DialogCode = SimpleNamespace(Accepted=1)
