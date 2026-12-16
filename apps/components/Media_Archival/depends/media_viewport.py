#!/usr/bin/env python3
#this belongs in apps/components/Media_Archival/depends/media_viewport.py - Version: 2
# X-Seti - December16 2026 - Media Archival Workshop - Video frame viewport

"""
Viewport - source and encoded frame in one view, with a drag divider to compare.
"""

##class MediaViewport: -
# clear
# fit
# _frame_rect
# __init__
# mouseDoubleClickEvent
# mouseMoveEvent
# mousePressEvent
# mouseReleaseEvent
# _on_divider
# paintEvent
# set_frame
# set_view
# wheelEvent
# zoom

from PyQt6.QtCore import QPointF, QRectF, Qt
from PyQt6.QtGui import QPainter, QPalette, QPen
from PyQt6.QtWidgets import QSizePolicy, QWidget


class MediaViewport(QWidget): #vers 1
    """view: source | output | compare. Wheel zooms, drag pans, divider drags."""

    def __init__(self, parent=None): #vers 1
        super().__init__(parent)
        self.setMinimumSize(160, 120)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.setMouseTracking(True)
        self.view = "compare"
        self.message = "No file selected"
        self._frames = {"source": None, "output": None}
        self._zoom, self._pan, self._split = 1.0, QPointF(0, 0), 0.5
        self._drag = None

    def clear(self, message="No file selected"): #vers 1
        """Drop both frames."""
        self._frames = {"source": None, "output": None}
        self.message = message
        self.update()

    def set_frame(self, kind, image): #vers 1
        """Show a frame; kind is source or output."""
        self._frames[kind] = image
        self.update()

    def set_view(self, view): #vers 1
        self.view = view
        self.update()

    def fit(self): #vers 1
        """Whole frame in the window."""
        self._zoom, self._pan = 1.0, QPointF(0, 0)
        self.update()

    def zoom(self, factor): #vers 1
        self._zoom = min(16.0, max(0.25, self._zoom * factor))
        self.update()

    def _frame_rect(self) -> QRectF: #vers 1
        """Both frames share the source's place, so details line up."""
        image = self._frames["source"] or self._frames["output"]
        if image is None:
            return QRectF()
        scale = min(self.width() / image.width(), self.height() / image.height()) * self._zoom
        w, h = image.width() * scale, image.height() * scale
        return QRectF((self.width() - w) / 2 + self._pan.x(), (self.height() - h) / 2 + self._pan.y(), w, h)

    def paintEvent(self, event): #vers 1
        p = QPainter(self)
        pal = self.palette()
        p.fillRect(self.rect(), pal.color(QPalette.ColorRole.Base))
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        src, out = self._frames["source"], self._frames["output"]
        rect = self._frame_rect()
        p.setPen(pal.color(QPalette.ColorRole.Text))
        if rect.isEmpty():
            p.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter, self.message)
            return
        both = self.view == "compare" and src is not None and out is not None
        if not both:
            kind = "output" if self.view == "output" else "source"
            image = self._frames[kind]
            if image is None:
                p.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter,
                           "Not encoded yet" if kind == "output" else self.message)
                return
            p.drawImage(rect, image)
            labels = [(kind.capitalize(), Qt.AlignmentFlag.AlignLeft)]
        else:
            x = self._split * self.width()
            p.drawImage(rect, src)
            p.save()
            p.setClipRect(QRectF(x, 0, self.width() - x, self.height()))
            p.drawImage(rect, out)
            p.restore()
            p.setPen(QPen(pal.color(QPalette.ColorRole.Highlight), 2))
            p.drawLine(QPointF(x, 0), QPointF(x, self.height()))
            labels = [("Source", Qt.AlignmentFlag.AlignLeft), ("Output", Qt.AlignmentFlag.AlignRight)]
        for text, side in labels:
            box = p.fontMetrics().boundingRect(text).adjusted(-6, -3, 6, 3)
            box.moveTop(6)
            box.moveLeft(6) if side == Qt.AlignmentFlag.AlignLeft else box.moveRight(self.width() - 6)
            p.fillRect(box, pal.color(QPalette.ColorRole.Window))
            p.setPen(pal.color(QPalette.ColorRole.WindowText))
            p.drawText(box, Qt.AlignmentFlag.AlignCenter, text)

    def _on_divider(self, pos) -> bool: #vers 1
        return (self.view == "compare" and None not in self._frames.values()
                and abs(pos.x() - self._split * self.width()) < 8)

    def mousePressEvent(self, event): #vers 1
        if event.button() == Qt.MouseButton.LeftButton:
            pos = event.position()
            self._drag = ("split" if self._on_divider(pos) else "pan", pos)

    def mouseMoveEvent(self, event): #vers 1
        pos = event.position()
        if self._drag is None:
            self.setCursor(Qt.CursorShape.SplitHCursor if self._on_divider(pos)
                           else Qt.CursorShape.ArrowCursor)
            return
        kind, last = self._drag
        if kind == "split":
            self._split = min(1.0, max(0.0, pos.x() / max(1, self.width())))
        else:
            self._pan += pos - last
        self._drag = (kind, pos)
        self.update()

    def mouseReleaseEvent(self, event): #vers 1
        self._drag = None

    def mouseDoubleClickEvent(self, event): #vers 1
        self.fit()

    def wheelEvent(self, event): #vers 1
        if event.angleDelta().y():
            self.zoom(1.15 if event.angleDelta().y() > 0 else 1 / 1.15)
        event.accept()
