#!/usr/bin/env python3
"""GitHub の Issue を作る・追記する・閉じる（GitHub Actions から使う。費用はかからない）。

使い方:
  issue.py open  <label> <title> <本文ファイル>   … 同じラベルの未解決Issueがあれば追記、なければ新規作成
  issue.py close <label> <コメント>               … 同じラベルの未解決Issueにコメントして閉じる
  issue.py find  <label>                          … 未解決Issueの番号とタイトルを表示（なければ何も出さない）
  issue.py closeone <番号> <コメント>              … 指定したIssueにコメントして閉じる
環境変数: GITHUB_TOKEN, GITHUB_REPOSITORY
"""
import json, os, sys, urllib.request, urllib.parse

API = 'https://api.github.com/repos/' + os.environ['GITHUB_REPOSITORY']
TOKEN = os.environ['GITHUB_TOKEN']


def call(method, path, body=None):
    req = urllib.request.Request(API + path, method=method, data=None if body is None else json.dumps(body).encode(),
                                 headers={'Authorization': 'Bearer ' + TOKEN, 'Accept': 'application/vnd.github+json',
                                          'X-GitHub-Api-Version': '2022-11-28', 'User-Agent': 'inbound-atlas'})
    with urllib.request.urlopen(req, timeout=30) as r:
        t = r.read()
        return json.loads(t) if t else None


def find(label):
    q = urllib.parse.urlencode({'state': 'open', 'labels': label, 'per_page': 20})
    return [i for i in call('GET', '/issues?' + q) if 'pull_request' not in i]


def ensure_label(label):
    try:
        call('GET', '/labels/' + urllib.parse.quote(label))
    except Exception:
        try:
            call('POST', '/labels', {'name': label, 'color': '1f3a8a'})
        except Exception:
            pass


if __name__ == '__main__':
    cmd, label = sys.argv[1], sys.argv[2]
    if cmd == 'find':
        for i in find(label):
            print(i['number'], i['title'])
    elif cmd == 'open':
        title, body = sys.argv[3], open(sys.argv[4], encoding='utf-8').read()
        ensure_label(label)
        cur = find(label)
        if cur:
            i = cur[0]
            if i['title'] != title:
                call('PATCH', f"/issues/{i['number']}", {'title': title})
            call('POST', f"/issues/{i['number']}/comments", {'body': body})
            print('commented', i['number'])
        else:
            i = call('POST', '/issues', {'title': title, 'body': body, 'labels': [label]})
            print('opened', i['number'])
    elif cmd == 'closeone':
        call('POST', f"/issues/{label}/comments", {'body': sys.argv[3]})
        call('PATCH', f"/issues/{label}", {'state': 'closed', 'state_reason': 'completed'})
        print('closed', label)
    elif cmd == 'close':
        for i in find(label):
            call('POST', f"/issues/{i['number']}/comments", {'body': sys.argv[3]})
            call('PATCH', f"/issues/{i['number']}", {'state': 'closed', 'state_reason': 'completed'})
            print('closed', i['number'])
