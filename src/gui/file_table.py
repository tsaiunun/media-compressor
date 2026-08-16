"""FileTable: a QTableWidget that displays and tracks FileItems."""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtGui import QBrush, QColor
from PySide6.QtWidgets import QTableWidget, QTableWidgetItem

from src.models import FileItem

# Status -> foreground color mapping. "pending" uses the default palette.
_STATUS_COLORS = {
    "processing": QColor(Qt.GlobalColor.blue),
    "done": QColor(Qt.GlobalColor.green),
    "failed": QColor(Qt.GlobalColor.red),
}


class FileTable(QTableWidget):
    """Table with columns Name | Type | Size | Status for FileItems."""

    HEADERS = ["Name", "Type", "Size", "Status"]

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setColumnCount(len(self.HEADERS))
        self.setHorizontalHeaderLabels(self.HEADERS)
        self.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)

    def set_items(self, items: list[FileItem]) -> None:
        """Clear the table and populate rows from ``items``."""
        self.setRowCount(len(items))
        for row, item in enumerate(items):
            name_item = QTableWidgetItem(item.path.name)
            name_item.setData(Qt.ItemDataRole.UserRole, item)
            self.setItem(row, 0, name_item)
            self.setItem(row, 1, QTableWidgetItem(item.kind))
            self.setItem(row, 2, QTableWidgetItem(self._format_size(item.size)))
            self.setItem(row, 3, QTableWidgetItem(item.status))
            self._apply_status_color(row, item.status)

    def update_status(self, row: int, status: str) -> None:
        """Update the status cell text and foreground color for ``row``."""
        cell = self.item(row, 3)
        if cell is not None:
            cell.setText(status)
        self._apply_status_color(row, status)

    def get_items(self) -> list[FileItem]:
        """Return the list of FileItems stored in the first cell of each row."""
        items: list[FileItem] = []
        for row in range(self.rowCount()):
            cell = self.item(row, 0)
            if cell is None:
                continue
            item = cell.data(Qt.ItemDataRole.UserRole)
            if isinstance(item, FileItem):
                items.append(item)
        return items

    def _apply_status_color(self, row: int, status: str) -> None:
        """Apply the status foreground color to every cell in ``row``."""
        color = _STATUS_COLORS.get(status)
        for col in range(self.columnCount()):
            cell = self.item(row, col)
            if cell is None:
                continue
            if color is None:
                cell.setForeground(QBrush())  # reset to default
            else:
                cell.setForeground(QBrush(color))

    @staticmethod
    def _format_size(nbytes: int) -> str:
        """Format a byte count as a human-readable string."""
        if nbytes < 1024:
            return f"{nbytes} B"
        if nbytes < 1024**2:
            return f"{nbytes / 1024:.1f} KB"
        if nbytes < 1024**3:
            return f"{nbytes / 1024**2:.1f} MB"
        return f"{nbytes / 1024**3:.1f} GB"