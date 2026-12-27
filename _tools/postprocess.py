#!/usr/bin/env python3
"""Post-export fixer for the Cornwallis Group static site.

Run after every Simply Static export, from the repository root:

    python3 _tools/postprocess.py            # apply fixes
    python3 _tools/postprocess.py --dry-run  # report what would change

What it does (all rules are idempotent: running twice changes nothing):
  * repairs broken upload URLs left by the WordPress database
    (localhost / missing slash) and restores dropped <img src> / <a href>
  * removes WordPress features that cannot work on GitHub Pages
    (comment forms, search form, xmlrpc/oEmbed/REST/shortlink tags,
    comment feeds, references to files that were never exported)
  * accessibility fixes (home-link label, alt text, broken aria refs)
  * shows the author's display name instead of the login e-mail
  * applies the text corrections in _tools/content_fixes.json

It never deletes files and skips .git, _tools, wp-json and Dropbox
"conflicted copy" files.  Configuration lives in _tools/config.json.
"""
import argparse, fnmatch, html, json, os, re, sys
from collections import Counter

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
CFG = json.load(open(os.path.join(ROOT, '_tools', 'config.json'), encoding='utf-8'))
FIXES = json.load(open(os.path.join(ROOT, '_tools', 'content_fixes.json'), encoding='utf-8'))
BASE = CFG['base_url']                     # e.g. https://charliecornwallis.github.io/Group/
SKIP_DIRS = {'.git', '_tools', 'wp-json', 'node_modules'}

stats = Counter()


# ---------------------------------------------------------------- helpers
def site_files(exts=('.html', '.xml')):
    for dirpath, dirnames, filenames in os.walk(ROOT):
        rel = os.path.relpath(dirpath, ROOT)
        dirnames[:] = [d for d in dirnames
                       if d not in SKIP_DIRS and 'conflicted copy' not in d]
        for fn in filenames:
            if fn.endswith(exts) and 'conflicted copy' not in fn:
                yield os.path.normpath(os.path.join(rel, fn))


def local_path(url):
    """Map a site URL to a local file path (or None if not a site URL)."""
    if not url or not url.startswith(BASE):
        return None
    p = url[len(BASE):].split('#')[0].split('?')[0]
    from urllib.parse import unquote
    p = unquote(p)
    p = os.path.normpath(p) if p else ''
    if p in ('', '.'):
        return 'index.html'
    if url.split('#')[0].split('?')[0].endswith('/'):
        return os.path.join(p, 'index.html')
    return p


def exists(url):
    lp = local_path(url)
    return bool(lp) and os.path.isfile(os.path.join(ROOT, lp))


def attr(tag, name):
    m = re.search(r'\s%s="([^"]*)"' % re.escape(name), tag)
    return html.unescape(m.group(1)) if m else None


def set_attr(tag, name, value):
    value = html.escape(value, quote=True)
    if re.search(r'\s%s="[^"]*"' % re.escape(name), tag):
        return re.sub(r'(\s%s=)"[^"]*"' % re.escape(name),
                      lambda m: m.group(1) + '"' + value + '"', tag, count=1)
    if re.search(r'\s%s(?=[\s>/])' % re.escape(name), tag):   # bare attribute
        return re.sub(r'\s%s(?=[\s>/])' % re.escape(name),
                      ' %s="%s"' % (name, value), tag, count=1)
    return re.sub(r'^<(\w+)', lambda m: '<%s %s="%s"' % (m.group(1), name, value), tag, count=1)


def sub(rule, pattern, repl, text, flags=0):
    new, n = re.subn(pattern, repl, text, flags=flags)
    stats[rule] += n
    return new


# ------------------------------------------------------- URL / page maps
def build_id_map():
    """WordPress page/post id -> canonical URL, from the exported pages."""
    m = {}
    for f in site_files(('.html',)):
        s = open(os.path.join(ROOT, f), encoding='utf-8', errors='replace').read(200000)
        body = re.search(r'<body class="([^"]*)"', s)
        canon = re.search(r'<link rel="canonical" href="([^"]+)"', s)
        if body and canon:
            for kind, num in re.findall(r'\b(page-id|postid)-(\d+)\b', body.group(1)):
                m[num] = canon.group(1)
    return m


# ------------------------------------------------------------ the rules
def fix_urls(s):
    # WordPress DB stores "http://localhost:10003wp-content/..." (no slash)
    s = sub('url: localhost -> site', r'https?://localhost(?::\d+)?/?(?=wp-content/|$|")', BASE, s)
    s = sub('url: localhost -> site', r'https?://localhost(?::\d+)?/', BASE, s)
    s = sub('url: missing slash after /Group', re.escape(BASE.rstrip('/')) + r'(?=wp-content/)', BASE, s)
    s = sub('url: Jetpack blank og:image', r'https://s0\.wp\.com/i/blank\.jpg', CFG['default_og_image'], s)
    return s


def best_src(tag):
    """Pick a src for an <img> whose src was dropped during export."""
    width = attr(tag, 'width')
    orig, osize = attr(tag, 'data-orig-file'), attr(tag, 'data-orig-size') or ''
    if orig and width and osize.split(',')[0] == width and exists(orig):
        return orig                      # image is shown at its original size
    cands = []
    srcset = attr(tag, 'srcset')
    if srcset:
        for part in srcset.split(','):
            bits = part.strip().split()
            if bits:
                w = int(bits[1][:-1]) if len(bits) > 1 and bits[1].endswith('w') else 0
                cands.append((bits[0], w))
    if width and cands:
        for u, w in cands:
            if str(w) == width and exists(u):
                return u
        bigger = sorted((w, u) for u, w in cands if w >= int(width) and exists(u))
        if bigger:
            return bigger[0][1]
    for u, _ in cands:
        if exists(u):
            return u
    for key in ('data-medium-file', 'data-orig-file', 'data-large-file'):
        u = attr(tag, key)
        if u and exists(u):
            return u
    return None


def fix_images(s):
    def one(m):
        a_open, tag, a_close = m.group(1) or '', m.group(2), m.group(3) or ''
        has_src = re.search(r'\ssrc="[^"]+"', tag)
        if not has_src:
            src = best_src(tag)
            if src:
                tag = re.sub(r'^<img', '<img src="%s"' % src, tag, count=1)
                stats['img: restored missing src'] += 1
            else:
                stats['img: removed unrecoverable image'] += 1
                if a_open and 'href=' not in a_open:
                    return '\x00RM\x00'
                return a_open + a_close
        if a_open and 'href=' not in a_open:
            target = attr(tag, 'data-orig-file')
            if target and exists(target):
                a_open = set_attr(a_open, 'href', target)
                stats['link: restored image link href'] += 1
            else:
                stats['link: unwrapped image with no link target'] += 1
                return tag
        return a_open + tag + a_close
    s = re.sub(r'(<a\b[^>]*>\s*)?(<img\b[^>]*>)(\s*</a>)?', one, s)
    s = re.sub(r'<p>[ \t]*\x00RM\x00[ \t]*</p>\r?\n?', '', s)   # paragraphs we emptied
    return s.replace('\x00RM\x00', '')


def fix_alt_text(s):
    alts = CFG['alt_text_by_attachment_id']
    def one(m):
        tag = m.group(0)
        alt = attr(tag, 'alt')
        title = attr(tag, 'data-image-title')
        if alt and alt != title:        # keep real alt text; replace file-name defaults
            return tag
        ids = re.findall(r'wp-image-(\d+)', tag) + re.findall(r'data-attachment-id="(\d+)"', tag)
        for i in ids:
            if i in alts:
                stats['a11y: alt text added'] += 1
                return set_attr(tag, 'alt', alts[i])
        return tag
    return re.sub(r'<img\b[^>]*>', one, s)


def fix_page_id_links(s, id_map):
    def one(m):
        a_open, num, inner = m.group(1), m.group(3), m.group(4)
        if num in id_map:
            stats['link: ?page_id/?p= -> real page'] += 1
            return re.sub(r'href="[^"]*"', 'href="%s"' % id_map[num], a_open) + inner + '</a>'
        stats['link: removed link to unpublished page'] += 1
        return inner
    pat = r'(<a\b[^>]*href="%s\?(page_id|p)=(\d+)"[^>]*>)(.*?)</a>' % re.escape(BASE)
    return re.sub(pat, one, s, flags=re.S)


HEAD_TAG_PATTERNS = [
    ('head: pingback', r'<link rel="pingback"[^>]*>[ \t]*\r?\n?'),
    ('head: EditURI/RSD', r'<link rel="EditURI"[^>]*>\r?\n?'),
    ('head: REST API link', r'<link rel="https://api\.w\.org/"[^>]*>\r?\n?'),
    ('head: REST JSON alternate', r'<link rel="alternate"[^>]*type="application/json"[^>]*>\r?\n?'),
    ('head: oEmbed', r'<link rel="alternate"[^>]*type="(?:application/json\+oembed|text/xml\+oembed)"[^>]*>\r?\n?'),
    ('head: shortlink', r'<link rel="shortlink"[^>]*>\r?\n?'),
    ('head: generator', r'<meta name="generator"[^>]*>\r?\n?'),
    ('head: IE-only html5.js', r'<!--\[if lt IE 9\]>\s*<script[^>]*html5\.js[^>]*></script>\s*<!\[endif\]-->\r?\n?'),
    ('head: IE-only PIE.php', r'<!--\[if IE\]>(?:(?!<!\[endif\]).)*PIE\.php(?:(?!<!\[endif\]).)*<!\[endif\]-->\r?\n?'),
    ('head: emoji loader (wp-includes is not exported)',
     r'<script[^>]*>\s*/\* <!\[CDATA\[ \*/\s*window\._wpemojiSettings.*?</script>\r?\n?'),
    ('head: emoji styles', r'<style id="wp-emoji-styles-inline-css"[^>]*>.*?</style>\r?\n?'),
    ('script: comment-reply', r'<script[^>]*comment-reply(?:\.min)?\.js[^>]*></script>\r?\n?'),
]


def fix_head(s):
    for rule, pat in HEAD_TAG_PATTERNS:
        s = sub(rule, pat, '', s, flags=re.S)
    # feeds: drop comment feeds, point the rest at the real index.xml file
    def feed(m):
        tag = m.group(0)
        title, href = attr(tag, 'title') or '', attr(tag, 'href') or ''
        if 'Comments Feed' in title:
            stats['feed: removed comment feed link'] += 1
            return ''
        if href.endswith('/feed/'):
            new = href + 'index.xml'
            if exists(new):
                stats['feed: link -> feed/index.xml'] += 1
                return tag.replace('href="%s"' % html.escape(href), 'href="%s"' % new)
            stats['feed: removed link to missing feed'] += 1
            return ''
        return tag
    s = re.sub(r'<link rel="alternate" type="application/rss\+xml"[^>]*>\r?\n?', feed, s)
    # stylesheets/scripts that point at site files that were never exported
    def missing_asset(m):
        tag = m.group(0)
        url = attr(tag, 'href') or attr(tag, 'src')
        if url and url.startswith(BASE) and not exists(url):
            stats['asset: removed reference to missing file'] += 1
            return ''
        return tag
    s = re.sub(r'<link rel="stylesheet"[^>]*>\r?\n?', missing_asset, s)
    s = re.sub(r'<script\b[^>]*\ssrc="[^"]*"[^>]*></script>\r?\n?', missing_asset, s)
    # WordPress "-extra" data blocks whose script was removed above
    def orphan_extra(m):
        parent = m.group(1)
        if re.search(r'<script[^>]*\sid="%s"' % re.escape(parent), s):
            return m.group(0)
        stats['asset: removed settings block of missing script'] += 1
        return ''
    s = re.sub(r'<script[^>]*\sid="([^"]+)-extra"[^>]*>.*?</script>\r?\n?', orphan_extra, s, flags=re.S)
    # identical stylesheet links (the theme loads the same Google font 2-4 times)
    seen = set()
    def dedupe(m):
        href = attr(m.group(0), 'href')
        if href in seen:
            stats['head: duplicate stylesheet removed'] += 1
            return ''
        seen.add(href)
        return m.group(0)
    s = re.sub(r'<link rel="stylesheet"[^>]*>\r?\n?', dedupe, s)
    return s


def fix_dynamic_features(s):
    s = sub('removed: search form (needs WordPress)', r'<form id="searchform".*?</form>', '', s, flags=re.S)
    s = sub('removed: comment form (needs WordPress)',
            r'<div id="comments" class="comments-area">.*?<!-- #comments \.comments-area -->', '', s, flags=re.S)
    s = sub('removed: "0 Comments" meta link', r'<span class="post-info-comments">.*?</span>\s*', '', s, flags=re.S)
    s = sub('removed: Jetpack carousel comments', r'"display_comments":"1"', '"display_comments":"0"', s)
    s = sub('removed: Jetpack carousel comments', r'data-comments-opened="1"', 'data-comments-opened="0"', s)
    # Jetpack carousel loads its Swiper library from the plugin folder, which is
    # not exported (and GitHub Pages' Jekyll build skips "_inc" folders anyway);
    # use the same WordPress.com CDN version that serves jetpack-carousel.min.js
    ver = re.search(r'https://c0\.wp\.com/p/jetpack/([\d.]+)/_inc/build/carousel/jetpack-carousel', s)
    if ver:
        local = (BASE + 'wp-content/plugins/jetpack/_inc/build/carousel/swiper-bundle.min.js').replace('/', '\\/')
        cdn = ('https://c0.wp.com/p/jetpack/%s/_inc/build/carousel/swiper-bundle.min.js' % ver.group(1)).replace('/', '\\/')
        s = sub('carousel: Swiper library -> WordPress.com CDN', re.escape(local), cdn.replace('\\', '\\\\'), s)
    # Research page: sort buttons need plugin JavaScript that was never exported
    s = sub('removed: portfolio sort buttons (plugin JS missing)',
            r'<div id="huge_it_portfolio_options_\d+"[^>]*>.*?<ul id="port-sort-direction".*?</ul>\s*</div>',
            '', s, flags=re.S)
    return s


def fix_a11y(s):
    s = sub('a11y: home icon link label', r'<a class="link-home"(?![^>]*aria-label)',
            '<a class="link-home" aria-label="Home"', s)
    ids = set(re.findall(r'\sid="([^"]+)"', s))
    def aria(m):
        if all(i in ids for i in m.group(1).split()):
            return m.group(0)
        stats['a11y: removed aria-labelledby to missing id'] += 1
        return ''
    s = re.sub(r'\saria-labelledby="([^"]*)"', aria, s)
    # photo links whose only content is an image with empty alt text:
    # give the link a purpose until real alt text is written in WordPress
    def photo_link(m):
        a_open, img = m.group(1), m.group(2)
        if 'aria-label' in a_open or re.search(r'\salt="[^"]+"', img):
            return m.group(0)
        stats['a11y: label on photo link with empty alt'] += 1
        return a_open[:-1] + ' aria-label="Open full-size image">' + m.group(0)[len(a_open):]
    s = re.sub(r'(<a\b[^>]*href="[^"]*/wp-content/uploads/[^"]+\.(?:jpe?g|png|gif|webp)"[^>]*>)\s*(<img\b[^>]*>)\s*</a>',
               photo_link, s, flags=re.I)
    return s


def fix_author(s):
    login, name = CFG['author_login'], CFG['author_display_name']
    return sub('author: login e-mail -> display name',
               r'(?<!mailto:)' + re.escape(login), name, s)


def fix_attachment_permalinks(s):
    """Jetpack carousel links each photo to its WordPress attachment page.
    Those thin pages are not published, so point at the image file instead."""
    def one(m):
        tag = m.group(0)
        link, orig = attr(tag, 'data-permalink'), attr(tag, 'data-orig-file')
        if link and link != orig and link.startswith(BASE) and orig and exists(orig):
            stats['carousel: attachment-page link -> image file'] += 1
            return set_attr(tag, 'data-permalink', orig)
        return tag
    return re.sub(r'<img\b[^>]*data-permalink="[^"]*"[^>]*>', one, s)


def fix_feed_self_links(s):
    """GitHub Pages serves only index.html for a folder URL, so a feed must be
    addressed as .../feed/index.xml."""
    def one(m):
        href = m.group(2)
        if href.endswith('/feed/') and exists(href + 'index.xml'):
            stats['feed: self link -> feed/index.xml'] += 1
            return m.group(1) + href + 'index.xml"'
        return m.group(0)
    return re.sub(r'(<atom:link\b[^>]*\shref=")([^"]+)"', one, s)


def fix_heic(s):
    def one(m):
        url = m.group(1)
        jpg = url[:-5] + '.jpg'
        if exists(jpg):
            stats['link: .heic -> .jpg'] += 1
            return 'href="%s"' % jpg
        return m.group(0)
    return re.sub(r'href="([^"]+\.heic)"', one, s, flags=re.I)


def apply_content_fixes(path, s, report):
    """Literal ("find") or regex ("find_regex") edits from content_fixes.json.

    A rule counts as done when its "done_if" text (or, for literal rules,
    the replacement text) is already present, so re-running is safe and a
    rule silently retires once the same edit has been made in WordPress.
    """
    for fx in FIXES['fixes']:
        if not any(fnmatch.fnmatch(path, g) for g in fx['files']):
            continue
        done_marker = fx.get('done_if') or (fx['replace'] if 'find' in fx else None)
        if 'find' in fx:
            find = fx['find']
            if find in s and not (done_marker in s and find in done_marker):
                n = s.count(find)
                s = s.replace(find, fx['replace'])
                report[fx['id']]['applied'] += n
                stats['content: ' + fx['id']] += n
            elif done_marker and done_marker in s:
                report[fx['id']]['done'] += 1
        else:
            if done_marker and done_marker in s:
                report[fx['id']]['done'] += 1
                continue
            s, n = re.subn(fx['find_regex'], fx['replace'], s, flags=re.S)
            report[fx['id']]['applied'] += n
            stats['content: ' + fx['id']] += n
    return s


# ------------------------------------------------------------------ main
def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--dry-run', action='store_true', help='report only, write nothing')
    args = ap.parse_args()

    id_map = build_id_map()
    report = {fx['id']: Counter() for fx in FIXES['fixes']}
    changed = []
    for f in sorted(site_files()):
        full = os.path.join(ROOT, f)
        s0 = open(full, encoding='utf-8', errors='surrogateescape').read()
        s = fix_urls(s0)
        s = fix_author(s)
        s = apply_content_fixes(f, s, report)
        if f.endswith('.html'):
            s = fix_head(s)
            s = fix_dynamic_features(s)
        # page content embedded in feeds has the same image/link problems
        s = fix_page_id_links(s, id_map)
        s = fix_images(s)
        s = fix_alt_text(s)
        s = fix_heic(s)
        s = fix_attachment_permalinks(s)
        if f.endswith('.html'):
            s = fix_a11y(s)
        else:
            s = fix_feed_self_links(s)
        if s != s0:
            changed.append(f)
            if not args.dry_run:
                with open(full, 'w', encoding='utf-8', errors='surrogateescape', newline='') as fh:
                    fh.write(s)

    print(('Would change' if args.dry_run else 'Changed') + ' %d file(s).' % len(changed))
    for k, v in sorted(stats.items()):
        print('  %6d  %s' % (v, k))
    print('\nContent fixes (_tools/content_fixes.json):')
    for fx in FIXES['fixes']:
        r = report[fx['id']]
        state = ('applied x%d' % r['applied']) if r['applied'] else \
                ('already in place' if r['done'] else 'NO MATCH - page changed? review this rule')
        print('  %-40s %s' % (fx['id'], state))
    return 0


if __name__ == '__main__':
    sys.exit(main())
