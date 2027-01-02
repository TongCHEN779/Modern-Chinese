#!/bin/sh
# 让各分区仓库重新拉主仓库、构建并发布。本机推送主仓库后运行一次（需要已登录 gh）。
set -e
cd "$(dirname "$0")/.."
for n in $(python3 -c "import json;print(*sorted(set(json.load(open('shards.json')).values())))"); do
  repo="TongCHEN779/Modern-Chinese-books-$n"
  echo "$repo"
  gh workflow run pages.yml -R "$repo"
done
