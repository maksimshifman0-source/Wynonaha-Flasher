"""One gesture owner: a drag must never activate the row beneath it."""

from time import monotonic
from PySide6.QtCore import QEvent, Qt, Signal
from PySide6.QtWidgets import QListWidget, QScroller, QScrollerProperties


class TouchList(QListWidget):
    tapped = Signal(object, bool)

    def __init__(self):
        super().__init__()
        view = self.viewport()
        # The legacy global QScroller patch also registers on this list. Avoid
        # mouse synthesis from the recognizer after it finishes scrolling.
        QScroller.ungrabGesture(view)
        view.setAttribute(Qt.WA_AcceptTouchEvents)
        self.scroller = QScroller.scroller(view)
        props = self.scroller.scrollerProperties()
        metric = QScrollerProperties.ScrollMetric
        props.setScrollMetric(metric.DragStartDistance, 0.0014)
        props.setScrollMetric(metric.MaximumVelocity, 0.55)
        props.setScrollMetric(metric.DecelerationFactor, 0.32)
        props.setScrollMetric(
            metric.VerticalOvershootPolicy, QScrollerProperties.OvershootAlwaysOff
        )
        self.scroller.setScrollerProperties(props)
        self.origin = None
        self.touch = False

    def begin(self, pos):
        self.drag = self.scroller.state() != QScroller.Inactive
        self.origin = pos
        self.started = monotonic()
        self.start_item = self.itemAt(pos.toPoint())
        self.start_value = self.verticalScrollBar().value()
        self.scroller.handleInput(QScroller.InputPress, pos, int(monotonic() * 1000))

    def move(self, pos):
        if self.origin is None:
            return
        if (pos - self.origin).manhattanLength() > 7:
            self.drag = True
        if self.drag:
            self.scroller.handleInput(QScroller.InputMove, pos, int(monotonic() * 1000))

    def end(self, pos):
        if self.origin is None:
            return
        self.move(pos)
        self.scroller.handleInput(QScroller.InputRelease, pos, int(monotonic() * 1000))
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
