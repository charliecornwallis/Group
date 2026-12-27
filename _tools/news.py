#!/usr/bin/env python3
"""Manage news posts directly in the static site (no WordPress needed).

    python3 _tools/news.py install-sidebar   # one-off: shared News sidebar on every page
    python3 _tools/news.py add --slug my-post --title "My post" --date 2027-01-15 \
        --body body.html [--summary "One line for feeds"]
    python3 _tools/news.py add-to-feeds --slug existing-post   # put an existing post in the RSS feeds

The sidebar "News" list on every page is filled from assets/news.json by
assets/news-sidebar.js, so a new post only changes about nine files:
the post page, news/, category/general/, author/..., the previous post's
"Next post" link, assets/news.json and the three RSS feeds.
All edits are checked (each pattern must match) and the script stops before
writing anything if a check fails.
"""
import argparse, datetime, email.utils, html, json, os, re, sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
CFG = json.load(open(os.path.join(ROOT, '_tools', 'config.json'), encoding='utf-8'))
B = CFG['base_url']
AUTHOR = 'author/charlie-cornwallisbiol-lu-se/'
LISTS = ['news/index.html', 'category/general/index.html', AUTHOR + 'index.html']
FEEDS = ['feed/index.xml', 'category/general/feed/index.xml', AUTHOR + 'feed/index.xml']
NEWS_JSON = 'assets/news.json'
SIDEBAR_KEEP = 10
UL = '<ul class="wp-block-latest-posts__list wp-block-latest-posts">'
SIDEBAR_NEW = ('<ul class="wp-block-latest-posts__list wp-block-latest-posts" data-news-list>\n'
               '<li><a class="wp-block-latest-posts__post-title" href="%snews/">All news</a></li>\n'
               '</ul>\n<script src="%sassets/news-sidebar.js"></script>') % (B, B)


def rd(p):
    return open(os.path.join(ROOT, p), encoding='utf-8').read()


class Edits:
    """Collect file contents; write them all only at the end."""
    def __init__(self):
        self.files = {}
    def get(self, p):
        return self.files.get(p) if p in self.files else rd(p)
    def put(self, p, s):
        self.files[p] = s
    def write(self):
        for p, s in self.files.items():
            full = os.path.join(ROOT, p)
            os.makedirs(os.path.dirname(full), exist_ok=True)
            open(full, 'w', encoding='utf-8').write(s)
            print('  wrote', p)


def sub1(pat, rep, s, what, flags=0, count=1):
    s2, n = re.subn(pat, rep, s, count=count, flags=flags)
    if n == 0:
        sys.exit('Stopped: could not find %s. Nothing was written.' % what)
    return s2


def pages():
    for dp, dn, fn in os.walk(ROOT):
        dn[:] = [d for d in dn if d not in ('.git', '_tools', 'wp-json') and 'conflicted copy' not in d]
        for f in fn:
            if f.endswith('.html') and 'conflicted copy' not in f:
                yield os.path.relpath(os.path.join(dp, f), ROOT)


def install_sidebar(args):
    ed = Edits(); n = 0
    for p in sorted(pages()):
        s = rd(p)
        if 'data-news-list' in s or UL not in s:
            continue
        s = sub1(re.escape(UL) + r'\n.*?</ul>', lambda m: SIDEBAR_NEW, s, 'sidebar list in ' + p, flags=re.S)
        ed.put(p, s); n += 1
    if not os.path.exists(os.path.join(ROOT, NEWS_JSON)):
        posts = []
        for m in re.finditer(r'<h2 class="post-entry-headline[^>]*><a href="([^"]+)">(.*?)</a></h2>', rd('news/index.html')):
            posts.append({'title': html.unescape(re.sub('<[^>]+>', '', m.group(2))), 'url': m.group(1)[len(B):]})
        ed.put(NEWS_JSON, json.dumps(posts, ensure_ascii=False, indent=1) + '\n')
    if args.dry_run:
        print('Would change %d pages.' % n); return
    ed.write(); print('Sidebar installed on %d pages.' % n)


def article_html(slug, title, date, body):
    u = B + slug + '/'
    return ('''      <article class="post-entry post type-post status-publish format-standard hentry category-general">
        <h2 class="post-entry-headline title single-title entry-title"><a href="{u}">{t}</a></h2>
        <p class="post-meta">
          <span class="post-info-author vcard author"><i class="icon_pencil-edit" aria-hidden="true"></i><span class="fn"><a href="{b}{a}" title="Posts by {n}" rel="author">{n}</a></span></span>
          <span class="post-info-date post_date date updated"><i class="icon_calendar" aria-hidden="true"></i><a href="{u}">{d}</a></span>
          </p>
        <div class="post-entry-content-wrapper">
          <div class="post-entry-content">
{body}
          </div>
        </div>
        <div class="post-info">
          <p class="post-category"><span class="post-info-category"><i class="icon_folder-alt" aria-hidden="true"></i><a href="{b}category/general/" rel="category tag">General</a></span></p>
        </div>
      </article>
''').format(u=u, t=html.escape(title, quote=False), b=B, a=AUTHOR, n=CFG['author_display_name'],
            d='%s %d, %d' % (date.strftime('%B'), date.day, date.year), body=body.strip('\n'))


def feed_item(slug, title, date, summary, body):
    u = B + slug + '/'
    pub = email.utils.format_datetime(datetime.datetime(date.year, date.month, date.day, 12, tzinfo=datetime.timezone.utc))
    return ('\t<item>\n\t\t<title>%s</title>\n\t\t<link>%s</link>\n\t\t<dc:creator><![CDATA[%s]]></dc:creator>\n'
            '\t\t<pubDate>%s</pubDate>\n\t\t<category><![CDATA[General]]></category>\n'
            '\t\t<guid isPermaLink="true">%s</guid>\n\t\t<description><![CDATA[%s]]></description>\n'
            '\t\t<content:encoded><![CDATA[\n%s\n]]></content:encoded>\n\t</item>\n'
            % (html.escape(title, quote=False), u, CFG['author_display_name'], pub, u,
               summary.replace(']]>', ''), body.replace(']]>', '')), pub)


def add_feeds(ed, slug, title, date, summary, body):
    item, pub = feed_item(slug, title, date, summary, body)
    for f in FEEDS:
        s = ed.get(f)
        if '<link>%s%s/</link>' % (B, slug) in s:
            print('  already in', f); continue
        s = sub1(r'(</generator>\n)', lambda m: m.group(1) + item, s, 'first item in ' + f)
        s = sub1(r'<lastBuildDate>[^<]*</lastBuildDate>', '<lastBuildDate>%s</lastBuildDate>' % pub, s, 'lastBuildDate in ' + f)
        ed.put(f, s)


def post_body(s):
    m = re.search(r'<div class="entry-content">(.*?)<div id="happenstance-post-nav"', s, re.S)
    return m.group(1).strip() if m else ''


def add_post(args):
    slug, title = args.slug.strip('/'), args.title
    if not re.fullmatch(r'[a-z0-9]+(?:-[a-z0-9]+)*', slug):
        sys.exit('Slug must be lower-case words joined by hyphens.')
    if os.path.exists(os.path.join(ROOT, slug)):
        sys.exit('Stopped: %s/ already exists.' % slug)
    date = datetime.date.fromisoformat(args.date)
    body = open(args.body, encoding='utf-8').read().strip()
    summary = args.summary or html.unescape(re.sub('<[^>]+>', '', body)).split('\n')[0][:200]
    news = json.loads(rd(NEWS_JSON))
    prev = news[0]
    prev_slug, prev_title = prev['url'].strip('/'), prev['title']
    U, PU = B + slug + '/', B + prev_slug + '/'
    T, A = html.escape(title, quote=False), html.escape(title, quote=True)
    ed = Edits()

    # 1. the post page, built from the newest post
    s = rd(prev_slug + '/index.html')
    old_t = re.search(r'<span class="entry-headline-text">(.*?)</span>', s).group(1)
    s = sub1(r'<title>.*? &#8211;', lambda m: '<title>%s &#8211;' % T, s, 'title')
    s = s.replace(PU, U).replace(PU.replace('/', '\\/'), U.replace('/', '\\/'))
    s = s.replace('redirect_to=' + PU.replace(':', '%3A').replace('/', '%2F'), 'redirect_to=' + U.replace(':', '%3A').replace('/', '%2F'))
    for prop in ('og:title', 'twitter:text:title'):
        s = sub1(r'(%s" content=")[^"]*' % prop, lambda m: m.group(1) + A, s, prop)
    s = sub1(r'(og:description" content=")[^"]*', lambda m: m.group(1) + html.escape(summary, quote=True), s, 'og:description')
    for prop in ('published_time', 'modified_time'):
        s = re.sub(r'(%s" content=")[^"]*' % prop, lambda m: m.group(1) + date.isoformat() + 'T12:00:00+00:00', s)
    s = re.sub(r'<meta property="og:image" content="[^"]*">\n<meta property="og:image:secure_url" content="[^"]*">\n(?:<meta property="og:image:width" content="\d+">\n<meta property="og:image:height" content="\d+">\n)?',
               lambda m: '<meta property="og:image" content="%s">\n<meta property="og:image:secure_url" content="%s">\n' % (CFG['default_og_image'], CFG['default_og_image']), s)
    s = re.sub(r'<meta name="twitter:image" content="[^"]*">\n<meta name="twitter:card" content="summary_large_image">', '<meta name="twitter:card" content="summary">', s)
    s = sub1(r'(current-item">)' + re.escape(old_t) + '(</span>)', lambda m: m.group(1) + T + m.group(2), s, 'breadcrumb')
    s = sub1(r'(<span class="entry-headline-text">)' + re.escape(old_t) + '(</span>)', lambda m: m.group(1) + T + m.group(2), s, 'headline')
    s = sub1(r'(<div class="entry-content">).*?(<div id="happenstance-post-nav")', lambda m: m.group(1) + '\n\n' + body + '\n' + m.group(2), s, 'post body', flags=re.S)
    s = sub1(r'<p class="nav-previous">.*?</p>', lambda m: '<p class="nav-previous"><a href="%s" title="%s">&larr; Previous post</a></p>' % (PU, html.escape(prev_title, quote=True)), s, 'previous link', flags=re.S)
    s = re.sub(r'\n\t<p class="nav-next">.*?</p>', '', s, flags=re.S)
    ed.put(slug + '/index.html', s)

    # 2. "Next post" on the previous post
    p = rd(prev_slug + '/index.html')
    if 'nav-next' in p:
        sys.exit('Stopped: %s already has a Next post link.' % prev_slug)
    p = sub1(r'(&larr; Previous post</a></p>\n)', lambda m: m.group(1) + '\t<p class="nav-next"><a href="%s" title="%s">Next post &rarr;</a></p>\n' % (U, A), p, 'previous post nav')
    ed.put(prev_slug + '/index.html', p)

    # 3. lists: News, General category, author archive
    art = article_html(slug, title, date, body)
    for f in LISTS:
        s = rd(f)
        s = sub1(r'(\n)(\s*<article class="post-entry )', lambda m: m.group(1) + art + m.group(2).lstrip(' ').replace('<article', '      <article', 1), s, 'first article in ' + f)
        ed.put(f, s)

    # 4. sidebar data and feeds
    news.insert(0, {'title': title, 'url': slug + '/'})
    ed.put(NEWS_JSON, json.dumps(news, ensure_ascii=False, indent=1) + '\n')
    add_feeds(ed, slug, title, date, summary, body)
    if args.dry_run:
        print('Would write:', ', '.join(ed.files)); return
    ed.write()


def add_to_feeds(args):
    slug = args.slug.strip('/')
    s = rd(slug + '/index.html')
    title = html.unescape(re.search(r'<span class="entry-headline-text">(.*?)</span>', s).group(1))
    date = datetime.date.fromisoformat(re.search(r'published_time" content="(\d{4}-\d\d-\d\d)', s).group(1))
    body = post_body(s)
    summary = re.search(r'og:description" content="([^"]*)"', s).group(1)
    ed = Edits(); add_feeds(ed, slug, title, date, html.unescape(summary), body)
    if args.dry_run:
        print('Would write:', ', '.join(ed.files)); return
    ed.write()


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sp = ap.add_subparsers(dest='cmd', required=True)
    a = sp.add_parser('install-sidebar'); a.add_argument('--dry-run', action='store_true'); a.set_defaults(fn=install_sidebar)
    a = sp.add_parser('add'); a.set_defaults(fn=add_post)
    for k in ('--slug', '--title', '--date', '--body'):
        a.add_argument(k, required=True)
    a.add_argument('--summary'); a.add_argument('--dry-run', action='store_true')
    a = sp.add_parser('add-to-feeds'); a.add_argument('--slug', required=True); a.add_argument('--dry-run', action='store_true'); a.set_defaults(fn=add_to_feeds)
    args = ap.parse_args(); args.fn(args)


if __name__ == '__main__':
    main()
