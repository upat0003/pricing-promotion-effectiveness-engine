"""Render reproducible portfolio screenshots and annotated wireframes from
page metadata (pages.json). Pure Python + Pillow, no external services -
running this file is the entire "build" step for powerbi/Screenshots and
powerbi/Mockups, so the images always match whatever pages.json currently
describes.
"""
from __future__ import annotations
import json, math, textwrap
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[2]
SPEC = json.loads((Path(__file__).with_name("pages.json")).read_text())
W, H = 1600, 900

# Plum / magenta / lime-green palette on a deep charcoal rail - distinct
# from every sibling project's colour identity, chosen to read as an
# energetic commercial/retail-pricing product rather than a compliance tool.
COL = {
    "nav": "#221A26", "bg": "#F7F3F5", "card": "#FFFFFF", "ink": "#241B29", "muted": "#6E6072",
    "grid": "#E4DCE3",
    "plum": "#8C2D6B", "magenta": "#D6368C", "lime": "#8FBF1E", "amber": "#C98A1C", "red": "#C43A5B",
    "steel": "#5C6B7A",
    "tooltip": "#201823", "tooltip_text": "#F7F3F5",
    "chip": "#F1E4EE", "chip_border": "#D9BFD3",
}
CHART_CYCLE = ["plum", "magenta", "lime", "amber", "red", "steel"]


def font(size: int, bold: bool = False):
    paths = ["/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf" if bold else "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"]
    for p in paths:
        try:
            return ImageFont.truetype(p, size)
        except OSError:
            pass
    return ImageFont.load_default()


def txt(d, xy, s, size=18, fill=None, bold=False, anchor=None):
    d.text(xy, str(s), font=font(size, bold), fill=fill or COL["ink"], anchor=anchor)


def text_w(d, s, size=13, bold=False):
    return d.textlength(str(s), font=font(size, bold))


def card(d, box, title=None):
    d.rounded_rectangle(box, 14, fill=COL["card"], outline=COL["grid"], width=2)
    if title:
        txt(d, (box[0] + 22, box[1] + 18), title, 17, COL["ink"], True)


def legend(d, xy, entries):
    """Row of colour-swatch + label legend entries starting at xy - present
    under every chart per the interaction contract."""
    x, y = xy
    for label, colour in entries:
        c = COL.get(colour, colour)
        d.ellipse((x, y + 3, x + 12, y + 15), fill=c)
        txt(d, (x + 18, y), label, 12, COL["muted"])
        x += 18 + text_w(d, label, 12) + 22


def axis_labels(d, box, labels, ylabel=None):
    x1, y1, x2, y2 = box
    if labels:
        n = len(labels)
        for i, lab in enumerate(labels):
            cx = x1 + (i + 0.5) * (x2 - x1) / n
            txt(d, (cx, y2 + 8), lab, 11, COL["muted"], anchor="ma")
    if ylabel:
        txt(d, (x1 - 4, y1 - 18), ylabel, 11, COL["muted"])


def tooltip_bubble(d, anchor_xy, label, value, bound_left=14, bound_right=W - 14, bound_top=20):
    """Dark hover-tooltip bubble with a pointer/leader line anchored to one
    data point. Vertically centred on the anchor when there isn't headroom
    above it, so it never collides with the card title/subtitle."""
    ax, ay = anchor_xy
    w = max(150, int(text_w(d, value, 13, True)) + 28)
    by = ay - 54
    if by < bound_top:
        by = ay - 22  # centre on the anchor instead of only placing above it
    bx = ax + 16
    if bx + w > bound_right:
        bx = ax - w - 16
    if bx < bound_left:
        bx = bound_left
    d.rounded_rectangle((bx, by, bx + w, by + 44), 8, fill=COL["tooltip"])
    txt(d, (bx + 12, by + 6), label, 11, "#D8B7CC", True)
    txt(d, (bx + 12, by + 22), value, 13, COL["tooltip_text"], True)
    lx = bx + 10 if bx > ax else bx + w - 10
    ly = by + 44 if by > ay else by
    d.line((ax, ay, lx, ly), fill=COL["tooltip"], width=2)
    d.ellipse((ax - 5, ay - 5, ax + 5, ay + 5), outline=COL["tooltip"], width=2, fill="white")


def filter_chips(d, right_x, y, chips):
    """Right-aligned row of removable filter-chip pills - replaces a static
    date label per the interaction contract."""
    widths = [int(text_w(d, label, 13)) + 46 for label in chips]
    x = right_x - sum(widths) - 10 * (len(chips) - 1)
    for label, w in zip(chips, widths):
        d.rounded_rectangle((x, y, x + w, y + 30), 15, fill=COL["chip"], outline=COL["chip_border"], width=1)
        txt(d, (x + 14, y + 7), label, 13, COL["nav"])
        txt(d, (x + w - 20, y + 7), "x", 13, COL["muted"], True)
        x += w + 10


def line_chart(d, box, accent, points, highlight_idx=None):
    x1, y1, x2, y2 = box
    d.line((x1, y2, x2, y2), fill=COL["grid"], width=2)
    d.line((x1, y1, x1, y2), fill=COL["grid"], width=2)
    coords = [(x1 + i * (x2 - x1) / (len(points) - 1), y2 - p * (y2 - y1)) for i, p in enumerate(points)]
    d.line(coords, fill=accent, width=5, joint="curve")
    for i, (x, y) in enumerate(coords):
        r = 7 if i == highlight_idx else 4
        d.ellipse((x - r, y - r, x + r, y + r), fill=accent, outline="white" if i == highlight_idx else None,
                   width=3 if i == highlight_idx else 0)
    return coords[highlight_idx if highlight_idx is not None else -1]


def bars(d, box, values, colors=None, horizontal=False, highlight_idx=None, value_labels=None):
    """Vertical or horizontal bar chart. Bars narrower than ~90px get a
    colour swatch + side label instead of a centred label, so labels never
    overflow a thin bar."""
    x1, y1, x2, y2 = box
    colors = colors or [COL["plum"]] * len(values)
    anchor = (x1, y1)
    if horizontal:
        gap = (y2 - y1) / len(values)
        for i, v in enumerate(values):
            b = (x1, y1 + i * gap + 5, x1 + v * (x2 - x1), y1 + (i + 1) * gap - 5)
            outline = COL["ink"] if i == highlight_idx else None
            d.rounded_rectangle(b, 5, fill=colors[i % len(colors)], outline=outline, width=3 if outline else 0)
            bar_h = (b[3] - b[1])
            if value_labels and bar_h >= 16:
                label = str(value_labels[i])
                if (b[2] - b[0]) > 90 + text_w(d, label, 12, True):
                    txt(d, (b[2] - 10, (b[1] + b[3]) / 2), label, 12, "white", True, anchor="rm")
                else:
                    d.ellipse((b[2] + 8, (b[1] + b[3]) / 2 - 5, b[2] + 18, (b[1] + b[3]) / 2 + 5), fill=colors[i % len(colors)])
                    txt(d, (b[2] + 24, (b[1] + b[3]) / 2), label, 12, COL["ink"], True, anchor="lm")
            if i == highlight_idx:
                anchor = (b[2], (b[1] + b[3]) / 2)
    else:
        gap = (x2 - x1) / len(values)
        for i, v in enumerate(values):
            b = (x1 + i * gap + 8, y2 - v * (y2 - y1), x1 + (i + 1) * gap - 8, y2)
            outline = COL["ink"] if i == highlight_idx else None
            d.rounded_rectangle(b, 6, fill=colors[i % len(colors)], outline=outline, width=3 if outline else 0)
            bar_w = (b[2] - b[0])
            if value_labels and bar_w >= 20:
                label = str(value_labels[i])
                if bar_w > 90:
                    txt(d, ((b[0] + b[2]) / 2, b[1] + 6), label, 12, "white", True, anchor="ma")
                else:
                    d.ellipse(((b[0] + b[2]) / 2 - 5, b[1] - 20, (b[0] + b[2]) / 2 + 5, b[1] - 10), fill=colors[i % len(colors)])
                    txt(d, ((b[0] + b[2]) / 2, b[1] - 26), label, 11, COL["ink"], True, anchor="mb")
            if i == highlight_idx:
                anchor = ((b[0] + b[2]) / 2, b[1])
    return anchor


def donut(d, box, parts, highlight_idx=None):
    total = sum(parts)
    start = -90
    colors = [COL[c] for c in CHART_CYCLE]
    anchor = None
    for i, v in enumerate(parts):
        end = start + 360 * v / total
        width = 34 if i == highlight_idx else 28
        d.arc(box, start, end, fill=colors[i % len(colors)], width=width)
        if i == highlight_idx:
            mid = math.radians((start + end) / 2)
            cx, cy = (box[0] + box[2]) / 2, (box[1] + box[3]) / 2
            r = (box[2] - box[0]) / 2
            anchor = (cx + (r + 24) * math.cos(mid), cy + (r + 24) * math.sin(mid))
        start = end
    return anchor or ((box[0] + box[2]) / 2, box[1])


def heatmap(d, box, rows=5, cols=7, highlight=(1, 2)):
    x1, y1, x2, y2 = box
    cw, ch = (x2 - x1) / cols, (y2 - y1) / rows
    palette = ["#F3E9F0", "#DDB9D3", "#C284AF", "#A6528C", "#8C2D6B"]
    anchor = (x1, y1)
    for r in range(rows):
        for c in range(cols):
            cell = (x1 + c * cw, y1 + r * ch, x1 + (c + 1) * cw - 3, y1 + (r + 1) * ch - 3)
            d.rectangle(cell, fill=palette[(r * 3 + c * 2) % 5])
            if (r, c) == highlight:
                d.rectangle(cell, outline=COL["ink"], width=3)
                anchor = (cell[2], cell[1])
    return anchor


def table(d, box, rows, columns=None, highlight_row=0):
    x1, y1, x2, y2 = box
    h = (y2 - y1) / (rows + 1)
    d.rectangle((x1, y1, x2, y1 + h), fill="#F1E4EE")
    columns = columns or ["Item", "Status", "Age", "Owner"]
    colw = (x2 - x1 - 42) / max(len(columns) - 1, 1)
    txt(d, (x1 + 42, y1 + h / 2), columns[0], 12, COL["nav"], True, anchor="lm")
    for ci, cname in enumerate(columns[1:]):
        txt(d, (x1 + 42 + ci * colw + (x2 - x1 - 42) * 0.55, y1 + h / 2), cname, 12, COL["nav"], True, anchor="lm")
    anchor = (x1, y1 + h)
    status_colors = [COL["red"], COL["amber"], COL["lime"]]
    for r in range(rows):
        y = y1 + (r + 1) * h
        d.line((x1, y, x2, y), fill=COL["grid"], width=1)
        row_box = (x1, y, x2, y + h)
        if r == highlight_row:
            d.rectangle(row_box, fill="#FBF6FA")
        d.ellipse((x1 + 14, y + 12, x1 + 26, y + 24), fill=status_colors[r % 3])
        d.rounded_rectangle((x1 + 42, y + 12, x1 + 230 + (r % 3) * 60, y + 21), 4, fill="#C9B7C4")
        d.rounded_rectangle((x2 - 180, y + 12, x2 - 35, y + 21), 4, fill="#DCCBD8")
        if r == highlight_row:
            d.rectangle(row_box, outline=COL["ink"], width=2)
            anchor = (x1 + 230 + (r % 3) * 60, y + 16)
    return anchor


def render(page, idx, annotated=False):
    im = Image.new("RGB", (W, H), COL["bg"])
    d = ImageDraw.Draw(im)
    d.rectangle((0, 0, 238, H), fill=COL["nav"])
    txt(d, (30, 30), SPEC["short_title"], 22, "white", True)
    for i, p in enumerate(SPEC["pages"]):
        y = 104 + i * 58
        if i == idx:
            d.rounded_rectangle((18, y - 10, 220, y + 34), 10, fill="#3A2A3B")
        txt(d, (34, y), f"{i + 1:02d}  {p['nav']}", 14, "white" if i == idx else "#C9B8C6", i == idx)

    txt(d, (278, 30), page["title"], 30, COL["ink"], True)
    txt(d, (278, 72), page["question"], 16, COL["muted"])
    filter_chips(d, 1565, 26, ["Period: Latest 12mo", "Model: Causal FE v1.0.0", "Region: All AU"])

    for i, k in enumerate(page["kpis"]):
        x = 278 + i * 310
        card(d, (x, 112, x + 285, 220))
        txt(d, (x + 20, 132), k[0], 14, COL["muted"], True)
        txt(d, (x + 20, 164), k[1], 27, k[3], True)
        txt(d, (x + 20, 198), k[2], 12, COL["muted"])

    layout = page["layout"]
    tips = []

    if layout == "trend":
        card(d, (278, 246, 1010, 565), page["visuals"][0])
        a1 = line_chart(d, (322, 320, 966, 495), COL["lime"], [.28, .34, .31, .43, .48, .45, .57, .61, .67, .63, .74, .80], highlight_idx=11)
        axis_labels(d, (322, 320, 966, 495), page.get("chart1_xlabels"), page.get("chart1_ylabel"))
        legend(d, (322, 529), page.get("chart1_legend", []))
        tips.append((a1, page.get("tooltip1"), 300, 1000))
        card(d, (1034, 246, 1565, 565), page["visuals"][1])
        a2 = bars(d, (1080, 320, 1518, 495), [.42, .68, .84, .57, .73, .61, .49, .77, .55, .40],
                  [COL["lime"], COL["amber"], COL["red"], COL["lime"], COL["amber"], COL["lime"], COL["amber"], COL["red"], COL["lime"], COL["amber"]],
                  highlight_idx=2)
        axis_labels(d, (1080, 320, 1518, 495), page.get("chart2_xlabels"), page.get("chart2_ylabel"))
        legend(d, (1080, 529), page.get("chart2_legend", []))
        tips.append((a2, page.get("tooltip2"), 1056, 1555))

    elif layout == "matrix":
        card(d, (278, 246, 1030, 565), page["visuals"][0])
        a1 = heatmap(d, (322, 320, 986, 495))
        axis_labels(d, (322, 320, 986, 495), page.get("chart1_xlabels"), page.get("chart1_ylabel"))
        legend(d, (322, 529), page.get("chart1_legend", []))
        tips.append((a1, page.get("tooltip1"), 300, 1020))
        card(d, (1054, 246, 1565, 565), page["visuals"][1])
        a2 = donut(d, (1168, 318, 1428, 510), [42, 28, 18, 12], highlight_idx=0)
        legend(d, (1168, 522), page.get("chart2_legend", []))
        tips.append((a2, page.get("tooltip2"), 1076, 1555))

    elif layout == "distribution":
        card(d, (278, 246, 930, 565), page["visuals"][0])
        a1 = bars(d, (320, 325, 888, 495), [.24, .48, .72, .91, .66, .38, .20],
                  [COL["red"], COL["amber"], COL["amber"], COL["magenta"], COL["lime"], COL["lime"], COL["lime"]], highlight_idx=3)
        axis_labels(d, (320, 325, 888, 495), page.get("chart1_xlabels"), page.get("chart1_ylabel"))
        legend(d, (320, 529), page.get("chart1_legend", []))
        tips.append((a1, page.get("tooltip1"), 298, 920))
        card(d, (954, 246, 1565, 565), page["visuals"][1])
        a2 = line_chart(d, (1002, 325, 1518, 495), COL["plum"], [.18, .26, .39, .35, .52, .64, .71, .76], highlight_idx=7)
        axis_labels(d, (1002, 325, 1518, 495), page.get("chart2_xlabels"), page.get("chart2_ylabel"))
        legend(d, (1002, 529), page.get("chart2_legend", []))
        tips.append((a2, page.get("tooltip2"), 976, 1555))

    else:  # table
        card(d, (278, 246, 1565, 565), page["visuals"][0])
        a1 = table(d, (310, 310, 1533, 535), 5, page.get("table_xlabels"), highlight_row=0)
        legend(d, (310, 548), page.get("table_legend", []))
        tips.append((a1, page.get("tooltip1"), 298, 1555))

    card(d, (278, 590, 905, 850), page["visuals"][2])
    a3 = bars(d, (320, 660, 860, 812), [.82, .63, .48, .71, .39],
              [COL["lime"], COL["amber"], COL["red"], COL["magenta"], COL["plum"]], True, highlight_idx=0)
    card(d, (929, 590, 1565, 850), "What this means")
    for i, line in enumerate(textwrap.wrap(page["story"], 54)):
        txt(d, (963, 654 + i * 30), line, 18, COL["ink"])

    for anchor, tip, bl, br in tips:
        if anchor and tip:
            tooltip_bubble(d, anchor, tip.get("label", ""), tip.get("value", ""), bl, br)

    if annotated:
        overlay = Image.new("RGBA", (W, H), (255, 255, 255, 80))
        im = Image.alpha_composite(im.convert("RGBA"), overlay)
        d = ImageDraw.Draw(im)
        notes = [
            ((250, 102), "1", "Headline KPIs"),
            ((250, 242), "2", "Primary decision view"),
            ((905, 585), "3", "Narrative and recommended action"),
            ((850, 6), "4", "Filter chips"),
            ((1290, 300), "5", "Hover tooltip"),
            ((1010, 285) if layout in ("trend", "distribution") else (1034, 285), "6", "Cross-filter highlight"),
        ]
        for (x, y), n, label in notes:
            d.ellipse((x, y, x + 34, y + 34), fill="#B0294F")
            txt(d, (x + 17, y + 17), n, 16, "white", True, "mm")
            txt(d, (x + 43, y + 7), label, 15, "#7A1234", True)

    return im.convert("RGB")


def main():
    shots = ROOT / "powerbi/Screenshots"
    mocks = ROOT / "powerbi/Mockups"
    shots.mkdir(parents=True, exist_ok=True)
    mocks.mkdir(parents=True, exist_ok=True)
    for i, page in enumerate(SPEC["pages"]):
        slug = f"{i + 1:02d}_{page['slug']}"
        render(page, i).save(shots / f"{slug}.png", optimize=True)
        render(page, i, True).save(mocks / f"{slug}_annotated.png", optimize=True)
    print(f"Rendered {len(SPEC['pages'])} screenshots and {len(SPEC['pages'])} annotated mockups")


if __name__ == "__main__":
    main()
