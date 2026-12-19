from PySide6.QtGui import QColor, QPalette
from PySide6.QtWidgets import QApplication

def apply_theme(mode):
    dark = mode == 'Dark'
    bg, surface, text, border, muted, accent, selection, selected_text = (
        ('#202124', '#303238', '#f2f3f5', '#60636b', '#b9bec8', '#8abaff', '#37577e', '#ffffff')
        if dark else
        ('#f5f6f8', '#ffffff', '#20232b', '#b8bec8', '#505866', '#175b9e', '#dceafb', '#164f87')
    )
    app = QApplication.instance()
    app.setStyle('Fusion')
    palette = QPalette()
    for role, color in {
        QPalette.ColorRole.Window: bg, QPalette.ColorRole.WindowText: text,
        QPalette.ColorRole.Base: surface, QPalette.ColorRole.AlternateBase: bg,
        QPalette.ColorRole.Text: text, QPalette.ColorRole.Button: surface,
        QPalette.ColorRole.ButtonText: text, QPalette.ColorRole.ToolTipBase: surface,
        QPalette.ColorRole.ToolTipText: text, QPalette.ColorRole.Highlight: selection,
        QPalette.ColorRole.HighlightedText: selected_text, QPalette.ColorRole.PlaceholderText: muted,
        QPalette.ColorRole.Link: accent
    }.items():
        palette.setColor(role, QColor(color))
    app.setPalette(palette)
    app.setStyleSheet(f'''
    QWidget {{ font-family: "Segoe UI"; font-size: 10pt; color: {text}; }}
    QMainWindow, QDialog, QMessageBox {{ background: {bg}; }}
    QLabel#brand {{ font-size: 20pt; font-weight: 650; color: {accent}; padding: 12px; }}
    QLabel#heading {{ font-size: 22pt; font-weight: 600; color: {text}; padding: 5px; }}
    QPushButton {{ background: {surface}; color: {text}; border: 1px solid {border}; border-radius: 6px; padding: 8px 13px; }}
    QPushButton:hover {{ background: {selection}; color: {selected_text}; }}
    QPushButton#primary {{ background: #1769b0; color: #ffffff; border: 1px solid #1769b0; }}
    QListWidget, QTableWidget, QTextEdit, QLineEdit, QComboBox, QSpinBox, QDoubleSpinBox,
    QComboBox QAbstractItemView, QHeaderView::section {{
        background: {surface}; color: {text}; border: 1px solid {border}; padding: 5px;
        selection-background-color: {selection}; selection-color: {selected_text};
    }}
    QListWidget::item {{ padding: 9px; }}
    QListWidget::item:selected, QTableWidget::item:selected, QComboBox QAbstractItemView::item:selected {{
        background: {selection}; color: {selected_text};
    }}
    QToolTip {{ background: {surface}; color: {text}; border: 1px solid {border}; }}
    ''')
