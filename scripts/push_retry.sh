#!/usr/bin/env bash
# 用法：bash scripts/push_retry.sh "commit 訊息" [theirs]
# 已 git add 的變更 → commit → 推送；遇到其他排程同時推送造成衝突，最多重試 5 次。
# 第二個參數給 theirs：rebase 衝突時以這次新抓的資料為準（和原本的 -X theirs 一樣）。
set -u
git commit -m "$1" || exit 1
X=(); [ "${2:-}" = "theirs" ] && X=(-X theirs)
for i in 1 2 3 4 5; do
  if git pull --rebase "${X[@]}" -q && git push; then echo "推送成功（第 $i 次）"; exit 0; fi
  git rebase --abort 2>/dev/null || true
  sleep $(( i * 10 + RANDOM % 10 ))
done
echo "推送失敗 5 次"; exit 1
