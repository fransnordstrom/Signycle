/* Signycle signal definitions and the shared signal card, used on every page
   that shows a signal. Exposes window.SignycleMeta.

   Signycle does not publish BUY/SELL levels. Each signal is shown as:
   - where today's value sits in its own 20-year monthly history (percentile;
     dollar prices adjusted for US inflation), from /signal-ranges.json, and
   - its change against the monthly average three months earlier.
   Signals without free long-run history show only the latest value.
   signals-loader.js attaches that information to each signal as `pos`, sets
   `zone` to one of the band keys below, and leaves out values that are stale
   or implausible. See what-the-research-says.html for why. */
(function() {
  // Plausible range for each signal. A value outside it is treated as a data
  // error and not shown (e.g. a typo in a hand-entered value).
  var PLAUSIBLE = {
    brent: [5, 250], wti: [-40, 250], spread: [-30, 60], copper: [1000, 30000], alum: [500, 8000],
    gold: [200, 10000], steel: [200, 3000], ironore: [10, 300], lithium: [2000, 100000],
    bdi: [200, 15000], vlcc: [3000, 400000], lng: [3000, 500000], scfi: [300, 8000], pctc: [2000, 150000],
    salmon: [15, 200], urea: [80, 1500], nbsk: [300, 2500], eur10y: [-2, 12], pmi: [25, 75],
    defense: [0.5, 8], rig: [20, 100], flying: [20, 200], wfe: [20, 250], yieldCurve: [-5, 5]
  };
  var SECTORS = ['Energy', 'Metals', 'Shipping', 'Agri & materials', 'Macro & industry'];
  // s: affected stocks [ticker, analysis page]
  var META = {
    brent:   { name: 'Brent crude', sector: 'Energy', page: 'signal-brent-crude',
               s: [['EQNR','blog-equinor-brent-cycle'],['SUBC','blog-subsea7-brent-cycle'],['OMV','blog-omv-oil-cycle'],['GALP','blog-galp-oil-cycle'],['ENI','blog-eni-oil-cycle'],['SHEL','blog-shell-oil-cycle'],['TTE','blog-totalenergies-oil-cycle']] },
    wti:     { name: 'WTI crude', sector: 'Energy', page: 'compare-wti-brent', s: [] },
    spread:  { name: 'Brent–WTI spread', sector: 'Energy', page: 'compare-wti-brent', s: [] },
    rig:     { name: 'Offshore rig utilisation', sector: 'Energy', page: 'signal-rig-utilization',
               s: [['AKA','blog-akastor-rig-cycle'],['SUBC','blog-subsea7-brent-cycle']] },
    copper:  { name: 'Copper', sector: 'Metals', page: 'signal-lme-copper',
               s: [['KGHM','blog-kghm-copper-cycle'],['GLEN','blog-glencore-commodities-cycle'],['ANTO','blog-antofagasta-copper-cycle'],['AAL','blog-angloamerican-copper-cycle'],['UMI','blog-umicore-copper-cycle']] },
    alum:    { name: 'Aluminium', sector: 'Metals', page: 'signal-aluminium-price',
               s: [['NHY','blog-norsk-hydro-alum-cycle'],['ELK','blog-elkem-silicon-cycle'],['MYTIL','blog-mytilineos-alum-cycle']] },
    gold:    { name: 'Gold', sector: 'Metals', page: 'signal-gold-price',
               s: [['NEM','blog-newmont-gold-cycle'],['AU','blog-anglogold-gold-cycle']] },
    steel:   { name: 'Steel HRC', sector: 'Metals', page: 'signal-us-hrc-steel',
               s: [['MT','blog-arcelormittal-steel-cycle'],['SSAB','blog-ssab-steel-analysis'],['TKA','blog-thyssenkrupp-steel-cycle'],['VOE','blog-voestalpine-steel-cycle'],['BEKB','blog-bekaert-steel-cycle'],['JSW','blog-jsw-steel-cycle']] },
    ironore: { name: 'Iron ore (62% Fe)', sector: 'Metals', page: 'signal-iron-ore-price',
               s: [['RIO','blog-rio-tinto-analysis'],['GLEN','blog-glencore-commodities-cycle'],['AAL','blog-angloamerican-copper-cycle']] },
    lithium: { name: 'Lithium', sector: 'Metals', page: 'signal-lithium-carbonate',
               s: [['ALB','blog-albemarle-lithium-cycle'],['SQM','blog-sqm-lithium-cycle'],['PLS','blog-pilbara-lithium-cycle']] },
    bdi:     { name: 'Baltic Dry Index', sector: 'Shipping', page: 'signal-baltic-dry-index',
               s: [['SBLK','blog-star-bulk-bdi-cycle'],['2020','blog-2020-bulkers-bdi.html']] },
    vlcc:    { name: 'VLCC tanker rate', sector: 'Shipping', page: 'signal-vlcc-rate',
               s: [['FRO','blog-frontline-vlcc-cycle'],['HAFNI','blog-hafnia-vlcc-cycle']] },
    lng:     { name: 'LNG carrier rate', sector: 'Shipping', page: 'signal-lng-freight-rate',
               s: [['ALNG','blog-awilco-lng-cycle'],['GLNG','blog-golar-lng-cycle']] },
    scfi:    { name: 'SCFI container freight', sector: 'Shipping', page: 'signal-scfi-container',
               s: [['MAERSK','blog-maersk-container-shipping'],['DSV','blog-dsv-logistics-pmi-cycle']] },
    pctc:    { name: 'PCTC car carrier rate', sector: 'Shipping', page: 'signal-pctc-car-carrier',
               s: [['HAUTO','blog-hoegh-autoliners-pctc-cycle']] },
    salmon:  { name: 'Norwegian salmon', sector: 'Agri & materials', page: 'signal-salmon-price',
               s: [['MOWI','blog-mowi-salmon-cycle']] },
    urea:    { name: 'Urea', sector: 'Agri & materials', page: 'signal-urea-price',
               s: [['YAR','blog-fertilizer-cycle-yara']] },
    nbsk:    { name: 'NBSK pulp', sector: 'Agri & materials', page: 'signal-nbsk-pulp-price',
               s: [['STERV','blog-stora-enso-upm-cycle.html'],['UPM','blog-upm-pulp-cycle'],['NVG','blog-navigator-pulp-cycle']] },
    eur10y:  { name: 'EUR 10Y rate', sector: 'Macro & industry', page: 'signal-eur-10y-rate',
               s: [['VER','blog-verbund-rate-cycle'],['EDP','blog-edp-rate-cycle'],['ELI','blog-elia-rate-cycle'],['ENEL','blog-enel-rate-cycle'],['IBE','blog-iberdrola-wind-cycle']] },
    pmi:     { name: 'Global manufacturing PMI', sector: 'Macro & industry', page: 'signal-global-pmi',
               s: [['BMW','blog-bmw-volkswagen-cycle'],['STLA','blog-stellantis-auto-cycle'],['CRH','blog-crh-pmi-cycle'],['KGS','blog-kingspan-pmi-cycle'],['SGO','blog-saintgobain-pmi-cycle']] },
    defense: { name: 'NATO defence spending', sector: 'Macro & industry', page: 'signal-nato-defence',
               s: [['RHM','blog-rheinmetall-defense-cycle'],['BAES','blog-bae-systems-cycle'],['SAAB','blog-saab-defense-cycle'],['LDO','blog-leonardo-defense-cycle'],['HO','blog-thales-defense-cycle']] },
    flying:  { name: 'Wide-body flying hours', sector: 'Macro & industry', page: null,
               s: [['RR','blog-rolls-royce-aerospace-cycle'],['IAG','blog-iag-aviation-cycle'],['AIR','blog-airbus-aerospace-cycle']] },
    wfe:     { name: 'Semicon equipment (WFE)', sector: 'Macro & industry', page: null,
               s: [['ASML','blog-asml-semiconductor-cycle']] },
    yieldCurve: { name: 'US 10Y–2Y yield curve', sector: 'Macro & industry', page: 'recession-tracker', s: [] }
  };
  // Must match signals-loader.js LIVE_IDS — the only signals with recorded history.
  var LIVE_IDS = ['brent', 'wti', 'spread', 'copper', 'alum', 'gold', 'steel', 'ironore', 'lithium', 'eur10y', 'yieldCurve'];
  // Bands of the percentile in the signal's own history. Neutral colours on
  // purpose: a high or low reading is a description, not a recommendation.
  var BANDS = [[10, 'vlow', 'Very low'], [30, 'low', 'Low'], [70, 'mid', 'Normal range'], [90, 'high', 'High'], [101, 'vhigh', 'Very high']];
  var ZONE_LABEL = { vlow: 'Very low', low: 'Low', mid: 'Normal range', high: 'High', vhigh: 'Very high', none: 'Latest value' };
  var ZONE_HEX = { vlow: '#1e3a5f', low: '#4a6f96', mid: '#64748b', high: '#4a6f96', vhigh: '#1e3a5f', none: '#94a3b8' };
  // Signals whose change is shown in points/dollars rather than percent.
  var CHG_ABS = { eur10y: ' pp', yieldCurve: ' pp', spread: '' };
  var MONTHS = ['Jan','Feb','Mar','Apr','May','Jun','Jul','Aug','Sep','Oct','Nov','Dec'];
  var STALE_DAYS = 45;
  // Signals published less often get a longer limit before they are hidden:
  // monthly series (published a few weeks after the month) and an annual one.
  // Days before a stored (non-live) value is hidden. tools/update_data.py refreshes these
  // daily from official sources: monthly World Bank averages (published early in the next
  // month), weekly SSB salmon prices and daily ECB/FRED yields. If the job stops working,
  // the values hide themselves instead of going quietly stale.
  var MONTHLY = 75;
  var STALE_BY_ID = { brent: MONTHLY, wti: MONTHLY, spread: MONTHLY, copper: MONTHLY, alum: MONTHLY, gold: MONTHLY,
    ironore: MONTHLY, urea: MONTHLY, salmon: 28, eur10y: 14, yieldCurve: 14, defense: 450 };
  // Signals for which Signycle has no free, reliable data source. They are not
  // shown anywhere rather than shown with old or unverifiable numbers.
  var NO_SOURCE = { bdi: 1, vlcc: 1, lng: 1, scfi: 1, pctc: 1, nbsk: 1, rig: 1, flying: 1, wfe: 1, lithium: 1, pmi: 1 };

  function esc(s) { return String(s).replace(/[&<>"]/g, function(c) { return {'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]; }); }

  function fmt(v, unit) {
    v = parseFloat(v);
    if (isNaN(v)) return '–';
    if (unit === '%') return (Math.abs(v) < 10 ? v.toFixed(2) : String(Math.round(v * 10) / 10)) + '%';
    if (unit === '% GDP') return v.toFixed(1) + '%';
    var a = Math.abs(v), s;
    if (a >= 1000000) s = (Math.round(v / 10000) / 100) + 'M';
    else if (a >= 100000) s = Math.round(v / 1000) + 'k';
    else if (a >= 1000) s = Math.round(v).toLocaleString('en-US');
    else if (a >= 100 || Number.isInteger(v)) s = String(Math.round(v * 10) / 10);
    else s = v.toFixed(1);
    if (unit && unit.charAt(0) === '$') return '$' + s;
    if (unit === 'NOK/kg') return 'NOK ' + s;
    return s;
  }
  function unitLabel(unit) {
    if (unit === '% GDP') return 'of GDP';
    if (unit === '%') return '';
    if (unit === 'pts' || unit === 'index') return 'index';
    return unit || '';
  }
  function ordinal(n) {
    var s = ['th', 'st', 'nd', 'rd'], v = n % 100;
    return n + (s[(v - 20) % 10] || s[v] || s[0]);
  }
  function monthName(ym) { return MONTHS[+ym.slice(5, 7) - 1] + ' ' + ym.slice(0, 4); }

  // Manual dates look like "22 Apr 2026", "Feb 2026" or "2025 est." —
  // parsed by hand because Safari's Date() rejects the first two.
  function parseManualDate(s) {
    var m = String(s || '').match(/(?:(\d{1,2})\s+)?([A-Za-z]{3})[a-z]*\s+(\d{4})/);
    if (!m) return null;
    var mi = MONTHS.indexOf(m[2].charAt(0).toUpperCase() + m[2].slice(1, 3).toLowerCase());
    if (mi < 0) return null;
    return new Date(Date.UTC(+m[3], mi, m[1] ? +m[1] : 1));
  }
  function freshness(sig) {
    if (sig.live) return { live: true, text: 'Live', stale: false };
    var d = parseManualDate(sig.date);
    if (!d) return { live: false, text: 'Updated by hand · ' + (sig.date || 'date unknown'), stale: true, days: null };
    var days = Math.floor((Date.now() - d.getTime()) / 86400000);
    return { live: false, text: (sig.auto ? 'Updated automatically · ' : 'Updated by hand · ') + sig.date, stale: days > (STALE_BY_ID[sig.id] || STALE_DAYS), days: days };
  }

  // Why a value is not shown, or null if it can be shown.
  function rejectReason(id, sig) {
    if (NO_SOURCE[id]) return 'no free, reliable data source';
    if (sig) sig.id = id;
    var v = parseFloat(sig && sig.value);
    if (!sig || isNaN(v) || (v === 0 && id !== 'spread' && id !== 'yieldCurve')) return 'no current value';
    var p = PLAUSIBLE[id];
    if (p && (v < p[0] || v > p[1])) return 'value failed a plausibility check';
    var f = freshness(sig);
    if (!f.live && f.stale) return f.days == null ? 'no date on the latest value' : 'latest value is ' + f.days + ' days old';
    return null;
  }

  // Percentile + 3-month change for one signal, from /signal-ranges.json.
  function position(id, sig, ranges) {
    var r = ranges && ranges.signals && ranges.signals[id];
    var v = parseFloat(sig.value);
    if (!r || isNaN(v)) return null;
    var xs = r.sorted, below = 0;
    while (below < xs.length && xs[below] < v) below++;
    var pct = Math.round(100 * below / xs.length);
    var band = BANDS.filter(function(b) { return pct < b[0]; })[0];
    var q = function(f) { return xs[Math.min(xs.length - 1, Math.floor(f * xs.length))]; };
    // Change against the monthly average three months before the value's own month.
    var d = sig.live ? new Date() : (parseManualDate(sig.date) || new Date());
    var y = d.getUTCFullYear(), m = d.getUTCMonth() - 3;
    if (m < 0) { m += 12; y -= 1; }
    var ref = y + '-' + (m < 9 ? '0' : '') + (m + 1), rv = r.recent && r.recent[ref], chg = null;
    if (rv != null) chg = CHG_ABS.hasOwnProperty(id) ? v - rv : 100 * (v / rv - 1);
    return { pct: pct, band: band[1], label: band[2], p10: q(0.1), p50: q(0.5), p90: q(0.9),
             from: r.from, to: r.to, adj: r.adj, src: r.src, note: r.note,
             chg: chg, chgRef: rv != null ? ref : null, chgUnit: CHG_ABS.hasOwnProperty(id) ? (CHG_ABS[id] || 'abs') : '%' };
  }

  function chgText(p, unit) {
    if (p.chg == null) return '';
    var c = p.chg, up = c > 0;
    var flat = p.chgUnit === '%' ? Math.abs(c) < 0.5 : Math.abs(c) < 0.05;
    var arrow = flat ? '▬' : (up ? '▲' : '▼');
    var amt = p.chgUnit === '%' ? Math.abs(c).toFixed(0) + '%'
            : p.chgUnit === ' pp' ? Math.abs(c).toFixed(2) + ' pp'
            : fmt(Math.abs(c), unit);
    return arrow + ' ' + amt;
  }

  // The shared signal card. opts.compact drops the explanation line.
  function card(id, sig, opts) {
    opts = opts || {};
    var m = META[id], unit = sig.unit, v = parseFloat(sig.value), p = sig.pos, f = freshness(sig);
    var name = m.page ? '<a class="lc-name" href="' + m.page + '">' + esc(m.name) + '</a>' : '<span class="lc-name">' + esc(m.name) + '</span>';
    var h = '<div class="lr-row">' +
      '<div class="lc-top">' + name + '<span class="lr-tag ' + (p ? p.band : 'none') + '">' + (p ? p.label : 'No long history') + '</span></div>' +
      '<div class="lc-val">' + fmt(v, unit) + '<small>' + esc(unitLabel(unit)) + '</small></div>';
    if (p) {
      var x = Math.max(1.5, Math.min(98.5, p.pct));
      h += '<div class="lr-scale" aria-hidden="true"><div class="lr-track"><span class="lr-band"></span><span class="lr-med"></span><span class="lr-dot" style="left:' + x + '%"></span></div>' +
        '<div class="lr-ticks"><span style="left:10%">' + fmt(p.p10, unit) + '</span><span style="left:50%">' + fmt(p.p50, unit) + '</span><span style="left:90%">' + fmt(p.p90, unit) + '</span></div></div>' +
        '<div class="lr-facts"><div><b>' + ordinal(p.pct) + '</b><span>percentile, 20 years</span></div>' +
        (p.chg != null ? '<div><b>' + chgText(p, unit) + '</b><span>vs ' + monthName(p.chgRef) + ' average</span></div>' : '<div><b>–</b><span>no 3-month comparison</span></div>') + '</div>';
      if (!opts.compact) {
        h += '<div class="sc-ctx">Higher than in ' + p.pct + '% of months since ' + monthName(p.from) + (p.adj ? ', in today’s dollars' : '') +
          '. The shaded band is the middle 80% of that history.' + (p.note ? ' ' + esc(p.note) : '') + '</div>';
      }
    } else if (!opts.compact) {
      h += '<div class="sc-ctx">Signycle has no free long-run history for this signal, so it doesn’t place today’s value in a range.</div>';
    }
    h += '<div class="pos-meta">' + (f.live ? '<span class="dot-live"></span>Live, checked about every 15 minutes' : esc(f.text) + (sig.src ? ' · ' + esc(sig.src) : '')) + '</div></div>';
    return h;
  }
  function cardMissing(id, reason) {
    var m = META[id];
    var name = m.page ? '<a class="lc-name" href="' + m.page + '">' + esc(m.name) + '</a>' : '<span class="lc-name">' + esc(m.name) + '</span>';
    var txt = NO_SOURCE[id] ? 'Signycle has no free, reliable source for this price, so no value is shown.'
      : 'No reliable current value' + (reason ? ' (' + esc(reason) + ')' : '') + ', so it is left out rather than shown out of date.';
    return '<div class="lr-row"><div class="lc-top">' + name + '<span class="lr-tag none">Not shown</span></div>' +
      '<div class="sc-ctx">' + txt + '</div></div>';
  }

  // 20-year chart: monthly history (real terms for dollar prices), the middle-80% band,
  // the median, and today's value. Renders into el; safe to call repeatedly.
  function chart(el, id, sig, ranges) {
    var r = ranges && ranges.signals && ranges.signals[id];
    if (!el || !r || !r.series) return;
    var unit = (sig && sig.unit) || el.getAttribute('data-unit') || '', ser = r.series, n = ser.length;
    var y0 = +r.from.slice(0, 4), m0 = +r.from.slice(5, 7) - 1;
    var monthLabel = function(i) { var t = m0 + i; return MONTHS[t % 12] + ' ' + (y0 + Math.floor(t / 12)); };
    var today = sig && !isNaN(parseFloat(sig.value)) ? parseFloat(sig.value) : null;
    var cs = window.getComputedStyle(el), avail = el.clientWidth - parseFloat(cs.paddingLeft) - parseFloat(cs.paddingRight);
    var W = Math.max(280, Math.round(avail || 720)), narrow = W < 520;
    var key = today + '|' + W;
    if (el._lrKey === key) return;
    el._lrKey = key; el._lrArgs = [id, sig, ranges];
    if (!chart._resize) {
      chart._resize = true;
      var tmr; window.addEventListener('resize', function() { clearTimeout(tmr); tmr = setTimeout(function() {
        document.querySelectorAll('[data-lr-chart]').forEach(function(x) { if (x._lrArgs) chart(x, x._lrArgs[0], x._lrArgs[1], x._lrArgs[2]); });
      }, 200); });
    }
    var xs = r.sorted, q = function(f) { return xs[Math.min(xs.length - 1, Math.floor(f * xs.length))]; };
    var p10 = q(0.1), p50 = q(0.5), p90 = q(0.9);
    var lo = Math.min.apply(null, ser.concat(today != null ? [today] : [])), hi = Math.max.apply(null, ser.concat(today != null ? [today] : []));
    var span = hi - lo || 1; lo -= span * 0.06; hi += span * 0.06;
    // nice ticks
    var step = Math.pow(10, Math.floor(Math.log10(span / 4))), k = span / 4 / step;
    step *= k <= 1 ? 1 : k <= 2 ? 2 : k <= 5 ? 5 : 10;
    var ticks = []; for (var t = Math.ceil(lo / step) * step; t <= hi; t += step) ticks.push(+t.toFixed(6));
    var H = narrow ? 220 : 280, pl = narrow ? 46 : 56, pr = narrow ? 70 : 92, pt = 14, pb = 28, cw = W - pl - pr, ch = H - pt - pb;
    var X = function(i) { return pl + i / (n) * cw; }, Y = function(v) { return pt + (hi - v) / (hi - lo) * ch; };
    var path = ser.map(function(v, i) { return (i ? 'L' : 'M') + X(i).toFixed(1) + ' ' + Y(v).toFixed(1); }).join('');
    var g = '<svg viewBox="0 0 ' + W + ' ' + H + '" width="' + W + '" height="' + H + '" class="lc-svg" role="img" aria-label="' + esc(META[id].name) + ', monthly, ' + monthLabel(0) + ' to ' + monthLabel(n - 1) +
      '. Middle 80% of months between ' + fmt(p10, unit) + ' and ' + fmt(p90, unit) + '; median ' + fmt(p50, unit) + (today != null ? '; today ' + fmt(today, unit) : '') + '.">';
    g += '<rect x="' + pl + '" y="' + Y(p90).toFixed(1) + '" width="' + cw + '" height="' + (Y(p10) - Y(p90)).toFixed(1) + '" fill="#c8d6e5" opacity="0.45"></rect>';
    ticks.forEach(function(t) {
      g += '<line x1="' + pl + '" x2="' + (pl + cw) + '" y1="' + Y(t).toFixed(1) + '" y2="' + Y(t).toFixed(1) + '" stroke="#e7ecef" stroke-width="1"></line>' +
        '<text x="' + (pl - 8) + '" y="' + (Y(t) + 4).toFixed(1) + '" text-anchor="end" class="lc-ax">' + esc(fmt(t, unit)) + '</text>';
    });
    g += '<line x1="' + pl + '" x2="' + (pl + cw) + '" y1="' + Y(p50).toFixed(1) + '" y2="' + Y(p50).toFixed(1) + '" stroke="#7b8ca3" stroke-width="1"></line>' +
      '<text x="' + (pl + 6) + '" y="' + (Y(p50) - 5).toFixed(1) + '" class="lc-ax lc-halo">median</text>';
    for (var yr = y0 + 1; yr <= y0 + Math.ceil(n / 12); yr++) {
      if ((yr % (narrow ? 6 : 4)) !== 0) continue;
      var xi = (yr - y0) * 12 - m0; if (xi < 0 || xi > n) continue;
      g += '<text x="' + X(xi).toFixed(1) + '" y="' + (H - 8) + '" text-anchor="middle" class="lc-ax">' + yr + '</text>';
    }
    g += '<path d="' + path + '" fill="none" stroke="#1e3a5f" stroke-width="2" stroke-linejoin="round" stroke-linecap="round"></path>';
    if (today != null) {
      g += '<circle cx="' + X(n).toFixed(1) + '" cy="' + Y(today).toFixed(1) + '" r="5" fill="#1e3a5f" stroke="#fff" stroke-width="2"></circle>' +
        '<text x="' + (X(n) + 9).toFixed(1) + '" y="' + (Y(today) - 9).toFixed(1) + '" class="lc-ax">Today</text>' +
        '<text x="' + (X(n) + 9).toFixed(1) + '" y="' + (Y(today) + 4).toFixed(1) + '" class="lc-lab">' + esc(fmt(today, unit)) + '</text>';
    }
    g += '<line class="lc-cross" x1="0" x2="0" y1="' + pt + '" y2="' + (pt + ch) + '" stroke="#0c1c2e" stroke-opacity="0.35" stroke-width="1" style="display:none"></line>' +
      '<circle class="lc-hdot" r="4" fill="#1e3a5f" stroke="#fff" stroke-width="2" style="display:none"></circle>' +
      '<rect class="lc-hit" x="' + pl + '" y="' + pt + '" width="' + cw + '" height="' + ch + '" fill="transparent" tabindex="0"></rect></svg>';
    // yearly averages as the table view
    var rows = '', yrs = {};
    ser.forEach(function(v, i) { var yy = y0 + Math.floor((m0 + i) / 12); (yrs[yy] = yrs[yy] || []).push(v); });
    Object.keys(yrs).forEach(function(yy) { var a = yrs[yy]; rows += '<tr><td>' + yy + (a.length < 12 ? ' (' + a.length + ' months)' : '') + '</td><td>' + esc(fmt(a.reduce(function(s, x) { return s + x; }, 0) / a.length, unit)) + '</td></tr>'; });
    el.innerHTML = '<div class="lc-head"><b>' + esc(META[id].name) + ' over 20 years</b><span>' + (r.adj ? 'Monthly averages in today&rsquo;s dollars (adjusted for US inflation)' : 'Monthly averages') +
      '. Shaded: the middle 80% of months. Line: the median.</span></div><div class="lc-wrap">' + g + '<div class="lc-tip" role="status"></div></div>' +
      '<div class="lc-src">Source: ' + esc(r.src) + '.' + (r.note ? ' ' + esc(r.note) : '') + ' <a href="/data-sources">Data and sources</a> &middot; <a href="/cycle-report">Monthly report</a></div>' +
      '<details class="lc-tbl"><summary>Show yearly averages</summary><table><thead><tr><th>Year</th><th>Average' + (r.adj ? ' (today&rsquo;s dollars)' : '') + '</th></tr></thead><tbody>' + rows + '</tbody></table></details>';
    var svg = el.querySelector('svg'), tip = el.querySelector('.lc-tip'), cross = el.querySelector('.lc-cross'), hd = el.querySelector('.lc-hdot'), hit = el.querySelector('.lc-hit');
    function show(i) {
      i = Math.max(0, Math.min(n - 1, i));
      var x = X(i), y = Y(ser[i]);
      cross.setAttribute('x1', x); cross.setAttribute('x2', x); cross.style.display = '';
      hd.setAttribute('cx', x); hd.setAttribute('cy', y); hd.style.display = '';
      tip.textContent = '';
      var b = document.createElement('b'); b.textContent = fmt(ser[i], unit); tip.appendChild(b);
      tip.appendChild(document.createTextNode(' ' + monthLabel(i) + (r.adj ? ' · today’s dollars' : '')));
      var rect = svg.getBoundingClientRect(), sc = rect.width / W;
      tip.style.left = Math.max(70, Math.min(rect.width - 70, x * sc)) + 'px'; tip.style.top = Math.max(0, y * sc - 44) + 'px';
      tip.style.display = 'block'; svg._i = i;
    }
    function hide() { cross.style.display = 'none'; hd.style.display = 'none'; tip.style.display = 'none'; }
    function at(clientX) { var rect = svg.getBoundingClientRect(); return Math.round(((clientX - rect.left) / (rect.width / W) - pl) / cw * n); }
    hit.addEventListener('pointermove', function(e) { show(at(e.clientX)); });
    hit.addEventListener('pointerleave', hide);
    hit.addEventListener('focus', function() { show(n - 1); });
    hit.addEventListener('blur', hide);
    hit.addEventListener('keydown', function(e) {
      if (e.key === 'ArrowLeft' || e.key === 'ArrowRight') { e.preventDefault(); show((svg._i == null ? n - 1 : svg._i) + (e.key === 'ArrowLeft' ? -1 : 1)); }
    });
  }
  var FOOT = 'Where the value sits in its own history, and which way it is moving. Not a buy or sell signal. <a href="how-it-works">How this is calculated</a> · <a href="what-the-research-says">What the research says</a>';

  // Card styles, shared by every page that shows a signal.
  var css = ''+
    '.lc-head b{display:block;font-size:1rem;color:var(--ink,#0c1c2e)}.lc-head span{display:block;font-size:0.78rem;color:var(--text,#475569);margin-top:0.15rem}' +
    '.lc-wrap{position:relative;margin-top:0.6rem}.lc-svg{width:100%;height:auto;display:block;touch-action:pan-y}.lc-ax{font:10px var(--mono,monospace);fill:#7b8794}.lc-lab{font:600 11px var(--sans,sans-serif);fill:var(--ink,#0c1c2e)}.lc-halo{paint-order:stroke;stroke:#fff;stroke-width:3px;stroke-linejoin:round}' +
    '.lc-hit{cursor:crosshair;outline:none}.lc-tip{display:none;position:absolute;transform:translateX(-50%);background:#fff;border:1px solid var(--border,#e5e9ec);border-radius:8px;padding:0.3rem 0.55rem;font-size:0.74rem;color:var(--text,#475569);white-space:nowrap;box-shadow:0 2px 8px rgba(12,28,46,.08);pointer-events:none}.lc-tip b{color:var(--ink,#0c1c2e);margin-right:0.3rem}' +
    '.lc-src{font-size:0.7rem;color:var(--muted,#94a3b8);margin-top:0.5rem}.lc-tbl{margin-top:0.5rem;font-size:0.8rem}.lc-tbl summary{cursor:pointer;color:var(--green,#00956e);font-weight:600}.lc-tbl table{border-collapse:collapse;margin-top:0.4rem}.lc-tbl td,.lc-tbl th{padding:0.2rem 1rem 0.2rem 0;text-align:left;font-variant-numeric:tabular-nums;border-bottom:1px solid var(--border,#e5e9ec)}' +
    '.lc-top{display:flex;justify-content:space-between;align-items:center;gap:0.6rem}.lc-name{font-size:0.92rem;font-weight:700;color:var(--ink,#0c1c2e);text-decoration:none}a.lc-name:hover{color:var(--green,#00956e)}' +
    '.lc-val{font-size:1.75rem;font-weight:700;letter-spacing:-0.02em;line-height:1.15;color:var(--ink,#0c1c2e);font-variant-numeric:tabular-nums;margin-top:0.3rem}.lc-val small{font-size:0.78rem;font-weight:500;color:var(--muted,#94a3b8);margin-left:0.35rem;letter-spacing:0}' +
    '.lr-row .sc-ctx{font-size:0.8rem;margin-top:0.15rem;color:var(--text,#475569)}.lr-row .pos-meta{margin-top:0.45rem;font-size:0.7rem;color:var(--muted,#94a3b8);display:flex;align-items:center;gap:0.3rem}.lr-row .dot-live{width:6px;height:6px;border-radius:50%;background:var(--green,#00956e);display:inline-block}' +
    '.lc-foot{margin-top:0.9rem;font-size:0.72rem;line-height:1.5;color:var(--muted,#94a3b8)}.lc-foot a{color:var(--green,#00956e);font-weight:600;text-decoration:none}' +
    '.lr-row{padding:0.9rem 0;border-top:1px solid var(--border,#e5e9ec)}.lr-row:first-child{border-top:0;padding-top:0.2rem}' +
    '.lr-tag{font-size:0.64rem;font-weight:700;letter-spacing:0.06em;text-transform:uppercase;padding:0.22rem 0.55rem;border-radius:20px;white-space:nowrap}' +
    '.lr-tag.vlow,.lr-tag.vhigh{background:#1e3a5f;color:#fff}.lr-tag.low,.lr-tag.high{background:#dbe7f3;color:#1e3a5f}.lr-tag.mid{background:#eef2f6;color:#475569}.lr-tag.none{background:#f1f5f9;color:#64748b}' +
    '.lr-scale{position:relative;margin:0.55rem 0 0.2rem}.lr-track{position:relative;height:8px;border-radius:4px;background:#eef2f6}' +
    '.lr-band{position:absolute;left:10%;right:10%;top:0;bottom:0;background:#c8d6e5;border-radius:2px}' +
    '.lr-med{position:absolute;left:50%;top:-3px;bottom:-3px;width:2px;margin-left:-1px;background:#7b8ca3}' +
    '.lr-dot{position:absolute;top:-4px;width:16px;height:16px;margin-left:-8px;border-radius:50%;background:var(--ink,#0c1c2e);border:2px solid #fff;box-shadow:0 0 0 1px rgba(12,28,46,.25)}' +
    '.lr-ticks{position:relative;height:16px;margin-top:4px}.lr-ticks span{position:absolute;transform:translateX(-50%);font-family:var(--mono,monospace);font-size:0.6rem;color:var(--muted,#94a3b8);white-space:nowrap}' +
    '.lr-facts{display:grid;grid-template-columns:1fr 1fr;gap:0.5rem;margin:0.5rem 0 0.4rem}.lr-facts div{background:var(--surface,#f8faf9);border-radius:8px;padding:0.45rem 0.6rem}' +
    '.lr-facts b{display:block;font-size:0.92rem;color:var(--ink,#0c1c2e);font-variant-numeric:tabular-nums}.lr-facts span{font-size:0.66rem;color:var(--muted,#94a3b8)}' +
    '.emb-box{margin:0.6rem 0 1rem;font-size:0.8rem;color:var(--text,#475569)}.emb-box summary{cursor:pointer;color:var(--green,#00956e);font-weight:600}' +
    '.emb-box p{margin:0.5rem 0 0.4rem;line-height:1.5}.emb-box textarea{width:100%;box-sizing:border-box;font:12px/1.45 var(--mono,monospace);padding:0.5rem;border:1px solid var(--border,#e5e9ec);border-radius:8px;resize:vertical;color:var(--ink,#0c1c2e);background:#fff}' +
    '.emb-copy{margin-top:0.4rem;font:600 0.78rem var(--sans,sans-serif);padding:0.4rem 0.8rem;border-radius:7px;border:1px solid var(--green,#00956e);background:#fff;color:var(--green,#00956e);cursor:pointer}';
  if (typeof document !== 'undefined' && !document.getElementById('lrCss')) {
    var st = document.createElement('style'); st.id = 'lrCss'; st.textContent = css; document.head.appendChild(st);
  }
  // "Embed this chart": copy the embed code from the box's text area.
  if (typeof document !== 'undefined' && !window.__sgEmbCopy) {
    window.__sgEmbCopy = true;
    document.addEventListener('click', function(e) {
      var b = e.target.closest && e.target.closest('.emb-copy');
      if (!b) return;
      var ta = b.parentNode.querySelector('textarea');
      var done = function() { b.textContent = 'Copied'; setTimeout(function() { b.textContent = 'Copy code'; }, 2000); };
      if (navigator.clipboard && navigator.clipboard.writeText) navigator.clipboard.writeText(ta.value).then(done, function() { ta.select(); });
      else { ta.select(); try { document.execCommand('copy'); done(); } catch (err) {} }
    });
  }

  window.SignycleMeta = { SECTORS: SECTORS, META: META, LIVE_IDS: LIVE_IDS, PLAUSIBLE: PLAUSIBLE, BANDS: BANDS,
    ZONE_HEX: ZONE_HEX, ZONE_LABEL: ZONE_LABEL, MONTHS: MONTHS, STALE_DAYS: STALE_DAYS, NO_SOURCE: NO_SOURCE, FOOT: FOOT,
    esc: esc, fmt: fmt, unitLabel: unitLabel, ordinal: ordinal, monthName: monthName, parseManualDate: parseManualDate,
    freshness: freshness, rejectReason: rejectReason, position: position, chgText: chgText, card: card, cardMissing: cardMissing, chart: chart };
})();
