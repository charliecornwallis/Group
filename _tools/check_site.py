#!/usr/bin/env python3
"""Offline checks for the exported Cornwallis Group site.

    python3 _tools/check_site.py        # exit code 1 if any ERROR is found

ERRORS (must be fixed before publishing):
  missing local files, localhost URLs, ?page_id=/?p= links, malformed
  /Groupwp-content URLs, WordPress-only forms (search/comments), images
  without src, the login e-mail shown as author, links to wp-json/xmlrpc.
WARNINGS (review): links with no accessible name, images without alt,
  duplicate page titles, new pages not yet tracked by git.
External links are not checked (offline).
"""
import html, json, os, re, subprocess, sys
from collections import defaultdict

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
sys.path.insert(0, os.path.dirname(__file__))
CFG = json.load(open(os.path.join(ROOT, '_tools', 'config.json'), encoding='utf-8'))
BASE = CFG['base_url']
from postprocess import site_files, local_path  # same file selection rules

errors, warnings = defaultdict(list), defaultdict(list)


def exists(url):
    lp = local_path(url)
    return bool(lp) and os.path.isfile(os.path.join(ROOT, lp))


def text_of(fragment):
    return html.unescape(re.sub(r'<[^>]+>', '', fragment)).strip()


def check(f, s):
    if re.search(r'<body class="[^"]*\battachment\b', s):
        errors['WordPress attachment page exported (turn off attachment pages; delete it)'].append(f)
    for m in re.finditer(r'\s(href|src|action|content|data-permalink)="([^"]*)"', s):
        url = html.unescape(m.group(2))
        if url.startswith(BASE) and not exists(url):
            errors['missing local file'].append('%s -> %s' % (f, url[len(BASE) - 1:]))
    for m in re.finditer(r'\ssrcset="([^"]*)"', s):
        for part in m.group(1).split(','):
            u = part.strip().split(' ')[0]
            if u.startswith(BASE) and not exists(u):
                errors['missing local file'].append('%s -> %s (srcset)' % (f, u[len(BASE) - 1:]))
    # URLs inside inline scripts are JSON-escaped (https:\/\/...)
    esc = re.escape(BASE.replace('/', '\\/'))
    for m in re.finditer(esc + r'([^"?#]+\.(?:js|css|png|jpe?g|gif|svg|webp))', s):
        url = BASE + m.group(1).replace('\\/', '/')
        if not exists(url):
            errors['missing local file'].append('%s -> /%s (inside a script)' % (f, m.group(1).replace('\\/', '/')))
    if 'localhost' in s:
        errors['localhost URL'].append(f)
    if re.search(r'href="[^"]*\?(?:page_id|p)=\d+', s):
        errors['?page_id= / ?p= link (does not work on a static host)'].append(f)
    if re.search(re.escape(BASE.rstrip('/')) + r'wp-content', s):
        errors['malformed /Groupwp-content URL'].append(f)
    if re.search(r'id="(?:searchform|commentform)"|wp-comments-post\.php', s):
        errors['WordPress-only form (search/comments)'].append(f)
    if re.search(r'(?<!mailto:)' + re.escape(CFG['author_login']), s):
        errors['login e-mail shown as author'].append(f)
    if re.search(r'(?:href|src)="[^"]*(?:/wp-json/|xmlrpc\.php)', s):
        errors['link to wp-json / xmlrpc.php'].append(f)
    for img in re.findall(r'<img\b[^>]*>', s):
        if not re.search(r'\ssrc="[^"]+"', img):
            errors['image without src'].append('%s: %s' % (f, img[:90]))
        if not re.search(r'\salt(?:="|[\s>/])', img):
            warnings['image without alt attribute'].append('%s: %s' % (f, img[:90]))
    for m in re.finditer(r'<a\b([^>]*)>(.*?)</a>', s, flags=re.S):
        attrs, inner = m.group(1), m.group(2)
        if 'href=' not in attrs or 'aria-label' in attrs:
            continue
        if text_of(inner):
            continue
        if re.search(r'<img\b[^>]*\salt="[^"]+"', inner) or 'screen-reader-text' in inner:
            continue
        if 'jp-carousel' in attrs or 'jp-carousel' in inner:
            continue
        warnings['link with no accessible name'].append('%s: <a%s>' % (f, attrs[:80]))


def main():
    titles = defaultdict(list)
    files = sorted(site_files(('.html',)))
    for f in files:
        s = open(os.path.join(ROOT, f), encoding='utf-8', errors='replace').read()
        check(f, s)
        t = re.search(r'<title>(.*?)</title>', s, flags=re.S)
        if t:
            titles[t.group(1).strip()].append(f)
    for dirpath, _, fns in os.walk(os.path.join(ROOT, 'wp-json')):
        for fn in fns:
            if 'conflicted copy' not in fn:
                errors['wp-json exported (exclude it in Simply Static; delete it)'].append(
                    os.path.relpath(os.path.join(dirpath, fn), ROOT))
    for f in sorted(site_files(('.xml',))):
        x = open(os.path.join(ROOT, f), encoding='utf-8', errors='replace').read()
        for m in re.finditer(r'\s(?:href|src|data-permalink)="([^"]*)"', x):
            url = html.unescape(m.group(1))
            if url.startswith(BASE) and not exists(url):
                errors['missing local file (feed)'].append('%s -> %s' % (f, url[len(BASE) - 1:]))
        if 'localhost' in x:
            errors['localhost URL (feed)'].append(f)
        if re.search(r'<img\b(?![^>]*\ssrc="[^"]+")[^>]*>', x):
            errors['image without src (feed)'].append(f)
    nj = os.path.join(ROOT, 'assets', 'news.json')
    if os.path.isfile(nj):
        try:
            for p in json.load(open(nj, encoding='utf-8')):
                if not exists(BASE + p['url']):
                    errors['missing post in assets/news.json'].append(p['url'])
        except (ValueError, KeyError, TypeError):
            errors['assets/news.json is not valid'].append('assets/news.json')
    for t, fs in titles.items():
        if len(fs) > 1:
            warnings['duplicate page title'].append('%s: %s' % (html.unescape(t), ', '.join(fs)))
    try:
        out = subprocess.run(['git', '-C', ROOT, '--no-optional-locks', 'ls-files', '--others',
                              '--exclude-standard'], capture_output=True, text=True).stdout.split('\n')
        new = [p for p in out if p.endswith('.html') and 'conflicted copy' not in p
               and not p.startswith(('wp-json/', '_tools/'))]
        for p in new:
            warnings['new page not yet tracked by git (remember to add it)'].append(p)
    except OSError:
        pass

    print('Checked %d HTML files under %s\n' % (len(files), BASE))
    for label, bucket in (('ERROR', errors), ('WARNING', warnings)):
        for k, items in sorted(bucket.items()):
            uniq = sorted(set(items))
            print('%s  %s: %d' % (label, k, len(uniq)))
            for it in uniq[:8]:
                print('        ' + it)
            if len(uniq) > 8:
                print('        ... and %d more' % (len(uniq) - 8))
    if not errors:
        print('No errors.')
    return 1 if errors else 0


if __name__ == '__main__':
    sys.exit(main())
