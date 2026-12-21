#!/bin/bash
# مراقب الربع ساعة: يفحص بعد كل إغلاق شمعة ربع ساعة بدقيقتين (:02 :17 :32 :47 ما عدا :02 اللي يغطيها فحص الساعة).
# يطلع (ويطبع الناتج) أول ما يصير شي جديد، أو بعد ~115 دقيقة حتى ينعاد تشغيله.
cd "$(dirname "$0")"
end=$(( $(date +%s) + 6900 ))
while [ "$(date +%s)" -lt "$end" ]; do
  now=$(date +%s)
  next=$(( (now / 900 + 1) * 900 + 120 ))
  [ $(( next - now )) -gt 900 ] && next=$(( next - 900 ))
  [ "$next" -gt "$end" ] && break
  sleep $(( next - now ))
  min=$(TZ=Asia/Baghdad date +%M)
  [ "$min" = "02" ] && continue
  out=$(python3 gold_m15.py 2>&1)
  echo "$(TZ=Asia/Baghdad date +%H:%M) $out" | head -1 >> .gold_m15_loop.log
  case "$out" in
    NO_CHANGE*) ;;
    *) echo "$out"; exit 0 ;;
  esac
done
echo "LOOP_TIMEOUT"
