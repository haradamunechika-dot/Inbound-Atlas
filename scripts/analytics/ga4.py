#!/usr/bin/env python3
"""Googleアナリティクス（GA4）の計測タグを、ダッシュボードのページに入れる。

- 全国版 index.html と、地域版（build_area.py が作る暗号化前のページ）の </head> の直前に入れる。
- 地域版は StaticCrypt で暗号化される。タグは暗号化された中身の側にあるので、
  パスワードを入れて中を開いたときだけ計測される（パスワード画面だけでは数えない）。
- ページ名（page_title）で全国版・各県版を見分ける。GA4 の「ページとスクリーン」→「ページタイトル」で確認できる。
- 見た項目：各セクション（sec-kpi、sec-occ など）が画面の中央付近に来たときに section_view イベントを送る（ページごとに1回。描き直しにも対応するため、スクロールのたびに位置を確かめる）。
- 個人を特定する情報は送らない。

使い方:
  python3 -I scripts/analytics/ga4.py <html> "<ページ名>"   … ファイルを書き換える
  モジュールとして: import ga4; html = ga4.apply(html, "ページ名")
"""
import re, sys, json

MEASUREMENT_ID = 'G-SN8RZWQ0VE'  # capitalist.jp のプロパティ（ウェブストリーム capitalist.jp）
START, END = '<!-- GA4 start -->', '<!-- GA4 end -->'


def snippet(title):
    t = json.dumps(title, ensure_ascii=False)
    return f"""{START}
<script async src="https://www.googletagmanager.com/gtag/js?id={MEASUREMENT_ID}"></script>
<script>
window.dataLayer = window.dataLayer || [];
function gtag(){{dataLayer.push(arguments);}}
gtag('js', new Date());
gtag('config', '{MEASUREMENT_ID}', {{ page_title: {t}, cookie_flags: 'SameSite=None;Secure' }});
(function () {{
  var seen = {{}}, timer = null;
  function check() {{
    timer = null;
    var vh = window.innerHeight || document.documentElement.clientHeight;
    document.querySelectorAll('[id^="sec-"]').forEach(function (el) {{
      var id = el.id; if (seen[id]) return;
      var r = el.getBoundingClientRect();
      if (r.height > 0 && r.top < vh * 0.7 && r.bottom > vh * 0.3) {{ seen[id] = 1; gtag('event', 'section_view', {{ section_id: id, page_title: {t} }}); }}
    }});
  }}
  function later() {{ if (!timer) timer = setTimeout(check, 400); }}
  window.addEventListener('scroll', later, {{ passive: true }});
  window.addEventListener('resize', later);
  window.addEventListener('load', function () {{ setTimeout(check, 1500); }});
}})();
</script>
{END}
"""


def apply(html, title):
    html = re.sub(re.escape(START) + r'.*?' + re.escape(END) + r'\n?', '', html, flags=re.S)
    if html.count('</head>') < 1:
        raise SystemExit('</head> が見つかりません')
    i = html.index('</head>')
    return html[:i] + snippet(title) + html[i:]


if __name__ == '__main__':
    path, title = sys.argv[1], sys.argv[2]
    h = open(path, encoding='utf-8').read()
    open(path, 'w', encoding='utf-8').write(apply(h, title))
    print('GA4タグを入れました:', path, title)
