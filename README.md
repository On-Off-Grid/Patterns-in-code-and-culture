# Patterns in Code and Culture: Notes of a Self-Aware Engineer

A static personal research journal and engineering notebook — notes across machine
internals, reverse engineering & security, embedded/connected systems, and the
wider culture around technology.

**Live:** https://patterns-in-code-and-culture.pages.dev — hosted free on Cloudflare Pages, auto-deployed on every push to `main`.

> For the full step-by-step maintenance guide (authoring, pillars, build, deploy), see **[WORKFLOW.md](WORKFLOW.md)**.

---

## 🛠️ Build Requirements & Setup

Zero-framework, static-first. A small Python build (`scripts/build_blog.py`) wraps
every page in one shared shell (`templates/base.html`) and renders posts from
Markdown.

### Prerequisites
- **Python 3.8+**
- **Python `markdown` package**:
  ```bash
  pip install markdown
  ```

---

## 🚀 How to Build

1. Scaffold a note with `python3 scripts/new_post.py my-note-slug --title "My Note"`
   (writes placeholder frontmatter + a body paste-area), or add a Markdown file in
   `content/notes/published/<slug>.md` by hand with YAML frontmatter:
   ```yaml
   ---
   title: "My Note Title"
   slug: "my-note-title"
   date: "2026-09-22"
   pillar: "machine-internals"
   tags: ["c", "linux", "memory"]
   summary: "Short excerpt for the post card."
   status: "published"
   ---

   Note content in standard Markdown (use `## Headings` — they become the
   article's contents rail; use `[^1]` footnotes for references)…
   ```

2. Run the build:
   ```bash
   python3 scripts/build_blog.py
   ```

3. The build (deterministic / idempotent) generates, each wrapped in `templates/base.html`:
   - `content/posts/<slug>.html` — one page per published note (with a contents
     rail built from its `##` headings, a reading-progress ruler and footnotes).
   - `index.html` (home), `blog.html` (archive grouped by pillar), `pillars.html`
     (overview), `pillar/<slug>.html` (one per pillar), `about.html`, `now.html`, `404.html`.
   - `feed.xml` (RSS) and `sitemap.xml`.

---

## 🌐 Deployment

Hosted on **Cloudflare Pages** (production branch `main`, framework preset *None*,
build command `pip install markdown && python3 scripts/build_blog.py`, output
directory `/`). **Merging to `main` auto-builds and deploys**; PRs get preview
deployments. The built HTML is committed too, so if the build step ever fails you
can blank the build command in the dashboard and the committed files still serve.
Full details and the submodule pointer-bump step are in [WORKFLOW.md](WORKFLOW.md).

---

## 📂 Architecture & Routing

- **Shared shell (single source):** `templates/base.html` — the head, header/nav,
  footer and theme logic live here once; every page is content injected into it.
- **Build + content:** `scripts/build_blog.py` holds the page builders and the
  pillar config; `scripts/new_post.py` scaffolds notes (keep its `PILLARS` in sync).
- **Pillars:** `machine-internals`, `reverse-engineering-security`,
  `embedded-connected`, `culture-field-notes`. Old slugs are remapped by an alias
  table in the build, so existing notes keep working.
- **Routing:** posts at `/content/posts/<slug>.html`; pillar pages at
  `/pillar/<slug>.html`; archive at `/blog.html`. Links are root-absolute, so the
  site must be served from the domain root (locally: `python3 -m http.server`).

---

## 📖 Operational & Git Workflow

For authoring posts, feature-branch/PR flow, and submodule mechanics under the
umbrella workspace, see **[WORKFLOW.md](WORKFLOW.md)**.
