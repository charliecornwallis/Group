# Changes to make in WordPress

> **Retired, December 2026.** The site is now edited directly as HTML and WordPress is no
> longer used, so nothing here needs doing. Kept as a record only.

`_tools/postprocess.py` patches these after every export. Making them in
WordPress fixes the cause, so the export is clean and the patches become
unnecessary. **Back up the WordPress database first** (for example with Local's
"Export" or `wp db export`).

## 1. Repair the broken upload URLs (the root cause of the missing images)

The database stores image and PDF links as `http://localhost:10003wp-content/...`,
with no `/` after the port. Simply Static cannot rewrite these, so it drops them.
That is why 100+ images lost their `src`, image links lost their `href`, and share
previews pointed to `/Groupwp-content/`.

* With the **Better Search Replace** plugin (Tools > Better Search Replace): search
  `localhost:10003wp-content/` and replace with `localhost:10003/wp-content/`. Select all
  tables, tick "Run as dry run" first, then run it for real.
* Or with WP-CLI: `wp search-replace 'localhost:10003wp-content/' 'localhost:10003/wp-content/' --dry-run`,
  then the same command without `--dry-run`.

Afterwards, delete these broken image blocks, whose files no longer exist:
* "Qinyang gives flash talk at BLAM": the second image (`IMG_4025-2.jpg`)
* "Congratulations to Philip…": the second image (`IMG_3644.jpg`)
* "Well done to Markus, Philip, Maria and Julian…": the empty image

## 2. Turn off WordPress features that cannot work on a static site

* **Comments:** Settings > Discussion, untick "Allow people to submit comments on new
  posts". Then Posts > All Posts > select all > Bulk actions > Edit > Comments: "Do not
  allow". Do the same for Pages.
* **Jetpack carousel comments:** Jetpack > Settings > Writing > Media, turn off comments
  on carousel images.
* **Header search box:** hide it in Appearance > Customise if the Happenstance theme
  offers the option. Otherwise the script removes it.
* **Attachment pages** (one thin page per uploaded image, e.g. `.../img_1715/`). These were
  deleted from this checkout in December 2026. Turn them off so they are not exported again:
  WP-CLI `wp option update wp_attachment_pages_enabled 0` (WordPress 6.4 or later), or the
  Yoast SEO setting "Redirect attachment URLs to the attachment itself". If they reappear,
  `check_site.py` reports them as errors; delete those folders before publishing.
* **Emoji script (optional):** install "Disable Emojis (GDPR friendly)". The script
  removes it anyway.

## 3. Author name

* Users > Profile: set Nickname to "Charlie Cornwallis" and "Display name publicly as" to
  "Charlie Cornwallis".
* Optional: the author address `author/charlie-cornwallisbiol-lu-se/` is derived from
  the login e-mail. Changing it needs WP-CLI
  (`wp user update 1 --user_nicename=charlie-cornwallis`), and the old address stops working.

## 4. Simply Static settings

* Replacing URLs: absolute, `https://charliecornwallis.github.io/Group/`
* Exclude: `wp-json`, `xmlrpc.php`, `wp-comments-post.php`, `?p=`, `?page_id=`.
  The `wp-json` folder was deleted from this checkout in December 2026 (it exposed the
  login name). If an export brings it back, `check_site.py` reports an error; delete it again.
* Local directory: do **not** clear the directory before exporting.

## 5. Research page (Portfolio Gallery plugin)

The plugin's CSS and JavaScript were never exported. The page still shows its text and
photos, but the sort buttons and lightbox do not work, so the script removes them. The
long-term fix is to rebuild the page with ordinary WordPress blocks (Media & Text or
Columns) and deactivate the plugin.

## 6. Text and page updates made in this checkout

Make each of these in WordPress. Once the export already contains the change,
`postprocess.py` reports the rule as "already in place" and it can be deleted from
`_tools/content_fixes.json`.

| Rule | Where to change it in WordPress |
| --- | --- |
| title: Nature capitalised | Posts > 'New paper out in nature' > edit title |
| title: Report in Nature | Posts > edit title |
| title: MSc | Posts: Mart and Tamim > edit titles |
| title: Jan presents | Posts > edit title |
| title: Philip on getting | Posts > edit title (keep slug) |
| title: Well done | Posts > edit title (keep slug) |
| title: averse | Posts > edit title (keep slug) |
| title: Crafoord Foundation | Posts > edit title |
| title: MSc programme | Posts > edit title |
| home: choughs | Meta Slider 'Home' > slide caption |
| home: dad's | Meta Slider 'Home' > slide caption (and image caption in Media) |
| home: midnight | Meta Slider 'Home' > slide caption |
| home: Earth | Pages > Home |
| home: question 2 | Pages > Home |
| research: uncharted | Portfolio Gallery > Evolutionary Innovation description |
| research: multicellularity | Portfolio Gallery > Disease description |
| research: relative to | Portfolio Gallery > Disease description |
| people: lectureship | Pages > People (two entries) |
| people: Qinyang to past members, add Raphaelle | Pages > People: move Qinyang to Past members; add Raphaëlle under PhD students |
| charlie: Research Fellowship | Pages > Charlie Cornwallis |
| charlie: professor 2024, 2025 roles | Pages > Charlie Cornwallis |
| qinyang: PhD completed note | Pages > Qinyang Li: add a first paragraph |
| pubs: Erazo-Garcia author list | Pages > Publications: retype the author list (the pasted text contains hidden soft hyphens) |
| pubs: AgriProbe year | Pages > Publications |
| pubs: Current Biology 2026 (Cornwallis et al.) | Pages > Publications: add a new entry above the 2025 *Nature* (Van Nuland) entry, formatted the same way, with the citation from `_tools/content_fixes.json` and a "pdf" link to `https://charliecornwallis.github.io/Group/wp-content/uploads/library/cornwallis2026-885eab895c12606d.pdf`. That PDF sits in `wp-content/uploads/library/` outside the WordPress Media library, so the export keeps it; if you upload it to Media instead, update the link here and in `_tools/content_fixes.json` |
| new post: New paper out in Current Biology (16 Dec 2026) | Posts > Add New, title "New paper out in Current Biology" (slug `new-paper-out-in-current-biology`), category General. Copy the text and links from `new-paper-out-in-current-biology/index.html` (YouTube link `https://www.youtube.com/watch?v=7Ma6GBP1BDY` and the paper link, which now points to the PDF above). Until then the next export drops it from News, the General and author archives and the Nature post's "Next post" link; the page itself survives because the export does not delete files. The paper link goes to the PDF in `wp-content/uploads/library/` |
| new page: Raphaëlle Lebailly | Pages > Add New, title "Raphaëlle Lebailly" (slug `raphaelle-lebailly`). Copy the text from `raphaelle-lebailly/index.html` |

## 7. Alt text

Add the alt text from `_tools/config.json` ("alt_text_by_attachment_id") in
Media > Library. Also describe the photos in news posts: they currently get a
generic "Open full-size image" link label.

## 8. Optional

* Site Icon (favicon): Appearance > Customise > Site Identity (needs a square image of at least 512 px).
* Footer: add a short footer widget, e.g. "Department of Biology, Lund University".
* Two posts are both titled "New paper out in PNAS"; give the 2018 one a descriptive title.
