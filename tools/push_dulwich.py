#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
push_dulwich.py — dulwich 备选推送脚本（当 git CLI 不可用时）
- 通过环境变量 GH_TOKEN 传 token，绝不明文落盘
- 建 repo（若无）→ 推 main → 改 origin 为干净 URL
"""
import os, sys, json, urllib.request, urllib.error, base64

def api(path, method='GET', body=None, token=None):
    req = urllib.request.Request(f'https://api.github.com{path}', method=method)
    if token: req.add_header('Authorization', f'Bearer {token}')
    req.add_header('Accept', 'application/vnd.github+json')
    if body is not None:
        req.add_header('Content-Type', 'application/json')
        data = json.dumps(body).encode()
    else:
        data = None
    try:
        with urllib.request.urlopen(req, data, timeout=20) as r:
            return r.status, json.loads(r.read() or b'{}')
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read() or b'{}')

def get_login(token):
    code, d = api('/user', token=token)
    if code != 200:
        raise SystemExit(f"[push] GET /user 失败 code={code} msg={d.get('message')}")
    return d['login']

def ensure_repo(token, login, name='brightstart-english', desc='启明英语 · BrightStart English'):
    code, _ = api(f'/repos/{login}/{name}', token=token)
    if code == 200:
        return
    code, d = api('/user/repos', method='POST', token=token, body={
        'name': name, 'description': desc, 'private': False,
        'has_issues': False, 'has_wiki': False,
        'homepage': f'https://{login}.github.io/{name}/',
    })
    if code not in (201, 422):
        raise SystemExit(f"[push] 建 repo 失败 code={code} msg={d.get('message')}")

def push_with_dulwich(root, token, login, name='brightstart-english'):
    from dulwich.repo import Repo
    from dulwich.client import HttpGitClient
    from dulwich.objects import Commit, Blob, Tree, Tag
    from dulwich.porcelain import commit, add
    import time

    repo = Repo(root)
    head = repo.head().decode()

    # dulwich 推送：从 HEAD 起把 objects 发给远端
    cli = HttpGitClient(
        'https://github.com',
        username='x-access-token',
        password=token,
    )
    target = f'/osmos-GG/brightstart-english.git'  # 占位，下一行覆盖
    target = f'/{login}/{name}.git'
    try:
        # send_pack 需要 generate_pack_data
        objects = list(repo.object_store.iter_tree_contents(head))
        pack_data = repo.object_store.generate_pack_data
        result = cli.send_pack(
            target.encode(),
            lambda refs: {b'refs/heads/main': head.encode()},
            pack_data,
        )
        return result
    except Exception as e:
        raise SystemExit(f"[push] dulwich 推送失败：{type(e).__name__}: {e}")

def enable_pages(token, login, name='brightstart-english'):
    code, d = api(f'/repos/{login}/{name}/pages', method='POST', token=token, body={
        'source': {'branch': 'main', 'path': '/'}
    })
    return code, d

def main():
    token = os.environ.get('GH_TOKEN') or os.environ.get('GITHUB_TOKEN')
    if not token:
        raise SystemExit("请先 export GH_TOKEN=<你的有效 PAT>")
    root = '/home/huarun/brightstart-english'
    login = get_login(token)
    print(f'[push] login={login}')
    ensure_repo(token, login)
    push_with_dulwich(root, token, login)
    enable_pages(token, login)
    print(f'[push] Pages URL: https://{login}.github.io/brightstart-english/')

if __name__ == '__main__':
    main()
