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
