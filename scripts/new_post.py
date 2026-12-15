#!/usr/bin/env python3
"""
New-post scaffolder for Patterns in Code and Culture
----------------------------------------------------
Generates a ready-to-fill Markdown note in `content/notes/published/<slug>.md`
with the frontmatter fields laid out as placeholders (with examples) and a clear
body area where you paste your article / memo / write-up.

Fill the placeholders, drop your Markdown into the body, set `status: "published"`,
then run `python3 scripts/build_blog.py` to render and index it.

Dependencies: Python 3.8+ (standard library only — no `markdown` needed).

Usage:
    python3 scripts/new_post.py                     # placeholder slug, you rename later
    python3 scripts/new_post.py my-note-slug        # sets slug + filename
    python3 scripts/new_post.py my-note-slug --title "Debugging a Linux memory leak"
    python3 scripts/new_post.py leak --pillar student-to-systems --tags "linux,c,valgrind"
    python3 scripts/new_post.py leak --body-file draft.md   # drop an existing .md in as the body
    cat draft.md | python3 scripts/new_post.py leak --body-file -   # ... or from stdin
    python3 scripts/new_post.py leak --force        # overwrite if the file already exists
"""

import argparse
import re
import sys
from datetime import date
from pathlib import Path

# Keep in sync with PILLARS in build_blog.py.
PILLARS = {
    "student-to-systems": "Tech/IT, AI, research, tools, systems thinking",
    "fields-to-models": "Agriculture, startups, farming technology",
    "beyond-the-herd": "Society, psychology, human behaviour",
    "working-memory": "Meta-journal: ideas, mindset shifts, revisited lessons",
}
DEFAULT_PILLAR = "working-memory"

# Placeholder markers (so an unfilled template is easy to spot and easy to grep).
PH_TITLE = "<TITLE — e.g. Debugging a Linux memory leak>"
PH_SLUG = "<slug-lowercase-with-hyphens>"
PH_SUMMARY = "<One or two sentences shown on the post card — e.g. How I traced a leak with Valgrind and fixed it.>"
PH_TAGS = ["tag1", "tag2", "tag3"]
PH_BODY = "<!-- PASTE YOUR MARKDOWN HERE, then delete this line. -->"


def slugify(text: str) -> str:
    """Lowercase, hyphenate, strip to a URL-safe slug."""
    text = text.strip().lower()
    text = re.sub(r"[^a-z0-9]+", "-", text)
    return text.strip("-")


def render_tags(tags) -> str:
    """Render a Python list of tags as a JSON-ish array the build parser accepts."""
    return "[" + ", ".join(f'"{t}"' for t in tags) + "]"


def build_template(title, slug, date_str, pillar, tags, summary, status, body) -> str:
    pillar_options = " | ".join(PILLARS.keys())
    heading = title if title != PH_TITLE else "<TITLE — same as above; this is the heading shown on the page>"
    return f"""---
# Fill every field below, then set status to "published".
# pillar must be one of: {pillar_options}
title: "{title}"
slug: "{slug}"
date: "{date_str}"
pillar: "{pillar}"
tags: {render_tags(tags)}
summary: "{summary}"
status: "{status}"
---

# {heading}

{body}
"""


DEFAULT_BODY_GUIDE = f"""<!--
  Paste your Markdown article / memo / write-up below, then delete this comment
  and the <...> placeholders above (title, slug, summary) once filled.
  Standard Markdown works: ## headings, **bold**, `inline code`, fenced code
  blocks, tables, - lists, [links](https://example.com) and footnotes[^1].
-->

{PH_BODY}
"""


def read_body(body_file: str) -> str:
    """Read body from a file path, or from stdin when body_file == '-'."""
    if body_file == "-":
        return sys.stdin.read().rstrip() + "\n"
    p = Path(body_file)
    if not p.is_file():
        sys.exit(f"[new_post] --body-file not found: {body_file}")
    return p.read_text(encoding="utf-8").rstrip() + "\n"


def main():
    parser = argparse.ArgumentParser(
        description="Scaffold a new blog note with placeholder frontmatter + a body paste area."
    )
    parser.add_argument("slug", nargs="?", help="Post slug (lowercase-with-hyphens). Also used as the filename.")
    parser.add_argument("--title", help="Post title. If given without a slug, the slug is derived from it.")
    parser.add_argument("--pillar", choices=list(PILLARS.keys()),
                        help=f"Pillar section (default: {DEFAULT_PILLAR}).")
    parser.add_argument("--tags", help="Comma-separated tags, e.g. \"linux,c,valgrind\".")
    parser.add_argument("--summary", help="Short card summary.")
    parser.add_argument("--date", help="Publish date YYYY-MM-DD (default: today).")
    parser.add_argument("--status", default="draft", choices=["draft", "published"],
                        help="Initial status (default: draft, so it is not built until you're ready).")
    parser.add_argument("--body-file", help="Path to a Markdown file to use as the body, or '-' for stdin.")
    parser.add_argument("--force", action="store_true", help="Overwrite the target file if it already exists.")
    parser.add_argument("--root", default=None, help="Repo root (default: auto-detected from this script's location).")
    args = parser.parse_args()

    base_dir = Path(args.root).resolve() if args.root else Path(__file__).resolve().parent.parent
    published_dir = base_dir / "content" / "notes" / "published"
    published_dir.mkdir(parents=True, exist_ok=True)

    # Resolve each field: explicit flag > derived > placeholder.
    title = args.title if args.title else PH_TITLE
    if args.slug:
        slug = slugify(args.slug)
    elif args.title:
        slug = slugify(args.title)
    else:
        slug = PH_SLUG

    date_str = args.date if args.date else date.today().isoformat()
    pillar = args.pillar if args.pillar else DEFAULT_PILLAR
    tags = [t.strip() for t in args.tags.split(",") if t.strip()] if args.tags else PH_TAGS
    summary = args.summary if args.summary else PH_SUMMARY
    body = read_body(args.body_file) if args.body_file else DEFAULT_BODY_GUIDE

    # Filename: real slug -> <slug>.md; placeholder slug -> dated draft name.
    filename = f"{slug}.md" if slug != PH_SLUG else f"new-post-{date_str}.md"
    out_path = published_dir / filename

    if out_path.exists() and not args.force:
        sys.exit(f"[new_post] {out_path.relative_to(base_dir)} already exists. "
                 f"Use --force to overwrite, or pick another slug.")

    out_path.write_text(
        build_template(title, slug, date_str, pillar, tags, summary, args.status, body),
        encoding="utf-8",
    )

    print(f"[new_post] Created {out_path.relative_to(base_dir)}")
    print("[new_post] Next:")
    print("  1. Open the file and fill the <...> placeholders (title, slug, summary, tags).")
    if pillar == DEFAULT_PILLAR and not args.pillar:
        print(f"  2. Pick a pillar (currently '{DEFAULT_PILLAR}'): {', '.join(PILLARS.keys())}.")
    else:
        print(f"  2. Pillar set to '{pillar}'.")
    print("  3. Paste your Markdown into the body area.")
    print('  4. Set status: "published".')
    print("  5. Build:  python3 scripts/build_blog.py")


if __name__ == "__main__":
    main()
