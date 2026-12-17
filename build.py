"""Build the notes sites: one page for each lecture that has a drawing.

Run: python3 build.py              every course
     python3 build.py compneuro    one course

Each course folder is one site, with the same paths as the course's own site:

  lecture  https://compneuro.neuromatch.io/tutorials/<day>/student/<lecture>.html
  drawing  compneuro/tutorials/<day>/student/<lecture>.svg
  notes    https://compneuro.bkowshik.in/tutorials/<day>/student/<lecture>.html

A second drawing for the same lecture ends in _Video2, _Video3 and so on. SVGs in assets/ are
published too, but get no page of their own.

<course>/notes.csv has one row per post on X. It gives a lecture's page its title and its links to
the posts. A drawing without a row still gets a page.

The sites are written to _site/<course>. Cloudflare builds and serves them: see wrangler.jsonc.
"""
import csv
import re
import shutil
import sys
from datetime import date
from html import escape
from pathlib import Path

ROOT = Path(__file__).resolve().parent
COURSES = {
    "compneuro": "Computational Neuroscience",
    "deeplearning": "Deep Learning",
    "neuroai": "NeuroAI",
}
DAYS = 200

PAGE = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{title}</title>
<meta name="description" content="{description}">
<meta property="og:title" content="{title}">
<meta property="og:description" content="{description}">
<style>
:root {{ color-scheme: light dark; }}
body {{ margin: 0 auto; max-width: 1600px; padding: 24px; font: 17px/1.5 system-ui, sans-serif; }}
h1 {{ margin: 0; font-size: 28px; line-height: 1.25; }}
p {{ margin: 8px 0; }}
img {{ display: block; width: 100%; height: auto; margin: 24px 0; }}
</style>
</head>
<body>
{body}
</body>
</html>
"""


def link(url, text):
    return f'<a href="{escape(url)}">{escape(text)}</a>'


def render(title, description, body):
    return PAGE.format(title=escape(title), description=escape(description), body=body)


def read_posts(folder):
    """Posts on X by page path, in the order they are listed."""
    posts = {}
    path = folder / "notes.csv"
    if path.exists():
        with path.open(encoding="utf-8", newline="") as f:
            for row in csv.DictReader(f):
                posts.setdefault(row["page"], []).append(row)
    return posts


def find_drawings(folder):
    """Drawings by page path: the main one first, then _Video2, _Video3 and so on."""
    found = {}
    for svg in folder.rglob("*.svg"):
        path = svg.relative_to(folder)
        if path.parts[0] == "assets":
            continue
        stem, number = re.fullmatch(r"(.+?)(?:_Video(\d+))?", path.stem).groups()
        found.setdefault((path.parent / stem).as_posix(), []).append((int(number or 0), path.name))
    return {page: [name for _, name in sorted(found[page])] for page in sorted(found, key=natural)}


def natural(text):
    """Sort key that puts Tutorial2 before Tutorial10."""
    return [int(part) if part.isdigit() else part for part in re.split(r"(\d+)", text)]


def lecture_page(course, page, title, drawings, posts):
    body = [f"<h1>{escape(title)}</h1>"]
    body.append(f"<p>My notes on {link(f'https://{course}.neuromatch.io/{page}.html', 'this lecture')} "
                f"from Neuromatch Academy's {escape(COURSES[course])} course.</p>")
    for post in posts:
        day = date.fromisoformat(post["date"])
        when = f"{day:%B} {day.day}, {day.year}"
        body.append(f"<p>Day {escape(post['day'])}/{DAYS}: {link(post['post'], f'post on X, {when}')}</p>")
    for i, name in enumerate(drawings, 1):
        alt = f"Drawn notes for {title}" + (f", part {i}" if len(drawings) > 1 else "")
        body.append(f'<a href="{escape(name)}"><img src="{escape(name)}" alt="{escape(alt)}"></a>')
    body.append(f"<p>{link('/', 'All notes')}</p>")
    return render(f"{title} | {COURSES[course]} notes",
                  f"Drawn notes for {title}, a lecture in Neuromatch Academy's {COURSES[course]} course.",
                  "\n".join(body))


def index_page(course, titles):
    items = "\n".join(f"<li>{link(f'/{page}.html', title)}</li>" for page, title in titles.items())
    body = (f"<h1>{escape(COURSES[course])} notes</h1>\n"
            f"<p>My drawn notes on {link(f'https://{course}.neuromatch.io/', 'the Neuromatch Academy course')}. "
            f"On any lecture page, change neuromatch.io to bkowshik.in in the address to get its notes.</p>\n"
            f"<ul>\n{items}\n</ul>")
    return render(f"{COURSES[course]} notes",
                  f"Drawn notes on Neuromatch Academy's {COURSES[course]} course.", body)


def missing_page(course):
    """Shown for a lecture without notes. The script points its link at that same lecture."""
    home = f"https://{course}.neuromatch.io"
    body = (f"<h1>No notes here yet</h1>\n"
            f'<p><a id="lecture" href="{home}/">Open this page on Neuromatch</a></p>\n'
            f"<p>{link('/', 'All notes')}</p>\n"
            f"<script>document.getElementById('lecture').href = "
            f"'{home}' + location.pathname.replace(/\\.svg$/, '.html');</script>")
    return render("No notes here yet", f"No {COURSES[course]} notes at this address yet.", body)


def build(course):
    folder, out = ROOT / course, ROOT / "_site" / course
    shutil.rmtree(out, ignore_errors=True)
    out.mkdir(parents=True)
    for svg in folder.rglob("*.svg"):
        target = out / svg.relative_to(folder)
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(svg, target)

    posts, titles = read_posts(folder), {}
    for page, drawings in find_drawings(folder).items():
        rows = posts.get(page, [])
        titles[page] = rows[0]["title"] if rows else page.rsplit("/", 1)[-1].replace("_", " ")
        html = lecture_page(course, page, titles[page], drawings, rows)
        (out / f"{page}.html").write_text(html, encoding="utf-8")
    (out / "index.html").write_text(index_page(course, titles), encoding="utf-8")
    (out / "404.html").write_text(missing_page(course), encoding="utf-8")
    # Cloudflare serves only exact file names, so map the home page and addresses without .html.
    redirects = ["/ /index.html 200"] + [f"/{page} /{page}.html 301" for page in titles]
    (out / "_redirects").write_text("\n".join(redirects) + "\n", encoding="utf-8")

    print(f"{course}: {len(titles)} lecture page(s) in {out.relative_to(ROOT)}")
    for page in posts.keys() - titles.keys():
        print(f"  no drawing yet: {course}/{page}.svg")


if __name__ == "__main__":
    for name in sys.argv[1:] or [c for c in COURSES if (ROOT / c).is_dir()]:
        if name not in COURSES:
            sys.exit(f"Unknown course {name!r}. Pick from: {', '.join(COURSES)}")
        build(name)
