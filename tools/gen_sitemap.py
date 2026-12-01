"""Build sitemap.xml from the pages themselves: every .html page that is not noindex.
lastmod is the page's own dateModified (articles), else the date of its last git commit.
Run by the daily workflow, so new or removed pages are picked up automatically."""
import datetime, glob, os, re, subprocess
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.chdir(ROOT)
SITE = 'https://signycle.com/'
urls = []
for f in sorted(glob.glob('*.html')):
    name = f[:-5]
    if name == '404' or name.startswith('google'):
        continue
    s = open(f, encoding='utf-8').read()
    if re.search(r'<meta name="robots" content="[^"]*noindex', s):
        continue
    m = re.search(r'"dateModified":\s*"(\d{4}-\d{2}-\d{2})', s)
    if m:
        lastmod = m.group(1)
    else:
        out = subprocess.run(['git', 'log', '-1', '--format=%cs', '--', f], capture_output=True, text=True).stdout.strip()
        lastmod = out or datetime.date.today().isoformat()
    urls.append((SITE if name == 'index' else SITE + name, lastmod))
xml = ['<?xml version="1.0" encoding="UTF-8"?>', '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">']
for loc, lastmod in urls:
    xml.append('  <url>\n    <loc>%s</loc>\n    <lastmod>%s</lastmod>\n  </url>' % (loc, lastmod))
xml.append('</urlset>\n')
open('sitemap.xml', 'w').write('\n'.join(xml))
print('sitemap urls', len(urls))
