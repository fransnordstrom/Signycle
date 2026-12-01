"""Keep thin articles out of Google's index until they are expanded.

Applies to company articles: blog pages whose eyebrow line ends in a ticker
(e.g. "SGX · Airport services · S58"). Signal, exchange, guide and explainer pages are
always left indexed. A company article with fewer than MIN_WORDS words of text gets
<meta name="robots" content="noindex, follow"> (visitors can still read it, and links on it
are still followed). When an article reaches MIN_WORDS, the tag is removed again. Only tags
this script added (marked with THIN) are ever removed. Run by the daily workflow, before
gen_sitemap.py, which leaves noindex pages out of the sitemap.
"""
import glob, html, os, re
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.chdir(ROOT)
MIN_WORDS = 350
TICKER = re.compile(r'[A-Z0-9][A-Z0-9.&\-]{0,11}( [A-C])?')
THIN = '<!-- thin article: not indexed until expanded (tools/index_policy.py) -->'
TAG = THIN + '\n<meta name="robots" content="noindex, follow">\n'


def prose_words(s):
    i = s.find('<div class="prose">')
    if i < 0:
        return None
    end = [j for j in (s.find('<h2>Sources</h2>', i), s.find('<div class="art-end">', i)) if j > 0]
    body = s[i:min(end)] if end else s[i:]
    body = re.sub(r'<script.*?</script>|<style.*?</style>', ' ', body, flags=re.S)
    return len(html.unescape(re.sub(r'<[^>]+>', ' ', body)).split())


def is_company(s):
    m = re.search(r'<div class="dash-eyebrow">([^<]*)</div>', s)
    return bool(m) and bool(TICKER.fullmatch(html.unescape(m.group(1)).split(' · ')[-1].strip()))


added = removed = 0
for f in sorted(glob.glob('blog-*.html')):
    s = open(f, encoding='utf-8').read()
    n = prose_words(s)
    if n is None or not is_company(s):
        continue
    has = THIN in s
    if n < MIN_WORDS and not has:
        if re.search(r'<meta name="robots"', s):
            continue  # already has its own robots rule
        s = s.replace('<meta name="description"', TAG + '<meta name="description"', 1)
        added += 1
    elif n >= MIN_WORDS and has:
        s = s.replace(TAG, '')
        removed += 1
    else:
        continue
    open(f, 'w', encoding='utf-8').write(s)
print('noindex added', added, 'removed', removed)
