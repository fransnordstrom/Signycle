"""Embeddable 20-year charts: /embed/<signal> pages that other sites can show in an iframe,
and an "Embed this chart" box under each chart on the signal pages with the code to copy.

The embed code is an iframe plus a plain text link back to the signal page; the link is what
credits Signycle on the host site (links inside an iframe belong to Signycle's own page).
Embed pages are noindex and may be framed by any site (see /embed/* in _headers).
Run after changing a chart's page or this template:  python3 tools/gen_embeds.py
"""
import html, os, re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.chdir(ROOT)
# signal id -> (name, page that holds the chart, unit as shown on the chart)
CHARTS = {
    'brent': ('Brent crude', 'signal-brent-crude', '$/bbl'),
    'spread': ('Brent–WTI spread', 'compare-wti-brent', '$/bbl'),
    'copper': ('Copper', 'signal-lme-copper', '$/t'),
    'alum': ('Aluminium', 'signal-aluminium-price', '$/t'),
    'gold': ('Gold', 'signal-gold-price', '$/oz'),
    'ironore': ('Iron ore (62% Fe)', 'signal-iron-ore-price', '$/t'),
    'urea': ('Urea', 'signal-urea-price', '$/t'),
    'salmon': ('Norwegian salmon', 'signal-salmon-price', 'NOK/kg'),
    'eur10y': ('EUR 10-year yield', 'signal-eur-10y-rate', '%'),
    'yieldCurve': ('US 10Y–2Y yield curve', 'recession-tracker', '%'),
}
SITE = 'https://signycle.com/'
HEIGHT = 460
META_V, LOADER_V = 11, 12


def e(x):
    return html.escape(str(x), quote=True)


def embed_page(sid, name, page, unit):
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>{e(name)}: 20-year history | Signycle</title>
<meta name="robots" content="noindex, follow">
<link rel="canonical" href="{SITE}{page}">
<base target="_blank">
<style>
:root{{--ink:#0c1c2e;--text:#475569;--muted:#5f6b7a;--green:#007a5a;--border:#e5e9ec;--surface:#f8faf9;--sans:system-ui,-apple-system,'Segoe UI',Roboto,sans-serif;--mono:ui-monospace,Menlo,Consolas,monospace;}}
html,body{{margin:0;background:#fff;color:var(--text);font-family:var(--sans);}}
.emb{{padding:12px 14px 10px;border:1px solid var(--border);border-radius:12px;}}
.emb-credit{{font-size:12px;line-height:1.5;margin-top:8px;color:var(--muted);}}
.emb-credit a,.lc-src a{{color:var(--green);font-weight:600;text-decoration:none;}}
.sc-ctx{{font-size:13px;color:var(--muted);padding:40px 0;text-align:center;}}
</style>
</head>
<body>
<div class="emb">
  <div data-lr-chart="{sid}" data-unit="{e(unit)}"><div class="sc-ctx">Loading 20-year history…</div></div>
  <div class="emb-credit"><a href="{SITE}{page}">{e(name)} on Signycle</a> · Where it stands against its own 20-year history, updated automatically. Not financial advice.</div>
</div>
<script src="/signals-meta.js?v={META_V}"></script>
<script src="/signals-loader.js?v={LOADER_V}"></script>
</body>
</html>
"""


def embed_code(sid, name, page):
    return (f'<iframe src="{SITE}embed/{sid}" title="{e(name)}: 20-year history (Signycle)" width="100%" height="{HEIGHT}" '
            f'style="border:0;max-width:760px" loading="lazy"></iframe>\n'
            f'<p style="font:13px/1.4 sans-serif;margin:6px 0 0">Chart: <a href="{SITE}{page}">{e(name)}, 20-year history</a> from Signycle</p>')


def embed_box(sid, name, page):
    return ('<details class="emb-box"><summary>Embed this chart</summary><p>Free to use on your own site or blog. Paste this code where '
            'you want the chart. It updates itself, and the link under it credits Signycle.</p>'
            f'<textarea readonly rows="5" aria-label="Embed code for the {e(name)} chart">{e(embed_code(sid, name, page))}</textarea>'
            '<button type="button" class="emb-copy">Copy code</button></details>')


os.makedirs('embed', exist_ok=True)
for sid, (name, page, unit) in CHARTS.items():
    path = os.path.join('embed', sid + '.html')
    txt = embed_page(sid, name, page, unit)
    if not os.path.exists(path) or open(path, encoding='utf-8').read() != txt:
        open(path, 'w', encoding='utf-8').write(txt)
        print('wrote', path)
    f = page + '.html'
    s = open(f, encoding='utf-8').read()
    s2 = re.sub(r'<details class="emb-box">.*?</details>', '', s, flags=re.S)
    m = re.search(r'<div[^>]*data-lr-chart="%s"[^>]*><div class="sc-ctx">[^<]*</div></div>' % re.escape(sid), s2)
    if not m:
        raise SystemExit('chart for %s not found in %s' % (sid, f))
    s2 = s2[:m.end()] + embed_box(sid, name, page) + s2[m.end():]
    if s2 != s:
        open(f, 'w', encoding='utf-8').write(s2)
        print('updated', f)
