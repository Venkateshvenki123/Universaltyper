import sys
from PySide6.QtCore import Qt, QTimer, Signal, QObject
from PySide6.QtGui import QKeySequence, QShortcut
from PySide6.QtWidgets import (QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QLabel, QPushButton, QLineEdit, QTextEdit, QListWidget, QStackedWidget, QSpinBox,
    QDoubleSpinBox, QComboBox, QTableWidget, QTableWidgetItem, QHeaderView, QDialog,
    QDialogButtonBox, QMessageBox, QFileDialog, QFormLayout, QCheckBox)
import json
from pathlib import Path
import engine
import panel_reader
import screen_ocr
from storage import Store
from themes import apply_theme

class Events(QObject):
    status = Signal(str, str)

class FieldDialog(QDialog):
    def __init__(self, field=None, parent=None):
        super().__init__(parent)
        self.setWindowTitle('Edit field')
        self.resize(480, 340)
        layout = QVBoxLayout(self)
        form = QFormLayout()
        self.name = QLineEdit((field or {}).get('name', ''))
        self.value = QTextEdit()
        self.value.setPlainText((field or {}).get('text', ''))
        self.next = QComboBox()
        self.next.addItems(list(engine.KEYS))
        self.next.setCurrentText((field or {}).get('next', 'Tab'))
        form.addRow('Field name', self.name)
        form.addRow('Text', self.value)
        form.addRow('Navigation after field', self.next)
        layout.addLayout(form)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def result_field(self):
        return {'name': self.name.text().strip() or 'Field', 'text': self.value.toPlainText(), 'next': self.next.currentText()}

class Window(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle('Universal AutoTyper')
        self.resize(1000, 700)
        self.store = Store()
        self.events = Events()
        self.events.status.connect(self.on_status)
        self.engine = engine.TypingEngine(self.events.status.emit)
        self.fields = []
        self.ident = None
        self.targets = []
        self.active = False
        root = QWidget()
        self.setCentralWidget(root)
        outer = QHBoxLayout(root)
        side = QVBoxLayout()
        brand = QLabel('Universal\nAutoTyper')
        brand.setObjectName('brand')
        side.addWidget(brand)
        self.nav = QListWidget()
        self.nav.addItems(['Dashboard', 'Sequence editor', 'Saved templates', 'Settings', 'History'])
        self.nav.setFixedWidth(190)
        side.addWidget(self.nav)
        outer.addLayout(side)
        self.pages = QStackedWidget()
        outer.addWidget(self.pages, 1)
        self.build_dashboard()
        self.build_editor()
        self.build_templates()
        self.build_settings()
        self.build_history()
        self.nav.currentRowChanged.connect(self.pages.setCurrentIndex)
        self.nav.setCurrentRow(0)
        self.refresh_templates()
        self.refresh_targets()
        apply_theme(self.store.setting('theme', 'Light'))
        self.shortcut = QShortcut(QKeySequence('Ctrl+Return'), self)
        self.shortcut.activated.connect(self.start)
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.poll_stop)
        self.timer.start(50)

    def page(self, title):
        w = QWidget()
        l = QVBoxLayout(w)
        h = QLabel(title)
        h.setObjectName('heading')
        l.addWidget(h)
        self.pages.addWidget(w)
        return l

    def button(self, label, fn, layout, primary=False):
        b = QPushButton(label)
        if primary:
            b.setObjectName('primary')
        b.clicked.connect(fn)
        layout.addWidget(b)
        return b

    def build_dashboard(self):
        l = self.page('Dashboard')
        l.addWidget(QLabel('Select the destination window, then start and focus its input field during the countdown.'))
        self.target = QComboBox()
        l.addWidget(self.target)
        self.button('Refresh windows', self.refresh_targets, l)
        self.button('Pick window on screen', self.pick_window, l)
        self.status = QLabel('Ready')
        self.status.setWordWrap(True)
        l.addWidget(self.status)
        self.button('Start automation', self.start, l, True)
        row = QHBoxLayout()
        self.button('Pause', self.engine.pause, row)
        self.button('Resume', self.engine.resume, row)
        self.button('Stop', self.engine.stop, row)
        l.addLayout(row)
        l.addWidget(QLabel('Current sequence'))
        self.summary = QLabel('No fields configured')
        self.summary.setWordWrap(True)
        l.addWidget(self.summary)
        self.button('Edit sequence', lambda: self.nav.setCurrentRow(1), l)
        self.button('Read left panel', self.read_panel, l)
        self.button('Read screen region (OCR)', self.read_screen, l)
        self.button('Enter panel text manually', lambda: self.review_panel(''), l)
        l.addStretch()

    def read_screen(self):
        if self.active:
            return
        if QMessageBox.information(self, 'Read visible panel',
                'Select only the information panel. Keep passwords, tokens and unrelated information outside the selection. '
                'Text recognition runs locally on Windows.',
                QMessageBox.StandardButton.Ok | QMessageBox.StandardButton.Cancel) != QMessageBox.StandardButton.Ok:
            return
        self.showMinimized()
        QTimer.singleShot(700, self.select_region)

    def select_region(self):
        from PySide6.QtGui import QCursor
        screen = QApplication.screenAt(QCursor.pos()) or QApplication.primaryScreen()
        picker = screen_ocr.RegionPicker(screen)
        if picker.exec() != QDialog.DialogCode.Accepted:
            self.showNormal()
            return
        region = picker.region
        QTimer.singleShot(350, lambda: self.finish_region(screen, region))

    def finish_region(self, screen, region):
        try:
            png = screen_ocr.capture_region(screen, region)
            text = screen_ocr.recognize(png)
        except Exception as exc:
            self.showNormal()
            QMessageBox.warning(self, 'OCR failed', str(exc))
            return
        self.showNormal()
        if not text:
            QMessageBox.information(self, 'No text detected', 'Select a clearer, smaller region and try again.')
            return
        self.review_panel(text)

    def read_panel(self):
        if QMessageBox.information(self, 'Read left panel',
                'After closing this message, the window will minimize. Within 5 seconds, hover over the left panel text. '
                'Only the pointed Windows accessibility element will be read. Avoid passwords and tokens.',
                QMessageBox.StandardButton.Ok | QMessageBox.StandardButton.Cancel) != QMessageBox.StandardButton.Ok:
            return
        self.showMinimized()
        QTimer.singleShot(5000, self.finish_panel_read)

    def finish_panel_read(self):
        try:
            x, y = panel_reader.cursor_point()
            text = panel_reader.read_at_point(x, y)
        except Exception as exc:
            self.showNormal()
            QMessageBox.warning(self, 'Panel unavailable', str(exc))
            return
        self.showNormal()
        self.review_panel(text)

    def review_panel(self, text):
        d = QDialog(self)
        d.setWindowTitle('Review panel values')
        d.resize(650, 600)
        layout = QVBoxLayout(d)
        layout.addWidget(QLabel('Review the source text. Use one Label: Value per line.'))
        source = QTextEdit()
        source.setPlainText(text)
        source.setMaximumHeight(160)
        layout.addWidget(source)
        table = QTableWidget(0, 3)
        table.setHorizontalHeaderLabels(['Include', 'Field', 'Value'])
        table.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
        layout.addWidget(table)
        def parse():
            values = panel_reader.parse_panel(source.toPlainText())
            table.setRowCount(0)
            for label, value in values.items():
                row = table.rowCount()
                table.insertRow(row)
                check = QTableWidgetItem()
                check.setFlags(Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsUserCheckable)
                check.setCheckState(Qt.CheckState.Unchecked if label == 'App No' else Qt.CheckState.Checked)
                table.setItem(row, 0, check)
                table.setItem(row, 1, QTableWidgetItem(label))
                table.setItem(row, 2, QTableWidgetItem(value))
        self.button('Parse source text', parse, layout)
        layout.addWidget(QLabel('Select and edit values in destination order. Skipped fields may require navigation changes in the sequence editor.'))
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        buttons.accepted.connect(d.accept)
        buttons.rejected.connect(d.reject)
        layout.addWidget(buttons)
        parse()
        if d.exec():
            fields = []
            for row in range(table.rowCount()):
                if table.item(row, 0).checkState() == Qt.CheckState.Checked:
                    fields.append({'name': table.item(row, 1).text(), 'text': table.item(row, 2).text(), 'next': 'Tab'})
            if not fields:
                QMessageBox.information(self, 'No fields', 'No values were selected. Check the source labels.')
                return
            if self.fields and QMessageBox.question(self, 'Replace sequence', 'Replace the current editor sequence?') != QMessageBox.StandardButton.Yes:
                return
            self.ident = None
            self.profile.clear()
            self.template_name.clear()
            self.fields = fields
            self.refresh_fields()
            self.nav.setCurrentRow(1)

    def build_editor(self):
        l = self.page('Sequence editor')
        self.profile = QLineEdit()
        self.profile.setPlaceholderText('Profile name')
        l.addWidget(self.profile)
        self.template_name = QLineEdit()
        self.template_name.setPlaceholderText('Template name')
        l.addWidget(self.template_name)
        self.table = QTableWidget(0, 3)
        self.table.setHorizontalHeaderLabels(['Field', 'Text preview', 'Next key'])
        self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        self.table.cellDoubleClicked.connect(lambda *_: self.edit_field())
        l.addWidget(self.table)
        row = QHBoxLayout()
        for label, fn in [('Add', self.add_field), ('Edit', self.edit_field), ('Remove', self.remove_field),
                          ('Up', lambda: self.move_field(-1)), ('Down', lambda: self.move_field(1))]:
            self.button(label, fn, row)
        l.addLayout(row)
        self.button('Save template', self.save_template, l, True)

    def build_templates(self):
        l = self.page('Saved templates')
        self.list = QListWidget()
        l.addWidget(self.list)
        row = QHBoxLayout()
        for label, fn in [('New', self.new_template), ('Open', self.open_template), ('Delete', self.delete_template)]:
            self.button(label, fn, row)
        l.addLayout(row)
        row = QHBoxLayout()
        self.button('Import JSON', self.import_templates, row)
        self.button('Export selected', self.export_template, row)
        l.addLayout(row)
        l.addWidget(QLabel('Exported JSON contains readable personal information. Store it securely.'))

    def build_settings(self):
        l = self.page('Settings')
        form = QFormLayout()
        self.theme = QComboBox()
        self.theme.addItems(['Light', 'Dark'])
        self.theme.setCurrentText(self.store.setting('theme', 'Light'))
        self.theme.currentTextChanged.connect(self.change_theme)
        form.addRow('Appearance', self.theme)
        self.speed = QSpinBox()
        self.speed.setRange(1, 200)
        self.speed.setValue(self.store.setting('speed', 25))
        self.delay = QDoubleSpinBox()
        self.delay.setRange(0, 30)
        self.delay.setSingleStep(.1)
        self.delay.setValue(self.store.setting('delay', 0.5))
        self.countdown = QSpinBox()
        self.countdown.setRange(3, 60)
        self.countdown.setValue(self.store.setting('countdown', 5))
        self.stop_key = QLineEdit(self.store.setting('stop_key', 'Ctrl+Alt+F12'))
        self.pause_key = QLineEdit(self.store.setting('pause_key', 'Ctrl+Alt+F11'))
        form.addRow('Characters per second', self.speed)
        form.addRow('Delay between fields (seconds)', self.delay)
        form.addRow('Countdown (seconds)', self.countdown)
        form.addRow('Global stop shortcut', self.stop_key)
        form.addRow('Global pause / resume shortcut', self.pause_key)
        l.addLayout(form)
        self.button('Save settings', self.save_settings, l, True)
        l.addWidget(QLabel('Start shortcut within this app: Ctrl+Enter. Navigation keys and line breaks can submit forms. Configure them deliberately.'))
        l.addStretch()

    def change_theme(self, mode):
        apply_theme(mode)
        self.store.set_setting('theme', mode)

    def build_history(self):
        l = self.page('Automation history')
        self.history = QListWidget()
        l.addWidget(self.history)
        self.nav.currentRowChanged.connect(lambda n: self.refresh_history() if n == 4 else None)

    def refresh_history(self):
        self.history.clear()
        for timestamp, status in self.store.history():
            self.history.addItem(f'{timestamp}   {status}')

    def refresh_targets(self):
        self.targets = engine.windows()
        self.target.clear()
        for _, title, pid in self.targets:
            self.target.addItem(f'{title}  (PID {pid})')

    def pick_window(self):
        if self.active:
            return
        if QMessageBox.information(self, 'Pick target window',
                'AutoTyper will minimize. Within 5 seconds, move the pointer over the MPF window and leave it there.',
                QMessageBox.StandardButton.Ok | QMessageBox.StandardButton.Cancel) != QMessageBox.StandardButton.Ok:
            return
        self.showMinimized()
        QTimer.singleShot(5000, self.finish_pick_window)

    def finish_pick_window(self):
        try:
            target = engine.window_at_pointer()
        except RuntimeError as exc:
            self.showNormal()
            QMessageBox.warning(self, 'Window selection failed', str(exc))
            return
        self.showNormal()
        self.targets = [t for t in self.targets if t[0] != target[0]]
        self.targets.insert(0, target)
        self.target.clear()
        for _, title, pid in self.targets:
            self.target.addItem(f'{title}  (PID {pid})')
        self.target.setCurrentIndex(0)
        self.status.setText('Window selected. Confirm the destination before starting.')

    def refresh_fields(self):
        self.table.setRowCount(len(self.fields))
        for i, field in enumerate(self.fields):
            for j, value in enumerate((field['name'], field['text'].replace('\n', ' ↵ ')[:100], field['next'])):
                self.table.setItem(i, j, QTableWidgetItem(value))
        self.summary.setText(' → '.join(f['name'] for f in self.fields) or 'No fields configured')

    def add_field(self):
        d = FieldDialog(parent=self)
        if d.exec():
            self.fields.append(d.result_field())
            self.refresh_fields()

    def edit_field(self):
        i = self.table.currentRow()
        if i < 0:
            return
        d = FieldDialog(self.fields[i], self)
        if d.exec():
            self.fields[i] = d.result_field()
            self.refresh_fields()

    def remove_field(self):
        i = self.table.currentRow()
        if i >= 0:
            self.fields.pop(i)
            self.refresh_fields()

    def move_field(self, delta):
        i = self.table.currentRow()
        j = i + delta
        if i >= 0 and 0 <= j < len(self.fields):
            self.fields[i], self.fields[j] = self.fields[j], self.fields[i]
            self.refresh_fields()
            self.table.selectRow(j)

    def refresh_templates(self):
        self.list.clear()
        self.items = self.store.list_templates()
        for _, item in self.items:
            self.list.addItem(f"{item['profile']} / {item['name']}")

    def save_template(self):
        if not self.fields or not self.profile.text().strip() or not self.template_name.text().strip():
            QMessageBox.warning(self, 'Missing information', 'Enter a profile, template name and at least one field.')
            return
        self.ident = self.store.save({'profile': self.profile.text().strip(), 'name': self.template_name.text().strip(), 'fields': self.fields}, self.ident)
        self.refresh_templates()
        self.status.setText('Template saved.')
        QMessageBox.information(self, 'Saved', 'Template saved securely on this Windows account.')

    def new_template(self):
        self.ident = None
        self.fields = []
        self.profile.clear()
        self.template_name.clear()
        self.refresh_fields()
        self.nav.setCurrentRow(1)

    def open_template(self):
        i = self.list.currentRow()
        if i < 0:
            return
        self.ident, item = self.items[i]
        self.profile.setText(item['profile'])
        self.template_name.setText(item['name'])
        self.fields = item['fields']
        self.refresh_fields()
        self.nav.setCurrentRow(1)

    def delete_template(self):
        i = self.list.currentRow()
        if i >= 0 and QMessageBox.question(self, 'Delete template', 'Delete the selected template?') == QMessageBox.StandardButton.Yes:
            ident = self.items[i][0]
            self.store.delete(ident)
            if self.ident == ident:
                self.ident = None
            self.refresh_templates()

    def export_template(self):
        i = self.list.currentRow()
        if i < 0:
            return
        path, _ = QFileDialog.getSaveFileName(self, 'Export readable JSON', '', 'JSON (*.json)')
        if path:
            try:
                Path(path).write_text(json.dumps(self.items[i][1], ensure_ascii=False, indent=2), encoding='utf-8')
            except OSError as exc:
                QMessageBox.warning(self, 'Export failed', str(exc))

    def import_templates(self):
        path, _ = QFileDialog.getOpenFileName(self, 'Import template', '', 'JSON (*.json)')
        if not path:
            return
        try:
            item = json.loads(Path(path).read_text(encoding='utf-8'))
            if not isinstance(item, dict) or not all(isinstance(item.get(k), str) and item[k] for k in ('profile', 'name')):
                raise ValueError('Invalid profile or name.')
            if not isinstance(item.get('fields'), list) or not item['fields']:
                raise ValueError('At least one field is required.')
            for f in item['fields']:
                if not isinstance(f, dict) or not isinstance(f.get('text'), str) or not isinstance(f.get('name'), str) or f.get('next') not in engine.KEYS:
                    raise ValueError('Invalid field.')
            self.store.save(item)
            self.refresh_templates()
        except (ValueError, OSError, TypeError) as exc:
            QMessageBox.warning(self, 'Import failed', str(exc))

    def save_settings(self):
        try:
            engine.shortcut_codes(self.stop_key.text())
            engine.shortcut_codes(self.pause_key.text())
            if set(engine.shortcut_codes(self.stop_key.text())) == set(engine.shortcut_codes(self.pause_key.text())):
                raise ValueError('Pause and stop shortcuts must differ.')
        except ValueError as exc:
            QMessageBox.warning(self, 'Invalid shortcut', str(exc))
            return
        for key, value in [('speed', self.speed.value()), ('delay', self.delay.value()),
                           ('countdown', self.countdown.value()), ('stop_key', self.stop_key.text()),
                           ('pause_key', self.pause_key.text())]:
            self.store.set_setting(key, value)
        QMessageBox.information(self, 'Settings', 'Settings saved.')

    def start(self):
        if self.active:
            return
        if not self.fields or self.target.currentIndex() < 0:
            QMessageBox.warning(self, 'Cannot start', 'Configure fields and select a target window first.')
            return
        try:
            key = self.store.setting('stop_key', 'Ctrl+Alt+F12')
            engine.shortcut_codes(key)
            hwnd, title, pid = self.targets[self.target.currentIndex()]
            if (any(f['next'] == 'Enter' for f in self.fields[:-1]) or any('\n' in f['text'] for f in self.fields)):
                if QMessageBox.question(self, 'Confirm Enter key', 'This sequence sends Enter, which may submit a form. Continue?') != QMessageBox.StandardButton.Yes:
                    return
            if QMessageBox.question(self, 'Confirm destination', f'Send this sequence to {title}?\nFocus the intended field during the countdown.') != QMessageBox.StandardButton.Yes:
                return
            self.active = True
            self.showMinimized()
            self.engine.start([dict(f) for f in self.fields], hwnd, pid, self.store.setting('speed', 25),
                              self.store.setting('delay', .5), self.store.setting('countdown', 5), key,
                              self.store.setting('pause_key', 'Ctrl+Alt+F11'))
        except (RuntimeError, ValueError) as exc:
            self.active = False
            QMessageBox.warning(self, 'Cannot start', str(exc))

    def poll_stop(self):
        if self.active:
            try:
                if engine.pressed(engine.shortcut_codes(self.store.setting('stop_key', 'Ctrl+Alt+F12'))):
                    self.engine.stop()
            except ValueError:
                self.engine.stop()

    def on_status(self, status, message):
        self.status.setText(f'{status.title()} — {message}')
        if status in ('done', 'stopped', 'error'):
            self.active = False
            self.store.log(f'{status}: {message}')
            self.showNormal()
            self.nav.setCurrentRow(0)
            if status == 'error':
                QMessageBox.warning(self, 'Automation stopped', message)

    def closeEvent(self, event):
        self.engine.stop()
        event.accept()

if __name__ == '__main__':
    app = QApplication(sys.argv)
    app.setApplicationName('Universal AutoTyper')
    window = Window()
    window.show()
    sys.exit(app.exec())
