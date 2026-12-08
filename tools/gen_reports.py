"""Build the pages that are written by code from Signycle's data. Run by the daily workflow
after tools/update_data.py; it rewrites a page only when its content changed.

- cycle-report-YYYY-MM.html: the monthly "State of the cycle" report for the latest complete
  month in the World Bank data. Every figure is calculated from signal-ranges.json; nothing is
  typed by hand. Earlier months' reports are kept as an archive and never rewritten after
  their month has passed.
- cycle-report.html: the archive of monthly reports.
- salmon-price-week.html: the latest weekly salmon price against the same week in every year.
- data-sources.html and data/signycle-percentiles.csv: where each signal's data comes from, and
  Signycle's own calculated statistics for the latest month.

Only data whose terms clearly allow republishing is offered as a download: Statistics
Norway's salmon prices (CC BY 4.0, written by update_data.py) and Signycle's own statistics.
World Bank series include prices from third-party providers, ECB statistics may not be
modified and FRED marks T10Y2Y as copyrighted, so those are linked at the source instead.
"""
import calendar, datetime, glob, html, json, os, re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.chdir(ROOT)
SITE = 'https://signycle.com/'
TODAY = datetime.date.today()
WB_URL = 'https://www.worldbank.org/en/research/commodity-markets'
SOURCES = {
    'wb': ('World Bank Commodity Price Data (Pink Sheet)', WB_URL),
    'ssb': ('Statistics Norway (SSB), table 03024', 'https://www.ssb.no/en/statbank/table/03024'),
    'ecb': ('European Central Bank, AAA euro area 10-year spot yield', 'https://data.ecb.europa.eu/data/datasets/YC'),
    'fred': ('Federal Reserve Bank of St. Louis (FRED), T10Y2Y', 'https://fred.stlouisfed.org/series/T10Y2Y'),
}
# id, name, page, unit kind, source, change kind ('pct' or 'abs'), frequency
SIG = [
    ('brent', 'Brent crude', 'signal-brent-crude', 'bbl', 'wb', 'pct', 'Monthly average'),
    ('wti', 'WTI crude', 'compare-wti-brent', 'bbl', 'wb', 'pct', 'Monthly average'),
    ('spread', 'Brent–WTI spread', 'compare-wti-brent', 'bbl', 'wb', 'abs', 'Monthly average'),
    ('copper', 'Copper', 'signal-lme-copper', 't', 'wb', 'pct', 'Monthly average'),
    ('alum', 'Aluminium', 'signal-aluminium-price', 't', 'wb', 'pct', 'Monthly average'),
    ('gold', 'Gold', 'signal-gold-price', 'oz', 'wb', 'pct', 'Monthly average'),
    ('ironore', 'Iron ore (62% Fe)', 'signal-iron-ore-price', 't', 'wb', 'pct', 'Monthly average'),
    ('urea', 'Urea', 'signal-urea-price', 't', 'wb', 'pct', 'Monthly average'),
    ('salmon', 'Norwegian salmon', 'signal-salmon-price', 'kg', 'ssb', 'pct', 'Weekly, averaged by month'),
    ('eur10y', 'EUR 10-year yield (AAA)', 'signal-eur-10y-rate', 'rate', 'ecb', 'abs', 'Daily, averaged by month'),
    ('yieldCurve', 'US 10Y–2Y yield curve', 'recession-tracker', 'spreadpp', 'fred', 'abs', 'Daily, averaged by month'),
]
BANDS = [(10, 'very low'), (30, 'low'), (70, 'normal'), (90, 'high'), (101, 'very high')]
UNIT_LABEL = {'bbl': '$/bbl', 't': '$/t', 'oz': '$/oz', 'kg': 'NOK/kg', 'rate': '%', 'spreadpp': 'pp'}


def e(x):
    return html.escape(str(x), quote=True)


def mname(ym):
    return calendar.month_name[int(ym[5:7])] + ' ' + ym[:4]


def mshort(ym):
    return calendar.month_abbr[int(ym[5:7])] + ' ' + ym[:4]


def add_months(ym, k):
    y, m = int(ym[:4]), int(ym[5:7]) - 1 + k
    return '%d-%02d' % (y + m // 12, m % 12 + 1)


def money(v, unit):
    if unit in ('bbl', 't', 'oz'):
        s = ('{:,.0f}' if abs(v) >= 1000 else '{:,.1f}').format(v)
        return ('-$' + s[1:]) if s.startswith('-') else '$' + s
    if unit == 'kg':
        return 'NOK %.1f' % v
    return '%.2f' % v


def amount(v, unit):
    """The value as a phrase: '$95.3 a barrel', 'NOK 77.2 a kilo', '3.31%'."""
    per = {'bbl': ' a barrel', 't': ' a tonne', 'oz': ' an ounce', 'kg': ' a kilo'}
    if unit == 'rate':
        return '%.2f%%' % v
    if unit == 'spreadpp':
        return '%.2f percentage points' % v
    return money(v, unit) + per[unit]


def change(new, old, kind, unit):
    if old is None or new is None:
        return None, ''
    if kind == 'pct':
        c = 100 * (new / old - 1)
        return c, ('up %.0f%%' % c if c >= 0.5 else 'down %.0f%%' % -c if c <= -0.5 else 'little changed')
    c = new - old
    if unit in ('rate', 'spreadpp'):
        word = '%.2f percentage points' % abs(c)
    else:
        word = money(abs(c), unit) + ' a barrel'
    return c, ('up ' + word if c > 0.005 else 'down ' + word if c < -0.005 else 'unchanged')


def stats(sid, r, month):
    months = [add_months(r['from'], k) for k in range(r['n'])]
    if month not in months:
        return None
    i = months.index(month)
    ser = r['series']
    real = ser[i]
    xs = r['sorted']
    pct = round(100 * sum(1 for x in xs if x < real) / len(xs))
    band = [b for lim, b in BANDS if pct < lim][0]
    q = lambda f: xs[min(len(xs) - 1, int(f * len(xs)))]
    rec = r.get('recent', {})
    nom = rec.get(month, real if not r['adj'] else None)
    since = None
    trail = ser[max(0, i - 11):i]
    if trail and real >= max(trail):
        k = next((j for j in range(i - 1, -1, -1) if ser[j] >= real), None)
        since = ('highest', months[k] if k is not None else None)
    elif trail and real <= min(trail):
        k = next((j for j in range(i - 1, -1, -1) if ser[j] <= real), None)
        since = ('lowest', months[k] if k is not None else None)
    lo = min(range(len(ser)), key=lambda j: ser[j])
    hi = max(range(len(ser)), key=lambda j: ser[j])
    return dict(i=i, months=months, real=real, nom=nom, pct=pct, band=band, p10=q(0.1), p50=q(0.5), p90=q(0.9),
                prev=rec.get(add_months(month, -1)), yago=rec.get(add_months(month, -12)), since=since,
                lo=(ser[lo], months[lo]), hi=(ser[hi], months[hi]), spark=ser[max(0, i - 35):i + 1])


def sparkline(vals, label):
    w, h, p = 132, 34, 3
    lo, hi = min(vals), max(vals)
    span = (hi - lo) or 1
    pts = [(p + (w - 2 * p) * k / max(1, len(vals) - 1), h - p - (h - 2 * p) * (v - lo) / span) for k, v in enumerate(vals)]
    path = ' '.join('%.1f,%.1f' % xy for xy in pts)
    x, y = pts[-1]
    return ('<svg class="cr-spark" viewBox="0 0 %d %d" width="%d" height="%d" role="img" aria-label="%s">'
            '<polyline points="%s" fill="none" stroke="currentColor" stroke-width="1.5"/>'
            '<circle cx="%.1f" cy="%.1f" r="2.6" fill="currentColor"/></svg>') % (w, h, w, h, e(label), path, x, y)


# ---------- page shell, taken from an existing page so nav, footer and styles match ----------
SHELL = open('how-it-works.html', encoding='utf-8').read()
HEAD_END = SHELL.index('<link rel="preconnect"')
PAGE_START = SHELL.index('<div class="page">')
PAGE_END = SHELL.index('</div><!-- .page -->')
HEAD_BEFORE = SHELL[:SHELL.index('<title>')]
HEAD_AFTER = SHELL[HEAD_END:PAGE_START]
TAIL = SHELL[PAGE_END:]
EXTRA_CSS = """<style>
.cr-table{width:100%;border-collapse:collapse;font-size:0.86rem;}
.cr-table th,.cr-table td{padding:0.55rem 0.5rem;border-bottom:1px solid var(--hair);text-align:right;white-space:nowrap;}
.cr-table th:first-child,.cr-table td:first-child{text-align:left;white-space:normal;}
.cr-table th{font-family:var(--mono);font-size:0.66rem;text-transform:uppercase;letter-spacing:0.06em;color:var(--dim);font-weight:600;}
.cr-table td{font-variant-numeric:tabular-nums;color:var(--text);}
.cr-scroll{overflow-x:auto;margin:0.6rem 0 0.4rem;}
.cr-sig{display:grid;grid-template-columns:minmax(0,1fr) auto;gap:0.3rem 1rem;align-items:start;padding:1.1rem 0;border-top:1px solid var(--hair);}
.cr-sig:first-of-type{border-top:0;}
.cr-sig h3{margin:0 0 0.3rem !important;}
.cr-spark{color:var(--green);margin-top:0.3rem;}
.cr-band{display:inline-block;font-family:var(--mono);font-size:0.62rem;text-transform:uppercase;letter-spacing:0.08em;padding:0.15rem 0.45rem;border-radius:999px;background:var(--hair);color:var(--ink);margin-left:0.4rem;vertical-align:middle;}
.cr-list{list-style:none;padding:0;margin:0.4rem 0 0;}
.cr-list li{padding:0.55rem 0;border-top:1px solid var(--hair);}
.cr-list li:first-child{border-top:0;}
@media (max-width:560px){.cr-sig{grid-template-columns:1fr;}}
</style>
"""


def page(title, desc, path, eyebrow, h1, lede, body, ld):
    url = SITE + path
    head = (HEAD_BEFORE + '<title>%s | Signycle</title>\n<meta name="description" content="%s">\n'
            '<meta property="og:title" content="%s | Signycle">\n<meta property="og:description" content="%s">\n'
            '<meta property="og:type" content="article">\n<meta property="og:url" content="%s">\n'
            '<meta property="og:site_name" content="Signycle">\n<meta property="og:image" content="https://signycle.com/og-image.png">\n'
            '<meta name="twitter:card" content="summary_large_image">\n<link rel="canonical" href="%s">\n') % (
        e(title), e(desc), e(title), e(desc), url, url)
    head += ''.join('<script type="application/ld+json">%s</script>\n' % json.dumps(x, ensure_ascii=False).replace('<', '\\u003c') for x in ld)
    hero = ('<div class="page">\n\n<section class="tool-hero">\n<div class="wrap">\n  <div class="dash-eyebrow">%s</div>\n'
            '  <h1 class="tool-h1">%s</h1>\n  <p class="tool-lede">%s</p>\n</div>\n</section>\n\n<div class="wrap">\n  <div class="doc">\n') % (eyebrow, h1, lede)
    return head + HEAD_AFTER.replace('</head>', EXTRA_CSS + '</head>', 1) + hero + body + '\n  </div>\n</div>\n\n' + TAIL


def crumbs(items):
    return {"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": [
        {"@type": "ListItem", "position": k + 1, "name": n, "item": SITE + u} for k, (n, u) in enumerate(items)]}


def write_if_changed(path, text, stable=None):
    """Write only when the content changed, ignoring lines that hold the generation date."""
    if os.path.exists(path):
        old = open(path, encoding='utf-8').read()
        strip = lambda s: re.sub(r'(dateModified": "|Generated on |data-generated=")[^"<]*', '', s)
        if strip(old) == strip(text):
            return False
    open(path, 'w', encoding='utf-8').write(text)
    return True


def published(path):
    if os.path.exists(path):
        m = re.search(r'"datePublished": "(\d{4}-\d{2}-\d{2})', open(path, encoding='utf-8').read())
        if m:
            return m.group(1)
    return TODAY.isoformat()


# ---------- the monthly report ----------
R = json.load(open('signal-ranges.json'))
MONTH = R['signals']['brent']['to']  # latest complete month in the World Bank data
rows = []
for sid, name, pg, unit, src, kind, freq in SIG:
    r = R['signals'].get(sid)
    st = stats(sid, r, MONTH) if r else None
    if st:
        rows.append((sid, name, pg, unit, src, kind, freq, r, st))

counts = {b: [n for _, n, *_rest, st in rows if st['band'] == b] for _, b in BANDS}
movers = sorted([(abs(change(st['nom'], st['prev'], 'pct', u)[0]), n, change(st['nom'], st['prev'], 'pct', u)[1])
                 for _, n, _p, u, _s, k, _f, _r, st in rows if k == 'pct' and st['prev'] and st['nom']], reverse=True)[:2]
summary = []
hi_n = counts['high'] + counts['very high']
lo_n = counts['low'] + counts['very low']
summary.append('Of the %d signals with 20 years of free data, %d %s high or very high in their own range, %d %s in the normal range and %d %s low or very low.' % (
    len(rows), len(hi_n), 'was' if len(hi_n) == 1 else 'were', len(counts['normal']), 'was' if len(counts['normal']) == 1 else 'were',
    len(lo_n), 'was' if len(lo_n) == 1 else 'were'))
if counts['very high']:
    summary.append('Very high: %s.' % ', '.join(counts['very high']))
if counts['very low']:
    summary.append('Very low: %s.' % ', '.join(counts['very low']))
if movers:
    summary.append('The biggest moves from the month before: %s.' % '; '.join('%s, %s' % (n, t) for _, n, t in movers))
summary_text = ' '.join(summary)

table = ['<div class="cr-scroll"><table class="cr-table"><thead><tr><th>Signal</th><th>%s</th><th>vs %s</th><th>vs %s</th><th>20-year percentile</th></tr></thead><tbody>' % (
    mshort(MONTH), mshort(add_months(MONTH, -1)), mshort(add_months(MONTH, -12)))]
sections = []
for sid, name, pg, unit, src, kind, freq, r, st in rows:
    nom = st['nom'] if st['nom'] is not None else st['real']
    _, mom = change(nom, st['prev'], kind, unit)
    _, yoy = change(nom, st['yago'], kind, unit)
    val = money(nom, unit) if unit not in ('rate', 'spreadpp') else ('%.2f%%' % nom if unit == 'rate' else '%.2f pp' % nom)
    short = lambda t: t.replace('percentage points', 'pp').replace(' a barrel', '').replace('little changed', '≈0').replace('unchanged', '0')
    table.append('<tr><td><a href="%s">%s</a></td><td>%s</td><td>%s</td><td>%s</td><td>%d</td></tr>' % (
        pg, e(name), e(val), e(short(mom) or '–'), e(short(yoy) or '–'), st['pct']))
    if sid == 'spread':
        s1 = 'Brent averaged %s a barrel %s than WTI in %s' % (money(abs(nom), unit), 'more' if nom >= 0 else 'less', mname(MONTH))
    elif sid == 'yieldCurve':
        s1 = 'The US 10-year Treasury yield averaged %.2f percentage points %s the 2-year yield in %s' % (abs(nom), 'above' if nom >= 0 else 'below', mname(MONTH))
    else:
        s1 = '%s averaged %s in %s' % (name, amount(nom, unit), mname(MONTH))
    parts = []
    if mom:
        parts.append('%s from %s' % (mom, calendar.month_name[int(add_months(MONTH, -1)[5:])]))
    if yoy:
        parts.append('%s from %s' % (yoy, mname(add_months(MONTH, -12))))
    s1 += (', ' + ' and '.join(parts) if parts else '') + '.'
    adj = 'Adjusted for inflation, ' if r['adj'] else ''
    s2 = '%s%s higher than in %d%% of months since %s, which is %s for the last 20 years.' % (
        adj, 'that is' if adj else 'That is', st['pct'], mname(r['from']), {'normal': 'in the normal range'}.get(st['band'], st['band']))
    s3 = ''
    if st['since']:
        word, when = st['since']
        lead = 'On the same basis, it was' if adj else 'It was'
        s3 = (' %s the %s monthly average since %s.' % (lead, word, mname(when))) if when else (
            ' %s the %s monthly average in the 20 years shown.' % (lead, word))
    if sid == 'salmon':
        s3 += ' The salmon price is not adjusted for inflation, and it is seasonal, so the comparison with the same month a year earlier says more than the change from the month before. Week by week: <a href="salmon-price-week">the salmon price this week against every year since 2000</a>.'
    if sid == 'yieldCurve':
        s3 += ' A negative value means the curve is inverted.' if nom < 0 else ' A positive value means the curve is not inverted.'
    sections.append('<div class="cr-sig"><div><h3><a href="%s">%s</a><span class="cr-band">%s</span></h3><p>%s %s%s</p></div>%s</div>' % (
        pg, e(name), e(st['band']), s1, s2, s3, sparkline(st['spark'], '%s, last 36 months' % name)))
table.append('</tbody></table></div>')

src_items = []
for key in ('wb', 'ssb', 'ecb', 'fred'):
    n, u = SOURCES[key]
    src_items.append('<a href="%s">%s</a>' % (u, e(n)))
cpi = R.get('cpiMonth', '')
report_path = 'cycle-report-%s' % MONTH
report_file = report_path + '.html'
title = 'State of the Cycle: %s' % mname(MONTH)
desc = 'Where oil, metals, fertiliser, salmon and interest rates stood against their own 20-year history in %s, calculated from World Bank, ECB, FRED and Statistics Norway data.' % mname(MONTH)
body = ('  <div class="card">\n    <h2>Summary</h2>\n    <p>%s</p>\n%s\n    <p class="foot-note">Monthly averages. Changes are in plain units; percentiles compare %s with every month of the last 20 years%s. Bands: below the 10th percentile is very low, 10th&ndash;30th low, 30th&ndash;70th normal, 70th&ndash;90th high, above the 90th very high. <a href="how-it-works">How the percentile is calculated</a>.</p>\n  </div>\n'
        '  <div class="card" style="margin-top:1.2rem;">\n    <h2>Signal by signal</h2>\n    %s\n  </div>\n'
        '  <p class="foot-note">Sources: %s. Dollar prices are adjusted for US inflation (CPI-U, to %s) for the percentile and the chart. Each line shows the last 36 months. Written by code from the data: no figure on this page is typed by hand. Generated on <span data-generated="%s">%s</span>. This describes where prices stood; it is not a forecast and not financial advice. More months: <a href="cycle-report">all monthly reports</a>. The data behind it: <a href="data-sources">data and sources</a>.</p>') % (
    e(summary_text), '\n'.join(table), mname(MONTH),
    ' (dollar prices adjusted for inflation; salmon and interest rates are not)', '\n    '.join(sections), '; '.join(src_items), e(mname(cpi) if cpi else ''), TODAY.isoformat(), TODAY.strftime('%-d %b %Y'))
ld = [crumbs([('Signycle', ''), ('Monthly cycle reports', 'cycle-report'), (title, report_path)]),
      {"@context": "https://schema.org", "@type": "Article", "headline": title, "description": desc,
       "author": {"@type": "Organization", "name": "Signycle", "url": SITE}, "publisher": {"@type": "Organization", "name": "Signycle", "url": SITE,
       "logo": {"@type": "ImageObject", "url": SITE + "apple-touch-icon.png"}}, "mainEntityOfPage": SITE + report_path,
       "image": SITE + "og-image.png", "datePublished": published(report_file), "dateModified": TODAY.isoformat()}]
changed = []
existing = sorted(glob.glob('cycle-report-*.html'))
# Earlier months' reports are an archive: only the current month's report is (re)written.
if not existing or report_file >= existing[-1]:
    lede = 'Where oil, metals, fertiliser, salmon and interest rates stood in %s, each against its own 20-year history. Written by code from official data.' % e(mname(MONTH))
    if write_if_changed(report_file, page(title, desc, report_path, 'Monthly report &middot; %s' % e(mname(MONTH)),
                                          'State of the cycle: <em>%s</em>' % e(mname(MONTH)), lede, body, ld)):
        changed.append(report_file)

# ---------- the archive ----------
idx_path = 'data/reports.json'
reports = json.load(open(idx_path)) if os.path.exists(idx_path) else {}
reports[MONTH] = summary_text
os.makedirs('data', exist_ok=True)
txt = json.dumps(reports, indent=1, sort_keys=True, ensure_ascii=False) + '\n'
if not os.path.exists(idx_path) or open(idx_path).read() != txt:
    open(idx_path, 'w').write(txt)
items = ''.join('<li><a href="cycle-report-%s"><b>%s</b></a><br>%s</li>' % (m, e(mname(m)), e(reports[m])) for m in sorted(reports, reverse=True))
arch_body = ('  <div class="card">\n    <h2>Monthly reports</h2>\n    <p>Each month, once the World Bank publishes the previous month&rsquo;s prices, Signycle writes a short report on where every signal with 20 years of free data stood: its monthly average, the change from the month before and from a year earlier, and its percentile in its own 20-year history. The reports are written by code from the data, with no figures typed by hand.</p>\n'
             '    <ul class="cr-list">%s</ul>\n  </div>\n  <p class="foot-note">Not financial advice. See <a href="how-it-works">how it works</a> and <a href="data-sources">data and sources</a>.</p>') % items
arch_title = 'State of the Cycle: Monthly Reports'
arch_desc = 'Monthly reports on where oil, metals, fertiliser, salmon and interest rates stand against their own 20-year history, written by code from official data.'
latest_pub = TODAY.isoformat()
arch_ld = [crumbs([('Signycle', ''), ('Monthly cycle reports', 'cycle-report')]),
           {"@context": "https://schema.org", "@type": "CollectionPage", "name": arch_title, "description": arch_desc, "url": SITE + "cycle-report",
            "dateModified": TODAY.isoformat()}]
if write_if_changed('cycle-report.html', page(arch_title, arch_desc, 'cycle-report', 'Monthly report', 'State of the <em>cycle</em>',
                                              'Where each signal stood at the end of every month, against its own 20-year history.', arch_body, arch_ld)):
    changed.append('cycle-report.html')

# ---------- data page and Signycle's own statistics ----------
csv = ['signal,month,monthly_average,unit,percentile_20y,band,p10_20y,median_20y,p90_20y,low_20y,low_month,high_20y,high_month,inflation_adjusted,window_from,source']
for sid, name, pg, unit, src, kind, freq, r, st in rows:
    nom = st['nom'] if st['nom'] is not None else st['real']
    csv.append(','.join(str(x) for x in [sid, MONTH, nom, UNIT_LABEL[unit], st['pct'], st['band'], st['p10'], st['p50'], st['p90'],
                                         st['lo'][0], st['lo'][1], st['hi'][0], st['hi'][1], 'yes' if r['adj'] else 'no', r['from'],
                                         '"%s; statistics calculated by Signycle"' % SOURCES[src][0]]))
csv_text = '\n'.join(csv) + '\n'
if not os.path.exists('data/signycle-percentiles.csv') or open('data/signycle-percentiles.csv').read() != csv_text:
    open('data/signycle-percentiles.csv', 'w').write(csv_text)
    changed.append('data/signycle-percentiles.csv')

trs = []
for sid, name, pg, unit, src, kind, freq, r, st in rows:
    n, u = SOURCES[src]
    trs.append('<tr><td><a href="%s">%s</a></td><td>%s</td><td>%s</td><td><a href="%s">%s</a></td></tr>' % (
        pg, e(name), e(freq), e(UNIT_LABEL[unit]), u, e(n)))
salmon_rows = sum(1 for _ in open('data/salmon-weekly.csv')) - 1 if os.path.exists('data/salmon-weekly.csv') else 0
data_body = ('  <div class="card">\n    <h2>Free downloads</h2>\n'
             '    <h3><a href="data/signycle-percentiles.csv">Signycle percentiles, %s</a> (CSV)</h3>\n'
             '    <p>For each signal: the monthly average for %s, its percentile in the last 20 years, the 10th percentile, median and 90th percentile, and the 20-year low and high with their months. Dollar statistics are in today&rsquo;s dollars (adjusted with US CPI-U). Calculated by Signycle and updated each month. Free to reuse with a link to signycle.com; the underlying prices remain subject to their sources&rsquo; terms.</p>\n'
             '    <h3><a href="data/salmon-weekly.csv">Norwegian salmon export price, weekly since 2000</a> (CSV, %d weeks)</h3>\n'
             '    <p>The weekly export price of fresh farmed salmon in NOK per kilo, republished unchanged from <a href="https://www.ssb.no/en/statbank/table/03024">Statistics Norway table 03024</a> under its <a href="https://www.ssb.no/en/diverse/lisens">CC BY 4.0 licence</a>. Credit Statistics Norway (SSB) if you use it. Updated each week.</p>\n  </div>\n'
             '  <div class="card" style="margin-top:1.2rem;">\n    <h2>Where each signal&rsquo;s history comes from</h2>\n'
             '    <p>Signycle does not republish the other price histories. World Bank prices include data from third-party providers, ECB statistics may only be reused unmodified, and FRED marks this series as copyrighted, so please download them from the source:</p>\n'
             '    <div class="cr-scroll"><table class="cr-table"><thead><tr><th>Signal</th><th>Frequency</th><th>Unit</th><th>Source</th></tr></thead><tbody>%s</tbody></table></div>\n'
             '    <p>Live prices on the site come from futures prices via Yahoo Finance and are not offered for download. See <a href="how-it-works">how it works</a> for how each signal is calculated.</p>\n  </div>\n'
             '  <p class="foot-note">Monthly reports built from this data: <a href="cycle-report">State of the cycle</a>. Not financial advice.</p>') % (
    e(mname(MONTH)), e(mname(MONTH)), salmon_rows, ''.join(trs))
data_title = 'Data and Sources: Commodity, Salmon and Rate History'
data_desc = 'Free downloads of Signycle’s 20-year percentile statistics and the weekly Norwegian salmon export price since 2000, plus the official source for every signal.'
data_ld = [crumbs([('Signycle', ''), ('Data and sources', 'data-sources')]),
           {"@context": "https://schema.org", "@type": "Dataset", "name": "Signycle 20-year percentiles for commodity prices, salmon and interest rates",
            "description": "Monthly statistics calculated by Signycle for oil, copper, aluminium, gold, iron ore, urea, Norwegian salmon, the euro area AAA 10-year yield and the US 10-year minus 2-year yield curve: the latest monthly average, its percentile in the last 20 years, the 10th percentile, median, 90th percentile and the 20-year low and high.",
            "url": SITE + "data-sources", "creator": {"@type": "Organization", "name": "Signycle", "url": SITE}, "isAccessibleForFree": True,
            "temporalCoverage": "%s/%s" % (R['signals']['brent']['from'], MONTH), "dateModified": TODAY.isoformat(),
            "distribution": [{"@type": "DataDownload", "encodingFormat": "text/csv", "contentUrl": SITE + "data/signycle-percentiles.csv"}]},
           {"@context": "https://schema.org", "@type": "Dataset", "name": "Norwegian salmon export price, weekly (NOK per kg)",
            "description": "Weekly export price of fresh farmed Norwegian salmon in NOK per kilo since January 2000, republished unchanged from Statistics Norway (SSB) table 03024.",
            "url": SITE + "data-sources", "license": "https://creativecommons.org/licenses/by/4.0/", "isAccessibleForFree": True,
            "creator": {"@type": "Organization", "name": "Statistics Norway (SSB)", "url": "https://www.ssb.no/en"},
            "temporalCoverage": "2000-01-03/..", "dateModified": TODAY.isoformat(),
            "distribution": [{"@type": "DataDownload", "encodingFormat": "text/csv", "contentUrl": SITE + "data/salmon-weekly.csv"}]}]
if write_if_changed('data-sources.html', page(data_title, data_desc, 'data-sources', 'Data', 'Data and <em>sources</em>',
                                      'Free downloads of Signycle&rsquo;s own statistics and the weekly salmon price, and the official source for every other signal.', data_body, data_ld)):
    changed.append('data-sources.html')

# ---------- salmon: this week against the same week in every year since 2000 ----------
weeks = {}
for line in open('data/salmon-weekly.csv').read().splitlines()[1:]:
    wk, end, v, *_ = line.split(',')
    weeks[(int(wk[:4]), int(wk[6:]))] = (float(v), end)
(ly, lw) = max(weeks)
cur, cur_end = weeks[(ly, lw)]
end_d = datetime.date.fromisoformat(cur_end)
same = sorted(((y, weeks[(y, lw)][0]) for (y, w) in weeks if w == lw and y < ly), key=lambda t: t[0])
prev = weeks.get((ly, lw - 1)) or weeks.get((ly - 1, max([w for (y, w) in weeks if y == ly - 1] or [52])))
last_year = weeks.get((ly - 1, lw))
higher = [y for y, v in same if v > cur]
best = max(same, key=lambda t: t[1]) if same else None
recent = [v for y, v in same if y >= ly - 10]
avg10 = sum(recent) / len(recent) if recent else None


def pct(a, b):
    c = 100 * (a / b - 1)
    return ('up %.1f%%' % c) if c >= 0.05 else ('down %.1f%%' % -c) if c <= -0.05 else 'unchanged'


sal_sent = ['In week %d of %d (ending %s), the export price of fresh Norwegian salmon was NOK %.2f a kilo' % (lw, ly, end_d.strftime('%-d %B'), cur)]
bits = []
if prev:
    bits.append('%s from the week before' % pct(cur, prev[0]))
if last_year:
    bits.append('%s from week %d of %d' % (pct(cur, last_year[0]), lw, ly - 1))
sal_sent[0] += (', ' + ' and '.join(bits) if bits else '') + '.'
if same:
    rank = len(higher) + 1
    sal_sent.append('Compared with week %d in each of the %d earlier years since %d, it ranks %s%s.' % (
        lw, len(same), same[0][0], 'the highest' if rank == 1 else '%s highest' % ({2: '2nd', 3: '3rd'}.get(rank, '%dth' % rank)),
        '' if rank == 1 else '; the highest week-%d price was NOK %.2f in %d' % (lw, best[1], best[0])))
if avg10:
    sal_sent.append('Over the ten years %d–%d, week %d averaged NOK %.2f, so this week is %s that average.' % (
        ly - 10, ly - 1, lw, avg10, pct(cur, avg10).replace('up ', '').replace('down ', '') + (' above' if cur > avg10 else ' below') if abs(cur / avg10 - 1) >= 0.0005 else 'in line with'))

# seasonal chart: weekly range of the last ten full years, their median, last year and this year
W, H, PL, PR, PT, PB = 720, 300, 46, 12, 14, 30
yrs = list(range(ly - 10, ly))
band = {}
for w in range(1, 53):
    vs = sorted(weeks[(y, w)][0] for y in yrs if (y, w) in weeks)
    if vs:
        band[w] = (vs[0], vs[len(vs) // 2] if len(vs) % 2 else (vs[len(vs) // 2 - 1] + vs[len(vs) // 2]) / 2, vs[-1])
this_year = [(w, weeks[(ly, w)][0]) for w in range(1, 53) if (ly, w) in weeks] or [(1, cur)]  # week 53 is left off the 52-week chart
prev_year = [(w, weeks[(ly - 1, w)][0]) for w in range(1, 53) if (ly - 1, w) in weeks]
allv = [x for b in band.values() for x in (b[0], b[2])] + [v for _, v in this_year + prev_year]
lo_v, hi_v = (min(allv) // 10) * 10, (max(allv) // 10 + 1) * 10
X = lambda w: PL + (W - PL - PR) * (w - 1) / 51
Y = lambda v: PT + (H - PT - PB) * (1 - (v - lo_v) / (hi_v - lo_v))
pl = lambda pts: ' '.join('%.1f,%.1f' % (X(w), Y(v)) for w, v in pts)
area = ' '.join('%.1f,%.1f' % (X(w), Y(band[w][2])) for w in sorted(band)) + ' ' + ' '.join('%.1f,%.1f' % (X(w), Y(band[w][0])) for w in sorted(band, reverse=True))
grid = ''.join('<line x1="%d" x2="%d" y1="%.1f" y2="%.1f" stroke="var(--hair)"/><text x="%d" y="%.1f" font-size="10" text-anchor="end" fill="var(--dim)">%d</text>' % (
    PL, W - PR, Y(v), Y(v), PL - 6, Y(v) + 3, v) for v in range(int(lo_v), int(hi_v) + 1, 20))
xt = ''.join('<text x="%.1f" y="%d" font-size="10" text-anchor="middle" fill="var(--dim)">%s</text>' % (X(w), H - 8, 'Week %d' % w if w == 1 else str(w)) for w in (1, 10, 20, 30, 40, 52))
cx, cy = X(this_year[-1][0]), Y(this_year[-1][1])
svg = ('<svg viewBox="0 0 %d %d" width="100%%" role="img" aria-label="Weekly salmon price: %d so far and %d, against the range and median of %d–%d" style="max-width:%dpx;display:block">' % (W, H, ly, ly - 1, ly - 10, ly - 1, W) +
       grid + '<polygon points="%s" fill="#dbe7f3" opacity="0.8"/>' % area +
       '<polyline points="%s" fill="none" stroke="#7b8ca3" stroke-width="1.2" stroke-dasharray="4 3"/>' % pl([(w, band[w][1]) for w in sorted(band)]) +
       '<polyline points="%s" fill="none" stroke="#94a3b8" stroke-width="1.5"/>' % pl(prev_year) +
       '<polyline points="%s" fill="none" stroke="var(--green)" stroke-width="2.4"/>' % pl(this_year) +
       '<circle cx="%.1f" cy="%.1f" r="4" fill="var(--green)"/>' % (cx, cy) + xt + '</svg>')
legend = ('<p class="foot-note" style="margin-top:0.4rem">Green: %d so far. Grey: %d. Shaded: the lowest to highest price in each week of %d–%d; dashed: their median. NOK per kilo, not adjusted for inflation.</p>' % (ly, ly - 1, ly - 10, ly - 1))
trows = ''.join('<tr><td>%d</td><td>%.2f</td><td>%s</td></tr>' % (y, v, e(pct(cur, v).replace('up', 'this week is').replace('down', 'this week is') + (' higher' if cur > v else ' lower' if cur < v else ''))) for y, v in reversed(same))
sal_path = 'salmon-price-week'
sal_title = 'Salmon Price This Week Against Every Year Since 2000'
sal_desc = 'The latest weekly export price of Norwegian salmon from Statistics Norway, compared with the same week in every year since 2000. Updated automatically each week.'
sal_body = ('  <div class="card">\n    <h2>Week %d, %d</h2>\n    <p>%s</p>\n    <div style="margin-top:1rem">%s</div>\n%s\n  </div>\n'
            '  <div class="card" style="margin-top:1.2rem;">\n    <h2>Week %d in every year</h2>\n    <div class="cr-scroll"><table class="cr-table"><thead><tr><th>Year</th><th>NOK/kg</th><th>This week compared</th></tr></thead><tbody>%s</tbody></table></div>\n  </div>\n'
            '  <p class="foot-note">Source: <a href="https://www.ssb.no/en/statbank/table/03024">Statistics Norway (SSB), table 03024</a>, weekly export price of fresh farmed salmon (<a href="https://www.ssb.no/en/diverse/lisens">CC BY 4.0</a>). Weeks are ISO weeks; the week ends on the date shown. Prices are in kroner and not adjusted for inflation, so comparisons with early years flatter today&rsquo;s prices. Written by code from the data: no figure on this page is typed by hand. Generated on <span data-generated="%s">%s</span>. Download the full weekly series on <a href="data-sources">data and sources</a>. See also the <a href="signal-salmon-price">salmon signal</a> and the <a href="cycle-report">monthly cycle report</a>. Not financial advice.</p>') % (
    lw, ly, ' '.join(e(x) for x in sal_sent), svg, legend, lw, trows, TODAY.isoformat(), TODAY.strftime('%-d %b %Y'))
sal_ld = [crumbs([('Signycle', ''), ('Norwegian salmon', 'signal-salmon-price'), ('Salmon price this week', sal_path)]),
          {"@context": "https://schema.org", "@type": "Article", "headline": sal_title, "description": sal_desc,
           "author": {"@type": "Organization", "name": "Signycle", "url": SITE}, "publisher": {"@type": "Organization", "name": "Signycle", "url": SITE,
           "logo": {"@type": "ImageObject", "url": SITE + "apple-touch-icon.png"}}, "mainEntityOfPage": SITE + sal_path,
           "image": SITE + "og-image.png", "datePublished": published(sal_path + '.html'), "dateModified": TODAY.isoformat()}]
if write_if_changed(sal_path + '.html', page(sal_title, sal_desc, sal_path, 'Norwegian salmon &middot; week %d' % lw, 'Salmon price <em>this week</em>',
                                             'The latest weekly export price, compared with the same week in every year since %d.' % (same[0][0] if same else 2000), sal_body, sal_ld)):
    changed.append(sal_path + '.html')

# ---------- site search entries for these pages ----------
si = json.load(open('search-index.json'))
want = {
    report_path: (title, desc), 'cycle-report': (arch_title, arch_desc), 'data-sources': (data_title, data_desc),
    sal_path: (sal_title, sal_desc)}
for k, (t, d) in want.items():
    entry = {"url": k, "title": t, "desc": d, "category": "tool", "exchange": "", "signal": "", "signals": ["cycle"], "tickers": [],
             "keywords": (t + ' ' + d).lower()}
    cur = [x for x in si if x.get('url') == k]
    if cur and cur[0] == entry:
        continue
    si = [x for x in si if x.get('url') != k] + [entry]
    json.dump(si, open('search-index.json', 'w'), ensure_ascii=False)
    changed.append('search-index.json')
print('report month', MONTH, '| changed:', changed or 'nothing')
