"""
The YiJing — Navigating Change
dice.py — the cast by dice: an honest, reproducible stand-in for the yarrow
          stalks (no Qt; plain Python)

Version 1.4.0 — Thursday 31 December 2026
GNU GPL v3

Why dice. The yarrow-stalk animation draws the line first and then shows
divisions that do not actually produce it. Dice invert that order: the dice are
rolled first and the line is *derived* from them, so what is shown IS what was
cast — one authoritative calculation for the display, the result and the
journal, replayable from the saved faces.

The method. Two FOUR-SIDED dice give 16 equally likely ordered outcomes.
Numbered 0…15 (cell = (d1-1)·4 + (d2-1)), they are split into four bands, one
per line value, in ascending order:

    6  Old Yin    (moving, ⚋×)   1 cell   → 1/16
    7  Young Yang (stable, ⚊)    5 cells  → 5/16
    8  Young Yin  (stable, ⚋)    7 cells  → 7/16
    9  Old Yang   (moving, ⚊○)   3 cells  → 3/16

That is exactly the classical yarrow-stalk distribution (1 : 5 : 7 : 3 of 16)
reproduced with no approximation — sixteen outcomes for sixteen sixteenths.
Six rolls, bottom-to-top, make the hexagram. (Three coins, by contrast, give the
coarser 1 : 3 : 3 : 1 of 8 — the coin method keeps that.)

Weighting. With Factor Weighting on, an odds dict {6:p, 7:p, 8:p, 9:p} (summing
to 1, from weighting.compute) replaces the classical split. The 16 cells are
shared out to the four line values by the largest-remainder rule, so the bands
are whole cells that sum to 16 and track the requested odds to the nearest 1/16.
Classical odds give 1/5/7/3 exactly.

As in the coin cast, a seed changes *which* cast arises, never the odds.
"""
import random

LINE_VALUES = (6, 7, 8, 9)          # old yin, young yang, young yin, old yang — ascending
NUM_LINES   = 6                      # a hexagram
DICE  = 2                            # two dice
SIDES = 4                            # four-sided
CELLS = SIDES ** DICE                # 16 ordered outcomes

# The classical yarrow-stalk odds as whole cells of 16 — they sum to 16, so the
# classical cast needs no rounding.
CLASSICAL_CELLS = {6: 1, 7: 5, 8: 7, 9: 3}

MOVING = (6, 9)                      # the changing lines


def cell_of(d1, d2):
    """The outcome number 0…15 of an ordered roll (d1, d2), each die 1…4."""
    if not (1 <= d1 <= SIDES and 1 <= d2 <= SIDES):
        raise ValueError(f"die faces must be 1..{SIDES}: {(d1, d2)}")
    return (d1 - 1) * SIDES + (d2 - 1)


def line_bands(odds=None):
    """How many of the 16 cells each line value (6, 7, 8, 9) holds — a whole-number
    partition that sums to 16. With no odds, the classical 1/5/7/3. With an odds
    dict {6:p, 7:p, 8:p, 9:p}, the cells are shared by the largest-remainder rule
    to track those odds to the nearest 1/16."""
    if odds is None:
        return dict(CLASSICAL_CELLS)
    weights = {v: float(odds[v]) for v in LINE_VALUES}
    total = sum(weights.values())
    if total <= 0:
        raise ValueError(f"odds must be positive: {weights}")
    ideal = {v: CELLS * weights[v] / total for v in LINE_VALUES}
    bands = {v: int(ideal[v]) for v in LINE_VALUES}          # floor
    spare = CELLS - sum(bands.values())                      # cells still to give out
    # give the spare cells to the largest fractional remainders; ties by line value
    order = sorted(LINE_VALUES, key=lambda v: (-(ideal[v] - bands[v]), v))
    for v in order[:spare]:
        bands[v] += 1
    return bands


def line_for_cell(cell, bands):
    """The line value whose band holds this cell. Bands fill the cells in line
    order 6, 7, 8, 9 (ascending), so the mapping is fixed and auditable."""
    if not 0 <= cell < CELLS:
        raise ValueError(f"cell must be 0..{CELLS - 1}: {cell}")
    acc = 0
    for v in LINE_VALUES:
        acc += bands[v]
        if cell < acc:
            return v
    return LINE_VALUES[-1]                                    # unreachable: bands sum to 16


def roll_line(rng, odds=None):
    """Roll the dice once and derive one line. Returns the full, replayable
    detail: the two faces, the cell they make, and the derived line value."""
    bands = line_bands(odds)
    d1 = rng.randint(1, SIDES)
    d2 = rng.randint(1, SIDES)
    cell = cell_of(d1, d2)
    return {"faces": (d1, d2), "cell": cell, "line": line_for_cell(cell, bands)}


def line_from_faces(d1, d2, odds=None):
    """The line value a given pair of faces yields — for replay and checking."""
    return line_for_cell(cell_of(d1, d2), line_bands(odds))


def draw_line(rng, odds=None):
    """One line value — 6, 7, 8 or 9 — derived from an actual roll (use roll_line
    to keep the faces for the journal)."""
    return roll_line(rng, odds)["line"]


def cast_rolls(seed, odds=None):
    """The six rolls of a cast, bottom-to-top, from a seed."""
    rng = random.Random(seed)
    return [roll_line(rng, odds) for _ in range(NUM_LINES)]


def cast(seed, odds=None):
    """A full cast from a seed. The one authoritative calculation: the six line
    values come from `rolls`, so the shown dice, the figure and the journal all
    agree and replay exactly. → {"lines", "rolls" (faces/cell/line per line)}."""
    rolls = cast_rolls(seed, odds)
    return {"lines": [r["line"] for r in rolls], "rolls": rolls}


def replay(rolls, odds=None):
    """Rebuild the line values from saved roll detail, re-deriving each from its
    faces (never trusting the stored `line`). Raises if a stored line or cell
    disagrees with its faces, so a tampered or stale record is caught.
    → the list of line values, bottom-to-top."""
    lines = []
    for r in rolls:
        d1, d2 = r["faces"]
        line = line_from_faces(d1, d2, odds)
        if "line" in r and r["line"] != line:
            raise ValueError(f"stored line {r['line']} ≠ faces {(d1, d2)} → {line}")
        if "cell" in r and r["cell"] != cell_of(d1, d2):
            raise ValueError(f"stored cell {r['cell']} ≠ faces {(d1, d2)}")
        lines.append(line)
    return lines
