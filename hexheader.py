"""Navigating Change — reader headings, version 1.4.0, Thursday 31 December 2026."""

import re
from html import escape

from hexfig import hex_svg

# Editorial readings of the images, qualities and actions in the master text.
# The original Chinese and Pinyin stay with the book, including its tone marks.
READINGS = {
    1: ("Heaven", "Vigor", "Initiating"),
    2: ("Earth", "Receptivity", "Receiving"),
    3: ("Sprout", "Tenacity", "Emerging"),
    4: ("Spring", "Inexperience", "Learning"),
    5: ("Clouds", "Patience", "Waiting"),
    6: ("Locked Horns", "Conflict", "Contending"),
    7: ("Army", "Discipline", "Leading"),
    8: ("Water on Earth", "Affinity", "Uniting"),
    9: ("Dense Clouds", "Restraint", "Holding Back"),
    10: ("Tiger’s Tail", "Propriety", "Treading"),
    11: ("Heaven and Earth", "Harmony", "Intermingling"),
    12: ("Shut Gate", "Stagnation", "Withdrawing"),
    13: ("Open Field", "Fellowship", "Joining Forces"),
    14: ("Fire in Heaven", "Abundance", "Stewarding"),
    15: ("Hidden Mountain", "Modesty", "Yielding"),
    16: ("Rising Thunder", "Enthusiasm", "Inspiring"),
    17: ("Thunder in a Lake", "Adaptability", "Following"),
    18: ("Bowl of Worms", "Responsibility", "Repairing"),
    19: ("Lakeshore", "Openness", "Approaching"),
    20: ("Watchtower", "Awareness", "Observing"),
    21: ("Jaws", "Justice", "Biting Through"),
    22: ("Mountain Fire", "Grace", "Adorning"),
    23: ("Crumbling Bed", "Fragility", "Stripping Away"),
    24: ("Buried Thunder", "Renewal", "Returning"),
    25: ("Thunder under Heaven", "Sincerity", "Acting Naturally"),
    26: ("Heaven in the Mountain", "Self-Control", "Storing Strength"),
    27: ("Mouth", "Nourishment", "Feeding"),
    28: ("Sagging Beam", "Strain", "Bearing Weight"),
    29: ("Water", "Danger", "Flowing"),
    30: ("Fire", "Radiance", "Illuminating"),
    31: ("Mountain Lake", "Resonance", "Responding"),
    32: ("Thunder and Wind", "Constancy", "Persevering"),
    33: ("Mountain Path", "Prudence", "Retreating"),
    34: ("Ram", "Power", "Exerting Force"),
    35: ("Rising Sun", "Progress", "Advancing"),
    36: ("Hidden Sun", "Resilience", "Concealing Light"),
    37: ("Household", "Order", "Tending the Home"),
    38: ("Fire and Lake", "Opposition", "Diverging"),
    39: ("Blocked Path", "Difficulty", "Turning Back"),
    40: ("Thunderstorm", "Relief", "Releasing"),
    41: ("Two Bowls", "Simplicity", "Reducing"),
    42: ("Wind and Thunder", "Growth", "Giving"),
    43: ("Rising Lake", "Resolve", "Breaking Through"),
    44: ("Sudden Wind", "Temptation", "Encountering"),
    45: ("Lake on the Earth", "Unity", "Gathering"),
    46: ("Growing Tree", "Persistence", "Ascending"),
    47: ("Dry Lake", "Exhaustion", "Enduring"),
    48: ("Well", "Reliability", "Drawing Water"),
    49: ("Shed Skin", "Change", "Reforming"),
    50: ("Cauldron", "Transformation", "Nurturing"),
    51: ("Thunder", "Shock", "Awakening"),
    52: ("Mountain", "Stillness", "Stopping"),
    53: ("Wild Goose", "Kaizen", "Progressing"),
    54: ("Cut Flowers", "Dependence", "Deferring"),
    55: ("Noonday Sun", "Fullness", "Reaching the Peak"),
    56: ("Wanderer", "Transience", "Traveling"),
    57: ("Wind", "Gentleness", "Penetrating"),
    58: ("Lake", "Joy", "Sharing"),
    59: ("Wind over Water", "Fluidity", "Dispersing"),
    60: ("Bamboo Joints", "Moderation", "Setting Limits"),
    61: ("Open Center", "Trust", "Speaking Truly"),
    62: ("Flying Bird", "Caution", "Taking Small Steps"),
    63: ("Far Bank", "Completion", "Maintaining"),
    64: ("Young Fox", "Potential", "Crossing"),
}

_TITLE = re.compile(
    r'<p class="title">\s*<span class="han">([^<]+)</span>\s*([^/<]+?)\s*/[^<]+<br>\s*</p>'
)


def insert_header(page, hex_id):
    """Replace only the master title, leaving composition and reading intact."""
    def header(match):
        han, pinyin = map(escape, match.groups())
        cells = ''.join(f'<td>{escape(value)}</td>' for value in READINGS[hex_id])
        return (
            '<div class="hex-header">'
            '<div class="hex-identity">'
            f'{hex_svg(hex_id, size=64)}<span class="han" lang="zh">{han}</span>'
            f'<span class="pinyin">{pinyin}</span></div>'
            '<table><thead><tr><th scope="col">Figure</th><th scope="col">Symbol</th>'
            '<th scope="col">Quality</th><th scope="col">Action</th></tr></thead>'
            f'<tbody><tr><td>{hex_id}</td>{cells}</tr></tbody></table></div>'
        )

    return _TITLE.sub(header, page, count=1)
