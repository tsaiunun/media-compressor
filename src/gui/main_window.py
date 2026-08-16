"""Main application window for Media Compressor."""
from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt, QUrl, QThread, Signal
from PySide6.QtGui import QDragEnterEvent, QDropEvent
from PySide6.QtWidgets import (
    QFrame,
    QLabel,
    QMainWindow,
    QMessageBox,
    QProgressBar,
    QPushButton,
    QSplitter,
    QVBoxLayout,
)

from src.ffmpeg_util import find_ffmpeg
from src.gui.file_table import FileTable
from src.gui.log_view import LogView
from src.gui.settings_panel import SettingsPanel
from src.models import IMAGE_EXTS, VIDEO_EXTS, FileItem
from src.pipeline import run_pipeline
from src.scanner import scan_folder


def _classify_file(path: Path) -> FileItem:
    """Build a FileItem for a single dropped file."""
    suffix = path.suffix.lower()
    if suffix in VIDEO_EXTS:
        kind = "video"
    elif suffix in IMAGE_EXTS:
        kind = "image"
    else:
        kind = "unknown"
    return FileItem(path=path.resolve(), kind=kind, size=path.stat().st_size)


class DropArea(QFrame):
    """Dashed-border drop target for folders or files."""

    files_dropped = Signal(list)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setAcceptDrops(True)
        self.setFrameStyle(QFrame.StyledPanel)
        self.setStyleSheet(
            "QFrame { border: 2px dashed #888; border-radius: 6px; }"
        )
        layout = QVBoxLayout(self)
        label = QLabel("Drag folder or files here")
        label.setAlignment(Qt.AlignCenter)
        layout.addWidget(label)

    def dragEnterEvent(self, event: QDragEnterEvent) -> None:
        if event.mimeData().hasUrls():
            event.acceptProposedAction()

    def dropEvent(self, event: QDropEvent) -> None:
        items: list[FileItem] = []
        for url in event.mimeData().urls():
            path = Path(QUrl.toLocalFile(url))
            if path.is_dir():
                items.extend(scan_folder(path, recursive=True))
            elif path.is_file():
                items.append(_classify_file(path))
        if items:
            self.files_dropped.emit(items)
        event.acceptProposedAction()


class _WorkerThread(QThread):
    """Runs the compression pipeline off the GUI thread."""

    progress_signal = Signal(int, int)
    log_signal = Signal(str)
    result_signal = Signal(dict)

    def __init__(self, items: list[FileItem], settings, parent=None):
        super().__init__(parent)
        self._items = items
        self._settings = settings

    def run(self) -> None:
        result = run_pipeline(
            self._items,
            self._settings,
            progress_cb=lambda done, total: self.progress_signal.emit(done, total),
            log_cb=lambda msg: self.log_signal.emit(msg),
        )
        self.result_signal.emit(result)


class MainWindow(QMainWindow):
    """Top-level window: drop area, file table, settings, compress, log."""

    def __init__(self, root: Path | None = None):
        super().__init__()
        self.setWindowTitle("Media Compressor")
        self.resize(900, 640)
        self._root = root or Path.cwd()
        self._worker: _WorkerThread | None = None

        central = QFrame()
        self.setCentralWidget(central)
        layout = QVBoxLayout(central)

        # 1. Drop area.
        self.drop_area = DropArea()
        self.drop_area.files_dropped.connect(self._on_files_loaded)
        layout.addWidget(self.drop_area)

        # 2. Splitter: file table | settings.
        self.file_table = FileTable()
        self.settings_panel = SettingsPanel()
        splitter = QSplitter(Qt.Horizontal)
        splitter.addWidget(self.file_table)
        splitter.addWidget(self.settings_panel)
        layout.addWidget(splitter, stretch=1)

        # 3. Bottom: progress bar, compress button, log.
        self.progress_bar = QProgressBar()
        self.progress_bar.setValue(0)
        layout.addWidget(self.progress_bar)

        self.compress_button = QPushButton("Compress")
        self.compress_button.setEnabled(False)
        self.compress_button.clicked.connect(self._on_compress)
        layout.addWidget(self.compress_button)

        self.log_view = LogView()
        self.log_view.setMaximumHeight(150)
        layout.addWidget(self.log_view)

    # -- slots ----------------------------------------------------------

    def _on_files_loaded(self, items: list[FileItem]) -> None:
        self.file_table.set_items(items)
        self.compress_button.setEnabled(bool(items))
        self.log_view.append_log(f"Loaded {len(items)} files")

    def _on_compress(self) -> None:
        settings = self.settings_panel.get_settings()
        items = self.file_table.get_items()
        if not items:
            return
        if find_ffmpeg() is None:
            QMessageBox.critical(
                self,
                "ffmpeg not found",
                "Please install ffmpeg and add to PATH.",
            )
            return

        self.compress_button.setEnabled(False)
        self.progress_bar.setValue(0)
        self._worker = _WorkerThread(items, settings, self)
        self._worker.progress_signal.connect(self._on_progress)
        self._worker.log_signal.connect(self.log_view.append_log)
        self._worker.result_signal.connect(self._on_done)
        self._worker.finished.connect(self._worker.deleteLater)
        self._worker.start()

    def _on_progress(self, done: int, total: int) -> None:
        self.progress_bar.setMaximum(total)
        self.progress_bar.setValue(done)

    def _on_done(self, result: dict) -> None:
        self.compress_button.setEnabled(True)
        lines = [f"成功: {result['success']}  失敗: {result['failed']}"]
        if result.get("stats"):
            lines.append("")
            lines.append("─" * 30)
            for s in result["stats"]:
                lines.append(f"{s['count']:>5} {s['ext']}s  {s['action']}")
        if result["failed"] > 0:
            lines.append("")
            lines.append(f"失敗檔案 ({result['failed']}):")
            lines.extend(f"  {p}" for p in result["failed_files"][:20])
            if result["failed"] > 20:
                lines.append(f"  ... 及另外 {result['failed'] - 20} 個")
        QMessageBox.information(self, "完成", "\n".join(lines))