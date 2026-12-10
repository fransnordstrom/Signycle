"""Decide which pages Google may index.

Three kinds of page are kept out of Google's index until they have been rebuilt as
individual, sourced pages (December 2026 decision, after Search Console showed Google
crawling and rejecting most of the site):

- exchange pages (eyebrow "Exchange · <country>"),
- exchange investor guides (blog-*-investor-guide.html), which are being merged into the
  exchange pages,
- company articles (blog pages whose eyebrow ends in a ticker, e.g. "SGX · Airport services · S58").

A rebuilt page carries <meta name="signycle:rebuilt" content="YYYY-MM-DD"> in its head.
A rebuilt company article must also have at least MIN_WORDS words of article text.
Pages that are not yet rebuilt get <meta name="robots" content="noindex, follow">: visitors
can still read them and links on them are still followed. The tag is removed automatically
once a page qualifies. Only tags this script added (marked with MARK, or the older THIN
marker) are ever changed. Run by the daily workflow, before gen_sitemap.py, which leaves
noindex pages out of the sitemap.
"""
import glob, html, os, re
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.chdir(ROOT)
MIN_WORDS = 350
TICKER = re.compile(r'[A-Z0-9][A-Z0-9.&\-]{0,11}( [A-C])?')
MARK = '<!-- not indexed until rebuilt as an individual, sourced page (tools/index_policy.py) -->'
THIN = '<!-- thin article: not indexed until expanded (tools/index_policy.py) -->'  # older marker
ROBOTS = '<meta name="robots" content="noindex, follow">\n'
TAG = MARK + '\n' + ROBOTS
REBUILT = re.compile(r'<meta name="signycle:rebuilt" content="\d{4}-\d{2}-\d{2}">')


def prose_words(s):
    i = s.find('<div class="prose">')
    if i < 0:
        return None
    end = [j for j in (s.find('<h2>Sources</h2>', i), s.find('<div class="art-end">', i)) if j > 0]
    body = s[i:min(end)] if end else s[i:]
    body = re.sub(r'<script.*?</script>|<style.*?</style>', ' ', body, flags=re.S)
    return len(html.unescape(re.sub(r'<[^>]+>', ' ', body)).split())


def eyebrow(s):
    m = re.search(r'<div class="dash-eyebrow">([^<]*)</div>', s)
    return html.unescape(m.group(1)) if m else ''


def kind(f, s):
    e = eyebrow(s)
    if e.startswith('Exchange · '):
        return 'exchange'
    if f.startswith('blog-') and f.endswith('-investor-guide.html'):
        return 'guide'
    if f.startswith('blog-') and e and TICKER.fullmatch(e.split(' · ')[-1].strip()):
        return 'company'
    return None


def strip_ours(s):
    for m in (TAG, THIN + '\n' + ROBOTS):
        s = s.replace(m, '')
    return s


counts = {'noindex': 0, 'indexed': 0, 'changed': 0}
for f in sorted(glob.glob('*.html')):
    s = open(f, encoding='utf-8').read()
    k = kind(f, s)
    ours = TAG in s or THIN in s
    if not k and not ours:
        continue
    clean = strip_ours(s)
    if k and re.search(r'<meta name="robots"', clean):
        continue  # the page has its own robots rule; leave it alone
    want = False
    if k:
        rebuilt = bool(REBUILT.search(clean))
        want = not rebuilt
        if k == 'company' and rebuilt:
            n = prose_words(clean)
            want = n is None or n < MIN_WORDS
    new = clean.replace('<meta name="description"', TAG + '<meta name="description"', 1) if want else clean
    counts['noindex' if want else 'indexed'] += 1 if k else 0
    if new != s:
        open(f, 'w', encoding='utf-8').write(new)
        counts['changed'] += 1
print('in scope: %(noindex)d not indexed, %(indexed)d indexed; files changed: %(changed)d' % counts)
