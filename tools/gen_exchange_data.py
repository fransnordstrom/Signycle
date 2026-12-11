"""Fill the data-driven blocks on rebuilt exchange pages.

A rebuilt exchange page can contain these blocks; everything between the markers is
replaced on every run (the daily workflow), so the text always matches the data:

  <!--auto:drivers-->...<!--/auto:drivers-->        which signals the page's stocks follow,
                                                       and where each signal stood in its latest month
  <!--auto:salmon-season-->...<!--/auto:salmon-season-->   how the salmon price has moved through
                                                       the year, from Statistics Norway's weekly data

The stock list is read from the page's own ROWS array (name, ticker, page, signal id, label).
Positions use the same rule as the site's JavaScript (signals-meta.js): the share of the 20-year
monthly history below the latest monthly average, in today's money where the history is
inflation-adjusted.
"""
import calendar, csv, datetime, glob, html, json, os, re, statistics

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.chdir(ROOT)
BANDS = [(10, 'very low'), (30, 'low'), (70, 'in its normal range'), (90, 'high'), (101, 'very high')]
NAMES = {'brent': 'Brent crude', 'wti': 'WTI crude', 'spread': 'Brent–WTI spread', 'copper': 'Copper',
         'alum': 'Aluminium', 'gold': 'Gold', 'ironore': 'Iron ore', 'urea': 'Urea (fertiliser)',
         'salmon': 'Norwegian salmon price', 'eur10y': 'Euro 10-year yield', 'yieldCurve': 'US yield curve',
         'steel': 'US hot-rolled steel', 'defense': 'NATO defence spending'}
NO_SOURCE = {'bdi': 'dry bulk rates (Baltic Dry Index)', 'vlcc': 'crude tanker rates (VLCC)', 'lng': 'LNG carrier rates',
             'scfi': 'container freight rates', 'pctc': 'car carrier rates', 'nbsk': 'pulp prices', 'rig': 'offshore rig utilisation',
             'flying': 'wide-body flying hours', 'wfe': 'semiconductor equipment spending', 'lithium': 'lithium prices', 'pmi': 'the global PMI'}
PAGES = {'brent': 'signal-brent-crude', 'copper': 'signal-lme-copper', 'alum': 'signal-aluminium-price', 'gold': 'signal-gold-price',
         'ironore': 'signal-iron-ore-price', 'urea': 'signal-urea-price', 'salmon': 'signal-salmon-price', 'eur10y': 'signal-eur-10y-rate',
         'steel': 'signal-us-hrc-steel', 'defense': 'signal-nato-defence', 'bdi': 'signal-baltic-dry-index', 'vlcc': 'signal-vlcc-rate',
         'lng': 'signal-lng-freight-rate', 'pctc': 'signal-pctc-car-carrier', 'rig': 'signal-rig-utilization', 'scfi': 'signal-scfi-container',
         'nbsk': 'signal-nbsk-pulp-price', 'lithium': 'signal-lithium-carbonate', 'pmi': 'signal-global-pmi'}

ranges = json.load(open('signal-ranges.json'))['signals']


def month_label(ym):
    return '%s %s' % (calendar.month_name[int(ym[5:])], ym[:4])


def position(sid):
    r = ranges.get(sid)
    if not r:
        return None
    # use the last complete month: the current month's average may rest on a week or two
    to, k = r['to'], -1
    if to == datetime.date.today().strftime('%Y-%m'):
        y, m = int(to[:4]), int(to[5:]) - 1
        to, k = ('%d-%02d' % (y - 1, 12) if m == 0 else '%d-%02d' % (y, m)), -2
    v = r['series'][k]
    below = sum(1 for x in r['sorted'] if x < v)
    pct = round(100 * below / len(r['sorted']))
    label = [b[1] for b in BANDS if pct < b[0]][0]
    return pct, label, to


def link(sid, text):
    return '<a href="%s">%s</a>' % (PAGES[sid], text) if sid in PAGES else text


def drivers(rows):
    by, other = {}, {}
    for r in rows:
        if r[3]:
            by.setdefault(r[3], []).append(r[0])
        elif len(r) > 4 and r[4]:
            other.setdefault(r[4], []).append(r[0])
    order = sorted(by, key=lambda k: (-len(by[k]), k))
    tracked, untracked, nohist = [], [], []
    for sid in order:
        names = by[sid]
        who = ', '.join(names[:-1]) + ' and ' + names[-1] if len(names) > 1 else names[0]
        p = position(sid)
        if p:
            pct, label, to = p
            tracked.append('<li><b>%s</b> (%d %s: %s). In %s its monthly average was %s, higher than in %d%% of the months in the past 20 years%s.</li>' % (
                link(sid, NAMES.get(sid, sid)), len(names), 'stock' if len(names) == 1 else 'stocks', html.escape(who),
                month_label(to), label, pct, ', in today’s money' if ranges[sid]['adj'] else ''))
        elif sid in NO_SOURCE:
            untracked.append('%s (%s)' % (link(sid, NO_SOURCE[sid]), html.escape(who)))
        else:
            nohist.append('%s (%s)' % (link(sid, NAMES.get(sid, sid)), html.escape(who)))
    out = '<ul class="drv">' + ''.join(tracked) + '</ul>' if tracked else ''
    if nohist:
        out += ('<p>Signycle shows a current value but no 20-year history for %s, so it does not place it in a range.</p>'
                % '; '.join(nohist))
    if untracked:
        out += ('<p>%s follow prices Signycle has no free, reliable source for, so it shows no reading for them: %s.</p>'
                % ('The other stocks' if tracked or nohist else 'These stocks', '; '.join(untracked)))
    if other:
        out += '<p>%s</p>' % ' '.join('%s %s most tied to %s, which Signycle does not track.' % (
            html.escape(', '.join(v[:-1]) + ' and ' + v[-1] if len(v) > 1 else v[0]), 'are' if len(v) > 1 else 'is',
            html.escape(k[0].lower() + k[1:])) for k, v in other.items())
    return out


def salmon_season():
    rows = list(csv.DictReader(open('data/salmon-weekly.csv')))
    by = {}
    for r in rows:
        y, w = int(r['week'][:4]), int(r['week'][6:])
        by.setdefault(y, {})[w] = float(r['nok_per_kg'])
    last_full = max(y for y in by if 52 in by[y] or 53 in by[y])
    years = [y for y in range(last_full - 9, last_full + 1) if all(w in by.get(y, {}) for w in range(1, 53))]
    def q(y, a, b):
        return sum(by[y][w] for w in range(a, b + 1)) / (b - a + 1)
    q3_lowest = sum(1 for y in years if q(y, 27, 39) <= min(q(y, 1, 13), q(y, 14, 26), q(y, 40, 52)))
    q3_below_q2 = sum(1 for y in years if q(y, 27, 39) < q(y, 14, 26))
    drop = [100 * (by[y][40] / by[y][16] - 1) for y in years]
    fell = sum(1 for d in drop if d < 0)
    return ('<p>Using Statistics Norway&rsquo;s weekly export prices for %d&ndash;%d: the average price in the third quarter (July to September) '
            'was lower than in the second quarter in %d of the %d years, and the lowest of the four quarters in %d. From mid-April (week 16) '
            'to early October (week 40) the price fell in %d of the %d years, by a median of %d%%. So a salmon farmer&rsquo;s quarterly '
            'results reflect the time of year as well as the cycle. The <a href="salmon-price-week">weekly salmon page</a> compares the '
            'latest week with the same week in every year since 2000.</p>'
            % (years[0], years[-1], q3_below_q2, len(years), q3_lowest, fell, len(years), round(-statistics.median(drop))))


def fill(s, key, content):
    a, b = '<!--auto:%s-->' % key, '<!--/auto:%s-->' % key
    i, j = s.find(a), s.find(b)
    if i < 0 or j < 0:
        return s
    return s[:i + len(a)] + content + s[j:]


changed = 0
for f in sorted(glob.glob('*.html')):
    s = open(f, encoding='utf-8').read()
    if '<!--auto:' not in s:
        continue
    m = re.search(r'var ROWS = (\[\[.*?\]\])[,;]', s)
    t = s
    if m and '<!--auto:drivers-->' in s:
        t = fill(t, 'drivers', drivers(json.loads(m.group(1))))
    if '<!--auto:salmon-season-->' in s:
        t = fill(t, 'salmon-season', salmon_season())
    if t != s:
        open(f, 'w', encoding='utf-8').write(t)
        changed += 1
print('exchange data blocks updated in', changed, 'pages')
