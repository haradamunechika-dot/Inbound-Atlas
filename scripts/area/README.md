# 地域版（パスワード付き）ページ

都道府県の観光協会・DMO向けに、表示地域を固定したページを `area/<slug>/` に公開する。

- 中身は全国版 `index.html` と同じコード・データ。`build_area.py` が表示地域の固定・ニュース/為替の取得先・ページ名・論調表示の非表示を差し替える。
- ページは StaticCrypt（AES-256、PBKDF2）で暗号化してから公開する。暗号化前のページはリポジトリに置かない。
- Googleアナリティクス（GA4）：`build_area.py` が `scripts/analytics/ga4.py` で計測タグを入れる。暗号化される中身の側なので、パスワードを入れて開いたときだけ数える（ページタイトル「インバウンドアトラス ○○県版（解錠後）」）。
- 地域の一覧は `areas.json`（slug・地域名・パスワードを入れる Secrets 名・固定の salt）。salt を固定しているので、作り直しても「30日間パスワードを省略」は切れない。

## 公開の流れ（GitHub Actions）
1. `area/` にある暗号化済みページを `_site/area/` にそのまま置く。
2. Secrets にその地域のパスワード（例 `AREA_PASS_OKAYAMA`）があれば、最新の `index.html` から作り直して暗号化し、上書きする。
   → 統計の週次更新で `index.html` が変わると、地域版も自動で最新になる。
3. Secrets が無い地域は、2 を飛ばして 1 のページのまま（データは暗号化した時点のもの）。

## 地域を増やすとき
1. `areas.json` に追加（salt は `python3 -c "import secrets;print(secrets.token_hex(16))"`）。
2. パスワードを決め、GitHub の Settings → Secrets and variables → Actions に登録。
3. workflow の env に `AREA_PASS_<SLUG>: ${{ secrets.AREA_PASS_<SLUG> }}` を追加。
4. 手元で一度暗号化して `area/<slug>/index.html` をコミット（任意。Secrets があれば不要）:
   `python3 -I scripts/area/build_area.py index.html scripts/area/areas.json /tmp/plain && AREA_PASS_<SLUG>=... bash scripts/area/encrypt_areas.sh /tmp/plain .`

## パスワードを変えるとき
Secrets を更新して workflow を手動実行（area/ の古い暗号化ページも作り直してコミットしておく）。
変更すると、前のパスワードで「省略」していた端末も入力し直しになる。
