#!/bin/bash
# ينتظر نتيجة الفحص الجاي ويطبعها (وكل اللي ما انقرا قبلها)، ويشغّل watch.sh إذا مو شغال.
cd "$(dirname "$0")"
alive() { ! ( flock -n 9 ) 9>.watch.lock; }
alive || { setsid nohup ./watch.sh >/dev/null 2>&1 < /dev/null & sleep 2; }
end=$(( $(date +%s) + 1500 ))
while [ $(date +%s) -lt $end ]; do
  if [ -s .queue ]; then ( flock 8; cat .queue; : > .queue ) 8>.queue.lock; exit 0; fi
  sleep 2
done
echo "ERROR|ماكو نتيجة من 25 دقيقة. watch.sh $(alive && echo شغال || echo واگف)"
