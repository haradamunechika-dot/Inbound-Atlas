#!/usr/bin/env python3
"""公開中の全国版 index.html から、都道府県に固定した地域版ページを作る（暗号化前）。

使い方: python3 -I scripts/area/build_area.py <index.html> <areas.json> <out_dir>
  areas.json: [{"slug": "okayama", "region": "岡山県"}, ...]
  出力: <out_dir>/<slug>/index.html （GitHub Actions で StaticCrypt により暗号化してから公開する。
        暗号化前のファイルはリポジトリに置かない）

全国版とコード・データは同じ。変更点は、表示地域の固定、ニュース・為替の取得先（../../data/）、
ページ名、論調（AI分類）表示の非表示（公開版のニュースは論調を分類していないため）。
"""
import json, re, sys, os
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'analytics'))
import ga4  # Googleアナリティクスの計測タグ（暗号化される中身の側に入る＝解錠後だけ計測）

src, areas_path, out_dir = sys.argv[1:4]
base = open(src, encoding='utf-8').read()
areas = json.load(open(areas_path, encoding='utf-8'))

def sub1(pat, rep, s, flags=0):
    s2, n = re.subn(pat, rep, s, count=1, flags=flags)
    if n != 1:
        raise SystemExit('置換できません: ' + pat[:70])
    return s2

CSS = """
/* 地域版：公開版のニュースは論調を分類していないため、論調の表示を出さない */
#dash-root #sent-bar, #dash-root #sent-legend, #dash-root .ib-toolbar:has(#sent-chips), #dash-root .ib-src.is-ai.pv { display: none !important; }
"""

for a in areas:
    h = base
    m = re.search(r'(<script type="application/json" id="ib-params">)(.*?)(</script>)', h, re.S)
    params = json.loads(m.group(2)); params['region'] = a['region']
    h = h[:m.start(2)] + json.dumps(params, ensure_ascii=False, separators=(',', ':')) + h[m.end(2):]
    h = sub1(r"load\('data/news\.json'", "load('../../data/news.json'", h)
    h = sub1(r"load\('data/fx_monthly\.json'", "load('../../data/fx_monthly.json'", h)
    h = sub1(r'<title>[^<]*</title>', '<title>インバウンドアトラス ' + a['region'] + '版</title>', h)
    h = sub1(r'</style>', CSS + '</style>', h)
    # 地域の記事：見出しの地名（prefs）に加え、検索で当たった県（search_prefs）も対象にする
    h = sub1(r"let rows = all\.filter\(\(n\) => String\(n\.prefs \|\| ''\)\.split",
             "let rows = all.filter((n) => (String(n.prefs || '') + '・' + String(n.search_prefs || '')).split", h)
    h = sub1(r"if \(showSent\) \{(\s*const s = SENT\.find)", r"if (false) {\1", h)
    h = sub1(r'<span class="pv">地域の記事の論調（ポジティブ・中立・ネガティブ）もAIによる分類です。</span>', '', h)
    h = ga4.apply(h, 'インバウンドアトラス ' + a['region'] + '版（解錠後）')
    os.makedirs(os.path.join(out_dir, a['slug']), exist_ok=True)
    open(os.path.join(out_dir, a['slug'], 'index.html'), 'w', encoding='utf-8').write(h)
    print(a['slug'], a['region'], len(h.encode()))
