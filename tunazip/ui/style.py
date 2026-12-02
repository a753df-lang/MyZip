"""디자인 색상·글꼴. 색을 바꾸고 싶으면 ACCENT만 바꾸면 됩니다."""

ACCENT = "#2563EB"
ACCENT_SOFT = "#EEF3FF"
TEXT = "#1F2937"
MUTED = "#5B6472"
BORDER = "#D5DAE1"
LINE = "#E3E6EB"
BG_SOFT = "#F6F7F9"
OK = "#15803D"
WARN = "#B45309"

QSS = f"""
* {{ font-family: 'Malgun Gothic', 'Noto Sans KR', sans-serif; font-size: 10pt; color: {TEXT}; }}
QMainWindow, QDialog, QMessageBox, QInputDialog {{ background: #FFFFFF; }}
QPushButton {{ height: 34px; padding: 0 16px; border: 1px solid {BORDER}; border-radius: 9px; background: #FFFFFF; }}
QPushButton:hover {{ background: {BG_SOFT}; }}
QPushButton:disabled {{ color: #9CA3AF; }}
QPushButton[primary="true"] {{ background: {ACCENT}; border: 0; color: #FFFFFF; font-weight: bold; padding: 0 26px; }}
QPushButton[primary="true"]:hover {{ background: #1D4ED8; }}
QPushButton[primary="true"]:disabled {{ background: #93B4F5; color: #FFFFFF; }}
QPushButton[choice="true"] {{ height: 40px; }}
QPushButton[choice="true"]:checked {{ border: 2px solid {ACCENT}; background: {ACCENT_SOFT}; font-weight: bold; }}
QPushButton[target="true"] {{ height: 56px; text-align: center; }}
QPushButton[target="true"]:checked {{ border: 2px solid {ACCENT}; background: {ACCENT_SOFT}; }}
QPushButton[link="true"] {{ border: 0; background: transparent; padding: 0; color: #374151; text-align: left; }}
QLineEdit, QSpinBox, QComboBox {{ height: 34px; padding: 0 10px; border: 1px solid {BORDER}; border-radius: 9px; background: #FFFFFF; }}
QTreeWidget, QTableWidget, QAbstractScrollArea {{ background: #FFFFFF; color: {TEXT}; }}
QTreeWidget {{ border: 0; }}
QTreeWidget::item {{ height: 34px; padding-left: 8px; padding-right: 8px; border-bottom: 1px solid #F1F3F6; }}
QTreeWidget::item:selected {{ background: {ACCENT_SOFT}; color: {TEXT}; }}
QHeaderView::section {{ background: #FFFFFF; border: 0; border-bottom: 1px solid {LINE}; color: {MUTED}; padding: 6px 8px; font-size: 9pt; }}
QProgressBar {{ height: 8px; border: 0; border-radius: 4px; background: {LINE}; text-align: center; color: transparent; }}
QProgressBar::chunk {{ border-radius: 4px; background: {ACCENT}; }}
QLabel[muted="true"] {{ color: {MUTED}; font-size: 9pt; }}
QLabel[title="true"] {{ font-size: 13pt; font-weight: bold; }}
QFrame[card="true"] {{ border: 1px solid {LINE}; border-radius: 12px; background: #FFFFFF; }}
QFrame[soft="true"] {{ border: 0; border-radius: 12px; background: {BG_SOFT}; }}
QFrame[notice="true"] {{ border: 0; border-radius: 10px; background: {ACCENT_SOFT}; }}
QFrame[footer="true"] {{ border-top: 1px solid {LINE}; background: #FFFFFF; }}
QCheckBox {{ spacing: 8px; }}
"""


def apply(app) -> None:
    """윈도우가 다크 모드여도 디자인대로 밝은 화면으로 고정합니다."""
    from PyQt6.QtCore import Qt
    from PyQt6.QtGui import QColor, QPalette

    try:
        app.styleHints().setColorScheme(Qt.ColorScheme.Light)   # Qt 6.8+
    except AttributeError:
        pass
    app.setStyle("Fusion")
    pal = QPalette()
    white, text = QColor("#FFFFFF"), QColor(TEXT)
    for group in (QPalette.ColorGroup.Active, QPalette.ColorGroup.Inactive):
        pal.setColor(group, QPalette.ColorRole.Window, white)
        pal.setColor(group, QPalette.ColorRole.Base, white)
        pal.setColor(group, QPalette.ColorRole.AlternateBase, QColor(BG_SOFT))
        pal.setColor(group, QPalette.ColorRole.Button, white)
        pal.setColor(group, QPalette.ColorRole.WindowText, text)
        pal.setColor(group, QPalette.ColorRole.Text, text)
        pal.setColor(group, QPalette.ColorRole.ButtonText, text)
        pal.setColor(group, QPalette.ColorRole.PlaceholderText, QColor("#9CA3AF"))
        pal.setColor(group, QPalette.ColorRole.Highlight, QColor(ACCENT_SOFT))
        pal.setColor(group, QPalette.ColorRole.HighlightedText, text)
        pal.setColor(group, QPalette.ColorRole.ToolTipBase, white)
        pal.setColor(group, QPalette.ColorRole.ToolTipText, text)
    pal.setColor(QPalette.ColorGroup.Disabled, QPalette.ColorRole.Text, QColor("#9CA3AF"))
    pal.setColor(QPalette.ColorGroup.Disabled, QPalette.ColorRole.ButtonText, QColor("#9CA3AF"))
    pal.setColor(QPalette.ColorGroup.Disabled, QPalette.ColorRole.WindowText, QColor("#9CA3AF"))
    app.setPalette(pal)
    app.setStyleSheet(QSS)
