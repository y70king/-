# رادار الذهب

- `radar.py`: الفحص الكامل. يجيب البيانات، يفحص القواعد، يتابع الصفقات، ويكتب `dashboard/data.json` و`state.json`.
- `watch.sh`: يشغّل `radar.py` بعد كل إغلاق ربع ساعة، ويطلع أول ما يصير حدث.
- `setups.py`: قواعد الدخول والخروج. نفس الكود يستعمله الاختبار والمراقبة.
- `factors.py` و`sources.py`: المؤشرات والمصادر (Yahoo، وDukascopy احتياطي إذا وگف، Swissquote، CFTC، Forex Factory، Google News).
- `backtest.py`: اختبار 10 سنين (`backtest.json`). `replay.py`: إعادة أيام سابقة على كود المراقبة نفسه.
- `dashboard/index.html`: اللوحة. `notes.json`: ملخص الأخبار بالعربي، ينكتب باليد.

تحليل تعليمي مو توصية.
