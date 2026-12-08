#!/usr/bin/env python3
"""インバウンドアトラス：公表統計の取り込み（宿泊旅行統計・JNTO訪日外客数）。

使い方:
  python3 -I scripts/stats/update_stats.py <work_dir> [--today YYYY-MM-DD]

  1. 公開中の index.html に埋め込まれた現在のデータ（ib-data）を読む。
  2. 観光庁「宿泊旅行統計調査」の推移表（第2次速報まで）と JNTO「国籍/月別 訪日外客数」を取得する。
  3. 新しい月を追加し、既存の月は値を照合する（宿泊は100人泊単位・四捨五入で収録する方針）。
  4. <work_dir>/upd/*.json（変更があったデータセットのみ）、<work_dir>/report.json、<work_dir>/index.html（データ差し替え済み）を書き出す。

変更がなければ report.json の "changed" は空。照合で食い違いがあれば "mismatches" に入れ、index.html は書き出さない（人の確認が必要）。
消費動向調査（四半期・PDF）と公表日カレンダーはこのスクリプトでは扱わない。
"""
import json, re, sys, os, io, decimal, datetime, urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
work = sys.argv[1]
today = datetime.date.today()
if '--today' in sys.argv:
    today = datetime.date.fromisoformat(sys.argv[sys.argv.index('--today') + 1])
os.makedirs(os.path.join(work, 'upd'), exist_ok=True)
os.makedirs(os.path.join(work, 'dl'), exist_ok=True)

import openpyxl  # pip install openpyxl

def get(url):
    req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0 (inbound-atlas stats updater)'})
    with urllib.request.urlopen(req, timeout=120) as r:
        return r.read()

# ---------- current data from the published page ----------
html = open(os.path.join(ROOT, 'index.html'), encoding='utf-8').read()
m = re.search(r'(<script type="application/json" id="ib-data">)(.*?)(</script>)', html, re.S)
D = json.loads(m.group(2).replace('<\\/', '</'))
report = {'changed': [], 'mismatches': [], 'notes': [], 'latest': {}}

r100 = lambda v: None if v is None else int(decimal.Decimal(v).quantize(decimal.Decimal('1E2'), rounding=decimal.ROUND_HALF_UP))

# ---------- 宿泊旅行統計（推移表） ----------
page = get('https://www.mlit.go.jp/kankocho/tokei_hakusyo/shukuhakutokei.html').decode('utf-8', 'ignore')
lm = None
for a in re.finditer(r'<a[^>]+href="([^"]+\.xlsx)"[^>]*>(.*?)</a>', page, re.S):
    if re.sub(r'<[^>]+>', '', a.group(2)).strip().startswith('推移表'):
        lm = a; break
if not lm:
    report['mismatches'].append('宿泊旅行統計の推移表のリンクが見つかりません（ページ構成の変更の可能性）')
else:
    url = 'https://www.mlit.go.jp' + lm.group(1) if lm.group(1).startswith('/') else lm.group(1)
    report['notes'].append('推移表: ' + url)
    wb = openpyxl.load_workbook(io.BytesIO(get(url)), read_only=True, data_only=True)

    def pref_name(x):
        x = str(x).replace('　', '').strip()
        return '全国' if x.startswith('全') else re.sub(r'^\d+', '', x)

    def months(ws, col0):
        rows = list(ws.iter_rows(values_only=True))
        yr = None; cols = {}
        for c in range(col0, len(rows[3])):
            if rows[2][c]:
                mm = re.search(r'令和(\d+)年', str(rows[2][c])); yr = 2018 + int(mm.group(1))
            if rows[3][c] and yr:
                cols[c] = f'{yr}-{int(str(rows[3][c]).replace("月", "")):02d}'
        return rows, cols

    vals = {'foreign': {}, 'japanese': {}}
    for key, sh in (('japanese', '2-1'), ('foreign', '3-1')):
        rows, cols = months(wb[sh], 1)
        for r in rows[4:]:
            if not r[0]: continue
            p = pref_name(r[0])
            for c, ym in cols.items():
                if r[c] is not None: vals[key][(p, ym)] = r[c]
    TYPE = {'計': 'total', '旅館': 'ryokan', 'リゾートホテル': 'resort', 'ビジネスホテル': 'business', 'シティホテル': 'city', '簡易宿所': 'simple'}
    occ = {}
    rows, cols = months(wb['4-1'], 2); p = None
    for r in rows[4:]:
        if r[0]: p = pref_name(r[0])
        t = str(r[1] or '').replace('\n', '').strip()
        if t in TYPE and p:
            for c, ym in cols.items():
                if r[c] not in (None, ''): occ.setdefault((p, ym), {})[TYPE[t]] = r[c]

    cur = D['nights_monthly']; C = {(r['pref'], r['ym']): r for r in cur}
    add = []
    for k in sorted(set(vals['foreign']) | set(vals['japanese'])):
        new = {'pref': k[0], 'ym': k[1], 'foreign': r100(vals['foreign'].get(k)), 'japanese': r100(vals['japanese'].get(k))}
        if k in C:
            for f in ('foreign', 'japanese'):
                if C[k][f] != new[f]:
                    report['mismatches'].append(f'延べ宿泊 {k[0]} {k[1]} {f}: 収録 {C[k][f]} / 推移表 {new[f]}')
        else:
            add.append(new)
    if add:
        D['nights_monthly'] = cur + add
        oc = D['occupancy_monthly']; ocols = list(oc[0].keys()); O = {(r['pref'], r['ym']): r for r in oc}
        for k, v in occ.items():
            row = {c: (k[0] if c == 'pref' else k[1] if c == 'ym' else v.get(c)) for c in ocols}
            if k in O:
                if any(O[k].get(c) != row[c] for c in ocols):
                    report['mismatches'].append(f'稼働率 {k[0]} {k[1]}: 収録 {O[k]} / 推移表 {row}')
            elif k[1] in {a['ym'] for a in add}:
                oc.append(row)
        D['occupancy_monthly'] = oc
        report['changed'] += ['nights_monthly', 'occupancy_monthly']
    last = max(ym for (_, ym) in vals['foreign'])
    report['latest']['nights'] = last

# ---------- JNTO 訪日外客数 ----------
jp = get('https://www.jnto.go.jp/statistics/data/visitors-statistics/').decode('utf-8', 'ignore')
jm = None
for a in re.finditer(r'<a[^>]+href="([^"]+\.xlsx)"[^>]*>(.*?)</a>', jp, re.S):
    if re.sub(r'\s+', '', re.sub(r'<[^>]+>', '', a.group(2))).startswith('国籍/月別訪日外客数'):
        jm = a; break
if not jm:
    report['mismatches'].append('JNTO 国籍/月別 訪日外客数のリンクが見つかりません')
else:
    url = jm.group(1) if jm.group(1).startswith('http') else 'https://www.jnto.go.jp' + jm.group(1)
    report['notes'].append('JNTO: ' + url)
    wb = openpyxl.load_workbook(io.BytesIO(get(url)), read_only=True, data_only=True)
    markets = sorted(set(r['market'] for r in D['arrivals_market']))
    am = {r['ym']: r for r in D['arrivals_monthly']}
    mk = {(r['market'], r['ym']): r for r in D['arrivals_market']}
    ch_total = ch_mk = False
    for yr in sorted(s for s in wb.sheetnames if s.isdigit() and int(s) >= today.year - 1):
        for r in wb[yr].iter_rows(values_only=True):
            if r[0] not in (['総数'] + markets): continue
            for mo in range(12):
                v = r[2 + 2 * mo]
                if v is None: continue
                ym = f'{yr}-{mo + 1:02d}'
                if r[0] == '総数':
                    # 推計値は100人単位の概数、暫定値は1の位まで（JNTOの定義）
                    old = am.get(ym)
                    status = old['status'] if old and old['status'] == '確定値' else ('推計値' if v % 100 == 0 else '暫定値')
                    row = {'ym': ym, 'visitors': v, 'status': status}
                    if old != row:
                        if old and old['status'] == '確定値':
                            report['mismatches'].append(f'訪日外客数 {ym} 確定値が変化: {old["visitors"]} → {v}')
                        else:
                            am[ym] = row; ch_total = True
                else:
                    row = {'market': r[0], 'ym': ym, 'visitors': v}
                    if mk.get((r[0], ym)) != row:
                        mk[(r[0], ym)] = row; ch_mk = True
    if ch_total:
        D['arrivals_monthly'] = [am[k] for k in sorted(am)]; report['changed'].append('arrivals_monthly')
    if ch_mk:
        D['arrivals_market'] = sorted(mk.values(), key=lambda r: (r['market'], r['ym'])); report['changed'].append('arrivals_market')
    report['latest']['arrivals'] = max(am)
    report['latest']['arrivals_status'] = am[max(am)]['status']

# ---------- write ----------
for k in report['changed']:
    json.dump(D[k], open(os.path.join(work, 'upd', k + '.json'), 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
if report['changed'] and not report['mismatches']:
    js = json.dumps(D, ensure_ascii=False, separators=(',', ':')).replace('</', '<\\/')
    open(os.path.join(work, 'index.html'), 'w', encoding='utf-8').write(html[:m.start(2)] + js + html[m.end(2):])
    report['notes'].append('index.html を書き出しました（stat_releases・update_log・release_calendar は未更新。手順書に従って更新すること）')
json.dump(report, open(os.path.join(work, 'report.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
print(json.dumps(report, ensure_ascii=False, indent=1))
