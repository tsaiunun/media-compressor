"""Main application window for Media Compressor."""
from __future__ import annotations

import threading
import time
from pathlib import Path

from PySide6.QtCore import Qt, QUrl, QThread, Signal
from PySide6.QtGui import QDragEnterEvent, QDropEvent
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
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
from src.pipeline import delete_backups, run_pipeline, verify_files
from src.scanner import scan_folder
from src.test_worker import test_video, test_image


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


def _fmt_size(nbytes: int) -> str:
    """Format bytes as human-readable string."""
    if nbytes >= 1024 ** 3:
        return f"{nbytes / 1024 ** 3:.2f} GB"
    elif nbytes >= 1024 ** 2:
        return f"{nbytes / 1024 ** 2:.1f} MB"
    elif nbytes >= 1024:
        return f"{nbytes / 1024:.1f} KB"
    return f"{nbytes} B"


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
    current_signal = Signal(str)

    def __init__(self, items: list[FileItem], settings,
                 cancel_event, parent=None):
        super().__init__(parent)
        self._items = items
        self._settings = settings
        self._cancel_event = cancel_event

    def run(self) -> None:
        result = run_pipeline(
            self._items,
            self._settings,
            progress_cb=lambda done, total: self.progress_signal.emit(done, total),
            log_cb=lambda msg: self.log_signal.emit(msg),
            current_cb=lambda name: self.current_signal.emit(name),
            cancel_event=self._cancel_event,
        )
        self.result_signal.emit(result)


class _TestThread(QThread):
    """Runs the multi-level test compression off the GUI thread."""

    log_signal = Signal(str)
    done_signal = Signal()

    def __init__(self, src: Path, output_dir: Path, kind: str,
                 codec: str, strength: int, log_cb, parent=None):
        super().__init__(parent)
        self._src = src
        self._output_dir = output_dir
        self._kind = kind
        self._codec = codec
        self._strength = strength
        self._log_cb = log_cb

    def run(self) -> None:
        def _log(msg: str):
            self.log_signal.emit(msg)
            self._log_cb(msg)

        try:
            if self._kind == "video":
                test_video(self._src, self._output_dir, self._codec, _log)
            else:
                test_image(self._src, self._output_dir, self._strength, _log)
        except Exception as e:
            _log(f"ERROR: {e}")
        finally:
            self.done_signal.emit()


class MainWindow(QMainWindow):
    """Top-level window: drop area, file table, settings, compress, log."""

    def __init__(self, root: Path | None = None):
        super().__init__()
        self.setWindowTitle("Media Compressor")
        self.resize(900, 640)
        self._root = root or Path.cwd()
        self._worker: _WorkerThread | None = None
        self._test_worker: _TestThread | None = None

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

        # 3. Bottom: progress bar, status, buttons, log.
        self.progress_bar = QProgressBar()
        self.progress_bar.setValue(0)
        layout.addWidget(self.progress_bar)

        self.status_label = QLabel("")
        self.status_label.setStyleSheet("color: #888;")
        layout.addWidget(self.status_label)

        self.compress_button = QPushButton("Compress")
        self.compress_button.setEnabled(False)
        self.compress_button.clicked.connect(self._on_compress)

        self.cancel_button = QPushButton("Cancel")
        self.cancel_button.setEnabled(False)
        self.cancel_button.clicked.connect(self._on_cancel)

        self.test_button = QPushButton("Test levels")
        self.test_button.setEnabled(False)
        self.test_button.setToolTip("Compress selected file at multiple quality levels for comparison")
        self.test_button.clicked.connect(self._on_test)

        btn_row = QHBoxLayout()
        btn_row.addWidget(self.compress_button, 1)
        btn_row.addWidget(self.cancel_button, 1)
        btn_row.addWidget(self.test_button, 1)
        layout.addLayout(btn_row)

        self.log_view = LogView()
        self.log_view.setMaximumHeight(150)
        layout.addWidget(self.log_view)

    # -- slots ----------------------------------------------------------

    def _on_files_loaded(self, items: list[FileItem]) -> None:
        # Apply type / extension filters from settings.
        s = self.settings_panel.get_settings()
        if s.ext_filter:
            allowed = {
                e.strip().lower() for e in s.ext_filter.split(",") if e.strip()
            }
            items = [i for i in items if i.path.suffix.lower() in allowed]
        if not s.include_video:
            items = [i for i in items if i.kind != "video"]
        if not s.include_image:
            items = [i for i in items if i.kind != "image"]

        self.file_table.set_items(items)
        has_files = bool(items)
        self.compress_button.setEnabled(has_files)
        self.test_button.setEnabled(has_files)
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

        self._compress_start = time.monotonic()
        self._cancel_event = threading.Event()
        self.compress_button.setEnabled(False)
        self.test_button.setEnabled(False)
        self.cancel_button.setEnabled(True)
        self.progress_bar.setValue(0)
        self.status_label.setText("準備中…")
        self._worker = _WorkerThread(items, settings, self._cancel_event, self)
        self._worker.progress_signal.connect(self._on_progress)
        self._worker.log_signal.connect(self.log_view.append_log)
        self._worker.current_signal.connect(self._on_current)
        self._worker.result_signal.connect(self._on_done)
        self._worker.finished.connect(self._worker.deleteLater)
        self._worker.start()

    def _on_cancel(self) -> None:
        if self._cancel_event is not None:
            self._cancel_event.set()
            self.cancel_button.setEnabled(False)
            self.status_label.setText("取消中… (等待進行中的檔案完成)")

    def _on_current(self, name: str) -> None:
        self.status_label.setText(f"處理中: {name}")

    def _on_progress(self, done: int, total: int) -> None:
        self.progress_bar.setMaximum(total)
        self.progress_bar.setValue(done)
        elapsed = time.monotonic() - self._compress_start
        if done > 0:
            speed = done / elapsed if elapsed > 0 else 0
            remaining = (total - done) / speed if speed > 0 else 0
            self.status_label.setText(
                f"{done}/{total}  ({done * 100 // total}%)  "
                f"{speed:.1f} 檔/秒  剩餘約 {remaining:.0f} 秒"
            )

    def _on_done(self, result: dict) -> None:
        self.compress_button.setEnabled(True)
        self.test_button.setEnabled(True)
        self.cancel_button.setEnabled(False)
        elapsed = result.get("elapsed", 0)

        # File verification: count at start vs. count at end. If files are
        # missing, list them and let the user decide about the backups:
        # OK = delete backups, KEEP = keep them (for restoring).
        items = self.file_table.get_items()
        v = verify_files(items)
        if v["missing"]:
            miss_lines = [
                f"檔案驗證失敗：開始 {v['start']} 個檔案，結束 {v['end']} 個檔案。",
                "缺少的檔案：",
            ]
            miss_lines.extend(f"  {p}" for p in v["missing"])
            box = QMessageBox(self)
            box.setWindowTitle("檔案驗證")
            box.setText("\n".join(miss_lines))
            ok_btn = box.addButton(
                "OK (刪除備份)", QMessageBox.ButtonRole.AcceptRole)
            keep_btn = box.addButton(
                "KEEP (保留備份)", QMessageBox.ButtonRole.RejectRole)
            box.exec()
            if box.clickedButton() == ok_btn:
                delete_backups(items)

        lines = [
            f"成功: {result['success']}  "
            f"跳過: {result.get('skipped', 0)}  "
            f"取消: {result.get('cancelled', 0)}  "
            f"失敗: {result['failed']}"
        ]
        if elapsed > 0:
            lines.append(f"耗時: {elapsed:.1f} 秒")
        # Saved space (total)
        saved = result.get("saved_bytes", 0)
        if saved > 0:
            lines.append(f"節省空間: {_fmt_size(saved)}")
        # Per-format savings (mp4 省多少 / png 省多少 …)
        saved_by_ext = result.get("saved_by_ext", [])
        if saved_by_ext:
            lines.append("")
            lines.append("各格式節省:")
            for s in saved_by_ext:
                lines.append(f"  {s['ext']:<6} {_fmt_size(s['saved'])}")
        if v["missing"]:
            lines.append(f"檔案驗證: {v['end']}/{v['start']} 失敗 "
                         f"(缺 {len(v['missing'])} 個)")
        else:
            lines.append(f"檔案驗證: {v['start']}/{v['start']} 通過")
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

    def _on_test(self) -> None:
        """Compress the first selected file at multiple quality levels."""
        items = self.file_table.get_items()
        if not items:
            return
        # Pick the first video or image item
        target = None
        for item in items:
            if item.kind in ("video", "image"):
                target = item
                break
        if target is None:
            QMessageBox.warning(self, "No media", "No video or image file selected.")
            return

        if target.kind == "video" and find_ffmpeg() is None:
            QMessageBox.critical(self, "ffmpeg not found",
                                 "Please install ffmpeg and add to PATH.")
            return

        output_dir = target.path.parent / "__test_output__"
        output_dir.mkdir(exist_ok=True)

        self.test_button.setEnabled(False)
        self.log_view.append_log(f"=== TEST: {target.path.name} ===")

        if target.kind == "video":
            codec = self.settings_panel.video_codec_combo.currentData()
            self._test_worker = _TestThread(target.path, output_dir, "video",
                                            codec, 0, self.log_view.append_log, self)
        else:
            # Pass the current PNG lossy strength so the test covers it.
            strength = self.settings_panel.png_lossy_strength_spin.value()
            self._test_worker = _TestThread(target.path, output_dir, "image", "",
                                            strength, self.log_view.append_log, self)
        self._test_worker.done_signal.connect(self._on_test_done)
        self._test_worker.start()

    def _on_test_done(self) -> None:
        self.test_button.setEnabled(True)
        self._test_worker = None