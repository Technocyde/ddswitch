"""Launch the DDSwitch desktop application."""

from pathlib import Path
import sys

from PySide6.QtCore import QThread, Qt, Signal
from PySide6.QtWidgets import (
    QApplication, QCheckBox, QComboBox, QFrame, QHBoxLayout, QLabel,
    QProgressBar, QRadioButton, QVBoxLayout, QWidget,
)

from .conversion import convert
from .dds import Format


class ConversionBatch(QThread):
    converted = Signal(int, str, str)

    def __init__(self, paths, format, mipmaps, parent):
        super().__init__(parent)
        self.paths = paths
        self.format = format
        self.mipmaps = mipmaps

    def run(self):
        for index, path in enumerate(self.paths, 1):
            try:
                output = convert(path, format=self.format, mipmaps=self.mipmaps)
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
        modes = QHBoxLayout()
        modes.addWidget(self.png_to_dds)
        modes.addWidget(self.dds_to_png)

        self.format = QComboBox()
        for format in Format:
            self.format.addItem(format.name, format)
        format_label = QLabel("&DDS format")
        format_label.setBuddy(self.format)
        formats = QHBoxLayout()
        formats.addWidget(format_label)
        formats.addWidget(self.format, 1)

        self.mipmaps = QCheckBox("Generate mipmaps")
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
        layout.addLayout(formats)
        layout.addWidget(self.mipmaps)
        layout.addWidget(self.drop_area, 1)
        layout.addWidget(self.progress)
        layout.addWidget(self.status)
        self.png_to_dds.toggled.connect(self.update_controls)
        self.update_controls()

    def update_controls(self):
        idle = self.batch is None
        export = self.png_to_dds.isChecked()
        self.png_to_dds.setEnabled(idle)
        self.dds_to_png.setEnabled(idle)
        self.format.setEnabled(idle and export)
        self.mipmaps.setEnabled(idle and export)
        suffix = "PNG" if export else "DDS"
        self.drop_area.setText(f"Drop {suffix} files here" if idle else "Converting…")

    def dropped_paths(self, event):
        suffix = ".png" if self.png_to_dds.isChecked() else ".dds"
        paths = [Path(url.toLocalFile()) for url in event.mimeData().urls()
                 if url.isLocalFile()]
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
        self.batch = ConversionBatch(paths, self.format.currentData(),
                                     self.mipmaps.isChecked(), self)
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
