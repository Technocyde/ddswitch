"""Launch the DDSwitch desktop application."""

from pathlib import Path
import sys

from PySide6.QtCore import QSettings, QStandardPaths, QThread, QTimer, Qt, Signal
from PySide6.QtGui import QIcon, QPalette, QColor
from PySide6.QtWidgets import (
    QApplication, QCheckBox, QComboBox, QDialog, QDialogButtonBox, QFrame, QGridLayout, QHBoxLayout,
    QLabel, QMenuBar, QMessageBox, QProgressBar, QPushButton, QToolButton, QVBoxLayout,
    QFileDialog, QLineEdit,
    QWidget,
)

from .conversion import CHANNEL_SOURCES, IDENTITY_MAPPING, convert
from .dds import Format, SUPPORTED_FORMATS
from . import __version__
from .resources import ICON_PATH, LICENSE_PATH


DDS_FORMAT_LABELS = {
    Format.BC1_UNORM: "BC1 (DXT1) UNORM", Format.BC1_SRGB: "BC1 sRGB",
    Format.BC2_UNORM: "BC2 (DXT3) UNORM", Format.BC2_SRGB: "BC2 sRGB",
    Format.BC3_UNORM: "BC3 (DXT5) UNORM", Format.BC3_SRGB: "BC3 sRGB",
    Format.BC4_UNORM: "BC4 UNORM", Format.BC5_UNORM: "BC5 UNORM",
    Format.BC7_UNORM: "BC7 UNORM", Format.BC7_SRGB: "BC7 sRGB",
    Format.RGB8: "RGB 8:8:8", Format.RGBA8: "RGBA 8:8:8:8",
}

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
    def __init__(self):
        super().__init__()
        self.setWindowTitle("DDSwitch")
        self.setAcceptDrops(True)
        self.batch = None
        self.errors = []
        self.last_output = ""
        self.notification = None

        self.settings = QSettings("DDSwitch", "DDSwitch")
        self.mode = QComboBox()
        for label, value in (("PNG → DDS", "png_to_dds"), ("DDS → PNG", "dds_to_png"),
                             ("BNTX → PNG", "bntx_extract"), ("PNG → BNTX", "bntx_replace")):
            self.mode.addItem(label, value)
        saved_mode = self.mode.findData(self.settings.value("conversion_mode", "png_to_dds"))
        self.mode.setCurrentIndex(max(0, saved_mode))
        mode_label = QLabel("Conversion mode")
        mode_label.setBuddy(self.mode)
        modes = QHBoxLayout()
        modes.addWidget(mode_label)
        modes.addWidget(self.mode, 1)

        self.template = QLineEdit()
        self.template.setPlaceholderText("Select a BNTX file")
        self.template.setReadOnly(True)
        self.template_button = QPushButton("Browse…")
        self.template_button.clicked.connect(self.choose_template)
        self.bntx_options = QWidget()
        bntx_options_layout = QGridLayout(self.bntx_options)
        bntx_options_layout.setContentsMargins(0, 0, 0, 0)
        original_label = QLabel("Original texture to replace")
        original_label.setBuddy(self.template)
        bntx_options_layout.addWidget(original_label, 0, 0, 1, 2)
        bntx_options_layout.addWidget(self.template, 1, 0)
        bntx_options_layout.addWidget(self.template_button, 1, 1)

        self.format = QComboBox()
        self.format.setMaxVisibleItems(12)
        for format in Format:
            if format in (Format.BC1_UNORM, Format.RGB8):
                self.format.insertSeparator(self.format.count())
            self.format.addItem(DDS_FORMAT_LABELS.get(format, format.name), format)
        saved_name = self.settings.value("dds_format", Format.ASTC_5X5_UNORM.name)
        saved_format = Format.__members__.get(saved_name, Format.ASTC_5X5_UNORM)
        self.format.setCurrentIndex(self.format.findData(saved_format))
        format_label = QLabel("DDS format")
        format_label.setBuddy(self.format)
        self.format_options = QWidget()
        formats = QHBoxLayout(self.format_options)
        formats.setContentsMargins(0, 0, 0, 0)
        formats.addWidget(format_label)
        formats.addWidget(self.format, 1)

        self.mipmaps = QCheckBox("Generate mipmaps")
        self.mipmaps.setChecked(self.settings.value("mipmaps", False, type=bool))
        self.mapping_toggle = QToolButton()
        self.mapping_toggle.setText("Channel mapping")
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
        self.channel_choices = []
        for column, channel in enumerate(IDENTITY_MAPPING):
            choice = QComboBox()
            choice.setAccessibleName(f"Output {channel}")
            for source in CHANNEL_SOURCES:
                label = {"0": "Zero (0)", "1": "One (255)"}.get(source, source)
                choice.addItem(label, source)
            self.channel_choices.append(choice)
            mapping_layout.addWidget(QLabel(channel), 0, column)
            mapping_layout.addWidget(choice, 1, column)
        reset = QPushButton("Reset")
        reset.clicked.connect(self.reset_mapping)
        mapping_layout.addWidget(reset, 1, len(IDENTITY_MAPPING))
        self.reset_mapping()
        self.mapping_toggle.toggled.connect(self.show_mapping)
        self.show_mapping(False)

        self.drop_area = QLabel()
        self.drop_area.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.drop_area.setFrameStyle(QFrame.Shape.StyledPanel | QFrame.Shadow.Plain)
        self.drop_area.setMinimumHeight(80)
        border = QColor("#7954a8") if self.palette().color(QPalette.ColorRole.Window).lightness() > 128 else QColor("#b8a1da")
        self.drop_area.setStyleSheet(f"QLabel {{ border: 1px solid {border.name()}; border-radius: 4px; }}")

        self.progress = QProgressBar()
        progress_palette = self.progress.palette()
        progress_palette.setColor(QPalette.ColorRole.Highlight, QColor("#69cbb3"))
        self.progress.setPalette(progress_palette)
        self.progress.setRange(0, 1)
        self.progress.setValue(0)
        self.status = QLabel("Ready")
        self.status.setTextFormat(Qt.TextFormat.PlainText)
        self.status.setWordWrap(True)

        layout = QVBoxLayout(self)
        menu_bar = QMenuBar(self)
        file_menu = menu_bar.addMenu("File")
        self.settings_action = file_menu.addAction("Settings…")
        self.settings_action.triggered.connect(self.open_settings)
        file_menu.addAction("Exit").triggered.connect(self.close)
        help_menu = menu_bar.addMenu("Help")
        help_menu.addAction("Instructions").triggered.connect(self.show_instructions)
        help_menu.addAction("About DDSwitch").triggered.connect(self.show_about)
        layout.setMenuBar(menu_bar)
        layout.addLayout(modes)
        layout.addWidget(self.bntx_options)
        layout.addWidget(self.format_options)
        layout.addWidget(self.dds_options)
        layout.addWidget(self.mapping_panel)
        layout.addWidget(self.drop_area, 1)
        layout.addWidget(self.progress)
        layout.addWidget(self.status)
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
        self.setFixedSize(max(430, size.width()), size.height())
        self.mode.currentIndexChanged.connect(self.mode_changed)
        self.format.currentIndexChanged.connect(self.save_format)
        self.mipmaps.toggled.connect(lambda checked: self.settings.setValue("mipmaps", checked))
        self.update_controls()

    def show_instructions(self):
        QMessageBox.information(
            self, "Instructions",
            "Choose a conversion mode and drop files onto the window. "
            "DDSwitch saves outputs beside the dropped files. For existing outputs, choose Replace, Rename or Cancel. "
            "Existing files are replaced only after successful conversion.\n\n"
            f"{SUPPORTED_FORMATS}\n\n"
            "For PNG → DDS, choose a format and optionally enable mipmaps or channel mapping.\n\n"
            "For PNG → BNTX, browse for the original texture, then drop a PNG with matching dimensions. You can replace the original file in place. "
            "If a BNTX.ZS file requires a dictionary, choose its directory under File → Settings.",
        )

    def save_format(self):
        format = self.format.currentData()
        if format is not None:
            self.settings.setValue("dds_format", format.name)

    def show_about(self):
        dialog = QMessageBox(self)
        dialog.setWindowTitle("About DDSwitch")
        dialog.setIconPixmap(QIcon(str(ICON_PATH)).pixmap(64, 64))
        dialog.setTextFormat(Qt.TextFormat.RichText)
        dialog.setText(
            f"<b>DDSwitch v{__version__}</b><br>Drop. Convert. Done.<br><br>"
            "Copyright © 2026 Technocyde<br>MIT License"
        )
        dialog.setInformativeText(
            'DDS handling adapted from <a href="https://github.com/matyalatte/Blender-DDS-Addon">Blender-DDS-Addon</a> (MIT).<br>'
            'ASTC compression by <a href="https://github.com/ARM-software/astc-encoder">ARM astc-encoder</a> (Apache 2.0).<br>'
            'BC7 encoding by <a href="https://github.com/GameTechDev/ISPCTextureCompressor">ISPC Texture Compressor</a> (MIT).<br>'
            'BC image handling by <a href="https://python-pillow.org/">Pillow</a> (MIT-CMU).<br>'
            'Texture layout checked against <a href="https://github.com/KillzXGaming/Switch-Toolbox">Switch Toolbox</a> (GPL v3).'
        )
        dialog.setDetailedText(LICENSE_PATH.read_text(encoding="utf-8"))
        dialog.exec()

    def mode_changed(self):
        self.settings.setValue("conversion_mode", self.mode.currentData())
        self.update_controls()

    def choose_template(self):
        path, _ = QFileDialog.getOpenFileName(
            self, "Original texture to replace", "", "BNTX files (*.bntx *.bntx.zs)"
        )
        if path:
            self.template.setText(path)

    def open_settings(self):
        dialog = QDialog(self)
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
        self.bntx_options.setVisible(mode == "bntx_replace")
        self.bntx_options.setEnabled(idle)
        self.format_options.setVisible(export)
        self.dds_options.setVisible(export)
        self.mapping_panel.setVisible(export and self.mapping_toggle.isChecked())
        self.format_options.setEnabled(idle)
        self.dds_options.setEnabled(idle)
        self.mapping_panel.setEnabled(idle)
        suffix = "PNG" if mode in ("png_to_dds", "bntx_replace") else "BNTX" if mode == "bntx_extract" else "DDS"
        self.drop_area.setText(f"Drop {suffix} files here" if idle else "Converting…")

    def dropped_paths(self, event):
        mode = self.mode.currentData()
        paths = [Path(url.toLocalFile()) for url in event.mimeData().urls()
                 if url.isLocalFile()]
        if mode == "bntx_extract":
            return list(dict.fromkeys(path for path in paths
                                      if path.name.lower().endswith((".bntx", ".bntx.zs"))))
        suffix = ".png" if mode in ("png_to_dds", "bntx_replace") else ".dds"
        return list(dict.fromkeys(path for path in paths if path.suffix.lower() == suffix))

    def dragEnterEvent(self, event):
        if self.batch is None and self.dropped_paths(event):
            event.acceptProposedAction()

    def dropEvent(self, event):
        paths = self.dropped_paths(event)
        if self.batch is not None or not paths:
            return
        event.acceptProposedAction()
        self.start_batch(paths)

    def start_batch(self, paths):
        self.errors.clear()
        self.skipped = 0
        self.last_output = ""
        self.progress.setRange(0, len(paths))
        self.progress.setValue(0)
        self.status.setText(f"Converting {len(paths)} file(s)…")
        self.status.setToolTip("")
        mapping = tuple(choice.currentData() for choice in self.channel_choices)
        if self.mode.currentData() == "bntx_replace" and not self.template.text():
            self.status.setText("Choose the original texture to replace first.")
            return
        mode = self.mode.currentData()
        self.batch = ConversionBatch(paths, self.format.currentData(),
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
        dialog.exec()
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
            self.last_output = name
        else:
            self.skipped += 1
        self.status.setText(f"Processed {index} of {self.progress.maximum()}")

    def batch_finished(self):
        total = self.progress.maximum()
        success = total - len(self.errors) - self.skipped
        if self.errors:
            last_error = self.errors[-1].splitlines()[0]
            self.status.setText(f"Converted {success} of {total}. {last_error}")
            self.status.setToolTip("\n".join(self.errors))
        elif self.skipped:
            self.status.setText(f"Converted {success} of {total}. Skipped {self.skipped}.")
        elif total == 1:
            self.status.setText(f"Saved {self.last_output}")
        else:
            self.status.setText(f"Converted {total} files.")
            self.status.setToolTip(f"Last saved file\n{self.last_output}")
        if success:
            if self.notification:
                self.notification.close()
            self.notification = QMessageBox(QMessageBox.Icon.Information, "DDSwitch",
                                            f"Converted {success} file(s).", parent=self)
            self.notification.setStandardButtons(QMessageBox.StandardButton.Ok)
            self.notification.setWindowModality(Qt.WindowModality.NonModal)
            timer = QTimer(self.notification)
            timer.setSingleShot(True)
            timer.timeout.connect(self.notification.close)
            timer.start(3500)
            self.notification.show()
        self.batch.deleteLater()
        self.batch = None
        self.update_controls()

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
