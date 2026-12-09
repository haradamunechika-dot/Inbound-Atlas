#!/usr/bin/env python3
"""update_stats.py の出力（<work>/index.html・report.json）に、公表情報・更新日・公表日カレンダーを反映し、検算する。

使い方: python3 -I scripts/stats/finalize.py <work_dir> [--today YYYY-MM-DD]

- stat_releases（宿泊・訪日外客数の行）：対象期間・区分・公表日・注記を最新にする。
- update_log：「ダッシュボード更新日」を今の日時（日本時間）にする。
- release_calendar：過ぎた予定を消す。
- 検算：全国の最新月がそろっているか、47都道府県がそろっているか、前年同月比が極端でないか。
  問題があれば report.json の "mismatches" に入れる（公開しない）。
- <work>/summary.md に承認用の要約（主な数値と出典のリンク）を書く。
"""
import json, re, sys, os, datetime, urllib.request

work = sys.argv[1]
JST = datetime.timezone(datetime.timedelta(hours=9))
now = datetime.datetime.now(JST)
if '--today' in sys.argv:
    d = datetime.date.fromisoformat(sys.argv[sys.argv.index('--today') + 1])
    now = datetime.datetime(d.year, d.month, d.day, now.hour, now.minute, tzinfo=JST)
today = now.date()

report = json.load(open(os.path.join(work, 'report.json'), encoding='utf-8'))
path = os.path.join(work, 'index.html')
if not os.path.exists(path):
    sys.exit(0)
html = open(path, encoding='utf-8').read()
m = re.search(r'(<script type="application/json" id="ib-data">)(.*?)(</script>)', html, re.S)
D = json.loads(m.group(2))
ymj = lambda ym: f'{int(ym[:4])}年{int(ym[5:])}月'
prev_y = lambda ym: f'{int(ym[:4]) - 1}{ym[4:]}'
next_m = lambda ym: (f'{int(ym[:4]) + 1}-01' if ym[5:] == '12' else f'{ym[:4]}-{int(ym[5:]) + 1:02d}')
problems = report.setdefault('mismatches', [])

# 公表日：カレンダーの予定日のうち今日以前で最も新しいもの（なければ取り込み日）
cal = D.get('release_calendar') or []
def published(org, word):
    c = [r['date'] for r in cal if r['org'] == org and word in r['title'] and r['date'] <= today.isoformat()]
    return max(c) if c else today.isoformat()

def url_ok(u):
    try:
        req = urllib.request.Request(u, method='HEAD', headers={'User-Agent': 'Mozilla/5.0 (inbound-atlas)'})
        return urllib.request.urlopen(req, timeout=20).status == 200
    except Exception:
        return False

rel = D['stat_releases']
summary = []
nat = {(r['ym']): r for r in D['nights_monthly'] if r['pref'] == '全国'}

if 'nights_monthly' in report['changed']:
    ym = report['latest']['nights']
    r = next(x for x in rel if x['key'] == 'nights')
    pub = published('観光庁', '宿泊')
    r.update({'period_key': ym, 'period_label': ymj(ym) + '分', 'status': '第2次速報', 'published': pub,
              'source_name': f'観光庁 宿泊旅行統計調査（推移表、{ymj(ym)}第2次速報まで）',
              'source_url': 'https://www.mlit.go.jp/kankocho/tokei_hakusyo/shukuhakutokei.html'})
    fy = int(r.get('final_through', '2025-12')[:4])
    r['note'] = f'{fy}年以前の月は確定値。{ymj(next_m(ym))}分の第1次速報は未収録'
    # 検算：全国・47都道府県・前年同月比
    prefs = {x['pref'] for x in D['nights_monthly'] if x['ym'] == ym}
    if len(prefs) != 48:
        problems.append(f'延べ宿泊 {ym}：都道府県の数が {len(prefs) - 1}（47のはず）')
    cur, py = nat.get(ym), nat.get(prev_y(ym))
    if not cur or not py:
        problems.append(f'延べ宿泊 {ym}：全国の値または前年同月がありません')
    else:
        for f, lab in (('foreign', '外国人'), ('japanese', '日本人')):
            yoy = (cur[f] / py[f] - 1) * 100
            if not -60 <= yoy <= 150:
                problems.append(f'延べ宿泊 {ym} 全国{lab}：前年同月比 {yoy:+.1f}% は極端（要確認）')
            summary.append(f'- 延べ宿泊者数（全国・{lab}）{ymj(ym)}：{cur[f] / 10000:,.1f}万人泊（前年同月比 {yoy:+.1f}%）')
    summary.append('  - 照合先：観光庁 宿泊旅行統計調査 https://www.mlit.go.jp/kankocho/tokei_hakusyo/shukuhakutokei.html')

if 'arrivals_monthly' in report['changed']:
    am = {x['ym']: x for x in D['arrivals_monthly']}
    ym = report['latest']['arrivals']
    st = report['latest']['arrivals_status']
    r = next(x for x in rel if x['key'] == 'arrivals')
    pub = published('JNTO', '訪日外客数')
    u = f'https://www.jnto.go.jp/news/press/{pub.replace("-", "")}_monthly.html'
    if not url_ok(u):
        u = 'https://www.jnto.go.jp/statistics/data/visitors-statistics/'
    prov = sorted(k for k, v in am.items() if v['status'] == '暫定値')
    est = sorted(k for k, v in am.items() if v['status'] == '推計値')
    note = []
    if prov:
        note.append(f'{ymj(prov[0])}〜{int(prov[-1][5:])}月は暫定値' if prov[0][:4] == prov[-1][:4] else f'{ymj(prov[0])}〜{ymj(prov[-1])}は暫定値')
    if est:
        note.append(f'{int(est[0][5:])}月以降は推計値' if prov and prov[-1][:4] == est[0][:4] else f'{ymj(est[0])}以降は推計値')
    r.update({'period_key': ym, 'period_label': ymj(ym), 'status': st, 'published': pub, 'note': '、'.join(note),
              'source_name': f'JNTO 報道発表「訪日外客数（{ymj(ym)}{st}）」', 'source_url': u})
    cur, py = am.get(ym), am.get(prev_y(ym))
    if not cur or not py:
        problems.append(f'訪日外客数 {ym}：当月または前年同月がありません')
    else:
        yoy = (cur['visitors'] / py['visitors'] - 1) * 100
        if not -60 <= yoy <= 150:
            problems.append(f'訪日外客数 {ym}：前年同月比 {yoy:+.1f}% は極端（要確認）')
        summary.append(f'- 訪日外客数 {ymj(ym)}（{st}）：{cur["visitors"] / 10000:,.1f}万人（前年同月比 {yoy:+.1f}%）')
    summary.append(f'  - 照合先：JNTO {u}')

# 更新日
cons = next((x for x in rel if x['key'] == 'consumption'), None)
nr = next(x for x in rel if x['key'] == 'nights'); ar = next(x for x in rel if x['key'] == 'arrivals')
cq = ''
if cons:
    q = re.match(r'(\d{4})Q(\d)', cons['period_key'])
    cq = f'・インバウンド消費動向調査（〜{q.group(1)}年{(int(q.group(2)) - 1) * 3 + 1}-{int(q.group(2)) * 3}月期）' if q else ''
D['update_log'] = [{'item': 'データの最終更新', 'updated_label': f'{now.year}年{now.month}月{now.day}日 {now:%H:%M}', 'updated_at': now.isoformat(timespec='seconds'),
                    'scope': f'宿泊旅行統計（〜{ymj(nr["period_key"])}・{nr["status"]}）・訪日外客数（〜{ymj(ar["period_key"])}）{cq}・ニュースと為替は1日3回自動更新'}]
# カレンダー：過ぎた予定を消す
D['release_calendar'] = [r for r in cal if r['date'] >= today.isoformat()]
if len(D['release_calendar']) < 2:
    report.setdefault('notes', []).append('公表日カレンダーの今後の予定が2件未満です。予定日を追加してください。')

js = json.dumps(D, ensure_ascii=False, separators=(',', ':')).replace('</', '<\\/')
open(path, 'w', encoding='utf-8').write(html[:m.start(2)] + js + html[m.end(2):])
for k in ('stat_releases', 'update_log', 'release_calendar'):
    json.dump(D[k], open(os.path.join(work, 'upd', k + '.json'), 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
report['summary'] = summary
json.dump(report, open(os.path.join(work, 'report.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
open(os.path.join(work, 'summary.md'), 'w', encoding='utf-8').write('\n'.join(summary) + '\n')
print('\n'.join(summary)); print('problems:', problems)
