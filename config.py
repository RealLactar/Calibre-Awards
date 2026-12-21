"""Settings for the single-book editor. calibre saves the form on Apply or OK.
Refresh queues an update immediately, even if the user later cancels the form.
Diagnostics are local and opt-in. Clearing, copying and exporting are immediate
actions. The clipboard holds a file reference, so a later capture can change
what a paste attaches. Use Save ZIP as for a separate, stable copy.
"""

from calibre_plugins.calibre_awards.awards import book_case, support_log
from queue import Empty, Queue
from threading import Thread

from calibre.gui2 import error_dialog, question_dialog
from calibre.gui2.ui import get_gui
from calibre.utils.config import JSONConfig
from calibre_plugins.calibre_awards.awards.cache_control import (
    BUNDLED_SOURCE_KEYS,
    CACHE_REFRESH_BUTTON_LABEL,
    SOURCES_GROUP_HINT,
    bind_refresh_enabled_to_checkbox,
    bind_source_refresh_callback,
    cache_refresh_source_rows,
    run_source_cache_refresh_if_confirmed,
    source_cache_refresh_confirm_body,
    source_cache_refresh_confirm_title,
    source_cache_refresh_failure_text,
    source_cache_refresh_status_text,
    source_refresh_description,
    bulk_refresh_description,
)
from calibre_plugins.calibre_awards.awards.formatter import (
    DEFAULT_AWARD_OUTPUT_TEMPLATE,
)
from calibre_plugins.calibre_awards.awards.rank_cutoff import (
    DEFAULT_MAX_QUALIFYING_RANK,
    MAX_MAX_QUALIFYING_RANK,
    MIN_MAX_QUALIFYING_RANK,
    normalize_max_qualifying_rank,
)
from calibre_plugins.calibre_awards.awards.source_info import SOURCE_INFOS
from calibre_plugins.calibre_awards.awards.source_settings import (
    normalize_disabled_source_keys,
)
from calibre_plugins.calibre_awards.awards.unavailable_sources import (
    unavailable_award_sources,
    unavailable_source_status_text,
    unavailable_source_tooltip_rich_text,
)
from qt.core import (
    QCheckBox,
    QComboBox,
    QFont,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QRadioButton,
    QSpinBox,
    Qt,
    QTimer,
    QVBoxLayout,
    QWidget,
)

WRITEBACK_MODE_APPEND = 'append'
WRITEBACK_MODE_REPLACE = 'replace'
_UNAVAILABLE_ITEM_ROLE = Qt.ItemDataRole.UserRole + 1

# Stored under Calibre's config directory as plugins/calibre_awards.json.
prefs = JSONConfig('plugins/calibre_awards')
prefs.defaults['award_output_template'] = DEFAULT_AWARD_OUTPUT_TEMPLATE
prefs.defaults['lookup_title_field'] = ''
prefs.defaults['writeback_enabled'] = False
prefs.defaults['writeback_field'] = ''
prefs.defaults['writeback_mode'] = WRITEBACK_MODE_APPEND
prefs.defaults['max_qualifying_rank'] = DEFAULT_MAX_QUALIFYING_RANK
# Opt-out list: a source added in a later release starts enabled.
prefs.defaults['disabled_source_keys'] = []
prefs.defaults['show_advanced_source_info'] = False


def _award_output_template_from_value(value) -> str:
    text = '' if value is None else str(value).strip()
    return text or DEFAULT_AWARD_OUTPUT_TEMPLATE


def _writeback_enabled_from_value(value) -> bool:
    return bool(value)


def _writeback_field_from_value(value) -> str:
    return '' if value is None else str(value).strip()


def _writeback_mode_from_value(value) -> str:
    text = '' if value is None else str(value).strip().casefold()
    if text == WRITEBACK_MODE_REPLACE:
        return WRITEBACK_MODE_REPLACE
    return WRITEBACK_MODE_APPEND


def _is_eligible_writeback_column(meta) -> bool:
    # Multiple-value text only: Calibre splits that field on commas.
    if not meta or meta.get('datatype') != 'text':
        return False
    if not meta.get('is_multiple'):
        return False
    display = meta.get('display') or {}
    if display.get('is_names', False):
        return False
    return True


def _library_field_metadata():
    gui = get_gui()
    if gui is None:
        return None
    db = getattr(gui, 'current_db', None)
    if db is None:
        return None
    return db.field_metadata


def is_lookup_title_column(meta):
    return bool(meta and meta.get('datatype') == 'text' and not meta.get('is_multiple'))


def _eligible_writeback_fields(field_metadata):
    return _eligible_fields(field_metadata, _is_eligible_writeback_column)


def _eligible_fields(field_metadata, eligible) -> list[tuple[str, str]]:
    if field_metadata is None:
        return []
    custom = field_metadata.custom_field_metadata(include_composites=False)
    items = []
    for lookup_name, meta in custom.items():
        if not eligible(meta):
            continue
        display_name = meta.get('name') or lookup_name
        items.append((lookup_name, display_name))
    items.sort(key=lambda item: str(item[1]).casefold())
    return items


def _read_status_rows(rows, results):
    # No QWidget references in this thread. Closing preferences need not wait for disk I/O.
    from calibre_plugins.calibre_awards.awards import archive_status
    try:
        for key, _ in rows:
            try:
                line = archive_status.describe(key, key in BUNDLED_SOURCE_KEYS)
            except Exception:
                line = 'Archive status unavailable'
            results.put((key, line))
    finally:
        results.put((None, ''))


class ConfigWidget(QWidget):
    """Preference controls; Calibre persists them only from save_settings()."""

    def __init__(self):
        QWidget.__init__(self)
        layout = QVBoxLayout()
        # Keep the last rows visible when calibre restores a short preferences window.
        layout.setSizeConstraint(QVBoxLayout.SizeConstraint.SetMinimumSize)
        self.setLayout(layout)

        title_group = QGroupBox('Lookup title', self)
        title_layout = QVBoxLayout(title_group)
        self.title_combo = QComboBox(title_group)
        self.title_combo.addItem('Title', '')
        for key, name in _eligible_fields(_library_field_metadata(), is_lookup_title_column):
            self.title_combo.addItem(f'{name} ({key})', key)
        stored = prefs['lookup_title_field']
        if stored:
            if self.title_combo.findData(stored) < 0:
                self.title_combo.addItem(f'{stored} (unavailable in this library)', stored)
            self.title_combo.setCurrentIndex(self.title_combo.findData(stored))
        title_layout.addWidget(self.title_combo)
        title_hint = QLabel(
            'Choose a single-value text column such as Original title. '
            'If it is blank or unavailable, Check Awards uses Title. '
            'Neither title is changed.', title_group,
        )
        title_hint.setWordWrap(True)
        title_layout.addWidget(title_hint)
        layout.addWidget(title_group)

        sources_group = QGroupBox('Award sources', self)
        sources_layout = QVBoxLayout(sources_group)
        hint = QLabel(SOURCES_GROUP_HINT, sources_group)
        hint.setWordWrap(True)
        sources_layout.addWidget(hint)
        disabled_keys = set(
            normalize_disabled_source_keys(prefs['disabled_source_keys'])
        )
        self.source_checkboxes = {}
        self.source_refresh_buttons = {}
        self._refresh_queued_keys = set()
        self._bulk_refresh_retry_keys = None
        from calibre_plugins.calibre_awards.awards import archive_status
        rows = cache_refresh_source_rows()
        self.advanced_sources = QCheckBox('Show advanced source information', sources_group)
        self.advanced_sources.setChecked(prefs['show_advanced_source_info'] is True)
        self.advanced_sources.setToolTip(
            'Show archive dates, update durations, failures, retries and slowest sources. '
            'This setting does not enable logging or refresh any sources.'
        )
        sources_layout.addWidget(self.advanced_sources)
        self._source_details = []
        self._status_dots = {}
        summary = archive_status.slowest(rows)
        if summary:
            timing = QLabel(summary, sources_group)
            timing.setWordWrap(True)
            timing.setTextFormat(Qt.PlainText)
            timing.setToolTip('Entire source lookup, including any wait, network activity and matching.')
            sources_layout.addWidget(timing)
            self._source_details.append(timing)
        self._archive_labels = {}
        self._archive_lines = {}
        for source_key, display_name in rows:
            # Current capabilities only; stale disabled keys have no checkbox.
            # Refresh is enabled from the open checkbox, not stored prefs.
            row = QWidget(sources_group)
            row_layout = QHBoxLayout(row)
            row_layout.setContentsMargins(0, 0, 0, 0)
            checkbox = QCheckBox(display_name, row)
            enabled = source_key not in disabled_keys
            checkbox.setChecked(enabled)
            refresh_btn = QPushButton(CACHE_REFRESH_BUTTON_LABEL, row)
            refresh_btn.setObjectName(f'cache_refresh_{source_key}')
            refresh_btn.setAutoDefault(False)
            refresh_btn.setDefault(False)
            refresh_btn.setEnabled(enabled)
            refresh_btn.clicked.connect(
                bind_source_refresh_callback(
                    self._on_refresh_cached_source,
                    source_key,
                    display_name,
                )
            )
            checkbox.toggled.connect(
                bind_refresh_enabled_to_checkbox(refresh_btn)
            )
            self.source_checkboxes[source_key] = checkbox
            self.source_refresh_buttons[source_key] = refresh_btn
            dot = QLabel(row)
            dot.setTextFormat(Qt.TextFormat.RichText)
            self._status_dots[source_key] = dot
            row_layout.addWidget(dot)
            row_layout.addWidget(checkbox)
            row_layout.addStretch(1)
            row_layout.addWidget(refresh_btn)
            sources_layout.addWidget(row)
            label = QLabel('Reading archive…', sources_group)
            label.setTextFormat(Qt.PlainText)
            label.setWordWrap(True)
            label.setIndent(18)
            label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
            label.setToolTip(
                'Local time. For multi-file sources, last updated is the newest saved entry '
                'and next due is the earliest expiry. Updates run on eligible searches. '
                'Duration covers the first web request through the last saved entry.'
            )
            self._archive_labels[source_key] = label
            checkbox.toggled.connect(lambda _, key=source_key: self._show_archive_line(key))
            sources_layout.addWidget(label)
            self._source_details.append(label)
            self._show_archive_line(source_key)
        self._archive_results = Queue()
        self._archive_timer = QTimer(self)
        self._archive_timer.timeout.connect(self._receive_archive_lines)
        self._archive_timer.start(75)
        Thread(target=_read_status_rows, args=(rows, self._archive_results), daemon=True).start()
        for info in unavailable_award_sources():
            row = QWidget(sources_group)
            row_layout = QHBoxLayout(row)
            row_layout.setContentsMargins(0, 0, 0, 0)
            name_label = QLabel(info.display_name, row)
            status_label = QLabel(
                unavailable_source_status_text(info.status),
                row,
            )
            status_font = QFont(status_label.font())
            status_font.setItalic(True)
            status_label.setFont(status_font)
            name_label.setEnabled(False)
            status_label.setEnabled(False)
            tooltip = unavailable_source_tooltip_rich_text(info.tooltip)
            name_label.setToolTip(tooltip)
            status_label.setToolTip(tooltip)
            row.setToolTip(tooltip)
            row_layout.addWidget(name_label)
            row_layout.addStretch(1)
            row_layout.addWidget(status_label)
            sources_layout.addWidget(row)
        buttons = QWidget(sources_group)
        buttons_layout = QHBoxLayout(buttons)
        buttons_layout.setContentsMargins(0, 0, 0, 0)
        select_all = QPushButton('Select All', buttons)
        select_none = QPushButton('Select None', buttons)
        select_all.clicked.connect(self.select_all_sources)
        select_none.clicked.connect(self.select_no_sources)
        self.refresh_all_button = QPushButton('Refresh all', buttons)
        self.refresh_all_button.setAutoDefault(False)
        self.refresh_all_button.clicked.connect(self._on_refresh_all_sources)
        buttons_layout.addWidget(select_all)
        buttons_layout.addWidget(select_none)
        buttons_layout.addStretch(1)
        buttons_layout.addWidget(self.refresh_all_button)
        sources_layout.addWidget(buttons)
        self.cache_status = QLabel('', sources_group)
        self.cache_status.setWordWrap(True)
        self.cache_status.setTextFormat(Qt.PlainText)
        sources_layout.addWidget(self.cache_status)
        for checkbox in self.source_checkboxes.values():
            checkbox.toggled.connect(self._sync_bulk_refresh_state)
        hint = QLabel('Overdue means saved data is due for refresh. Each check allows one '
                      'optional refresh. Sources with multiple entries can update one page at a time.')
        hint.setWordWrap(True)
        sources_layout.addWidget(hint)
        self._source_details.append(hint)
        self.advanced_sources.toggled.connect(self._set_source_details_visible)
        self._set_source_details_visible(self.advanced_sources.isChecked())
        layout.addWidget(sources_group)

        rank_and_output = QGroupBox('Qualification and award output', self)
        rank_and_output_layout = QVBoxLayout(rank_and_output)
        self.max_rank_label = QLabel(
            'Highest explicit ordinal rank to include:',
            rank_and_output,
        )
        self.max_rank_spin = QSpinBox(rank_and_output)
        self.max_rank_spin.setMinimum(MIN_MAX_QUALIFYING_RANK)
        self.max_rank_spin.setMaximum(MAX_MAX_QUALIFYING_RANK)
        self.max_rank_spin.setValue(
            normalize_max_qualifying_rank(prefs['max_qualifying_rank'])
        )
        self.max_rank_label.setBuddy(self.max_rank_spin)
        rank_and_output_layout.addWidget(self.max_rank_label)
        rank_and_output_layout.addWidget(self.max_rank_spin)
        rank_hint = QLabel(
            'Applies only when an award source provides an explicit '
            'numerical rank. Unranked winners, finalists, and nominees '
            'keep their normal award-specific treatment.',
            rank_and_output,
        )
        rank_hint.setWordWrap(True)
        rank_and_output_layout.addWidget(rank_hint)

        intro = QLabel(
            'This setting controls the format of each award result.',
            rank_and_output,
        )
        intro.setWordWrap(True)
        rank_and_output_layout.addWidget(intro)

        self.template_label = QLabel('Award output &template:', rank_and_output)
        self.template_edit = QLineEdit(rank_and_output)
        self.template_label.setBuddy(self.template_edit)
        self.template_edit.setText(
            _award_output_template_from_value(prefs['award_output_template'])
        )
        self.template_edit.setPlaceholderText(DEFAULT_AWARD_OUTPUT_TEMPLATE)
        rank_and_output_layout.addWidget(self.template_label)
        rank_and_output_layout.addWidget(self.template_edit)

        placeholders = QLabel(
            'Available placeholders:\n'
            '<placement>, <year>, <award>, <category>',
            rank_and_output,
        )
        placeholders.setTextFormat(Qt.PlainText)
        placeholders.setWordWrap(True)
        rank_and_output_layout.addWidget(placeholders)

        default_label = QLabel(
            f'Default:\n{DEFAULT_AWARD_OUTPUT_TEMPLATE}',
            rank_and_output,
        )
        default_label.setTextFormat(Qt.PlainText)
        default_label.setWordWrap(True)
        rank_and_output_layout.addWidget(default_label)

        restore_row = QWidget(rank_and_output)
        restore_layout = QHBoxLayout(restore_row)
        restore_layout.setContentsMargins(0, 0, 0, 0)
        restore = QPushButton('Restore rank & output defaults', restore_row)
        restore.clicked.connect(self.restore_qualification_and_output_defaults)
        restore_layout.addWidget(restore)
        restore_layout.addStretch(1)
        rank_and_output_layout.addWidget(restore_row)
        restore_hint = QLabel(
            'Restores the rank cutoff and award output format to their '
            'defaults. Source and write-back settings are not changed.',
            rank_and_output,
        )
        restore_hint.setWordWrap(True)
        rank_and_output_layout.addWidget(restore_hint)
        layout.addWidget(rank_and_output)

        writeback_group = QGroupBox('Write-back', self)
        writeback_layout = QVBoxLayout(writeback_group)
        self.enabled_checkbox = QCheckBox(
            'Write selected awards to a custom column',
            writeback_group,
        )
        self.enabled_checkbox.setChecked(
            _writeback_enabled_from_value(prefs['writeback_enabled'])
        )
        writeback_layout.addWidget(self.enabled_checkbox)

        self.field_label = QLabel(
            'Destination custom &column:',
            writeback_group,
        )
        self.field_combo = QComboBox(writeback_group)
        self.field_label.setBuddy(self.field_combo)
        writeback_layout.addWidget(self.field_label)
        writeback_layout.addWidget(self.field_combo)

        self.field_status = QLabel('', writeback_group)
        self.field_status.setWordWrap(True)
        self.field_status.setTextFormat(Qt.PlainText)
        writeback_layout.addWidget(self.field_status)

        self.append_radio = QRadioButton(
            'Append to existing values (recommended)',
            writeback_group,
        )
        self.replace_radio = QRadioButton(
            'Replace existing values',
            writeback_group,
        )
        if _writeback_mode_from_value(prefs['writeback_mode']) == (
            WRITEBACK_MODE_REPLACE
        ):
            self.replace_radio.setChecked(True)
        else:
            self.append_radio.setChecked(True)
        writeback_layout.addWidget(self.append_radio)
        writeback_layout.addWidget(self.replace_radio)
        layout.addWidget(writeback_group)

        debug = QGroupBox('Diagnostics')
        controls = QVBoxLayout(debug)
        self.debug_checkbox = QCheckBox('Enable debug logging until calibre closes')
        self.debug_checkbox.setChecked(support_log.enabled())
        controls.addWidget(self.debug_checkbox)
        help_text = QLabel(
            'For slow checks and source failures, calibre-awards.log records versions, UTC times, '
            'random check IDs, sources, timings, counts, refresh decisions and error categories. '
            'It excludes book details, URLs, library paths and web responses. Both options start off. '
            'No diagnostic files are sent automatically. The log keeps up to 1 MiB across sessions.'
        )
        help_text.setWordWrap(True)
        controls.addWidget(help_text)
        self.book_capture = QCheckBox('Include full metadata for the next Check Awards only')
        self.book_capture.setChecked(book_case.armed())
        self.book_capture.toggled.connect(
            lambda checked: self.debug_checkbox.setChecked(True) if checked else None)
        self.debug_checkbox.toggled.connect(
            lambda checked: self.book_capture.setChecked(False) if not checked else None)
        controls.addWidget(self.book_capture)
        privacy = QLabel(
            'For matching or write-back problems, this also enables session logging. Save settings '
            'and check the affected book next. The unencrypted ZIP includes saved and unsaved metadata '
            '(even if you cancel), comments, identifiers, custom columns, lookup settings, matches, '
            'source links, selections and that check’s log. No ebook or cover files. '
            'The ZIP stays until deleted or replaced. Clear log leaves it in place.'
        )
        privacy.setWordWrap(True)
        controls.addWidget(privacy)
        self.case_status = QLabel(book_case.status())
        controls.addWidget(self.case_status)
        self.log_warning = QLabel('Logging stopped because the log could not be written.')
        self.log_warning.setVisible(support_log.failed())
        controls.addWidget(self.log_warning)
        actions = QHBoxLayout()
        for caption, callback in [('Open log folder', self._open_logs), ('Clear log', self._clear_log),
                                  ('Delete book ZIP', self._delete_case),
                                  ('Clear all diagnostic files', self._clear_all_diagnostics)]:
            button = QPushButton(caption)
            button.clicked.connect(callback)
            actions.addWidget(button)
        actions.addStretch()
        controls.addLayout(actions)
        sharing = QHBoxLayout()
        for caption, callback in [('Copy book ZIP', self._copy_case),
                                  ('Save ZIP as…', self._export_case)]:
            button = QPushButton(caption)
            button.clicked.connect(callback)
            sharing.addWidget(button)
        sharing.addStretch()
        controls.addLayout(sharing)
        self.share_hint = QLabel(
            'Review the ZIP before sharing privately. Copy book ZIP puts a local file reference '
            'on the clipboard. Paste before another capture or drag the ZIP from Open log folder.'
        )
        self.share_hint.setWordWrap(True)
        controls.addWidget(self.share_hint)
        layout.addWidget(debug)

        self._populate_field_combo()
        self.field_combo.currentIndexChanged.connect(self._update_field_status)
        self.enabled_checkbox.toggled.connect(self._update_writeback_enabled_state)
        self._update_writeback_enabled_state()

    @staticmethod
    def _log_path():
        from calibre.utils.config import config_dir
        return support_log.path_for(config_dir)

    def _open_logs(self):
        from qt.core import QDesktopServices, QUrl
        try:
            folder = self._log_path().parent
            folder.mkdir(parents=True, exist_ok=True)
            if QDesktopServices.openUrl(QUrl.fromLocalFile(str(folder))):
                return
        except OSError:
            pass
        error_dialog(self, 'Calibre Awards', 'Could not open the log folder.', show=True)

    def _ready_case(self):
        path = book_case.shareable(self._log_path().parent)
        if path is None:
            self.share_hint.setText('No completed capture available. Save the one-book option, '
                                    'run Check Awards, close the results and reopen Diagnostics.')
        return path

    def _copy_case(self):
        from qt.core import QApplication, QMimeData, QUrl
        path = self._ready_case()
        if path is None:
            return
        mime = QMimeData()
        mime.setUrls([QUrl.fromLocalFile(str(path))])
        QApplication.clipboard().setMimeData(mime)
        self.share_hint.setText('Paste the ZIP into a private chat now. If paste fails, use Open log '
                                'folder and drag calibre-awards-book.zip into the chat.')

    def _export_case(self):
        from qt.core import QFileDialog
        from pathlib import Path
        import shutil
        path = self._ready_case()
        if path is None:
            return
        name, _ = QFileDialog.getSaveFileName(self, 'Save private book ZIP', book_case.FILENAME,
                                              'ZIP files (*.zip)')
        if not name:
            return
        try:
            target = Path(name)
            if target.suffix.lower() != '.zip':
                # Do not silently change the path covered by Qt's overwrite prompt.
                self.share_hint.setText('Choose a filename ending in .zip.')
                return
            if target.is_symlink() or path != self._ready_case():
                raise OSError('Unavailable file')
            shutil.copyfile(path, target)
            self.share_hint.setText('Private ZIP saved. Delete book ZIP only removes the original.')
        except OSError:
            error_dialog(self, 'Calibre Awards', 'Could not save the ZIP. Choose another location.', show=True)

    def _delete_case(self):
        if question_dialog(self, 'Calibre Awards', 'Delete the book support ZIP and cancel any pending capture?'):
            try:
                book_case.clear(self._log_path().parent)
                self.book_capture.setChecked(False)
                self.case_status.clear()
                self.share_hint.setText('Local book ZIP deleted. Any exported copies remain.')
            except OSError:
                error_dialog(self, 'Calibre Awards', 'Could not delete the book ZIP.', show=True)

    def _clear_all_diagnostics(self):
        if not question_dialog(
            self, 'Clear all diagnostic files',
            'Stop debug logging, cancel book capture and immediately delete '
            'calibre-awards.log and calibre-awards-book.zip? '
            'Award archives and exported copies will remain. '
            'Canceling preferences afterward cannot undo this.',
        ):
            return
        failures = support_log.clear_all(self._log_path())
        self.debug_checkbox.setChecked(False)
        self.book_capture.setChecked(False)
        self.case_status.clear()
        self.log_warning.hide()
        if failures:
            message = 'Diagnostics stopped. Could not delete ' + ' and '.join(failures) + '.'
            self.share_hint.setText(message)
            error_dialog(self, 'Calibre Awards', message, show=True)
        else:
            self.share_hint.setText('Diagnostics stopped and both local files cleared. '
                                    'Award archives and exported copies remain.')

    def _clear_log(self):
        if question_dialog(self, 'Calibre Awards', 'Delete the local Calibre Awards debug log now?'):
            try:
                support_log.clear(self._log_path())
            except OSError:
                error_dialog(self, 'Calibre Awards', 'Could not clear the log.', show=True)

    def _populate_field_combo(self):
        stored_field = _writeback_field_from_value(prefs['writeback_field'])
        eligible = _eligible_writeback_fields(_library_field_metadata())
        eligible_keys = {lookup_name for lookup_name, _name in eligible}
        self._has_eligible_fields = bool(eligible)

        self.field_combo.clear()
        self.field_combo.addItem('Select a custom column', '')

        for lookup_name, display_name in eligible:
            self.field_combo.addItem(
                f'{display_name} ({lookup_name})',
                lookup_name,
            )

        if stored_field and stored_field not in eligible_keys:
            self.field_combo.insertItem(
                1,
                f'{stored_field} (unavailable in this library)',
                stored_field,
            )
            self.field_combo.setItemData(1, True, _UNAVAILABLE_ITEM_ROLE)
            self.field_combo.setCurrentIndex(1)
        elif stored_field:
            index = self.field_combo.findData(stored_field)
            self.field_combo.setCurrentIndex(index if index >= 0 else 0)
        else:
            self.field_combo.setCurrentIndex(0)
        self._update_field_status()

    def _update_field_status(self):
        if self.field_combo.currentData(_UNAVAILABLE_ITEM_ROLE):
            self.field_status.setText(
                'The previously configured destination column is not available '
                'in this library, or is not an eligible multiple-value text '
                'column. Write-back will not be saved as enabled until you '
                'select a valid column. The stored lookup name was not '
                'replaced with a different field.'
            )
            return
        if not getattr(self, '_has_eligible_fields', False):
            self.field_status.setText(
                'This library has no eligible custom columns. '
                'Write-back requires a text column that allows multiple '
                'values, and is not a names column.'
            )
            return
        self.field_status.setText('')

    def _selected_lookup_name(self) -> str:
        data = self.field_combo.currentData()
        return _writeback_field_from_value(data)

    def _selected_field_is_eligible(self) -> bool:
        lookup_name = self._selected_lookup_name()
        if not lookup_name:
            return False
        if self.field_combo.currentData(_UNAVAILABLE_ITEM_ROLE):
            return False
        eligible_keys = {
            key for key, _name in _eligible_writeback_fields(_library_field_metadata())
        }
        return lookup_name in eligible_keys

    def _update_writeback_enabled_state(self):
        enabled = self.enabled_checkbox.isChecked()
        self.field_label.setEnabled(enabled)
        self.field_combo.setEnabled(enabled)
        self.append_radio.setEnabled(enabled)
        self.replace_radio.setEnabled(enabled)

    def _selected_mode(self) -> str:
        if self.replace_radio.isChecked():
            return WRITEBACK_MODE_REPLACE
        return WRITEBACK_MODE_APPEND

    def select_all_sources(self):
        for checkbox in self.source_checkboxes.values():
            checkbox.setChecked(True)

    def select_no_sources(self):
        for checkbox in self.source_checkboxes.values():
            checkbox.setChecked(False)

    def restore_qualification_and_output_defaults(self):
        self.max_rank_spin.setValue(DEFAULT_MAX_QUALIFYING_RANK)
        self.template_edit.setText(DEFAULT_AWARD_OUTPUT_TEMPLATE)

    def _on_refresh_cached_source(self, source_key: str, display_name: str):
        # Cancel can discard checkbox changes, but a queued refresh takes effect immediately.
        confirmed = question_dialog(
            self,
            source_cache_refresh_confirm_title(display_name),
            source_cache_refresh_confirm_body(source_key, display_name),
            skip_dialog_name=None,
        )
        try:
            persistent_ok = run_source_cache_refresh_if_confirmed(
                source_key,
                display_name,
                confirmed=bool(confirmed),
            )
        except Exception:
            self.source_refresh_buttons[source_key].setText('Retry Refresh')
            error_dialog(
                self,
                'Calibre Awards',
                f'{display_name}: refresh request failed. Saved fallback data was retained.',
                show=True,
            )
            return
        if persistent_ok is None:
            return
        if persistent_ok:
            self._mark_refresh_queued(source_key)
            self.cache_status.setText(
                source_cache_refresh_status_text(source_key, display_name)
            )
            return
        self.source_refresh_buttons[source_key].setText('Retry Refresh')
        error_dialog(
            self,
            'Calibre Awards',
            source_cache_refresh_failure_text(display_name),
            show=True,
        )

    def _set_source_details_visible(self, visible):
        # Only change the layout. The same status worker feeds both views.
        for detail in self._source_details:
            detail.setVisible(visible)

    def _receive_archive_lines(self):
        while True:
            try:
                key, line = self._archive_results.get_nowait()
            except Empty:
                return
            if key is None:
                self._archive_timer.stop()
                return
            self._archive_lines[key] = line
            self._show_archive_line(key)

    def _show_archive_line(self, key):
        line = self._archive_lines.get(key, 'Reading archive…')
        if key in self._refresh_queued_keys and 'Refresh queued' not in line:
            line = 'Refresh queued · ' + line
        if not self.source_checkboxes[key].isChecked():
            line = 'Disabled · ' + line
        from html import escape
        from calibre_plugins.calibre_awards.awards.archive_status import indicator
        color, explanation = indicator(line)
        dot = self._status_dots[key]
        dot.setText(f'<span style="color:{color}">●</span>')
        tooltip = f'<p>{escape(explanation)}</p><p>{escape(line)}</p>'
        dot.setToolTip(tooltip)
        checkbox = self.source_checkboxes[key]
        checkbox.setToolTip(tooltip)
        checkbox.setAccessibleDescription(explanation + ' ' + line)
        self._archive_labels[key].setText(line)

    def _mark_refresh_queued(self, source_key):
        button = self.source_refresh_buttons[source_key]
        button.setText('Refresh queued')
        button.setToolTip(
            source_refresh_description(source_key)
        )
        queued = getattr(self, '_refresh_queued_keys', set())
        queued.add(source_key)
        self._refresh_queued_keys = queued
        self._show_archive_line(source_key)
        self._sync_bulk_refresh_state()

    def _sync_bulk_refresh_state(self, *_args):
        """Reconcile session-only queue/retry state with the current selection."""
        selected = {
            key for key, checkbox in self.source_checkboxes.items()
            if key in self.source_refresh_buttons and checkbox.isChecked()
        }
        queued = getattr(self, '_refresh_queued_keys', set())
        failed = set(getattr(self, '_bulk_refresh_retry_keys', None) or ())
        failed = (failed & selected) - queued
        self._bulk_refresh_retry_keys = failed or None
        remaining = selected - queued
        if remaining:
            label = 'Retry Refresh all' if remaining <= failed else 'Refresh all'
        else:
            label = 'Refresh all queued' if selected else 'Refresh all'
        self.refresh_all_button.setText(label)

    def _on_refresh_all_sources(self):
        self._sync_bulk_refresh_state()
        queued = getattr(self, '_refresh_queued_keys', set())
        rows = [
            (key, self.source_checkboxes[key].text())
            for key in self.source_checkboxes
            if key in self.source_refresh_buttons and self.source_checkboxes[key].isChecked()
            and key not in queued
        ]
        if not rows:
            if any(checkbox.isChecked() for key, checkbox in self.source_checkboxes.items()
                   if key in self.source_refresh_buttons):
                self.cache_status.setText('Refresh already queued for all selected sources.')
            else:
                self.cache_status.setText('Select at least one award source to refresh.')
            return
        if not question_dialog(
            self,
            'Refresh all enabled award sources?',
            f'This will queue refresh requests for {len(rows)} selected sources. '
            + bulk_refresh_description(key for key, _name in rows) + '\n\n' +
            'Awards stored in your books will not change. This action happens '
            'immediately and is not undone by Canceling Preferences.',
            skip_dialog_name=None,
        ):
            return
        failed = []
        failed_keys = set()
        succeeded = []
        for key, name in rows:
            try:
                ok = run_source_cache_refresh_if_confirmed(
                    key, name, confirmed=True,
                )
            except Exception:
                ok = False
            if ok:
                self._mark_refresh_queued(key)
                succeeded.append(key)
            else:
                self.source_refresh_buttons[key].setText('Retry Refresh')
                failed.append(name)
                failed_keys.add(key)
        self._bulk_refresh_retry_keys = failed_keys or None
        self._sync_bulk_refresh_state()
        if failed:
            self.cache_status.setText(
                f'Refresh queued for {len(rows) - len(failed)} sources. '
                + bulk_refresh_description(succeeded) + '\nCould not queue: '
                + ', '.join(failed) + '. Try again.'
            )
        else:
            self.cache_status.setText(
                f'Refresh requests queued for {len(rows)} selected sources. '
                + bulk_refresh_description(succeeded)
            )

    def validate(self):
        if (
            self.enabled_checkbox.isChecked()
            and not self._selected_field_is_eligible()
        ):
            error_dialog(
                self,
                'Calibre Awards',
                'Write-back is enabled, but no eligible custom column is '
                'selected. Choose a multiple-value text column, or turn '
                'write-back off.',
                show=True,
            )
            return False
        return True

    def save_settings(self):
        template = _award_output_template_from_value(self.template_edit.text())
        self.template_edit.setText(template)
        prefs['show_advanced_source_info'] = self.advanced_sources.isChecked()
        prefs['lookup_title_field'] = self.title_combo.currentData() or ''
        prefs['award_output_template'] = template

        lookup_name = self._selected_lookup_name()
        eligible = self._selected_field_is_eligible()
        enabled = self.enabled_checkbox.isChecked() and eligible
        self.enabled_checkbox.setChecked(enabled)

        prefs['writeback_enabled'] = enabled
        prefs['writeback_field'] = lookup_name
        prefs['writeback_mode'] = self._selected_mode()
        prefs['max_qualifying_rank'] = int(self.max_rank_spin.value())
        # Drop saved keys for sources that have since been removed.
        prefs['disabled_source_keys'] = [
            info.key
            for info in SOURCE_INFOS
            if not self.source_checkboxes[info.key].isChecked()
        ]

        if self.debug_checkbox.isChecked() and not support_log.enabled():
            from calibre.constants import __version__
            from calibre_plugins.calibre_awards import CalibreAwardsPlugin
            try:
                support_log.configure(self._log_path(), '.'.join(map(str, CalibreAwardsPlugin.version)),
                                      __version__)
            except OSError:
                self.debug_checkbox.setChecked(False)
                error_dialog(self, 'Calibre Awards', 'Could not start debug logging.', show=True)
        elif not self.debug_checkbox.isChecked():
            support_log.configure()
        book_case.arm(self._log_path().parent if support_log.enabled()
                      and self.book_capture.isChecked() else None)
