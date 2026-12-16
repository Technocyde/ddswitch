"""Launch the DDSwitch desktop application."""

from pathlib import Path
import sys

from PySide6.QtCore import QThread, Qt, Signal
from PySide6.QtWidgets import (
    QApplication, QCheckBox, QComboBox, QFrame, QGridLayout, QHBoxLayout,
    QLabel, QProgressBar, QPushButton, QRadioButton, QToolButton, QVBoxLayout,
    QFileDialog, QLineEdit,
    QWidget,
)

from .conversion import CHANNEL_SOURCES, IDENTITY_MAPPING, convert
from .dds import Format


class ConversionBatch(QThread):
    converted = Signal(int, str, str)

    def __init__(self, paths, format, mipmaps, channel_mapping, parent, mode="dds", template=None, dictionary=None):
        super().__init__(parent)
        self.paths = paths
        self.format = format
        self.mipmaps = mipmaps
        self.channel_mapping = channel_mapping
        self.mode = mode
        self.template = template
        self.dictionary = dictionary

    def run(self):
        for index, path in enumerate(self.paths, 1):
            try:
                if self.mode == "bntx_extract":
                    from .bntx import Texture
                    output = Texture(path, self.dictionary).extract()
                elif self.mode == "bntx_replace":
                    from .bntx import Texture
                    output = Texture(self.template, self.dictionary).replace(path)
                else:
                    output = convert(path, format=self.format, mipmaps=self.mipmaps,
                                     channel_mapping=self.channel_mapping)
            except (OSError, ValueError, RuntimeError) as error:
                self.converted.emit(index, path.name, str(error) or type(error).__name__)
            else:
                self.converted.emit(index, output.name, "")


class Window(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("DDSwitch")
        self.setAcceptDrops(True)
        self.resize(430, 245)
        self.batch = None
        self.errors = []
        self.last_output = ""

        self.png_to_dds = QRadioButton("PNG → DDS")
        self.dds_to_png = QRadioButton("DDS → PNG")
        self.png_to_dds.setChecked(True)
        self.bntx_extract = QRadioButton("BNTX → PNG")
        self.bntx_replace = QRadioButton("PNG → BNTX")
        modes = QHBoxLayout()
        modes.addWidget(self.png_to_dds)
        modes.addWidget(self.dds_to_png)
        bntx_modes = QHBoxLayout()
        bntx_modes.addWidget(self.bntx_extract)
        bntx_modes.addWidget(self.bntx_replace)
        self.template = QLineEdit()
        self.template.setPlaceholderText("BNTX template")
        self.template.setReadOnly(True)
        self.template_button = QPushButton("Choose template…")
        self.template_button.clicked.connect(self.choose_template)
        self.dictionary = QLineEdit()
        self.dictionary.setPlaceholderText("Zstandard dictionary (optional)")
        self.dictionary.setReadOnly(True)
        self.dictionary_button = QPushButton("Choose dictionary…")
        self.dictionary_button.clicked.connect(self.choose_dictionary)
        self.bntx_options = QWidget()
        bntx_options_layout = QGridLayout(self.bntx_options)
        bntx_options_layout.setContentsMargins(0, 0, 0, 0)
        bntx_options_layout.addWidget(self.template, 0, 0)
        bntx_options_layout.addWidget(self.template_button, 0, 1)
        bntx_options_layout.addWidget(self.dictionary, 1, 0)
        bntx_options_layout.addWidget(self.dictionary_button, 1, 1)

        self.format = QComboBox()
        for format in Format:
            self.format.addItem(format.name, format)
        format_label = QLabel("&DDS format")
        format_label.setBuddy(self.format)
        formats = QHBoxLayout()
        formats.addWidget(format_label)
        formats.addWidget(self.format, 1)

        self.mipmaps = QCheckBox("Generate mipmaps")
        self.mapping_toggle = QToolButton()
        self.mapping_toggle.setText("Channel mapping")
        self.mapping_toggle.setCheckable(True)
        self.mapping_toggle.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
        options = QHBoxLayout()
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
        self.drop_area.setFrameStyle(QFrame.Shape.StyledPanel | QFrame.Shadow.Sunken)
        self.drop_area.setMinimumHeight(80)

        self.progress = QProgressBar()
        self.progress.setRange(0, 1)
        self.progress.setValue(0)
        self.status = QLabel("Ready")
        self.status.setTextFormat(Qt.TextFormat.PlainText)
        self.status.setWordWrap(True)

        layout = QVBoxLayout(self)
        layout.addLayout(modes)
        layout.addLayout(bntx_modes)
        layout.addWidget(self.bntx_options)
        layout.addLayout(formats)
        layout.addLayout(options)
        layout.addWidget(self.mapping_panel)
        layout.addWidget(self.drop_area, 1)
        layout.addWidget(self.progress)
        layout.addWidget(self.status)
        self.png_to_dds.toggled.connect(self.update_controls)
        self.dds_to_png.toggled.connect(self.update_controls)
        self.bntx_extract.toggled.connect(self.update_controls)
        self.bntx_replace.toggled.connect(self.update_controls)
        self.update_controls()

    def choose_template(self):
        path, _ = QFileDialog.getOpenFileName(self, "Choose BNTX template", "", "BNTX files (*.bntx *.bntx.zs)")
        if path:
            self.template.setText(path)

    def choose_dictionary(self):
        path, _ = QFileDialog.getOpenFileName(self, "Choose Zstandard dictionary")
        if path:
            self.dictionary.setText(path)

    def reset_mapping(self):
        for choice, channel in zip(self.channel_choices, IDENTITY_MAPPING):
            choice.setCurrentIndex(choice.findData(channel))

    def show_mapping(self, expanded):
        self.mapping_toggle.setArrowType(
            Qt.ArrowType.DownArrow if expanded else Qt.ArrowType.RightArrow)
        self.mapping_panel.setVisible(expanded)

    def update_controls(self):
        idle = self.batch is None
        export = self.png_to_dds.isChecked()
        self.png_to_dds.setEnabled(idle)
        self.dds_to_png.setEnabled(idle)
        self.bntx_extract.setEnabled(idle)
        self.bntx_replace.setEnabled(idle)
        bntx = self.bntx_extract.isChecked() or self.bntx_replace.isChecked()
        self.bntx_options.setVisible(bntx)
        self.bntx_options.setEnabled(idle)
        self.template.setEnabled(idle and self.bntx_replace.isChecked())
        self.template_button.setEnabled(idle and self.bntx_replace.isChecked())
        self.format.setEnabled(idle and export)
        self.mipmaps.setEnabled(idle and export)
        self.mapping_toggle.setEnabled(idle and export)
        self.mapping_panel.setEnabled(idle and export)
        suffix = "PNG" if export or self.bntx_replace.isChecked() else "BNTX" if bntx else "DDS"
        self.drop_area.setText(f"Drop {suffix} files here" if idle else "Converting…")

    def dropped_paths(self, event):
        suffix = ".png" if self.png_to_dds.isChecked() or self.bntx_replace.isChecked() else ".dds"
        paths = [Path(url.toLocalFile()) for url in event.mimeData().urls()
                 if url.isLocalFile()]
        if self.bntx_extract.isChecked():
            return list(dict.fromkeys(path for path in paths
                                      if path.name.lower().endswith((".bntx", ".bntx.zs"))))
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
        self.last_output = ""
        self.progress.setRange(0, len(paths))
        self.progress.setValue(0)
        self.status.setText(f"Converting {len(paths)} file(s)…")
        self.status.setToolTip("")
        mapping = tuple(choice.currentData() for choice in self.channel_choices)
        if self.bntx_replace.isChecked() and not self.template.text():
            self.status.setText("Choose a BNTX template first.")
            return
        mode = "bntx_extract" if self.bntx_extract.isChecked() else "bntx_replace" if self.bntx_replace.isChecked() else "dds"
        self.batch = ConversionBatch(paths, self.format.currentData(),
                                     self.mipmaps.isChecked(), mapping, self,
                                     mode, self.template.text(), self.dictionary.text() or None)
        self.batch.converted.connect(self.file_finished)
        self.batch.finished.connect(self.batch_finished)
        self.update_controls()
        self.batch.start()

    def file_finished(self, index, name, error):
        self.progress.setValue(index)
        if error:
            self.errors.append(f"{name} — {error}")
        else:
            self.last_output = name
        self.status.setText(f"Processed {index} of {self.progress.maximum()}")

    def batch_finished(self):
        total = self.progress.maximum()
        success = total - len(self.errors)
        if self.errors:
            last_error = self.errors[-1].splitlines()[0]
            self.status.setText(f"Converted {success} of {total}. {last_error}")
            self.status.setToolTip("\n".join(self.errors))
        elif total == 1:
            self.status.setText(f"Saved {self.last_output}")
        else:
            self.status.setText(f"Converted {total} files.")
            self.status.setToolTip(f"Last saved file\n{self.last_output}")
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
    window = Window()
    window.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
