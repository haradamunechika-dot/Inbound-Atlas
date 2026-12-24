#!/usr/bin/env python3
"""監視の結果を GitHub の Issue にする（通知はGitHubのメール・アプリに届く）。

使い方: python3 -I scripts/monitor/report.py <check_site.json> <check_sources.json> [<失敗した自動処理の説明>]
- error（壊れている）：「【監視】異常があります」の Issue を作る・追記する。全部直ったら「復旧しました」と書いて閉じる。
- warn・notice（要対応・お知らせ）：「【お知らせ】」の Issue にまとめる。同じ内容は二度書かない。
- 結果の一覧は Actions の実行画面（Job summary）にも毎回出す。
"""
import json, os, sys, hashlib, datetime
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'ci'))
import issue as gh

site = json.load(open(sys.argv[1], encoding='utf-8')) if os.path.exists(sys.argv[1]) else [{'level': 'error', 'name': 'ページの確認', 'detail': '確認のプログラムが途中で止まりました（実行画面のログを参照）'}]
srcs = json.load(open(sys.argv[2], encoding='utf-8')) if os.path.exists(sys.argv[2]) else []
failed = sys.argv[3] if len(sys.argv) > 3 and sys.argv[3] else ''
if failed:
    site.append({'level': 'error', 'name': '自動処理', 'detail': failed})
owner = os.environ.get('OWNER', '')
run_url = f"{os.environ.get('GITHUB_SERVER_URL', 'https://github.com')}/{os.environ.get('GITHUB_REPOSITORY', '')}/actions/runs/{os.environ.get('GITHUB_RUN_ID', '')}"
now = datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=9)))
stamp = f'{now.month}月{now.day}日 {now:%H:%M}'
icon = {'ok': '✅', 'warn': '⚠️', 'notice': '📢', 'error': '❌'}
lines = lambda rows: '\n'.join(f"- {icon.get(r['level'], '')} **{r['name']}**：{r['detail']}" for r in rows)

# Job summary（毎回）
summ = os.environ.get('GITHUB_STEP_SUMMARY')
if summ:
    with open(summ, 'a', encoding='utf-8') as f:
        f.write(f'## 監視の結果（{stamp}）\n\n' + lines(site + srcs) + '\n')

errors = [r for r in site if r['level'] == 'error']
notes = [r for r in site + srcs if r['level'] == 'warn']
# 📢 お知らせ（公表元に新しい公表があった等）は Issue にしない（代表の判断 2026-12-24：通知が多すぎるため）。
# 手作業のデータは毎週月曜の Claude の週次点検が公表元を自分で確かめて更新する。記録は実行の要約（Summary）にだけ残す。
infos = [r for r in site + srcs if r['level'] == 'notice']
if infos and os.environ.get('GITHUB_STEP_SUMMARY'):
    with open(os.environ['GITHUB_STEP_SUMMARY'], 'a', encoding='utf-8') as f:
        f.write('### 📢 お知らせ（Issue にはしていません）\n' + '\n'.join(f"- **{r['name']}**：{r['detail']}" for r in infos) + '\n')

# 1) 異常
if errors:
    sig = hashlib.sha1(json.dumps([(r['name'], r['detail']) for r in errors], ensure_ascii=False).encode()).hexdigest()[:10]
    cur = gh.find('monitor')
    if cur:
        comments = gh.call('GET', f"/issues/{cur[0]['number']}/comments?per_page=100")
        seen = any(sig in (c.get('body') or '') for c in comments) or sig in (cur[0].get('body') or '')
    else:
        seen = False
    if not seen:
        body = (f'@{owner} ' if owner else '') + f'{stamp} の確認で、公開中のページに問題が見つかりました。\n\n' + lines(errors) + \
               f'\n\n確認の記録：{run_url}\n\nClaudeに「監視のIssueを見て直して」と依頼してください。直ると、次の確認でこのIssueは自動で閉じます。\n\n<sub>id:{sig}</sub>'
        open('body.md', 'w', encoding='utf-8').write(body)
        gh.ensure_label('monitor')
        if cur:
            gh.call('POST', f"/issues/{cur[0]['number']}/comments", {'body': body})
        else:
            gh.call('POST', '/issues', {'title': '【監視】公開中のページに異常があります', 'body': body, 'labels': ['monitor']})
else:
    for i in gh.find('monitor'):
        gh.call('POST', f"/issues/{i['number']}/comments", {'body': f'{stamp} の確認で、すべての項目が正常に戻りました。自動で閉じます。\n\n確認の記録：{run_url}'})
        gh.call('PATCH', f"/issues/{i['number']}", {'state': 'closed', 'state_reason': 'completed'})

# 2) お知らせ・要対応（同じ内容は一度だけ）
cur = gh.find('monitor-note')
seen_text = ''
if cur:
    seen_text = (cur[0].get('body') or '') + ''.join(c.get('body') or '' for c in gh.call('GET', f"/issues/{cur[0]['number']}/comments?per_page=100"))
new = []
for r in notes:
    k = r.get('key') or hashlib.sha1((r['name'] + r['detail']).encode()).hexdigest()[:10]
    if f'key:{k}' not in seen_text:
        new.append((k, r))
if new:
    body = (f'@{owner} ' if owner else '') + f'{stamp} の確認で、対応が必要な項目があります（ページは表示できています）。\n\n' + \
           '\n'.join(f"- {icon.get(r['level'], '')} **{r['name']}**：{r['detail']} <sub>key:{k}</sub>" for k, r in new) + \
           '\n\n対応が済んだら、このIssueを閉じてください。'
    gh.ensure_label('monitor-note')
    if cur:
        gh.call('POST', f"/issues/{cur[0]['number']}/comments", {'body': body})
    else:
        gh.call('POST', '/issues', {'title': '【お知らせ】インバウンドアトラスの更新・確認が必要な項目', 'body': body, 'labels': ['monitor-note']})
print('errors', len(errors), 'new notes', len(new), 'infos', len(infos))
