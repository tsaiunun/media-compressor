"""Settings panel: all compression options as a PySide6 form widget."""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QFrame,
    QHBoxLayout,
    QLabel,
    QSpinBox,
    QSlider,
    QFormLayout,
    QWidget,
)

from src.models import Settings

VIDEO_CODECS = [
    ("NVENC H.264", "h264_nvenc"),
    ("NVENC HEVC", "hevc_nvenc"),
    ("NVENC AV1", "av1_nvenc"),
    ("x264 (CPU)", "libx264"),
    ("x265 (CPU)", "libx265"),
    ("SVT-AV1 (CPU)", "libsvtav1"),
]

CONTAINERS = [
    ("Keep original", "keep"),
    ("MP4", "mp4"),
    ("MOV", "mov"),
    ("MKV", "mkv"),
]

QUALITY_PRESETS = [
    ("High", "high"),
    ("Balanced", "balanced"),
    ("Smallest", "smallest"),
]

IMAGE_OUTPUTS = [
    ("Keep original", "keep"),
    ("PNG", "png"),
    ("JPG", "jpg"),
]


def _section_header(text: str) -> QWidget:
    """A horizontal rule with a section label, spanning the full form width."""
    frame = QFrame()
    frame.setFrameShape(QFrame.HLine)
    frame.setFrameShadow(QFrame.Sunken)
    layout = QHBoxLayout(frame)
    layout.setContentsMargins(0, 0, 0, 0)
    label = QLabel(text)
    layout.addWidget(label)
    return frame


class SettingsPanel(QWidget):
    """Form of all compression settings; get_settings() reads current values."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)

        self.video_codec_combo = QComboBox()
        for label, value in VIDEO_CODECS:
            self.video_codec_combo.addItem(label, value)
        self.video_codec_combo.setCurrentIndex(0)

        self.container_combo = QComboBox()
        for label, value in CONTAINERS:
            self.container_combo.addItem(label, value)
        self.container_combo.setCurrentIndex(0)

        self.quality_combo = QComboBox()
        for label, value in QUALITY_PRESETS:
            self.quality_combo.addItem(label, value)
        self.quality_combo.setCurrentIndex(1)  # "Balanced"

        self.image_out_combo = QComboBox()
        for label, value in IMAGE_OUTPUTS:
            self.image_out_combo.addItem(label, value)
        self.image_out_combo.setCurrentIndex(0)

        self.image_quality_slider = QSlider(Qt.Horizontal)
        self.image_quality_slider.setRange(1, 100)
        self.image_quality_slider.setValue(85)
        self.image_quality_label = QLabel("85")
        slider_row = QWidget()
        slider_layout = QHBoxLayout(slider_row)
        slider_layout.setContentsMargins(0, 0, 0, 0)
        slider_layout.addWidget(self.image_quality_slider, 1)
        slider_layout.addWidget(self.image_quality_label)
        self.image_quality_slider.valueChanged.connect(
            lambda v: self.image_quality_label.setText(str(v))
        )

        self.video_workers_spin = QSpinBox()
        self.video_workers_spin.setRange(1, 8)
        self.video_workers_spin.setValue(3)

        self.image_workers_spin = QSpinBox()
        self.image_workers_spin.setRange(1, 32)
        self.image_workers_spin.setValue(16)

        self.backup_check = QCheckBox("Backup originals to __backup__/")
        self.backup_check.setChecked(True)

        self.recursive_check = QCheckBox("Scan subdirectories")
        self.recursive_check.setChecked(True)

        form = QFormLayout(self)
        form.addRow(_section_header("Video"))
        form.addRow("Video codec", self.video_codec_combo)
        form.addRow("Container", self.container_combo)
        form.addRow("Quality preset", self.quality_combo)
        form.addRow(_section_header("Image"))
        form.addRow("Image output", self.image_out_combo)
        form.addRow("Image quality", slider_row)
        form.addRow("Video workers", self.video_workers_spin)
        form.addRow("Image workers", self.image_workers_spin)
        form.addRow(self.backup_check)
        form.addRow(self.recursive_check)

    def get_settings(self) -> Settings:
        return Settings(
            video_codec=self.video_codec_combo.currentData(),
            container=self.container_combo.currentData(),
            quality=self.quality_combo.currentData(),
            image_out=self.image_out_combo.currentData(),
            image_quality=self.image_quality_slider.value(),
            video_workers=self.video_workers_spin.value(),
            image_workers=self.image_workers_spin.value(),
            backup=self.backup_check.isChecked(),
            recursive=self.recursive_check.isChecked(),
        )