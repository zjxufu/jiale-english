#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""push_safe.py — 一次性 URL 推送 + 服务端 API 回读；token 只从环境变量读，绝不落盘。

用法：GH_TOKEN=<pat> python3 tools/push_safe.py "<commit message>"
流程：验 token(GET /user) → 确认 remote 干净 → fast-forward push → 还原 remote →
      API 回读 commits/trees → Pages 200 回读 → 全历史 ghp_ 计数 0。
网络失败不伪造成功：非零退出并给出明确原因，留待下批重试。
"""
import os, sys, json, time, subprocess

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GIT = '/home/huarun/.local/bin/git'
GIT_EXEC = '/home/huarun/tools/git-local/prefix/usr/lib/git-core'
ENV = dict(os.environ, GIT_EXEC_PATH=GIT_EXEC)
API = 'https://api.github.com'


def git(*a, check=True):
    r = subprocess.run([GIT, '-C', ROOT] + list(a), env=ENV,
                       stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    out = (r.stdout or b'').decode('utf-8', 'replace').strip()
    if check and r.returncode:
        print('[git fail]', ' '.join(a), out, (r.stderr or b'').decode('utf-8', 'replace')[:400])
        sys.exit(5)
    return out


def curl_json(path, token=None, retries=3):
    import tempfile
    hdr = ['-H', 'Authorization: token ' + token] if token else []
    for i in range(retries):
        with tempfile.NamedTemporaryFile(prefix='jle-api-', delete=False) as tf:
            tmp = tf.name
        r = subprocess.run(['curl', '--http1.1', '-sS', '-m', '30', '-o', tmp,
                            '-w', '%{http_code}'] + hdr + [API + path],
                           stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        code = (r.stdout or b'').decode().strip()
        if code == '200':
            try:
                return json.load(open(tmp, encoding='utf-8'))
            except Exception:
                pass
        time.sleep(2 + i * 2)
    return None


def curl_code(url, retries=3):
    for i in range(retries):
        r = subprocess.run(['curl', '--http1.1', '-sS', '-m', '25', '-o', '/dev/null',
                            '-w', '%{http_code}', url], stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        c = (r.stdout or b'').decode().strip()
        if c == '200':
            return c
        time.sleep(2 + i * 2)
    return c or '000'


def main():
    token = os.environ.get('GH_TOKEN', '')
    if not token:
        sys.exit('GH_TOKEN 未设置')
    msg = sys.argv[1] if len(sys.argv) > 1 else '出图批次入库'
    user = curl_json('/user', token)
    if not user:
        sys.exit('token 校验失败或网络不可达（GET /user 非 200）')
    login = user['login']
    print('[push] login=', login)

    remote = git('remote', 'get-url', 'origin')
    if 'x-access-token' in remote or 'ghp_' in remote:
        sys.exit('remote 已被污染，先清理')

    local_sha = git('rev-parse', 'HEAD')
    n = int(git('rev-list', '--count', 'origin/main..HEAD'))
    if n == 0:
        print('[push] 无待推提交，HEAD=', local_sha)
        return
    print('[push] 待推 %d 笔，HEAD=%s' % (n, local_sha))

    url = 'https://x-access-token:%s@github.com/%s/jiale-english.git' % (token, login)
    r = subprocess.run([GIT, '-C', ROOT, 'push', url, 'main:main'], env=ENV,
                       stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    if r.returncode:
        print('[push] 推送失败：', (r.stderr or b'').decode('utf-8', 'replace')[:600])
        sys.exit(6)
    print('[push] push 完成')

    # 服务端回读
    c = curl_json('/repos/%s/jiale-english/commits/main' % login, token)
    if not c or c.get('sha') != local_sha:
        print('[push] 回读 commits 不一致：local=%s remote=%s' % (local_sha, c and c.get('sha')))
        sys.exit(7)
    print('[push] commits 回读一致:', local_sha[:8])
    t = curl_json('/repos/%s/jiale-english/git/trees/%s?recursive=1' % (login, local_sha), token)
    local_tree = len(git('ls-tree', '-r', '--name-only', 'HEAD').splitlines())
    if not t or len(t.get('tree', [])) != local_tree:
        print('[push] trees 回读不一致：local=%s remote=%s' % (local_tree, t and len(t.get('tree', []))))
        sys.exit(8)
    print('[push] trees 回读一致:', local_tree)
    code = curl_code('https://%s.github.io/jiale-english/index.html' % login)
    print('[push] Pages HTTP=%s' % code)
    if code != '200':
        print('[push] Pages 尚未生效（重建中），非致命，下批复验')
    leak = git('log', '-p', '--all')
    cnt = leak.count('ghp_')
    print('[push] 历史 ghp_ 计数=%d（应 0）' % cnt)
    if cnt:
        sys.exit(9)


if __name__ == '__main__':
    main()
