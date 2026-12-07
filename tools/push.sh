#!/usr/bin/env bash
# 一次性推送脚本：token 走环境变量，绝不明文落盘。
# 用法：export GH_TOKEN=YOUR_PAT && bash tools/push.sh
set -euo pipefail
: "${GH_TOKEN:?请先 export GH_TOKEN=你的有效 token，然后再 bash tools/push.sh}"
export GITROOT=/home/huarun/onto-sandbox/tmp/git-local
export PATH="$GITROOT/prefix/usr/bin:$PATH"
export GIT_EXEC_PATH="$GITROOT/prefix/usr/lib/git-core"
export PERL5LIB="$GITROOT/prefix/usr/share/perl5"
cd /home/huarun/brightstart-english

# 1) 用 token 查 login
LOGIN=$(curl -s -H "Authorization: token ${GH_TOKEN}" https://api.github.com/user | python3 -c "import sys,json; print(json.load(sys.stdin).get('login') or '')")
if [ -z "$LOGIN" ]; then
  echo "[push] token 无效或已过期，请更新 token 后重试。"
  exit 1
fi
echo "[push] login=$LOGIN"

# 2) 用 API 建仓库（若不存在）
CODE=$(curl -s -o /dev/null -w '%{http_code}' -H "Authorization: token ${GH_TOKEN}" "https://api.github.com/repos/${LOGIN}/brightstart-english")
if [ "$CODE" != "200" ]; then
  curl -s -X POST -H "Authorization: token ${GH_TOKEN}" https://api.github.com/user/repos \
    -d '{"name":"brightstart-english","description":"启明英语 · BrightStart English · 小学英语 1000 词/句/故事 平板 PWA","private":false,"has_issues":false,"has_wiki":false}' >/dev/null
  echo "[push] repo created (or attempted)"
fi

# 3) 加带 token 的临时 remote，push，再改回干净 URL
git remote remove origin 2>/dev/null || true
git remote add origin "https://x-access-token:${GH_TOKEN}@github.com/${LOGIN}/brightstart-english.git"
git push --set-upstream origin main --force-with-lease
git remote set-url origin "https://github.com/${LOGIN}/brightstart-english.git"
echo "[push] 完成。Pages 地址：https://${LOGIN}.github.io/brightstart-english/"
echo "[push] 复查 remote（应无 token）："
git remote -v

# 4) 打开 Pages（一次即可）
curl -s -X POST -H "Authorization: token ${GH_TOKEN}" \
  "https://api.github.com/repos/${LOGIN}/brightstart-english/pages" \
  -d '{"source":{"branch":"main","path":"/"}}' >/dev/null || true
echo "[push] Pages 已请求开启（若首次需 1-2 分钟生效）。"
