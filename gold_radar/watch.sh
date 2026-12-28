#!/bin/bash
# مراقب الربع ساعة: يفحص أول ما تسكّر كل شمعة ربع (:00 :15 :30 :45)، ويحط كل نتيجة بـ .queue.
# next.sh يشغّله إذا مو شغال وينتظر النتيجة. يوگف وحده إذا سكّر السوق.
cd "$(dirname "$0")"
exec 9>.watch.lock; flock -n 9 || exit 0
echo $$ > .watch.pid
while :; do
  now=$(date +%s); sleep $(( 900 - now % 900 + 3 )) 9>&-
  for try in 1 2; do
    out=$(timeout 180 python3 -W ignore radar.py 2>&1 9>&-); code=$?
    [ $code -eq 0 ] && break; sleep 20 9>&-
  done
  [ $code -ne 0 ] && out="ERROR|$(echo "$out" | tail -4)"
  tg=$(echo "$out" | timeout 100 python3 telegram.py --push 2>/dev/null 9>&-); [ -n "$tg" ] && out="$out
$tg"
  if echo "$out" | grep -q '^STATE_CHANGED'; then
    git add state.json && git commit -q -m "Update gold radar state

Co-Authored-By: Claude Opus 5.6 <noreply@anthropic.com>
Claude-Session: https://claude.ai/code/session_01Mhr2EtD94uNYhDugz9Liwr" -- state.json 9>&- && git push -q origin HEAD:claude/jolly-carson-zjafyt 9>&- 2>/dev/null || out="$out
PUSH_TO_GIT_FAILED"
  fi
  echo "$(TZ=Asia/Baghdad date '+%F %I:%M:%S %p') | $(echo "$out" | head -1)" >> .watch.log
  ( flock 8; printf '%s\n----\n' "$out" >> .queue ) 8>.queue.lock
  case "$out" in *CLOSED\|*) exit 0;; esac
done
