# 公表統計の更新手順（インバウンドアトラス）

公開ページ：https://www.capitalist.jp/inbound-atlas （GitHub Pages：https://haradamunechika-dot.github.io/Inbound-Atlas/ を埋め込み）

ニュースと為替は `.github/workflows/update-feeds.yml` が1日3回自動更新する。
このフォルダは、それ以外の公表統計（宿泊旅行統計・訪日外客数）を取り込むためのもの。

## 自動で取り込むもの（update_stats.py）
| 統計 | 取得元 | 収録方針 |
|---|---|---|
| 外国人・日本人延べ宿泊者数、客室稼働率 | 観光庁 宿泊旅行統計調査「推移表」（シート 2-1・3-1・4-1） | 第2次速報まで。延べ宿泊は100人泊単位（四捨五入）。 |
| 訪日外客数（総数・主要19市場） | JNTO「国籍/月別 訪日外客数」xlsx | 推計値＝100人単位の概数、暫定値＝1の位まで。確定値が変わったら要確認。 |

## 手で扱うもの
- **インバウンド消費動向調査**（四半期、PDF）：新しい公表があれば consumption_quarterly・consumption_items・national_kpi2 を報道発表資料から更新する。数値は必ず原文と照合。
- **stat_releases**（各カードの「公表日・区分」）・**update_log**（ページ上部の「ダッシュボード更新日」）・**release_calendar**（公表日カレンダー）：取り込みのたびに更新する。公表日は観光庁「統計の公表予定日」 https://www.mlit.go.jp/kankocho/tokei_hakusyo/kohyoyoteibi.html と JNTO「報道発表日（予定）」（統計ページのPDF）で確認する。

## 手順
1. `pip install --break-system-packages openpyxl`（無ければ）
2. `python3 -I scripts/stats/update_stats.py <作業フォルダ>`
   - `report.json` の `changed` が空で `mismatches` も空 → 新しい公表なし。終了。
   - `mismatches` がある → 取り込まずに人に報告する。
   - `changed` がある → `<作業フォルダ>/index.html` にデータが入っている。
3. `<作業フォルダ>/index.html` の ib-data 内の stat_releases・update_log・release_calendar を更新する。
4. 見出しの数値（全国の最新月の値と前年比）を報道発表と照合する。
   - JNTO：https://www.jnto.go.jp/news/press/YYYYMMDD_monthly.html
   - 観光庁：宿泊旅行統計のページにある最新の報道発表資料PDF
5. Playwright で 1280px と 390px を開き、JSエラーなし・横はみ出しなしを確認する。
6. ブランチ `preview` に commit・push し、承認を待つ。承認後に `main` へ反映（push で自動公開）。
7. 公開後、https://haradamunechika-dot.github.io/Inbound-Atlas/?v=N で反映を確認する。
8. Claude のダッシュボード（https://claude.ai/artifact/HU8jVTg4KGZHJT4Hz2dt9H）のストアにも同じデータを反映する（各データセットを asset としてアップロードし、datasets/<id> の source.url と updated を更新）。
