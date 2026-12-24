#!/bin/bash
# مراقب الربع ساعة: ينتظر لحد بعد إغلاق شمعة الربع الجاية بدقيقتين (:17 :32 :47، و:02 يغطيها فحص الساعة)،
# يشغّل gold_m15.py ويبني لوحة الخطط، ويطبع الناتج ويطلع، حتى Claude يحدّث اللوحة ويرد ويشغّله مرة ثانية.
cd "$(dirname "$0")"
while :; do
  now=$(date +%s)
  next=$(( (now / 900 + 1) * 900 + 120 ))
  [ $(( next - now )) -gt 900 ] && next=$(( next - 900 ))
  sleep $(( next - now ))
  [ "$(TZ=Asia/Baghdad date +%M)" = "02" ] && continue
  break
done
out=$(python3 gold_m15.py 2>&1)
python3 gold_dashboard.py >/dev/null 2>&1 || out="$out
DASH_FAILED"
echo "$(TZ=Asia/Baghdad date +%H:%M) $(echo "$out" | head -1)" >> .gold_m15_loop.log
echo "$out"
