#!/usr/bin/env python3
"""手作業で更新するデータ（消費動向調査・FF-Data・空港の便数）について、公表元に新しい情報が出たかを確かめる。
使い方: python3 -I scripts/monitor/check_sources.py <index.html> <結果JSONの出力先>
結果は [{level: 'notice', name, detail, key}]（key は同じお知らせを何度も出さないための識別子）。
"""
import json, re, sys, html as H, datetime, urllib.request

src, out = sys.argv[1], sys.argv[2]
page = open(src, encoding='utf-8').read()
D = json.loads(re.search(r'<script type="application/json" id="ib-data">(.*?)</script>', page, re.S).group(1))
JST = datetime.timezone(datetime.timedelta(hours=9))
today = datetime.datetime.now(JST).date()
res = []

def get(url):
    req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0 (inbound-atlas monitor)'})
    return urllib.request.urlopen(req, timeout=60).read().decode('utf-8', 'ignore')

# 1) インバウンド消費動向調査：観光庁ページの「最新の調査結果」と、ダッシュボードの収録を比べる
try:
    t = H.unescape(re.sub(r'<[^>]+>', ' ', get('https://www.mlit.go.jp/kankocho/tokei_hakusyo/gaikokujinshohidoko.html')))
    m = re.search(r'最新の調査結果\s*(\d{4})年\s*(\d+)\s*[～〜~\-－]\s*(\d+)月期\s*(\d)次速報', t)
    cons = [r for r in D['stat_releases'] if r['key'] == 'consumption']
    have = max(cons, key=lambda r: (r['period_key'], r['status'])) if cons else None
    if m:
        pk = f'{m.group(1)}Q{(int(m.group(2)) + 2) // 3}'
        st = f'{m.group(4)}次速報'
        if not have or (pk, st) != (have['period_key'], have['status'].replace('１', '1').replace('２', '2')):
            res.append({'level': 'notice', 'name': 'インバウンド消費動向調査', 'key': f'cons-{pk}-{st}',
                        'detail': f'観光庁が {m.group(1)}年{m.group(2)}-{m.group(3)}月期 {st} を公表しています（ダッシュボードは {have["period_label"] + " " + have["status"] if have else "未収録"}）。Claudeに「消費動向調査を更新して」と依頼してください。'})
    else:
        res.append({'level': 'warn', 'name': 'インバウンド消費動向調査', 'key': 'cons-parse', 'detail': '観光庁のページから最新の公表を読み取れません（ページの形が変わった可能性）。'})
except Exception as e:
    res.append({'level': 'warn', 'name': 'インバウンド消費動向調査', 'key': 'cons-fetch', 'detail': '観光庁のページを開けません：' + str(e)[:80]})

# 2) FF-Data：次の年のファイルが出たか
try:
    ny = max(r['year'] for r in D['ff_flows']) + 1
    t = get('https://www.mlit.go.jp/sogoseisaku/soukou/sogoseisaku_soukou_fr_000023.html')
    if f'{ny}_Nationality_OD' in t:
        res.append({'level': 'notice', 'name': 'FF-Data（県をまたぐ移動）', 'key': f'ff-{ny}',
                    'detail': f'国交省が {ny}年分を公表しています。Claudeに「FF-Dataを{ny}年分に更新して」と依頼してください。'})
except Exception as e:
    res.append({'level': 'warn', 'name': 'FF-Data（県をまたぐ移動）', 'key': 'ff-fetch', 'detail': '国交省のページを開けません：' + str(e)[:80]})

# 3) 航空のダイヤ改正（夏：3月最終日曜、冬：10月最終日曜）から3〜30日：空港の便数の更新時期
def last_sunday(y, mo):
    d = datetime.date(y, mo, 31)
    return d - datetime.timedelta(days=(d.weekday() + 1) % 7)
for mo, season in ((3, '夏'), (10, '冬')):
    s = last_sunday(today.year, mo)
    if 3 <= (today - s).days <= 30:
        res.append({'level': 'notice', 'name': '空港の国際線便数', 'key': f'flights-{today.year}{season}',
                    'detail': f'{today.year}年{season}ダイヤが {s.month}月{s.day}日に始まりました。国交省の「国際定期便の概要」と各空港の時刻表で、空港の週便数を更新してください（Claudeに依頼）。'})

json.dump(res, open(out, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
for r in res: print(f"[{r['level']}] {r['name']}：{r['detail']}")
