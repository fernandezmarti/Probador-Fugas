"""Escena de espera sin dependencias del ensayo."""
from math import pi, sin
from random import Random

from PyQt5.QtCore import QElapsedTimer, QPointF, Qt, QTimer
from PyQt5.QtGui import (
    QColor, QHideEvent, QLinearGradient, QPainter, QPaintEvent, QPen,
    QPixmap, QPolygonF, QShowEvent,
)
from PyQt5.QtWidgets import QWidget


def oval(p: QPainter, color: str, x: float, y: float, a: float, b: float) -> None:
    p.setBrush(QColor(color))
    p.drawEllipse(QPointF(x, y), a, b)


def patch(p: QPainter, color: str, *points: tuple) -> None:
    p.setBrush(QColor(color))
    p.drawPolygon(QPolygonF([QPointF(*pt) for pt in points]))


def landscape(w: int, h: int) -> QPixmap:
    sky = QPixmap(w, h)
    p = QPainter(sky)
    p.setRenderHint(QPainter.Antialiasing)
    p.scale(w / 960, h / 300)
    p.setPen(Qt.NoPen)
    gradient = QLinearGradient(0, 0, 0, 235)
    for stop, color in [(0, "#101d48"), (.52, "#25618a"), (1, "#65e1d8")]:
        gradient.setColorAt(stop, QColor(color))
    p.fillRect(0, 0, 960, 300, gradient)
    rng = Random(4)
    for _ in range(110):
        oval(p, "#a9deff", rng.randrange(960), rng.randrange(160), 1, 1)
    for radius in (53, 43, 34):
        oval(p, "#19fffddd", 827, 70, radius, radius)
    oval(p, "#fff6ce", 827, 70, 28, 28)
    for x, y, width in [(25, 74, 170), (292, 105, 158), (439, 55, 177),
                        (600, 88, 139), (942, 115, 140)]:
        patch(p, "#4282ae", (x-width, 221), (x, y), (x+width, 221))
        patch(p, "#255583", (x-22, 221), (x, y), (x+width, 221))
        patch(p, "#b3e1f6", (x-width*.38, y+(221-y)*.38), (x, y),
              (x+width*.42, y+(221-y)*.42), (x+13, y+26), (x-4, y+40), (x-14, y+28))
    p.fillRect(0, 210, 960, 90, QColor("#17557e"))
    for _ in range(55):
        oval(p, "#528cb8", rng.randrange(960), rng.randrange(212, 300), rng.randrange(5, 28), 1)
    patch(p, "#60bedd", (0, 200), (610, 222), (591, 281), (501, 300), (0, 300))
    patch(p, "#a0e8f6", (0, 203), (536, 224), (515, 292), (0, 300))
    patch(p, "#e3f8ff", (0, 165), (295, 183), (572, 210), (611, 222),
          (600, 233), (492, 239), (0, 221))
    oval(p, "#99d6ee", 126, 193, 110, 13)
    # Dome and a warm tunnel facing the ice shelf.
    p.save()
    p.setClipRect(20, 102, 180, 91)
    oval(p, "#c7e8fc", 110, 190, 85, 84)
    p.save()
    p.setClipRect(20, 102, 180, 90)
    p.setPen(QPen(QColor("#82bad9"), 2))
    for i, half in enumerate((53, 72, 81, 85)):
        y = 125 + i*18
        p.drawLine(110-half, y, 110+half, y)
        for x in range(110-half+17+(i%2)*13, 110+half-7, 33):
            p.drawLine(x, y, x, y+18)
    p.restore()
    p.restore()
    for x, radius, color in [(155, 35, "#92c7e8"), (170, 35, "#f5fcff"),
                             (170, 25, "#ffac53")]:
        oval(p, color, x, 165, radius, radius)
        p.fillRect(x-radius, 165, radius*2, 36, QColor(color))
    oval(p, "#ffdf89", 173, 198, 22, 3)
    p.end()
    return sky


def penguin(p: QPainter, t: float) -> None:
    slide = min(1., max(0., (t-1.5)/.5))
    launch = max(0., (t-4.5)/.9)
    x = 170 + min(t, 1.5)*46 + 361*(max(0., t-1.5)/3)**1.6
    if launch:
        x = 600 + 130*launch
    floor = 199 + (x-170)*.058
    if not launch:
        oval(p, "#604a91ba", x, floor, 16+slide*12, 3)
    p.save()
    p.translate(x, floor-27+10*slide-50*4*launch*(1-launch)-9*launch)
    size = min(1., t*3)
    p.scale(size, size)
    p.rotate(82*slide + (1-slide)*9*sin(t*15) - 25*sin(pi*launch))
    for i in (-1, 1):
        oval(p, "#ff982e", i*8, 24+i*3*sin(t*15)*(1-slide), 9, 4)
    oval(p, "#0c2038", 0, 1, 18, 26)
    oval(p, "#fffaf0", 4, 5, 13, 19)
    oval(p, "#0c2038", 1, -16, 17, 16)
    oval(p, "white", 7, -16, 10, 10)
    oval(p, "#101b30", 10, -18, 3, 4)
    oval(p, "white", 11, -19, 1, 1)
    patch(p, "#ffad36", (15, -16), (28, -12), (15, -9))
    patch(p, "#ef4764", (-9, -8), (-34, -9+4*sin(12*t)), (-30, 0), (-7, -3))
    oval(p, "#ff5062", 0, -5, 18, 4)
    oval(p, "#233956", -10, 7, 7, 13)
    p.restore()


def orca(p: QPainter, t: float) -> None:
    u = (t-4.85)/1.25
    if not 0 < u < 1:
        return
    p.save()
    p.setClipRect(620, 0, 235, 266)
    p.translate(730, 355-128*4*u*(1-u))
    ink = "#091b32"
    for side in (-1, 1):
        patch(p, ink, (side*30, 42), (side*86, 84), (side*35, 75))
    oval(p, ink, 0, 60, 51, 114)
    oval(p, "#e4f7fa", 6, 92, 31, 75)
    gap = min(1., max(0., (5.45-t)*12))
    if gap:
        oval(p, "#541f42", 0, -23, 40*gap, 38)
        oval(p, "#fa7484", 0, -7, 25*gap, 12)
    for side in (-1, 1):
        oval(p, ink, side*(19+24*gap), -21, 25, 40)
        oval(p, "white", side*35, 8, 10, 5)
        oval(p, "white", side*31, -4, 2, 2)
    p.restore()


class PolarScene(QWidget):
    """Animate only while the waiting panel is on screen."""

    def __init__(self) -> None:
        super().__init__()
        self.clock = QElapsedTimer()
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.update)
        self.background = QPixmap()

    def showEvent(self, event: QShowEvent) -> None:
        super().showEvent(event)
        self.clock.start()
        self.timer.start(50)

    def hideEvent(self, event: QHideEvent) -> None:
        self.timer.stop()
        super().hideEvent(event)

    def paintEvent(self, event: QPaintEvent) -> None:
        if self.background.size() != self.size():
            self.background = landscape(self.width(), self.height())
        p = QPainter(self)
        p.drawPixmap(0, 0, self.background)
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(Qt.NoPen)
        p.scale(self.width()/960, self.height()/300)
        t = self.clock.elapsed() % 8000 / 1000
        orca(p, t)
        if t < 5.4:
            penguin(p, t)
        for start in (5.02, 5.78):
            u = (t-start)/.88
            if 0 < u < 1:
                for i in range(18):
                    x = 730 + (-1)**i*(42 + u*(30+i*5))
                    y = 264 - (36+i%5*14)*4*u*(1-u)
                    oval(p, "#b0f6ff", x, y, 4*(1-u), 8*(1-u))
                oval(p, "#90d8ef", 730, 266, 82*u, 6*(1-u))
        for i in range(42):
            oval(p, "#baffffff", (i*173+8*sin(t*pi/2+i))%960,
                 (i*67+37.5*t)%300, 1.7, 1.7)
        p.end()
