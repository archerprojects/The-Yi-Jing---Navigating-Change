"""
The YiJing — Navigating Change
dice_animation.py — Dice-casting panel (two four-sided dice; the line derived
                    from the roll), laid out exactly like the coin cast panel:
                    the dice row on top, the hexagram building below in the same
                    grid, the intro text full width, then Cast Line / Cast All.

Imported lazily by cast.py. Never imported at module level.

The roll is authoritative. On each cast the two faces are drawn ONCE through
dice.roll_line (honouring any Factor-Weighting odds), the line value is derived
from them, and the dice shown spin and settle on exactly those faces — what is
seen is what was cast. The per-line detail carried to the journal is the two
faces [d1, d2]; the line and cell replay from them.

_paint_die is the one place a die is rendered — a solid honey-hardwood four-sided
pyramid with rounded edges and engraved pips. DieWidget spins it (rotation plus a
face tumble) during a roll, then settles it on the drawn face.

Version 1.4.0 — Thursday 31 December 2026
GNU GPL v3
"""

import math
import random
import time

from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QGridLayout, QLabel, QPushButton,
    QSizePolicy,
)
from PySide6.QtCore import Qt, QTimer, Signal, QPointF, QRectF
from PySide6.QtGui import (
    QPainter, QColor, QPen, QBrush, QLinearGradient, QPolygonF, QPainterPath,
)

from dice import NUM_LINES

# ── Palette — hardwood (boxwood) tetrahedron ────────────────────────────────────
_C_WOOD_HL = QColor(0xE8, 0xC9, 0x8A)   # light face, lit top
_C_WOOD_L  = QColor(0xCF, 0xA8, 0x5F)   # light face, base
_C_WOOD_M  = QColor(0xD4, 0xB0, 0x6A)   # shaded face, top
_C_WOOD_D  = QColor(0xB0, 0x8A, 0x44)   # shaded face, base
_C_WOOD_GRAIN = QColor(0xA9, 0x7E, 0x3E)
_C_WOOD_RIDGE = QColor(0xA9, 0x84, 0x3F)
_C_DIE_ED  = QColor(0x6B, 0x4A, 0x22)   # dark wood edge
_C_PIP     = QColor(0x3E, 0x2A, 0x12)   # engraved pit
_C_PIP_HL  = QColor(0xF1, 0xDC, 0xA6)   # carved highlight
_C_STABLE  = QColor(0x51, 0x51, 0x50)
_C_MOVING  = QColor(0xCC, 0x22, 0x00)   # the changing lines, as the LineWidget

# name and colour per line value (bottom-to-top the hexagram is built)
_LINE_NAMES = {
    6: ("Old Yin — Moving",    _C_MOVING),
    7: ("Young Yang — Stable", _C_STABLE),
    8: ("Young Yin — Stable",  _C_STABLE),
    9: ("Old Yang — Moving",   _C_MOVING),
}

# pips per four-sided face — a tight central cluster, kept well inside the body
# so none reaches the pyramid's edges (box fractions 0..1)
_TRI_PIPS = {
    1: [(.50, .58)],
    2: [(.41, .55), (.59, .69)],
    3: [(.50, .52), (.41, .70), (.59, .70)],
    4: [(.41, .57), (.59, .57), (.41, .72), (.59, .72)],
}

# a few faint grain curves (box fractions): start, control, end
_GRAIN = [
    ((.22, .18), (.38, .45), (.30, .86)),
    ((.40, .12), (.50, .45), (.46, .86)),
    ((.62, .14), (.56, .48), (.70, .86)),
]

_NARRATION = {
    "rolling":   "Rolling…",
    "line_done": "Line {line} cast: {name}",
    "complete":  "All six lines cast. The hexagram is complete.",
}

_INFO = (
    "In ancient times the original method for casting relied on selecting a number "
    "of yarrow stalks from a pile to build the trigrams and finally the hexagrams. "
    "Here dice are used to build the hexagram. These cast with the exact odds of the "
    "yarrow method; two four-sided dice fall sixteen ways, split 1 : 5 : 7 : 3, so "
    "Old Yin (the rare moving yin) comes just 1 time in 16, exactly as the stalks "
    "yield. The roll is cast first and the line read from it. Cast a line to begin."
)


def _rounded_tri(a, b, c, rc):
    """A QPainterPath: triangle a, b, c (point tuples) with its three corners
    rounded off by radius rc — the worn-edge silhouette of the die."""
    pts = [a, b, c]
    def _u(p, q):
        dx, dy = q[0] - p[0], q[1] - p[1]
        d = math.hypot(dx, dy) or 1.0
        return dx / d, dy / d
    ins = []
    for i in range(3):
        v = pts[i]; prev = pts[(i - 1) % 3]; nxt = pts[(i + 1) % 3]
        upx, upy = _u(v, prev); unx, uny = _u(v, nxt)
        ins.append(((v[0] + rc * upx, v[1] + rc * upy),
                    (v[0] + rc * unx, v[1] + rc * uny), v))
    path = QPainterPath(QPointF(*ins[0][1]))
    for i in range(3):
        n = (i + 1) % 3
        path.lineTo(QPointF(*ins[n][0]))
        path.quadTo(QPointF(ins[n][2][0], ins[n][2][1]), QPointF(*ins[n][1]))
    path.closeSubpath()
    return path


def _paint_die(p, x, y, size, face):
    """Render one die showing `face`: a solid honey-hardwood pyramid with rounded
    edges, two shaded faces, faint grain and engraved pips spread across the face.
    No ground shadow — the caller draws that unrotated so it stays put in a spin."""
    apex = QPointF(x + size * 0.50, y + size * 0.07)
    bl   = QPointF(x + size * 0.06, y + size * 0.90)
    br   = QPointF(x + size * 0.94, y + size * 0.90)
    bc   = QPointF(x + size * 0.50, y + size * 0.90)
    path = _rounded_tri((apex.x(), apex.y()), (bl.x(), bl.y()),
                        (br.x(), br.y()), size * 0.09)

    # the two visible faces, shaded light (left) and dark (right), within the
    # rounded silhouette; then faint grain
    p.save()
    p.setClipPath(path)
    p.setPen(Qt.NoPen)
    lg = QLinearGradient(apex, QPointF(apex.x(), br.y()))
    lg.setColorAt(0, _C_WOOD_HL); lg.setColorAt(1, _C_WOOD_L)
    p.setBrush(QBrush(lg)); p.drawPolygon(QPolygonF([apex, bl, bc]))
    rg = QLinearGradient(apex, QPointF(apex.x(), br.y()))
    rg.setColorAt(0, _C_WOOD_M); rg.setColorAt(1, _C_WOOD_D)
    p.setBrush(QBrush(rg)); p.drawPolygon(QPolygonF([apex, bc, br]))
    grain = QColor(_C_WOOD_GRAIN); grain.setAlpha(80)
    p.setBrush(Qt.NoBrush); p.setPen(QPen(grain, 1))
    for (sx, sy), (cxk, cyk), (ex, ey) in _GRAIN:
        g = QPainterPath(QPointF(x + sx * size, y + sy * size))
        g.quadTo(QPointF(x + cxk * size, y + cyk * size),
                 QPointF(x + ex * size, y + ey * size))
        p.drawPath(g)
    p.restore()

    # softened central ridge, then the rounded worn edge
    p.setPen(QPen(_C_WOOD_RIDGE, 1))
    p.drawLine(QPointF(apex.x(), apex.y() + size * 0.14), bc)
    p.setPen(QPen(_C_DIE_ED, max(1.2, size * 0.022)))
    p.setBrush(Qt.NoBrush)
    p.drawPath(path)

    # engraved (concave) pips — a hole drilled into the wood: dark interior, the
    # upper rim in shadow, the lower rim catching light (lit from above). Reads as
    # sunk-in, not a raised bead.
    pr = size * 0.085
    for fx, fy in _TRI_PIPS.get(face, []):
        cx, cy = x + fx * size, y + fy * size
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(0x2b, 0x1d, 0x0d))            # the hole
        p.drawEllipse(QPointF(cx, cy), pr, pr)
        inset = pr * 0.24
        rin = QRectF(cx - pr + inset, cy - pr + inset, 2 * (pr - inset), 2 * (pr - inset))
        sh = QPen(QColor(0x12, 0x0b, 0x03), pr * 0.48)  # upper rim: inner shadow
        sh.setCapStyle(Qt.FlatCap)
        p.setPen(sh); p.setBrush(Qt.NoBrush)
        p.drawArc(rin, 40 * 16, 100 * 16)
        hl = QPen(QColor(0xDB, 0xC2, 0x88), pr * 0.34)  # lower rim: lit far wall
        hl.setCapStyle(Qt.FlatCap)
        p.setPen(hl)
        p.drawArc(rin, 225 * 16, 90 * 16)


class DieWidget(QWidget):
    """One four-sided pyramid die. At rest it sits upright on its face; during a
    roll it spins (rotation) and tumbles (the face flickers) until it settles."""

    _SIZE = 74

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedSize(self._SIZE, self._SIZE)
        self._face  = 1
        self._angle = 0.0

    def rest(self):
        self._face = 1; self._angle = 0.0; self.update()

    def set_face(self, face):
        """Settle on a face, upright."""
        self._face = face; self._angle = 0.0; self.update()

    def set_spin(self, face, angle):
        """A frame of the tumble: a flickering face at a rotation angle."""
        self._face = face; self._angle = angle; self.update()

    def paintEvent(self, _event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        w, h = self.width(), self.height()
        s = min(w, h) - 14

        # ground shadow stays put (drawn before the rotation)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(0, 0, 0, 20))
        p.drawEllipse(QPointF(w / 2, h - 7), s * 0.42, s * 0.07)

        p.save()
        p.translate(w / 2, h * 0.50)
        if self._angle:
            p.rotate(self._angle)
        _paint_die(p, -s / 2, -s / 2, s, self._face)
        p.restore()
        p.end()


class DicePanel(QWidget):
    """The dice cast panel, laid out like the coin cast panel: the two dice on the
    left with the intro/status and Cast buttons, the hexagram building on the right.
    Signals: line_cast(int, int, [d1, d2]) and cast_done()."""

    line_cast = Signal(int, int, list)      # (line_idx, value, [d1, d2])
    cast_done = Signal()

    _FRAMES = 26                             # spin frames before the dice settle

    def __init__(self, parent=None):
        super().__init__(parent)
        self._lines   = []                   # cast line values, bottom-to-top
        self._roll    = None                 # dice.roll_line result for the line in hand
        self._anim_frame = 0
        self._animating  = False
        self._cast_all_pending = []
        self.odds    = None                  # None: classical 1/5/7/3; else {6..9}
        self.context = None                  # the moment folded into each seed

        self._timer = QTimer(self)
        self._timer.timeout.connect(self._anim_step)
        self._gap_timer = QTimer(self)       # gap between lines in Cast All
        self._gap_timer.setSingleShot(True)
        self._gap_timer.timeout.connect(self._start_animation)
        self._build()

    # ── layout (identical structure to the coin cast panel) ──────────────────────
    def _build(self):
        from cast import LineWidget          # lazy: cast.py is already loaded

        vl = QVBoxLayout(self)
        vl.setContentsMargins(0, 0, 0, 0)
        vl.setSpacing(8)

        # Dice row — like the coin row: the casters at the top, to the left
        dice_row = QHBoxLayout()
        dice_row.setSpacing(10)
        self._dice = [DieWidget(), DieWidget()]
        for dw in self._dice:
            dice_row.addWidget(dw)
        dice_row.addStretch()
        vl.addLayout(dice_row)

        # Line results grid — the hexagram builds here, same place and size as coins
        grid = QGridLayout()
        grid.setSpacing(3)
        self._line_widgets = []
        self._line_labels  = []
        for i in range(NUM_LINES):
            display_row = NUM_LINES - 1 - i
            lbl = QLabel(f"Line {i + 1}")
            lbl.setStyleSheet("font-size:11px; color:#888888; background:transparent;")
            lbl.setFixedWidth(52)
            lw = LineWidget()
            grid.addWidget(lbl, display_row, 0)
            grid.addWidget(lw,  display_row, 1)
            self._line_widgets.append(lw)
            self._line_labels.append(lbl)
        vl.addLayout(grid)

        # Intro / status — full width, above the control bars. Ignored-width policy
        # so the long wrapped text takes the panel's width instead of dictating it
        # (otherwise its preferred width nearly doubles the panel vs the coin panel).
        self._status = QLabel(_INFO)
        self._status.setWordWrap(True)
        self._status.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        self._status.setStyleSheet("font-size:11px; color:#555555; background:transparent;")
        vl.addWidget(self._status)

        # Control bars — full width, like the coin buttons
        self._btn_line = QPushButton("Cast Line 1 of 6")
        self._btn_line.setStyleSheet(self._btn_style(True))
        self._btn_line.clicked.connect(self._cast_next_line)
        vl.addWidget(self._btn_line)

        self._btn_all = QPushButton("Cast All 6 Lines")
        self._btn_all.setStyleSheet(self._btn_style(False))
        self._btn_all.clicked.connect(self._cast_all)
        vl.addWidget(self._btn_all)

        vl.addStretch()

    def _btn_style(self, primary=True):
        if primary:
            return ("QPushButton{background:#515150;color:#fff;border:none;"
                    "border-radius:5px;padding:7px 14px;font-size:12px;font-weight:bold;}"
                    "QPushButton:hover{background:#3a3a39;}"
                    "QPushButton:disabled{background:#aaaaaa;}")
        return ("QPushButton{background:#eeeeec;color:#333;border:1px solid #c0c0bc;"
                "border-radius:5px;padding:7px 14px;font-size:12px;}"
                "QPushButton:hover{background:#dddddb;}"
                "QPushButton:disabled{color:#aaaaaa;}")

    # ── public API (as cast.py expects) ──────────────────────────────────────────
    def set_odds(self, odds):
        self.odds = odds

    def set_context(self, context):
        self.context = context

    def set_speed(self, ms):                 # kept for interface parity; no control shown
        pass

    def get_lines(self):
        return list(self._lines)

    def reset(self):
        self._timer.stop()
        self._gap_timer.stop()
        self._lines = []
        self._roll  = None
        self._animating = False
        self._cast_all_pending = []
        for dw in self._dice:
            dw.rest()
        for lw in self._line_widgets:
            lw.clear()
        for lbl in self._line_labels:
            lbl.setStyleSheet("font-size:11px; color:#888888; background:transparent;")
        self._btn_line.setText("Cast Line 1 of 6")
        self._btn_line.setVisible(True)
        self._btn_line.setEnabled(True)
        self._btn_all.setEnabled(True)
        self._status.setText(_INFO)

    # ── casting ──────────────────────────────────────────────────────────────────
    def _cast_next_line(self):
        if self._animating or len(self._lines) >= NUM_LINES:
            return
        self._btn_line.setEnabled(False)
        self._btn_all.setEnabled(False)
        self._start_animation()

    def _cast_all(self):
        if self._animating:
            return
        remaining = list(range(len(self._lines), NUM_LINES))
        if not remaining:
            return
        self._btn_line.setEnabled(False)
        self._btn_all.setEnabled(False)
        self._cast_all_pending = remaining[1:]
        self._start_animation()

    def _start_animation(self):
        import dice
        from cast import cast_seed
        from PySide6.QtGui import QCursor
        if len(self._lines) >= NUM_LINES:
            return
        self._status.setText(_NARRATION["rolling"])
        self._animating  = True
        self._anim_frame = 0
        pos  = QCursor.pos()
        seed = cast_seed(int(time.time() * 1000), pos.x(), pos.y(), self.context)
        # the one authoritative draw: faces, cell and line fixed now; the spin
        # that follows is purely cosmetic and never changes the result.
        self._roll = dice.roll_line(random.Random(seed), self.odds)
        self._timer.start(20)

    def _anim_step(self):
        f = self._anim_frame
        if f < self._FRAMES:
            t = f / self._FRAMES
            base = 360 * 3 * (1 - (1 - t) * (1 - t))     # ease-out, ~3 turns
            for k, dw in enumerate(self._dice):
                lead = (16 if k else -16) * (1 - t)      # the two dice a touch out of step
                dw.set_spin(random.randint(1, 4), base + lead)
            self._anim_frame += 1
        else:
            self._timer.stop()
            self._finish_line()

    def _finish_line(self):
        d1, d2 = self._roll["faces"]
        value  = self._roll["line"]
        self._dice[0].set_face(d1)
        self._dice[1].set_face(d2)

        idx = len(self._lines)
        self._lines.append(value)
        self._line_widgets[idx].set_value(value)

        lbl = self._line_labels[idx]
        if value in (6, 9):
            lbl.setStyleSheet("font-size:11px; color:#cc2200; font-weight:bold; background:transparent;")
        else:
            lbl.setStyleSheet("font-size:11px; color:#515150; background:transparent;")

        self._animating = False
        self.line_cast.emit(idx, value, [d1, d2])

        if len(self._lines) >= NUM_LINES:
            self._complete()
        elif self._cast_all_pending:
            self._cast_all_pending.pop(0)
            self._gap_timer.start(700)
        else:
            nn   = len(self._lines) + 1
            name = _LINE_NAMES.get(value, ("", None))[0]
            self._btn_line.setText(f"Cast Line {nn} of 6")
            self._btn_line.setEnabled(True)
            self._btn_all.setEnabled(True)
            self._status.setText(_NARRATION["line_done"].format(line=len(self._lines), name=name))

    def _complete(self):
        self._status.setText(_NARRATION["complete"])
        self._btn_line.setVisible(False)
        self._btn_all.setEnabled(False)
        self.cast_done.emit()
