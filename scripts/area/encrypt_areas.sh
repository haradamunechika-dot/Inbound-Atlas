#!/usr/bin/env bash
# 地域版ページを StaticCrypt で暗号化して <出力先>/area/<slug>/index.html に置く（GitHub Actions から呼ぶ）。
# パスワードは GitHub の Secrets から受け取る：地域ごとの Secrets（areas.json の "secret" 名）か、まとめた AREA_PASSWORDS（{"slug":"パスワード"} の JSON）。
# 地域を増やすときは areas.json に1行足し、Secrets の AREA_PASSWORDS にその地域のパスワードを足す（ワークフローの変更は不要）。
# Secrets が未設定の地域は作り直さず、リポジトリの area/ にある暗号化済みページをそのまま使う。
# 暗号化前のページを公開することはない。
# 使い方: bash scripts/area/encrypt_areas.sh <暗号化前の出力フォルダ> <公開フォルダ(_site)>
set -euo pipefail
plain="$1"; site="$2"
here="$(cd "$(dirname "$0")" && pwd)"
python3 - "$here/areas.json" <<'PY' > /tmp/areas.tsv
import json, sys
for a in json.load(open(sys.argv[1], encoding='utf-8')):
    print('\t'.join([a['slug'], a['region'], a['secret'], a['salt']]))
PY
while IFS=$'\t' read -r slug region secret salt; do
  pass="${!secret:-}"
  if [ -z "$pass" ] && [ -n "${AREA_PASSWORDS:-}" ]; then
    # まとめて登録したパスワード（Secrets の AREA_PASSWORDS：{"slug":"パスワード",...} の JSON）
    pass="$(SLUG="$slug" python3 -c 'import json,os;print(json.loads(os.environ["AREA_PASSWORDS"]).get(os.environ["SLUG"],""))')"
  fi
  if [ -z "$pass" ]; then echo "::notice::$region版: パスワードが Secrets に無いため作り直さず、area/$slug/ に暗号化済みページがあればそれを使います"; continue; fi
  out="$(mktemp -d)"
  STATICRYPT_PASSWORD="$pass" npx --yes staticrypt@3.5.4 "$plain/$slug/index.html" \
    -d "$out" -c false --salt "$salt" --short --remember 30 \
    --template-title "インバウンドアトラス ${region}版" \
    --template-instructions "${region}の観光協会・DMOの皆さま向けのページです。お知らせしたパスワードを入力してください。" \
    --template-placeholder "パスワード" --template-button "表示する" \
    --template-error "パスワードが違います" --template-remember "この端末で30日間パスワードを省略する" \
    --template-toggle-show "パスワードを表示" --template-toggle-hide "パスワードを隠す" \
    --template-color-primary "#1f3a8a" --template-color-secondary "#f3f5f9" >/dev/null
  mkdir -p "$site/area/$slug"
  # 検索エンジンに載せない・日本語ページとして扱う
  sed -e 's|<html[^>]*>|<html lang="ja">|' -e 's|<head>|<head><meta name="robots" content="noindex,nofollow"><style>html,body{background:#f3f5f9}</style>|' \
    "$out/index.html" > "$site/area/$slug/index.html"
  echo "$region版を暗号化しました（area/$slug/）"
done < /tmp/areas.tsv
