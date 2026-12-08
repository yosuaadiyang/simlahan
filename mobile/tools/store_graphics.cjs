// Gambar store dan ikon iOS dari aset desain web (logo-mark.svg, tokens.css, Plus Jakarta Sans):
//   mobile/store/play-icon-512.png, mobile/store/play-feature-graphic-1024x500.png,
//   mobile/ios/SimLahan/Assets.xcassets/AppIcon.appiconset/AppIcon.png (1024, tanpa alfa).
// Pakai: NODE_PATH=$(npm root -g) node mobile/tools/store_graphics.cjs  (butuh Playwright + Chromium).
const fs = require('fs');
const path = require('path');
const { chromium } = require('playwright');

const ROOT = path.resolve(__dirname, '../..');
const STATIC = path.join(ROOT, 'backend/utils/static/simlahan');
const TOKENS = 'file://' + path.join(STATIC, 'tokens.css');
// Ikon = logo web tanpa sudut membulat: iOS dan Google Play memberi masker sudut sendiri.
const mark = fs.readFileSync(path.join(STATIC, 'logo-mark.svg'), 'utf8').replace(' rx="8"', '');
const markRounded = fs.readFileSync(path.join(STATIC, 'logo-mark.svg'), 'utf8');

const page = (body, css) => `<!doctype html><html><head><meta charset="utf-8"><link rel="stylesheet" href="${TOKENS}">
<style>html,body{margin:0;padding:0;background:transparent}*{box-sizing:border-box}${css}</style></head><body>${body}</body></html>`;

const icon = (size) => page(`<div class="i">${mark}</div>`, `.i{width:${size}px;height:${size}px}.i svg{width:100%;height:100%;display:block}`);

const feature = page(`
<div class="fg">
  <div class="mark">${markRounded}</div>
  <div class="txt">
    <div class="name">SimLahan<span class="dot"></span></div>
    <div class="sub">Sistem informasi pengelolaan lahan</div>
    <div class="pill">Aplikasi swasta · Bukan aplikasi pemerintah</div>
  </div>
  <div class="neat"></div>
</div>`, `
.fg{position:relative;width:1024px;height:500px;overflow:hidden;font-family:var(--sl-font);color:#fff;
  background:var(--sl-parcels) right -40px center / auto 130% no-repeat, var(--sl-chrome);display:flex;align-items:center;gap:56px;padding:0 72px 8px}
.mark{flex:none;width:220px;height:220px;filter:drop-shadow(0 18px 40px rgba(0,0,0,.35))}
.mark svg{width:100%;height:100%;display:block}
.name{font-size:92px;font-weight:800;letter-spacing:-0.03em;line-height:1}
.dot{display:inline-block;width:18px;height:18px;border-radius:50%;background:var(--sl-accent-500);margin-left:8px}
.sub{font-size:30px;font-weight:500;color:rgba(255,255,255,.82);margin-top:16px;line-height:1.25;max-width:520px}
.pill{display:inline-block;margin-top:30px;padding:10px 20px;border-radius:999px;background:var(--sl-accent-500);color:var(--sl-chrome);font-size:22px;font-weight:700}
.neat{position:absolute;left:0;right:0;bottom:0;height:10px;background:var(--sl-neatline)}
`);

(async () => {
  const browser = await chromium.launch();
  const shots = [
    [icon(512), 512, 512, 'mobile/store/play-icon-512.png'],
    [icon(1024), 1024, 1024, 'mobile/ios/SimLahan/Assets.xcassets/AppIcon.appiconset/AppIcon.png'],
    [feature, 1024, 500, 'mobile/store/play-feature-graphic-1024x500.png'],
  ];
  for (const [html, width, height, out] of shots) {
    const p = await browser.newPage({ viewport: { width, height }, deviceScaleFactor: 1 });
    const tmp = path.join(__dirname, '.store-graphic.html');
    fs.writeFileSync(tmp, html);
    await p.goto('file://' + tmp);
    await p.evaluate(() => document.fonts.ready);
    // Latar buram (tanpa alfa): App Store menolak ikon transparan.
    await p.screenshot({ path: path.join(ROOT, out), omitBackground: false });
    fs.unlinkSync(tmp);
    await p.close();
    console.log('ok', out);
  }
  await browser.close();
})();
