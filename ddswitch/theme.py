"""Desktop appearance detection and DDSwitch widget colours."""

from dataclasses import dataclass

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QPalette
from PySide6.QtWidgets import QApplication


@dataclass(frozen=True)
class Theme:
    window: str
    control: str
    text: str
    secondary: str
    muted: str
    accent: str
    selected_text: str
    track: str
    error: str
    skipped: str
    target: str
    border: str
    hover: str
    drag: str
    drag_border: str
    glow: str

    def palette(self):
        palette = QPalette()
        role = QPalette.ColorRole
        for colour, roles in (
            (self.window, (role.Window, role.AlternateBase, role.ToolTipBase)),
            (self.control, (role.Base, role.Button, role.Light)),
            (self.border, (role.Dark,)),
            (self.track, (role.Shadow,)),
            (self.text, (role.WindowText, role.ButtonText, role.Text, role.ToolTipText)),
            (self.accent, (role.Highlight, role.Link, role.LinkVisited)),
            (self.selected_text, (role.HighlightedText,)),
            (self.muted, (role.PlaceholderText, role.Mid)),
            (self.track, (role.Midlight,)),
            (self.error, (role.BrightText,)),
        ):
            for item in roles:
                palette.setColor(item, QColor(colour))
        if hasattr(role, "Accent"):
            palette.setColor(role.Accent, QColor(self.accent))
        for item in (role.WindowText, role.ButtonText, role.Text):
            palette.setColor(QPalette.ColorGroup.Disabled, item, QColor(self.muted))
        return palette

    def menu_bar_items(self):
        # Breeze paints its own selection background instead of using Highlight.
        return f"""
            QMenuBar::item:selected, QMenuBar::item:pressed {{
                background: {self.hover}; color: {self.text};
                border-radius: 4px;
            }}
        """

    def windows_controls(self):
        # Windows visual styles can draw light surfaces even with a dark QPalette.
        return f"""
            QMenuBar, QMenu {{ background: {self.window}; color: {self.text}; }}
            QMenuBar::item {{ background: transparent; }}
            QMenu::item:selected {{
                background: {self.accent}; color: {self.selected_text};
            }}
            QComboBox, QLineEdit, QPushButton {{
                background: {self.control}; color: {self.text};
                border: 1px solid {self.border}; border-radius: 3px; padding: 1px 4px;
            }}
            QComboBox:focus, QLineEdit:focus, QPushButton:focus, QPushButton:default {{
                border-color: {self.accent};
            }}
            QComboBox:hover, QPushButton:hover {{
                background: {self.hover};
            }}
            QComboBox:disabled, QLineEdit:disabled, QPushButton:disabled {{ color: {self.muted}; }}
            QComboBox QAbstractItemView {{
                background: {self.control}; color: {self.text};
                selection-background-color: {self.accent}; selection-color: {self.selected_text};
            }}
        """


PISTACHIO_LATTE = Theme(
    window="#F3EBDD", control="#FCF7EC", text="#4A3B2F", secondary="#65513D",
    muted="#796952", accent="#58682F", selected_text="#FCF7EC",
    track="#D7D6BA", error="#A43D30", skipped="#785631",
    target="#E5E9CB", border="#7B894D", hover="#C9D6A3",
    drag="#EFDCB7", drag_border="#99551C", glow="#B0D9A066",
)

MIDNIGHT_GOLD = Theme(
    window="#0F1A2B", control="#1E3550", text="#F7F4EE", secondary="#E8D9B5",
    muted="#ACB9C6", accent="#C9A227", selected_text="#0F1A2B",
    track="#324960", error="#E38C80", skipped="#C5BBA6",
    target="#14263C", border="#927F51", hover="#1E3550",
    drag="#243D55", drag_border="#C9A227", glow="#AFC9A227",
)


def desktop_theme(hints):
    if (hasattr(hints, "accessibility") and
            hints.accessibility().contrastPreference() == Qt.ContrastPreference.HighContrast):
        return None
    scheme = hints.colorScheme()
    if scheme == Qt.ColorScheme.Unknown:
        # Only the window is themed. Qt's application palette still follows the desktop.
        dark = QApplication.palette().window().color().lightness() < 128
    else:
        dark = scheme == Qt.ColorScheme.Dark
    return MIDNIGHT_GOLD if dark else PISTACHIO_LATTE
