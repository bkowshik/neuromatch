"""Build the notes sites: a home page, and one page for each lecture that has a drawing.

Run: python3 build.py              every course
     python3 build.py compneuro    one course

Each course folder is one site, with the same paths as the course's own site:

  lecture  https://compneuro.neuromatch.io/tutorials/<day>/student/<lecture>.html
  drawing  compneuro/tutorials/<day>/student/<lecture>.svg
  notes    https://compneuro.bkowshik.in/tutorials/<day>/student/<lecture>.html

A second drawing for the same lecture ends in _Video2, _Video3 and so on. <course>/notes.csv gives
each lecture its title. A notes page shows the drawings, fitted to the window, and a link home.

The look follows https://bkowshik.in: the same colors, and the same fonts from fonts/ (Source Serif 4 and
Instrument Sans, both under the SIL Open Font License).

The sites are written to _site/<course>. Cloudflare builds and serves them: see wrangler.jsonc.
"""
import csv
import re
import shutil
import sys
from html import escape
from itertools import groupby
from pathlib import Path

ROOT = Path(__file__).resolve().parent
COURSES = {
    "compneuro": "Computational Neuroscience",
    "deeplearning": "Deep Learning",
    "neuroai": "NeuroAI",
}

PAGE = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{title}</title>
<meta name="description" content="{description}">
<meta property="og:title" content="{title}">
<style>
@font-face {{ font-family: "Source Serif 4"; src: url(/fonts/source-serif-4.woff2) format("woff2"); font-display: swap; }}
@font-face {{ font-family: "Instrument Sans"; src: url(/fonts/instrument-sans.woff2) format("woff2"); font-display: swap; }}
* {{ box-sizing: border-box; }}
body {{ margin: 0; }}
img {{ display: block; width: 100%; height: auto; }}
{style}
</style>
</head>
<body>
{body}
</body>
</html>
"""

# The background is the one Excalidraw gives a dark drawing, so the drawing has no visible edge.
# A drawing is as big as fits in the window without scrolling. The way home is a dim icon in the bottom left
# corner, 44px square. Either the sides or the bottom stay clear for it, whichever leaves more room.
NOTES_STYLE = """:root { color-scheme: dark; --zoom: 1; }
body { background: #121212; }
nav { position: fixed; bottom: 0; left: 0; }
nav a { display: block; padding: 12px; color: #6a6a6a; transition: color .15s; }
nav a:hover, nav a:focus-visible { color: #eeede7; }
nav a:focus-visible { outline: 2px dashed #b4a9ff; outline-offset: -6px; }
nav svg { display: block; }
.zoomed nav { display: none; }
main div {
  --fit: max(min(100vw - 88px, 100dvh * var(--ratio)), min(100vw - 16px, (100dvh - 44px) * var(--ratio)));
  --space: calc(100dvh - var(--fit) / var(--ratio));
  min-height: 100dvh; padding-top: max(0px, min(var(--space) / 2, var(--space) - 44px));
}
main img { width: calc(var(--fit) * var(--zoom)); margin: 0 auto; cursor: zoom-in; touch-action: pan-x pan-y pinch-zoom; user-select: none; }
.zoomed main div { width: max-content; min-width: 100%; padding-top: 0; }
.zoomed main img { cursor: zoom-out; }
.zoomed main img:active { cursor: grabbing; }
h1 { position: absolute; width: 1px; height: 1px; margin: 0; overflow: hidden; clip-path: inset(50%); }"""

# Pinching to zoom is the browser's own. This adds the rest: click a spot to zoom in on it and click again
# to go back, drag to move around, and the + - 0 keys.
NOTES_SCRIPT = """<script>
const root = document.documentElement;
let zoom = 1, drag = null, dragged = false;

// Change the zoom and keep the point (x, y) of the drawing where it is on the screen.
function setZoom(next, img, x, y) {
  const before = img.getBoundingClientRect();
  zoom = next < 1.01 ? 1 : Math.min(8, next);
  root.style.setProperty('--zoom', zoom);
  root.classList.toggle('zoomed', zoom > 1);
  const after = img.getBoundingClientRect();
  scrollBy(after.left + (x - before.left) / before.width * after.width - x,
           after.top + (y - before.top) / before.height * after.height - y);
}

for (const img of document.querySelectorAll('main img')) {
  img.addEventListener('click', e => { if (!dragged) setZoom(zoom > 1 ? 1 : 3, img, e.clientX, e.clientY); });
  img.addEventListener('pointerdown', e => {
    dragged = false;
    if (e.pointerType === 'mouse' && e.button === 0 && zoom > 1) {
      drag = { x: e.clientX, y: e.clientY };
      img.setPointerCapture(e.pointerId);
    }
  });
  img.addEventListener('pointermove', e => {
    if (!drag || (!dragged && Math.hypot(e.clientX - drag.x, e.clientY - drag.y) < 4)) return;
    dragged = true;
    scrollBy(drag.x - e.clientX, drag.y - e.clientY);
    drag = { x: e.clientX, y: e.clientY };
  });
  for (const end of ['pointerup', 'pointercancel']) img.addEventListener(end, () => { drag = null; });
}

addEventListener('keydown', e => {
  const next = { '+': zoom * 1.5, '=': zoom * 1.5, '-': zoom / 1.5, '0': 1, 'Escape': 1 }[e.key];
  if (next === undefined || e.altKey) return;
  e.preventDefault();
  const x = innerWidth / 2, y = innerHeight / 2, at = document.elementFromPoint(x, y);
  setZoom(next, at && at.matches('main img') ? at : document.querySelector('main img'), x, y);
});
</script>"""

HOME_STYLE = """:root { color-scheme: light dark; --paper: #faf9f5; --ink: #141413; --soft: #30302e; --muted: #6b6a63; --line: #e5e2d7; --accent: #5b4fc9; }
@media (prefers-color-scheme: dark) { :root { --paper: #1b1a18; --ink: #eeede7; --soft: #cfcdc4; --muted: #a3a197; --line: #353430; --accent: #b4a9ff; } }
body { background: var(--paper); color: var(--ink); font-family: "Source Serif 4", Georgia, serif; }
main { max-width: 1024px; margin: 0 auto; padding: clamp(40px, 7vw, 80px) 16px 96px; }
a { color: inherit; }
a:focus-visible { outline: 2px dashed var(--accent); outline-offset: 4px; }
h1, h2, h3 { margin: 0; font-weight: 400; }
h1 { font-size: clamp(2.6rem, 6.4vw, 3.9rem); line-height: 1.05; letter-spacing: -.02em; text-wrap: balance; }
header p { max-width: 42rem; margin: 28px 0 0; color: var(--soft); font-size: 1.2rem; line-height: 1.625; }
header a { text-decoration: underline 1px color-mix(in srgb, var(--ink) 30%, transparent); text-underline-offset: 4px; }
header a:hover { text-decoration-color: var(--ink); }
section { display: grid; gap: 20px 40px; margin-top: 48px; padding-top: 32px; border-top: 1px solid var(--line); }
h2 { color: var(--muted); font-size: 1.3rem; line-height: 1.375; }
h2 span { display: block; margin-top: 4px; font: 14px/20px "Instrument Sans", sans-serif; }
ul { display: grid; gap: 40px 32px; margin: 0; padding: 0; list-style: none; }
li a { display: block; text-decoration: none; }
h3 { margin-bottom: 14px; font-size: 1.45rem; line-height: 1.375; text-wrap: balance; }
li img { border: 1px solid var(--line); border-radius: 6px; background: #121212; }
li a:hover h3 { text-decoration: underline 1px; text-underline-offset: 4px; }
@media (min-width: 768px) {
  section { grid-template-columns: 9rem minmax(0, 1fr); padding-top: 40px; }
  ul { grid-template-columns: 1fr 1fr; }
  li { display: grid; align-content: end; }
  li:only-child { grid-column: 1 / -1; }
}"""

HOME_ICON = ('<svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" '
             'stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">'
             '<path d="M5 12H3l9-9 9 9h-2M5 12v7a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2v-7"/></svg>')


def render(title, description, style, body):
    return PAGE.format(title=escape(title), description=escape(description), style=style, body=body)


def read_titles(folder):
    """Lecture titles by page path."""
    with (folder / "notes.csv").open(encoding="utf-8", newline="") as f:
        return {row["page"]: row["title"] for row in csv.DictReader(f)}


def find_drawings(folder):
    """Drawings by page path: the main one first, then _Video2, _Video3 and so on."""
    found = {}
    for svg in folder.rglob("*.svg"):
        path = svg.relative_to(folder)
        if path.parts[0] == "assets":
            continue
        stem, number = re.fullmatch(r"(.+?)(?:_Video(\d+))?", path.stem).groups()
        found.setdefault((path.parent / stem).as_posix(), []).append((int(number or 0), path.as_posix()))
    return {page: [path for _, path in sorted(found[page])] for page in sorted(found, key=natural)}


def natural(text):
    """Sort key that puts Tutorial2 before Tutorial10."""
    return [int(part) if part.isdigit() else part for part in re.split(r"(\d+)", text)]


def size(course, path):
    """Width and height of a drawing, from its <svg> tag."""
    tag = (ROOT / course / path).read_text(encoding="utf-8").partition("<svg")[2].partition(">")[0]
    return [re.search(rf'\b{side}="([\d.]+)"', tag)[1] for side in ("width", "height")]


def image(course, path, alt, lazy=False):
    """An <img> with the drawing's own size, so the page keeps its place while the drawing loads."""
    width, height = size(course, path)
    return (f'<img src="/{escape(path)}" width="{width}" height="{height}" alt="{escape(alt)}" draggable="false"'
            f'{" loading=lazy" if lazy else ""}>')


def notes_page(course, title, drawings):
    images = "\n".join(f'<div style="--ratio: calc({" / ".join(size(course, path))})">'
                       f'{image(course, path, f"Drawn notes: {title}")}</div>' for path in drawings)
    return render(f"{title} | {COURSES[course]} notes", f"Drawn notes: {title}.", NOTES_STYLE,
                  f'<nav><a href="/" title="Home" aria-label="Home">{HOME_ICON}</a></nav>\n<main>\n<h1>{escape(title)}</h1>\n{images}\n</main>\n{NOTES_SCRIPT}')


def day_heading(day):
    """W0D0_NeuroVideoSeries becomes "Neuro Video Series" with a small W0D0 under it."""
    code, _, name = day.partition("_")
    name = re.sub(r"(?<=[a-z])(?=[A-Z])", " ", name)
    return f"<h2>{escape(name)} <span>{escape(code)}</span></h2>" if name else f"<h2>{escape(code)}</h2>"


def home_page(course, notes):
    """Every notes page, grouped by course day. notes has (page, title, first drawing) in course order."""
    body = [f"<main>\n<header>\n<h1>{escape(COURSES[course])}</h1>",
            f"<p>My notes on <a href=\"https://{course}.neuromatch.io/\">Neuromatch Academy's course</a>, "
            f"drawn one lecture at a time.</p>\n</header>"]
    for day, group in groupby(notes, key=lambda note: note[0].split("/")[1]):
        body.append(f"<section>\n{day_heading(day)}\n<ul>")
        for page, title, drawing in group:
            body.append(f'<li><a href="/{escape(page)}.html"><h3>{escape(title)}</h3>'
                        f'{image(course, drawing, "", lazy=page != notes[0][0])}</a></li>')
        body.append("</ul>\n</section>")
    body.append("</main>")
    return render(f"{COURSES[course]} notes", f"Drawn notes on Neuromatch Academy's {COURSES[course]} course.",
                  HOME_STYLE, "\n".join(body))


def missing_page(course):
    """Shown for a lecture without notes. The script points its link at that same lecture."""
    site = f"https://{course}.neuromatch.io"
    return render("No notes here yet", f"No {COURSES[course]} notes at this address yet.", HOME_STYLE,
                  f"<main>\n<header>\n<h1>No notes here yet</h1>\n"
                  f'<p><a id="lecture" href="{site}/">See the lecture on Neuromatch</a> or go '
                  f'<a href="/">home</a>.</p>\n</header>\n</main>\n'
                  f"<script>document.getElementById('lecture').href = "
                  f"'{site}' + location.pathname.replace(/\\.svg$/, '.html');</script>")


def build(course):
    folder, out = ROOT / course, ROOT / "_site" / course
    shutil.rmtree(out, ignore_errors=True)
    out.mkdir(parents=True)
    shutil.copytree(ROOT / "fonts", out / "fonts")
    for svg in folder.rglob("*.svg"):
        target = out / svg.relative_to(folder)
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(svg, target)

    titles, notes = read_titles(folder), []
    for page, drawings in find_drawings(folder).items():
        title = titles.get(page) or page.rsplit("/", 1)[-1].replace("_", " ")
        notes.append((page, title, drawings[0]))
        (out / f"{page}.html").write_text(notes_page(course, title, drawings), encoding="utf-8")
    (out / "index.html").write_text(home_page(course, notes), encoding="utf-8")
    (out / "404.html").write_text(missing_page(course), encoding="utf-8")
    # Cloudflare serves only exact file names, so map the home page and addresses without .html.
    redirects = ["/ /index.html 200"] + [f"/{page} /{page}.html 301" for page, _, _ in notes]
    (out / "_redirects").write_text("\n".join(redirects) + "\n", encoding="utf-8")

    print(f"{course}: {len(notes)} notes page(s) in {out.relative_to(ROOT)}")
    pages = {page for page, _, _ in notes}
    for page in sorted(titles.keys() - pages):
        print(f"  no drawing yet: {course}/{page}.svg")
    for page in sorted(pages - titles.keys()):
        print(f"  no title yet: add {page} to {course}/notes.csv")


if __name__ == "__main__":
    for name in sys.argv[1:] or [c for c in COURSES if (ROOT / c).is_dir()]:
        if name not in COURSES:
            sys.exit(f"Unknown course {name!r}. Pick from: {', '.join(COURSES)}")
        build(name)
