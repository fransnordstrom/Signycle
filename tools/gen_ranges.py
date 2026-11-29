"""Build /signal-ranges.json: 20 years of monthly history for each signal with free
long-run data, used for the percentile, the 3-month change and the 20-year charts.

Run monthly, after the World Bank publishes its Pink Sheet (first week of the month):
    python3 -I tools/gen_ranges.py --data /some/empty/dir [--pinksheet URL]
Downloads go into --data (treat them as untrusted input). Dollar prices are adjusted
to the latest US CPI month (FRED CPIAUCSL). Output: signal-ranges.json in the repo root.

Sources
- World Bank Commodity Price Data (Pink Sheet), monthly xlsx: Brent, WTI, copper,
  aluminium, gold, iron ore, urea. The URL changes each month; pass the current one
  with --pinksheet (find it on https://www.worldbank.org/en/research/commodity-markets).
- FRED: CPIAUCSL (US CPI), T10Y2Y (US 10Y-2Y spread, daily -> monthly mean).
- ECB: YC/B.U2.EUR.4F.G_N_A.SV_C_YM.SR_10Y (AAA euro area 10Y spot, daily -> monthly mean).
- Statistics Norway table 03024: weekly salmon export price (NOK/kg) -> monthly mean.
"""
import argparse, csv, datetime, json, os, subprocess, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, 'signal-ranges.json')
YEARS = 20
PINK_DEFAULT = 'https://thedocs.worldbank.org/en/doc/74e8be41ceb20fa0da750cda2f6b9e4e-0050012026/related/CMO-Historical-Data-Monthly.xlsx'


def get(url, path, post=None):
    if os.path.exists(path) and os.path.getsize(path) > 1000:
        return path
    cmd = ['curl', '-sfL', '-m', '90', '-o', path, url]
    if post:
        cmd[1:1] = ['-X', 'POST', '-H', 'Content-Type: application/json', '-d', post]
    subprocess.run(cmd, check=True)
    return path


def monthly_mean(pairs):
    acc = {}
    for d, v in pairs:
        acc.setdefault(d[:7], []).append(v)
    return {k: sum(v) / len(v) for k, v in acc.items()}


def fred(data, sid):
    p = get('https://fred.stlouisfed.org/graph/fredgraph.csv?id=' + sid, os.path.join(data, sid + '.csv'))
    rows = list(csv.reader(open(p)))[1:]
    return monthly_mean([(r[0], float(r[1])) for r in rows if len(r) == 2 and r[1] not in ('', '.')])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--data', required=True)
    ap.add_argument('--pinksheet', default=PINK_DEFAULT)
    a = ap.parse_args()
    os.makedirs(a.data, exist_ok=True)
    import openpyxl  # python3 -m pip install openpyxl

    wb = openpyxl.load_workbook(get(a.pinksheet, os.path.join(a.data, 'cmo.xlsx')), read_only=True, data_only=True)
    rows = list(wb['Monthly Prices'].iter_rows(values_only=True))
    hdr = rows[4]
    updated = str(rows[3][0]).replace('Updated on ', '')

    def pink(name):
        col = [i for i, h in enumerate(hdr) if h and str(h).strip().startswith(name)]
        assert len(col) == 1, (name, col)
        out = {}
        for r in rows[6:]:
            if r[0] and isinstance(r[col[0]], (int, float)):
                out[r[0][:4] + '-' + r[0][5:7]] = float(r[col[0]])
        return out

    cpi = fred(a.data, 'CPIAUCSL')
    cpi_last = max(cpi)

    def real(series):
        base = cpi[cpi_last]
        return {m: v * base / cpi.get(m, base) for m, v in series.items()}

    # Statistics Norway weekly salmon -> monthly (week assigned by its Thursday)
    ssb = get('https://data.ssb.no/api/v0/en/table/03024', os.path.join(a.data, 'ssb.json'),
              post=json.dumps({"query": [{"code": "VareGrupper2", "selection": {"filter": "item", "values": ["01"]}},
                                         {"code": "ContentsCode", "selection": {"filter": "item", "values": ["Kilopris"]}}],
                               "response": {"format": "json-stat2"}}))
    d = json.load(open(ssb))
    weeks = sorted(d['dimension']['Tid']['category']['index'].items(), key=lambda kv: kv[1])
    pairs = []
    for wk, i in weeks:
        v = d['value'][i]
        if v is None:
            continue
        try:
            day = datetime.date.fromisocalendar(int(wk[:4]), int(wk[5:]), 4)
        except ValueError:
            continue
        pairs.append((day.isoformat(), float(v)))
    salmon = monthly_mean(pairs)

    ecb = get('https://data-api.ecb.europa.eu/service/data/YC/B.U2.EUR.4F.G_N_A.SV_C_YM.SR_10Y?startPeriod=2004-09-01&format=csvdata',
              os.path.join(a.data, 'ecb.csv'))
    eur10y = monthly_mean([(r['TIME_PERIOD'], float(r['OBS_VALUE'])) for r in csv.DictReader(open(ecb)) if r['OBS_VALUE']])

    brent, wti = pink('Crude oil, Brent'), pink('Crude oil, WTI')
    spread = {m: brent[m] - wti[m] for m in brent if m in wti}
    WB = 'World Bank Commodity Price Data (Pink Sheet), ' + updated
    FUT = 'History is the monthly average spot price; the live price is the front-month futures contract'
    SIG = {
        'brent': (real(brent), True, WB, FUT + ', which can differ by several dollars, most when supply is tight.'),
        'wti': (real(wti), True, WB, FUT + '.'),
        'spread': (real(spread), True, WB, 'History uses monthly average spot prices; the live spread uses front-month futures.'),
        'copper': (real(pink('Copper')), True, WB, 'History is the LME price; the live price is COMEX futures, which can differ by several percent.'),
        'alum': (real(pink('Aluminum')), True, WB, 'History is the LME price; the live price is COMEX futures, which can differ by several percent.'),
        'gold': (real(pink('Gold')), True, WB, ''),
        'ironore': (real(pink('Iron ore')), True, WB, 'The World Bank series is 62% Fe from December 2008 and 63.5% Fe before that.'),
        'urea': (real(pink('Urea')), True, WB, ''),
        'salmon': (salmon, False, 'Statistics Norway (SSB), table 03024, weekly export price', 'Not adjusted for inflation or season.'),
        'eur10y': (eur10y, False, 'European Central Bank, AAA euro area 10-year spot yield', ''),
        'yieldCurve': (fred(a.data, 'T10Y2Y'), False, 'Federal Reserve Bank of St. Louis (FRED), T10Y2Y', ''),
    }

    def r4(x):
        return float('%.4g' % x)

    out = {'built': datetime.date.today().isoformat(), 'cpiMonth': cpi_last, 'years': YEARS, 'signals': {}}
    for k, (ser, adj, src, note) in SIG.items():
        ms = sorted(ser)
        last = ms[-1]
        start = '%d-%s' % (int(last[:4]) - YEARS, last[5:])
        months = [m for m in ms if m > start]
        win = [ser[m] for m in months]
        out['signals'][k] = {
            'from': months[0], 'to': last, 'n': len(win), 'adj': adj, 'src': src, 'note': note,
            'sorted': sorted(r4(x) for x in win),
            # the same months in order, for the 20-year chart (real terms if adj)
            'series': [r4(x) for x in win],
            # recent monthly averages in plain (nominal) units, for the 3-month change
            'recent': {m: r4(ser[m] * cpi.get(m, cpi[cpi_last]) / cpi[cpi_last] if adj else ser[m]) for m in ms[-8:]},
        }
    json.dump(out, open(OUT, 'w'), separators=(',', ':'))
    print('wrote', OUT, {k: (v['from'], v['to'], v['n']) for k, v in out['signals'].items()})


if __name__ == '__main__':
    main()
