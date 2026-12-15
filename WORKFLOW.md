# Operational & Deployment Workflow Guide

Step-by-step guide for maintaining **Patterns in Code and Culture**: writing and
publishing notes, building the static site, and deploying it.

The blog is a zero-framework static site hosted free on **Cloudflare Pages**.
Every push to `main` on GitHub triggers an automatic rebuild and deploy — there
is no manual server to run.

- **Live site:** https://patterns-in-code-and-culture.pages.dev
- **Repo:** https://github.com/On-Off-Grid/Patterns-in-code-and-culture
- **Local path:** `~/Desktop/PORTFOLIO/From_scratch/Patterns-in-code-and-culture`
  (a submodule of the `PORTFOLIO` umbrella)

---

## 1. Publishing a new write-up (step by step)

### Step 1 — Create the Markdown source

**Quickest:** scaffold the file with the generator, which writes the frontmatter
as placeholders and a body paste-area for you:

```bash
python3 scripts/new_post.py my-note-slug --title "My Note Title"
# then open content/notes/published/my-note-slug.md, fill the <...> placeholders,
# paste your Markdown into the body, and set status: "published".
```
Handy flags: `--pillar <name>`, `--tags "a,b,c"`, `--summary "…"`, `--date YYYY-MM-DD`,
`--body-file draft.md` (or `-` to read the body from stdin), `--force` to overwrite.
Run with no slug to get a dated draft file you rename later. The file starts as
`status: "draft"` so a half-filled template is never built until you're ready.

**Or by hand:** add a new file under `content/notes/published/<slug>.md` with YAML frontmatter:

```yaml
---
title: "Title of My Note"
slug: "my-note-slug"
date: "YYYY-MM-DD"
pillar: "student-to-systems"
tags: ["systems", "linux", "c++"]
summary: "A short 1–2 sentence summary shown on the post card."
status: "published"
---

# Title of My Note

Write the article in standard Markdown…
```

- `status` **must** be `"published"` — the build skips anything else (use
  `"draft"` to keep a note out of the site while you work on it).
- `slug` becomes the URL `/content/posts/<slug>.html`; keep it lowercase-with-hyphens.
- `date` must be `YYYY-MM-DD`; the build formats it for display (e.g. `June 15, 2026`).

### Step 2 — Pick the pillar (which section the post lands in)
The `pillar` field decides which section of `blog.html` the post card appears
under. Use **exactly one** of:

| `pillar` value | Section on the site | For |
| :--- | :--- | :--- |
| `student-to-systems` | From student to systems | Tech/IT, AI, research, tools, systems thinking |
| `fields-to-models` | From fields to models | Agriculture, startups, farming technology |
| `beyond-the-herd` | Beyond the herd | Society, psychology, human behaviour |
| `working-memory` | Working memory | Meta-journal: ideas, mindset shifts, revisited lessons |

An unknown or missing pillar falls back to `working-memory`.

### Step 3 — Build
```bash
cd ~/Desktop/PORTFOLIO/From_scratch/Patterns-in-code-and-culture
pip install markdown           # once, if not already installed
python3 scripts/build_blog.py
```
The build:
- Renders `content/posts/<slug>.html` from your Markdown (fenced code, tables,
  footnotes and attribute lists are supported).
- Formats the date.
- Regenerates the pillar-grouped cards in `blog.html`, between the
  `<!-- POSTS:START -->` and `<!-- POSTS:END -->` markers. **Do not hand-edit
  inside that block** — the build overwrites it every run.

### Step 4 — Preview locally (optional)
```bash
python3 -m http.server 8000
# open http://localhost:8000  — served from the repo root, so the site's
# root-absolute links (/assets, /blog.html, /content/posts/...) resolve correctly
```

### Step 5 — Commit on a feature branch and open a PR
```bash
git checkout main && git pull origin main
git checkout -b feature/post-<slug>
git add content/notes/published/<slug>.md content/posts/<slug>.html blog.html
git commit -m "feat(blog): add <slug> under <pillar>"
git push -u origin feature/post-<slug>
```
Open a PR at https://github.com/On-Off-Grid/Patterns-in-code-and-culture/pulls,
review the diff, and merge. Cloudflare builds a **preview deployment** for the
branch, linked from the PR, so you can see the rendered post before merging.

### Step 6 — Deploy (automatic)
Merging to `main` triggers Cloudflare Pages: it runs the build command and
publishes to https://patterns-in-code-and-culture.pages.dev within a minute or
two. There is no manual deploy step. (The CDN can take an extra moment — hard-
refresh if you don't see the change.)

### Step 7 — Bump the umbrella pointer
The blog is a submodule of `PORTFOLIO`, so after the blog's `main` has your
merged commit, advance the pointer in the umbrella so a fresh
`--recurse-submodules` clone gets the new post:

```bash
cd ~/Desktop/PORTFOLIO/From_scratch/Patterns-in-code-and-culture
git checkout main && git pull origin main
cd ~/Desktop/PORTFOLIO
git add From_scratch/Patterns-in-code-and-culture
git commit -m "umbrella: bump blog pointer to <slug> post"
git push origin main
```
Full submodule rules live in the umbrella's
[git_workflow.md](../../git_workflow.md) → *Post-Change Sync Ritual*.

---

## 2. Editing structural pages (no build needed)

These are hand-edited HTML, not generated from Markdown:

- **Now page** (current focus): `now.html`
- **About / Pillars overview**: `about.html`, `pillars.html`
- **Home**: `index.html`
- **404**: `404.html`
- **Styling**: `assets/css/styles.css`
- **Post template** (wraps every generated post): `post-template.html`

Edit → commit on a feature branch → PR → merge. Cloudflare redeploys on merge.
No `build_blog.py` run is needed **unless** you changed a Markdown note or the
post template.

> If you edit `post-template.html`, re-run `python3 scripts/build_blog.py` so
> existing posts pick up the new template, and commit the regenerated
> `content/posts/*.html`.

---

## 3. Hosting & deployment (Cloudflare Pages)

The blog is served free from Cloudflare Pages, connected to the GitHub repo.

| Setting | Value |
| :--- | :--- |
| Production branch | `main` |
| Framework preset | None |
| Build command | `pip install markdown && python3 scripts/build_blog.py` |
| Build output directory | `/` (repo root — the build writes HTML in place) |
| Production URL | https://patterns-in-code-and-culture.pages.dev |

- **Push to `main`** → production rebuild + deploy.
- **PR / other branch** → a unique preview deployment (linked from the PR).
- Root-absolute links work because Cloudflare serves from the domain root.
- **Fallback:** the built HTML is committed to the repo, so if the build ever
  fails (e.g. `pip` cannot fetch `markdown`), blank the build command in the
  Cloudflare dashboard and it will serve the committed HTML as-is.

Change build settings in: Cloudflare dashboard → **Workers & Pages** →
`patterns-in-code-and-culture` → **Settings → Builds & deployments**.

---

## 4. Git & umbrella notes

- Always work on a **feature branch + PR**; do not commit straight to `main`.
- This repo is a **submodule** of `On-Off-Grid/PORTFOLIO` at
  `From_scratch/Patterns-in-code-and-culture`. For all submodule mechanics
  (detached HEAD, pointer bumps, the full sync ritual, re-pointing remotes),
  the authoritative reference is the umbrella's
  [git_workflow.md](../../git_workflow.md).
- After any merged blog change, bump the umbrella pointer (Step 7 above).
