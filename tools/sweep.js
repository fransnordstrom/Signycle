// Page check: script errors, horizontal overflow, header present, mobile menu opens.
// Serve the repo first (python3 -m http.server 9931), then:
//   node tools/sweep.js list.txt        (one page per line, e.g. blog-equinor-brent-cycle.html)
// Live data from the Worker and ad/analytics scripts are blocked, so pages are tested on
// their fallback data.
const { chromium, devices } = require('playwright');
const fs = require('fs');
(async () => {
  const files = fs.readFileSync(process.argv[2], 'utf8').trim().split('\n').filter(Boolean);
  const b = await chromium.launch();
  const ctxM = await b.newContext({ ...devices['iPhone 13'] });
  const ctxD = await b.newContext({ viewport: { width: 1280, height: 800 } });
  let bad = 0;
  for (const f of files) {
    for (const [ctx, kind] of [[ctxD, 'D'], [ctxM, 'M']]) {
      const p = await ctx.newPage(); const errs = [];
      p.on('pageerror', e => errs.push(e.message.slice(0, 100)));
      await p.route(/googlesyndication|googletagmanager|workers\.dev/, r => r.abort());
      try { await p.goto('http://localhost:9931/' + f, { waitUntil: 'load', timeout: 15000 }); } catch (e) { errs.push('load failed'); }
      await p.waitForTimeout(500);
      const r = await p.evaluate(() => ({ over: document.documentElement.scrollWidth - innerWidth, heads: document.querySelectorAll('.sn-head').length }));
      let menu = true;
      if (kind === 'M') { try { await p.tap('.sn-burger', { timeout: 2000 }); await p.waitForTimeout(150); menu = await p.isVisible('.sn-menu'); } catch (e) { menu = false; } }
      if (errs.length || r.over > 1 || r.heads !== 1 || !menu) { bad++; console.log(kind, f, JSON.stringify(r), 'menu', menu, errs); }
      await p.close();
    }
  }
  console.log('checked', files.length, 'pages x2, problems', bad);
  await b.close();
})();
