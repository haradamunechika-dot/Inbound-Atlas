# 公表統計の更新手順（インバウンドアトラス）

公開ページ：https://www.capitalist.jp/inbound-atlas （GitHub Pages：https://haradamunechika-dot.github.io/Inbound-Atlas/ を埋め込み）

ニュースと為替は `.github/workflows/update-feeds.yml` が1日3回自動更新する。
このフォルダは、それ以外の公表統計（宿泊旅行統計・訪日外客数）を取り込むためのもの。

## 仕組み（2026-12-09〜：GitHub Actions で無料で自動化）
| 処理 | ワークフロー | いつ | 費用 |
|---|---|---|---|
| ニュース・為替の更新と公開 | update-feeds.yml | 毎日 6:00・12:00・18:00（日本時間） | 無料 |
| 宿泊旅行統計・訪日外客数の確認と取り込み → 問題なければ自動公開 | update-stats.yml | 公表日〜3日後と毎週月曜の 18:40（公表日カレンダーで判断） | 無料 |
| 承認後の公開（自動公開を止めたとき・疑問があるときだけ） | approve-stats.yml | 「承認待ち」Issueに持ち主が「公開して」とコメントしたとき | 無料 |
| 監視（全国版・地域版・Googleサイト、データの新しさ、手作業データの公表） | monitor.yml | 毎朝 7:20、公開のたび、自動処理の失敗時 | 無料 |

- 公開リポジトリなので GitHub Actions は無料。Claude の利用枠は使わない。
- 2026-12-24 から（代表の判断）：定例の公表は、照合・検算に問題がなければ **確認なしで自動公開** する（update-stats.yml の AUTO_PUBLISH: '1'。'0' にすると承認待ち方式に戻る）。公表元の新しい公表の「お知らせ」は Issue にしない（監視の実行の要約にだけ残し、週次点検の Claude が対応する）。
- 通知は GitHub の Issue（メール・GitHub アプリに届く）。届くのは、おかしいときだけ。
  - 「【承認待ち】統計の更新（…）」：自動公開を止めたとき、または週次点検の Claude が疑問を見つけたときだけ。**公開して** とコメントすると公開。閉じると見送り。
  - 「【要確認】統計の取り込みを止めました」：過去の値が変わった・表の形が変わったなど。Claude に依頼。
  - 「【監視】公開中のページに異常があります」：ページが開けない・数字が出ない・データが古い・自動処理の失敗。直ると自動で閉じる。
  - 「【お知らせ】…」：公表元のページが読めないなど、要対応（⚠️）のものだけ。対応後に閉じる。
- 地域版を増やすときは scripts/area/areas.json に1行（slug・地域名・Secrets名・salt・Googleサイトの案内ページURL）を足し、Secrets に同じ名前でパスワードを登録し、update-feeds.yml と monitor.yml の env に1行足す。地域版の統計を自動で新しくするには、Secrets に AREA_PASS_<地域> の登録が必要（未登録だと地域版は前回の暗号化時点のまま）。
- Claude の予定タスク「インバウンドアトラス 週次点検・更新」（毎週月曜 8:44、Claudeの利用枠を使う）：点検（Issue・Actionsの失敗・表示・主要数値の照合）と、手作業のデータ（消費動向調査・FF-Data・空港の便数・公表日カレンダー）を更新する。原文と照合できれば main に反映して公開し、疑問があるときだけブランチ claude-preview に用意してラベル claude-approval の承認待ちIssueを作る（承認は approve-stats.yml）。
- Claude のダッシュボード（claude.ai）は自動では更新されない。公開ページ（GitHub）が正本。Claude で作業するときに、公開ページの ib-data から取り込み直す。

## 自動で取り込むもの（update_stats.py）
| 統計 | 取得元 | 収録方針 |
|---|---|---|
| 外国人・日本人延べ宿泊者数、客室稼働率 | 観光庁 宿泊旅行統計調査「推移表」（シート 2-1・3-1・4-1） | 第2次速報まで。延べ宿泊は100人泊単位（四捨五入）。 |
| 訪日外客数（総数・主要19市場） | JNTO「国籍/月別 訪日外客数」xlsx | 推計値＝100人単位の概数、暫定値＝1の位まで。確定値が変わったら要確認。 |

## 手で扱うもの
- **インバウンド消費動向調査**（四半期、PDF）：新しい公表があれば consumption_quarterly・consumption_items・national_kpi2 を報道発表資料から更新する。数値は必ず原文と照合。
- **stat_releases**（各カードの「公表日・区分」）・**update_log**（ページ上部の「ダッシュボード更新日」）・**release_calendar**（公表日カレンダー）：取り込みのたびに更新する。公表日は観光庁「統計の公表予定日」 https://www.mlit.go.jp/kankocho/tokei_hakusyo/kohyoyoteibi.html と JNTO「報道発表日（予定）」（統計ページのPDF）で確認する。

## 手で動かすとき（通常は不要）
1. `pip install --break-system-packages openpyxl`（無ければ）
2. `python3 -I scripts/stats/update_stats.py <作業フォルダ>`
   - `report.json` の `changed` が空で `mismatches` も空 → 新しい公表なし。終了。
   - `mismatches` がある → 取り込まずに人に報告する。
   - `changed` がある → `<作業フォルダ>/index.html` にデータが入っている。
3. `python3 -I scripts/stats/finalize.py <作業フォルダ>` で stat_releases・update_log・release_calendar を更新し、検算する（summary.md に照合用の数値）。
4. 見出しの数値（全国の最新月の値と前年比）を報道発表と照合する。
   - JNTO：https://www.jnto.go.jp/news/press/YYYYMMDD_monthly.html
   - 観光庁：宿泊旅行統計のページにある最新の報道発表資料PDF
5. Playwright で 1280px と 390px を開き、JSエラーなし・横はみ出しなしを確認する。
6. ブランチ `preview` に commit・push し、承認を待つ。承認後に `main` へ反映（push で自動公開）。
7. 公開後、https://haradamunechika-dot.github.io/Inbound-Atlas/?v=N で反映を確認する。
8. Claude のダッシュボード（https://claude.ai/artifact/HU8jVTg4KGZHJT4Hz2dt9H）のストアにも同じデータを反映する（各データセットを asset としてアップロードし、datasets/<id> の source.url と updated を更新）。
