#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
push_via_api.py — 用 GitHub REST Contents API 逐文件推（终极兜底：不依赖任何 git 客户端）
- 适合仓库文件总数 <1000、单文件 <100 MB 的场景
- 本仓库 5694+ 音频不适合走这条（每次 API 只传 1 文件、有 rate limit）；此脚本仅作为最小验证或首次 shell 上传
"""
import os, sys, json, base64, urllib.request, urllib.error, argparse

def api(path, method='GET', body=None, token=None):
    req = urllib.request.Request(f'https://api.github.com{path}', method=method)
    if token: req.add_header('Authorization', f'Bearer {token}')
    req.add_header('Accept', 'application/vnd.github+json')
    data = json.dumps(body).encode() if body is not None else None
    try:
        with urllib.request.urlopen(req, data, timeout=30) as r:
            return r.status, json.loads(r.read() or b'{}')
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read() or b'{}')

def upload_file(root, rel, token, login, repo, branch='main', msg=None):
    p = os.path.join(root, rel)
    with open(p, 'rb') as f:
        b = f.read()
    body = {
        'message': msg or f'update {rel}',
        'content': base64.b64encode(b).decode(),
        'branch': branch,
    }
    code, d = api(f'/repos/{login}/{repo}/contents/{rel}', method='PUT', body=body, token=token)
    return code, d

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--files', nargs='+', required=True, help='要上传的文件（相对仓库根）')
    ap.add_argument('--root', default='/home/huarun/brightstart-english')
    args = ap.parse_args()
    token = os.environ.get('GH_TOKEN') or os.environ.get('GITHUB_TOKEN')
    if not token:
        raise SystemExit("请先 export GH_TOKEN=<有效 PAT>")
    code, d = api('/user', token=token)
    if code != 200:
        raise SystemExit(f'token 无效: {d}')
    login = d['login']
    ok = 0
    for rel in args.files:
        code, resp = upload_file(args.root, rel, token, login, 'brightstart-english')
        if code in (200, 201):
            ok += 1
            print(f'ok {rel}')
        else:
            print(f'fail {rel}: {code} {resp.get("message")}')
    print(f'uploaded {ok}/{len(args.files)}')

if __name__ == '__main__':
    main()
