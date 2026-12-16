#!/usr/bin/env python3
#this belongs in apps/components/Media_Archival/depends/media_win_func.py - Version: 2
# X-Seti - December16 2026 - Media Archival Workshop - Window functions

"""
Window - frameless move, corner resize, theme and fonts (COL Workshop layout).
"""

##class MediaWindowMixin: -
# _apply_theme
# closeEvent
# _get_icon_color
# _get_resize_corner
# _handle_corner_resize
# _launch_theme_settings
# mouseDoubleClickEvent
# mouseMoveEvent
# mousePressEvent
# mouseReleaseEvent
# paintEvent
# _refresh_icons
# _restore_window
# _show_about
# _toggle_maximize
# _update_cursor

from PyQt6.QtCore import QRect, Qt
from PyQt6.QtWidgets import QApplication, QMessageBox

from apps.app_info import App_auth, App_desc, App_name, get_full_build
from apps.methods.corner_handles import paint_corner_handles
from apps.methods.imgfactory_svg_icons import SVGIconFactory
from apps.utils.app_settings_system import SettingsDialog, apply_panel_effects

_MIN_W, _MIN_H = 800, 600


class MediaWindowMixin: #vers 1
    """Window chrome handlers."""

    def _apply_theme(self): #vers 1
        """App Settings System theme for the whole app."""
        QApplication.instance().setStyleSheet(self.app_settings.get_stylesheet())
        self.setStyleSheet("")
        apply_panel_effects(self, self.app_settings)

    def _get_icon_color(self) -> str: #vers 1
        """Theme text colour."""
        return self.app_settings.get_theme_colors()["text_primary"]

    def _refresh_icons(self): #vers 1
        """Redraw every icon after a theme change."""
        SVGIconFactory.clear_cache()
        SVGIconFactory.set_theme_color(self._get_icon_color())
        self._refresh_titlebar_icons()
        self._recolour_dock_icons()
        self._apply_custom_icons()
        for button, icon in self._panel_buttons:
            button.setIcon(getattr(SVGIconFactory, icon)(16, self._get_icon_color()))

    def _launch_theme_settings(self): #vers 1
        """Open App Settings System."""
        dialog = SettingsDialog(self.app_settings, self)
        dialog.themeChanged.connect(lambda _theme: self._apply_theme())
        if dialog.exec():
            self._apply_theme()
            self._refresh_icons()

    def _show_about(self): #vers 1
        """Name, build and description."""
        QMessageBox.information(self, f"About {App_name}",
                                f"{App_name}   {get_full_build()}\n\n{App_desc}\n\n{App_auth}")

    def _restore_window(self): #vers 1
        """Saved geometry, only when it is on a screen."""
        saved = self.config.get("window")
        if len(saved) == 4:
            rect = QRect(*saved)
            if any(s.availableGeometry().intersects(rect) for s in QApplication.screens()):
                self.setGeometry(rect)

    def paintEvent(self, event): #vers 1
        super().paintEvent(event)
        paint_corner_handles(self)

    def _toggle_maximize(self): #vers 1
        self.showNormal() if self.isMaximized() else self.showMaximized()

    def _get_resize_corner(self, pos): #vers 1
        """Corner name under the mouse, or None."""
        s, w, h = self.corner_size, self.width(), self.height()
        row = "top" if pos.y() < s else "bottom" if pos.y() > h - s else ""
        col = "left" if pos.x() < s else "right" if pos.x() > w - s else ""
        return f"{row}-{col}" if row and col else None

    def _update_cursor(self, corner): #vers 1
        shapes = {"top-left": Qt.CursorShape.SizeFDiagCursor, "bottom-right": Qt.CursorShape.SizeFDiagCursor,
                  "top-right": Qt.CursorShape.SizeBDiagCursor, "bottom-left": Qt.CursorShape.SizeBDiagCursor}
        self.setCursor(shapes.get(corner, Qt.CursorShape.ArrowCursor))

    def mousePressEvent(self, event): #vers 1
        """Corner resize first, then titlebar move."""
        if event.button() != Qt.MouseButton.LeftButton:
            super().mousePressEvent(event)
            return
        self.resize_corner = self._get_resize_corner(event.pos())
        if self.resize_corner:
            self.drag_position = event.globalPosition().toPoint()
            self.initial_geometry = self.geometry()
        elif self.titlebar.geometry().contains(event.pos()) and self.windowHandle():
            self.windowHandle().startSystemMove()
        event.accept()

    def mouseMoveEvent(self, event): #vers 1
        if event.buttons() == Qt.MouseButton.LeftButton and self.resize_corner:
            self._handle_corner_resize(event.globalPosition().toPoint())
            event.accept()
            return
        corner = self._get_resize_corner(event.pos())
        if corner != self.hover_corner:
            self.hover_corner = corner
            self.update()
        self._update_cursor(corner)
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event): #vers 1
        self.resize_corner = None
        self.setCursor(Qt.CursorShape.ArrowCursor)
        super().mouseReleaseEvent(event)

    def mouseDoubleClickEvent(self, event): #vers 1
        """Titlebar double-click: maximise or restore."""
        if self.titlebar.geometry().contains(event.pos()):
            self._toggle_maximize()
        super().mouseDoubleClickEvent(event)

    def _handle_corner_resize(self, global_pos): #vers 1
        """Move the dragged corner, keeping the minimum size."""
        d, g = global_pos - self.drag_position, QRect(self.initial_geometry)
        if "left" in self.resize_corner:
            g.setLeft(min(g.left() + d.x(), g.right() - _MIN_W))
        else:
            g.setRight(max(g.right() + d.x(), g.left() + _MIN_W))
        if "top" in self.resize_corner:
            g.setTop(min(g.top() + d.y(), g.bottom() - _MIN_H))
        else:
            g.setBottom(max(g.bottom() + d.y(), g.top() + _MIN_H))
        self.setGeometry(g)

    def closeEvent(self, event): #vers 1
        """Ask during an encode, then stop every thread."""
        if self._job_running():
            reply = QMessageBox.question(self, App_name,
                                         "An encode is running. Stop it and close?\nIt stays in the queue.")
            if reply != QMessageBox.StandardButton.Yes:
                event.ignore()
                return
        if not self.isMaximized():
            g = self.geometry()
            self.config.set(window=[g.x(), g.y(), g.width(), g.height()])
        self._stop_threads()
        self.window_closed.emit()
        self.workshop_closed.emit()
        self.db.close()
        event.accept()
