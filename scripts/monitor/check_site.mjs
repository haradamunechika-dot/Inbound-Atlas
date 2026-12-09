// インバウンドアトラスの監視：公開中のページを実際にブラウザで開いて、壊れていないか・古くなっていないかを確かめる。
// 使い方: node scripts/monitor/check_site.mjs <結果JSONの出力先>
// 環境変数: BASE_URL（既定 GitHub Pages）、AREA_PASS_<SLUG> または AREA_PASSWORDS（あれば地域版を解錠して中身まで確認）
import { chromium } from 'playwright';
import fs from 'node:fs';

const BASE = (process.env.BASE_URL || 'https://haradamunechika-dot.github.io/Inbound-Atlas/').replace(/\/?$/, '/');
const AREAS = JSON.parse(fs.readFileSync(new URL('../area/areas.json', import.meta.url), 'utf8'));
const SITES = [{ name: 'Googleサイト（全国版）', url: 'https://www.capitalist.jp/inbound-atlas' }]
  .concat(AREAS.filter((a) => a.site).map((a) => ({ name: `Googleサイト（${a.region}版）`, url: a.site })));
let PW = {};
try { PW = JSON.parse(process.env.AREA_PASSWORDS || '{}') || {}; } catch (e) { PW = {}; }
const out = process.argv[2] || 'monitor.json';
const results = [];
const add = (level, name, detail) => results.push({ level, name, detail });  // level: ok / warn / error
const bust = (u) => u + (u.includes('?') ? '&' : '?') + 'm=' + Date.now();
const now = new Date();
const monthsAgo = (ym) => (now.getUTCFullYear() - Number(ym.slice(0, 4))) * 12 + (now.getUTCMonth() + 1 - Number(ym.slice(5, 7)));

async function fetchText(url) {
  const r = await fetch(bust(url), { headers: { 'User-Agent': 'Mozilla/5.0 (inbound-atlas monitor)' }, redirect: 'follow' });
  return { status: r.status, text: await r.text() };
}

// ページの中身を確かめる（全国版・地域版で共通）
async function inspect(page, label, expectRegion) {
  const r = await page.evaluate((expectRegion) => {
    const q = (s) => document.querySelector(s);
    const vis = (el) => el && el.offsetParent !== null;
    const kpis = [...document.querySelectorAll(expectRegion ? '#kpi-pref .ib-kpi-val' : '#sec-latest .ib-kpi-val')].filter(vis).map((e) => e.textContent.trim());
    return {
      title: document.title,
      kpis,
      fails: [...document.querySelectorAll('.ib-fail')].filter(vis).length,
      ff: (q('#ff-summary') || {}).textContent || '',
      newsNat: document.querySelectorAll('#news-nat li').length,
      newsReg: document.querySelectorAll('#news-reg li').length,
      updated: (q('#hdr-updated') || q('[data-source="update_log"]') || {}).textContent || '',
      sw: document.documentElement.scrollWidth, cw: document.documentElement.clientWidth,
      rgName: (q('.rg-name') || {}).textContent || '',
    };
  }, expectRegion);
  const bad = [];
  if (!/インバウンド/.test(r.title)) bad.push(`タイトルが想定と違う（${r.title}）`);
  if (expectRegion && r.rgName.trim() !== expectRegion) bad.push(`地域名が「${r.rgName}」（${expectRegion}のはず）`);
  if (!r.kpis.length) bad.push('主要指標の数字が見つからない');
  else if (r.kpis.some((t) => !/\d/.test(t))) bad.push(`主要指標に数字のないカードがある（${r.kpis.join(' / ')}）`);
  if (r.fails) bad.push(`「読み込めませんでした」の表示が ${r.fails} か所`);
  if (r.ff.length < 20) bad.push('「県をまたぐ移動」の要約が出ていない');
  if (r.newsNat < 3) bad.push(`全国ニュースが ${r.newsNat} 件しかない`);
  if (r.sw > r.cw + 2) bad.push(`横にはみ出している（幅 ${r.cw}px に対して ${r.sw}px）`);
  if (bad.length) add('error', label, bad.join('。'));
  else add('ok', label, `主要指標 ${r.kpis.length} 件・全国ニュース ${r.newsNat} 件${expectRegion ? `・地域ニュース ${r.newsReg} 件` : ''}`);
  return r;
}

const browser = await chromium.launch();
try {
  // 1) 全国版：PCとスマホの幅で開く
  for (const [w, h, dev] of [[1280, 900, 'PC'], [390, 844, 'スマホ']]) {
    const page = await browser.newPage({ viewport: { width: w, height: h } });
    const errs = [];
    page.on('pageerror', (e) => errs.push(e.message));
    const resp = await page.goto(bust(BASE), { waitUntil: 'load', timeout: 60000 });
    if (!resp || resp.status() !== 200) { add('error', `全国版（${dev}）`, `ページが開けない（HTTP ${resp && resp.status()}）`); await page.close(); continue; }
    await page.waitForTimeout(5000);
    await inspect(page, `全国版（${dev}）`, null);
    if (errs.length) add('error', `全国版（${dev}）のスクリプト`, errs.slice(0, 3).join(' / '));
    if (w === 1280) {
      // データの鮮度（埋め込みデータ）
      const D = await page.evaluate(() => JSON.parse(document.getElementById('ib-data').textContent));
      const lastN = D.nights_monthly.filter((r) => r.pref === '全国').map((r) => r.ym).sort().pop();
      const lastA = D.arrivals_monthly.map((r) => r.ym).sort().pop();
      const gapN = monthsAgo(lastN), gapA = monthsAgo(lastA);
      add(gapN > 4 ? 'error' : 'ok', '宿泊旅行統計の新しさ', `最新は ${lastN}（${gapN}か月前）${gapN > 4 ? '。自動取り込みが止まっている可能性' : ''}`);
      add(gapA > 3 ? 'error' : 'ok', '訪日外客数の新しさ', `最新は ${lastA}（${gapA}か月前）${gapA > 3 ? '。自動取り込みが止まっている可能性' : ''}`);
      const rel = Object.fromEntries(D.stat_releases.filter((r) => r.key !== 'consumption').map((r) => [r.key, r.period_key]));
      if (rel.nights !== lastN || rel.arrivals !== lastA) add('warn', '公表情報の表示', `カードの公表情報（宿泊 ${rel.nights}・訪日 ${rel.arrivals}）とデータ（${lastN}・${lastA}）がずれている`);
      const today = new Date(now.getTime() + 9 * 3600e3).toISOString().slice(0, 10);
      const fut = D.release_calendar.filter((r) => r.date >= today);
      add(fut.length < 2 ? 'warn' : 'ok', '公表日カレンダー', fut.length < 2 ? `今後の予定が ${fut.length} 件。予定日の追加が必要（月曜のAI社員が追加します）` : `今後の予定 ${fut.length} 件`);
    }
    await page.close();
  }

  // 2) ニュース・為替（1日3回更新）の鮮度
  try {
    const n = JSON.parse((await fetchText(BASE + 'data/news.json')).text);
    const hrs = (now - new Date(n.updated_at)) / 3600e3;
    add(hrs > 30 ? 'error' : 'ok', 'ニュースの自動更新', `最終 ${n.updated_label}（${hrs.toFixed(0)}時間前）${hrs > 30 ? '。1日3回の更新が止まっている可能性' : ''}`);
    const fx = JSON.parse((await fetchText(BASE + 'data/fx_monthly.json')).text);
    const lastFx = fx.map((r) => r.ym).sort().pop();
    const g = monthsAgo(lastFx);
    add(g > 2 ? 'error' : 'ok', '為替の自動更新', `最新 ${lastFx}（${g}か月前）`);
  } catch (e) { add('error', 'ニュース・為替のファイル', '読めない：' + e.message); }

  // 3) 地域版：パスワード画面が出るか。パスワードがあれば解錠して中身も確認
  for (const a of AREAS) {
    const url = BASE + `area/${a.slug}/`;
    const page = await browser.newPage({ viewport: { width: 1280, height: 900 } });
    const errs = [];
    page.on('pageerror', (e) => errs.push(e.message));
    page.on('dialog', (d) => d.dismiss());
    const resp = await page.goto(bust(url), { waitUntil: 'load', timeout: 60000 });
    if (!resp || resp.status() !== 200) {
      const noPass = !(process.env[a.secret] || PW[a.slug]);
      add(noPass ? 'warn' : 'error', `${a.region}版`, noPass ? 'まだ公開されていない（Secrets の AREA_PASSWORDS にパスワードを登録すると公開される）' : `ページが開けない（HTTP ${resp && resp.status()}）`);
      await page.close(); continue;
    }
    const gate = await page.$('input[type=password]');
    if (!gate) { add('error', `${a.region}版`, 'パスワード入力画面が出ない（暗号化されていない可能性）'); await page.close(); continue; }
    const pass = process.env[a.secret] || PW[a.slug];
    if (!pass) { add('warn', `${a.region}版`, `パスワード画面は正常。GitHub の Secrets（AREA_PASSWORDS）にこの地域のパスワードが無いため、中身の確認と統計の自動更新ができません`); await page.close(); continue; }
    await page.fill('input[type=password]', pass);
    await page.click('button, input[type=submit]');
    try { await page.waitForSelector('#kpi-pref .ib-kpi-val', { timeout: 20000 }); } catch (e) { /* 下で判定 */ }
    await page.waitForTimeout(2500);
    if (await page.$('input[type=password]')) { add('error', `${a.region}版`, 'Secrets のパスワードで開けない（パスワードの食い違い）'); await page.close(); continue; }
    await inspect(page, `${a.region}版（解錠後）`, a.region);
    if (errs.length) add('error', `${a.region}版のスクリプト`, errs.slice(0, 3).join(' / '));
    await page.close();
  }

  // 4) Googleサイトの案内ページ
  for (const s of SITES) {
    try {
      const r = await fetchText(s.url);
      const ok = r.status === 200 && !/入力したページは存在しません/.test(r.text);
      add(ok ? 'ok' : 'error', s.name, ok ? '表示できる' : `開けない（HTTP ${r.status}）。URLの変更や非公開化の可能性`);
    } catch (e) { add('error', s.name, '開けない：' + e.message); }
  }
} finally {
  await browser.close();
}
fs.writeFileSync(out, JSON.stringify(results, null, 1));
for (const r of results) console.log(`[${r.level}] ${r.name}：${r.detail}`);
