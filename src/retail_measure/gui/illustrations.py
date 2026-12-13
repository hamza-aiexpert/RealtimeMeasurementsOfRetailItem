"""Small vector pictures for the steps and tips, drawn so they stay sharp at any DPI."""

from __future__ import annotations

from kivy.graphics import Color, Ellipse, Line, PopMatrix, PushMatrix, Rectangle, RoundedRectangle
from kivy.graphics import Scale, Translate
from kivy.properties import OptionProperty, StringProperty
from kivy.uix.widget import Widget

from . import theme

# Drawings use a 160 x 100 canvas with the origin at the bottom left.
WIDTH, HEIGHT = 160, 100

TABLE = (0.86, 0.89, 0.93, 1)
DARK = (0.12, 0.16, 0.23, 1)
ITEM = (0.20, 0.40, 0.75, 1)
PAPER = (1, 1, 1, 1)
LAMP = (0.98, 0.76, 0.22, 1)


def _box(color, x, y, w, h, radius=3):
    Color(*color)
    RoundedRectangle(pos=(x, y), size=(w, h), radius=[radius])


def _line(color, *points, width=1.5):
    Color(*color)
    Line(points=points, width=width)


def _marker(x, y, size=28):
    _box(PAPER, x, y, size, size, 2)
    cell = size / 7
    Color(*DARK)
    Rectangle(pos=(x + cell, y + cell), size=(5 * cell, 5 * cell))
    Color(*PAPER)
    for column, row in ((2, 4), (3, 4), (4, 2), (2, 2)):
        Rectangle(pos=(x + column * cell, y + row * cell), size=(cell, cell))


def _table():
    _box(TABLE, 6, 6, 148, 88, 8)


def print_marker():
    _box(DARK, 34, 22, 92, 42, 7)
    _box(PAPER, 52, 54, 56, 34, 2)
    _box(PAPER, 48, 8, 64, 36, 2)
    _marker(64, 10, 32)
    Color(*theme.GOOD)
    Ellipse(pos=(112, 50), size=(7, 7))


def place():
    _table()
    _marker(22, 36)
    _box(ITEM, 70, 26, 62, 48, 5)


def read():
    _table()
    _box(ITEM, 34, 22, 74, 46, 5)
    _line(DARK, 34, 78, 108, 78)
    _line(DARK, 34, 73, 34, 83)
    _line(DARK, 108, 73, 108, 83)
    _line(DARK, 120, 22, 120, 68)
    _line(DARK, 115, 22, 125, 22)
    _line(DARK, 115, 68, 125, 68)


def above():
    _box(TABLE, 10, 10, 140, 14, 3)
    _box(ITEM, 72, 24, 50, 7, 2)
    _box(DARK, 36, 24, 24, 4, 1)
    _box(DARK, 64, 74, 32, 18, 5)
    _box(theme.PRIMARY, 74, 69, 12, 7, 2)
    _line(theme.PRIMARY, 78, 68, 38, 34, width=1)
    _line(theme.PRIMARY, 82, 68, 122, 34, width=1)


def steep():
    _box(TABLE, 10, 10, 140, 14, 3)
    _box(ITEM, 72, 24, 50, 7, 2)
    _box(DARK, 8, 36, 24, 18, 5)
    _box(theme.PRIMARY, 30, 40, 7, 10, 2)
    _line(theme.PRIMARY, 38, 47, 124, 34, width=1)
    _line(theme.PRIMARY, 38, 43, 70, 30, width=1)


def busy():
    _table()
    stripes = ((0.80, 0.55, 0.35, 1), (0.55, 0.70, 0.45, 1), (0.75, 0.50, 0.65, 1))
    for index in range(9):
        _box(stripes[index % 3], 12 + index * 15.5, 12, 9, 76, 2)
    _marker(22, 36)
    _box(ITEM, 70, 26, 62, 48, 5)


def cut_off():
    _table()
    _marker(22, 36)
    _box(ITEM, 92, 26, 62, 48, 5)
    Color(*theme.BAD)
    Line(rectangle=(12, 14, 124, 72), width=1.2, dash_offset=3, dash_length=5)


def level():
    _box(TABLE, 10, 10, 140, 14, 3)
    _box((0.75, 0.58, 0.38, 1), 26, 24, 40, 34, 2)
    _box(ITEM, 88, 24, 46, 34, 3)
    _box(DARK, 34, 58, 24, 4, 1)
    _line(theme.GOOD, 20, 64, 140, 64, width=1)


def light():
    _table()
    Color(*LAMP)
    Ellipse(pos=(66, 64), size=(28, 28))
    for end in ((48, 88), (52, 60), (112, 88), (108, 60)):
        _line(LAMP, 80, 78, *end)
    _marker(26, 18)
    _box(ITEM, 78, 14, 52, 38, 5)


def shadow():
    _table()
    _box((0.50, 0.55, 0.62, 1), 88, 12, 56, 44, 14)
    _marker(26, 30)
    _box(ITEM, 72, 30, 56, 42, 5)


DRAWINGS = {
    function.__name__: function
    for function in (print_marker, place, read, above, steep, busy, cut_off, level, light, shadow)
}


class Illustration(Widget):
    kind = StringProperty("place")
    verdict = OptionProperty("none", options=["none", "good", "bad"])

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.bind(pos=self._draw, size=self._draw, kind=self._draw, verdict=self._draw)
        self._draw()

    def _draw(self, *_):
        self.canvas.clear()
        scale = min(self.width / WIDTH, self.height / HEIGHT)
        if scale <= 0:
            return
        with self.canvas:
            PushMatrix()
            Translate(self.center_x - WIDTH * scale / 2, self.center_y - HEIGHT * scale / 2)
            Scale(scale, scale, 1)
            DRAWINGS[self.kind]()
            if self.verdict != "none":
                self._badge()
            PopMatrix()

    def _badge(self):
        good = self.verdict == "good"
        Color(*(theme.GOOD if good else theme.BAD))
        Ellipse(pos=(134, 74), size=(24, 24))
        if good:
            _line(theme.WHITE, 140, 86, 144, 81, 152, 91)
        else:
            _line(theme.WHITE, 141, 81, 151, 91)
            _line(theme.WHITE, 141, 91, 151, 81)
