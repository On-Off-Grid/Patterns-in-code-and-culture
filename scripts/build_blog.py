#!/usr/bin/env python3
"""
Static-site build for Patterns in Code and Culture
--------------------------------------------------
Wraps every page in the shared shell (templates/base.html) — the header, nav,
footer and theme logic live there ONCE — and generates:

  index.html            home (masthead + featured + recent + pillars + about)
  blog.html             the archive, grouped by pillar (quiet empty states)
  pillars.html          pillars overview (from the PILLARS config)
  pillar/<slug>.html    one page per pillar
  about.html, now.html, 404.html
  content/posts/<slug>.html   one page per published Markdown note
  feed.xml, sitemap.xml

Design notes
  * Shell is a single source (base.html); pages are content injected into it.
  * Pillars are defined ONCE here; new_post.py mirrors them. Old pillar slugs
    are mapped via ALIASES so existing notes never silently fall back.
  * Injected metadata is HTML-escaped (titles/descriptions can contain & " <).
  * Output is deterministic (sorted inputs, no wall-clock in output) so the
    build is idempotent — running it twice produces identical files.

Deps: Python 3.8+ and `markdown` (pip install markdown).
Usage: python3 scripts/build_blog.py
"""

import argparse
import html as _html
import json
import re
from datetime import datetime
from pathlib import Path
from xml.sax.saxutils import escape as _xml

import markdown

SITE = "https://patterns-in-code-and-culture.pages.dev"
AUTHOR = "Souhail Ouichou"

# ---- Pillars (single source; keep in sync with new_post.py) ----------------
PILLARS = {
    "machine-internals": {
        "n": "01", "title": "Machine Internals",
        "desc": "C, assembly, architecture, memory, operating systems, processes and networking.",
        "blurb": "Notes from inside the machine — the layers most software is built on.",
    },
    "reverse-engineering-security": {
        "n": "02", "title": "Reverse Engineering & Security",
        "desc": "Binary analysis, vulnerability research, controlled exploitation, security experiments and bug bounty.",
        "blurb": "Taking systems apart to understand how they hold — and where they don't.",
    },
    "embedded-connected": {
        "n": "03", "title": "Embedded & Connected Systems",
        "desc": "IoT, firmware, microcontrollers, hardware protocols and device security.",
        "blurb": "Where software meets hardware, and the security of connected devices.",
    },
    "culture-field-notes": {
        "n": "04", "title": "Culture & Field Notes",
        "desc": "Personal reflections, observations, interdisciplinary research, and the relationship between technology and society.",
        "blurb": "The widest pillar — technology, people, and the questions in between.",
    },
}
# Old pillar slugs -> new (keeps already-written notes building correctly).
ALIASES = {
    "beyond-the-herd": "culture-field-notes",
    "student-to-systems": "machine-internals",
    "fields-to-models": "embedded-connected",
    "working-memory": "culture-field-notes",
}
DEFAULT_PILLAR = "culture-field-notes"


def esc(s):
    """Escape for use in an HTML attribute or text node."""
    return _html.escape(s or "", quote=True)


def fmt_date(s):
    if not s:
        return ""
    try:
        return datetime.strptime(s, "%Y-%m-%d").strftime("%B %-d, %Y")
    except ValueError:
        try:
            return datetime.strptime(s, "%Y-%m-%d").strftime("%B %d, %Y")
        except ValueError:
            return s


def rfc822(s):
    try:
        return datetime.strptime(s, "%Y-%m-%d").strftime("%a, %d %b %Y 00:00:00 +0000")
    except ValueError:
        return ""


def resolve_pillar(slug):
    slug = ALIASES.get(slug, slug)
    return slug if slug in PILLARS else DEFAULT_PILLAR


def collect_level2(tokens, out=None):
    """Gather every level-2 heading token, even when nested under an H1."""
    if out is None:
        out = []
    for t in tokens:
        if t.get("level") == 2:
            out.append(t)
        collect_level2(t.get("children", []), out)
    return out


def parse_frontmatter(text):
    """Parse a constrained --- ... --- YAML-ish header; returns (meta, body)."""
    if not text.startswith("---"):
        return {}, text
    parts = text.split("---", 2)
    if len(parts) < 3:
        return {}, text
    meta = {}
    for line in parts[1].strip().splitlines():
        line = line.strip()
        if not line or line.startswith("#") or ":" not in line:
            continue
        key, val = line.split(":", 1)
        key, val = key.strip(), val.strip()
        if val.startswith("[") and val.endswith("]"):
            try:
                val = json.loads(val.replace("'", '"'))
            except Exception:
                val = [v.strip().strip('"').strip("'") for v in val[1:-1].split(",") if v.strip()]
        elif (val[:1] == '"' and val[-1:] == '"') or (val[:1] == "'" and val[-1:] == "'"):
            val = val[1:-1]
        meta[key] = val
    return meta, parts[2].strip()


def render_base(base, *, title, desc, canonical, content, body_class="", og_type="website"):
    out = base
    out = out.replace("{{TITLE}}", esc(title))
    out = out.replace("{{DESC}}", esc(desc))
    out = out.replace("{{CANONICAL}}", esc(canonical))
    out = out.replace("{{OG_TYPE}}", og_type)
    out = out.replace("{{BODY_CLASS}}", body_class)
    out = out.replace("{{CONTENT}}", content)
    return out


# ---- post cards / lists ----------------------------------------------------
def post_card_row(p):
    tags = " ".join("#" + t for t in p.get("tags", []))
    return (
        f'      <a href="/content/posts/{esc(p["slug"])}.html">\n'
        f'        <span class="date">{esc(p["date_fmt"])}</span>\n'
        f'        <span class="title">{esc(p["title"])}<small>{esc(p.get("summary",""))}</small></span>\n'
        f'        <span class="pillar">{esc(PILLARS[p["pillar"]]["title"])}</span>\n'
        f'      </a>'
    )


def arc_item(p):
    return (
        f'        <a class="arc-item" href="/content/posts/{esc(p["slug"])}.html">\n'
        f'          <span class="d">{esc(p["date_fmt"])}</span>\n'
        f'          <span class="t">{esc(p["title"])}<small>{esc(p.get("summary",""))}</small></span>\n'
        f'        </a>'
    )


# ---- page builders ---------------------------------------------------------
def build_home(base, posts):
    featured = posts[0] if posts else None
    recent = posts[:6]
    # pillar counts
    counts = {k: 0 for k in PILLARS}
    for p in posts:
        counts[p["pillar"]] += 1

    if featured:
        feat = (
            '    <section class="section"><div class="container">\n'
            '      <article class="lead">\n'
            '        <div class="lead__cover" aria-hidden="true"><span>&ldquo;</span>'
            f'<small>{esc(PILLARS[featured["pillar"]]["title"])} · Essay</small></div>\n'
            '        <div>\n'
            f'          <p class="lead__kick">Lead feature · {esc(PILLARS[featured["pillar"]]["title"])}</p>\n'
            f'          <h2>{esc(featured["title"])}</h2>\n'
            f'          <p class="lead__by">By {esc(AUTHOR)} · {featured["read"]} min read</p>\n'
            f'          <p>{esc(featured.get("summary",""))}</p>\n'
            f'          <a class="readmore" href="/content/posts/{esc(featured["slug"])}.html">Continue reading →</a>\n'
            '        </div>\n'
            '      </article>\n'
            '    </div></section>\n'
        )
        recent_rows = "\n".join(post_card_row(p) for p in recent)
        recent_block = (
            '    <section class="section"><div class="container">\n'
            '      <p class="kicker" style="margin-bottom:0.4rem">Recent writing &amp; working memory</p>\n'
            '      <h2 style="margin-bottom:1.2rem">Latest entries</h2>\n'
            f'      <div class="recent">\n{recent_rows}\n      </div>\n'
            '      <p class="note">The archive is young — notes on machine internals, reverse engineering and embedded systems are in progress. It grows in public rather than appearing finished.</p>\n'
            '    </div></section>\n'
        )
    else:
        feat = ""
        recent_block = (
            '    <section class="section"><div class="container">\n'
            '      <p class="note">No entries published yet — the first notes are on their way.</p>\n'
            '    </div></section>\n'
        )

    pillar_cards = []
    for slug, info in PILLARS.items():
        c = counts[slug]
        badge = f'{c} entr' + ("y" if c == 1 else "ies") if c else "Soon"
        live = " live" if c else ""
        pillar_cards.append(
            f'        <a class="pillar-card" href="/pillar/{slug}.html">\n'
            f'          <p class="num">{info["n"]}</p>\n'
            f'          <h3>{esc(info["title"])}</h3>\n'
            f'          <p>{esc(info["desc"])}</p>\n'
            f'          <span class="count{live}">{badge}</span>\n'
            f'        </a>'
        )
    pillars_block = (
        '    <section class="section"><div class="container">\n'
        '      <p class="kicker" style="margin-bottom:0.4rem">The four pillars</p>\n'
        '      <h2 style="margin-bottom:1.4rem">What this journal returns to</h2>\n'
        f'      <div class="pillars-grid">\n' + "\n".join(pillar_cards) + "\n      </div>\n"
        '    </div></section>\n'
    )

    content = (
        feat + recent_block + pillars_block +
        '    <section class="section"><div class="container about-grid">\n'
        '      <div>\n'
        '        <p class="kicker">About the author</p>\n'
        '        <h2>A systems-oriented developer documenting the climb from student to engineer.</h2>\n'
        f'        <p>I\'m {esc(AUTHOR)} — based in Morocco, working up from C and assembly toward reverse engineering, operating systems and embedded security. This journal is the reflective counterpart to my engineering work: what I read, question, and don\'t want time to erase.</p>\n'
        '      </div>\n'
        '      <aside class="xcard">\n'
        '        <p class="kicker">The other half</p>\n'
        '        <h3>Engineering portfolio</h3>\n'
        '        <p>Selected systems and security projects, current focus, and where the work is heading.</p>\n'
        '        <a class="button button-primary" href="https://on-off-grid.github.io/souhail-portfolio/" target="_blank" rel="noopener noreferrer">Visit the portfolio →</a>\n'
        '      </aside>\n'
        '    </div></section>\n'
    )
    return render_base(base, title="Patterns in Code and Culture — a research journal",
                       desc="A working notebook on computer systems, reverse engineering, embedded devices, and the culture around technology.",
                       canonical=SITE + "/", content=content, body_class="nav-home")


def build_archive(base, posts):
    by = {k: [] for k in PILLARS}
    for p in posts:
        by[p["pillar"]].append(p)
    groups = []
    for slug, info in PILLARS.items():
        rows = by[slug]
        inner = (
            f'      <section class="arc-group">\n'
            f'        <div class="arc-group__h"><span class="n">{info["n"]}</span><h2>{esc(info["title"])}</h2></div>\n'
            f'        <p class="arc-group__d">{esc(info["desc"])}</p>\n'
        )
        if rows:
            inner += "\n".join(arc_item(p) for p in rows) + "\n"
        else:
            inner += '        <p class="arc-empty"><b>No entries yet.</b> Notes in progress — this pillar opens as soon as there is something real to show.</p>\n'
        inner += "      </section>"
        groups.append(inner)
    content = (
        '    <div class="container">\n'
        '      <div class="page-head">\n'
        '        <p class="num">Archive</p>\n'
        '        <h1>The archive</h1>\n'
        '        <p>Everything published, grouped by pillar. Empty pillars are shown quietly — the index is built to grow without pretending to be full.</p>\n'
        '      </div>\n'
        + "\n".join(groups) + "\n"
        '    </div>\n'
    )
    return render_base(base, title="Archive — Patterns in Code and Culture",
                       desc="Every published note, grouped by the journal's four pillars.",
                       canonical=SITE + "/blog.html", content=content, body_class="nav-archive")


def build_pillars_overview(base, posts):
    counts = {k: 0 for k in PILLARS}
    for p in posts:
        counts[p["pillar"]] += 1
    cards = []
    for slug, info in PILLARS.items():
        c = counts[slug]
        badge = f'{c} entr' + ("y" if c == 1 else "ies") if c else "Soon"
        live = " live" if c else ""
        cards.append(
            f'        <a class="pillar-card" href="/pillar/{slug}.html">\n'
            f'          <p class="num">{info["n"]}</p>\n'
            f'          <h3>{esc(info["title"])}</h3>\n'
            f'          <p>{esc(info["blurb"])}</p>\n'
            f'          <span class="count{live}">{badge}</span>\n'
            f'        </a>'
        )
    content = (
        '    <div class="container">\n'
        '      <div class="page-head">\n'
        '        <p class="num">Pillars</p>\n'
        '        <h1>The four tracks this journal returns to</h1>\n'
        '        <p>They give the writing structure across technical work, security, hardware and the wider culture — without forcing every idea into one voice.</p>\n'
        '      </div>\n'
        '      <section class="section" style="padding-top:2.5rem">\n'
        f'        <div class="pillars-grid">\n' + "\n".join(cards) + "\n        </div>\n"
        '      </section>\n'
        '    </div>\n'
    )
    return render_base(base, title="Pillars — Patterns in Code and Culture",
                       desc="The four editorial pillars: machine internals, reverse engineering & security, embedded & connected systems, and culture & field notes.",
                       canonical=SITE + "/pillars.html", content=content, body_class="nav-pillars")


def build_pillar_page(base, slug, posts):
    info = PILLARS[slug]
    rows = [p for p in posts if p["pillar"] == slug]
    if rows:
        body = f'        <p class="kicker" style="margin-bottom:1rem">{len(rows)} entr' + ("y" if len(rows) == 1 else "ies") + '</p>\n'
        body += '        <div class="recent">\n' + "\n".join(post_card_row(p) for p in rows) + "\n        </div>\n"
    else:
        body = ('        <p class="arc-empty" style="border-top:0"><b>No entries yet.</b> '
                'This pillar opens with a short in-progress state until its first note lands — so an empty pillar never looks like active content.</p>\n')
    content = (
        '    <div class="container">\n'
        '      <div class="page-head">\n'
        f'        <p class="num">Pillar {info["n"]}</p>\n'
        f'        <h1>{esc(info["title"])}</h1>\n'
        f'        <p>{esc(info["desc"])}</p>\n'
        '      </div>\n'
        '      <section class="section" style="padding-top:2.5rem">\n'
        + body +
        '        <p style="margin-top:1.6rem"><a class="button button-secondary" href="/blog.html">Browse the full archive</a></p>\n'
        '      </section>\n'
        '    </div>\n'
    )
    return render_base(base, title=f'{info["title"]} — Patterns in Code and Culture',
                       desc=info["desc"], canonical=f"{SITE}/pillar/{slug}.html",
                       content=content, body_class="nav-pillars")


def build_post(base, p, prev_p, next_p):
    info = PILLARS[p["pillar"]]
    # TOC from level-2 headings (recursive, in case an H1 slipped through)
    toc = collect_level2(p["toc_tokens"])
    toc_side = toc_mob = ruler = ""
    if toc:
        toc_side = (
            '        <aside class="post-toc" aria-label="Contents">\n'
            f'          <p class="post-toc__label">{esc(p["title"])}</p>\n'
            '          <ol>\n'
            + "\n".join(f'            <li><a href="#{esc(t["id"])}">{esc(t["name"])}</a></li>' for t in toc)
            + "\n          </ol>\n        </aside>\n"
        )
        toc_mob = (
            '          <details class="post-toc-m"><summary>Contents</summary>\n'
            '            <ol>\n'
            + "\n".join(f'              <li><a href="#{esc(t["id"])}">{esc(t["name"])}</a></li>' for t in toc)
            + "\n            </ol>\n          </details>\n"
        )
        n = len(toc)
        marks = "\n".join(
            f'            <li style="top:{round((i + 0.5) / n * 100)}%">{_roman(i + 1)}</li>'
            for i in range(n)
        )
        ruler = (
            '        <aside class="post-ruler" aria-hidden="true">\n'
            f'          <ol>\n{marks}\n            <span class="mark" id="rulerMark"></span>\n          </ol>\n'
            '        </aside>\n'
        )

    if prev_p:
        prevnext_l = f'<a href="/content/posts/{esc(prev_p["slug"])}.html">← {esc(prev_p["title"])}</a>'
    else:
        prevnext_l = '<span class="dim">← This is the first entry</span>'
    prevnext_r = (f'<a href="/content/posts/{esc(next_p["slug"])}.html">{esc(next_p["title"])} →</a>'
                  if next_p else '<a href="/blog.html">All writing →</a>')

    content = (
        '    <div class="container post-layout">\n'
        '      <a class="post-back" href="/blog.html">← All writing</a>\n'
        '      <div class="post-grid">\n'
        + toc_side +
        '        <article class="post-main">\n'
        '          <header class="post-header">\n'
        '            <p class="post-label">Essay · Field note</p>\n'
        f'            <h1>{esc(p["title"])}</h1>\n'
        f'            <p class="post-sub">{esc(p.get("summary",""))}</p>\n'
        '            <div class="post-meta">'
        f'<span class="pill">{esc(info["title"])}</span>'
        f'<span>{esc(p["date_fmt"])}</span><span>· {p["read"]} min read</span>'
        f'<span>· by {esc(AUTHOR)}</span></div>\n'
        '          </header>\n'
        + toc_mob +
        f'          <div class="post-content">\n{p["body_html"]}\n          </div>\n'
        '          <footer class="post-footer">\n'
        f'            <nav class="prevnext" aria-label="Article navigation">{prevnext_l}{prevnext_r}</nav>\n'
        '            <div class="authorcard"><span class="authorcard__av" aria-hidden="true">S</span>'
        f'<div><b>{esc(AUTHOR)}</b><p>Systems-oriented developer — C, assembly, reverse engineering and embedded security.</p>'
        '<a href="https://on-off-grid.github.io/souhail-portfolio/" target="_blank" rel="noopener noreferrer">Portfolio ↗</a> · '
        '<a href="https://github.com/On-Off-Grid" target="_blank" rel="noopener noreferrer">GitHub ↗</a></div></div>\n'
        '          </footer>\n'
        '        </article>\n'
        + ruler +
        '      </div>\n'
        '    </div>\n'
    )
    return render_base(base, title=f'{p["title"]} — Patterns in Code and Culture',
                       desc=p.get("summary", ""), canonical=f'{SITE}/content/posts/{p["slug"]}.html',
                       content=content, body_class="reading", og_type="article")


def _roman(n):
    vals = [(10, "X"), (9, "IX"), (5, "V"), (4, "IV"), (1, "I")]
    out = ""
    for v, s in vals:
        while n >= v:
            out += s
            n -= v
    return out


def build_about(base):
    content = (
        '    <div class="container">\n'
        '      <div class="page-head"><p class="num">About</p>\n'
        '        <h1>Where I document how my thinking evolves.</h1>\n'
        '        <p>A personal journal in public — tracking what I learn across systems, security, hardware and the culture of technology, while growing from student to engineer.</p>\n'
        '      </div>\n'
        '      <section class="section about-grid" style="padding-top:2.5rem">\n'
        '        <div>\n'
        '          <p class="kicker">Who I am</p>\n'
        '          <h2>A learner, builder and observer connecting systems with lived reality.</h2>\n'
        f'          <p>I\'m {esc(AUTHOR)}, based in Morocco. I\'m working up from C and assembly toward reverse engineering, operating systems and embedded/hardware security. I\'m interested in how technology shapes people, how people shape technology, and where those ideas meet the machine.</p>\n'
        '          <p style="margin-top:0.8rem">Some entries are short lab notes; some are longer essays. The goal is not to sound finished — it is to leave a faithful record of how understanding is built.</p>\n'
        '        </div>\n'
        '        <aside class="xcard"><p class="kicker">Elsewhere</p><h3>Engineering portfolio</h3>'
        '<p>Selected systems and security projects, and where the work is heading.</p>'
        '<a class="button button-primary" href="https://on-off-grid.github.io/souhail-portfolio/" target="_blank" rel="noopener noreferrer">Visit the portfolio →</a></aside>\n'
        '      </section>\n'
        '    </div>\n'
    )
    return render_base(base, title="About — Patterns in Code and Culture",
                       desc="About the author and the journal: documenting the climb from student to systems engineer.",
                       canonical=SITE + "/about.html", content=content, body_class="nav-about")


def build_now(base):
    cards = [
        ("01", "Low-level C &amp; x86-64 assembly", "The C/ASM boundary, calling conventions, the stack and memory layout, and reading what the compiler actually emits (Heavy Wizardry 101, in a sandbox)."),
        ("02", "Reverse engineering &amp; exploitation", "Disassembly, static and dynamic analysis, and the fundamentals of exploitation and malware behaviour. Study and labs only, on code I own or am authorized to test."),
        ("03", "Systems &amp; networking depth", "Consolidating sockets, IPC, the network stack, containerized services (Docker, Nginx TLS, PHP-FPM / MariaDB) and secure transport."),
        ("04", "This journal", "Keeping it a lightweight, framework-light logbook — short notes as I learn, rather than polished essays."),
        ("05", "Security foundations", "Secure configuration, network isolation, cryptographic protocols and minimal-attack-surface principles — the defensive counterpart to the offensive study."),
    ]
    grid = "\n".join(
        f'        <article class="pillar-card"><p class="num">{n}</p><h3>{t}</h3><p>{d}</p></article>'
        for n, t, d in cards
    )
    content = (
        '    <div class="container">\n'
        '      <div class="page-head"><p class="num">Current focus</p>\n'
        '        <h1>What I\'m working on now</h1>\n'
        '        <p>A snapshot of my active priorities: going lower into C, assembly and reverse engineering while consolidating systems and networking depth. Inspired by the /now page movement. Last updated December 2026.</p>\n'
        '      </div>\n'
        '      <section class="section" style="padding-top:2.5rem">\n'
        f'        <div class="pillars-grid">\n{grid}\n        </div>\n'
        '      </section>\n'
        '    </div>\n'
    )
    return render_base(base, title="Now — Patterns in Code and Culture",
                       desc="What I'm currently focused on: low-level C, x86-64 assembly, reverse engineering, and systems depth.",
                       canonical=SITE + "/now.html", content=content, body_class="nav-now")


def build_404(base):
    content = (
        '    <div class="container">\n'
        '      <div class="page-head"><p class="num">404</p><h1>Page not found</h1>\n'
        '        <p>The page does not exist or has moved. Return to the <a href="/" style="color:var(--primary)">homepage</a> or the <a href="/blog.html" style="color:var(--primary)">archive</a>.</p></div>\n'
        '    </div>\n'
    )
    return render_base(base, title="404 — Page not found", desc="Page not found.",
                       canonical=SITE + "/404.html", content=content)


def build_feed(posts):
    items = []
    for p in posts:
        items.append(
            "    <item>\n"
            f"      <title>{_xml(p['title'])}</title>\n"
            f"      <link>{SITE}/content/posts/{_xml(p['slug'])}.html</link>\n"
            f"      <guid>{SITE}/content/posts/{_xml(p['slug'])}.html</guid>\n"
            f"      <pubDate>{rfc822(p['date'])}</pubDate>\n"
            f"      <category>{_xml(PILLARS[p['pillar']]['title'])}</category>\n"
            f"      <description>{_xml(p.get('summary',''))}</description>\n"
            "    </item>"
        )
    built = rfc822(posts[0]["date"]) if posts else ""
    return (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<rss version="2.0"><channel>\n'
        "    <title>Patterns in Code and Culture</title>\n"
        f"    <link>{SITE}/</link>\n"
        "    <description>A working notebook on computer systems, reverse engineering, embedded devices, and the culture around technology.</description>\n"
        "    <language>en</language>\n"
        f"    <lastBuildDate>{built}</lastBuildDate>\n"
        + "\n".join(items) + "\n"
        "</channel></rss>\n"
    )


def build_sitemap(posts):
    urls = ["/", "/blog.html", "/pillars.html", "/now.html", "/about.html"]
    urls += [f"/pillar/{s}.html" for s in PILLARS]
    urls += [f"/content/posts/{p['slug']}.html" for p in posts]
    body = "\n".join(f"  <url><loc>{SITE}{u}</loc></url>" for u in urls)
    head = '<?xml version="1.0" encoding="UTF-8"?>\n'
    head += '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
    return head + body + "\n</urlset>\n"


def main():
    ap = argparse.ArgumentParser(description="Build the Patterns in Code and Culture static site.")
    ap.add_argument("--root", default=None, help="Repo root (default: auto from this script).")
    args = ap.parse_args()

    base_dir = Path(args.root).resolve() if args.root else Path(__file__).resolve().parent.parent
    base_html = (base_dir / "templates" / "base.html").read_text(encoding="utf-8")
    published = base_dir / "content" / "notes" / "published"
    posts_out = base_dir / "content" / "posts"
    posts_out.mkdir(parents=True, exist_ok=True)
    (base_dir / "pillar").mkdir(parents=True, exist_ok=True)

    # Parse + render markdown (sorted for determinism)
    posts = []
    for md_file in sorted(published.glob("*.md")):
        meta, body_md = parse_frontmatter(md_file.read_text(encoding="utf-8"))
        if meta.get("status") != "published":
            continue
        # Drop a leading H1 if present — the title comes from frontmatter, and a body
        # H1 would nest every H2 under it (breaking the contents rail).
        body_md = re.sub(r"^\s*#(?!#)\s+.*\n+", "", body_md, count=1)
        md = markdown.Markdown(extensions=["fenced_code", "tables", "footnotes", "attr_list", "toc"])
        body_html = md.convert(body_md)
        slug = meta.get("slug", md_file.stem)
        words = len(re.findall(r"\w+", body_md))
        posts.append({
            "slug": slug,
            "title": meta.get("title", "Untitled"),
            "summary": meta.get("summary", ""),
            "date": meta.get("date", ""),
            "date_fmt": fmt_date(meta.get("date", "")),
            "pillar": resolve_pillar(meta.get("pillar", DEFAULT_PILLAR)),
            "tags": meta.get("tags", []) if isinstance(meta.get("tags", []), list) else [],
            "read": max(1, round(words / 200)),
            "body_html": body_html,
            "toc_tokens": getattr(md, "toc_tokens", []),
        })

    # newest first
    posts.sort(key=lambda p: (p["date"], p["slug"]), reverse=True)

    def write(path, text):
        path.write_text(text, encoding="utf-8")
        print(f"[build] {path.relative_to(base_dir)}")

    write(base_dir / "index.html", build_home(base_html, posts))
    write(base_dir / "blog.html", build_archive(base_html, posts))
    write(base_dir / "pillars.html", build_pillars_overview(base_html, posts))
    write(base_dir / "about.html", build_about(base_html))
    write(base_dir / "now.html", build_now(base_html))
    write(base_dir / "404.html", build_404(base_html))
    for slug in PILLARS:
        write(base_dir / "pillar" / f"{slug}.html", build_pillar_page(base_html, slug, posts))
    # posts: prev = older, next = newer (list is newest-first)
    for i, p in enumerate(posts):
        nxt = posts[i - 1] if i > 0 else None
        prv = posts[i + 1] if i + 1 < len(posts) else None
        write(posts_out / f'{p["slug"]}.html', build_post(base_html, p, prv, nxt))
    write(base_dir / "feed.xml", build_feed(posts))
    write(base_dir / "sitemap.xml", build_sitemap(posts))

    print(f"[build] done — {len(posts)} post(s), {len(PILLARS)} pillars.")


if __name__ == "__main__":
    main()
