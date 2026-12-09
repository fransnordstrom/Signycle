"""Daily data update for Signycle. Runs in GitHub Actions (.github/workflows/update-data.yml);
nothing on the site needs to be updated by hand.

It writes these files, and only when the data actually changed:
- signal-ranges.json: 20 years of monthly history for each signal with free long-run data,
  used for the percentile, the 3-month change and the 20-year charts.
- signals-data.json: the latest official value for those signals. The site shows it when
  the Worker has no live price (and always for urea and salmon, which have no live price).
- data/salmon-weekly.csv: the weekly salmon export price, republished unchanged (CC BY 4.0).

Run locally:  python3 -I tools/update_data.py [--data DIR] [--pinksheet URL] [--dry-run]
Downloads go into --data (default: a new temporary directory; treat them as untrusted input).

Sources
- World Bank Commodity Price Data (Pink Sheet), monthly xlsx: Brent, WTI, copper, aluminium,
  gold, iron ore, urea. Its URL changes with each monthly release, so it is read from
  https://www.worldbank.org/en/research/commodity-markets unless --pinksheet is given.
- FRED: CPIAUCSL (US CPI, for real-terms history), T10Y2Y (US 10Y-2Y spread, daily).
- ECB: YC/B.U2.EUR.4F.G_N_A.SV_C_YM.SR_10Y (AAA euro area 10-year spot yield, daily).
- Statistics Norway table 03024: weekly salmon export price (NOK/kg).

Safety checks: every series must reach recent months, and no new value may differ from the
previous one by more than MAX_JUMP. If a check fails the script exits with an error and
writes nothing, so a broken source cannot put wrong numbers on the site; the old values stay
and are hidden automatically by the site once they are too old (see signals-meta.js).

The World Bank and the FRED inflation index are required. Statistics Norway, the ECB and FRED
T10Y2Y are optional: if one of them fails (download error, bad data or stale data), its
signals keep their previous values and ranges, a warning is shown on the run page, and every
other signal still updates.
"""
import argparse, calendar, csv, datetime, json, os, re, subprocess, sys, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RANGES = os.path.join(ROOT, 'signal-ranges.json')
DATA = os.path.join(ROOT, 'signals-data.json')
YEARS = 20
CM_PAGE = 'https://www.worldbank.org/en/research/commodity-markets'
PINK_RE = re.compile(r'https://thedocs\.worldbank\.org/en/doc/[0-9a-f]{32}-\d+/related/CMO-Historical-Data-Monthly\.xlsx')
# Largest accepted change from the previous stored value (as a fraction), per update.
MAX_JUMP = 0.5
UA = 'Mozilla/5.0 (compatible; signycle-data-update)'


class SourceError(Exception):
    pass


def get(url, path, post=None, ua=None):
    if os.path.exists(path) and os.path.getsize(path) > 1000:
        return path
    # Retry patiently: a source that is briefly down or slow should not fail the day's update.
    cmd = ['curl', '-sSfL', '--retry', '5', '--retry-delay', '20', '--retry-all-errors', '-m', '120', '-o', path, url]
    if ua:  # FRED refuses browser-like user agents, so this is only set where needed
        cmd[1:1] = ['-A', ua]
    if post:
        cmd[1:1] = ['-X', 'POST', '-H', 'Content-Type: application/json', '-d', post]
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0:
        raise SourceError('download failed (curl exit %d) for %s: %s' % (r.returncode, url.split('?')[0], r.stderr.strip()[-300:]))
    return path


def stale(ser, today):
    last = max(ser)
    return (today.year - int(last[:4])) * 12 + today.month - int(last[5:7]) > 4


def monthly_mean(pairs):
    acc = {}
    for d, v in pairs:
        acc.setdefault(d[:7], []).append(v)
    return {k: sum(v) / len(v) for k, v in acc.items()}


def fred_daily(data, sid):
    p = get('https://fred.stlouisfed.org/graph/fredgraph.csv?id=' + sid, os.path.join(data, sid + '.csv'))
    rows = list(csv.reader(open(p)))[1:]
    return [(r[0], float(r[1])) for r in rows if len(r) == 2 and r[1] not in ('', '.')]


def day_label(d):
    return '%d %s %d' % (d.day, calendar.month_abbr[d.month], d.year)


def month_end(ym):
    y, m = int(ym[:4]), int(ym[5:7])
    return datetime.date(y, m, calendar.monthrange(y, m)[1])


def fail(msg):
    # The '::error::' line shows the reason at the top of the GitHub Actions run page.
    print('::error title=Data update stopped::' + msg)
    print('ERROR:', msg, file=sys.stderr)
    sys.exit(1)


def main():
    try:
        run()
    except SourceError as e:  # a required source failed
        fail(str(e))


def run():
    ap = argparse.ArgumentParser()
    ap.add_argument('--data')
    ap.add_argument('--pinksheet')
    ap.add_argument('--dry-run', action='store_true')
    a = ap.parse_args()
    data = a.data or tempfile.mkdtemp(prefix='signycle-')
    os.makedirs(data, exist_ok=True)
    import openpyxl  # python3 -m pip install openpyxl

    today = datetime.date.today()
    pink_url = a.pinksheet
    if not pink_url:
        page = open(get(CM_PAGE, os.path.join(data, 'cm.html'), ua=UA), encoding='utf-8', errors='replace').read()
        found = sorted(set(PINK_RE.findall(page)))
        if len(found) != 1:
            fail('expected one Pink Sheet link on %s, found %r' % (CM_PAGE, found))
        pink_url = found[0]
    print('Pink Sheet:', pink_url)

    wb = openpyxl.load_workbook(get(pink_url, os.path.join(data, 'cmo.xlsx')), read_only=True, data_only=True)
    rows = list(wb['Monthly Prices'].iter_rows(values_only=True))
    hdr = rows[4]
    updated = str(rows[3][0]).replace('Updated on ', '')

    def pink(name):
        col = [i for i, h in enumerate(hdr) if h and str(h).strip().startswith(name)]
        if len(col) != 1:
            fail('Pink Sheet column %r: %r' % (name, col))
        out = {}
        for r in rows[6:]:
            if r[0] and isinstance(r[col[0]], (int, float)):
                out[r[0][:4] + '-' + r[0][5:7]] = float(r[col[0]])
        return out

    cpi = monthly_mean(fred_daily(data, 'CPIAUCSL'))
    cpi_last = max(cpi)

    def real(series):
        base = cpi[cpi_last]
        return {m: v * base / cpi.get(m, base) for m, v in series.items()}

    skipped = {}  # signal id -> reason, for optional sources that failed today

    def optional(ids, name, fn):
        try:
            out = fn()
        except (SourceError, OSError, ValueError, KeyError, IndexError, TypeError) as e:
            out, why = None, '%s: %s' % (type(e).__name__, e)
        else:
            why = None
            for ser in (out if isinstance(out, tuple) else (out,)):
                if isinstance(ser, dict) and (not ser or stale(ser, today)):
                    why = 'no data from the last 4 months'
        if why:
            print('::warning title=Source skipped::%s (%s) kept its previous values. %s' % (name, ', '.join(ids), why[:400]))
            for k in ids:
                skipped[k] = why
            return None
        return out

    # Statistics Norway weekly salmon
    def load_ssb():
        ssb = get('https://data.ssb.no/api/v0/en/table/03024', os.path.join(data, 'ssb.json'),
              post=json.dumps({"query": [{"code": "VareGrupper2", "selection": {"filter": "item", "values": ["01"]}},
                                         {"code": "ContentsCode", "selection": {"filter": "item", "values": ["Kilopris"]}}],
                                   "response": {"format": "json-stat2"}}))
        d = json.load(open(ssb))
        weeks = sorted(d['dimension']['Tid']['category']['index'].items(), key=lambda kv: kv[1])
        pairs, wks = [], []
        for wk, i in weeks:
            v = d['value'][i]
            if v is None:
                continue
            try:
                y, w = int(wk[:4]), int(wk[5:])
                thu = datetime.date.fromisocalendar(y, w, 4)
            except ValueError:
                continue
            pairs.append((thu.isoformat(), float(v)))
            wks.append((y, w, float(v)))
        return monthly_mean(pairs), wks

    def load_ecb():
        ecb = get('https://data-api.ecb.europa.eu/service/data/YC/B.U2.EUR.4F.G_N_A.SV_C_YM.SR_10Y?startPeriod=2004-09-01&format=csvdata',
                  os.path.join(data, 'ecb.csv'))
        daily = [(r['TIME_PERIOD'], float(r['OBS_VALUE'])) for r in csv.DictReader(open(ecb)) if r['OBS_VALUE']]
        return monthly_mean(daily), daily

    def load_yc():
        daily = fred_daily(data, 'T10Y2Y')
        return monthly_mean(daily), daily

    salmon, salmon_weeks = optional(['salmon'], 'Statistics Norway (salmon)', load_ssb) or (None, None)
    eur_m, eur_daily = optional(['eur10y'], 'European Central Bank (euro 10-year yield)', load_ecb) or (None, None)
    yc_m, yc_daily = optional(['yieldCurve'], 'FRED T10Y2Y (US yield curve)', load_yc) or (None, None)

    brent, wti = pink('Crude oil, Brent'), pink('Crude oil, WTI')
    spread = {m: brent[m] - wti[m] for m in brent if m in wti}
    nominal = {'brent': brent, 'wti': wti, 'spread': spread, 'copper': pink('Copper'), 'alum': pink('Aluminum'),
               'gold': pink('Gold'), 'ironore': pink('Iron ore'), 'urea': pink('Urea')}
    ORDER = ['brent', 'wti', 'spread', 'copper', 'alum', 'gold', 'ironore', 'urea', 'salmon', 'eur10y', 'yieldCurve']
    WB = 'World Bank Commodity Price Data (Pink Sheet), ' + updated
    FUT = 'History is the monthly average spot price; the live price is the front-month futures contract'
    SIG = {
        'brent': (real(brent), True, WB, FUT + ', which can differ by several dollars, most when supply is tight.'),
        'wti': (real(wti), True, WB, FUT + '.'),
        'spread': (real(spread), True, WB, 'History uses monthly average spot prices; the live spread uses front-month futures.'),
        'copper': (real(nominal['copper']), True, WB, 'History is the LME price; the live price is COMEX futures, which can differ by several percent.'),
        'alum': (real(nominal['alum']), True, WB, 'History is the LME price; the live price is COMEX futures, which can differ by several percent.'),
        'gold': (real(nominal['gold']), True, WB, ''),
        'ironore': (real(nominal['ironore']), True, WB, 'The World Bank series is 62% Fe from December 2008 and 63.5% Fe before that.'),
        'urea': (real(nominal['urea']), True, WB, ''),
        'salmon': (salmon, False, 'Statistics Norway (SSB), table 03024, weekly export price', 'Not adjusted for inflation or season.'),
        'eur10y': (eur_m, False, 'European Central Bank, AAA euro area 10-year spot yield', ''),
        'yieldCurve': (yc_m, False, 'Federal Reserve Bank of St. Louis (FRED), T10Y2Y', ''),
    }
    SIG = {k: v for k, v in SIG.items() if k not in skipped}

    # Every series must reach recent months; a stale source is an error, not a silent gap.
    for k, (ser, *_rest) in SIG.items():
        if stale(ser, today):
            fail('%s: latest month is %s' % (k, max(ser)))

    def r4(x):
        return float('%.4g' % x)

    old_ranges = json.load(open(RANGES)) if os.path.exists(RANGES) else {}
    ranges = {'built': today.isoformat(), 'cpiMonth': cpi_last, 'years': YEARS, 'signals': {}}
    for k in ORDER:
        if k in skipped and k in old_ranges.get('signals', {}):
            ranges['signals'][k] = old_ranges['signals'][k]  # source failed today: keep yesterday's
        if k not in SIG:
            continue
        ser, adj, src, note = SIG[k]
        ms = sorted(ser)
        last = ms[-1]
        start = '%d-%s' % (int(last[:4]) - YEARS, last[5:])
        months = [m for m in ms if m > start]
        win = [ser[m] for m in months]
        if len(win) < 200:
            fail('%s: only %d months of history' % (k, len(win)))
        ranges['signals'][k] = {
            'from': months[0], 'to': last, 'n': len(win), 'adj': adj, 'src': src, 'note': note,
            'sorted': sorted(r4(x) for x in win),
            'series': [r4(x) for x in win],  # same months in order, for the 20-year chart (real terms if adj)
            # recent monthly averages in plain (nominal) units: the 3-month change on the site,
            # and the month-on-month and year-on-year changes in the monthly cycle report
            'recent': {m: r4(ser[m] * cpi.get(m, cpi[cpi_last]) / cpi[cpi_last] if adj else ser[m]) for m in ms[-25:]},
        }

    # Latest official values for signals-data.json
    latest = {}
    for k, ser in nominal.items():
        m = max(ser)
        latest[k] = (ser[m], day_label(month_end(m)),
                     'World Bank Pink Sheet, %s %s average' % (calendar.month_name[int(m[5:])], m[:4]))
    if eur_daily:
        dd, v = eur_daily[-1]
        latest['eur10y'] = (v, day_label(datetime.date.fromisoformat(dd)), 'European Central Bank, AAA euro area 10-year yield')
    if yc_daily:
        dd, v = yc_daily[-1]
        latest['yieldCurve'] = (v, day_label(datetime.date.fromisoformat(dd)), 'FRED T10Y2Y (US 10-year minus 2-year yield)')
    if salmon_weeks:
        y, w, v = salmon_weeks[-1]
        latest['salmon'] = (v, day_label(datetime.date.fromisocalendar(y, w, 7)), 'Statistics Norway (SSB) export price, week %d' % w)

    sd = json.load(open(DATA))
    changed = []
    for k, (v, date, src) in latest.items():
        old = sd['signals'].get(k, {})
        v = round(v, 2)
        try:
            ov = float(old.get('value'))
        except (TypeError, ValueError):
            ov = None
        # Only compare against a value this job wrote before (hand-entered ones may be months old).
        if old.get('auto') and ov and k not in ('spread', 'yieldCurve') and abs(v / ov - 1) > MAX_JUMP:
            fail('%s jumped from %s to %s' % (k, ov, v))
        new = {'value': v, 'unit': old.get('unit', ''), 'date': date, 'src': src, 'auto': True}
        if old != new:
            sd['signals'][k] = new
            changed.append(k)

    ranges_changed = {k: v for k, v in old_ranges.items() if k != 'built'} != {k: v for k, v in ranges.items() if k != 'built'}

    print('values changed:', changed or 'none', '| ranges changed:', ranges_changed, '| skipped:', sorted(skipped) or 'none')
    if a.dry_run:
        for k in changed:
            print(' ', k, sd['signals'][k])
        return
    if changed:
        sd['updated'] = today.isoformat()
        with open(DATA, 'w') as f:
            json.dump(sd, f, indent=2, ensure_ascii=False)
            f.write('\n')
    if ranges_changed:
        json.dump(ranges, open(RANGES, 'w'), separators=(',', ':'))

    if not salmon_weeks:
        return  # Statistics Norway failed today: keep the existing CSV
    # Weekly salmon export prices from Statistics Norway, republished unchanged under its
    # CC BY 4.0 licence (https://www.ssb.no/en/diverse/lisens) for the data page.
    lines = ['week,week_ending,nok_per_kg,source']
    for y, w, v in salmon_weeks:
        lines.append('%d-W%02d,%s,%s,Statistics Norway (SSB) table 03024 (CC BY 4.0)' % (y, w, datetime.date.fromisocalendar(y, w, 7).isoformat(), ('%.2f' % v)))
    os.makedirs(os.path.join(ROOT, 'data'), exist_ok=True)
    out = os.path.join(ROOT, 'data', 'salmon-weekly.csv')
    text = '\n'.join(lines) + '\n'
    if not os.path.exists(out) or open(out).read() != text:
        open(out, 'w').write(text)


if __name__ == '__main__':
    main()
