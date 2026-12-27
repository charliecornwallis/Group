# Cornwallis Group website

The Cornwallis research group website, published with GitHub Pages at
<https://charliecornwallis.github.io/Group/>.

The site is now **edited directly as HTML in this folder**; WordPress is no longer
used. Do **not** run a Simply Static export into this folder again: it would
overwrite every change made since December 2026.

## Updating the site

1. **Ask for the change** (in Hermes): say what needs updating.
2. **Edit.** Pages are plain HTML (`publications/index.html`, `people/index.html`, ...).
   New PDFs and images go in `wp-content/uploads/<year>/<month>/` (reference-library
   PDFs in `wp-content/uploads/library/`). News posts are added with
   `_tools/news.py add` (see below), which keeps the News page, archives,
   "Next post" link, sidebar list and RSS feeds in step.
3. **Check it.** This must finish with "No errors":

       PYTHONPYCACHEPREFIX=/tmp/pycache python3 _tools/check_site.py

4. **Preview it** at <http://127.0.0.1:8000/Group/> (Hermes preview) or
   `python3 _tools/preview.py` (<http://localhost:8000/Group/>).
5. **Approve, commit, push.** After the preview is approved, commit only the changed
   files and push to `main`; GitHub Pages publishes within a few minutes.
   Commit and push are separate, deliberate steps.

## News posts

    python3 _tools/news.py add --slug my-post --title "My post" --date 2027-01-15 \
        --body body.html [--summary "One line for feeds"]

`body.html` holds the post text as HTML paragraphs. The sidebar "News" list on
every page is filled from `assets/news.json` by `assets/news-sidebar.js`, so a new
post changes about nine files rather than every page. Without JavaScript the
sidebar shows an "All news" link.

Changing the top menu or the footer still means editing every page; ask for it as a
single site-wide change.

## History: the old WordPress workflow

Until December 2026 the pages were exported from a local WordPress site with Simply
Static and then fixed with `_tools/postprocess.py`, which re-applied
`_tools/content_fixes.json`. Those tools are kept for reference only.
`_tools/UPSTREAM.md` lists the WordPress changes that were never made upstream.

## Files outside the page folders

| Path | Purpose |
| --- | --- |
| `_tools/` | news tool, site checks and local preview, plus the old post-export fixes (not published, because GitHub Pages skips folders starting with `_`) |
| `assets/news.json`, `assets/news-sidebar.js` | the shared sidebar News list |
| `_tools/content_fixes.json` | old WordPress-era text corrections (history) |
| `_tools/UPSTREAM.md` | WordPress changes never made upstream (history) |
| `404.html` | "page not found" page used by GitHub Pages |

Do not add a `.nojekyll` file without moving `_tools/`, or the tools would be
published too.
