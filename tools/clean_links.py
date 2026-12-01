"""Rewrite internal links from page.html to the clean URL /page form that Cloudflare Pages
serves (it 301-redirects every .html URL), so links don't go through a redirect.
Idempotent; run after adding pages:  python3 tools/clean_links.py"""
import glob, os, re
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.chdir(ROOT)
pages = {f[:-5] for f in glob.glob('*.html')}
KEEP = {n for n in pages if n.startswith('google') or n == '404'}
pat = re.compile(r'(["\'])(/?)([A-Za-z0-9][A-Za-z0-9_-]*)\.html((?:[?#][^"\'\s<>]*)?)(?=["\'])')

def sub(m):
    q, slash, name, frag = m.groups()
    if name not in pages or name in KEEP:
        return m.group(0)
    if name == 'index':
        return q + '/' + frag
    return q + name + frag

files = glob.glob('*.html') + [f for f in glob.glob('*.js') if f != 'worker.js'] + ['search-index.json']
changed = 0
for f in files:
    s = open(f, encoding='utf-8').read()
    t = pat.sub(sub, s)
    t = t.replace("+ '.html\" style=", "+ '\" style=")  # exchange links built from ids in the screener/comparison
    if t != s:
        open(f, 'w', encoding='utf-8').write(t)
        changed += 1
print('files changed', changed)
