"""Launch the DDSwitch desktop application."""

from pathlib import Path
import sys

from PySide6.QtCore import QEvent, QSettings, QSignalBlocker, QStandardPaths, QThread, Qt, Signal
from PySide6.QtGui import QColor, QIcon, QKeySequence, QPainter, QPalette, QPen
from PySide6.QtWidgets import (
    QApplication, QCheckBox, QComboBox, QDialog, QDialogButtonBox, QGraphicsDropShadowEffect,
    QFileDialog, QGridLayout, QHBoxLayout, QLabel, QLineEdit, QMenuBar, QMessageBox, QProgressBar,
    QPushButton, QRadioButton, QSizePolicy, QToolButton, QToolTip, QVBoxLayout, QWidget,
)

from .conversion import CHANNEL_SOURCES, IDENTITY_MAPPING, convert
from .dds import ASTC_BLOCK_SIZES, Format, LEGACY_OUTPUT, SUPPORTED_FORMATS
from .theme import desktop_theme
from . import __version__
from .resources import ICON_PATH, LICENSE_PATH


PNG_INPUT = ("PNG", (".png",))
BNTX_INPUT = ("BNTX or BNTX.ZS", (".bntx", ".bntx.zs"))
INPUT_TYPES = {
    "png_to_dds": PNG_INPUT,
    "bntx_replace": PNG_INPUT,
    "dds_to_png": ("DDS", (".dds",)),
    "bntx_extract": BNTX_INPUT,
}


def file_filter(label, extensions):
    patterns = []
    for ext in extensions:
        patterns.extend(("*" + ext, "*" + ext.upper()))
        if sys.platform.startswith("linux"):
            # Some Linux pickers match glob patterns case-sensitively.
            patterns.append("*" + "".join(f"[{c}{c.upper()}]" if c.isalpha() else c for c in ext))
    return f"{label} files ({' '.join(patterns)});;All files (*)"


def valid_files(paths, extensions):
    return [path for path in dict.fromkeys(paths)
            if path.suffix and path.name.lower().endswith(extensions) and path.is_file()]


class FormatSelector(QWidget):
    changed = Signal()

    def __init__(self, saved):
        super().__init__()
        self.family = QComboBox()
        self.family.setAccessibleName("DDS format family")
        self.blocks = QComboBox()
        self.blocks.setAccessibleName("ASTC block size")
        self.blocks.setToolTip("Smaller ASTC blocks generally preserve more detail. Larger blocks reduce file size.")
        self.unorm = QRadioButton("UNORM")
        self.srgb = QRadioButton("sRGB")
        self.unorm.setAccessibleName("UNORM encoding")
        self.srgb.setAccessibleName("sRGB encoding")
        self.srgb.setToolTip("Typically used for colour textures such as diffuse and albedo maps. "
                             "The DX10 header explicitly signals sRGB.")
        astc = tuple(fmt for fmt in Format if fmt.is_astc)
        for label, choices in (
            ("ASTC", astc),
            ("BC1 (DXT1)", (Format.BC1_UNORM, Format.BC1_SRGB)),
            ("BC2 (DXT3)", (Format.BC2_UNORM, Format.BC2_SRGB)),
            ("BC3 (DXT5)", (Format.BC3_UNORM, Format.BC3_SRGB)),
            ("BC4", (Format.BC4_UNORM,)),
            ("BC5", (Format.BC5_UNORM,)),
            ("BC7", (Format.BC7_UNORM, Format.BC7_SRGB)),
            ("RGB 8:8:8", (Format.RGB8,)),
            ("RGBA 8:8:8:8", (Format.RGBA8,)),
        ):
            self.family.addItem(label, choices)
            if saved in choices:
                self.family.setCurrentIndex(self.family.count() - 1)
        size = saved.block_size if saved.is_astc else (5, 5)
        for x, y in ASTC_BLOCK_SIZES:
            self.blocks.addItem(f"{x} × {y}", (x, y))
            if (x, y) == size:
                self.blocks.setCurrentIndex(self.blocks.count() - 1)

        row = QHBoxLayout(self)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(10)
        row.addWidget(self.family, 1)
        row.addWidget(self.blocks)
        row.addWidget(self.unorm)
        row.addWidget(self.srgb)
        # Measure with all controls present, even when restoring a raw format.
        self.setMinimumSize(row.sizeHint())
        (self.srgb if saved.srgb else self.unorm).setChecked(True)
        self.update_family()
        self.family.currentIndexChanged.connect(self.update_family)
        self.blocks.currentIndexChanged.connect(lambda: self.changed.emit())
        self.srgb.toggled.connect(self.encoding_changed)

    def encoding_changed(self):
        # Tab enters the checked button even after restoring a saved selection.
        for button in (self.unorm, self.srgb):
            button.setFocusPolicy(Qt.FocusPolicy.StrongFocus if button.isChecked() else Qt.FocusPolicy.ClickFocus)
        self.changed.emit()

    def update_family(self):
        choices = self.family.currentData()
        base = choices[0]
        if len(choices) == 1:
            # Clear sRGB only when leaving the families that support it.
            with QSignalBlocker(self.srgb):
                self.unorm.setChecked(True)
        self.blocks.setVisible(base.is_astc)
        self.unorm.setVisible(len(choices) > 1)
        self.srgb.setVisible(len(choices) > 1)
        if base.is_raw:
            hint = "Legacy uncompressed pixel masks"
        elif base in LEGACY_OUTPUT:
            code = LEGACY_OUTPUT[base].decode()
            hint = f"UNORM uses legacy {code} without a colour-space flag."
            if len(choices) > 1:
                hint += " sRGB uses a DX10 header."
        else:
            hint = "DX10 header with UNORM or sRGB encoding"
        self.family.setToolTip(hint)
        self.unorm.setToolTip("Typically used for normal maps, masks and other data textures. " + hint)
        self.encoding_changed()

    def selected(self) -> Format:
        choices = self.family.currentData()
        if len(choices) == 1:
            return choices[0]
        return next(fmt for fmt in choices
                    if fmt.srgb == self.srgb.isChecked()
                    and (not fmt.is_astc or fmt.block_size == self.blocks.currentData()))


class DropTarget(QPushButton):
    def __init__(self):
        super().__init__()
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.glow = QGraphicsDropShadowEffect(self)
        self.glow.setOffset(0, 0)
        self.glow.setBlurRadius(15)
        self.glow.setEnabled(False)
        self.setGraphicsEffect(self.glow)

    def keyPressEvent(self, event):
        if event.key() in (Qt.Key.Key_Enter, Qt.Key.Key_Return) and self.hasFocus():
            if not event.isAutoRepeat():
                self.click()
        else:
            super().keyPressEvent(event)

    def mouseDoubleClickEvent(self, event):
        # The first release has already opened the picker.
        event.accept()

    def set_colours(self, theme, dragging):
        self.glow.setEnabled(dragging and theme is not None)
        if theme is None:
            self.setStyleSheet("")
            return
        self.glow.setColor(QColor(theme.glow))
        # Keep the combined padding and border constant in every state.
        style = "QPushButton { border-radius: 9px; outline: none; }"
        if dragging:
            style += (f"QPushButton {{ border: 2px solid {theme.drag_border};"
                      f"padding: 0; background: {theme.drag}; }}")
        else:
            style += (
                f"QPushButton {{ border: 1px solid {theme.border}; padding: 1px; background: {theme.target}; }}"
                f"QPushButton:enabled:hover {{ border-color: {theme.accent}; background: {theme.hover}; }}"
                f"QPushButton:enabled:focus {{ border: 2px solid {theme.accent}; padding: 0; }}"
            )
        self.setStyleSheet(style)


class DropIcon(QWidget):
    """A small drop target drawn in logical pixels at the display's resolution."""

    def __init__(self):
        super().__init__()
        self.setFixedSize(28, 28)

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setPen(QPen(self.palette().windowText().color(), 2, Qt.PenStyle.SolidLine,
                            Qt.PenCapStyle.RoundCap))
        painter.drawLine(14, 3, 14, 17)
        painter.drawLine(8, 11, 14, 17)
        painter.drawLine(20, 11, 14, 17)
        painter.drawLine(3, 17, 3, 23)
        painter.drawLine(3, 23, 25, 23)
        painter.drawLine(25, 23, 25, 17)


class ConversionBatch(QThread):
    converted = Signal(int, str, str)
    overwrite_requested = Signal(str, object)

    def __init__(self, paths, format, mipmaps, channel_mapping, parent, mode="dds", template=None, dictionary=None):
        super().__init__(parent)
        self.paths = paths
        self.format = format
        self.mipmaps = mipmaps
        self.channel_mapping = channel_mapping
        self.mode = mode
        self.template = template
        self.dictionary = dictionary

    def confirm_overwrite(self, destination):
        answer = []
        self.overwrite_requested.emit(str(destination), answer)
        return answer[0]

    def run(self):
        for index, path in enumerate(self.paths, 1):
            try:
                if self.mode == "bntx_extract":
                    from .bntx import Texture
                    output = Texture(path, self.dictionary).extract(confirm_overwrite=self.confirm_overwrite)
                elif self.mode == "bntx_replace":
                    from .bntx import Texture
                    output = Texture(self.template, self.dictionary).replace(
                        path, confirm_overwrite=self.confirm_overwrite)
                else:
                    output = convert(path, format=self.format, mipmaps=self.mipmaps,
                                     channel_mapping=self.channel_mapping,
                                     confirm_overwrite=self.confirm_overwrite)
            except (OSError, ValueError, RuntimeError) as error:
                self.converted.emit(index, path.name, str(error) or type(error).__name__)
            else:
                self.converted.emit(index, output.name if output else "", "")


class Window(QWidget):
    theme_changed = Signal()

    def __init__(self):
        super().__init__()
        self.setWindowTitle("DDSwitch")
        self.setAcceptDrops(True)
        self.batch = None
        self.errors = []
        self.succeeded = 0
        self.skipped = 0
        self.last_output = ""
        self.dragging = False
        self.selecting = False

        self.settings = QSettings("DDSwitch", "DDSwitch")
        self.mode = QComboBox()
        self.mode.setAccessibleName("Conversion mode")
        for label, value in (("PNG → DDS", "png_to_dds"), ("DDS → PNG", "dds_to_png"),
                             ("BNTX → PNG", "bntx_extract"), ("PNG → BNTX", "bntx_replace")):
            self.mode.addItem(label, value)
        saved_mode = self.mode.findData(self.settings.value("conversion_mode", "png_to_dds"))
        self.mode.setCurrentIndex(max(0, saved_mode))
        mode_label = QLabel("Conversion mode")
        mode_label.setBuddy(self.mode)
        format_label = QLabel("DDS format")
        label_width = max(mode_label.sizeHint().width(), format_label.sizeHint().width())
        mode_label.setMinimumWidth(label_width)
        format_label.setMinimumWidth(label_width)
        modes = QHBoxLayout()
        modes.setSpacing(12)
        modes.addWidget(mode_label)
        modes.addWidget(self.mode, 1)

        self.template = QLineEdit()
        self.template.setPlaceholderText("Select a BNTX or BNTX.ZS file")
        self.template.setReadOnly(True)
        self.template.setAcceptDrops(False)
        self.template.textChanged.connect(self.update_controls)
        self.template_button = QPushButton("Browse…")
        self.template.setAccessibleName("Original texture to replace")
        self.template_button.setAccessibleName("Browse for original texture")
        self.template_button.setToolTip("Select the original BNTX or BNTX.ZS texture as the replacement template.")
        self.template_button.clicked.connect(lambda: self.choose_files(original=True))
        self.bntx_options = QWidget()
        bntx_options_layout = QGridLayout(self.bntx_options)
        bntx_options_layout.setContentsMargins(0, 0, 0, 0)
        bntx_options_layout.setColumnStretch(0, 1)
        bntx_options_layout.setHorizontalSpacing(10)
        original_label = QLabel("Original texture to replace")
        original_label.setBuddy(self.template)
        bntx_options_layout.addWidget(original_label, 0, 0, 1, 2)
        bntx_options_layout.addWidget(self.template, 1, 0)
        bntx_options_layout.addWidget(self.template_button, 1, 1)

        saved_name = self.settings.value("dds_format", "", type=str)
        self.format = FormatSelector(Format.__members__.get(saved_name, Format.ASTC_5X5_UNORM))
        format_label.setBuddy(self.format.family)
        self.format_options = QWidget()
        formats = QHBoxLayout(self.format_options)
        formats.setContentsMargins(0, 0, 0, 0)
        formats.setSpacing(12)
        formats.addWidget(format_label)
        formats.addWidget(self.format, 1)

        self.mipmaps = QCheckBox("Generate mipmaps")
        self.mipmaps.setToolTip("Generate progressively smaller versions of the texture for rendering at a distance.")
        self.mipmaps.setChecked(self.settings.value("mipmaps", False, type=bool))
        self.mapping_toggle = QToolButton()
        self.mapping_toggle.setText("Channel mapping")
        self.mapping_toggle.setAccessibleDescription("Show or hide output channel selectors.")
        self.mapping_toggle.setToolTip("Choose which source channel or constant is written to each output channel.")
        self.mapping_toggle.setAutoRaise(True)
        self.mapping_toggle.setCheckable(True)
        self.mapping_toggle.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
        self.dds_options = QWidget()
        options = QHBoxLayout(self.dds_options)
        options.setContentsMargins(0, 0, 0, 0)
        options.addWidget(self.mipmaps)
        options.addStretch()
        options.addWidget(self.mapping_toggle)

        self.mapping_panel = QWidget()
        mapping_layout = QGridLayout(self.mapping_panel)
        mapping_layout.setContentsMargins(0, 0, 0, 0)
        mapping_layout.setHorizontalSpacing(8)
        mapping_layout.setVerticalSpacing(4)
        self.channel_choices = []
        for column, channel in enumerate(IDENTITY_MAPPING):
            choice = QComboBox()
            choice.setAccessibleName(f"Source for output {channel}")
            for source in CHANNEL_SOURCES:
                label = {"0": "Zero (0)", "1": "One (255)"}.get(source, source)
                choice.addItem(label, source)
            self.channel_choices.append(choice)
            label = QLabel(channel)
            label.setBuddy(choice)
            mapping_layout.setColumnStretch(column, 1)
            mapping_layout.addWidget(label, 0, column)
            mapping_layout.addWidget(choice, 1, column)
        reset = QPushButton("Reset")
        reset.setAccessibleName("Reset channel mapping")
        reset.setToolTip("Restore the original RGBA channel mapping.")
        reset.clicked.connect(self.reset_mapping)
        mapping_layout.addWidget(reset, 1, len(IDENTITY_MAPPING))
        self.reset_mapping()
        self.mapping_toggle.toggled.connect(self.show_mapping)
        self.show_mapping(False)

        self.drop_area = DropTarget()
        self.drop_area.clicked.connect(self.choose_files)
        drop = QVBoxLayout(self.drop_area)
        drop.setContentsMargins(4, 4, 4, 4)
        drop.setSpacing(5)
        drop.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.drop_icon = DropIcon()
        self.drop_icon.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        drop.addWidget(self.drop_icon, 0, Qt.AlignmentFlag.AlignHCenter)
        self.prompt = QLabel()
        heading = self.prompt.font()
        heading.setBold(True)
        if heading.pointSizeF() > 0:
            heading.setPointSizeF(heading.pointSizeF() + 2)
        self.prompt.setFont(heading)
        self.caption = QLabel("Drop. Convert. Done.")
        for label in (self.prompt, self.caption):
            label.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
            label.setAlignment(Qt.AlignmentFlag.AlignCenter)
            drop.addWidget(label)
        self.drop_area.setMinimumHeight(max(110, self.fontMetrics().height() * 6))

        self.progress = QProgressBar()
        self.progress.setAccessibleName("Files processed")
        self.progress.setTextVisible(False)
        self.progress.setFixedHeight(5)
        self.progress.setRange(0, 1)
        self.progress.setValue(0)
        self.status = QLabel("Ready")
        self.status.setAccessibleDescription("Conversion status")
        self.status.setTextFormat(Qt.TextFormat.PlainText)
        self.status.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        self.details = QPushButton("Details…")
        self.details.setAccessibleName("Show conversion errors")
        self.details.clicked.connect(self.show_errors)
        feedback = QHBoxLayout()
        feedback.addWidget(self.status, 1)
        feedback.addWidget(self.details)
        self.status.setMinimumHeight(self.details.sizeHint().height())
        self.details.hide()
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 12, 16, 10)
        layout.setSpacing(10)
        menu_bar = QMenuBar(self)
        file_menu = menu_bar.addMenu("&File")
        self.open_action = file_menu.addAction("&Open…")
        self.open_action.setShortcut(QKeySequence.StandardKey.Open)
        self.open_action.setAutoRepeat(False)
        self.open_action.triggered.connect(self.choose_files)
        self.settings_action = file_menu.addAction("&Settings…")
        self.settings_action.triggered.connect(self.open_settings)
        file_menu.addAction("E&xit").triggered.connect(self.close)
        help_menu = menu_bar.addMenu("&Help")
        help_menu.addAction("&Instructions").triggered.connect(self.show_instructions)
        help_menu.addAction("&About DDSwitch").triggered.connect(self.show_about)
        layout.setMenuBar(menu_bar)
        layout.addLayout(modes)
        layout.addWidget(self.bntx_options)
        layout.addWidget(self.format_options)
        layout.addWidget(self.dds_options)
        layout.addWidget(self.mapping_panel)
        layout.addWidget(self.drop_area, 1)
        layout.addWidget(self.progress)
        layout.addLayout(feedback)
        self.hints = QApplication.styleHints()
        self.hints.colorSchemeChanged.connect(self.update_theme)
        if hasattr(self.hints, "accessibility"):
            self.hints.accessibility().contrastPreferenceChanged.connect(self.update_theme)
        self.native_style = self.style().name().lower()
        self.update_theme()
        # Reserve room for the tallest mode, including expanded channel mapping.
        self.bntx_options.hide()
        self.mapping_panel.show()
        dds_size = layout.totalSizeHint()
        self.mapping_panel.hide()
        self.format_options.hide()
        self.dds_options.hide()
        self.bntx_options.show()
        bntx_size = layout.totalSizeHint()
        size = dds_size.expandedTo(bntx_size)
        self.setFixedSize(max(480, size.width()), size.height())
        self.mode.currentIndexChanged.connect(self.mode_changed)
        self.format.changed.connect(self.save_format)
        self.mipmaps.toggled.connect(lambda checked: self.settings.setValue("mipmaps", checked))
        self.update_controls()

    def show_instructions(self):
        dialog = QMessageBox(
            QMessageBox.Icon.Information, "Instructions",
            "Choose a conversion mode. Drop files onto the window or click the drop area to browse. "
            "DDSwitch saves outputs beside the dropped files. For existing outputs, choose Replace, Rename or Cancel. "
            "Existing files are replaced only after successful conversion.\n\n"
            f"{SUPPORTED_FORMATS}\n\n"
            "For PNG → DDS, choose a format and optionally enable mipmaps or channel mapping.\n\n"
            "For PNG → BNTX, browse for the original texture, then choose a PNG with matching dimensions. You can replace the original file in place. "
            "If a BNTX.ZS file requires a dictionary, choose its directory under File → Settings.",
            parent=self,
        )
        self.show_message(dialog)

    def save_format(self):
        self.settings.setValue("dds_format", self.format.selected().name)

    def event(self, event):
        handled = super().event(event)
        if event.type() == QEvent.Type.ApplicationPaletteChange and hasattr(self, "hints"):
            self.update_theme()
        return handled

    def update_theme(self):
        theme = desktop_theme(self.hints)
        # System palette changes can reset the class palette used by combo menus.
        changed = not hasattr(self, "theme") or self.theme is not theme
        if changed:
            self.theme = theme
            self.setPalette(theme.palette() if theme else QPalette())
            self.update_accents()
        palette = self.palette()
        # Styles can adjust colours such as AlternateBase during installation.
        # Compare against the installed palette to avoid a palette-change loop.
        if changed or QApplication.palette("QMenu") != self.menu_palette:
            QApplication.setPalette(palette, "QMenu")
            self.menu_palette = QApplication.palette("QMenu")
        if QToolTip.palette() != palette:
            QToolTip.setPalette(palette)
        if changed:
            self.theme_changed.emit()

    def update_accents(self):
        theme = self.theme
        self.drop_icon.setStyleSheet(f"color: {theme.accent}" if theme else "")
        self.prompt.setStyleSheet(f"color: {theme.text}" if theme else "")
        self.caption.setStyleSheet(f"color: {theme.secondary}" if theme else "")
        if self.native_style == "fusion":
            # Fusion derives the check and radio outlines from the Window role.
            indicator = QPalette()
            if theme:
                indicator.setColor(QPalette.ColorRole.Window, QColor(theme.muted))
            for control in (self.mipmaps, self.format.unorm, self.format.srgb):
                control.setPalette(indicator)
        self.style_controls(self)
        self.drop_area.set_colours(theme, self.dragging)
        self.update_progress_colour()

    def style_controls(self, parent):
        windows = self.native_style.startswith("windows")
        style = self.theme.windows_controls() if windows and self.theme else ""
        if parent is self:
            bar = self.layout().menuBar()
            # A widget stylesheet can break implicit palette inheritance.
            bar.setStyleSheet(style + self.theme.menu_bar_items() if self.theme else "")
            bar.setPalette(self.palette() if self.theme else QPalette())
        if not windows:
            return
        for widget in parent.findChildren(QWidget):
            if widget is self.drop_area or not isinstance(widget, (QComboBox, QLineEdit, QPushButton)):
                continue
            if not widget.styleSheet() and isinstance(widget, QPushButton):
                widget.setMinimumSize(widget.sizeHint())
            widget.setStyleSheet(style)

    def update_progress_colour(self):
        theme = self.theme
        if theme is None:
            self.progress.setStyleSheet("")
            return
        fill = theme.error if self.errors else theme.skipped if self.skipped else theme.accent
        self.progress.setStyleSheet(
            f"QProgressBar {{ border: none; border-radius: 2px; background: {theme.track}; }}"
            f"QProgressBar::chunk {{ border-radius: 2px; background: {fill}; }}"
        )

    def show_about(self):
        dialog = QMessageBox(self)
        dialog.setWindowTitle("About DDSwitch")
        dialog.setIconPixmap(QIcon(str(ICON_PATH)).pixmap(64, 64))
        dialog.setTextFormat(Qt.TextFormat.RichText)
        dialog.setText(
            f"<b>DDSwitch v{__version__}</b><br>Drop. Convert. Done.<br><br>"
            "Copyright © 2026 Technocyde<br>MIT License"
        )
        credits = (
            'DDS handling adapted from <a href="https://github.com/matyalatte/Blender-DDS-Addon">Blender-DDS-Addon</a> (MIT).<br>'
            'ASTC compression by <a href="https://github.com/ARM-software/astc-encoder">ARM astc-encoder</a> (Apache 2.0).<br>'
            'BC7 encoding by <a href="https://github.com/GameTechDev/ISPCTextureCompressor">ISPC Texture Compressor</a> (MIT).<br>'
            'BC image handling by <a href="https://python-pillow.org/">Pillow</a> (MIT-CMU).<br>'
            'Texture layout checked against <a href="https://github.com/KillzXGaming/Switch-Toolbox">Switch Toolbox</a> (GPL v3).'
        )
        dialog.setDetailedText(LICENSE_PATH.read_text(encoding="utf-8"))
        self.show_message(dialog, credits)

    def show_message(self, dialog, credits=None):
        # Some platform styles give message boxes their own palette. Rich text
        # also uses the application link colour unless explicitly styled.
        if hasattr(QMessageBox, "Option"):
            dialog.setOption(QMessageBox.Option.DontUseNativeDialog)

        def refresh():
            palette = self.palette()
            dialog.setPalette(palette)
            if credits:
                link = palette.link().color().name()
                dialog.setInformativeText(f"<style>a {{ color: {link}; }}</style>{credits}")

        self.style_controls(dialog)
        refresh()
        self.theme_changed.connect(refresh)
        try:
            dialog.exec()
        finally:
            self.theme_changed.disconnect(refresh)

    def mode_changed(self):
        self.set_dragging(False)
        self.settings.setValue("conversion_mode", self.mode.currentData())
        self.reset_feedback()
        self.update_controls()

    def needs_template(self):
        return self.mode.currentData() == "bntx_replace" and not self.template.text()

    def choose_files(self, *, original=False):
        if self.batch or self.selecting or self.dragging:
            return
        self.selecting = True
        try:
            if original or self.needs_template():
                path, _ = QFileDialog.getOpenFileName(
                    self, "Original texture to replace", "", file_filter(*BNTX_INPUT),
                    options=QFileDialog.Option.HideNameFilterDetails)
                if path and valid_files([Path(path)], BNTX_INPUT[1]):
                    self.template.setText(path)
                return
            label, extensions = INPUT_TYPES[self.mode.currentData()]
            names, _ = QFileDialog.getOpenFileNames(
                self, f"Select {label} files", "", file_filter(label, extensions),
                options=QFileDialog.Option.HideNameFilterDetails)
        finally:
            self.selecting = False
        paths = valid_files(map(Path, names), extensions)
        if paths:
            self.start_batch(paths)

    def open_settings(self):
        dialog = QDialog(self)
        dialog.setAttribute(Qt.WidgetAttribute.WA_WindowPropagation)
        dialog.setWindowTitle("Settings")
        layout = QVBoxLayout(dialog)
        label = QLabel("Zstandard dictionary directory")
        path = QLineEdit(self.settings.value("dictionary_directory", ""))
        path.setReadOnly(True)
        label.setBuddy(path)
        browse = QPushButton("Browse…")
        clear = QPushButton("Clear")

        def choose_directory():
            directory = QFileDialog.getExistingDirectory(dialog, "Choose dictionary directory", path.text())
            if directory:
                path.setText(directory)

        browse.clicked.connect(choose_directory)
        clear.clicked.connect(path.clear)
        row = QHBoxLayout()
        row.addWidget(path, 1)
        row.addWidget(browse)
        row.addWidget(clear)
        layout.addWidget(label)
        layout.addLayout(row)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        buttons.accepted.connect(dialog.accept)
        buttons.rejected.connect(dialog.reject)
        layout.addWidget(buttons)
        self.style_controls(dialog)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            self.settings.setValue("dictionary_directory", path.text())

    def reset_mapping(self):
        for choice, channel in zip(self.channel_choices, IDENTITY_MAPPING):
            choice.setCurrentIndex(choice.findData(channel))

    def show_mapping(self, expanded):
        self.mapping_toggle.setArrowType(
            Qt.ArrowType.DownArrow if expanded else Qt.ArrowType.RightArrow)
        self.mapping_panel.setVisible(expanded and self.mode.currentData() == "png_to_dds")

    def update_controls(self):
        idle = self.batch is None
        mode = self.mode.currentData()
        export = mode == "png_to_dds"
        self.mode.setEnabled(idle)
        self.settings_action.setEnabled(idle)
        self.open_action.setEnabled(idle)
        self.drop_area.setEnabled(idle)
        self.drop_area.setCursor(Qt.CursorShape.PointingHandCursor if idle else Qt.CursorShape.ArrowCursor)
        self.bntx_options.setVisible(mode == "bntx_replace")
        self.bntx_options.setEnabled(idle)
        self.format_options.setVisible(export)
        self.dds_options.setVisible(export)
        self.mapping_panel.setVisible(export and self.mapping_toggle.isChecked())
        self.format_options.setEnabled(idle)
        self.dds_options.setEnabled(idle)
        self.mapping_panel.setEnabled(idle)
        label, _ = INPUT_TYPES[mode]
        self.drop_icon.setVisible(idle)
        self.caption.setVisible(idle)
        action = f"Select {label} files"
        tip = f"Drop {label} files here or click to browse."
        if not idle:
            action, tip = "Converting", ""
            self.prompt.setText("Converting…")
        elif self.dragging:
            self.prompt.setText("Release to convert")
        elif self.needs_template():
            action = "Choose original texture"
            tip = "Click to choose the original BNTX or BNTX.ZS texture before dropping a PNG."
            self.prompt.setText("Choose the original texture first")
        else:
            self.prompt.setText(f"Drop {label} files here")
        self.drop_area.setToolTip(tip)
        self.drop_area.setAccessibleName(action)
        self.drop_area.setAccessibleDescription(tip)
        self.open_action.setText("&Open original texture…" if self.needs_template() else "&Open…")

    def set_dragging(self, active):
        if self.dragging != active:
            self.dragging = active
            self.drop_area.set_colours(self.theme, active)
            self.update_controls()

    def dropped_paths(self, event):
        if self.batch or self.selecting or self.needs_template():
            return []
        paths = (Path(url.toLocalFile()) for url in event.mimeData().urls() if url.isLocalFile())
        return valid_files(paths, INPUT_TYPES[self.mode.currentData()][1])

    def dragEnterEvent(self, event):
        self.set_dragging(bool(self.dropped_paths(event)))
        if self.dragging:
            event.acceptProposedAction()
        else:
            event.ignore()

    def dragLeaveEvent(self, event):
        self.set_dragging(False)
        event.accept()

    def dropEvent(self, event):
        self.set_dragging(False)
        self.drop_area.setDown(False)
        paths = self.dropped_paths(event)
        if not paths:
            event.ignore()
            return
        event.acceptProposedAction()
        self.start_batch(paths)

    def reset_feedback(self):
        self.errors.clear()
        self.succeeded = 0
        self.skipped = 0
        self.last_output = ""
        self.details.hide()
        self.progress.setValue(0)
        self.status.setText("Ready")
        self.status.setToolTip("")
        self.update_progress_colour()

    def start_batch(self, paths):
        if self.batch or self.selecting or not paths or self.needs_template():
            return
        self.previous_focus = self.focusWidget()
        self.set_dragging(False)
        self.reset_feedback()
        self.progress.setRange(0, len(paths))
        self.status.setText(f"Converting 1 of {len(paths)}…")
        mapping = tuple(choice.currentData() for choice in self.channel_choices)
        mode = self.mode.currentData()
        self.batch = ConversionBatch(paths, self.format.selected(),
                                     self.mipmaps.isChecked(), mapping, self,
                                     mode, self.template.text(), self.settings.value("dictionary_directory", "") or None)
        self.batch.overwrite_requested.connect(self.confirm_overwrite, Qt.ConnectionType.BlockingQueuedConnection)
        self.batch.converted.connect(self.file_finished)
        self.batch.finished.connect(self.batch_finished)
        self.update_controls()
        self.batch.start()

    def confirm_overwrite(self, destination, answer):
        dialog = QMessageBox(QMessageBox.Icon.Question, "Filename conflict",
                             f"This output already exists:\n{destination}\n\n"
                             "Replace it after conversion succeeds, or choose another filename.",
                             parent=self)
        dialog.setTextFormat(Qt.TextFormat.PlainText)
        replace = dialog.addButton("Replace", QMessageBox.ButtonRole.AcceptRole)
        rename = dialog.addButton("Rename", QMessageBox.ButtonRole.ActionRole)
        cancel = dialog.addButton(QMessageBox.StandardButton.Cancel)
        dialog.setDefaultButton(cancel)
        dialog.setEscapeButton(cancel)
        self.show_message(dialog)
        clicked = dialog.clickedButton()
        if clicked == replace:
            answer.append(True)
        elif clicked == rename:
            extension = ".bntx.zs" if destination.lower().endswith(".bntx.zs") else Path(destination).suffix
            path, _ = QFileDialog.getSaveFileName(
                self, "Save As", destination, f"{extension[1:].upper()} files (*{extension})",
                options=QFileDialog.Option.DontConfirmOverwrite,
            )
            if path and not path.lower().endswith(extension.lower()):
                if extension == ".bntx.zs" and Path(path).suffix.lower() in (".bntx", ".zs"):
                    path = str(Path(path).with_suffix(""))
                path += extension
            answer.append(path or None)
        else:
            answer.append(None)

    def file_finished(self, index, name, error):
        self.progress.setValue(index)
        if error:
            self.errors.append(f"{name} — {error}")
        elif name:
            self.succeeded += 1
            self.last_output = name
        else:
            self.skipped += 1
        if index < self.progress.maximum():
            self.status.setText(f"Converting {index + 1} of {self.progress.maximum()}…")

    def show_errors(self):
        dialog = QMessageBox(QMessageBox.Icon.Warning, "Conversion errors", self.status.text(), parent=self)
        dialog.setTextFormat(Qt.TextFormat.PlainText)
        dialog.setInformativeText(self.errors[0])
        if len(self.errors) > 1:
            dialog.setDetailedText("\n\n".join(self.errors))
        self.show_message(dialog)

    def batch_finished(self):
        total = self.progress.maximum()
        success = self.succeeded
        failed = len(self.errors)
        # The worker reports results in input order. It may stop before reporting all of them.
        remaining = self.batch.paths[success + failed + self.skipped:]
        summary = f"Converted {success} of {total}"
        tooltip = f"Last saved file\n{self.last_output}" if success else ""
        if remaining:
            summary += f" · {len(remaining)} interrupted"
            self.errors.extend(f"{path.name} — Batch interrupted before a result was reported."
                               for path in remaining)
        if failed:
            summary = (f"{summary} · {failed} failed" if success or remaining else
                       f"Conversion failed · {failed} of {total}")
        if self.errors:
            self.details.show()
            tooltip = "\n".join(filter(None, [tooltip, *self.errors]))
        elif success == total:
            summary = f"Saved {self.last_output}" if total == 1 else f"Converted {total} files"
        if self.skipped:
            summary += f" · {self.skipped} skipped"
        self.update_progress_colour()
        self.status.setToolTip(tooltip)
        self.layout().activate()
        self.status.setText(self.status.fontMetrics().elidedText(
            summary, Qt.TextElideMode.ElideMiddle, self.status.width()))
        self.batch.deleteLater()
        self.batch = None
        self.update_controls()
        if self.previous_focus and self.previous_focus.isVisible():
            self.previous_focus.setFocus()

    def closeEvent(self, event):
        if self.batch is not None:
            event.ignore()
        else:
            super().closeEvent(event)


def main():
    app = QApplication(sys.argv)
    app.setApplicationName("ddswitch")
    if QStandardPaths.locate(QStandardPaths.StandardLocation.ApplicationsLocation, "ddswitch.desktop"):
        app.setDesktopFileName("ddswitch")
    if not app.platformName().startswith("wayland"):
        app.setWindowIcon(QIcon(str(ICON_PATH)))
    window = Window()
    window.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
