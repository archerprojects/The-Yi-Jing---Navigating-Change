"""
The YiJing — Navigating Change
hexdata.py — Hexagram and trigram tables, and line-value rules (no Qt; plain Python)

Version 1.2.0 — Wednesday 23 December 2026
GNU GPL v3

The single home of the King Wen table, the trigram and hexagram names, and the
rules for turning six line values into hexagrams. Imported by yijing_main.py,
journal.py and hexfig.py, so none of them needs to import another for its data.

Line values run BOTTOM-TO-TOP (index 0 = bottom line) and must each be one of
6 (old yin), 7 (young yang), 8 (young yin) or 9 (old yang). Bad input raises
ValueError; nothing quietly becomes Hexagram 1.
"""

LINE_VALUES = (6, 7, 8, 9)
LINE_TYPE_NAMES = {6: "Old Yin", 7: "Young Yang", 8: "Young Yin", 9: "Old Yang"}

# id: (symbol, pinyin, image, nature, family, quality, character)
TRIGRAMS = {
    1:("☰","Qián","Heaven",  "Creative",    "Father",      "Strong",      "乾"),
    2:("☱","Duì", "Lake",    "Joyous",      "3rd Daughter","Open",        "兌"),
    3:("☲","Lí",  "Fire",    "Clinging",    "2nd Daughter","Bright",      "離"),
    4:("☳","Zhèn","Thunder", "Arousing",    "1st Son",     "Movement",    "震"),
    5:("☴","Xùn", "Wind",    "Gentle",      "1st Daughter","Penetrating", "巽"),
    6:("☵","Kǎn", "Water",   "Abysmal",     "2nd Son",     "Dangerous",   "坎"),
    7:("☶","Gèn", "Mountain","Keeping Still","3rd Son",    "Resting",     "艮"),
    8:("☷","Kūn", "Earth",   "Receptive",   "Mother",      "Yielding",    "坤"),
}

# Trigram lines, bottom-to-top, as young values (7 yang, 8 yin)
TRIGRAM_LINES = {
    1: (7, 7, 7),  # 乾 Heaven
    2: (7, 7, 8),  # 兌 Lake      (broken top)
    3: (7, 8, 7),  # 離 Fire
    4: (7, 8, 8),  # 震 Thunder   (solid bottom)
    5: (8, 7, 7),  # 巽 Wind      (broken bottom)
    6: (8, 7, 8),  # 坎 Water
    7: (8, 8, 7),  # 艮 Mountain  (solid top)
    8: (8, 8, 8),  # 坤 Earth
}
_TRIGRAM_OF = {tuple(v == 7 for v in lines): tid for tid, lines in TRIGRAM_LINES.items()}

# King Wen order: (hexagram, upper trigram, lower trigram)
KING_WEN = (
    (1,1,1),(2,8,8),(3,6,4),(4,7,6),(5,6,1),(6,1,6),(7,8,6),(8,6,8),
    (9,5,1),(10,1,2),(11,8,1),(12,1,8),(13,1,3),(14,3,1),(15,8,7),(16,4,8),
    (17,2,4),(18,7,5),(19,8,2),(20,5,8),(21,3,4),(22,7,3),(23,7,8),(24,8,4),
    (25,1,4),(26,7,1),(27,7,4),(28,2,5),(29,6,6),(30,3,3),(31,2,7),(32,4,5),
    (33,1,7),(34,4,1),(35,3,8),(36,8,3),(37,5,3),(38,3,2),(39,6,7),(40,4,6),
    (41,7,2),(42,5,4),(43,2,1),(44,1,5),(45,2,8),(46,8,5),(47,2,6),(48,6,5),
    (49,2,3),(50,3,5),(51,4,4),(52,7,7),(53,5,7),(54,4,2),(55,4,3),(56,3,7),
    (57,5,5),(58,2,2),(59,5,6),(60,6,2),(61,5,2),(62,4,7),(63,6,3),(64,3,6),
)
HEX_TABLE = {(sup, inf): hid for hid, sup, inf in KING_WEN}       # (upper, lower) -> hexagram
HEX_TRIGRAMS = {hid: (sup, inf) for hid, sup, inf in KING_WEN}    # hexagram -> (upper, lower)

HEX_CHARS = {
    1:"乾", 2:"坤", 3:"屯", 4:"蒙", 5:"需", 6:"訟", 7:"師", 8:"比",
    9:"小畜",10:"履",11:"泰",12:"否",13:"同人",14:"大有",15:"謙",16:"豫",
    17:"隨",18:"蠱",19:"臨",20:"觀",21:"噬嗑",22:"賁",23:"剝",24:"復",
    25:"無妄",26:"大畜",27:"頤",28:"大過",29:"坎",30:"離",31:"咸",32:"恆",
    33:"遯",34:"大壯",35:"晉",36:"明夷",37:"家人",38:"睽",39:"蹇",40:"解",
    41:"損",42:"益",43:"夬",44:"姤",45:"萃",46:"升",47:"困",48:"井",
    49:"革",50:"鼎",51:"震",52:"艮",53:"漸",54:"歸妹",55:"豐",56:"旅",
    57:"巽",58:"兌",59:"渙",60:"節",61:"中孚",62:"小過",63:"既濟",64:"未濟",
}

HEX_NAMES = {
    1:"Qián — The Creative",2:"Kūn — The Receptive",3:"Zhūn — Difficulty",
    4:"Méng — Youthful Folly",5:"Xū — Waiting",6:"Sòng — Conflict",
    7:"Shī — The Army",8:"Bǐ — Union",9:"Xiǎo Xù — Small Taming",
    10:"Lǚ — Treading",11:"Tài — Peace",12:"Pǐ — Standstill",
    13:"Tóng Rén — Fellowship",14:"Dà Yǒu — Great Possession",
    15:"Qiān — Modesty",16:"Yù — Enthusiasm",17:"Suí — Following",
    18:"Gǔ — Work on the Decayed",19:"Lín — Approach",20:"Guān — Contemplation",
    21:"Shì Hé — Biting Through",22:"Bì — Grace",23:"Bō — Splitting Apart",
    24:"Fù — Return",25:"Wú Wàng — Innocence",26:"Dà Xù — Great Taming",
    27:"Yí — Nourishment",28:"Dà Guò — Great Excess",29:"Kǎn — The Abysmal",
    30:"Lí — The Clinging",31:"Xián — Influence",32:"Héng — Duration",
    33:"Dùn — Retreat",34:"Dà Zhuàng — Great Power",35:"Jìn — Progress",
    36:"Míng Yí — Darkening",37:"Jiā Rén — The Family",38:"Kuí — Opposition",
    39:"Jiǎn — Obstruction",40:"Xiè — Deliverance",41:"Sǔn — Decrease",
    42:"Yì — Increase",43:"Guài — Breakthrough",44:"Gòu — Coming to Meet",
    45:"Cuì — Gathering",46:"Shēng — Pushing Upward",47:"Kùn — Oppression",
    48:"Jǐng — The Well",49:"Gé — Revolution",50:"Dǐng — The Cauldron",
    51:"Zhèn — The Arousing",52:"Gèn — Keeping Still",53:"Jiàn — Development",
    54:"Guī Mèi — The Marrying Maiden",55:"Fēng — Abundance",56:"Lǚ — The Wanderer",
    57:"Xùn — The Gentle",58:"Duì — The Joyous",59:"Huàn — Dispersion",
    60:"Jié — Limitation",61:"Zhōng Fú — Inner Truth",62:"Xiǎo Guò — Small Excess",
    63:"Jì Jì — After Completion",64:"Wèi Jì — Before Completion",
}


def validate_lines(lines):
    """The six line values as a list, or ValueError if there are not exactly six
    or any is not 6, 7, 8 or 9 (True/False are refused, though Python counts them as ints)."""
    try:
        vals = list(lines)
    except TypeError:
        raise ValueError(f"line values must be a sequence, not {type(lines).__name__}") from None
    if len(vals) != 6:
        raise ValueError(f"a hexagram needs 6 line values, not {len(vals)}")
    for i, v in enumerate(vals):
        if type(v) is not int or v not in LINE_VALUES:
            raise ValueError(f"line {i + 1} is {v!r}; each line must be 6, 7, 8 or 9")
    return vals


def check_hex_id(hid):
    """hid as an int, or ValueError if it is not a hexagram number 1–64."""
    if type(hid) is not int or not 1 <= hid <= 64:
        raise ValueError(f"{hid!r} is not a hexagram number (1–64)")
    return hid


def trigram_id(three):
    """Trigram id (1–8) of three line values, bottom-to-top."""
    if len(three) != 3 or any(v not in LINE_VALUES for v in three):
        raise ValueError(f"a trigram needs 3 line values of 6, 7, 8 or 9, not {three!r}")
    return _TRIGRAM_OF[tuple(v in (7, 9) for v in three)]


def hex_id(lines):
    """King Wen number of six line values (moving lines read as they stand)."""
    vals = validate_lines(lines)
    return HEX_TABLE[(trigram_id(vals[3:6]), trigram_id(vals[0:3]))]


def moving_lines(lines):
    """Line numbers (1 = bottom) of the moving lines, 6 and 9."""
    return [i + 1 for i, v in enumerate(validate_lines(lines)) if v in (6, 9)]


def relating_lines(lines):
    """The lines after the moving ones change: 6 becomes 7, 9 becomes 8."""
    return [7 if v == 6 else 8 if v == 9 else v for v in validate_lines(lines)]


def relating_id(lines):
    """King Wen number of the relating hexagram, or None if no line moves."""
    vals = validate_lines(lines)
    if not any(v in (6, 9) for v in vals):
        return None
    return hex_id(relating_lines(vals))


def hex_lines(hid):
    """Young line values (7/8), bottom-to-top, of hexagram hid."""
    sup, inf = HEX_TRIGRAMS[check_hex_id(hid)]
    return list(TRIGRAM_LINES[inf]) + list(TRIGRAM_LINES[sup])
