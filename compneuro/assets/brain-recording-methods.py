"""Draw brain-recording-methods.svg from brain-recording-methods.csv.

Run: python3 brain-recording-methods.py

The CSV has one row per box edge: four edges for each of twelve methods, in log10 units (seconds
or millimeters). "slide_log10" was measured from the chart image in Neuromatch Academy's intro
slides (https://osf.io/96dqp, slide 16, image: Eric DeWitt). No raw numbers were ever published,
so expect about +/-0.1 log units of error there. "log10" is the edge drawn here, and "evidence"
and "sources" say which paper it was checked against:

  holds        the paper is within about a factor of 2 of the slide, so the slide's edge stays
  moved        the paper differs by more than that, so the edge follows the paper
  whole brain  the method covers a whole brain, so the edge stops at a brain's length (17 cm)

A longest edge is the longest single recording, implant or lasting effect. Coming back on later
days for a new recording does not count.
"""
import csv
from html import escape
from pathlib import Path

HERE = Path(__file__).parent
W = 1800
X0, X1, Y0, YB, Y1 = 330, 1744, 196, 382, 1124  # plot frame in pixels; YB is the 17 cm line
TMIN, TMAX, BRAIN, SMIN = -4, 9.5, 2.23, -4.4    # the same frame in log10 units
INK, MUTED, GRID = "#1f1a24", "#55505c", "#ece9ef"

GROUPS = {  # color, legend text
    "outside": ("#2563c8", "Measures from outside the head"),
    "electrode": ("#c04a10", "Uses electrodes"),
    "light": ("#008562", "Uses light"),
    "perturb": ("#4a4550", "Changes the brain"),
}
# Row in the whole-brain band, counted up from the 17 cm line, so the tops do not overlap
ROWS = {"TMS": 0, "Optical imaging": 1, "MEG & EEG": 2, "Natural lesions": 3, "fMRI": 3, "PET": 4, "Induced lesions": 5}
# Pixels to pull an edge inward where it would cover another box's line: left, top, right, bottom
NUDGE = {"TMS": (7, 0, 0, 0), "Optical imaging": (0, 0, 0, 7), "Patch clamp": (7, 7, 7, 0)}
# Where each label goes: log time, then log size, or the edge of the box it sits on
LABELS = {
    "MEG & EEG": (-2.55, "top", "start"),
    "fMRI": (1.0, "top", "start"),
    "PET": (1.0, "top", "start"),
    "Optical imaging": (-2.55, "top", "start"),
    "TMS": (-2.55, "top", "start"),
    "Natural lesions": (6.8, "top", "middle"),
    "Induced lesions": (6.8, "top", "middle"),
    "Multi-unit": (7.65, "bottom", "end"),
    "Single-unit": (7.25, -1.69, "end"),
    "Patch clamp": (-2.45, "bottom", "start"),
    "Light microscopy": (3.85, "bottom", "start"),
    "Laser imaging & optogenetics": (-3.1, "bottom", "start"),
}
TIME_TICKS = ["1 ms", "10 ms", "100 ms", "1 s", "10 s", "1.7 min", "17 min", "2.8 hours", "28 hours", "12 days", "4 months", "3 years", "32 years"]
SIZE_TICKS = {2: "10 cm", 1: "1 cm", 0: "1 mm", -1: "0.1 mm", -2: "10 µm", -3: "1 µm", -4: "0.1 µm"}
# Positions measured from the 1988 paper's Fig. 3, whose axes have tick marks
LEVELS = {"Map": 0.99, "Column": -0.04, "Layer": -1.02, "Neuron": -1.65, "Dendrite": -2.63, "Synapse": -3.58}
NOTES = [
    "Based on the chart in Neuromatch Academy’s intro slides (image: Eric DeWitt), which closely matches Fig. 3 of Churchland & Sejnowski, Science, 1988.",
    "All 48 edges were checked against the sources below. 12 still match the slide. The other 36 moved, because a paper differed by more than about 2 times or the box ran past a whole brain.",
    "Each edge is the best found in a published study, often in animals or cultured cells. A typical study covers less. The regions are rough, not hard limits.",
    "A right edge is the longest single recording, implant or lasting effect. Lesions last for life, so theirs end at two patients: E.P. (14 years) and H.M. (55 years).",
    "Boxes that end in the shaded band cover a whole brain. Their tops are spread out, and TMS, optical imaging and patch clamp are drawn slightly small, only to keep lines apart.",
    "Light microscopy here means camera-based microscopes. Scanned lasers are under laser imaging. Optogenetics both uses light and changes the brain.",
    "Sources: MEG & EEG (“MEG & ERP” on the slide), Fedele 2015, Kindja 2026, Nasiotis 2017. fMRI, Lewis 2016, Moehlman 2019, Feinberg 2023. PET, Hahn 2024, Dijkers 2010, Li 2024.",
    "Multi-unit, Jun 2017, Simeral 2011, Rey 2015, Trautmann 2025. Single-unit, Jun 2017, Zhao 2023, Delvendahl 2015. Patch clamp, Geiger 1997, Lee 2006, Novak 2013, Stuart 1993.",
    "Optical imaging, Grinvald 2015, Zhang 2022, Lu 2017, Fogarty 2025. Light microscopy, Xiao 2021, Ortega 2011, Turcotte 2019, Kauvar 2020.",
    "Laser imaging, Wu 2020, Platisa 2023, Berning 2012, Sofroniew 2017. TMS, Kujirai 1993, Wischnewski 2015, Romero 2019, Deng 2013.",
    "Natural lesions, Hillis 2001, Insausti 2013, Wardlaw 2013, Muckli 2009. Induced lesions, Allegra Mascaro 2010, Augustinack 2014, Sacconi 2007, Kliemann 2019. Brain length, E. Chudler, University of Washington.",
]
H = 1296 + 26 * (len(NOTES) - 1) + 36


def px(t):
    return X0 + (t - TMIN) / (TMAX - TMIN) * (X1 - X0)


def py(s):
    return YB + (BRAIN - s) / (BRAIN - SMIN) * (Y1 - YB)


def pretty(log_value, units):
    """Plain-unit text for a log10 value, e.g. 10**-2.22 mm -> '6 µm'."""
    value = 10 ** log_value
    size, name = next((u for u in units if value >= u[0] * 0.95), units[-1])
    number = f"{float(f'{value / size:.2g}'):g}"
    return f"{number} {name.rstrip('s') if number == '1' and len(name) > 2 else name}"


TIME_UNITS = [(86400 * 365.25, "years"), (86400 * 365.25 / 12, "months"), (86400, "days"), (3600, "h"), (60, "min"), (1, "s"), (1e-3, "ms")]
SIZE_UNITS = [(10, "cm"), (1, "mm"), (1e-3, "µm"), (1e-6, "nm")]


def text(x, y, s, size=18.5, fill=MUTED, anchor="start", weight=400, extra=""):
    bold = f' font-weight="{weight}"' if weight != 400 else ""
    return f'<text x="{x:.1f}" y="{y:.1f}" font-size="{size}" fill="{fill}" text-anchor="{anchor}"{bold}{extra}>{escape(s)}</text>'


def main():
    methods = {}
    with open(HERE / "brain-recording-methods.csv", newline="") as f:
        for r in csv.DictReader(f):
            methods.setdefault(r["method"], {"group": r["group"]})[r["edge"]] = r

    o = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" role="img" aria-labelledby="t d" font-family="\'Helvetica Neue\', Helvetica, Arial, sans-serif">',
         '<title id="t">Ways to study brain activity</title><desc id="d">Twelve methods for studying the brain, each drawn as a box showing the range of times (horizontal) and sizes (vertical) it covers, on logarithmic scales.</desc>',
         f'<rect width="{W}" height="{H}" fill="#fff"/>',
         '<g id="heading">', text(56, 72, "Ways to study brain activity", 42, INK, weight=700),
         text(56, 106, "Each box shows the sizes and time spans that one method can study", 21), "</g>"]

    o.append('<g id="legend">')
    x = X0
    for color, label in GROUPS.values():
        fill = color if color == GROUPS["perturb"][0] else "none"
        o.append(f'<rect x="{x}" y="142" width="30" height="20" rx="5" fill="{fill}" fill-opacity=".14" stroke="{color}" stroke-width="4"/>')
        o.append(text(x + 42, 159, label, 19, INK))
        x += 42 + len(label) * 9.1 + 44
    o.append("</g>")

    o.append('<g id="axes">')
    o.append(f'<rect x="{X0}" y="{Y0}" width="{X1 - X0}" height="{YB - Y0}" fill="#f5f2f8"/>')
    for i, name in enumerate(TIME_TICKS):
        x = px(i - 3)
        o.append(f'<path d="M{x:.1f},{Y0}V{Y1}" stroke="{GRID}"/>')
        o.append(text(x, Y1 + 32, name, 18.5, INK, "middle"))
        o.append(text(x, Y1 + 56, f"{i - 3}".replace("-", "−"), 16, MUTED, "middle"))
    for s, name in SIZE_TICKS.items():
        y = py(s)
        o.append(f'<path d="M{X0},{y:.1f}H{X1}" stroke="{GRID}"/>')
        o.append(text(X0 - 44, y + 6, name, 18.5, INK, "end"))
        o.append(text(X0 - 12, y + 6, f"{s}".replace("-", "−"), 16, MUTED, "end"))
    o.append(f'<path d="M{X0},{YB}H{X1}" stroke="#c9c4ce" stroke-dasharray="6 5"/>')
    middle = (Y0 + YB) / 2
    o.append(text(56, middle + 6, "Brain", 18.5, MUTED, weight=700))
    o.append(text(X0 - 12, middle - 5, "Whole brain,", 18.5, INK, "end"))
    o.append(text(X0 - 12, middle + 19, "about 17 cm", 18.5, INK, "end"))
    for name, s in LEVELS.items():
        o.append(text(56, py(s) + 6, name, 18.5, MUTED, weight=700))
    o.append(f'<rect x="{X0}" y="{Y0}" width="{X1 - X0}" height="{Y1 - Y0}" fill="none" stroke="#c9c4ce"/>')
    o.append(text((X0 + X1) / 2, Y1 + 94, "Time, with log₁₀ seconds below", 19, INK, "middle", 700))
    o.append(text(X0 - 12, Y0 - 20, "Size, with log₁₀ mm", 19, INK, "end", 700))
    o.append("</g>")

    boxes = {}
    for name, m in methods.items():
        t0, t1, s0, s1 = (float(m[e]["log10"]) for e in ("fastest", "longest", "smallest", "largest"))
        left, top, right, bottom = NUDGE.get(name, (0, 0, 0, 0))
        y_top = YB - 18 - 28 * ROWS[name] if m["largest"]["verdict"] == "whole brain" else py(s1)
        boxes[name] = (px(t0) + left, y_top + top, px(t1) - right, py(s0) - bottom)

    # Filled boxes first, so their wash never covers another method's outline
    o.append('<g id="methods" stroke-width="5">')
    for name, m in sorted(methods.items(), key=lambda kv: kv[1]["group"] != "perturb"):
        color = GROUPS[m["group"]][0]
        x0, y0, x1, y1 = boxes[name]
        fill = f'fill="{color}" fill-opacity=".1"' if m["group"] == "perturb" else 'fill="none"'
        tip = [name]
        for edge in ("fastest", "longest", "smallest", "largest"):
            units = TIME_UNITS if m[edge]["unit"] == "s" else SIZE_UNITS
            tip.append(f'{edge.capitalize()}: {pretty(float(m[edge]["log10"]), units)} ({m[edge]["evidence"]})')
        o.append(f'<rect x="{x0:.1f}" y="{y0:.1f}" width="{x1 - x0:.1f}" height="{y1 - y0:.1f}" rx="14" {fill} stroke="{color}" pointer-events="all"><title>{escape(chr(10).join(tip))}</title></rect>')
    o.append("</g>")

    # Each label is drawn twice: a white outline that clears the line behind it, then the text
    o.append('<g id="labels" pointer-events="none">')
    for name, (t, where, anchor) in LABELS.items():
        y = {"top": boxes[name][1], "bottom": boxes[name][3]}.get(where) or py(where)
        o.append(text(px(t), y + 8, name, 22, "#fff", anchor, 700, ' stroke="#fff" stroke-width="9" stroke-linejoin="round" aria-hidden="true"'))
        o.append(text(px(t), y + 8, name, 22, GROUPS[methods[name]["group"]][0], anchor, 700))
    o.append("</g>")

    o += ['<g id="notes">', f'<path d="M56,{Y1 + 136}H{X1}" stroke="#e4e0e8"/>']
    o += [text(56, Y1 + 172 + i * 26, line, 18) for i, line in enumerate(NOTES)]
    o += ["</g>", "</svg>"]
    (HERE / "brain-recording-methods.svg").write_text("\n".join(o) + "\n")


if __name__ == "__main__":
    main()
