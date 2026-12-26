"""One gesture owner: a drag must never activate the row beneath it."""

from time import monotonic
from PySide6.QtCore import QEvent, Qt, Signal, QPropertyAnimation, QEasingCurve
from PySide6.QtWidgets import QListWidget, QScroller


class TouchList(QListWidget):
    tapped = Signal(object, bool)

    def __init__(self):
        super().__init__()
        view = self.viewport()
        # The legacy global QScroller patch also registers on this list. Avoid
        # mouse synthesis from the recognizer after it finishes scrolling.
        QScroller.ungrabGesture(view)
        view.setAttribute(Qt.WA_AcceptTouchEvents)
        self.setVerticalScrollMode(QListWidget.ScrollPerPixel)
        self.scroller = QPropertyAnimation(self.verticalScrollBar(), b"value", self)
        self.scroller.setEasingCurve(QEasingCurve.OutQuad)
        self.origin = None
        self.touch = False

    def begin(self, pos):
        self.drag = self.scroller.state() == QPropertyAnimation.Running
        self.scroller.stop()
        self.origin = self.previous = pos
        self.started = self.last_move = monotonic()
        self.velocity = 0.0
        self.start_item = self.itemAt(pos.toPoint())
        self.start_value = self.verticalScrollBar().value()

    def move(self, pos):
        if self.origin is None:
            return
        if not self.drag and (pos - self.origin).manhattanLength() <= 7:
            return
        self.drag = True
        # Apply the finger displacement immediately. Never queue drag events
        # behind an old fling, even when direction changes mid-gesture.
        dy = self.previous.y() - pos.y()
        if not dy:
            return
        bar = self.verticalScrollBar()
        bar.setValue(round(bar.value() + dy))
        now = monotonic()
        speed = dy / max(0.008, now - self.last_move)
        if speed * self.velocity <= 0:
            self.velocity = speed
        else:
            self.velocity = 0.55 * speed + 0.45 * self.velocity
        self.previous = pos
        self.last_move = now

    def end(self, pos):
        if self.origin is None:
            return
        # Some Android drivers report a stale coordinate on release.
        if not self.drag:
            self.move(pos)
        if (
            self.drag
            and monotonic() - self.last_move < 0.08
            and abs(self.velocity) > 160
        ):
            bar = self.verticalScrollBar()
            v = max(-2600, min(2600, self.velocity))
            duration = min(390, round(abs(v) * 0.26))
            target = round(bar.value() + v * duration / 2000)
            self.scroller.setStartValue(bar.value())
            self.scroller.setEndValue(max(0, min(bar.maximum(), target)))
            self.scroller.setDuration(duration)
            self.scroller.start()
        self.origin = None
        item = self.itemAt(pos.toPoint())
        if (
            self.drag
            or monotonic() - self.started > 0.55
            or item is None
            or item is not self.start_item
            or self.start_value != self.verticalScrollBar().value()
        ):
            return
        self.setCurrentItem(item)
        star = (
            pos.x() < 48
            if self.isRightToLeft()
            else pos.x() > self.viewport().width() - 48
        )
        self.tapped.emit(item, star)

    def viewportEvent(self, event):
        kind = event.type()
        if kind == QEvent.Hide:
            self.scroller.stop()
            self.origin = None
            self.touch = False
        if kind in (
            QEvent.TouchBegin,
            QEvent.TouchUpdate,
            QEvent.TouchEnd,
            QEvent.TouchCancel,
        ):
            event.accept()
            if kind == QEvent.TouchCancel or len(event.points()) != 1:
                self.origin = None
                self.scroller.stop()
                self.touch = kind not in (QEvent.TouchCancel, QEvent.TouchEnd)
                return True
            pos = event.points()[0].position()
            if kind == QEvent.TouchBegin:
                self.touch = True
                self.begin(pos)
            elif kind == QEvent.TouchUpdate:
                self.move(pos)
            else:
                self.touch = False
                self.end(pos)
            return True
        return super().viewportEvent(event)

    def mousePressEvent(self, event):
        if not self.touch and event.button() == Qt.LeftButton:
            self.begin(event.position())

    def mouseMoveEvent(self, event):
        if not self.touch:
            self.move(event.position())

    def mouseReleaseEvent(self, event):
        if not self.touch and event.button() == Qt.LeftButton:
            self.end(event.position())
