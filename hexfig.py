"""
The YiJing — Navigating Change
hexfig.py — SVG hexagram figure generator

Version 1.2.0 — Wednesday 23 December 2026
GNU GPL v3
"""

from hexdata import hex_lines   # the King Wen table lives in hexdata.py; a bad id raises ValueError


def hex_svg(hex_id, size=28):
    """
    Return an inline SVG string showing the hexagram figure.
    Designed to sit inline — vertical-align:middle — next to title text.
    """
    lines  = hex_lines(hex_id)
    w      = int(size * 1.4)
    h      = size
    tri_gap  = max(2, size // 10)
    line_h   = max(2, size // 9)
    gap      = max(1, size // 14)
    break_w  = max(3, size // 9)
    pad_x    = 1
    colour   = "#1a1a1a"

    total_line_h = 6 * line_h + 4 * gap + tri_gap
    start_y = max(0, (h - total_line_h) // 2)

    rects = []
    y = start_y + total_line_h

    for i in range(6):
        y -= line_h
        lv = lines[i]
        if lv == 7:
            rects.append(
                f'<rect x="{pad_x}" y="{y}" '
                f'width="{w - 2*pad_x}" height="{line_h}" '
                f'fill="{colour}"/>')
        else:
            bar_w = (w - 2*pad_x - break_w) // 2
            rects.append(
                f'<rect x="{pad_x}" y="{y}" '
                f'width="{bar_w}" height="{line_h}" '
                f'fill="{colour}"/>')
            rects.append(
                f'<rect x="{pad_x + bar_w + break_w}" y="{y}" '
                f'width="{bar_w}" height="{line_h}" '
                f'fill="{colour}"/>')
        if i == 2:
            y -= tri_gap
        elif i < 5:
            y -= gap

    body = "\n  ".join(rects)
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" '
        f'width="{w}" height="{h}" '
        f'viewBox="0 0 {w} {h}" '
        f'style="display:inline-block;vertical-align:middle;'
        f'margin-right:6px;">'
        f'\n  {body}\n'
        f'</svg>'
    )


def inject_hex_figure(html, hex_id, size=28):
    """
    Inject SVG figure inline inside <p class="title">, as the first child.
    The figure, Chinese character, and title text all sit on one line.
    """
    import re
    svg = hex_svg(hex_id, size)

    # Match opening <p class="title"> tag (with optional other attrs, single or double quotes)
    pattern = re.compile(
        r'(<p\s+class=["\']title["\'][^>]*>)', re.IGNORECASE)

    def insert_svg(m):
        return m.group(1) + svg

    modified, n = pattern.subn(insert_svg, html, count=1)
    if n == 0:
        return html
    return modified
