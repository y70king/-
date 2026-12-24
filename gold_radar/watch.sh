#!/bin/bash
# مراقب الربع ساعة: يفحص بهدوء بعد كل إغلاق ربع (:13 :28 :43 :58، لأن البيانات متأخرة 10 دقايق)،
# ويطلع أول ما يصير حدث (إشعار، خطة انضافت أو انلغت، ERROR) أو يخلص وقته، حتى Claude يرسل الإشعار ويحدّث اللوحة ويشغّله من جديد.
cd "$(dirname "$0")"
exec 9>.watch.lock; flock -n 9 || { echo "WATCH_ALREADY_RUNNING"; exit 0; }
end=$(( $(date +%s) + ${1:-6600} )); err=0
while :; do
  now=$(date +%s); next=$(( ((now - 780) / 900 + 1) * 900 + 780 ))
  [ $next -gt $end ] && { echo "WATCH_END"; exit 0; }
  sleep $(( next - now ))
  out=$(python3 -W ignore radar.py 2>&1 9>&-); code=$?
  echo "$(TZ=Asia/Baghdad date '+%F %I:%M %p') | $(echo "$out" | head -1)" >> .watch.log
  case "$out" in *CLOSED\|*) echo "$out"; exit 0;; esac
  if [ $code -ne 0 ]; then err=$((err + 1)); [ $err -ge 2 ] && { echo "ERROR|$out" | tail -5; exit 1; }; continue; fi
  err=0
  if echo "$out" | grep -qE '^PUSH\||➕|❌'; then echo "$out"; exit 0; fi
done
