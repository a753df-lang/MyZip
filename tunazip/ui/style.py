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
QMainWindow, QDialog {{ background: #FFFFFF; }}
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
